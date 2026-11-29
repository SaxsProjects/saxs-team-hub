import { Check, Copy, ExternalLink } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import type { RoleKey } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import logoFull from "../assets/logo-full.png";
import logoMark from "../assets/logo-mark.png";
import { BRAND, GITHUB_ORG_URL, WEEKLY_REPORT, emailSignature, roleInfo, toolkitReadings, type Reading } from "../lib/roles";
import { BusinessNumbersPanel, TeamOnboardingPanel } from "./TeamViews";
import { PageHead } from "./ui";
import "./roles.css";

/** A small chip with the person's role, so everyone always knows the role they are signed in as. */
export function RoleChip({ roleKey }: { roleKey: RoleKey | null | undefined }) {
  const info = roleInfo(roleKey);
  return <span className="chip chip-brand role-chip">{info?.title ?? "Team member"}</span>;
}

/** "Your role": the title, what it means and what they look after. */
export function RoleCard({ roleKey }: { roleKey: RoleKey | null | undefined }) {
  const info = roleInfo(roleKey);
  if (!info)
    return (
      <section className="card role-card" aria-label="Your role">
        <p className="caps stat-label">Your role</p>
        <p className="role-title">Team member</p>
        <p className="detail-p">Your founder will confirm your role soon.</p>
      </section>
    );
  return (
    <section className="card role-card" aria-label="Your role">
      <p className="caps stat-label">Your role</p>
      <p className="role-title">{info.title}</p>
      <p className="detail-p">{info.summary}</p>
      <ul className="role-focus">
        {info.focus.map((f) => (
          <li key={f}>
            <Check size={14} strokeWidth={3} aria-hidden="true" /> {f}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ReadingBlock({ reading }: { reading: Reading }) {
  return (
    <div className="reading">
      <p className="setting-title">{reading.title}</p>
      <p className="detail-p">{reading.intro}</p>
      <ol className="reading-points">
        {reading.points.map((p) => (
          <li key={p}>{p}</li>
        ))}
      </ol>
    </div>
  );
}

/** Text with a Copy button (signature, weekly report). */
export function CopyBox({ label, text }: { label: string; text: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <div className="copy-box">
      <div className="copy-head">
        <span className="field-label">{label}</span>
        <button type="button" className="btn btn-secondary" onClick={copy} aria-live="polite">
          {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />} {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="copy-text">{text}</pre>
    </div>
  );
}

export function BrandKit() {
  return (
    <div className="brand-kit">
      <div>
        <p className="setting-title">Logo</p>
        <p className="field-hint">Use it as it is: don’t stretch it, recolour it or add effects.</p>
        <div className="logo-row">
          <a className="logo-tile" href={logoFull} download="saxsprojects-logo.png">
            <img src={logoFull} alt="SaxsProjects logo" />
            <span>Full logo · download</span>
          </a>
          <a className="logo-tile" href={logoMark} download="saxsprojects-mark.png">
            <img src={logoMark} alt="SaxsProjects mark" />
            <span>Mark · download</span>
          </a>
        </div>
      </div>
      <div>
        <p className="setting-title">Colours</p>
        <ul className="swatches">
          {BRAND.colours.map((c) => (
            <li key={c.hex}>
              <span className="swatch" style={{ background: c.hex }} aria-hidden="true" />
              <span className="swatch-text">
                <strong>{c.name}</strong>
                <span className="num">{c.hex}</span>
                <span className="field-hint">{c.use}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
      <div>
        <p className="setting-title">Fonts</p>
        <ul className="font-list">
          {BRAND.fonts.map((f) => (
            <li key={f.name}>
              <a href={f.href} target="_blank" rel="noopener noreferrer">
                {f.name} <ExternalLink size={12} aria-hidden="true" />
              </a>{" "}
              <span className="field-hint">{f.use}</span>
            </li>
          ))}
        </ul>
        <p className="field-hint">Tagline: “{BRAND.tagline}”</p>
      </div>
    </div>
  );
}

function DeveloperTools() {
  return (
    <div className="tool-links">
      <a className="btn btn-secondary" href={GITHUB_ORG_URL} target="_blank" rel="noopener noreferrer">
        SaxsProjects on GitHub <ExternalLink size={14} aria-hidden="true" />
      </a>
      <Link className="btn btn-secondary" to="/my/task-orders">
        My Task Orders
      </Link>
      <Link className="btn btn-secondary" to="/my/projects">
        My projects
      </Link>
    </div>
  );
}

/** The compact toolkit card on a team member's dashboard. */
export function ToolkitPanel({ roleKey }: { roleKey: RoleKey | null | undefined }) {
  const info = roleInfo(roleKey);
  if (!info?.tool) return null;
  const first = toolkitReadings(roleKey)[0];
  return (
    <section className="card">
      <div className="card-head">
        <h3 className="card-title">{info.tool.label}</h3>
        <Link to="/my/toolkit" className="link-btn" aria-label={`Open ${info.tool.label.toLowerCase()}`}>
          Open
        </Link>
      </div>
      <hr className="divider" />
      {roleKey === "content_communications" ? (
        <ul className="swatches swatches-compact" aria-label="Brand colours">
          {BRAND.colours.slice(0, 3).map((c) => (
            <li key={c.hex}>
              <span className="swatch" style={{ background: c.hex }} aria-hidden="true" />
              <span className="swatch-text">
                <strong>{c.name}</strong>
                <span className="num">{c.hex}</span>
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="setting-title" style={{ marginTop: 4 }}>
        {first?.title}
      </p>
      <ul className="role-focus">
        {(first?.points ?? []).slice(0, 3).map((p) => (
          <li key={p}>
            <Check size={14} strokeWidth={3} aria-hidden="true" /> {p}
          </li>
        ))}
      </ul>
      {roleKey === "junior_developer" && <DeveloperTools />}
    </section>
  );
}

/** The role's own page: everything they need for their work, in one place. */
export function ToolkitPage() {
  const { me } = useAuth();
  const roleKey = me?.role_key;
  const info = roleInfo(roleKey);
  const readings = toolkitReadings(roleKey);
  return (
    <div className="page">
      <PageHead title={info?.tool?.title ?? "Toolkit"} sub={info?.summary} />
      {roleKey === "business_development_finance" && <BusinessNumbersPanel />}
      <div className="split">
        <div className="stack">
          {roleKey === "operations_hr" && <TeamOnboardingPanel />}
          {roleKey === "content_communications" && (
            <section className="card">
              <div className="card-head">
                <h3 className="card-title">Brand kit</h3>
              </div>
              <BrandKit />
            </section>
          )}
          {readings.map((r) => (
            <section className="card" key={r.title}>
              <ReadingBlock reading={r} />
            </section>
          ))}
        </div>
        <div className="stack">
          <RoleCard roleKey={roleKey} />
          {roleKey === "junior_developer" && (
            <section className="card">
              <div className="card-head">
                <h3 className="card-title">Developer links</h3>
              </div>
              <DeveloperTools />
            </section>
          )}
          {roleKey === "business_development_finance" && (
            <section className="card">
              <CopyBox label="Weekly report (send every Friday)" text={WEEKLY_REPORT} />
            </section>
          )}
          <section className="card">
            <CopyBox label="Your email signature" text={emailSignature(me?.full_name ?? me?.email ?? "", info?.title ?? null)} />
          </section>
        </div>
      </div>
    </div>
  );
}
