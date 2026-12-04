# Verification pilot setup

Open the verification workspace at `/workspace` in the normal Verifret web app. The pilot supports PDF, XLSX, JPEG, and PNG files up to 10 MiB. Use synthetic documents only.

## Supabase and invitations

Apply the migrations in `supabase/migrations` to a Supabase project. Keep the `verification` schema out of the PostgREST exposed schemas. Set the web origin and its `/workspace` URL in the Supabase Auth redirect allowlist. Disable public sign-up and enable the Auth email provider. Enable TOTP enrollment and verification in Supabase Auth for report approval. Use HTTPS for the web app and API when deploying to a public host.

Invite each reviewer through Supabase Auth with `/workspace` as the redirect target. Use the invited user's Supabase Auth UUID to create its workspace with the SQL editor. Grant access only to reviewers taking part in the synthetic pilot.

```sql
insert into verification.workspaces (reviewer_id)
values ('00000000-0000-0000-0000-000000000000');
```

The reviewer opens the invite link, sets their password, and reaches the workspace. They can use the same password to sign in again.

## Web and API

Use Node.js 22 or later for the web app. Copy the web example variables from `apps/web/.env.example` into `apps/web/.env.local`. Set the Supabase URL and publishable key. Set `NEXT_PUBLIC_VERIFRET_API_URL` to the browser-accessible API origin.

Set `IC_SUPABASE_URL` and `IC_SUPABASE_PUBLISHABLE_KEY` for the API. Set `IC_DATABASE_URL` to a Supabase Postgres connection URL using the `postgresql+psycopg://` scheme. The database login must be a member of `verifret_runtime`. Use a dedicated login with only this membership for deployment. Configure `IC_CORS_ORIGINS` with the web origin.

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
