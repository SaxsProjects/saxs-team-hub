import { onSignOutPendingChange, signOutHere, signOutPending } from "./client";

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("sign out", () => {
  it("stops warning once the server confirms the sign-out", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
    const seen: boolean[] = [];
    const stop = onSignOutPendingChange(() => seen.push(signOutPending()));
    expect(await signOutHere()).toBe(true);
    stop();
    expect(seen).toEqual([true, false]); // pending while the request is out, cleared when it lands
    expect(signOutPending()).toBe(false);
  });

  it("keeps the warning when the server can't be reached", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("offline"))));
    expect(await signOutHere()).toBe(false);
    expect(signOutPending()).toBe(true);
  });
});
