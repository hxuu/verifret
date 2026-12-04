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
python -m pytest -q                      # 17 tests
uvicorn app.main:app --reload --port 8000   # http://localhost:8000/docs
```

With PostgreSQL instead of SQLite: `docker compose up -d` at the root, then `cp apps/api/.env.example apps/api/.env`.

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

**API** (`/docs` lists every endpoint)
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
