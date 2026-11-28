"""Team members who sign in with a company address but read their personal email."""

from app import emailer

from .conftest import ADMIN_EMAIL, PDF, accept, link_token

PERSONAL = "pfano.personal@example.com"
COMPANY = "pfano@saxsprojects.co.za"


def make_offer(client, admin, *, email=PERSONAL, login_email=COMPANY, name="Pfano Muvhango"):
    body = {"full_name": name, "email": email}
    if login_email is not None:
        body["login_email"] = login_email
    r = client.post("/api/people", headers=admin, json=body)
    assert r.status_code == 201, r.text
    person = r.json()
    offer = client.post(
        "/api/offers", headers=admin, json={"person_id": person["id"], "role": "Junior Developer", "deadline": "2099-12-31"}
    ).json()
    client.post(f"/api/offers/{offer['id']}/pdf", headers=admin, files={"file": ("offer.pdf", PDF, "application/pdf")})
    r = client.post(f"/api/offers/{offer['id']}/send", headers=admin)
    assert r.status_code == 200, r.text
    return person, link_token(r.json()["offer_link"])


def set_password_from(mail_text: str, client, password: str) -> None:
    token = mail_text.split("set-password?token=")[1].split()[0]
    assert client.post("/api/auth/set-password", json={"token": token, "password": password}).status_code == 204


def test_offer_goes_to_personal_email_and_says_how_they_will_sign_in(client, admin):
    person, _ = make_offer(client, admin)
    assert person["email"] == PERSONAL
    assert person["login_email"] == COMPANY
    assert person["sign_in_email"] == COMPANY
    offer_mail = [m for m in emailer.outbox if "would like to offer you" in m.text]
    assert [m.to for m in offer_mail] == [PERSONAL]
    assert f"You will sign in to the Team Hub with: {COMPANY}" in offer_mail[0].text


def test_accepting_creates_the_account_on_the_company_email_and_mails_the_personal_one(client, admin):
    _, token = make_offer(client, admin)
    assert accept(client, token, "Pfano Muvhango").status_code == 200

    welcome = next(m for m in emailer.outbox if "set-password?token=" in m.text)
    assert welcome.to == PERSONAL
    assert f"You sign in with: {COMPANY}" in welcome.text
    set_password_from(welcome.text, client, "a-long-member-password-1")

    r = client.post("/api/auth/login", json={"email": COMPANY, "password": "a-long-member-password-1"})
    assert r.status_code == 200, r.text
    # The personal address is not a sign-in name.
    assert client.post("/api/auth/login", json={"email": PERSONAL, "password": "a-long-member-password-1"}).status_code == 401


def test_password_reset_for_a_company_sign_in_is_mailed_to_the_personal_email(client, admin):
    _, token = make_offer(client, admin)
    accept(client, token, "Pfano Muvhango")
    emailer.outbox.clear()
    assert client.post("/api/auth/forgot-password", json={"email": COMPANY}).status_code == 204
    [mail] = [m for m in emailer.outbox if "reset-password?token=" in m.text]
    assert mail.to == PERSONAL
    assert COMPANY in mail.text


def test_without_a_sign_in_email_they_sign_in_with_their_personal_email(client, admin):
    person, token = make_offer(client, admin, email="thembi.personal@example.com", login_email=None, name="Thembi Tambani")
    assert person["login_email"] is None
    assert person["sign_in_email"] == "thembi.personal@example.com"
    accept(client, token, "Thembi Tambani")
    welcome = next(m for m in emailer.outbox if "set-password?token=" in m.text)
    assert welcome.to == "thembi.personal@example.com"
    set_password_from(welcome.text, client, "another-long-password-2")
    r = client.post("/api/auth/login", json={"email": "thembi.personal@example.com", "password": "another-long-password-2"})
    assert r.status_code == 200, r.text


def test_a_sign_in_email_cannot_be_shared_or_taken_from_the_founder(client, admin):
    make_offer(client, admin)
    r = client.post(
        "/api/people", headers=admin, json={"full_name": "Someone Else", "email": "else@example.com", "login_email": COMPANY}
    )
    assert r.status_code == 409
    r = client.post(
        "/api/people", headers=admin, json={"full_name": "Someone Else", "email": "else@example.com", "login_email": ADMIN_EMAIL}
    )
    assert r.status_code == 409
    # The same address as the contact email simply means "sign in with the contact email".
    r = client.post(
        "/api/people",
        headers=admin,
        json={"full_name": "Same Mail", "email": "same@example.com", "login_email": "SAME@example.com"},
    )
    assert r.status_code == 201 and r.json()["login_email"] is None


def test_changing_the_sign_in_email_later_moves_the_account(client, admin):
    person, token = make_offer(client, admin)
    accept(client, token, "Pfano Muvhango")
    welcome = next(m for m in emailer.outbox if "set-password?token=" in m.text)
    set_password_from(welcome.text, client, "a-long-member-password-1")

    r = client.patch(f"/api/people/{person['id']}", headers=admin, json={"login_email": "pfano.m@saxsprojects.co.za"})
    assert r.status_code == 200, r.text
    assert r.json()["sign_in_email"] == "pfano.m@saxsprojects.co.za"
    assert (
        client.post(
            "/api/auth/login", json={"email": "pfano.m@saxsprojects.co.za", "password": "a-long-member-password-1"}
        ).status_code
        == 200
    )
    assert client.post("/api/auth/login", json={"email": COMPANY, "password": "a-long-member-password-1"}).status_code == 401

    # Clearing it moves them back to their contact email.
    r = client.patch(f"/api/people/{person['id']}", headers=admin, json={"login_email": None})
    assert r.status_code == 200 and r.json()["sign_in_email"] == PERSONAL


def test_resent_invite_goes_to_the_personal_email(client, admin):
    person, token = make_offer(client, admin)
    accept(client, token, "Pfano Muvhango")
    emailer.outbox.clear()
    assert client.post(f"/api/people/{person['id']}/invite", headers=admin).status_code == 204
    [mail] = emailer.outbox
    assert mail.to == PERSONAL
    assert f"You sign in with: {COMPANY}" in mail.text


def test_password_pages_have_a_show_hide_eye_allowed_by_the_csp(client):
    import base64
    import hashlib
    import re

    r = client.get("/set-password?token=whatever")
    html = r.text
    assert html.count('class="pw-eye"') == 2
    assert 'data-for="pw"' in html and 'data-for="pw2"' in html
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    csp = r.headers["content-security-policy"]
    assert f"script-src 'sha256-{digest}'" in csp
    assert "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]
    assert "default-src 'none'" in csp


def test_offer_email_and_page_say_respond_before_midnight(client, admin):
    _, token = make_offer(client, admin)
    offer_mail = next(m for m in emailer.outbox if "would like to offer you" in m.text)
    assert "Please respond before midnight (South African time) on 31 December 2099." in offer_mail.text
    page = client.get(f"/offer/{token}").text
    assert "Respond before" in page and "midnight (South African time) on 31 December 2099" in page
    assert "Read the full offer (PDF)" in page
