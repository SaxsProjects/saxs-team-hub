import type { Me, RoleKey } from "../api/types";

/** The name shown next to someone's photo (the server sends the owner's name from its OWNER_NAME setting). */
export function displayName(me: Pick<Me, "full_name" | "email" | "role"> | null | undefined): string | undefined {
  return me?.full_name ?? me?.email;
}

/** What each role looks after, and the team tool in their menu. Keys match backend/app/roles.py. */
export interface RoleInfo {
  title: string;
  summary: string;
  focus: string[];
  /** The role's own page in the menu (not for the founder, who has the full business menu). */
  tool?: { label: string; title: string };
}

export const ROLES: Record<RoleKey, RoleInfo> = {
  founder_lead_developer: {
    title: "Founder & Lead Developer",
    summary: "Runs SaxsProjects, leads development and approves work, money and anything published.",
    focus: ["Clients, quotes and invoices", "The team, offers and Task Orders", "Payouts and company records"],
  },
  junior_developer: {
    title: "Junior Developer",
    summary: "Builds and fixes features on SaxsProjects and client projects, through Task Orders.",
    focus: ["Deliver your Task Orders on time", "Branch, pull request and review for every change", "Keep code, secrets and client data safe"],
    tool: { label: "Developer toolkit", title: "Developer toolkit" },
  },
  operations_hr: {
    title: "Operations & HR Administrator",
    summary: "Keeps team records, onboarding and documents in order so the team runs smoothly.",
    focus: ["Team records and documents", "Onboarding new team members", "POPIA: personal information kept safe"],
    tool: { label: "HR toolkit", title: "HR toolkit" },
  },
  business_development_finance: {
    title: "Business Development & Finance Analysis",
    summary: "Finds and follows up new clients, and helps keep track of quotes and money coming in.",
    focus: ["Reach out to businesses that need us", "Follow up leads and report them weekly", "Quotes always come from the founder"],
    tool: { label: "Sales playbook", title: "Sales playbook" },
  },
  content_communications: {
    title: "Content & Communications",
    summary: "Plans and creates SaxsProjects content for social media and the website, ready for approval.",
    focus: ["Plan and create posts and videos", "Keep every post on brand", "Founder approves before anything goes live"],
    tool: { label: "Brand kit", title: "Brand kit" },
  },
  // General roles, for any other business (the server's ROLE_SET=general).
  owner: {
    title: "Owner",
    summary: "Runs the business and approves work, money and anything published.",
    focus: ["The team and their onboarding", "Projects and Task Orders", "Company records"],
  },
  manager: {
    title: "Manager",
    summary: "Leads the team day to day and keeps onboarding and records in order.",
    focus: ["Support the team and check work is done", "Onboarding new team members", "Personal information kept safe"],
  },
  staff: {
    title: "Staff",
    summary: "Does the work in their Task Orders and keeps the team informed.",
    focus: ["Deliver your Task Orders on time", "Ask early when something is unclear", "Keep company and customer information confidential"],
  },
};

const SAXSPROJECTS_MEMBER_ROLES: RoleKey[] = ["junior_developer", "operations_hr", "business_development_finance", "content_communications"];
const GENERAL_MEMBER_ROLES: RoleKey[] = ["manager", "staff"];

/** The business owner's own role (Founder & Lead Developer, or Owner): the full business menu, no toolkit. */
export function isOwnerRole(key: RoleKey | null | undefined): boolean {
  return key === "founder_lead_developer" || key === "owner";
}

/** The roles a team member can hold: the owner's own role says which role set this Team Hub uses. */
export function memberRoleKeys(ownerRole: RoleKey | null | undefined): RoleKey[] {
  return ownerRole === "owner" ? GENERAL_MEMBER_ROLES : SAXSPROJECTS_MEMBER_ROLES;
}

export function roleInfo(key: RoleKey | null | undefined): RoleInfo | null {
  return key ? ROLES[key] : null;
}

/** A reading in the onboarding checklist and the role's toolkit. */
export interface Reading {
  title: string;
  intro: string;
  points: string[];
}

const DEV_STANDARDS: Reading = {
  title: "Coding and security standards",
  intro: "How we build, so that every change is safe to ship.",
  points: [
    "Work on a branch, open a pull request and merge only when the checks pass. Never push straight to main.",
    "Never put passwords, API keys or tokens in code, commits, screenshots or chat. Use .env files, which are never committed.",
    "Build and test with made-up data, never with real client or customer details.",
    "Write a clear commit message and a short pull request note: what changed and how you tested it.",
    "Test what you build, with automated tests where the project has them, before you ask for a review.",
    "Stuck for more than an hour? Ask in the team channel. Asking early saves everyone time.",
    "Keep two-factor on for GitHub and your SaxsProjects accounts.",
  ],
};

const OPS_POPIA: Reading = {
  title: "POPIA and confidentiality",
  intro: "Personal information belongs to the person. We collect only what we need and keep it safe.",
  points: [
    "Collect personal information (ID and bank details, addresses, phone numbers) only when it is needed for the work.",
    "Keep it in the Team Hub or company systems only: never in personal WhatsApp chats, notebooks or personal drives.",
    "Never ask for ID or bank details by email or chat. Ask the person to add them in the Team Hub, where they are encrypted.",
    "Share personal information only with the people who need it for their work.",
    "If something goes wrong (a lost phone, an email to the wrong person), tell the founder the same day.",
    "Company and team information stays confidential, during and after your time with SaxsProjects.",
  ],
};

