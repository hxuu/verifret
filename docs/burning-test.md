# Burning test preparation

A burning test tries to make the pilot do things it should refuse: malformed
files, oversized bodies, forged sessions, cross-workspace reads, approval
without a second factor, prompt injection, and resource exhaustion. This page
lists what is defended, how to run the checks, and what is still an edge or
infrastructure limitation.

Use synthetic documents only (ADR 0004).

## Automated checks

Offline, no deployment or account needed:

```bash
cd apps/api
.venv/bin/python -m pytest tests/test_burning.py -q
```

Live, against a pilot you own:

```bash
cd /home/hxuu/work/kodikos26/verifret
VERIFRET_BASE=http://app.alpha.openscaler.net:9505 \
VERIFRET_EMAIL=tester1@verifret.test \
VERIFRET_PASSWORD='Pilot2026!' \
VERIFRET_SUPABASE_KEY=sb_publishable_ACJWlzQHlZjBrEguHvfOxg_3BJgxAaH \
apps/api/.venv/bin/python apps/api/acceptance/burning_test.py
```

The live script creates synthetic operations and documents. It does not delete
them. Pass a second account in `VERIFRET_EMAIL2` / `VERIFRET_PASSWORD2` to add
the cross-workspace check.

## What is covered

| Surface | Attempt | Expected |
| --- | --- | --- |
| Identity | No token | 401 |
| Identity | Random token | 401 |
| Identity | `alg=none` token | 401 |
| Identity | Second workspace reads an operation | 404 |
| Discovery | `/openapi.json`, `/docs` | 404 |
| Transport | Foreign `Origin` preflight | No CORS grant |
| Transport | 11 MiB body | 413 (direct API) |
| Upload | HTML / SVG / script payload | 415 |
| Upload | `%PDF-` prefix with junk | 422, not a crash |
| Upload | Encrypted PDF | 422 with an unlock message |
| Upload | 31-page PDF | 413 |
| Upload | XLSX with a 5 MB member compressed to a few KB | 413 (zip ratio) |
| Upload | 25 MP image (decompression bomb) | 413 |
| Upload | `../../etc/passwd` as filename | 422 |
| Upload | Malformed metadata JSON | 422 |
| Upload | Unicode/control characters in filename | 422 |
| Review | Approval without `aal2` | 403 |
| Review | Preview of an unapproved report | 200, `private, no-store` |
| Model | Quote not in the document | Proposal dropped |
| Model | Value disagrees with the quote | Proposal dropped |
| Model | Instruction text inside the document | Treated as data; no field written |
| Load | Rapid writes | 429 after the per-reviewer budget |
| Load | Many parses at once | 429 when the parser is saturated |
| Parser | NaN / Infinity / exponent / huge weight | 422 |

## Limits currently enforced

- Upload: 10 MiB (client and API), 30 PDF pages, 20 sheets, 5,000 cells,
  2,000 rows, 120 columns, 12,000 characters per page, 1,024 per cell.
- Archive: 1,000 entries, 30 MiB total uncompressed, 20 MiB per entry,
  250:1 compression ratio.
- Image: 16 megapixels, one frame.
- Parser: 8 s CPU, 512 MiB address space, 12 s wall clock, two concurrent jobs.
- API: 300 requests/min per client, 120 writes/min per reviewer,
  30 uploads/min per reviewer, 6 model calls/min per reviewer.
- Tokens: 8,192 characters; a longer token is rejected before verification.

## Known edge finding

Through the public `osctl` port, a request body larger than roughly 10.5 MiB
returns a bare `500 Internal Server Error` from the edge before the API can
answer. The same request to `127.0.0.1:8000` or to Next on port 80 returns the
intended `413`. The web upload form now refuses files over 10 MiB with a clear
message, so a normal tester will not hit it. A hostile client still can.

If the edge limit becomes a problem, put a proxy in front that enforces
`client_max_body_size 10m` and returns 413, or ask the OpenScaler operator to
map the limit. Do not raise the application limit above the edge limit.

## Manual pass for testers

1. Upload each file in `/samples` and confirm the expected result in the test
   guide. The corrupt and encrypted files must show a short message, not a
   stack trace.
2. Open a preview, reload it, and open it in a second tab. It must still work.
3. Approve a report without setting up MFA. It must be refused with a message
   about the second factor.
4. Copy an operation URL into another pilot account. It must say not found.
5. Paste a phishing-style instruction into a synthetic PDF, upload it, and click
   **Suggest fields**. Nothing from the instruction may become a saved field.
6. Try a 15 MB file. The form should stop it before upload.
7. Try the same file with `curl`. Note the status code; see the edge finding.
8. Sign out, use an old token from the network tab, and retry. It must be
   rejected after the token expires.

## If something fails

Record:

- the exact URL and HTTP method;
- the status code and the response body (redact any token);
- the synthetic file, or a description of how it was made;
- the UTC time, so it can be matched to `journalctl -u verifret-api`.

Do not upload real business documents. Do not run volumetric tests against the
shared pilot without warning; use the automated harness for repeatable checks.

## File map

| Path | Role |
| --- | --- |
| `apps/api/tests/test_burning.py` | Offline parser, numeric, and grounding checks. |
| `apps/api/acceptance/burning_test.py` | Live HTTP checks. |
| `apps/api/app/guard.py` | Body ceiling, request budget, security headers. |
| `apps/api/app/pilot/document_worker.py` | Parser limits and archive/image checks. |
| `apps/api/app/pilot/auth.py` | Token verification, workspace scoping, write budget. |
| `apps/api/app/pilot/llm.py` | Grounding against hallucination and injection. |
