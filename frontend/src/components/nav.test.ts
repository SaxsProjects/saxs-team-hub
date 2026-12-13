import type { Me } from "../api/types";
import { founderNav, memberNav } from "./nav";

const base = {
  id: 2, email: "a@example.com", role: "member", person_id: 1, totp_enabled: false, two_factor_required: false,
  full_name: "A", avatar_url: null, role_title: null, onboarding_done: 0, onboarding_total: 9,
} as const;
const me = (over: Partial<Me>): Me => ({ ...base, role_key: null, onboarding_complete: false, ...over }) as Me;
const paths = (m: Me) => memberNav(m).map((i) => i.to);

describe("member menu", () => {
  it("shows Onboarding only until the checklist is finished", () => {
    expect(paths(me({ onboarding_complete: false }))).toContain("/my/onboarding");
    expect(paths(me({ onboarding_complete: true }))).not.toContain("/my/onboarding");
  });

  it("gives each role its own tool", () => {
    const label = (role_key: Me["role_key"]) => memberNav(me({ role_key })).find((i) => i.to === "/my/toolkit")?.label;
    expect(label("junior_developer")).toBe("Developer toolkit");
    expect(label("operations_hr")).toBe("HR toolkit");
    expect(label("business_development_finance")).toBe("Sales playbook");
    expect(label("content_communications")).toBe("Brand kit");
    expect(label(null)).toBeUndefined();
  });
});

describe("founder menu", () => {
  it("drops Proposals when the feature is off", () => {
    expect(founderNav({ proposals: true }).some((i) => i.to === "/proposals")).toBe(true);
    expect(founderNav({ proposals: false }).some((i) => i.to === "/proposals")).toBe(false);
  });
});