const OPS_RECORDS: Reading = {
  title: "How team records are kept",
  intro: "Every record lives in the Team Hub, so nothing gets lost and every change is logged.",
  points: [
    "Offers are sent from the Team Hub. The person accepts or declines on their private link before midnight on the deadline.",
    "Each new team member gets an onboarding checklist for their role. Steps tick themselves as they are done in the hub.",
    "Signed agreements are uploaded to the person’s profile in the Team Hub, not kept only in email.",
    "Paid work is a numbered Task Order that the team member confirms before starting.",
    "Payouts are paid by EFT from the business account and marked paid with the EFT reference. The Team Hub never moves money.",
    "Records are kept, not deleted. The audit history shows who changed what, and when.",
  ],
};

const SALES_RULES: Reading = {
  title: "Sales, pricing and POPIA rules",
  intro: "How we talk to possible clients, so every promise is one we can keep.",
  points: [
    "Never quote a price yourself. Every client gets a written quotation from the founder.",
    "Never promise results, dates or features the founder has not agreed.",
    "Our terms: a free 15-minute consultation, a written quote in rand, 50% deposit to start and 50% on delivery, and 30 days of support included.",
    "Contact a business once with a relevant offer, then at most three follow-ups. Stop as soon as they say no. Never buy contact lists.",
    "Share every lead and its next step with the founder in your weekly report.",
    "Financial figures you hear about are confidential.",
  ],
};

const OUTREACH: Reading = {
  title: "Outreach playbook",
  intro: "Goal: turn local businesses into free-consultation bookings.",
  points: [
    "Start with businesses that have no website, a broken one, or only a Facebook or WhatsApp presence, and organisations that need systems (schools, transport operators, NGOs).",
    "The 60-second pitch: who we are, what you noticed about their online presence, and the offer of a free check with three practical tips, with no obligation.",
    "Free online health check: Google listing, website on a phone, social media and reviews, plus three practical fixes. Only write what you actually checked; never guess numbers.",
    "Follow up on day 2, day 7 and day 30, then stop unless they reply.",
    "Weekly report on Friday: businesses contacted, health checks sent, consultations booked, quotes requested, and your best lead with its next step.",
  ],
};

const CONTENT_RULES: Reading = {
  title: "Brand and posting rules",
  intro: "Everything we publish speaks for SaxsProjects, so it must be true, on brand and approved.",
  points: [
    "The founder approves every post before it goes live.",
    "No made-up results, numbers, reviews or testimonials.",
    "Show client names, logos or work, and people’s photos, only with written permission.",
    "Use the brand kit: the logo unchanged, the brand colours and the brand fonts.",
    "Reply to comments and messages within one business day. Pass sales questions to the founder.",
    "Never post personal information, such as screenshots that show customer details.",
    "Rhythm: three posts a week (Monday, Wednesday, Friday) plus WhatsApp Status.",
  ],
};

const GENERAL: Reading = {
  title: "Team standards",
  intro: "How we work together.",
  points: [
    "Confirm a Task Order before you start the work, and deliver by its due date.",
    "Keep company, client and team information confidential.",
    "Never share passwords, codes or keys with anyone, including the team.",
    "Ask early in the team channel when something is unclear.",
  ],
};

/** The reading behind a checklist step, for the person's role. */
export function readingFor(key: string, role: RoleKey | null | undefined): Reading | null {
  if (key === "records_read") return OPS_RECORDS;
  if (key === "outreach_read") return OUTREACH;
  if (key !== "standards_read") return null;
  switch (role) {
    case "junior_developer":
      return DEV_STANDARDS;
    case "operations_hr":
      return OPS_POPIA;
    case "business_development_finance":
      return SALES_RULES;
    case "content_communications":
      return CONTENT_RULES;
    default:
      return GENERAL;
  }
}

/** The readings in a role's toolkit page. */
export function toolkitReadings(role: RoleKey | null | undefined): Reading[] {
  switch (role) {
    case "junior_developer":
      return [DEV_STANDARDS];
    case "operations_hr":
      return [OPS_POPIA, OPS_RECORDS];
    case "business_development_finance":
      return [SALES_RULES, OUTREACH];
    case "content_communications":
      return [CONTENT_RULES];
    case "manager":
      return [GENERAL, OPS_RECORDS];
    default:
      return [GENERAL];
  }
}

export const BRAND = {
  tagline: "We build digital solutions",
  colours: [
    { name: "SaxsProjects blue", hex: "#0066FF", use: "Buttons, links, highlights" },
    { name: "Deep blue", hex: "#0052CC", use: "Hover and pressed states" },
    { name: "Navy", hex: "#101E35", use: "Headings, dark backgrounds" },
    { name: "Slate", hex: "#475569", use: "Body text" },
    { name: "Mist", hex: "#F8FAFC", use: "Light backgrounds" },
  ],
  fonts: [
    { name: "Montserrat", use: "Headings", href: "https://fonts.google.com/specimen/Montserrat" },
    { name: "Inter", use: "Body text", href: "https://fonts.google.com/specimen/Inter" },
  ],
};

export const GITHUB_ORG_URL = "https://github.com/SaxsProjects";
export const ZOHO_MAIL_URL = "https://mail.zoho.com";
export const ZOHO_PROFILE_URL = "https://accounts.zoho.com/home#profile/personal";
export const COMPANY_DOMAIN = "@saxsprojects.co.za";

/** A ready-to-paste email signature. */
export function emailSignature(name: string, roleTitle: string | null): string {
  return [name, `${roleTitle ?? "Team member"} · SaxsProjects (Pty) Ltd`, "www.saxsprojects.co.za"].join("\n");
}

/** A ready-to-copy weekly report for business development. */
export const WEEKLY_REPORT = [
  "Weekly report",
  "Businesses contacted: ",
  "Health checks sent: ",
  "Consultations booked: ",
  "Quotes requested: ",
  "Best lead this week and next step: ",
].join("\n");
