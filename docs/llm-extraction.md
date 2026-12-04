# LLM-assisted field extraction

The pilot keeps the deterministic parser as the source of truth. A language
model may *propose* fields, but it cannot write evidence, change a value, or
approve a report. This document describes that seam, how to run it, and what it
refuses to do.

## Why a proposer, not an extractor

User documents are unpredictable: labels move, languages change, scans have no
text layer. The deterministic parser reads pages and cells but does not know
which number is the gross weight. A model is good at that classification. It is
also good at inventing plausible numbers, following instructions hidden in a
document, and reading files it should not see.

So the model is treated as an untrusted classifier:

```
document bytes
   -> isolated parser (bwrap)        text, cells, page geometry
   -> optional OCR (tesseract)       text for image-only PDF pages
   -> model proposal                 field, value, unit, exact quote, page/cell
   -> grounding checks               quote exists, value agrees, source resolves
   -> reviewer                       sees a suggestion, confirms it manually
```

A proposal that fails a check is dropped. It is never repaired.

## What grounding enforces

For every proposal:

1. The field is one of the pilot's known fields.
2. The quote appears verbatim (case-insensitive fallback) in the parsed page
   text or in the named workbook cell.
3. The proposed value parses and agrees with the number in the quote. A model
   cannot say `9999` while quoting `1000 kg`.
4. A PDF source is resolved to a real box with the PDF text layer. A workbook
   source resolves to a real readable cell. If a scanned page has OCR text but
   no text layer, the suggestion is returned with `needs_region: true` and the
   reviewer marks the region.
5. Duplicate `(field, value)` proposals are removed and the list is capped.

Prompt injection is contained by the same checks: instructions inside the
document are data. The model may repeat them, but it cannot turn them into a
grounded value unless the value is also printed in the document, and even then
the reviewer still confirms it.

## Backends

| Backend | Behaviour |
| --- | --- |
| `off` | Endpoint returns 503. Default. |
| `stub` | Deterministic label/number matching. No model call, no quota, no network. Used for tests and demos. |
| `codex` | Calls the Codex CLI. A failure is returned to the caller. |
| `openai` | Calls any OpenAI-compatible `/chat/completions` endpoint with a base URL, model, and API key. |
| `auto` | Tries Codex, falls back to `stub`, and reports `backend` + `fallback_reason`. |

The server default comes from `IC_LLM_BACKEND`. A workspace may override it
from **AI reader** in the app:

- **Use the pilot default** stores nothing for the workspace.
- **Quick reader** pins the deterministic stub.
- **My Codex login** accepts a pasted `~/.codex/auth.json`.
- **OpenAI-compatible provider** stores a base URL, model, and API key.

Workspace settings are written to `IC_STORAGE_DIR/providers/<workspace>.json`,
encrypted with Fernet. The key comes from `IC_EXTRACTION_KEY`, or a generated
`storage/providers/.key` (mode 600) when that variable is empty. The API only
returns the backend, model, a tail hint, and timestamps. It never returns the
secret, and the database role never sees it.

For an OpenAI-compatible reader the API sends the same JSON schema used by
Codex. If the provider rejects `json_schema`, it retries with `json_object`,
then with no response format. The answer is parsed, grounded, and cached by
provider fingerprint plus document digest.

The pilot currently uses `gpt-6.2-sol` because that is the model the ChatGPT
account exposes to Codex. Mini variants are rejected by the account. Token
cost is controlled by:

- one call per document, cached by content digest;
- at most 6,000 characters of parsed text per call;
- a JSON schema for the answer, capped at 24 items;
- `model_reasoning_effort="low"`;
- `--ignore-user-config` so the user's MCP servers and plugins are not loaded;
- `--ephemeral` so no session transcripts are stored.

## OCR

`document_worker.py` can OCR a PDF page with the local `tesseract` binary. It is
invoked only when a PDF page has no text layer, at most three pages per
suggestion request, and only when `IC_OCR_ENABLED=true`. OCR runs inside the
same bwrap sandbox as the parser, with the same CPU and memory limits.

Install on the host:

```bash
apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra
```

JPEG/PNG uploads are previewed but not OCR'd yet. Add an image branch to
`ocr_page` (the worker already rasterizes images) when that becomes necessary.

