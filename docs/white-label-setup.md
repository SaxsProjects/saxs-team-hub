# Setting up a client's Team Hub (white-label runbook)

One Team Hub per business (see `white-label.md`). This is the checklist for a new client. It follows the same steps
as SaxsProjects' own hub (`deploy.md`), with the client's settings. About 2 hours. Paid plans only: free plans sleep.

Before you start, have these from the client: business name and registered name, their domain (and who manages its
DNS), the owner's full name and email, their brand colour, and their logo (PNG, at most 300 KB, plus a square version).

## 1. Their settings file (5 minutes)

From `backend/`:

    python -m scripts.client_env --name "Acme Salon" --legal-name "Acme Salon (Pty) Ltd" --domain acme.co.za \
        --owner-name "Naledi Khumalo" --primary "#AA3366" --place "Polokwane, South Africa" --out <private-folder>/acme.env

It checks every value as the API will and writes only settings that are not secret: names, addresses, colours,
`ROLE_SET=general`, and the feature switches (proposals, the integration API and volunteer tasks off). Add
`--proposals` if the client quotes for projects. Keep the file in a private folder, not in the repository.

## 2. Database (Neon, 15 minutes)

1. In Neon, create a project `teamhub-<client>` (PostgreSQL 17, AWS Europe Central / Frankfurt) on a paid plan.
2. Copy the owner connection string (connection pooling off) into a private file as `DATABASE_URL=…`.
3. `python -m scripts.neon_setup <owner-file> <private-folder>/acme-secrets.env` creates the database, the two
   logins and the secrets (`DATABASE_URL`, `MIGRATION_DATABASE_URL`, `SECRET_KEY`, `FIELD_ENCRYPTION_KEY`,
   `JOBS_TOKEN`). Save `FIELD_ENCRYPTION_KEY` in Bitwarden under the client's name: without it their banking details
   and backups cannot be read.

## 3. API (Render, 20 minutes)

1. New > Blueprint > this repository; name the service `teamhub-<client>-api`; choose a paid instance (Starter).
2. Paste both files' values into Environment (step 1 + step 2, except `BACKUP_DATABASE_URL`, which is for backups
   only), plus `ENVIRONMENT=production` and
   `TRUSTED_PROXY_HOPS=1` (already in `render.yaml`).
3. Logos: add Secret Files `logo-full.png` and `logo-mark.png`, then set `BRAND_LOGO_FULL_PATH=/etc/secrets/logo-full.png`
   and `BRAND_LOGO_MARK_PATH=/etc/secrets/logo-mark.png`. Leave both empty to use the Team Hub logos.
4. Email: verify the client's domain in Resend (or use their own Resend account) and set `RESEND_API_KEY` with
   sending access only. `SMTP_FROM` is already their admin address.
5. Custom domain `api.<their-domain>`; the client (or you, with their DNS access) adds the CNAME Render shows.
6. Deploy. Start-up runs the migrations. Then lock the audit log:
   `python -m scripts.neon_setup <owner-file> <private-folder>/acme-secrets.env --after-migrate`

## 4. Web app (Vercel, 15 minutes)

1. In `frontend/vercel.json`, add `https://api.<their-domain>` to `connect-src` and `form-action` (one list shared
   by every Team Hub, because Vercel reads it from the repository). Open a pull request and merge it first.
2. New Vercel project from this repository, root directory `frontend`, environment variable
   `VITE_API_URL=https://api.<their-domain>`.
3. Custom domain `hub.<their-domain>`. The hub and API must share their domain so the sign-in cookie works.

## 5. Owner account and checks (15 minutes)

1. With `DATABASE_URL` set to the app URL from step 2, on your own computer:
   `python -m app.cli create-admin <owner-email>`. It asks for a temporary password privately; give it to the owner
   in person or by phone, never in the same message as the address, and ask them to change it in Settings.
2. `GET https://api.<their-domain>/api/health` returns `database`, `email` (and `signature`, if set) all true;
   `GET /api/public/branding` shows their name, colours and `"features"`.
3. Open `https://hub.<their-domain>`: their logo, name and colours on the sign-in page; sign in as the owner and
   switch on two-factor straight away. `python -m app.cli check-email <owner-email>` sends a test email.
4. Backups: add their read-only backup URL and a new `BACKUP_KEY` to a private backup job (as in `deploy.md`).

## 6. Hand over

Send the owner `owner-guide.md` (as a PDF), walk them through it in a 30-minute call, and invoice the setup fee.
Record the client, their Neon project, Render service, Vercel project and Bitwarden entries in the client register.
