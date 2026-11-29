"""Team roles: what each person does, their tailored onboarding checklist and which team tools they may use.

A team member's role comes from the offer they accepted (offer.role is free text, matched here to a role key);
the founder can change it on their profile. The founder's own account is the "Founder & Lead Developer".
"""

import re
from dataclasses import dataclass

FOUNDER = "founder_lead_developer"
JUNIOR_DEVELOPER = "junior_developer"
OPERATIONS_HR = "operations_hr"
BUSINESS_DEVELOPMENT_FINANCE = "business_development_finance"
CONTENT_COMMUNICATIONS = "content_communications"

# Roles a team member (not the founder) can hold.
MEMBER_ROLES = (JUNIOR_DEVELOPER, OPERATIONS_HR, BUSINESS_DEVELOPMENT_FINANCE, CONTENT_COMMUNICATIONS)

TITLES = {
    FOUNDER: "Founder & Lead Developer",
    JUNIOR_DEVELOPER: "Junior Developer",
    OPERATIONS_HR: "Operations & HR Administrator",
    BUSINESS_DEVELOPMENT_FINANCE: "Business Development & Finance Analysis",
    CONTENT_COMMUNICATIONS: "Content & Communications",
}


def role_title(key: str | None) -> str | None:
    return TITLES.get(key or "")


def _words(text: str) -> str:
    return re.sub(r"[^a-z]+", " ", text.lower().replace("&", " and ")).strip()


def role_key_for_title(title: str | None) -> str | None:
    """The role key for an offer's role text, e.g. "Operations & HR Administrator" -> operations_hr."""
    if not title:
        return None
    words = _words(title)
    for key, name in TITLES.items():
        if key != FOUNDER and words == _words(name):
            return key
    padded = f" {words} "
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
# Before a role is known: the general steps every team member does.
GENERAL_STEPS = (Step("standards_read", "Read the team standards", "member", "read"),)

COMPANY_MAIL_DOMAIN = "@saxsprojects.co.za"


def checklist_for(role_key: str | None, sign_in_email: str | None = None) -> list[Step]:
    """The ordered onboarding checklist for a role. The mailbox step only applies to company mailboxes."""
    steps = [AGREEMENT, PHOTO, TWO_FACTOR, BANKING]
    if (sign_in_email or "").lower().endswith(COMPANY_MAIL_DOMAIN):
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
