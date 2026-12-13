import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { Link } from "react-router";
import { api, post } from "../api/client";
import type { MemberOverview, MyProject, OnboardingItem, Payout, TaskOrder } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AssistantPanel } from "../components/Assistant";
import { RoleCard, RoleChip, ToolkitPanel } from "../components/RoleToolkit";
import { BusinessNumbersPanel, TeamOnboardingPanel } from "../components/TeamViews";
import { ErrorNote, Skeleton, StatCard } from "../components/ui";
import { feeLabel, firstName, greeting, longDate, percent, rands, shortDate } from "../lib/format";
import { isOwnerRole } from "../lib/roles";
import "./overview.css";

const TASK_CHIP: Partial<Record<TaskOrder["status"], { label: string; cls: string }>> = {
  proposed: { label: "Awaiting confirmation", cls: "chip-warning" },
  confirmed: { label: "In progress", cls: "chip-brand" },
  submitted: { label: "Submitted for review", cls: "chip-neutral" },
};

function fullDate(day: string): string {
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "Africa/Johannesburg" }).format(
    new Date(`${day}T12:00:00Z`),
  );
}

export function MyWorkspace() {
  const { me } = useAuth();
  const qc = useQueryClient();
  const overview = useQuery({ queryKey: ["me-overview"], queryFn: () => api<MemberOverview>("/api/me/overview") });
  const tasks = useQuery({ queryKey: ["me-task-orders"], queryFn: () => api<TaskOrder[]>("/api/me/task-orders") });
  const onboardingOpen = me ? !me.onboarding_complete : false;
  const onboarding = useQuery({
    queryKey: ["me-onboarding"],
    queryFn: () => api<OnboardingItem[]>("/api/me/onboarding"),
    enabled: onboardingOpen,
  });
  const payouts = useQuery({ queryKey: ["me-payouts"], queryFn: () => api<Payout[]>("/api/me/payouts") });
  const projects = useQuery({ queryKey: ["me-projects"], queryFn: () => api<MyProject[]>("/api/me/projects") });

  const refresh = () => {
    for (const k of ["me-overview", "me-task-orders", "me-payouts", "me-onboarding"]) qc.invalidateQueries({ queryKey: [k] });
  };
  const confirm = useMutation({ mutationFn: (id: number) => post<TaskOrder>(`/api/me/task-orders/${id}/confirm`), onSuccess: refresh });
  const requestPay = useMutation({
    mutationFn: (id: number) => post<Payout>(`/api/me/payouts/${id}/request-payment`),
    onSuccess: refresh,
  });

  if (overview.isError) return <ErrorNote error={overview.error} onRetry={() => overview.refetch()} />;
  const o = overview.data;
  const today = o?.today ?? new Date().toISOString().slice(0, 10);
  const name = firstName(me?.full_name) || "there";

  const items = [...(onboarding.data ?? [])].sort((a, b) => a.position - b.position);
  // The member's own next step (the agreement and first Task Order come from the founder).
  const nextItem = onboardingOpen ? items.find((i) => !i.done && i.who !== "founder" && i.key !== "first_task") : undefined;
  const openTasks = (tasks.data ?? []).filter((t) => t.status in TASK_CHIP).slice(0, 3);
  const unpaid = (payouts.data ?? []).filter((p) => !p.paid_at).slice(0, 4);
  const projectName = new Map((projects.data ?? []).map((p) => [p.project_id, p.project]));
  const firstProject = projects.data?.[0];
  const actionError = confirm.error ?? requestPay.error;

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2 className="page-greeting">
            {greeting()}, {name}.
          </h2>
          <p className="page-date">
            {longDate(today)} · <RoleChip roleKey={me?.role_key} />
          </p>
        </div>
        <Link to="/settings" className="btn btn-secondary">
          View my profile
        </Link>
      </div>
      {!!actionError && <ErrorNote error={actionError} />}

      <AssistantPanel limit={4} />

      <div className="grid-2-1">
        <section className="card focus-card">
          <div>
            <span className="chip chip-strong">{onboardingOpen ? "Onboarding" : "Today’s focus"}</span>
            {o === undefined || !me ? (
              <Skeleton w={260} h={28} />
            ) : onboardingOpen ? (
              <>
                <p className="focus-title">Finish your onboarding</p>
                <p className="focus-sub">
                  {me.onboarding_done} of {me.onboarding_total} steps done{nextItem ? ` · Next: ${nextItem.item}` : ""}
                </p>
                <div
                  className="progress-bar"
                  role="progressbar"
                  aria-label="Onboarding progress"
                  aria-valuemin={0}
                  aria-valuemax={me.onboarding_total}
                  aria-valuenow={me.onboarding_done}
                  style={{ marginTop: 12 }}
                >
                  <span style={{ width: `${me.onboarding_total ? (me.onboarding_done / me.onboarding_total) * 100 : 0}%` }} />
                </div>
              </>
            ) : o.task_orders_to_confirm ? (
              <>
                <p className="focus-title">Confirm your new Task Order{o.task_orders_to_confirm > 1 ? "s" : ""}</p>
                <p className="focus-sub">Accept the work before you start.</p>
              </>
            ) : (
              <>
                <p className="focus-title">You’re all set</p>
                <p className="focus-sub">New work and payouts will show up here.</p>
              </>
            )}
          </div>
          {onboardingOpen ? (
            <Link to="/my/onboarding" className="btn btn-primary btn-lg">
              Continue onboarding
            </Link>
          ) : o?.task_orders_to_confirm ? (
            <Link to="/my/task-orders" className="btn btn-primary btn-lg">
              Open Task Orders
            </Link>
          ) : null}
        </section>
        <RoleCard roleKey={me?.role_key} />
      </div>

      <div className="stats-4">
        <StatCard
          label="Payouts due now"
          value={o ? rands(o.due_now_cents) : <Skeleton w={120} h={30} />}
          note={o?.can_request_payment_count ? "Ready to request" : o?.waiting_for_first_payment_cents ? `${rands(o.waiting_for_first_payment_cents)} after the first client payment` : "Nothing due"}
        />
        <StatCard
          label="Coming up next"
          value={o ? rands(o.upcoming_cents) : <Skeleton w={120} h={30} />}
          note={o?.next_due_on ? `Due ${longDate(o.next_due_on).replace(/^\w+, /, "")}` : "Nothing scheduled"}
        />
        <StatCard label="Paid this year" value={o ? rands(o.paid_this_year_cents) : <Skeleton w={120} h={30} />} note="Year to date" />
        <StatCard label="Your current rate" value={o ? percent(o.current_rate_bp) : <Skeleton w={60} h={30} />} note="Revenue share" />
      </div>

      {/* Shared views that come with the role (the rest of the page is the member's own data). */}
      {(me?.role_key === "operations_hr" || me?.role_key === "manager") && (
        <div className="stack">
          <TeamOnboardingPanel />
          <p className="field-hint">
            Everyone’s checklist progress, from the same numbers the founder sees. Contact, banking and pay details stay private
            to each person and the founder.
          </p>
        </div>
      )}
      {me?.role_key === "business_development_finance" && (
        <>
          <h3 className="card-title" style={{ fontSize: 18 }}>Business numbers</h3>
          <BusinessNumbersPanel />
        </>
      )}

      <div className="grid-2-1">
        <section className="card">
          <div className="card-head">
            <div>
              <h3 className="card-title" style={{ fontSize: 18 }}>
                Task Orders
              </h3>
              <p className="card-sub">My Task Orders</p>
            </div>
            <Link to="/my/task-orders" className="link-btn">
              View all tasks
            </Link>
          </div>
          <hr className="divider" />
          {tasks.isPending && <Skeleton h={60} />}
          {tasks.data && openTasks.length === 0 && <p className="empty">No open Task Orders.</p>}
          <ul className="task-list">
            {openTasks.map((t) => {
              const chip = TASK_CHIP[t.status]!;
              return (
                <li key={t.id} className="task">
                  <div className="task-text">
                    <p className="task-title">{t.title}</p>
                    <p className="task-meta num">
                      {t.number} · {feeLabel(t.fee_cents)} · Due {shortDate(t.due_on)}
                    </p>
                  </div>
                  <span className={`chip ${chip.cls}`}>{chip.label}</span>
                  {t.status === "proposed" && (
                    <button className="btn btn-primary" onClick={() => confirm.mutate(t.id)} disabled={confirm.isPending}>
                      Confirm task
                    </button>
                  )}
                  {t.status === "confirmed" && (
                    <Link to="/my/task-orders" className="btn btn-secondary">
                      Submit work
                    </Link>
                  )}
                </li>
              );
            })}
          </ul>
        </section>

        {me?.role_key && !isOwnerRole(me.role_key) ? (
          <ToolkitPanel roleKey={me.role_key} />
        ) : (
          <section className="card">
            <p className="empty">Your role’s tools appear here once your founder confirms your role.</p>
          </section>
        )}
      </div>

      <div className="grid-2-1">
        <section className="card">
          <div className="card-head">
            <h3 className="card-title">My payouts</h3>
            <Link to="/my/payouts" className="link-btn">
              All payouts &amp; statements
            </Link>
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Payout</th>
                  <th>Amount</th>
                  <th>Due date</th>
                  <th>Next step</th>
                </tr>
              </thead>
              <tbody>
                {payouts.data && unpaid.length === 0 && (
                  <tr>
                    <td colSpan={4} className="empty">
                      No unpaid payouts.
                    </td>
                  </tr>
                )}
                {unpaid.map((p) => {
                  const due = !!p.due_at && p.due_at <= today;
                  return (
                    <tr key={p.id}>
                      <td>
                        <div className="cell-main">
                          {p.kind === "task_fee" ? "Task fee" : (projectName.get(p.project_id ?? -1) ?? "Project share")}
                        </div>
                        <div className="cell-sub">{p.statement_number}</div>
                      </td>
                      <td className="num cell-main">{rands(p.amount_cents)}</td>
                      <td>
                        {p.due_at ? fullDate(p.due_at) : "After first client payment"}
                        {due && <div className="cell-sub">Due now</div>}
                      </td>
                      <td>
                        {due && !p.payment_requested_at ? (
                          <button className="btn btn-primary" onClick={() => requestPay.mutate(p.id)} disabled={requestPay.isPending}>
                            Request payment
                          </button>
                        ) : (
                          <span className={`chip ${due ? "chip-success" : "chip-neutral"}`}>{due ? "Requested" : "Upcoming"}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          {firstProject ? (
            <>
              <div className="card-head">
                <div>
                  <h3 className="card-title" style={{ fontSize: 16 }}>
                    {firstProject.project}
                  </h3>
                  <p className="card-sub">Your agreed project share</p>
                </div>
              </div>
              <hr className="divider" />
              <dl className="share-list">
                <div>
                  <dt>Revenue-share rate</dt>
                  <dd>{percent(firstProject.current_rate_bp)}</dd>
                </div>
                <div>
                  <dt>Your work share</dt>
                  <dd>{percent(firstProject.work_share_bp)}</dd>
                </div>
              </dl>
              {firstProject.locked_at && (
                <p className="locked-note">
                  <Lock size={14} aria-hidden="true" /> Shares locked for this project
                </p>
              )}
              <p className="formula">(Client money − costs) × rate × work share.</p>
            </>
          ) : (
            <p className="empty">
              <strong>No projects yet</strong>Projects you’re added to will appear here.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
