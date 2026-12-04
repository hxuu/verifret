# Verification pilot setup

Open the verification workspace at `/workspace` in the normal Verifret web app. The pilot supports PDF, XLSX, JPEG, and PNG files up to 10 MiB. Use synthetic documents only.

## Supabase, accounts and administrators

Apply the migrations in `supabase/migrations` to a Supabase project. Keep the `verification` schema out of the PostgREST exposed schemas. Enable the Auth email provider and public sign-up. Set a minimum password length of 10. Enable TOTP enrollment and verification in Supabase Auth for report approval. Use HTTPS for the web app and API when deploying to a public host.

Add these URLs to the Supabase Auth redirect allowlist:

- `https://<web-origin>/auth/callback` for sign-up confirmation, invitations, password resets and email changes;
- `https://<web-origin>/workspace` for invitation emails sent before this release.

The `20261204000500_accounts.sql` migration:

- creates `verification.profiles` with each account's name, company, role (`reviewer` or `admin`) and status (`active` or `suspended`);
- creates the profile and a private workspace automatically for every new Supabase Auth user, including invited and self-registered users, and backfills existing users;
- blocks role or status changes unless they come from an active administrator acting on another account, and always keeps one active administrator;
- adds per-workspace sensitive terms and the archive columns for shipment files and documents.

Create the first administrator once from the SQL editor. The function creates and confirms the Auth account when it does not exist, then promotes it:

```sql
select verification.create_admin('you@company.dz', 'a-long-temporary-password', 'Your Name');
```

Sign in at `/login` and change the password from **My account**. Local `supabase start` runs `supabase/seed.sql`, which creates `admin@verifret.local` / `Verifret-Admin-2026` for development only.

Administrators manage everyone from **Accounts & access** in the workspace: invite by email or create with a password, edit names and companies, promote or demote, suspend or reactivate, send a password link, and delete accounts whose workspace holds no shipment files. Set `IC_SUPABASE_SERVICE_ROLE_KEY` on the API for invitations, password links, deletion and session bans. Without it, roles, profile edits and suspension still work; the API refuses suspended accounts on every request.

## Web and API

Use Node.js 22 or later for the web app. Copy the web example variables from `apps/web/.env.example` into `apps/web/.env.local`. Set the Supabase URL and publishable key. Set `NEXT_PUBLIC_VERIFRET_API_URL` to the browser-accessible API origin.

Set `IC_SUPABASE_URL` and `IC_SUPABASE_PUBLISHABLE_KEY` for the API. Set `IC_SUPABASE_SERVICE_ROLE_KEY` (server only, never in the web app) and `IC_WEB_ORIGIN` to the public web origin used in invitation links. Set `IC_DATABASE_URL` to a Supabase Postgres connection URL using the `postgresql+psycopg://` scheme. The database login must be a member of `verifret_runtime`. Use a dedicated login with only this membership for deployment. Configure `IC_CORS_ORIGINS` with the web origin.

The API verifies each bearer token through Supabase Auth. It uses `verifret_runtime` for database access and the reviewer's bearer token for the private originals bucket.

Run the API on Linux with Bubblewrap and unprivileged user namespaces enabled. The parser requires its own network namespace and fails closed when isolation is unavailable. Turn off API HTTP access logging with `uvicorn app.main:app --no-access-log` and omit request bodies and headers from ingress and tracing logs.

## Local browser acceptance

Run the opt-in browser tests against a disposable Supabase stack. The suite creates two synthetic invitations and exercises sign-in, document intake and safe previews, workspace isolation, field confirmation, acknowledgments, chronology, cross-document equations, and PDF approval with MFA. It also replays 30 synthetic operations through the signed-in API.

Install the Supabase CLI and Docker. Start the local stack from the repository root using `supabase start`. It applies the migrations and starts Supabase on port 55321 and Postgres on port 55322.

In separate Bash terminals at the repository root, source the local configuration and start the API and web application.

```bash
source apps/api/acceptance/local_env.sh
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-acceptance.txt
python -m uvicorn app.main:app --port 8000 --no-access-log
```

```bash
source apps/api/acceptance/local_env.sh
cd apps/web
npm ci
npm run dev
```

Run the suite from another Bash terminal at the repository root.

```bash
source apps/api/acceptance/local_env.sh
cd apps/api
source .venv/bin/activate
python -m playwright install chromium
VERIFRET_PILOT_ACCEPTANCE=1 python -m pytest acceptance/pilot_browser.py -qs
```

Set `VERIFRET_ACCEPTANCE_CHROMIUM` to a local Chromium executable to use it instead of the Playwright download. Use `supabase stop` when you finish with the local stack.
