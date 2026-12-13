# White-label Team Hub

Goal (year plan item 6, April 2027): sell Team Hub to other small businesses with **their** name, colours and logo.
Offer approved in the Money Engine tracker: **R2,500 setup + R999 a month** per business.

## Model: one Team Hub per business

Every business gets its own copy: its own database, API service and web address. Nothing is shared between
businesses, so one client can never see another's people, money or documents, and no multi-tenant rewrite is needed.

| Piece | Per business |
|---|---|
| Database | A new Postgres database and app role (Neon) |
| API | A new Render web service from this repository, with that business's environment variables |
| Web app | A new Vercel project (`rootDirectory=frontend`) with `VITE_API_URL` pointing at that API |
| Address | e.g. `hub.<their-domain>` and `api.<their-domain>` (same-site, so the sign-in cookie works) |

## Branding settings (done: step 1)

Set on the API service. The web app loads them from `GET /api/public/branding` on every page load and remembers
the last answer, so it opens in the right colours. PDFs use the same logo.

| Setting | Example | Notes |
|---|---|---|
| `COMPANY_NAME` | `Acme Salon` | Shown next to the logo |
| `COMPANY_LEGAL_NAME` | `Acme Salon (Pty) Ltd` | Footer of the sign-in page, documents |
| `PRODUCT_NAME` | `Team Hub` | Can be renamed, e.g. `Staff Portal` |
| `BRAND_PRIMARY` / `BRAND_PRIMARY_HOVER` | `#AA3366` / `#882255` | Hex only (`#RRGGBB`); anything else stops the server starting |
| `BRAND_NAVY` | `#222222` | Menu background and headings |
| `BRAND_LOGO_FULL_PATH` | `/etc/secrets/logo-full.png` | PNG or JPEG, max 300 KB (Render Secret File) |
| `BRAND_LOGO_MARK_PATH` | `/etc/secrets/logo-mark.png` | Square symbol; shown on a white tile in the menu |
| `SUPPORT_EMAIL` | `help@acme.co.za` | The Help link |
| `ROLE_SET` | `general` | Owner, Manager and Staff instead of SaxsProjects' roles |
| `OWNER_NAME` | `Naledi Khumalo` | The name shown for the owner's account |
| `FEATURE_PROPOSALS` | `false` | Hide proposals (on by default) |
| `FEATURE_INTEGRATIONS` | `false` | Hide the integration API and API keys |
| `FEATURE_VOLUNTEER_TASKS` | `false` | Every Task Order needs a fee |

Leave them unset for SaxsProjects' own Team Hub. Logos are sent as `data:` images, so no change to the web app's
content-security policy is needed for a new business. The web app also checks every value (hex colours, PNG/JPEG data only).

The web app's `vercel.json` content-security policy names `https://api.saxsprojects.co.za` in `connect-src` and
`form-action`: change it to the business's API address in their Vercel project.

## Before the first client (steps 2-4)

2. **General roles (done).** `ROLE_SET=general` switches to Owner, Manager and Staff (`backend/app/roles.py`,
   `frontend/src/lib/roles.ts`); offer titles containing manager, supervisor, head or lead become Manager, anything
   else Staff. `OWNER_NAME` sets the owner's display name. Still to come, if a client asks: onboarding checklists the
   owner can edit in the app (today they are fixed per role).
3. **Feature switches (done).** `FEATURE_PROPOSALS`, `FEATURE_INTEGRATIONS` (the SAXI-OS integration API and API
   keys) and `FEATURE_VOLUNTEER_TASKS` (no-fee Task Orders), all on by default; switched off, the pages leave the menu
   and the API answers 404. The Discord webhook is off while `DISCORD_WEBHOOK_URL` is empty, and the Role toolkit's
   SaxsProjects downloads and GitHub links only appear with SaxsProjects' roles (step 2). Task Orders and payouts stay:
   they are how work is assigned and paid in every Team Hub.
4. **Setup runbook and owner guide (done).** `white-label-setup.md` is the checklist for a new client (about 2 hours);
   `python -m scripts.client_env` writes and checks the client's settings; `owner-guide.md` is for the owner.

Pricing check: Render's paid web service (about US$7/month) plus a Neon database fit inside R999/month; the free plans
sleep and are not suitable for a paying client.
