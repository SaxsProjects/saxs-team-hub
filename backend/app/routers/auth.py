import threading
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import devices
from ..avatars import avatar_url
from ..config import get_settings
from ..db import get_db
from ..deps import (
    account_failures,
    client_ip,
    current_user,
    login_failures,
    login_limiter,
    rate_key_ip,
    refresh_limiter,
    require_admin,
    reset_requests,
    totp_failures,
    two_factor_changes,
)
from ..emailer import OutgoingEmail, send_email
from ..models import ActionToken, User
from ..roles import founder_key, owner_name, role_title
from ..schemas import (
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    MeOut,
    NotificationPrefs,
    SetPasswordIn,
    TokenOut,
    TotpCodeIn,
    TotpDisableIn,
    TotpSetupIn,
    TotpSetupOut,
)
from ..security import (
    burn_password_check,
    decrypt_text,
    encrypt_text,
    hash_password,
    hash_token,
    new_totp_secret,
    totp_uri,
    verify_password,
    verify_totp,
)
from ..services import (
    account_mail_to,
    audit,
    complete_onboarding_item,
    issue_action_token,
    link,
    onboarding_progress,
    revoke_sessions,
)
from ..sessions import end_session, renew_session, start_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


LOCKED_HINT = (
    "Too many failed sign-ins for this account. Try again in {minutes} minutes. "
    "If two-factor authentication is on, you can sign in now by entering your password and code together."
)


def _send_totp_alert(to: str) -> None:
    settings = get_settings()
    msg = OutgoingEmail(
        to=to,
        subject=f"Security alert for your {settings.company_name} Team Hub account",
        text=(
            "Someone entered your correct password but wrong two-factor codes many times, so "
            f"sign-in to your account is blocked for {settings.login_lockout_minutes} minutes.\n\n"
            "If this wasn't you, your password is known to someone else. Change it as soon as "
            f"the block ends: {link('/forgot-password')}"
        ),
    )
    # Off the request thread: SMTP can be slow, and background tasks do not run when a request ends in an
    # error, as this one does. send_email never raises.
    threading.Thread(target=send_email, args=(msg,), daemon=True).start()


@router.post("/login", response_model=TokenOut, dependencies=[Depends(login_limiter)])
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Sign in.

    Failure limits that cannot be dodged by changing IP address:
    - account + IP: after `login_failures_per_account_ip` failures that IP is locked out of the account.
      An attacker only locks themselves out, not the owner.
    - account (all IPs): after `login_failures_per_account` failures only a correct password AND
      two-factor code can sign in. Guessing both is infeasible, so the owner of a 2FA account can still
      get in. Accounts without 2FA wait for the lock to expire.
    - wrong two-factor codes (all IPs): after `totp_failures_per_account` every sign-in is refused until
      the lock expires, and the owner is emailed, because whoever is guessing already has the password.

    Each attempt reserves its slot in the counters atomically before the slow checks (password hashing,
    database), and successful steps give the slot back. Parallel requests therefore cannot slip past a
    limit, and no lock is held while anything slow runs. Locked responses are identical for every
    account, existing or not, so they reveal nothing.
    """
    settings = get_settings()
    email = body.email.lower()
    window = settings.login_lockout_minutes * 60
    pair = f"{email}|{rate_key_ip(client_ip(request))}"
    totp_limit = settings.totp_failures_per_account

    def locked(scope: str) -> HTTPException:
        audit(db, "anonymous", "auth.login_locked", "user", None, after={"scope": scope})
        db.commit()
        return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, LOCKED_HINT.format(minutes=settings.login_lockout_minutes))

    if totp_failures.blocked(email, totp_limit, window):
        raise locked("totp")
    if not login_failures.try_reserve(pair, settings.login_failures_per_account_ip, window):
        raise locked("account_ip")
    account_reserved = bool(account_failures.try_reserve(email, settings.login_failures_per_account, window))

    user = db.scalar(select(User).where(User.email == email))
    password_ok = bool(user and user.is_active and verify_password(user.password_hash, body.password))
    if not user:
        burn_password_check(body.password)

    def check_code() -> bool | None:
        """Verify the two-factor code, counted against the account-wide ceiling. None = ceiling reached."""
        n = totp_failures.try_reserve(email, totp_limit, window)
        if not n:
            return None
        if verify_totp(decrypt_text(user.totp_secret_enc), body.totp_code):
            totp_failures.refund(email)
            return True
        if n == totp_limit:  # exactly one request reaches the limit, so the alert goes out once
            audit(db, "anonymous", "auth.totp_lock", "user", user.id)
            _send_totp_alert(account_mail_to(user))
        return False

    if not account_reserved:
        # Account-wide lock: only password + correct two-factor code gets through; every failure looks the same.
        if not (password_ok and user.totp_enabled and body.totp_code and check_code()):
            raise locked("account")
    else:
        if not password_ok:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")  # slots stay counted
        if user.totp_enabled:
            if not body.totp_code:
                # Not a failure: the client asks for the code next. Give both slots back.
                login_failures.refund(pair)
                account_failures.refund(email)
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "totp_required")
            ok = check_code()
            if ok is None:
                raise locked("totp")
            if not ok:
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong two-factor code")
        account_failures.refund(email)
    login_failures.reset(pair)
    user.last_login_at = datetime.now(UTC)
    audit(db, user.email, "auth.login", "user", user.id)
    token, expires_in = start_session(db, user, request, response)
    if body.trust_device:
        devices.trust_device(db, user, request, response, body.device_name)
    db.commit()
    return TokenOut(access_token=token, expires_in=expires_in, device_trusted=body.trust_device)


PASSWORD_TOKEN_PURPOSES = ("set_password", "reset_password")
RESET_LINK_HOURS = 1


def password_token_user(db: Session, token: str) -> tuple[ActionToken, User]:
    """The link's record and account. Raises 400 if the link is invalid, used or expired."""
    record = db.scalar(select(ActionToken).where(ActionToken.token_hash == hash_token(token)))
    now = datetime.now(UTC)
    if not record or record.purpose not in PASSWORD_TOKEN_PURPOSES or record.used_at or record.expires_at < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired. Ask for a new one.")
    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This account is not active.")
    return record, user


