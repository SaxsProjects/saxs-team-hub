import { describe, expect, it } from "vitest";
import { ROLES, displayName, isOwnerRole, memberRoleKeys } from "./roles";

describe("role sets", () => {
  it("offers SaxsProjects roles unless the owner is a general-roles Owner", () => {
    expect(memberRoleKeys("founder_lead_developer")).toContain("junior_developer");
    expect(memberRoleKeys(undefined)).not.toContain("staff");
    expect(memberRoleKeys("owner")).toEqual(["manager", "staff"]);
  });

  it("treats both owner roles as the owner", () => {
    expect(isOwnerRole("founder_lead_developer")).toBe(true);
    expect(isOwnerRole("owner")).toBe(true);
    expect(isOwnerRole("manager")).toBe(false);
  });

  it("has a title for every role and no built-in owner name", () => {
    expect(ROLES.staff.title).toBe("Staff");
    expect(displayName({ full_name: null, email: "owner@example.com", role: "admin" })).toBe("owner@example.com");
  });
});
