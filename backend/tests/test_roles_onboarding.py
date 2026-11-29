"""Team roles, role-tailored onboarding checklists, two-factor for team members and the onboarding counts."""

import io

import pyotp
import pytest
from PIL import Image

from app.roles import checklist_for, role_key_for_title
from tests.conftest import PDF, accept, link_token

BANK = {"bank_name": "FNB", "account_holder": "Lerato Dlamini", "account_number": "62000000001", "branch_code": "250655"}


@pytest.mark.parametrize(
    ("title", "key"),
    [
        ("Junior Developer", "junior_developer"),
        ("Operations & HR Administrator", "operations_hr"),
        ("Business Development & Finance Analysis", "business_development_finance"),
        ("Content & Communications", "content_communications"),
        ("Senior Software Developer", "junior_developer"),
        ("Social Media Marketing Assistant", "content_communications"),
        ("Designer", None),
        ("", None),
    ],
)
def test_offer_titles_map_to_roles(title, key):
    assert role_key_for_title(title) == key


def test_each_role_has_its_own_checklist():
    keys = {role: [s.key for s in checklist_for(role, "x@saxsprojects.co.za")] for role in (
        "junior_developer", "operations_hr", "business_development_finance", "content_communications"
    )}  # fmt: skip
    assert "github_username" in keys["junior_developer"] and "github_username" not in keys["operations_hr"]
    assert "records_read" in keys["operations_hr"]
    assert "outreach_read" in keys["business_development_finance"]
    assert "brand_kit_read" in keys["content_communications"]
    assert len({tuple(v) for v in keys.values()}) == 4  # all different
    for steps in keys.values():  # the shared steps, with the company mailbox step for company addresses
        assert steps[:5] == ["agreement_signed", "profile_photo", "two_factor", "banking_captured", "mailbox_ready"]
        assert steps[-1] == "first_task"
    assert "mailbox_ready" not in [s.key for s in checklist_for("operations_hr", "someone@gmail.com")]


def hire(client, admin, role, name="Lerato Dlamini", email="lerato@example.com", login_email="lerato@saxsprojects.co.za"):
    """Offer `role` to a new person, accept it and sign in. Returns (person, member headers)."""
    person = client.post(
        "/api/people", headers=admin, json={"full_name": name, "email": email, "login_email": login_email}
    ).json()
    offer = client.post(
        "/api/offers", headers=admin, json={"person_id": person["id"], "role": role, "deadline": "2099-12-31"}
    ).json()
    client.post(f"/api/offers/{offer['id']}/pdf", headers=admin, files={"file": ("p.pdf", PDF, "application/pdf")})
    sent = client.post(f"/api/offers/{offer['id']}/send", headers=admin).json()
    assert accept(client, link_token(sent["offer_link"]), name).status_code == 200
    return person, _login(client, email, login_email)


