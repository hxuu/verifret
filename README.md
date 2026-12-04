# Import Control

AI pre-clearance and ERP bridge for Algerian importers. Monorepo, built in increments.

```
apps/web   Next.js 16, TypeScript, Tailwind 4, shadcn/ui (Base UI), Magic UI, GSAP 3.15
apps/api   FastAPI, SQLAlchemy 2, PostgreSQL 16 (SQLite for local tests)
```

## Run it

**Frontend** (site + demo, no backend needed):

```bash
cd apps/web
npm install
npm run dev          # http://localhost:3000  and  http://localhost:3000/demo
```

**Backend**:

```bash
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
uvicorn app.main:app --reload --port 8000   # http://localhost:8000/docs
```

With PostgreSQL instead of SQLite: `docker compose up -d` at the root, then `cp apps/api/.env.example apps/api/.env`.

## Private verification pilot

Reviewers create an account at `/signup` (or accept an invitation), sign in at `/login`, and use `/workspace` to verify synthetic sea-import documents and approve a PDF with MFA. Administrators manage accounts under **Accounts & access**. **Sensitive terms** lists words that are replaced with `[REDACTED]` before any text reaches an external AI reader. The workspace supports PDF, XLSX, JPEG, and PNG. [Pilot setup](docs/pilot-setup.md) · [Acceptance results](docs/pilot-acceptance.md)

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

## Where to edit

| What | File |
| --- | --- |
| Landing page text | `apps/web/src/content/site.ts` |
| Demo data (all fictitious) | `apps/web/src/content/demo.ts` |
| Brand colours | `apps/web/src/app/globals.css` (`--ic-*` variables) |
| Logos and seals | `apps/web/public/brand/` |
| Stage 1 rules | `apps/api/app/rules/stage1.py` |
| Micro-import rules and rates | `apps/api/app/rules/micro.py` |

## What increment 1 contains

**Web**
- Landing page with GSAP: headline split reveal, the ship berthing and the BLOQUÉ stamp in the hero, a pinned scroll scene where the ship sails along the import route, number counters, an animated document flow (Magic UI Animated Beam), a rules marquee, and the CONFORME stamp at the end. Every animation is turned off for people who ask their system for reduced motion.
- Demo at `/demo`: shadcn sidebar app with dashboard, Stage 1 bank dossier, Stage 2 audit, Stage 3 landed cost (live demurrage from Maersk's public Algeria tariff, PUMP, CSV exports), and the micro-importer track. One shared state across screens; "Recommencer" resets it.

**Legacy development API** (enabled locally with `IC_ENABLE_LEGACY_API=true` when Supabase is unset)
- Organizations, companies, financial statements, encours, bank profiles, operations.
- Document upload: allowed formats, 25 MB limit, sha256, content-addressed storage.
- Values entered or corrected by a person (`PUT /documents/{id}/fields`), stored as *confirmed*.
- Stage 1 rule pack: R-S1-001 chronology lock, R-S1-002 completeness, R-S1-010/011/012 financial surface (resale as is only), R-S1-030 to 033 proforma checks. Pure functions, Decimal arithmetic, input hash stored with every run.
- Bank Readiness Report (advisory), supplier directive drafted from the latest run, approval by an identified person, sending refused without approval, CLEARED TO SHIP refused while a blocking check is open.
- Micro-import check: R-M-001 to R-M-008 and duty and IFU (R-M-011).
- Append-only, hash-chained audit log with a verification endpoint.

## Next increments

1. **Extraction**: PDF/image/Excel reading (PyMuPDF, PaddleOCR), schema-constrained LLM extraction with evidence, field statuses, Alembic migrations.
2. **Web app on the API**: real operations screens replacing the demo data, uploads, findings with evidence viewer, generated forms and dossier PDF.
3. **Auth and tenancy**: Supabase Auth, row-level security, roles (import manager, CFO, transitaire).
4. **Stage 2**: UCP 600 and import/export rules, redline, amendment emails, transitaire pack and workspace.
5. **Stage 3**: receipts, landed cost and PUMP, demurrage tariffs, ERP exports.
6. **MCP code mode** copilot.

All data is synthetic in this scope (CON-007).
# verifret
