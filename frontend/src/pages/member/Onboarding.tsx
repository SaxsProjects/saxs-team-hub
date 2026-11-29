import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CheckCircle2, ExternalLink, PartyPopper, ShieldCheck } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router";
import { api } from "../../api/client";
import type { MaskedBanking, OnboardingItem, Person } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { ProfilePhoto } from "../../components/ProfilePhoto";
import { BrandKit, CopyBox, ReadingBlock, RoleChip } from "../../components/RoleToolkit";
import { TwoFactorDialog } from "../../components/TwoFactor";
import { ErrorNote, Field, FormError, PageHead, Skeleton } from "../../components/ui";
import { shortDay } from "../../lib/format";
import { ZOHO_MAIL_URL, emailSignature, readingFor, roleInfo } from "../../lib/roles";
import { BankForm } from "./MemberSettings";
import "../overview.css";
import "../pages.css";

const WHO_CHIP: Record<OnboardingItem["who"], string> = { member: "You", auto: "You, in the hub", founder: "Founder" };
/** Steps the founder does: the ones they confirm, and the first Task Order (which then ticks itself). */
const byFounder = (i: OnboardingItem) => i.who === "founder" || i.key === "first_task";
const whoDoes = (i: OnboardingItem) => (i.key === "first_task" ? "Founder (it ticks itself when your Task Order arrives)" : WHO_CHIP[i.who]);

/** Short titles for the list; the full wording is shown under each. */
const TITLES: Record<string, string> = {
  agreement_signed: "Contractor agreement",
  profile_photo: "Profile photo",
  two_factor: "Two-factor authentication",
  banking_captured: "Banking details",
  mailbox_ready: "Your SaxsProjects mailbox",
  channel_joined: "Team channel",
  github_username: "GitHub username",
  github_invited: "GitHub organisation access",
  standards_read: "Team standards",
  records_read: "Team records",
  outreach_read: "Outreach playbook",
  brand_kit_read: "Brand kit",
  first_task: "First Task Order",
};

export function Onboarding() {
  const { me } = useAuth();
  const qc = useQueryClient();
  const items = useQuery({ queryKey: ["me-onboarding"], queryFn: () => api<OnboardingItem[]>("/api/me/onboarding") });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [finishedHere, setFinishedHere] = useState(false);
  const detailRef = useRef<HTMLElement>(null);

  /** Open a step, and bring its details into view if they are off screen (below the list on a phone). */
  const choose = (id: number) => {
    setSelectedId(id);
    setNote(null);
    requestAnimationFrame(() => {
      const el = detailRef.current;
      if (!el?.scrollIntoView) return;
      const top = el.getBoundingClientRect().top;
      if (top < 80 || top > window.innerHeight - 160) el.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  };

  const list = [...(items.data ?? [])].sort((a, b) => a.position - b.position);
  const complete = list.filter((i) => i.done).length;
  const left = list.length - complete;

  const refresh = async (text: string) => {
    setNote(text);
    setSelectedId(null); // move on to the next open step
    await Promise.all(["me-onboarding", "me-overview", "me"].map((k) => qc.invalidateQueries({ queryKey: [k] })));
    const fresh = qc.getQueryData<OnboardingItem[]>(["me-onboarding"]);
    if (fresh && fresh.length > 0 && fresh.every((i) => i.done)) setFinishedHere(true);
  };
  const tick = useMutation({
    mutationFn: (id: number) => api<OnboardingItem>(`/api/me/onboarding/${id}`, { method: "PATCH", body: JSON.stringify({ done: true }) }),
    onSuccess: (i) => refresh(`“${TITLES[i.key] ?? i.item}” is done.`),
  });

  if (items.isError) return <ErrorNote error={items.error} onRetry={() => items.refetch()} />;
  // Onboarding disappears once it is finished: straight to the dashboard, unless they just finished it here.
  if (items.data && left === 0 && !finishedHere) return <Navigate to="/" replace />;
  if (finishedHere) return <AllDone />;

  // Their own next step first; a founder step only when nothing else is left.
  const next = list.find((i) => !i.done && !byFounder(i)) ?? list.find((i) => !i.done);
  const waitingOnFounder = !!next && byFounder(next);
  const selected = list.find((i) => i.id === selectedId) ?? next ?? list[list.length - 1];
  const titleOf = (i: OnboardingItem) => TITLES[i.key] ?? i.item;
  const info = roleInfo(me?.role_key);

  return (
    <div className="page">
      <PageHead
        title="Onboarding"
        sub={
          items.data
            ? left === 1
              ? "One step left to finish setting up."
              : `Your checklist as ${info?.title ?? "a team member"}. Everything you need to do, you can do right here.`
            : undefined
        }
      >
        <RoleChip roleKey={me?.role_key} />
      </PageHead>
      <section className="card progress-card">
        <div>
          <p className="progress-title">{items.data ? `${complete} of ${list.length} complete` : <Skeleton w={180} h={28} />}</p>
          <p className="progress-sub">
            {!next ? "" : waitingOnFounder ? `Waiting for the founder: ${titleOf(next)}.` : `${titleOf(next)} is your ${left === 1 ? "last" : "next"} step.`}
          </p>
        </div>
        <div className="progress-bar" role="progressbar" aria-label="Onboarding progress" aria-valuemin={0} aria-valuemax={list.length} aria-valuenow={complete}>
          <span style={{ width: `${list.length ? (complete / list.length) * 100 : 0}%` }} />
        </div>
      </section>

      <div className="split">
        <section className="card">
          <div className="card-head">
            <h3 className="card-title">Your checklist</h3>
            {items.data && <span className={`chip ${left ? "chip-warning" : "chip-success"}`}>{left ? `${left} left` : "All done"}</span>}
          </div>
          {items.isPending && <Skeleton h={200} />}
          <ul className="check-list">
            {list.map((i) => (
              <li
                key={i.id}
                className={`check-row selectable${i.done ? " done" : ""}${i === next ? " next" : ""}`}
                tabIndex={0}
                role="button"
                aria-pressed={i.id === selected?.id}
                onClick={() => choose(i.id)}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), choose(i.id))}
                style={{ cursor: "pointer" }}
              >
                <span className="check-box" aria-hidden="true">
                  {i.done && <Check size={12} strokeWidth={3} />}
                </span>
                <div className="check-text">
                  <p className="row-title">{titleOf(i)}</p>
                  <p className="row-sub">{i.done && i.done_at ? `Done · ${shortDay(i.done_at)}` : i.item}</p>
                </div>
                <span className={`chip ${i.done ? "chip-success" : byFounder(i) ? "chip-neutral" : "chip-warning"}`}>
                  {i.done ? "Done" : byFounder(i) ? "Founder" : "To do"}
                </span>
              </li>
            ))}
          </ul>
        </section>

        {selected && (
          <section ref={detailRef} className="card detail" aria-label="Step details" aria-live="polite" style={{ scrollMarginTop: 96 }}>
            {note && (
              <p className="form-ok" role="status" style={{ marginBottom: 14 }}>
                <CheckCircle2 size={16} aria-hidden="true" /> {note}
              </p>
            )}
            <div className="detail-top">
              <h3 className="detail-title" style={{ marginTop: 0 }}>
                {titleOf(selected)}
              </h3>
              <span className={`chip ${selected.done ? "chip-success" : byFounder(selected) ? "chip-neutral" : "chip-warning"}`}>
                {selected.done ? "Done" : byFounder(selected) ? "Founder" : selected === next ? "Your next step" : "To do"}
              </span>
            </div>
            <p className="detail-ref">{selected.item}</p>
            <p className="field-hint">Who does this: {whoDoes(selected)}</p>
            <hr className="divider" />
            <StepAction item={selected} onDone={refresh} onTick={() => tick.mutate(selected.id)} ticking={tick.isPending} />
            <FormError error={tick.error} />
          </section>
        )}
      </div>
    </div>
  );
}