def _login(client, contact_email, sign_in_email):
    from app import emailer

    mail = next(m for m in emailer.outbox if m.to == contact_email and "set-password?token=" in m.text)
    token = mail.text.split("set-password?token=")[1].split()[0]
    assert client.post("/api/auth/set-password", json={"token": token, "password": "member-password-123"}).status_code == 204
    r = client.post("/api/auth/login", json={"email": sign_in_email, "password": "member-password-123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def items_by_key(client, headers, path="/api/me/onboarding"):
    return {i["key"]: i for i in client.get(path, headers=headers).json()}


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (0, 102, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_me_tells_everyone_their_role(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert me["role_key"] == "founder_lead_developer" and me["role_title"] == "Founder & Lead Developer"
    assert me["onboarding_complete"] is True

    _, member = hire(client, admin, "Operations & HR Administrator")
    me = client.get("/api/auth/me", headers=member).json()
    assert me["role_key"] == "operations_hr" and me["role_title"] == "Operations & HR Administrator"
    assert me["onboarding_total"] == 9 and me["onboarding_done"] == 0 and me["onboarding_complete"] is False
    profile = client.get("/api/me/profile", headers=member).json()
    assert profile["role_title"] == "Operations & HR Administrator"


def test_member_does_every_step_in_the_hub_then_onboarding_is_complete(client, admin):
    person, member = hire(client, admin, "Content & Communications")
    items = items_by_key(client, member)
    assert list(items) == [
        "agreement_signed",
        "profile_photo",
        "two_factor",
        "banking_captured",
        "mailbox_ready",
        "channel_joined",
        "standards_read",
        "brand_kit_read",
        "first_task",
    ]
    assert items["standards_read"]["item"] == "Read the brand and posting rules"
    assert items["profile_photo"]["who"] == "auto" and items["profile_photo"]["action"] == "photo"
    assert items["brand_kit_read"]["who"] == "member" and items["brand_kit_read"]["action"] == "brand_kit"
    assert items["agreement_signed"]["who"] == "founder"

    # A step the founder confirms cannot be ticked by the member.
    assert (
        client.patch(f"/api/me/onboarding/{items['agreement_signed']['id']}", headers=member, json={"done": True}).status_code
        == 403
    )

    # Photo: ticks itself, and can be downloaded as a JPEG for Zoho Mail.
    r = client.put("/api/me/avatar", headers=member, files={"file": ("me.png", png(), "image/png")})
    assert r.status_code == 200
    jpg = client.get("/api/me/avatar.jpg", headers=member)
    assert jpg.status_code == 200 and jpg.headers["content-type"] == "image/jpeg" and jpg.content[:3] == b"\xff\xd8\xff"

    # Two-factor, turned on in the Team Hub by the member.
    setup = client.post("/api/auth/2fa/setup", headers=member, json={"password": "member-password-123"})
    assert setup.status_code == 200 and setup.json()["qr_svg"].startswith("data:image/svg+xml")
    assert client.post("/api/auth/2fa/enable", headers=member, json={"code": "000000"}).status_code == 400
    code = pyotp.TOTP(setup.json()["secret"]).now()
    assert client.post("/api/auth/2fa/enable", headers=member, json={"code": code}).status_code == 204
    assert client.get("/api/auth/me", headers=member).json()["totp_enabled"] is True

    # Banking, from the checklist.
    assert client.put("/api/me/sensitive", headers=member, json=BANK).status_code == 204

    items = items_by_key(client, member)
    assert all(items[k]["done"] for k in ("profile_photo", "two_factor", "banking_captured"))

    # Reading steps the member ticks.
    for key in ("mailbox_ready", "channel_joined", "standards_read", "brand_kit_read"):
        assert client.patch(f"/api/me/onboarding/{items[key]['id']}", headers=member, json={"done": True}).status_code == 200

    # The founder's parts: the signed agreement and the first Task Order.
    up = client.post(
        f"/api/people/{person['id']}/documents?kind=agreement", headers=admin, files={"file": ("a.pdf", PDF, "application/pdf")}
    )
    assert up.status_code == 201
    assert client.get(f"/api/people/{person['id']}", headers=admin).json()["status"] == "agreement_signed"
    dash = client.get("/api/dashboard", headers=admin).json()["team_onboarding"]
    assert dash["team"] == 1 and dash["fully_onboarded"] == 0
    assert dash["members"][0]["done"] == 8 and dash["members"][0]["total"] == 9
    assert dash["members"][0]["next_step"] == "First Task Order assigned"

    order = {
        "person_id": person["id"],
        "title": "Post plan",
        "deliverable": "Week 1 posts",
        "fee_cents": 10_000,
        "due_on": "2099-01-31",
    }
    assert client.post("/api/task-orders", headers=admin, json=order).status_code == 201

    # Every step done: the stage follows, the founder's count matches and Onboarding is finished.
    assert client.get(f"/api/people/{person['id']}", headers=admin).json()["status"] == "onboarded"
    me = client.get("/api/auth/me", headers=member).json()
    assert me["onboarding_complete"] is True and me["onboarding_done"] == me["onboarding_total"] == 9
    dash = client.get("/api/dashboard", headers=admin).json()
    assert dash["team_onboarding"]["fully_onboarded"] == 1 and dash["people_by_status"] == {"onboarded": 1}
    assert dash["team_onboarding"]["members"][0]["complete"] is True

    # The founder un-ticking a step reopens it and the stage moves back.
    founder_items = items_by_key(client, admin, f"/api/people/{person['id']}/onboarding")
    r = client.patch(f"/api/onboarding/{founder_items['first_task']['id']}", headers=admin, json={"done": False})
    assert r.status_code == 200
    assert client.get(f"/api/people/{person['id']}", headers=admin).json()["status"] == "agreement_signed"
    assert client.get("/api/dashboard", headers=admin).json()["team_onboarding"]["fully_onboarded"] == 0


def test_developer_shares_github_username(client, admin):
    person, member = hire(client, admin, "Junior Developer")
    assert client.put("/api/me/github", headers=member, json={"username": "bad--name"}).status_code == 422
    r = client.put("/api/me/github", headers=member, json={"username": "@lerato-dev"})
    assert r.status_code == 200 and r.json()["github_username"] == "lerato-dev"
    assert items_by_key(client, member)["github_username"]["done"] is True
    assert client.get(f"/api/people/{person['id']}", headers=admin).json()["github_username"] == "lerato-dev"


def test_mark_as_onboarded_confirms_open_steps(client, admin):
    person, _ = hire(client, admin, "Business Development & Finance Analysis")
    assert client.post(f"/api/people/{person['id']}/stage", headers=admin, json={"stage": "agreement_signed"}).status_code == 200
    assert client.post(f"/api/people/{person['id']}/stage", headers=admin, json={"stage": "onboarded"}).status_code == 200
    items = client.get(f"/api/people/{person['id']}/onboarding", headers=admin).json()
    assert items and all(i["done"] for i in items)
    assert client.get("/api/dashboard", headers=admin).json()["team_onboarding"]["fully_onboarded"] == 1


def test_founder_changes_a_role_and_the_checklist_follows(client, admin):
    person, member = hire(client, admin, "Junior Developer")
    channel = items_by_key(client, member)["channel_joined"]
    client.patch(f"/api/me/onboarding/{channel['id']}", headers=member, json={"done": True})

    r = client.patch(f"/api/people/{person['id']}", headers=admin, json={"role_key": "content_communications"})
    assert r.status_code == 200 and r.json()["role_title"] == "Content & Communications"
    keys = items_by_key(client, member)
    assert "github_username" not in keys and "brand_kit_read" in keys
    assert keys["channel_joined"]["done"] is True  # work already done is kept
    assert keys["standards_read"]["item"] == "Read the brand and posting rules"
    assert client.patch(f"/api/people/{person['id']}", headers=admin, json={"role_key": "astronaut"}).status_code == 422


def test_team_members_turn_two_factor_off_with_password_and_code(client, admin):
    _, member = hire(client, admin, "Operations & HR Administrator")
    secret = client.post("/api/auth/2fa/setup", headers=member, json={"password": "member-password-123"}).json()["secret"]
    client.post("/api/auth/2fa/enable", headers=member, json={"code": pyotp.TOTP(secret).now()})
    assert client.post("/api/auth/2fa/setup", headers=member, json={"password": "member-password-123"}).status_code == 409
    wrong = client.post("/api/auth/2fa/disable", headers=member, json={"code": pyotp.TOTP(secret).now(), "password": "nope"})
    assert wrong.status_code == 400
    ok = client.post(
        "/api/auth/2fa/disable", headers=member, json={"code": pyotp.TOTP(secret).now(), "password": "member-password-123"}
    )
    assert ok.status_code == 204
    assert client.get("/api/auth/me", headers=member).json()["totp_enabled"] is False
    # Signing in needs only the password again.
    r = client.post("/api/auth/login", json={"email": "lerato@saxsprojects.co.za", "password": "member-password-123"})
    assert r.status_code == 200


def test_members_still_see_only_their_own_data(client, admin):
    _, member = hire(client, admin, "Operations & HR Administrator")
    assert client.get("/api/dashboard", headers=member).status_code == 403
    assert client.get("/api/people", headers=member).status_code == 403


def test_turning_two_factor_on_needs_the_password(client, admin):
    """A stolen session alone can't add the thief's phone and lock the owner out."""
    _, member = hire(client, admin, "Content & Communications")
    assert client.post("/api/auth/2fa/setup", headers=member, json={"password": "guess"}).status_code == 400
    assert client.post("/api/auth/2fa/setup", headers=member, json={}).status_code == 422
    # Without a setup there is nothing to confirm a code against.
    assert client.post("/api/auth/2fa/enable", headers=member, json={"code": "123456"}).status_code == 409
    assert client.get("/api/auth/me", headers=member).json()["totp_enabled"] is False


def test_two_factor_screens_stop_password_guessing(client, admin):
    _, member = hire(client, admin, "Junior Developer")
    codes = [client.post("/api/auth/2fa/setup", headers=member, json={"password": f"guess-{i}"}).status_code for i in range(12)]
    assert codes[0] == 400 and codes[-1] == 429
    # The right password is refused too while the account is cooling down.
    assert client.post("/api/auth/2fa/setup", headers=member, json={"password": "member-password-123"}).status_code == 429


def test_guessing_on_the_two_factor_screen_never_locks_the_owner_out_of_signing_in(client, admin):
    _, member = hire(client, admin, "Junior Developer")
    for i in range(15):
        client.post("/api/auth/2fa/setup", headers=member, json={"password": f"guess-{i}"})
    r = client.post("/api/auth/login", json={"email": "lerato@saxsprojects.co.za", "password": "member-password-123"})
    assert r.status_code == 200


def test_a_two_factor_lock_is_logged_once_not_on_every_blocked_try(client, admin):
    _, member = hire(client, admin, "Junior Developer")
    for i in range(25):
        client.post("/api/auth/2fa/setup", headers=member, json={"password": f"guess-{i}"})
    entries = client.get("/api/audit", headers=admin, params={"limit": 200}).json()
    rows = entries["items"] if isinstance(entries, dict) else entries
    assert sum(1 for e in rows if e["action"] == "auth.2fa_change_locked") == 1
