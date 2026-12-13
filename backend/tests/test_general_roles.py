"""White-label step 2: the general role set (Owner, Manager, Staff) for any other business."""

import pytest

from app.config import Settings
from app.roles import checklist_for, founder_key, member_roles, owner_name, role_key_for_title
from tests.test_roles_onboarding import hire, items_by_key


@pytest.fixture
def general(monkeypatch):
    s = Settings(role_set="general", owner_name="Naledi Khumalo")
    monkeypatch.setattr("app.roles.get_settings", lambda: s)
    return s


def test_saxsprojects_roles_stay_the_default():
    assert founder_key() == "founder_lead_developer"
    assert "junior_developer" in member_roles() and "staff" not in member_roles()
    assert owner_name() == "Phathutshedzo Mamagau"


def test_general_roles(general):
    assert founder_key() == "owner"
    assert member_roles() == ("manager", "staff")
    assert owner_name() == "Naledi Khumalo"


@pytest.mark.parametrize(
    "title,key",
    [
        ("Manager", "manager"),
        ("Shop Supervisor", "manager"),
        ("Head chef", "manager"),
        ("Staff", "staff"),
        ("Hairdresser", "staff"),
        ("Junior Developer", "staff"),  # SaxsProjects titles mean nothing here
    ],
)
def test_general_offer_titles(general, title, key):
    assert role_key_for_title(title) == key


def test_general_checklists_skip_the_saxsprojects_mailbox(general):
    manager = [s.key for s in checklist_for("manager", "someone@saxsprojects.co.za")]
    staff = [s.key for s in checklist_for("staff", "someone@saxsprojects.co.za")]
    assert "mailbox_ready" not in manager and "mailbox_ready" not in staff
    assert "records_read" in manager and "records_read" not in staff
    assert manager[-1] == staff[-1] == "first_task"


def test_general_team_hub_end_to_end(general, client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert me["role_key"] == "owner" and me["role_title"] == "Owner" and me["full_name"] == "Naledi Khumalo"

    person, member = hire(client, admin, "Salon Manager")
    me = client.get("/api/auth/me", headers=member).json()
    assert me["role_key"] == "manager" and me["role_title"] == "Manager"
    assert "mailbox_ready" not in items_by_key(client, member)
    # Managers see the team's onboarding, but not the business numbers.
    assert client.get("/api/team/onboarding", headers=member).status_code == 200

    # The owner can only pick general roles.
    bad = client.patch(f"/api/people/{person['id']}", headers=admin, json={"role_key": "junior_developer"})
    assert bad.status_code == 422
    ok = client.patch(f"/api/people/{person['id']}", headers=admin, json={"role_key": "staff"})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/team/onboarding", headers=member).status_code == 403
