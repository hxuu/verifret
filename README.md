<img src="apps/web/public/brand/logo-horizontal.svg" alt="Verifret" width="280">

# Verifret

Verifret is an AI-assisted pre-clearance and ERP bridge for Algerian importers. The public demo walks through bank readiness, document audit, landed cost, and micro-import checks using sample data. The signed-in verification pilot lets reviewers upload sea-import documents, confirm evidence, review findings, and approve a PDF report with MFA.

> [!NOTE]
> Use synthetic documents in this pilot. The [sample packets](apps/web/public/samples/README.md) include scenarios for trying the verification workflow.

## Install and run locally

Use Node.js 22 or later with npm for the web app, and Python 3 with venv and pip for the API. Clone the repository and run the web app from the checkout:

```bash
git clone https://github.com/hxuu/verifret.git
cd verifret/apps/web
npm ci
npm run dev
```

Open [the landing page](http://localhost:3000) or [the public demo](http://localhost:3000/demo). Both run without an API or Supabase account.

In a second terminal, run the API from the repository root:

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

Run `curl -fsS http://localhost:8000/api/health` and look for `"status":"ok"`. The default API configuration uses SQLite. For standalone PostgreSQL development, run `docker compose up -d` from the root and copy the API environment example. Enable Swagger locally with `IC_ENABLE_DOCS=true` and open [the API docs](http://localhost:8000/docs).

## Environment variables and signed-in workspace

Copy the templates from the repository root before configuring the pilot:

```bash
cp apps/web/.env.example apps/web/.env.local
cp apps/api/.env.example apps/api/.env
```

| Template | Configuration |
| --- | --- |
| [Web](apps/web/.env.example) | Set the browser-reachable API URL and the Supabase project URL and publishable key. |
| [API](apps/api/.env.example) | Set the Supabase PostgreSQL URL, Supabase Auth settings, allowed web origin, and extraction options. Keep the service-role key and extraction secrets on the API host. The example database URL targets Docker Compose and needs to be replaced for the signed-in pilot. |

Follow the [pilot setup guide](docs/pilot-setup.md) to start Supabase, apply migrations, configure authentication and document parsing, and run the browser acceptance suite. Then sign in at `/login` and open `/workspace`. Reviewers can use PDF, XLSX, JPEG, and PNG documents up to 10 MiB. Workspace sensitive terms are redacted before text is sent to an external AI reader.

## Verify the project

Run these checks from the indicated directories after installing dependencies:

| Directory | Command | Coverage |
| --- | --- | --- |
| `apps/web` | `npm run lint` | ESLint |
| `apps/web` | `npm run build` | Production build and TypeScript checks |
| `apps/api` | `python -m pytest -q` | API, account, document review, and rule tests |

For a manual demo check, open `/demo`, navigate between bank readiness, audit, cost, and micro-import, then select **Recommencer** to reset the demo. See the [team test guide](docs/team-test-guide.md) and [recorded pilot acceptance results](docs/pilot-acceptance.md) for the signed-in flow.

## Libraries and reused components

| Area | Libraries and upstream components |
| --- | --- |
| Web | Next.js, React, TypeScript, Tailwind CSS, and the create-next-app scaffold |
| UI and motion | shadcn/ui with Base UI, Magic UI components, Lucide icons, Sonner, Recharts, React Dropzone, GSAP, and Motion |
| API and persistence | FastAPI, Uvicorn, Pydantic, SQLAlchemy, psycopg, SQLite, and PostgreSQL |
| Authentication and storage | Supabase Auth and Storage, with the Supabase JavaScript client |
| Document handling | openpyxl, defusedxml, Pillow, pypdfium2, and ReportLab. Optional reconciliation uses pdfplumber and MCP. |
| Verification | ESLint, pytest, and Playwright for the opt-in browser suite |

See the [web package manifest](apps/web/package.json), [API requirements](apps/api/requirements.txt), [reconciliation requirements](apps/api/requirements-reconciliation.txt), and [acceptance requirements](apps/api/requirements-acceptance.txt) for the dependency lists.

## Private rule authoring and local reconciliation

The local reconciliation slice pairs exporter and importer observations even when their file formats, names, and languages differ. Run these commands from `apps/api` in your private environment with synthetic documents. Install the optional tools with `pip install -r requirements-reconciliation.txt`.

Register `python -m app.rule_authoring` from `apps/api` as a **stdio MCP** server on a Linux host with Bubblewrap and Python user namespaces. Use a dedicated Python environment with `requirements-reconciliation.txt` installed. The launcher clears the worker environment, disables network access, and mounts the public rule code and its Python runtime. `search_tools` returns the public schema. `execute` validates the program and tests it against a fixed synthetic fixture. Use generic rule inputs with this interface.

The application normally uses the [reviewed synthetic shipment weights pack](apps/api/app/pilot/shipment_weights.json). A maintainer can test the generic `checks` plan through MCP, copy the reviewed checks into a fresh version of the pack format, and configure `IC_REVIEWED_RULE_PACK_PATH` on the private API host. Runs retain the pack digest, version, and exact rule program with their results. Keep the private environment and its configured pack separate from the MCP worker. A future operational pack requires a named professional’s confirmation and an official source. The pilot accepts synthetic packs.

Run private local inspection and evaluation separately from the MCP client:

```bash
python -m app.reconcile_local inspect sources.json
python -m app.reconcile_local run plan.json confirmed.json
```

`sources.json` is a list of locally selected anchors. A native PDF anchor contains a `ref`, `format: "pdf"`, `file`, one-based `page`, and a `box` of `[left, top, right, bottom]` in PDF points. An XLSX anchor uses `format: "xlsx"`, `file`, `sheet`, and `cell`. Example of a reference: `{"side":"exporter","field":"gross_weight"}`. Inspection produces unconfirmed candidates with source locations. A reviewer creates `confirmed.json` as a list of entries containing `ref`, `evidence`, `confirmed: true`, and a `value` formatted as kilograms, an ISO date, or `present`/`absent` for a visually reviewed stamp or signature. The runner reports `needs_input` when a selected observation is unconfirmed or unavailable. Formula cells are left unread; enter the verified value against an authoritative source when applicable.

An example program for `plan.json`:

```json
{
  "checks": [
    {
      "op": "weight_matches_sum",
      "total": {"side": "exporter", "field": "gross_weight"},
      "parts": [
        {"side": "importer", "field": "net_weight"},
        {"side": "importer", "field": "packaging_weight"}
      ],
      "tolerance_bps": 50
    }
  ]
}
```

The local CLI uses file selection and manual confirmation. The application workflow uses its signed-in workspace and private storage. [MCP data boundary](docs/adr/0004-keep-business-data-out-of-mcp-rule-authoring.md)

## Repository layout

| Path | Contents |
| --- | --- |
| [apps/web](apps/web) | Landing page, public demo, and signed-in workspace |
| [apps/api](apps/api) | API, document review and rules, tests, and acceptance scripts |
| [supabase](supabase) | Local configuration, migrations, and development seed |
| [docs](docs) | Pilot setup, test guides, and architecture decisions |
