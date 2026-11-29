"""Role-shared views: Operations & HR see team onboarding; Business Development & Finance see sales totals."""

import json

from .test_roles_onboarding import hire


def test_operations_hr_sees_the_same_team_onboarding_as_the_founder(client, admin):
    _, hr = hire(client, admin, "Operations & HR Administrator")
    hire(
        client, admin, "Junior Developer", name="Sipho Ndlovu", email="sipho@example.com", login_email="sipho@saxsprojects.co.za"
    )

    view = client.get("/api/team/onboarding", headers=hr)
    assert view.status_code == 200
    founder = client.get("/api/dashboard", headers=admin).json()["team_onboarding"]
    assert view.json() == founder  # one source, so the numbers can't disagree
    assert view.json()["team"] == 2
    # Progress only: no contact, banking or pay details.
    text = json.dumps(view.json()).lower()
    assert "@" not in text and "bank" not in text.replace("banking details", "") and "rate" not in text


def test_business_development_sees_sales_totals_matching_the_founder(client, admin):
    _, bd = hire(client, admin, "Business Development & Finance Analysis")
    view = client.get("/api/business/summary", headers=bd)
    assert view.status_code == 200
    body = view.json()
    founder = client.get("/api/dashboard", headers=admin).json()
    assert body["invoices"] == founder["invoices"]
    assert body["received_this_year_cents"] == founder["received_this_year_cents"]
    assert body["quotations_awaiting_answer"] == founder["quotations_awaiting_answer"]
    assert "payouts" not in body  # the team's pay stays with the founder


def test_other_roles_cannot_open_these_views(client, admin):
    _, dev = hire(client, admin, "Junior Developer")
    for path in ("/api/team/onboarding", "/api/business/summary"):
        assert client.get(path, headers=dev).status_code == 403


def test_each_view_is_only_for_its_own_role(client, admin):
    _, hr = hire(client, admin, "Operations & HR Administrator")
    _, bd = hire(
        client,
        admin,
        "Business Development & Finance Analysis",
        name="Thabo Mokoena",
        email="thabo@example.com",
        login_email="thabo@saxsprojects.co.za",
    )
    assert client.get("/api/business/summary", headers=hr).status_code == 403
    assert client.get("/api/team/onboarding", headers=bd).status_code == 403
    assert client.get("/api/team/onboarding", headers=admin).status_code == 200
    assert client.get("/api/business/summary", headers=admin).status_code == 200
