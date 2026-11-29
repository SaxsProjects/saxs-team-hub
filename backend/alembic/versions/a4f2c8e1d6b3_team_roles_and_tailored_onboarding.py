"""Team roles and role-tailored onboarding.

Adds people.role_key (from the offer they accepted) and people.github_username, then brings existing
checklists in line with the new rules:
- a person whose checklist is already complete is marked onboarded (the stage now follows the checklist);
- a checklist still in progress gets its role's steps added (steps already done are kept);
- the two-factor step now means two-factor is on in the Team Hub, so it reopens where it is not.

Rows are only added or updated, never deleted. The role names and steps are copied here as they were at
this revision, so later changes to app/roles.py do not change what this migration does.

Revision ID: a4f2c8e1d6b3
Revises: c5d1e7f3a9b2
"""

import re
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "a4f2c8e1d6b3"
down_revision: str | Sequence[str] | None = "c5d1e7f3a9b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TITLES = {
    "junior_developer": "Junior Developer",
    "operations_hr": "Operations & HR Administrator",
    "business_development_finance": "Business Development & Finance Analysis",
    "content_communications": "Content & Communications",
}
TEAM_STAGES = ("accepted", "agreement_signed", "onboarded")

# (key, label, who) as in app/roles.py at this revision.
COMMON_HEAD = [
    ("agreement_signed", "Contractor agreement signed", "founder"),
    ("profile_photo", "Add your profile photo", "auto"),
    ("two_factor", "Turn on two-factor authentication", "auto"),
    ("banking_captured", "Add your banking details (stored encrypted)", "auto"),
]
MAILBOX = ("mailbox_ready", "Set up your SaxsProjects mailbox (photo and email signature)", "member")
CHANNEL = ("channel_joined", "Join the team channel and say hello", "member")
FIRST_TASK = ("first_task", "First Task Order assigned", "auto")
ROLE_STEPS = {
    "junior_developer": [
        ("github_username", "Share your GitHub username", "auto"),
        ("github_invited", "GitHub organisation invitation accepted (least-privilege access)", "founder"),
        ("standards_read", "Read the coding and security standards", "member"),
    ],
    "operations_hr": [
        ("standards_read", "Read the POPIA and confidentiality rules", "member"),
        ("records_read", "Learn how team records are kept (offers, onboarding, documents)", "member"),
    ],
    "business_development_finance": [
        ("standards_read", "Read the sales, pricing and POPIA rules", "member"),
        ("outreach_read", "Read the outreach playbook (pitch, free health check, follow-ups)", "member"),
    ],
    "content_communications": [
        ("standards_read", "Read the brand and posting rules", "member"),
        ("brand_kit_read", "Get to know the brand kit (logo, colours, fonts)", "member"),
    ],
}
GENERAL = [("standards_read", "Read the team standards", "member")]


def _words(text: str) -> str:
    return re.sub(r"[^a-z]+", " ", text.lower().replace("&", " and ")).strip()


def role_key_for_title(title: str | None) -> str | None:
    if not title:
        return None
    words = _words(title)
    for key, name in TITLES.items():
        if words == _words(name):
            return key
    padded = f" {words} "
    if "developer" in padded or " engineer " in padded:
        return "junior_developer"
    if " operations " in padded or " hr " in padded or " human resources " in padded:
        return "operations_hr"
    if " business development " in padded or " finance " in padded or " sales " in padded:
        return "business_development_finance"
    if " content " in padded or " communications " in padded or " marketing " in padded or " social media " in padded:
        return "content_communications"
    return None


def checklist(role_key: str | None, sign_in_email: str) -> list[tuple[str, str, str]]:
    steps = list(COMMON_HEAD)
    if sign_in_email.lower().endswith("@saxsprojects.co.za"):
        steps.append(MAILBOX)
    steps.append(CHANNEL)
    steps.extend(ROLE_STEPS.get(role_key or "", GENERAL))
    steps.append(FIRST_TASK)
    return steps


