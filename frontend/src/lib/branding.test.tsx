import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { applyBranding, BrandingProvider, DEFAULT_BRANDING, sanitize, tint, useBranding } from "./branding";

const PNG = "data:image/png;base64,iVBORw0KGgo=";

function Name() {
  const b = useBranding();
  return <p>{`${b.company_name}|${b.colors.primary}|${b.logo_mark ?? "built-in"}`}</p>;
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.documentElement.removeAttribute("style");
});

describe("branding", () => {
  it("keeps only safe values", () => {
    const b = sanitize({
      company_name: "Acme Salon",
      support_email: "help@acme.example",
      colors: { primary: "red;background:url(x)", primary_hover: "#112233", navy: "#000000" },
      logo_mark: "javascript:alert(1)",
      logo_full: PNG,
    });
    expect(b.company_name).toBe("Acme Salon");
    expect(b.colors.primary).toBe(DEFAULT_BRANDING.colors.primary);
    expect(b.colors.primary_hover).toBe("#112233");
    expect(b.logo_mark).toBeNull();
    expect(b.logo_full).toBe(PNG);
    expect(sanitize({ support_email: "x\" onclick=1" }).support_email).toBe(DEFAULT_BRANDING.support_email);
    expect(sanitize(null)).toEqual(DEFAULT_BRANDING);
  });

  it("mixes tints with white", () => {
    expect(tint("#000000", 0)).toBe("#ffffff");
    expect(tint("#0066ff", 1)).toBe("#0066ff");
  });

  it("sets the colours and leaves the SaxsProjects tints alone", () => {
    applyBranding(DEFAULT_BRANDING);
    const style = document.documentElement.style;
    expect(style.getPropertyValue("--brand")).toBe("#0066FF");
    expect(style.getPropertyValue("--brand-tint")).toBe("");
    applyBranding({ ...DEFAULT_BRANDING, company_name: "Acme", colors: { primary: "#AA3366", primary_hover: "#882255", navy: "#222222" } });
    expect(style.getPropertyValue("--navy")).toBe("#222222");
    expect(style.getPropertyValue("--brand-tint")).not.toBe("");
    expect(document.title).toBe("Acme Team Hub");
  });

  it("loads the server's branding and remembers it", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ company_name: "Acme Salon", colors: { primary: "#AA3366" }, logo_mark: PNG }))),
    );
    render(
      <BrandingProvider>
        <Name />
      </BrandingProvider>,
    );
    expect(await screen.findByText(`Acme Salon|#AA3366|${PNG}`)).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("teamhub.branding")!).company_name).toBe("Acme Salon");
  });

  it("keeps the built-in branding when the server cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new Error("offline"))));
    render(
      <BrandingProvider>
        <Name />
      </BrandingProvider>,
    );
    expect(await screen.findByText("SaxsProjects|#0066FF|built-in")).toBeInTheDocument();
  });
});

describe("feature switches", () => {
  it("keeps every feature on unless the server switches it off", () => {
    expect(sanitize({}).features).toEqual({ proposals: true, integrations: true, volunteer_tasks: true });
    expect(sanitize({ features: { proposals: false, integrations: "no" } }).features).toEqual({
      proposals: false,
      integrations: true,
      volunteer_tasks: true,
    });
  });
});