function AllDone() {
  return (
    <div className="page">
      <section className="card all-done" role="status">
        <PartyPopper size={36} aria-hidden="true" />
        <h2 className="page-title">You’re fully set up</h2>
        <p className="detail-p">Every onboarding step is done, so Onboarding now disappears from your menu. Welcome to the team!</p>
        <Link to="/" className="btn btn-primary btn-lg">
          Go to my overview
        </Link>
      </section>
    </div>
  );
}

/** What the selected step lets them do, right here. */
function StepAction({
  item,
  onDone,
  onTick,
  ticking,
}: {
  item: OnboardingItem;
  onDone: (text: string) => void;
  onTick: () => void;
  ticking: boolean;
}) {
  const { me } = useAuth();
  const [twoFactorOpen, setTwoFactorOpen] = useState(false);
  const tickButton = (label: string) =>
    !item.done && (
      <div className="detail-actions">
        <button className="btn btn-primary" onClick={onTick} disabled={ticking}>
          {ticking ? "Saving…" : label}
        </button>
      </div>
    );

  switch (item.action) {
    case "photo":
      return <ProfilePhoto compact onChanged={onDone} />;

    case "two_factor":
      return (
        <div className="step-body">
          <p className="detail-p">
            Two-factor keeps your account safe even if someone learns your password: signing in on a new device also needs a 6-digit code from
            your phone.
          </p>
          {item.done || me?.totp_enabled ? (
            <p className="success-text">
              <ShieldCheck size={16} aria-hidden="true" /> Two-factor is on.
            </p>
          ) : (
            <div className="detail-actions">
              <button className="btn btn-primary" onClick={() => setTwoFactorOpen(true)}>
                <ShieldCheck size={16} aria-hidden="true" /> Turn on two-factor
              </button>
            </div>
          )}
          {twoFactorOpen && (
            <TwoFactorDialog onClose={() => setTwoFactorOpen(false)} onDone={() => (setTwoFactorOpen(false), onDone("Two-factor is on."))} />
          )}
        </div>
      );

    case "banking":
      return item.done ? (
        <p className="detail-p">Your banking details are saved (encrypted). You can update them in Settings.</p>
      ) : (
        <div className="step-body">
          <p className="detail-p">The account we pay your payouts into. It is stored encrypted, and only the founder can see it, to pay you.</p>
          <BankStep onSaved={() => onDone("Banking details saved.")} />
        </div>
      );

    case "github_username":
      return <GithubStep done={item.done} onSaved={onDone} />;

    case "read": {
      const reading = readingFor(item.key, me?.role_key);
      return (
        <div className="step-body">
          {reading && <ReadingBlock reading={reading} />}
          {tickButton("I’ve read and understood this")}
        </div>
      );
    }

    case "brand_kit":
      return (
        <div className="step-body">
          <BrandKit />
          {tickButton("I know the brand kit")}
        </div>
      );

    case "mailbox":
      return (
        <div className="step-body">
          <ol className="tf-steps">
            <li>
              Open{" "}
              <a href={ZOHO_MAIL_URL} target="_blank" rel="noopener noreferrer">
                Zoho Mail <ExternalLink size={12} aria-hidden="true" />
              </a>{" "}
              and sign in with <strong>{me?.email}</strong>.
            </li>
            <li>Use the same profile photo as the Team Hub: open Profile photo in this checklist, download it, and upload it in Zoho.</li>
            <li>In Zoho Mail, go to Settings → Signature and paste your signature:</li>
          </ol>
          <CopyBox label="Your email signature" text={emailSignature(me?.full_name ?? "", me?.role_title ?? null)} />
          {tickButton("My mailbox is set up")}
        </div>
      );

    case "tick":
      return (
        <div className="step-body">
          <ol className="tf-steps">
            <li>Open the team channel invitation the founder sent you.</li>
            <li>Say hello and introduce yourself, so the team knows you’re in.</li>
          </ol>
          {tickButton("I’ve joined")}
        </div>
      );

    case "documents":
      return (
        <div className="step-body">
          <p className="detail-p">Read your offer and agreement in My documents. The founder ticks this once your signed agreement is filed.</p>
          <div className="detail-actions">
            <Link className="btn btn-secondary" to="/my/documents">
              Open my documents
            </Link>
          </div>
        </div>
      );

    case "task_orders":
      return (
        <div className="step-body">
          <p className="detail-p">
            {item.done
              ? "Your first Task Order has been sent. Confirm it before you start the work."
              : "The founder sends your first Task Order. This step ticks itself when it arrives."}
          </p>
          <div className="detail-actions">
            <Link className="btn btn-secondary" to="/my/task-orders">
              Open my Task Orders
            </Link>
          </div>
        </div>
      );

    default:
      return (
        <p className="detail-p">
          {item.key === "github_invited"
            ? "GitHub emails you an invitation to the SaxsProjects organisation once you’ve shared your username. Accept it, and the founder ticks this step."
            : "The founder confirms this step once it’s done."}
        </p>
      );
  }
}

