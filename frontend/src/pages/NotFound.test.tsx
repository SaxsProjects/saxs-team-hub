import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

const auth = vi.hoisted(() => ({ me: null as Record<string, unknown> | null }));
vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({ me: auth.me, loading: false, signOut: vi.fn() }),
}));
import { App } from "../App";

function renderAt(path: string) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify([]), { status: 200, headers: { "Content-Type": "application/json" } })),
  );
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

const member = { id: 2, full_name: "Team Member", email: "m@example.com", role: "member", role_key: null, totp_enabled: true };

describe("Not-found page", () => {
  it("tells a signed-in person the address doesn't exist instead of silently redirecting", async () => {
    auth.me = member;
    renderAt("/no-such-page");
    expect(await screen.findByRole("heading", { name: /couldn't find that page/i })).toBeInTheDocument();
    expect(screen.getByText("/no-such-page")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to my overview" })).toHaveAttribute("href", "/");
  });

  it("takes them to their overview from the button", async () => {
    auth.me = member;
    renderAt("/no-such-page");
    await userEvent.click(await screen.findByRole("link", { name: "Go to my overview" }));
    expect(screen.queryByRole("heading", { name: /couldn't find that page/i })).not.toBeInTheDocument();
  });

  it("still shows sign-in, not the 404 page, to someone signed out", async () => {
    auth.me = null;
    renderAt("/no-such-page");
    expect(screen.queryByRole("heading", { name: /couldn't find that page/i })).not.toBeInTheDocument();
  });
});
