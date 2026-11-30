import { Compass } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router";

/** Shown inside the app for any address the signed-in person has no page at. */
export function NotFound() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  return (
    <div className="page">
      <section className="card" style={{ maxWidth: 560, margin: "48px auto", padding: "40px 32px", textAlign: "center" }}>
        <Compass size={40} aria-hidden="true" style={{ opacity: 0.6 }} />
        <p className="page-sub" style={{ marginTop: 16 }}>Error 404</p>
        <h2 className="page-title" style={{ margin: "8px 0 12px" }}>
          We couldn&apos;t find that page
        </h2>
        <p className="detail-p" style={{ marginBottom: 24 }}>
          There&apos;s nothing at <code style={{ wordBreak: "break-all" }}>{pathname}</code>. The link may be old or mistyped, or the page
          may not be part of your workspace.
        </p>
        <div style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <Link to="/" className="btn btn-primary">
            Go to my overview
          </Link>
          <button type="button" className="btn btn-secondary" onClick={() => navigate(-1)}>
            Go back
          </button>
        </div>
      </section>
    </div>
  );
}
