# Team Hub backend

FastAPI + SQLAlchemy + Alembic, PostgreSQL in production (Neon), SQLite for local development and tests.
Interactive API docs are at `/docs` when `ENVIRONMENT` is not `production`.

## API overview

| Area | Endpoints | Who |
|---|---|---|
| Auth | `POST /api/auth/login` · `POST /api/auth/set-password` (invite or reset link) · `POST /api/auth/forgot-password` · `POST /api/auth/change-password` (returns a new token, signs out other sessions) · `GET /api/auth/me` · `POST /api/auth/2fa/setup` (needs the current password; returns the setup key and a QR code) · `POST /api/auth/2fa/enable` (wrong passwords and codes have their own limit, separate from sign-in) · `POST /api/auth/2fa/disable` (password and a current code; not for the founder while two-factor is required) | everyone |
| People | `GET/POST /api/people` · `GET/PATCH/DELETE /api/people/{id}` (a rate change takes `rate_bp`, `rate_review_note` and optional `rate_effective_from`; `fee_terms` is `standard` or `deferred`) · `GET /api/people/{id}/rates` · `POST /api/people/{id}/stage` · `PUT/GET /api/people/{id}/sensitive` · `GET/POST /api/people/{id}/documents` · `POST /api/people/{id}/invite` (new set-password link) · `POST /api/people/{id}/access` (`{"active": false}` at offboarding signs them out everywhere) | admin |
| Offers | `GET/POST /api/offers` · `GET/PATCH /api/offers/{id}` · `POST /api/offers/{id}/pdf` · `POST /api/offers/{id}/send` · `POST /api/offers/{id}/revoke` · `GET /api/pipeline` | admin |
| Candidate link | `GET /api/public/offers/{token}` · `GET …/{token}/pdf` · `POST …/{token}/accept` · `POST …/{token}/decline` | anyone with the link |
| Onboarding | `GET /api/people/{id}/onboarding` · `PATCH /api/onboarding/{item}` | admin |
| Projects & payouts | `GET/POST /api/projects` · `GET/PATCH /api/projects/{id}` · `PUT /api/projects/{id}/contributors` · `DELETE …/contributors/{person}` · `POST …/lock` · `POST …/costs` · `POST …/payments` · `GET /api/payouts` (`?unpaid=true`, `?requested=true`) · `POST /api/payouts/{id}/paid` | admin |
| Task Orders | `GET/POST /api/task-orders` (`?status_filter=`, `?person_id=`, `?review_overdue=true`) · `GET/PATCH /api/task-orders/{id}` (PATCH only before the contractor confirms) · `POST …/accept` (creates the fee payout) · `POST …/request-changes` · `POST …/cancel` | admin |
| Statements | `GET /api/payouts/{id}/statement.pdf` (revenue share or task fee) | admin, or the contributor it belongs to |
| Clients | `GET/POST /api/clients` · `GET/PATCH /api/clients/{id}` | admin |
| Quotations | `GET/POST /api/quotations` · `GET/PATCH/DELETE /api/quotations/{id}` (drafts only) · `POST …/issue` · `POST …/accept` (creates the project) · `POST …/decline` · `GET …/pdf` | admin |
| Invoices | `GET/POST /api/invoices` (from an accepted quotation, optionally `portion_percent` for a deposit) · `GET/PATCH/DELETE /api/invoices/{id}` (drafts only) · `POST …/issue` · `POST …/payments` (issues a receipt, triggers payouts) · `POST …/credit-notes` · `GET …/receipts` · `GET …/credit-notes` · `GET …/pdf` | admin |
| Receipts & credit notes | `GET /api/receipts/{id}/pdf` · `GET /api/credit-notes/{id}/pdf` | admin |
| Finance overview | `GET /api/finance/readiness` (what is still missing, never the values) · `GET /api/finance/summary` | admin |
| Team member | `GET /api/me/profile` · `GET/PATCH /api/me/onboarding` · `PUT /api/me/github` (shares their GitHub username with the founder) · `PUT/DELETE /api/me/avatar` · `GET /api/me/avatar.jpg` (their photo as a JPEG, to use in Zoho Mail) · `PUT/GET /api/me/sensitive` · `GET /api/me/projects` · `GET /api/me/payouts` · `POST /api/me/payouts/{id}/request-payment` (once due; reminder allowed after 3 days; emails the founder) · `GET /api/me/rates` · `GET /api/me/task-orders` · `POST /api/me/task-orders/{id}/confirm` · `POST …/decline` · `POST …/submit` · `GET /api/me/documents` · `GET /api/documents/{id}` | the member, own data only |
| Role views | `GET /api/team/onboarding` (everyone's checklist progress, the same numbers as the founder's overview) · `GET /api/business/summary` (money received, invoices outstanding and overdue, proposals and quotations waiting, enquiries; totals only) | Operations & HR, and Business Development & Finance respectively (and the founder); no contact, banking or pay details |
| System | `GET /api/health` · `GET /api/audit` (admin) · `POST /api/jobs/daily` (`X-Jobs-Token`) | |