function BankStep({ onSaved }: { onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  if (!open)
    return (
      <div className="detail-actions">
        <button className="btn btn-primary" onClick={() => setOpen(true)}>
          Add banking details
        </button>
      </div>
    );
  return <BankForm initial={null as MaskedBanking | null} onCancel={() => setOpen(false)} onSaved={onSaved} />;
}

function GithubStep({ done, onSaved }: { done: boolean; onSaved: (text: string) => void }) {
  const profile = useQuery({ queryKey: ["me-profile"], queryFn: () => api<Person>("/api/me/profile") });
  const qc = useQueryClient();
  const [value, setValue] = useState("");
  const [error, setError] = useState<unknown>(null);
  const save = useMutation({
    mutationFn: () => api<Person>("/api/me/github", { method: "PUT", body: JSON.stringify({ username: value.trim() }) }),
    onSuccess: () => (qc.invalidateQueries({ queryKey: ["me-profile"] }), onSaved("GitHub username shared with the founder.")),
    onError: setError,
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!/^@?[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/.test(value.trim()))
      return setError("Enter your GitHub username: letters, numbers and single hyphens.");
    setError(null);
    save.mutate();
  }
  const current = profile.data?.github_username;
  return (
    <form className="step-body" onSubmit={submit} noValidate>
      <p className="detail-p">
        {done && current ? (
          <>
            You shared <strong>{current}</strong>. Change it below if it’s wrong.
          </>
        ) : (
          "Share your GitHub username so the founder can invite you to the SaxsProjects organisation. No account yet? Create a free one at github.com first."
        )}
      </p>
      <Field id="gh-user" label="GitHub username">
        <input id="gh-user" className="input" autoComplete="username" placeholder="e.g. lerato-dev" value={value} onChange={(e) => setValue(e.target.value)} />
      </Field>
      <FormError error={error} />
      <div className="detail-actions">
        <button className="btn btn-primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : done ? "Update username" : "Share username"}
        </button>
      </div>
    </form>
  );
}
