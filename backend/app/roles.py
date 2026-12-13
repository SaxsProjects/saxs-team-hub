"""Team roles: what each person does, their tailored onboarding checklist and which team tools they may use.

A team member's role comes from the offer they accepted (offer.role is free text, matched here to a role key);
the founder can change it on their profile. The founder's own account is the "Founder & Lead Developer".

Two role sets (the ROLE_SET setting): SaxsProjects' own roles (the default), and general roles (Owner, Manager,
Staff) for any other business that runs its own Team Hub.
"""

import re
from dataclasses import dataclass

from .config import get_settings

FOUNDER = "founder_lead_developer"
JUNIOR_DEVELOPER = "junior_developer"
OPERATIONS_HR = "operations_hr"
BUSINESS_DEVELOPMENT_FINANCE = "business_development_finance"
CONTENT_COMMUNICATIONS = "content_communications"

# General roles, for any other business.
OWNER = "owner"
MANAGER = "manager"
STAFF = "staff"

# Roles a team member (not the founder) can hold, per role set.
SAXSPROJECTS_MEMBER_ROLES = (JUNIOR_DEVELOPER, OPERATIONS_HR, BUSINESS_DEVELOPMENT_FINANCE, CONTENT_COMMUNICATIONS)
GENERAL_MEMBER_ROLES = (MANAGER, STAFF)
ALL_MEMBER_ROLES = SAXSPROJECTS_MEMBER_ROLES + GENERAL_MEMBER_ROLES

TITLES = {
    FOUNDER: "Founder & Lead Developer",
    JUNIOR_DEVELOPER: "Junior Developer",
    OPERATIONS_HR: "Operations & HR Administrator",
    BUSINESS_DEVELOPMENT_FINANCE: "Business Development & Finance Analysis",
    CONTENT_COMMUNICATIONS: "Content & Communications",
    OWNER: "Owner",
    MANAGER: "Manager",
    STAFF: "Staff",
}


def general_roles() -> bool:
    return get_settings().role_set == "general"


def founder_key() -> str:
    """The role of the business owner's own account."""
    return OWNER if general_roles() else FOUNDER


def member_roles() -> tuple[str, ...]:
    """The roles a team member can hold in this Team Hub."""
    return GENERAL_MEMBER_ROLES if general_roles() else SAXSPROJECTS_MEMBER_ROLES


def owner_name() -> str | None:
    """The name shown for the owner's account, which has no person record (the OWNER_NAME setting)."""
    name = get_settings().owner_name.strip()
    if name:
        return name
    return None if general_roles() else "Phathutshedzo Mamagau"


def role_title(key: str | None) -> str | None:
    return TITLES.get(key or "")


def _words(text: str) -> str:
    return re.sub(r"[^a-z]+", " ", text.lower().replace("&", " and ")).strip()


def role_key_for_title(title: str | None) -> str | None:
    """The role key for an offer's role text, e.g. "Operations & HR Administrator" -> operations_hr."""
    if not title:
        return None
    words = _words(title)
    for key in member_roles():
        if words == _words(TITLES[key]):
            return key
    padded = f" {words} "
    if general_roles():
        if any(f" {w} " in padded for w in ("manager", "supervisor", "head", "lead", "team leader")):
            return MANAGER
        return STAFF
    if "developer" in padded or " engineer " in padded:
        return JUNIOR_DEVELOPER
    if " operations " in padded or " hr " in padded or " human resources " in padded:
        return OPERATIONS_HR
    if " business development " in padded or " finance " in padded or " sales " in padded:
        return BUSINESS_DEVELOPMENT_FINANCE
    if " content " in padded or " communications " in padded or " marketing " in padded or " social media " in padded:
        return CONTENT_COMMUNICATIONS
    return None


# ---- Onboarding checklists ----------------------------------------------------------------------
#
# who:    "member"  - the team member ticks it once done (e.g. after reading something in the checklist)
#         "founder" - the founder confirms it
#         "auto"    - ticks itself when the member does it in the Team Hub (photo, two-factor, banking, ...)
# action: what the checklist lets the member do right there (the frontend shows the matching form or reading).


