"""White-label step 3: features another business can switch off."""

from datetime import date, timedelta

import pytest

from app.config import Settings


@pytest.fixture
def features_off(monkeypatch):
    s = Settings(feature_proposals=False, feature_integrations=False, feature_volunteer_tasks=False)
    for target in ("app.deps.get_settings", "app.routers.task_orders.get_settings", "app.routers.branding.get_settings"):
        monkeypatch.setattr(target, lambda: s)
    return s


def test_everything_is_on_by_default(client, admin):
    assert client.get("/api/public/branding").json()["features"] == {
        "proposals": True,
        "integrations": True,
        "volunteer_tasks": True,
    }
    assert client.get("/api/proposals", headers=admin).status_code == 200
    assert client.get("/api/api-keys", headers=admin).status_code == 200


def test_switched_off_features_answer_404(features_off, client, admin):
    assert client.get("/api/public/branding").json()["features"] == {
        "proposals": False,
        "integrations": False,
        "volunteer_tasks": False,
    }
    assert client.get("/api/proposals", headers=admin).status_code == 404
    assert client.get("/api/api-keys", headers=admin).status_code == 404
    assert client.get("/api/integrations/v1/clients", headers={"X-Api-Key": "x"}).status_code == 404


def test_no_fee_task_orders_refused_when_volunteer_tasks_are_off(features_off, client, admin, team):
    body = {
        "person_id": team[0]["id"],
        "title": "Fix the footer",
        "deliverable": "A footer that fits on phones",
        "fee_cents": 0,
        "due_on": str(date.today() + timedelta(days=7)),
    }
    r = client.post("/api/task-orders", headers=admin, json=body)
    assert r.status_code == 400 and "volunteer" in r.json()["detail"]
    assert client.post("/api/task-orders", headers=admin, json={**body, "fee_cents": 45000}).status_code == 201