## Security posture of the model subprocess

- Runs with `approval_policy="never"` and `sandbox_workspace_write.network_access=false`.
- Shell commands the model tries to run get no network and can only write in a
  throwaway temporary directory.
- `shell_environment_policy.inherit="none"` keeps service environment variables
  out of the model process.
- When the API runs as root, set `IC_LLM_RUN_AS=verifret-llm` and
  `IC_LLM_HOME=/var/lib/verifret-llm`. The subprocess drops to that account,
  whose home contains only `.codex/auth.json` (mode 600).
- The model output is schema-validated and then grounded. Free-form text is
  never executed or rendered as HTML.
- A workspace-supplied base URL is checked before every call. Public HTTPS only
  by default; loopback, private, and link-local addresses are refused, as are
  URLs with embedded credentials. Set `IC_LLM_ALLOW_PRIVATE_HTTP=true` only for
  local development. Redirects are not followed.

Known limits:

- The model can still *read* files the unprivileged account can read. Keep the
  service `.env` root-owned and mode 600.
- Codex is a paid ChatGPT feature. When the quota is exhausted, `auto` falls
  back to the stub; `codex` returns a 503 with the reason.
- A grounded suggestion is still a suggestion. The reviewer must confirm it.

## Configuration

Add to `apps/api/.env`:

```dotenv
IC_LLM_BACKEND=stub          # switch to auto after Codex quota is available
IC_LLM_MODEL=gpt-6.2-sol
IC_LLM_REASONING_EFFORT=low
IC_LLM_CODEX_BIN=codex
IC_LLM_TIMEOUT_SECONDS=120
IC_LLM_CALLS_PER_MINUTE=6
IC_LLM_CACHE_DIR=./storage/llm-cache
IC_LLM_RUN_AS=verifret-llm
IC_LLM_HOME=/var/lib/verifret-llm
IC_EXTRACTION_KEY=           # optional; otherwise storage/providers/.key is generated
IC_LLM_ALLOW_PRIVATE_HTTP=false
IC_OCR_ENABLED=true
```

Workspace reader settings survive a service restart because they live under
`IC_STORAGE_DIR`. Back up that directory together with the database; without
the key file the stored API keys and Codex logins cannot be decrypted.

Create the model account and give it the Codex login:

```bash
useradd --system --create-home --home-dir /var/lib/verifret-llm --shell /usr/sbin/nologin verifret-llm
install -d -o verifret-llm -g verifret-llm -m 700 /var/lib/verifret-llm/.codex
install -o verifret-llm -g verifret-llm -m 600 /root/.codex/auth.json /var/lib/verifret-llm/.codex/auth.json
```

The API itself may write `.env` and the cache as root; only the model
subprocess drops privileges.

## Testing

```bash
cd apps/api
IC_LLM_BACKEND=stub .venv/bin/python -m pytest tests/test_burning.py -q
```

Live, against the pilot:

```bash
curl -sS -X POST \
  -H "Authorization: Bearer $TOKEN" \
  http://app.alpha.openscaler.net:9505/api/pilot/operations/$OP/documents/$DOC/suggestions
```

The response includes `backend`, `model`, `cached`, `fallback_reason`, and the
grounded `suggestions` array.

To clear the cache (for example after a prompt change):

```bash
rm -rf /opt/verifret/apps/api/storage/llm-cache
```

## File map

| Path | Role |
| --- | --- |
| `app/pilot/llm.py` | Prompt, schema, backends, cache, grounding. |
| `app/pilot/provider.py` | Encrypted workspace credentials, URL checks, redacted view. |
| `app/pilot/document_worker.py` | Sandboxed `locate` and `ocr` commands. |
| `app/pilot/processor.py` | Sandbox runner and concurrency cap. |
| `app/pilot/router.py` | Suggestions, provider settings, and provider test routes. |
| `apps/web/src/app/workspace/provider-settings.tsx` | "AI reader" panel. |
| `apps/web/src/app/workspace/observations.tsx` | "Suggest fields" panel and prefill. |
| `tests/test_burning.py` | Grounding and parser adversarial tests. |
| `tests/test_provider.py` | Credential encryption, redaction, URL, and OpenAI-compatible tests. |