@dataclass(frozen=True)
class Step:
    key: str
    label: str
    who: str  # member | founder | auto
    # photo | two_factor | banking | github_username | read | brand_kit | mailbox | tick | documents | task_orders | none
    action: str


AGREEMENT = Step("agreement_signed", "Contractor agreement signed", "founder", "documents")
PHOTO = Step("profile_photo", "Add your profile photo", "auto", "photo")
TWO_FACTOR = Step("two_factor", "Turn on two-factor authentication", "auto", "two_factor")
BANKING = Step("banking_captured", "Add your banking details (stored encrypted)", "auto", "banking")
MAILBOX = Step("mailbox_ready", "Set up your SaxsProjects mailbox (photo and email signature)", "member", "mailbox")
CHANNEL = Step("channel_joined", "Join the team channel and say hello", "member", "tick")
FIRST_TASK = Step("first_task", "First Task Order assigned", "auto", "task_orders")

ROLE_STEPS: dict[str, tuple[Step, ...]] = {
    JUNIOR_DEVELOPER: (
        Step("github_username", "Share your GitHub username", "auto", "github_username"),
        Step("github_invited", "GitHub organisation invitation accepted (least-privilege access)", "founder", "none"),
        Step("standards_read", "Read the coding and security standards", "member", "read"),
    ),
    OPERATIONS_HR: (
        Step("standards_read", "Read the POPIA and confidentiality rules", "member", "read"),
        Step("records_read", "Learn how team records are kept (offers, onboarding, documents)", "member", "read"),
    ),
    BUSINESS_DEVELOPMENT_FINANCE: (
        Step("standards_read", "Read the sales, pricing and POPIA rules", "member", "read"),
        Step("outreach_read", "Read the outreach playbook (pitch, free health check, follow-ups)", "member", "read"),
    ),
    CONTENT_COMMUNICATIONS: (
        Step("standards_read", "Read the brand and posting rules", "member", "read"),
        Step("brand_kit_read", "Get to know the brand kit (logo, colours, fonts)", "member", "brand_kit"),
    ),
}
ROLE_STEPS[MANAGER] = (
    Step("standards_read", "Read the team standards", "member", "read"),
    Step("records_read", "Learn how team records are kept (onboarding and documents)", "member", "read"),
)
ROLE_STEPS[STAFF] = (Step("standards_read", "Read the team standards", "member", "read"),)
# Before a role is known: the general steps every team member does.
GENERAL_STEPS = (Step("standards_read", "Read the team standards", "member", "read"),)

COMPANY_MAIL_DOMAIN = "@saxsprojects.co.za"


def checklist_for(role_key: str | None, sign_in_email: str | None = None) -> list[Step]:
    """The ordered onboarding checklist for a role. The mailbox step only applies to SaxsProjects mailboxes."""
    steps = [AGREEMENT, PHOTO, TWO_FACTOR, BANKING]
    if not general_roles() and (sign_in_email or "").lower().endswith(COMPANY_MAIL_DOMAIN):
        steps.append(MAILBOX)
    steps.append(CHANNEL)
    steps.extend(ROLE_STEPS.get(role_key or "", GENERAL_STEPS))
    steps.append(FIRST_TASK)
    return steps


# Steps from older checklists, and their behaviour, so rows created before roles existed still work.
_LEGACY = {
    "github_invited": Step("github_invited", "GitHub account invited to the SaxsProjects organisation", "founder", "none"),
}


def step_for(key: str, role_key: str | None = None) -> Step | None:
    for step in [AGREEMENT, PHOTO, TWO_FACTOR, BANKING, MAILBOX, CHANNEL, FIRST_TASK, *ROLE_STEPS.get(role_key or "", ())]:
        if step.key == key:
            return step
    for steps in ROLE_STEPS.values():
        for step in steps:
            if step.key == key:
                return step
    return _LEGACY.get(key) or next((s for s in GENERAL_STEPS if s.key == key), None)
