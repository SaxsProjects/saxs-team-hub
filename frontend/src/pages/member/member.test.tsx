import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { MyPayouts } from "./MyPayouts";
import { MyTaskOrders } from "./MyTaskOrders";
import { Onboarding } from "./Onboarding";
import { TwoFactorDialog } from "../../components/TwoFactor";

const auth = vi.hoisted(() => ({
  me: {
    email: "lerato@saxsprojects.co.za", full_name: "Lerato Dube", role: "member", totp_enabled: false, two_factor_required: false,
    role_key: "junior_developer", role_title: "Junior Developer", onboarding_done: 0, onboarding_total: 3, onboarding_complete: false,
  } as Record<string, unknown>,
}));
vi.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ me: auth.me, signOut: vi.fn() }) }));

type Call = { url: string; method: string; body: unknown };

function json(status: number, body: unknown): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Renders one screen against a fake API; `routes` maps "METHOD /path" (or "/path" for GET) to a response body. */
function renderPage(page: ReactNode, routes: Record<string, unknown>, path = "/") {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = init.method ?? "GET";
      const p = new URL(url).pathname;
      calls.push({ url: p, method, body: init.body ? JSON.parse(String(init.body)) : undefined });
      let hit = routes[`${method} ${p}`] ?? (method === "GET" ? routes[p] : undefined);
      if (typeof hit === "function") hit = hit();
      return hit === undefined ? json(404, { detail: "Not found" }) : json(200, hit);
    }),
  );
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>{page}</MemoryRouter>
    </QueryClientProvider>,
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

const ORDER = {
  id: 21, number: "SP-TO-2026-021", person_id: 5, title: "Polish the mobile navigation", deliverable: "Tidy the menu.",
  fee_cents: 35000, due_on: "2026-11-28", fee_terms: "standard", status: "confirmed", submitted_at: null, review_due_on: null,
  review_note: null, accepted_on: null, created_at: "2026-11-20T08:00:00Z", review_overdue: false,
};

