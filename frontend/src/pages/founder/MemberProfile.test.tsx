import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";

vi.mock("../../auth/AuthContext", () => ({
  useAuth: () => ({ me: { full_name: "Founder", email: "f@example.com", totp_enabled: true }, signOut: vi.fn() }),
}));
import { PreviewProvider } from "../../components/DocumentPreview";
import { MemberProfile } from "./MemberProfile";

const person = (hasBank: boolean) => ({
  id: 7, full_name: "Lerato Dube", email: "l@example.com", login_email: null, sign_in_email: "l@example.com", phone: null,
  status: "onboarded", rate_bp: 0, fee_terms: "volunteer", created_at: "2026-11-20T08:00:00Z",
  has_sensitive_details: hasBank, avatar_url: null, role_key: null, role_title: null, github_username: null,
});

function renderProfile(hasBank: boolean) {
  const paths: string[] = [];
  const routes: Record<string, unknown> = {
    "/api/people/7": person(hasBank),
    "/api/people/7/onboarding": [],
    "/api/people/7/rates": [],
    "/api/people/7/documents": [],
    "/api/payouts": [],
    "/api/pipeline": { stages: {} },
    "/api/people/7/sensitive": { bank_name: "Test Bank", account_holder: "L Dube", account_number: "******1234", branch_code: "000000", account_type: "cheque" },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const p = new URL(url).pathname;
      paths.push(p);
      const body = routes[p];
      return new Response(JSON.stringify(body ?? { detail: "Not found" }), { status: body === undefined ? 404 : 200, headers: { "Content-Type": "application/json" } });
    }),
  );
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/team/7"]}>
        <PreviewProvider>
          <Routes>
            <Route path="/team/:id" element={<MemberProfile />} />
          </Routes>
        </PreviewProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return paths;
}

afterEach(() => vi.unstubAllGlobals());

describe("Member profile banking details", () => {
  it("doesn't ask for banking details the member hasn't captured", async () => {
    const paths = renderProfile(false);
    expect(await screen.findByText(/Not captured yet/)).toBeInTheDocument();
    expect(paths).not.toContain("/api/people/7/sensitive");
  });

  it("loads the masked details when the member has captured them", async () => {
    const paths = renderProfile(true);
    expect(await screen.findByText("Test Bank")).toBeInTheDocument();
    expect(paths).toContain("/api/people/7/sensitive");
    expect(screen.queryByText(/Not captured yet/)).not.toBeInTheDocument();
  });
});