def reset_needs_code(record: ActionToken, user: User) -> bool:
    """A forgotten-password reset also needs the two-factor code when two-factor is on."""
    return record.purpose == "reset_password" and user.totp_enabled


def apply_password_token(db: Session, token: str, password: str, totp_code: str | None = None) -> User:
    """Use a set-password or reset-password link. Raises 400 if the link is invalid, used or expired."""
    record, user = password_token_user(db, token)
    if reset_needs_code(record, user):
        settings = get_settings()
        window, limit = settings.login_lockout_minutes * 60, settings.totp_failures_per_account
        if not (totp_code or "").strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Enter the 6-digit code from your authenticator app.")
        n = totp_failures.try_reserve(user.email, limit, window)
        if not n:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, LOCKED_HINT.format(minutes=settings.login_lockout_minutes))
        if not verify_totp(decrypt_text(user.totp_secret_enc), totp_code.strip()):
            if n == limit:
                audit(db, "anonymous", "auth.totp_lock", "user", user.id)
                db.commit()
                _send_totp_alert(account_mail_to(user))
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "That two-factor code is wrong. Check your authenticator app and try again."
            )
        totp_failures.refund(user.email)
    user.password_hash = hash_password(password)
    record.used_at = datetime.now(UTC)
    revoke_sessions(user)  # sign out everywhere after a password change
    devices.revoke_all(db, user, "password_reset")  # and trust no device until it signs in fully again
    audit(db, user.email, f"auth.{record.purpose}", "user", user.id)
    db.commit()
    return user


@router.post("/set-password", status_code=204)
def set_password(body: SetPasswordIn, db: Session = Depends(get_db)):
    """Set a password from an invite link or a password-reset link."""
    apply_password_token(db, body.token, body.password, body.totp_code)