describe("My Task Orders", () => {
  it("rejects a link that isn't https, then submits the link and note together", async () => {
    const user = userEvent.setup();
    const calls = renderPage(<MyTaskOrders />, {
      "/api/me/task-orders": [ORDER],
      "POST /api/me/task-orders/21/submit": { ...ORDER, status: "submitted", review_due_on: "2026-12-01" },
    });
    const link = await screen.findByLabelText("Delivery link");
    await user.type(link, "github.com/x");
    await user.click(screen.getByRole("button", { name: "Submit for review" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("must start with https://");
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await user.clear(link);
    await user.type(link, "https://github.com/SaxsProjects/demo/pull/1");
    await user.type(screen.getByLabelText("Delivery note"), "Menu spacing fixed.");
    await user.click(screen.getByRole("button", { name: "Submit for review" }));
    await screen.findByText("SP-TO-2026-021 submitted for review.");
    const submit = calls.find((c) => c.method === "POST")!;
    expect(submit.url).toBe("/api/me/task-orders/21/submit");
    expect(submit.body).toEqual({ note: "Delivery link: https://github.com/SaxsProjects/demo/pull/1\n\nMenu spacing fixed." });
  });

  it("confirms a proposed task from the detail panel", async () => {
    const user = userEvent.setup();
    const proposed = { ...ORDER, id: 23, number: "SP-TO-2026-023", status: "proposed" };
    const calls = renderPage(<MyTaskOrders />, {
      "/api/me/task-orders": [proposed],
      "POST /api/me/task-orders/23/confirm": { ...proposed, status: "confirmed" },
    });
    await user.click(await screen.findByRole("button", { name: "Confirm task" }));
    await screen.findByText("SP-TO-2026-023 confirmed. You can start the work.");
    expect(calls.filter((c) => c.method === "POST").map((c) => c.url)).toEqual(["/api/me/task-orders/23/confirm"]);
  });
});

describe("My payouts", () => {
  const overview = {
    today: "2026-11-26", current_rate_bp: 1500, owed_cents: 420000, due_now_cents: 270000, due_now_count: 1, can_request_payment_count: 1,
    next_due_on: "2026-12-02", waiting_for_first_payment_cents: 0, paid_this_year_cents: 0, task_orders_to_confirm: 0,
    task_orders_in_progress: 0, task_orders_awaiting_review: 0, onboarding_open: 0,
  };
  const due = {
    id: 27, kind: "revenue_share", project_id: 26, person_id: 5, task_order_id: null, amount_cents: 270000, due_at: "2026-11-26",
    paid_at: null, payment_requested_at: null, eft_reference: null, statement_number: "SP-PS-2026-027",
    calculation: { received_to_date_cents: 3600000, costs_to_date_cents: 0, net_income_cents: 3600000, rate_bp: 1500, work_share_bp: 5000 },
  };

  it("shows how the amount was calculated and requests payment for a due payout", async () => {
    const user = userEvent.setup();
    const calls = renderPage(<MyPayouts />, {
      "/api/me/overview": overview,
      "/api/me/payouts": [due, { ...due, id: 30, due_at: "2026-12-02", statement_number: "SP-PS-2026-030", amount_cents: 150000 }],
      "/api/me/projects": [{ project_id: 26, project: "Client portal", client: "Ubuntu", status: "in_progress", work_share_bp: 5000, rate_bp: 1500, current_rate_bp: 1500, locked_at: null }],
      "POST /api/me/payouts/27/request-payment": { ...due, payment_requested_at: "2026-11-26T10:00:00Z" },
    });
    const panel = await screen.findByRole("region", { name: "Payout details" });
    expect(within(panel).getByText("Client portal")).toBeInTheDocument();
    expect(within(panel).getAllByText("R36 000.00", { selector: "dd" })).toHaveLength(2); // received and net (no costs)
    expect(within(panel).getByText("50%")).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Request payment" }));
    await screen.findByText(/Payment requested for SP-PS-2026-027/);
    expect(calls.find((c) => c.method === "POST")?.url).toBe("/api/me/payouts/27/request-payment");
  });

  it("opens the payout named in the link", async () => {
    renderPage(
      <MyPayouts />,
      { "/api/me/overview": overview, "/api/me/payouts": [due, { ...due, id: 30, due_at: "2026-12-02", statement_number: "SP-PS-2026-030" }], "/api/me/projects": [] },
      "/my/payouts?payout=30",
    );
    const panel = await screen.findByRole("region", { name: "Payout details" });
    await waitFor(() => expect(within(panel).getByText("SP-PS-2026-030")).toBeInTheDocument());
    expect(within(panel).queryByRole("button", { name: "Request payment" })).not.toBeInTheDocument(); // not due yet
  });
});

describe("Onboarding", () => {
  const step = (id: number, key: string, item: string, who: string, action: string, done = false) => ({
    id, key, item, position: id, who, action, member_can_complete: who !== "founder", done, done_at: done ? "2026-11-26T10:00:00Z" : null,
  });

  it("shows the checklist for the member's role and lets them do each step on the page", async () => {
    const user = userEvent.setup();
    const items = [
      step(1, "agreement_signed", "Contractor agreement signed", "founder", "documents"),
      step(2, "two_factor", "Turn on two-factor authentication", "auto", "two_factor"),
      step(3, "standards_read", "Read the coding and security standards", "member", "read"),
    ];
    const calls = renderPage(<Onboarding />, {
      "/api/me/onboarding": items,
      "PATCH /api/me/onboarding/3": { ...items[2], done: true, done_at: "2026-11-26T10:00:00Z" },
    });
    expect(await screen.findByText("0 of 3 complete")).toBeInTheDocument();
    expect(screen.getByText("Junior Developer")).toBeInTheDocument(); // they always see their role
    // Their own next step opens first (the agreement is the founder's): two-factor, turned on right here.
    expect(screen.getByText("Two-factor authentication is your next step.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Turn on two-factor" })).toBeInTheDocument();

    // The founder files the agreement; the member is pointed to their documents.
    await user.click(screen.getByText("Contractor agreement"));
    expect(screen.getByRole("link", { name: "Open my documents" })).toBeInTheDocument();
    expect(screen.getAllByText("Founder").length).toBeGreaterThan(0);

    // The reading is the junior developer's, and is confirmed on the page.
    await user.click(screen.getByText("Team standards"));
    expect(screen.getByText("Coding and security standards")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "I’ve read and understood this" }));
    await screen.findByText("“Team standards” is done.");
    expect(calls.find((c) => c.method === "PATCH")).toMatchObject({ url: "/api/me/onboarding/3", body: { done: true } });
  });

  it("shows a finished state when the last step is done, then onboarding is gone", async () => {
    const user = userEvent.setup();
    let items = [
      step(1, "agreement_signed", "Contractor agreement signed", "founder", "documents", true),
      step(2, "channel_joined", "Join the team channel and say hello", "member", "tick"),
    ];
    renderPage(<Onboarding />, {
      "/api/me/onboarding": () => items,
      "PATCH /api/me/onboarding/2": () => {
        items = items.map((i) => ({ ...i, done: true }));
        return items[1];
      },
    });
    await user.click(await screen.findByRole("button", { name: "I’ve joined" }));
    expect(await screen.findByText("You’re fully set up")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to my overview" })).toHaveAttribute("href", "/");
  });

  it("sends a member whose checklist is finished straight to their overview", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json(200, [step(1, "agreement_signed", "Contractor agreement signed", "founder", "documents", true)])),
    );
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/my/onboarding"]}>
          <Routes>
            <Route path="/" element={<p>Overview</p>} />
            <Route path="/my/onboarding" element={<Onboarding />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Overview")).toBeInTheDocument();
  });
});

describe("Turn on two-factor", () => {
  it("asks for the password before showing the QR code", async () => {
    const user = userEvent.setup();
    const done = vi.fn();
    const calls = renderPage(<TwoFactorDialog onClose={vi.fn()} onDone={done} />, {
      "POST /api/auth/2fa/setup": { secret: "JBSWY3DPEHPK3PXP", otpauth_uri: "otpauth://totp/x", qr_svg: "data:image/svg+xml;base64,PHN2Zy8+" },
      "POST /api/auth/2fa/enable": {},
    });
    expect(screen.queryByLabelText("6-digit code")).not.toBeInTheDocument(); // no QR code before the password
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Your password"), "my-password");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.type(await screen.findByLabelText("6-digit code"), "123456");
    await user.click(screen.getByRole("button", { name: "Turn on" }));
    await waitFor(() => expect(done).toHaveBeenCalled());
    expect(calls.find((c) => c.url === "/api/auth/2fa/setup")?.body).toEqual({ password: "my-password" });
    expect(calls.find((c) => c.url === "/api/auth/2fa/enable")?.body).toEqual({ code: "123456" });
  });
});
