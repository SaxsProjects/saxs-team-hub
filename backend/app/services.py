"""Shared business helpers: audit log, time, documents, onboarding, pipeline stages."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import ActionToken, AuditLog, Document, OnboardingItem, Person, TaskOrder, User
from .roles import checklist_for
from .security import hash_token, new_token, sha256_bytes


def local_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def today_local() -> date:
    return datetime.now(local_tz()).date()


def end_of_day_utc(day: date) -> datetime:
    """23:59:59 on `day` in South African time, as UTC."""
    return datetime.combine(day, time(23, 59, 59), tzinfo=local_tz()).astimezone(UTC)


def audit(
    db: Session,
    actor: str,
    action: str,
    entity: str,
    entity_id: int | None,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    """Append an audit entry. Keep personal details (names, emails, bank data) out of before/after."""
    db.add(AuditLog(actor=actor, action=action, entity=entity, entity_id=entity_id, before=before, after=after))


def store_document(
    db: Session, *, person_id: int | None, kind: str, filename: str, content_type: str, content: bytes
) -> Document:
    version = (
        db.scalar(select(func.max(Document.version)).where(Document.person_id == person_id, Document.kind == kind)) or 0
    ) + 1
    digest = sha256_bytes(content)
    doc = Document(
        person_id=person_id,
        kind=kind,
        filename=filename[:255],
        content_type=content_type,
        content=content,
        size=len(content),
        sha256=digest,
        version=version,
        storage_key=f"db:{kind}/{person_id or 'none'}/v{version}/{digest[:12]}",
    )
    db.add(doc)
    db.flush()
    return doc


# Onboarding: each person gets the checklist for their role (app/roles.py). Steps the member does in the
# Team Hub (photo, two-factor, banking, GitHub username) tick themselves; a finished checklist is never reopened.
TEAM_STAGES = ("accepted", "agreement_signed", "onboarded")


def onboarding_progress(person: Person) -> tuple[int, int]:
    """(steps done, steps in total) for a person's checklist."""
    items = person.onboarding_items
    return sum(1 for i in items if i.done), len(items)


def onboarding_complete(person: Person) -> bool:
    done, total = onboarding_progress(person)
    return total > 0 and done == total


def _auto_done(db: Session, person: Person, key: str) -> bool:
    """Is this self-ticking step already true in the data?"""
    user = person.account
    if key == "profile_photo":
        return bool(user and user.avatar_updated_at)
    if key == "two_factor":
        return bool(user and user.totp_enabled)
    if key == "banking_captured":
        return bool(person.sensitive_enc)
    if key == "github_username":
        return bool(person.github_username)
    if key == "first_task":
        return db.scalar(select(TaskOrder.id).where(TaskOrder.person_id == person.id).limit(1)) is not None
    return False


def ensure_onboarding(db: Session, person: Person, *, remove_unneeded: bool = False) -> None:
    """Give the person their role's checklist: add missing steps and put them in order.

    remove_unneeded (after a role change): drop steps that are not done and no longer apply. Done steps stay as
    a record. A checklist that is already complete is left alone, so finishing onboarding is final.
    """
    items = {i.key: i for i in person.onboarding_items}
    if items and all(i.done for i in items.values()):
        return
    steps = checklist_for(person.role_key, person.sign_in_email)
    wanted = [s.key for s in steps]
    now = datetime.now(UTC)
    for position, step in enumerate(steps, start=1):
        item = items.get(step.key)
        if item is None:
            done = step.who == "auto" and _auto_done(db, person, step.key)
            item = OnboardingItem(
                key=step.key,
                item=step.label,
                position=position,
                member_can_complete=step.who == "member",
                done=done,
                done_at=now if done else None,
            )
            person.onboarding_items.append(item)
        else:
            item.position = position
            if not item.done:
                item.item = step.label
                item.member_can_complete = step.who == "member"
    extra = len(steps)
    for key, item in items.items():
        if key in wanted:
            continue
        if remove_unneeded and not item.done:
            person.onboarding_items.remove(item)
        else:
            extra += 1
            item.position = extra
    db.flush()


def complete_onboarding_item(db: Session, person: Person, key: str, actor: str = "system") -> None:
    """Tick a step (if the person has it) and move their pipeline stage to match the checklist."""
    for item in person.onboarding_items:
        if item.key == key and not item.done:
            item.done = True
            item.done_at = datetime.now(UTC)
    sync_stage(db, person, actor)


def sync_stage(db: Session, person: Person, actor: str = "system") -> None:
    """The stage follows the checklist: every step done = onboarded; agreement done = agreement_signed."""
    if person.status not in TEAM_STAGES or not person.onboarding_items:
        return
    if onboarding_complete(person):
        stage = "onboarded"
    elif any(i.key == "agreement_signed" and i.done for i in person.onboarding_items):
        stage = "agreement_signed"
    else:
        stage = "accepted"
    set_stage(db, person, stage, actor)


# Manual pipeline moves the admin may make after an offer is accepted.
MANUAL_STAGE_MOVES = {"accepted": "agreement_signed", "agreement_signed": "onboarded"}


def set_stage(db: Session, person: Person, stage: str, actor: str) -> None:
    if person.status == stage:
        return
    before = person.status
    person.status = stage
    audit(db, actor, "person.stage", "person", person.id, {"stage": before}, {"stage": stage})


def payout_due_date(received: date) -> date:
    return received + timedelta(days=get_settings().payout_delay_days)


def revoke_sessions(user: User) -> None:
    """Sign the user out everywhere: tokens issued before now stop working."""
    user.sessions_valid_after = datetime.now(UTC)


def issue_action_token(db: Session, user: User, purpose: str, valid_for: timedelta) -> str:
    """Create a one-time link token (only its hash is stored) and invalidate older ones for the same purpose."""
    now = datetime.now(UTC)
    for old in db.scalars(
        select(ActionToken).where(ActionToken.user_id == user.id, ActionToken.purpose == purpose, ActionToken.used_at.is_(None))
    ):
        old.used_at = now
    token = new_token()
    db.add(ActionToken(user_id=user.id, purpose=purpose, token_hash=hash_token(token), expires_at=now + valid_for))
    return token


def link(path: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}{path}"


def account_mail_to(user: User) -> str:
    """Where a team member's account emails go (set-password, reset, security alerts).

    A team member may sign in with a company address while reading their personal email, so mail goes to the
    contact email on their person record. The founder and anyone without a person record get it at their sign-in email.
    """
    if user.role == "member" and user.person is not None and user.person.email:
        return user.person.email
    return user.email
