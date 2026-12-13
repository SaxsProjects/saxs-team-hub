/**
 * White-label branding. Each business runs its own Team Hub; the server says which name, colours and
 * logos to show (GET /api/public/branding). The SaxsProjects branding is built in and used until the
 * answer arrives, and the last answer is remembered so the next page load starts in the right colours.
 */
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { API_URL } from "../api/client";

export interface Branding {
  product_name: string;
  company_name: string;
  legal_name: string;
  support_email: string;
  colors: { primary: string; primary_hover: string; navy: string };
  /** data: URIs of the business's own logos, or null to use the logos built into the app. */
  logo_full: string | null;
  logo_mark: string | null;
  /** Features this Team Hub has switched on (the server's FEATURE_* settings). */
  features: { proposals: boolean; integrations: boolean; volunteer_tasks: boolean };
}

export const DEFAULT_BRANDING: Branding = {
  product_name: "Team Hub",
  company_name: "SaxsProjects",
  legal_name: "SaxsProjects (Pty) Ltd",
  support_email: "admin@saxsprojects.co.za",
  colors: { primary: "#0066FF", primary_hover: "#0052CC", navy: "#101E35" },
  logo_full: null,
  logo_mark: null,
  features: { proposals: true, integrations: true, volunteer_tasks: true },
};

const CACHE_KEY = "teamhub.branding";
const HEX = /^#[0-9A-Fa-f]{6}$/;
const DATA_IMAGE = /^data:image\/(png|jpeg);base64,[A-Za-z0-9+/=]+$/;

/** Accept only well-formed values, so a bad answer can never inject CSS or a script URL. */
export function sanitize(raw: unknown): Branding {
  const b = (raw ?? {}) as Partial<Branding> & { colors?: Partial<Branding["colors"]>; features?: Partial<Branding["features"]> };
  const flag = (v: unknown) => (typeof v === "boolean" ? v : true);
  const text = (v: unknown, fallback: string) => (typeof v === "string" && v.trim() && v.length <= 200 ? v.trim() : fallback);
  const colour = (v: unknown, fallback: string) => (typeof v === "string" && HEX.test(v) ? v : fallback);
  const image = (v: unknown) => (typeof v === "string" && DATA_IMAGE.test(v) ? v : null);
  const d = DEFAULT_BRANDING;
  return {
    product_name: text(b.product_name, d.product_name),
    company_name: text(b.company_name, d.company_name),
    legal_name: text(b.legal_name, d.legal_name),
    support_email: typeof b.support_email === "string" && /^[^\s@<>"]+@[^\s@<>"]+$/.test(b.support_email) ? b.support_email : d.support_email,
    colors: {
      primary: colour(b.colors?.primary, d.colors.primary),
      primary_hover: colour(b.colors?.primary_hover, d.colors.primary_hover),
      navy: colour(b.colors?.navy, d.colors.navy),
    },
    logo_full: image(b.logo_full),
    logo_mark: image(b.logo_mark),
    features: {
      proposals: flag(b.features?.proposals),
      integrations: flag(b.features?.integrations),
      volunteer_tasks: flag(b.features?.volunteer_tasks),
    },
  };
}

/** Mix a colour with white: amount 0 = white, 1 = the colour. */
export function tint(hex: string, amount: number): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = (shift: number) => Math.round(255 - (255 - ((n >> shift) & 255)) * amount);
  return `#${[16, 8, 0].map((s) => ch(s).toString(16).padStart(2, "0")).join("")}`;
}

export function applyBranding(b: Branding, root: HTMLElement = document.documentElement): void {
  const custom = b.colors.primary.toUpperCase() !== DEFAULT_BRANDING.colors.primary || b.colors.navy.toUpperCase() !== DEFAULT_BRANDING.colors.navy;
  root.style.setProperty("--brand", b.colors.primary);
  root.style.setProperty("--brand-hover", b.colors.primary_hover);
  root.style.setProperty("--navy", b.colors.navy);
  root.style.setProperty("--ink", b.colors.navy);
  if (custom) {
    // The design's light tints follow the brand colour (the SaxsProjects ones stay exactly as designed).
    root.style.setProperty("--brand-tint", tint(b.colors.primary, 0.07));
    root.style.setProperty("--brand-tint-strong", tint(b.colors.primary, 0.14));
  }
  document.title = `${b.company_name} ${b.product_name}`;
}

function cached(): Branding {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    return raw ? sanitize(JSON.parse(raw)) : DEFAULT_BRANDING;
  } catch {
    return DEFAULT_BRANDING;
  }
}

const BrandingContext = createContext<Branding>(DEFAULT_BRANDING);

export function BrandingProvider({ children }: { children: ReactNode }) {
  const [branding, setBranding] = useState<Branding>(cached);
  useEffect(() => {
    applyBranding(branding);
  }, [branding]);
  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/api/public/branding`, { credentials: "omit" })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((data) => {
        if (cancelled) return;
        const b = sanitize(data);
        setBranding(b);
        try {
          localStorage.setItem(CACHE_KEY, JSON.stringify(b));
        } catch {
          /* storage full or blocked: branding is reloaded next time anyway */
        }
      })
      .catch(() => {
        /* server asleep or unreachable: keep the built-in or remembered branding */
      });
    return () => {
      cancelled = true;
    };
  }, []);
  return <BrandingContext.Provider value={branding}>{children}</BrandingContext.Provider>;
}

export function useBranding(): Branding {
  return useContext(BrandingContext);
}
