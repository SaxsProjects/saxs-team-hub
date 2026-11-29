import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { BusinessSummary, TeamMemberProgress, TeamOnboarding } from "../api/types";
import { rands } from "../lib/format";
import "../pages/overview.css";
import { Avatar } from "./Avatar";
import "./roles.css";
import { ErrorNote, Skeleton, StatCard } from "./ui";

function ProgressRow({ m }: { m: TeamMemberProgress }) {
  return (
    <>
      <Avatar url={m.avatar_url} name={m.full_name} size={28} />
      <span className="team-progress-text">
        <span className="row-title">{m.full_name}</span>
        <span className="row-sub">{m.complete ? (m.role_title ?? "Team member") : (m.next_step ?? m.role_title ?? "")}</span>
      </span>
      <span className={`chip ${m.complete ? "chip-success" : "chip-warning"}`}>{m.complete ? "Onboarded" : `${m.done} of ${m.total}`}</span>
    </>
  );
}

/**
 * "Team onboarding": how many people have finished their checklist, and each person's progress.
 * The founder's rows open the member's profile; Operations & HR see the same rows without the link.
 */
export function TeamOnboardingCard({ data, linkToProfiles = false, limit }: { data?: TeamOnboarding; linkToProfiles?: boolean; limit?: number }) {
  const team = data?.team ?? 0;
  const onboarded = data?.fully_onboarded ?? 0;
  const rows = (data?.members ?? []).slice(0, limit);
  return (
    <section className="card momentum-card">
      <p className="momentum-label">Team onboarding</p>
      <p className="momentum-line">
        <span className="momentum-value num">{data ? `${onboarded} of ${team}` : "–"}</span>
        <span className="momentum-sub">{team === 1 ? "team member fully onboarded" : "team members fully onboarded"}</span>
      </p>
      <div className="momentum-bars" role="img" aria-label={`${onboarded} of ${team} fully onboarded`}>
        {Array.from({ length: Math.max(team, 1) }, (_, i) => (
          <span key={i} className={i < onboarded ? "on" : ""} />
        ))}
      </div>
      {data && team === 0 && <p className="momentum-sub">People appear here once they accept an offer.</p>}
      {rows.length > 0 && (
        <ul className="team-progress">
          {rows.map((m) => (
            <li key={m.person_id}>
              {linkToProfiles ? (
                <Link to={`/team/${m.person_id}`} className="team-progress-row">
                  <ProgressRow m={m} />
                </Link>
              ) : (
                <div className="team-progress-row">
                  <ProgressRow m={m} />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Operations & HR: the whole team's onboarding, from the same numbers the founder sees. */
export function TeamOnboardingPanel() {
  const q = useQuery({ queryKey: ["team-onboarding"], queryFn: () => api<TeamOnboarding>("/api/team/onboarding") });
  if (q.isError) return <ErrorNote error={q.error} onRetry={() => q.refetch()} />;
  return <TeamOnboardingCard data={q.data} />;
}

function value(v: number | undefined, show: (n: number) => ReactNode = (n) => n) {
  return v === undefined ? <Skeleton w={110} h={30} /> : show(v);
}

/** Business Development & Finance: the sales pipeline and money in, as totals (nobody's pay). */
export function BusinessNumbersPanel() {
  const q = useQuery({ queryKey: ["business-summary"], queryFn: () => api<BusinessSummary>("/api/business/summary") });
  if (q.isError) return <ErrorNote error={q.error} onRetry={() => q.refetch()} />;
  const b = q.data;
  const issued = b?.proposals_by_status.issued ?? 0;
  const newEnquiries = b?.enquiries_by_status.new ?? 0;
  return (
    <section aria-label="Business numbers" className="stats-4">
        <StatCard label="Client money received" value={value(b?.received_this_year_cents, rands)} note="This year" />
        <StatCard
          label="Invoices outstanding"
          value={value(b?.invoices.outstanding_cents, rands)}
          note={b ? (b.invoices.overdue_count ? `${rands(b.invoices.overdue_cents)} overdue` : `${b.invoices.outstanding_count} open`) : undefined}
          noteTone={b?.invoices.overdue_count ? "warning" : undefined}
        />
        <StatCard
          label="Proposals waiting"
          value={value(b?.proposals_open_cents, rands)}
          note={b ? `${issued} sent · ${b.quotations_awaiting_answer} quotation${b.quotations_awaiting_answer === 1 ? "" : "s"} waiting` : undefined}
        />
        <StatCard label="Proposals accepted" value={value(b?.proposals_accepted_this_year_cents, rands)} note="This year" />
        <StatCard label="New enquiries" value={value(b ? newEnquiries : undefined)} note={b ? `${b.enquiries_this_month} this month` : undefined} />
        <StatCard label="Enquiries contacted" value={value(b?.enquiries_by_status.contacted ?? (b ? 0 : undefined))} />
        <StatCard label="Enquiries won" value={value(b?.enquiries_by_status.converted ?? (b ? 0 : undefined))} note="Became clients" />
        <StatCard label="Draft invoices" value={value(b?.invoices.draft_count)} />
    </section>
  );
}