## Pages for email links

People who click links in emails don't need any frontend: the backend serves simple, accessible HTML pages (no JavaScript) that use exactly the same rules as the API.

| Page | Who | What |
|---|---|---|
| `/offer/<token>` | candidate | Read the offer, open the PDF, accept by typing their full name, or decline with an optional reason |
| `/set-password?token=…` | new team member | Choose a password from the invite link (valid 7 days) |
| `/forgot-password` → `/reset-password?token=…` | team member / founder | Request and use a 1-hour reset link |

Set `FRONTEND_URL` to the API's own URL until the React frontend exists, so email links point at these pages. The founder can manage everything else from the interactive API docs at `/docs` (set `ENABLE_API_DOCS=true` in production; every admin action still needs a signed-in admin with two-factor on).

## Sessions

Trusted devices and passkeys (`app/devices.py`, `app/routers/devices.py`): `GET /api/auth/device` (whose device this
is), `POST /api/auth/unlock` (password only), `POST /api/auth/unlock/passkey/options` + `/unlock/passkey`,
`POST /api/auth/passkeys/options` + `/passkeys` (add a passkey to this device), `GET /api/auth/devices`,
`DELETE /api/auth/devices/{id}`, `POST /api/auth/forget-device`. Login takes `trust_device`. A password reset needs the
two-factor code when two-factor is on (`totp_code`) and untrusts every device. See docs/deploy.md, "Trusted devices".

Sessions are 60-minute tokens. Changing or resetting a password, or turning a member's access off, signs that account out everywhere: tokens issued before that moment are rejected.

## How the rules from the plan are enforced

