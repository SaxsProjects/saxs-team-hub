import {
  Award,
  Briefcase,
  ClipboardList,
  Code,
  Palette,
  FileBarChart,
  FileClock,
  FileSignature,
  Inbox,
  FileStack,
  FileText,
  Folder,
  LayoutDashboard,
  ListChecks,
  Settings2,
  SquareCheck,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import type { Me, RoleKey } from "../api/types";
import { roleInfo } from "../lib/roles";

export interface NavItem {
  to: string;
  label: string;
  /** Title shown in the top bar. */
  title: string;
  icon: LucideIcon;
  badgeKey?: "reviews";
}

export const FOUNDER_NAV: NavItem[] = [
  { to: "/", label: "Overview", title: "Business overview", icon: LayoutDashboard },
  { to: "/team", label: "Team & offers", title: "Team & offers", icon: Users },
  { to: "/projects", label: "Projects", title: "Projects", icon: Folder },
  { to: "/task-orders", label: "Task Orders", title: "Task Orders", icon: SquareCheck, badgeKey: "reviews" },
  { to: "/enquiries", label: "Enquiries", title: "Website enquiries", icon: Inbox },
  { to: "/proposals", label: "Proposals", title: "Proposals", icon: FileSignature },
  { to: "/finance", label: "Client finance", title: "Client finance", icon: FileText },
  { to: "/payouts", label: "Payouts", title: "Payouts", icon: Wallet },
  { to: "/reports", label: "Reports", title: "Reports", icon: FileBarChart },
  { to: "/certificates", label: "Certificates", title: "Certificates", icon: Award },
  { to: "/templates", label: "Templates", title: "Company templates", icon: FileStack },
  { to: "/audit", label: "Audit history", title: "Audit history", icon: FileClock },
];

export const MEMBER_NAV: NavItem[] = [
  { to: "/", label: "My overview", title: "My workspace", icon: LayoutDashboard },
  { to: "/my/projects", label: "My projects", title: "My projects", icon: Folder },
  { to: "/my/task-orders", label: "My Task Orders", title: "My Task Orders", icon: SquareCheck },
  { to: "/my/payouts", label: "My payouts", title: "My payouts", icon: Wallet },
  { to: "/my/documents", label: "My documents", title: "My documents", icon: FileText },
  { to: "/my/onboarding", label: "Onboarding", title: "Onboarding", icon: ListChecks },
];

const TOOL_ICONS: Partial<Record<RoleKey, LucideIcon>> = {
  junior_developer: Code,
  operations_hr: ClipboardList,
  business_development_finance: Briefcase,
  content_communications: Palette,
};

/** A team member's menu: their role's tool, and Onboarding only until their checklist is finished. */
export function memberNav(me: Me | null | undefined): NavItem[] {
  const items = MEMBER_NAV.filter((i) => i.to !== "/my/onboarding" || (me != null && !me.onboarding_complete));
  const tool = roleInfo(me?.role_key)?.tool;
  const icon = me?.role_key ? TOOL_ICONS[me.role_key] : undefined;
  if (tool && icon) items.splice(1, 0, { to: "/my/toolkit", label: tool.label, title: tool.title, icon });
  return items;
}

/** The founder's menu, without the pages of features this Team Hub has switched off. */
export function founderNav(features: { proposals: boolean }): NavItem[] {
  return FOUNDER_NAV.filter((i) => i.to !== "/proposals" || features.proposals);
}

export const SETTINGS_ITEM: NavItem = { to: "/settings", label: "Settings", title: "Settings", icon: Settings2 };