people = sa.table(
    "people",
    sa.column("id", sa.Integer),
    sa.column("email", sa.String),
    sa.column("login_email", sa.String),
    sa.column("status", sa.String),
    sa.column("sensitive_enc", sa.Text),
    sa.column("role_key", sa.String),
)
offers = sa.table(
    "offers",
    sa.column("id", sa.Integer),
    sa.column("person_id", sa.Integer),
    sa.column("role", sa.String),
    sa.column("status", sa.String),
)
items_t = sa.table(
    "onboarding_items",
    sa.column("id", sa.Integer),
    sa.column("person_id", sa.Integer),
    sa.column("key", sa.String),
    sa.column("item", sa.String),
    sa.column("position", sa.Integer),
    sa.column("member_can_complete", sa.Boolean),
    sa.column("done", sa.Boolean),
    sa.column("done_at", sa.DateTime(timezone=True)),
)
users = sa.table(
    "users",
    sa.column("person_id", sa.Integer),
    sa.column("role", sa.String),
    sa.column("totp_enabled", sa.Boolean),
    sa.column("avatar_updated_at", sa.DateTime(timezone=True)),
)
task_orders = sa.table("task_orders", sa.column("id", sa.Integer), sa.column("person_id", sa.Integer))
audit_log = sa.table(
    "audit_log",
    sa.column("actor", sa.String),
    sa.column("action", sa.String),
    sa.column("entity", sa.String),
    sa.column("entity_id", sa.Integer),
    sa.column("before", sa.JSON),
    sa.column("after", sa.JSON),
    sa.column("at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    with op.batch_alter_table("people") as batch:
        batch.add_column(sa.Column("role_key", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("github_username", sa.String(length=39), nullable=True))

    conn = op.get_bind()
    now = datetime.now(UTC)
    actor = "system (roles update)"

    # 1. Each person's role, from their most recent offer that was not revoked.
    for person_id, title in conn.execute(
        sa.select(offers.c.person_id, offers.c.role).where(offers.c.status != "revoked").order_by(offers.c.id)
    ):
        key = role_key_for_title(title)
        if key:
            conn.execute(sa.update(people).where(people.c.id == person_id).values(role_key=key))

    # 2. Checklists of people on the team.
    for p in conn.execute(sa.select(people).where(people.c.status.in_(TEAM_STAGES))).mappings().all():
        rows = conn.execute(sa.select(items_t).where(items_t.c.person_id == p["id"])).mappings().all()
        if not rows:
            continue
        user = conn.execute(sa.select(users).where(users.c.person_id == p["id"], users.c.role == "member")).mappings().first()
        complete = all(r["done"] for r in rows)
        if not complete:
            items = {r["key"]: dict(r) for r in rows}
            if "two_factor" in items and items["two_factor"]["done"] and not (user and user["totp_enabled"]):
                conn.execute(sa.update(items_t).where(items_t.c.id == items["two_factor"]["id"]).values(done=False, done_at=None))
                items["two_factor"]["done"] = False
            auto = {
                "profile_photo": bool(user and user["avatar_updated_at"]),
                "two_factor": bool(user and user["totp_enabled"]),
                "banking_captured": bool(p["sensitive_enc"]),
                "github_username": False,
                "first_task": conn.execute(sa.select(task_orders.c.id).where(task_orders.c.person_id == p["id"]).limit(1)).first()
                is not None,
            }
            steps = checklist(p["role_key"], p["login_email"] or p["email"] or "")
            wanted = [k for k, _, _ in steps]
            for position, (key, label, who) in enumerate(steps, start=1):
                if key in items:
                    values = {"position": position}
                    if not items[key]["done"]:
                        values |= {"item": label, "member_can_complete": who == "member"}
                    conn.execute(sa.update(items_t).where(items_t.c.id == items[key]["id"]).values(**values))
                else:
                    done = who == "auto" and auto.get(key, False)
                    conn.execute(
                        sa.insert(items_t).values(
                            person_id=p["id"],
                            key=key,
                            item=label,
                            position=position,
                            member_can_complete=who == "member",
                            done=done,
                            done_at=now if done else None,
                        )
                    )
                    items[key] = {"key": key, "done": done}
            extra = len(steps)
            for key, row in items.items():
                if key not in wanted and "id" in row:
                    extra += 1
                    conn.execute(sa.update(items_t).where(items_t.c.id == row["id"]).values(position=extra))
            complete = all(r["done"] for r in items.values())
            agreement_done = items.get("agreement_signed", {}).get("done", False)
        else:
            agreement_done = True

        # 3. The stage follows the checklist.
        stage = "onboarded" if complete else ("agreement_signed" if agreement_done else "accepted")
        if stage != p["status"]:
            conn.execute(sa.update(people).where(people.c.id == p["id"]).values(status=stage))
            conn.execute(
                sa.insert(audit_log).values(
                    actor=actor,
                    action="person.stage",
                    entity="person",
                    entity_id=p["id"],
                    before={"stage": p["status"]},
                    after={"stage": stage},
                    at=now,
                )
            )


def downgrade() -> None:
    with op.batch_alter_table("people") as batch:
        batch.drop_column("github_username")
        batch.drop_column("role_key")
