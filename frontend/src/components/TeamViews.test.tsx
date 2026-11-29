import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { rands } from "../lib/format";
import { BusinessNumbersPanel, TeamOnboardingPanel } from "./TeamViews";

function serve(routes: Record<string, unknown>, ui: ReactNode) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const body = routes[new URL(url).pathname];
      return new Response(JSON.stringify(body ?? { detail: "Not found" }), {
        status: body === undefined ? 404 : 200,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

/** Rands as the screen reads them (Testing Library collapses non-breaking spaces). */
const money = (cents: number) => rands(cents).replace(/s+/g, " ");

const row = (id: number, name: string, done: number, total: number, next: string | null) => ({
  person_id: id, full_name: name, role_key: "junior_developer", role_title: "Junior Developer", status: "onboarding",
  avatar_url: null, done, total, complete: done === total, next_step: next,
});

describe("Operations & HR team view", () => {
  it("shows the team's progress without links to private profiles", async () => {
    serve(
      { "/api/team/onboarding": { team: 2, fully_onboarded: 1, members: [row(4, "Sipho Ndlovu", 3, 8, "Add your profile photo"), row(5, "Naledi Khumalo", 7, 7, null)] } },
      <TeamOnboardingPanel />,
    );
    expect(await screen.findByText("1 of 2")).toBeInTheDocument();
    expect(screen.getByText("Sipho Ndlovu")).toBeInTheDocument();
    expect(screen.getByText("3 of 8")).toBeInTheDocument();
    expect(screen.getByText("Add your profile photo")).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});

describe("Business Development & Finance numbers", () => {
  it("shows sales and money totals from the API", async () => {
    serve(
      {
        "/api/business/summary": {
          today: "2026-11-29", received_this_year_cents: 1250000,
          invoices: { outstanding_count: 2, outstanding_cents: 480000, overdue_count: 1, overdue_cents: 80000, draft_count: 1 },
          quotations_awaiting_answer: 1, proposals_by_status: { issued: 3, accepted: 2 }, proposals_open_cents: 900000,
          proposals_accepted_this_year_cents: 2000000, enquiries_by_status: { new: 4, contacted: 2, converted: 1 }, enquiries_this_month: 5,
        },
      },
      <BusinessNumbersPanel />,
    );
    expect(await screen.findByText("Client money received")).toBeInTheDocument();
    expect(await screen.findByText(money(1250000))).toBeInTheDocument();
    expect(screen.getByText(`${money(80000)} overdue`)).toBeInTheDocument();
    expect(screen.getByText("3 sent · 1 quotation waiting")).toBeInTheDocument();
    expect(screen.getByText("5 this month")).toBeInTheDocument();
  });
});