@router.post("/forgot-password", status_code=204, dependencies=[Depends(login_limiter)])
def forgot_password(body: ForgotPasswordIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Email a 1-hour reset link. Always returns 204, so it can't be used to discover accounts."""
    email = body.email.lower()
    # At most a few reset emails per account per hour, whatever IP they come from. Still answers 204.
    if reset_requests.blocked(email, get_settings().reset_emails_per_account_per_hour, 3600):
        burn_password_check(body.email)
        return
    reset_requests.hit(email, 3600, protect_at=get_settings().reset_emails_per_account_per_hour)
    user = db.scalar(select(User).where(User.email == email))
    if user and user.is_active:
        token = issue_action_token(db, user, "reset_password", timedelta(hours=RESET_LINK_HOURS))
        audit(db, user.email, "auth.reset_requested", "user", user.id)
        db.commit()
        settings = get_settings()
        background.add_task(
            send_email,
            OutgoingEmail(
                to=account_mail_to(user),
                subject=f"Reset your {settings.company_name} Team Hub password",
                text=(
                    f"Someone asked to reset the password for the Team Hub account {user.email}. "
                    f"If it was you, choose a new password here (valid for {RESET_LINK_HOURS} hour):\n\n"
                    f"{link('/reset-password?token=' + token)}\n\n"
                    "If it wasn't you, ignore this email: your password stays the same."
                ),
            ),
        )
    else:
        burn_password_check(body.email)  # similar timing whether or not the account exists


@router.post("/change-password", response_model=TokenOut)
def change_password(
    body: ChangePasswordIn,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Change password. Signs out every other session and starts a fresh one for this browser."""
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
    user.password_hash = hash_password(body.new_password)
    revoke_sessions(user)
    audit(db, user.email, "auth.change_password", "user", user.id)
    token, expires_in = start_session(db, user, request, response)
    db.commit()
    return TokenOut(access_token=token, expires_in=expires_in)


@router.post("/refresh", response_model=TokenOut, dependencies=[Depends(refresh_limiter)])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    """Renew the access pass using the HttpOnly sign-in cookie. 401 when the sign-in has ended."""
    token, expires_in = renew_session(db, request, response)
    return TokenOut(access_token=token, expires_in=expires_in)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    """Sign out this browser."""
    response = Response(status_code=204)
    end_session(db, request, response)
    return response


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    person = user.person
    role_key = founder_key() if user.role == "admin" else (person.role_key if person else None)
    done, total = onboarding_progress(person) if (person and user.role == "member") else (0, 0)
    return MeOut(
        id=user.id,
        email=user.email,
        role=user.role,
        person_id=user.person_id,
        totp_enabled=user.totp_enabled,
        two_factor_required=user.role == "admin" and get_settings().admin_2fa_required,
        full_name=person.full_name if person else (owner_name() if user.role == "admin" else None),
        avatar_url=avatar_url(user),
        role_key=role_key,
        role_title=role_title(role_key),
        onboarding_done=done,
        onboarding_total=total,
        onboarding_complete=total == 0 or done == total,
    )


def _qr_svg(uri: str) -> str | None:
    """The otpauth URI as a QR code (an SVG data URI the page shows as an image)."""
    try:
        import segno

        return segno.make(uri, error="m").svg_data_uri(scale=5, border=2, dark="#101E35", light="#ffffff")
    except Exception:  # noqa: BLE001 - the setup key still works without the picture
        return None


def _reserve_attempt(user: User) -> int:
    """Caps wrong passwords and codes on the two-factor screens; returns the attempt number.

    Uses its own counter, not the sign-in ones, so guessing here never stops the owner from signing in.
    """
    if not (n := two_factor_changes.try_reserve(user.email, *_two_factor_limit())):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many wrong attempts. Try again later.")
    return n


def _two_factor_limit() -> tuple[int, int]:
    settings = get_settings()
    return settings.totp_failures_per_account, settings.login_lockout_minutes * 60


def _wrong_attempt(user: User, db: Session, n: int, detail: str) -> HTTPException:
    """A failed try. Only the one that reaches the limit is written to the audit log, so it can't be flooded."""
    if n == _two_factor_limit()[0]:
        audit(db, user.email, "auth.2fa_change_locked", "user", user.id)
        db.commit()
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail)


@router.post("/2fa/setup", response_model=TotpSetupOut)
def totp_setup(body: TotpSetupIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Start two-factor setup (founder and team): confirm the password, scan the QR code, then call /2fa/enable.

    The password check stops someone holding only a stolen session from adding their own phone and locking the
    owner out.
    """
    if user.totp_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-factor is already on")
    n = _reserve_attempt(user)
    if not verify_password(user.password_hash, body.password):
        raise _wrong_attempt(user, db, n, "The password is wrong")
    two_factor_changes.refund(user.email)
    secret = new_totp_secret()
    user.totp_secret_enc = encrypt_text(secret)
    db.commit()
    uri = totp_uri(secret, user.email)
    return TotpSetupOut(secret=secret, otpauth_uri=uri, qr_svg=_qr_svg(uri))


@router.post("/2fa/enable", status_code=204)
def totp_enable(body: TotpCodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.totp_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-factor is already on")
    if not user.totp_secret_enc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Start two-factor setup first")
    n = _reserve_attempt(user)
    if not verify_totp(decrypt_text(user.totp_secret_enc), body.code.strip()):
        raise _wrong_attempt(user, db, n, "Wrong code. Check your phone's clock and try again.")
    two_factor_changes.refund(user.email)
    user.totp_enabled = True
    audit(db, user.email, "auth.2fa_enabled", "user", user.id)
    if user.role == "member" and user.person is not None:
        complete_onboarding_item(db, user.person, "two_factor", user.email)
    db.commit()


@router.post("/2fa/disable", status_code=204)
def totp_disable(body: TotpDisableIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Turn two-factor off: needs the password and a current code. The founder's stays on while it is required."""
    if not user.totp_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-factor is already off")
    settings = get_settings()
    if user.role == "admin" and settings.admin_2fa_required:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Two-factor must stay on for the founder account")
    n = _reserve_attempt(user)
    password_ok = verify_password(user.password_hash, body.password)
    if not (password_ok and verify_totp(decrypt_text(user.totp_secret_enc), body.code.strip())):
        raise _wrong_attempt(user, db, n, "The password or code is wrong")
    two_factor_changes.refund(user.email)
    user.totp_enabled = False
    user.totp_secret_enc = None
    audit(db, user.email, "auth.2fa_disabled", "user", user.id)
    db.commit()


@router.get("/notifications", response_model=NotificationPrefs)
def get_notifications(user: User = Depends(require_admin)):
    return NotificationPrefs(**{k: v for k, v in (user.notify_prefs or {}).items() if k in NotificationPrefs.model_fields})


@router.put("/notifications", response_model=NotificationPrefs)
def set_notifications(body: NotificationPrefs, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    before = get_notifications(user).model_dump()
    user.notify_prefs = body.model_dump()
    audit(db, user.email, "settings.notifications", "user", user.id, before=before, after=user.notify_prefs)
    db.commit()
    return body