- **Offer links:** 256-bit random tokens; only the SHA-256 hash is stored. A link expires at 23:59 SAST on the deadline, can be answered once, and stops working when revoked or re-sent.
- **Proof of acceptance:** the candidate must tick the confirmation box and type their full name exactly as on the offer. The response stores the timestamp, IP address, browser and a hash of the exact offer version (role, reference, deadline, message and the proposal PDF's SHA-256). An acceptance-record PDF is generated, stored and emailed to the candidate.
- **Pipeline:** `draft → sent → viewed → accepted / declined / expired → agreement_signed → onboarded`. Every change is written to the append-only audit log.
- **Notifications:** the founder (`ADMIN_NOTIFY_EMAIL`) is emailed when an offer is viewed (first time), accepted, declined or expires. The candidate gets a confirmation after responding. Accepting also creates their team-member account and emails a 7-day set-password link.
- **Onboarding:** the 7-item checklist from the plan is created on acceptance. Members can tick "channel joined" and "standards read" themselves; the founder confirms the rest. Saving banking details or uploading the signed agreement ticks those items automatically.
- **Payouts:** money is integer cents; rates and shares are basis points. Shares lock when the project moves to `in_progress` or the first client payment is recorded. Each client payment creates payouts for what each contributor has *newly* earned:
  `earned_to_date = max(0, received_to_date − costs_to_date) × rate × share`, `payout = earned_to_date − already_paid`.
  This handles instalments, never claws back, and makes later costs reduce later payouts. Payouts are due 7 days after the client payment.
- **Rate history:** a rate change (15% ↔ 20%) needs a written-review note and is stored in `rate_periods` with the date it applies from (default today; it can be dated ahead or back to the review's date). The developer agreement says the 20% rate applies *from the date* of the written review and that each instalment is shared as it is received, so **each instalment is shared at the rate in force on the day it was received**. Direct costs are set against the earliest instalments first, and everything is rounded once:
  `slice_j = max(0, R_j − C) − max(0, R_(j−1) − C)`, `earned_to_date = Σ slice_j × rate_j × share`.
  With one rate throughout this is the same as the formula above. A review recorded late but dated earlier pays the difference on the next instalment; nothing is ever clawed back. The statement lists each instalment's rate when a project was paid at more than one rate.
- **Task Orders (task-fee contractors):** `proposed → confirmed → submitted → accepted`, or `declined` by the contractor, or `cancelled` by the founder before submission; `request-changes` sends a submission back with a note. A Task Order is numbered `SP-TO-YYYY-NNN`, can be edited only until the contractor confirms it, and copies the person's `fee_terms`. Accepting it creates a `task_fee` payout with its own `SP-PS` statement:
  - `standard` terms: due 7 days after acceptance.
  - `deferred` terms (agreements SP/ICA/2026/004 and 005): a task accepted before the First Client Payment waits (no due date) and becomes due 30 days after that payment; a task accepted on or after it is due 7 days after acceptance. The First Client Payment is the earliest project payment or invoice receipt; recording it releases waiting fees automatically.
  - The founder reviews a submission within 5 days. Late reviews are flagged (`review_overdue`) and emailed by the daily job.
- **POPIA:** banking and ID details are encrypted (Fernet) and masked unless the founder explicitly reveals them (which is audited). Every offer page shows a privacy notice. The daily job deletes candidates who declined or let the offer expire after `DECLINED_RETENTION_DAYS` (365). The audit log stores ids, not names or contact details.
- **Security:** argon2 password hashing, 60-minute JWT sessions, TOTP two-factor required for the admin in production, rate limiting on login and offer links, CORS allow-list, security headers (HSTS in production), PDF-only uploads up to 10 MB (checked by content, not file name). In production the app refuses to start without strong secrets, PostgreSQL and SMTP.
- **Documents:** stored in the database with SHA-256 and a version number, so signed records survive redeploys.

## Daily jobs

`python -m app.cli daily-jobs` or `POST /api/jobs/daily` with `X-Jobs-Token`. It expires overdue offers (and emails the founder, which is the "day after the deadline" reminder), emails a list of payouts that are due (revenue share and task fees) and of task reviews past their 5-day deadline, expires quotations past their validity date, emails a list of overdue invoices, and applies POPIA retention. `.github/workflows/daily-jobs.yml` calls it every morning once the `TEAM_HUB_API_URL` and `TEAM_HUB_JOBS_TOKEN` repository secrets are set.

## Finance: quotations, invoices, receipts and credit notes

- **Numbers** (`SP-Q-0001`, `SP-INV-`, `SP-R-`, `SP-CN-`, `SP-PS-`, `SP-TO-`, `SP-OFF-`, `SP-PRO-`, `SP-SOA-`, `SP-CERT-`) come from `document_sequences`. The row is locked while a number is taken, inside the same transaction as the document, so numbers never repeat and a failed request never leaves a gap. Since v2.0 the counter is continuous and never resets (no year in the number); it starts after the numbers issued under the old yearly scheme. `tests/test_numbering_postgres.py` issues 50 invoices in parallel against PostgreSQL to prove it.
- **Drafts** can be edited or deleted. They have no number, their PDF is a preview with a DRAFT watermark, and they are never signed.
- **Issuing** assigns the number, renders the PDF once, and stores it in `documents` with its SHA-256. Later downloads return exactly those bytes. Issued documents cannot be changed (HTTP 409): an invoice is corrected with a credit note.
- **Money** is integer cents. VAT is added only once `COMPANY_VAT_NUMBER` is set (then invoices say TAX INVOICE). Payouts are calculated on money received excluding VAT.
- **Payments** on an invoice issue a receipt automatically and, when the invoice belongs to a project, record the client payment that creates contributor payouts (the same rule as `POST /projects/{id}/payments`).
- **Deposits:** `POST /api/invoices {"quotation_id": 1, "portion_percent": 50}` bills 50%; a later `{"quotation_id": 1}` bills whatever is left. A quotation can never be invoiced for more than its total.

### Signed documents

The director's signature is printed on **issued quotations, receipts, credit notes, payout statements and offer acceptance records**. Invoices carry the banking details instead, and drafts are never signed.

The signature image is never stored in the repository. Set it as configuration:

| Variable | Purpose |
|---|---|
| `SIGNATURE_IMAGE_PATH` | Path to a PNG or JPEG (max 1 MB). On Render, add a **Secret File** named `signature.png` and set this to `/etc/secrets/signature.png` |
| `SIGNATURE_IMAGE_BASE64` | Alternative: the image as base64 |
| `SIGNATORY_NAME`, `SIGNATORY_TITLE` | Printed under the signature (title defaults to Director) |

Production refuses to start without the signature, and the app checks the image at startup. Quotations, receipts and credit notes cannot be issued until it is set.

### Document previews

Every document is seen before it is issued, sent or downloaded. These endpoints only build the document; nothing is saved,
numbered, signed, audited or emailed:

| Endpoint | Returns |
|---|---|
| `GET /api/quotations/{id}/pdf`, `GET /api/invoices/{id}/pdf` | A draft's watermarked, unsigned PDF (the stored PDF once issued) |
| `POST /api/invoices/{id}/payments/preview` | The receipt a payment would issue (same body and checks as `/payments`) |
| `POST /api/invoices/{id}/credit-notes/preview` | The credit note that would be issued (same body and checks as `/credit-notes`) |
| `POST /api/offers/email-preview` | The email a candidate would get (`person_id`, `role`, `deadline`) |
| `GET /api/offers/{id}/pdf` | The proposal attached to an offer (founder only) |

The web app draws PDFs with pdf.js, so previews work on phones and in the Android app, which saves downloads to
`Downloads/Team Hub` through its `TeamHubFiles` plugin.

### Company details

| Variable | Notes |
|---|---|
| `COMPANY_LEGAL_NAME`, `COMPANY_REGISTRATION_NUMBER`, `COMPANY_VAT_NUMBER` | Invoices cannot be issued until the registration number is set |
| `COMPANY_ADDRESS` | Lines separated by `|` |
| `COMPANY_EMAIL`, `COMPANY_PHONE`, `COMPANY_WEBSITE`, `COMPANY_WHATSAPP` | |
| `COMPANY_TAGLINE`, `COMPANY_SLOGAN` | Printed under the company name and in the footer of every document |
| `COMPANY_BANK_NAME`, `COMPANY_BANK_ACCOUNT_NAME`, `COMPANY_BANK_ACCOUNT_NUMBER`, `COMPANY_BANK_BRANCH_CODE`, `COMPANY_BANK_ACCOUNT_TYPE` | Never committed. Invoices cannot be issued until name, account number and branch code are set |
| `QUOTE_VALID_DAYS` (30), `INVOICE_DUE_DAYS` (7), `DEPOSIT_PERCENT` (50), `VAT_RATE_BP` (1500) | Defaults in brackets |

These variables are the starting values. The founder can change all of them except the trading name and the
signature image in **Settings → Company** (`GET/PUT /api/company`, `app/company.py`): founder only, two-factor
required, the current password for every change (bank account, accounts email and registered name all steer
client payments), every change audited (account numbers masked) and
emailed to `ADMIN_NOTIFY_EMAIL` at once. Saved values are stored encrypted in `company_profile` and win
over the variables. `GET /api/finance/readiness` lists anything still missing.

`GET /api/audit?scope=workspace` returns business activity only; `scope=account` returns sign-ins, security
events and personal settings (shown in Settings → Security instead of Audit history).

## Document layout and the company template library

`app/pdf.py` draws every issued document on the layout of the company templates (logo `app/assets/logo-full.png`, title block, From / To, light-blue box, navy striped table, notes beside the totals and the blue amount bar, footer).

The template library (`app/routers/templates.py`, founder only) keeps the official PDFs: `GET/POST /api/templates`, `PUT /api/templates/{id}`, `POST /api/templates/{id}/versions`, `POST /api/templates/{id}/archive|restore` and `GET /api/templates/{id}/pdf?version=n`. Files are stored as `documents` rows (kind `company_template`); each upload is a row in `company_template_versions`, so earlier versions are never replaced. Templates are archived, never deleted, and every change is audited. The new-offer form can load a template's current version as the proposal.

## Client IP addresses and sign-in limits

- `X-Forwarded-For` is read from the **right**: each proxy appends the address it received the request from, so only the last `TRUSTED_PROXY_HOPS` entries (Render: 1) were written by our infrastructure. Anything to the left was sent by the caller and is ignored. Missing or invalid values fall back to the connecting address. uvicorn runs with `--no-proxy-headers`, so it never trusts the header blindly.
- If the IP recorded on offer acceptances ever shows a Render-internal address after deploying, raise `TRUSTED_PROXY_HOPS` to 2.
- Sign-in has two failure limits on top of the per-IP request limit, and neither can be dodged by changing IP:
  - **Account + IP** (`LOGIN_FAILURES_PER_ACCOUNT_IP`, 10): that IP is locked out of that account for `LOGIN_LOCKOUT_MINUTES` (15). An attacker only locks themselves out, never the owner.
  - **Account, all IPs** (`LOGIN_FAILURES_PER_ACCOUNT`, 50): stops guessing spread over many IPs. While it is hit, only the correct password **and** two-factor code together can sign in, so the owner of a 2FA account (every admin in production) is never locked out. Accounts without 2FA wait for it to expire.
  - **Wrong two-factor codes, all IPs** (`TOTP_FAILURES_PER_ACCOUNT`, 10): whoever is guessing already has the password, so every sign-in to the account is refused until the lock expires (even a correct code), and the owner is emailed to change their password.
  - Locked answers are identical for every email, existing or not, so they reveal nothing.
- IPv6 addresses are grouped by /64 for all of these limits, because one connection usually has a whole /64 to rotate through. IPv4 addresses written in IPv6 form (IPv4-mapped, NAT64, 6to4, Teredo) are limited by their real IPv4 address, so they never share one key.
- Each sign-in attempt reserves its slot in the counters atomically **before** the slow checks (password hashing, database) and gives it back if that step succeeds. A burst of parallel requests cannot slip past a limit, and no lock is ever held while anything slow runs, so hammering one account cannot stall the server. The two-factor alert email is sent on its own thread.
- At most `RESET_EMAILS_PER_ACCOUNT_PER_HOUR` (3) password-reset emails are sent per account; the response is always the same.
- These counters are in memory: correct for one Render instance. Move them to the database or Redis before running more than one. Memory is bounded at 10,000 keys per counter; when full, expired and low-count keys are dropped first and active lockouts are never dropped, so flooding cannot clear a lock.


## Screens API (Phase B backend)

One request per screen, aggregated in the database:

- `GET /api/dashboard` (founder): payouts unpaid / due now / due in 7 days / waiting for the First Client Payment / payment requested / paid this year; invoices outstanding and overdue; quotations awaiting an answer; Task Orders by status and overdue reviews; people by status; money received this year; team onboarding (people who accepted an offer, how many have finished their checklist, and each person's progress), counted from the checklists themselves.
- `GET /api/me/overview` (team member): current rate, amount owed, due now, how many payouts can be requested, next due date, amount coming up later (unpaid, due after today), amount waiting for the First Client Payment, paid this year, Task Orders to confirm / in progress / awaiting review, open onboarding items.
- `GET /api/payment-list.csv` (founder, `?requested_only=true` optional): unpaid payouts that are due, to pay from in the banking app. Deliberately without bank account numbers (beneficiaries live in the bank); cells are protected against spreadsheet formula injection; every export is audited.

## Backups

`scripts/backup.py` writes an encrypted, authenticated logical backup (gzip JSON + Fernet), taken from one database snapshot. `verify` checks a file without a database; `restore` loads into an empty database migrated to the same revision, in one transaction, and moves the id sequences past the restored rows. CI restores a backup into a fresh PostgreSQL database on every change. See `docs/deploy.md` for the monthly routine.

## v2.0 additions

- **Notifications** (`app/notifications.py`, `/api/notifications`): rows saved with the change that caused them (the caller commits); background tasks use `notify_detached`. `notify_admin` writes the bell entry and then the email; the email switches never hide the bell entry.
- **Client follow-ups** (`app/client_finance.py`): reminder stages 1-4, monthly statements and the monthly report, all run by `POST /api/jobs/daily`. Founder switches `client_reminders` and `client_statements` live in `User.notify_prefs`.
- **VAT tracker** (`app/vat.py`): issued invoices in the last 365 days, excluding VAT and less credit notes, against `VAT_COMPULSORY_THRESHOLD_CENTS` (R2.3m) and `VAT_VOLUNTARY_THRESHOLD_CENTS` (R120k).
- **Proposals** (`app/proposals.py`, `/api/proposals`), **certificates** (`app/certificates.py`, `/api/certificates`, public `/verify/<code>`), **reports** (`/api/reports/finance`), **assistant** (`app/assistant.py`, `/api/assistant`).
- **Migration safety**: `python -m scripts.check_migrations` (CI) refuses an `upgrade()` that drops tables or columns or deletes rows unless the line says `# data-safe: <why>`.

## v2.1 additions

- **Website enquiries** (`app/routers/enquiries.py`): `POST /api/public/enquiries` takes a text/plain JSON body (a CORS "simple" request, so no preflight and no cookies), answers only `WEBSITE_ORIGINS`, is rate-limited, and has a honeypot field `website`. Founder endpoints: `GET /api/enquiries`, `PATCH /api/enquiries/{id}`, `POST /api/enquiries/{id}/client`.
- **Discord** (`emailer.post_to_discord`): only `https://discord.com/api/webhooks/...` URLs are used; title and link only, mentions disabled, sent on a background thread.

## v2.2 additions

- **Integration API keys** (`app/routers/integrations.py`): founder endpoints `GET/POST /api/api-keys`, `POST /api/api-keys/{id}/revoke` (two-factor required); system endpoints under `/api/integrations/v1` with `X-Api-Key: sphub_...`. Keys are SHA-256 hashed, scope-checked per route, rate-limited (120/min per IP), and never allow issuing, payments or payouts. SAXI-OS uses this instead of keeping its own invoices. Responses carry no personal information (IDs, statuses, dates, amounts only; clients as "Client N").
