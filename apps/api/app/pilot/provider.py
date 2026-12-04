"""Per-workspace extraction credentials.

The pilot's database role can read every row a workspace owns. It must never
be able to read a model credential. So provider settings live outside the
database, encrypted with a key that only this API process can load.

Two plug-and-play paths are supported:

- ``codex``: paste the contents of ``~/.codex/auth.json``. The CLI runs with a
  throwaway ``CODEX_HOME`` for the duration of one request.
- ``openai``: any OpenAI-compatible chat-completions endpoint, with a base URL,
  model, and API key.

The API only ever returns a redacted view (backend, model, hint, timestamps).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from ipaddress import ip_address
from pathlib import Path
from socket import getaddrinfo
from typing import Literal
from urllib.parse import urlparse

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..config import settings
from .llm import Provider, server_provider

Backend = Literal["inherit", "stub", "codex", "openai"]
DEFAULT_CODEX_MODEL = "gpt-6.2-sol"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


class ProviderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Backend
    model: str | None = Field(default=None, max_length=120)
    base_url: str | None = Field(default=None, max_length=400)
    api_key: str | None = Field(default=None, max_length=8000)
    auth_json: str | None = Field(default=None, max_length=40_000)


def _root() -> Path:
    directory = Path(settings.storage_dir) / "providers"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        directory.chmod(0o700)
    except OSError:
        pass
    return directory


def _key() -> bytes:
    configured = settings.extraction_key.strip()
    if configured:
        digest = hashlib.sha256(configured.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)
    path = _root() / ".key"
    if path.exists():
        return path.read_bytes().strip()
    from cryptography.fernet import Fernet

    key = Fernet.generate_key()
    path.write_bytes(key)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return key


def _fernet():
    from cryptography.fernet import Fernet

    return Fernet(_key())


def _record_path(workspace_id: str) -> Path:
    return _root() / f"{workspace_id}.json"


def _write(path: Path, payload: dict) -> None:
    handle, name = tempfile.mkstemp(dir=str(path.parent), prefix=".reader-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(payload, file, sort_keys=True)
        try:
            os.chmod(name, 0o600)
        except OSError:
            pass
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def load_record(workspace_id: str) -> dict | None:
    path = _record_path(workspace_id)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _secret(record: dict | None) -> dict:
    if not record or not record.get("secret"):
        return {}
    try:
        from cryptography.fernet import InvalidToken

        payload = _fernet().decrypt(str(record["secret"]).encode("ascii"))
        value = json.loads(payload.decode("utf-8"))
    except (InvalidToken, KeyError, OSError, ValueError, UnicodeError):
        return {}
    return value if isinstance(value, dict) else {}


def check_base_url(value: str) -> str:
    """Return a normalized endpoint, or refuse it.

    A workspace-supplied URL is an SSRF surface: the API host can reach private
    services a browser cannot. Require a public host unless the operator has
    explicitly enabled local development.
    """
    text = (value or "").strip()
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(422, "Use a full https:// URL for the provider")
    if parsed.username or parsed.password:
        raise HTTPException(422, "Do not put credentials in the provider URL")
    if parsed.scheme == "http" and not settings.llm_allow_private_http:
        raise HTTPException(422, "The provider URL must use https")
    host = parsed.hostname
    try:
        port_number = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        raise HTTPException(422, "The provider URL has an invalid port") from None
    try:
        addresses = {item[4][0] for item in getaddrinfo(host, port_number)}
    except OSError:
        raise HTTPException(422, "The provider host could not be resolved") from None
    if not settings.llm_allow_private_http:
        for address in addresses:
            try:
                if not ip_address(address).is_global:
                    raise HTTPException(422, "The provider URL must reach a public host")
            except ValueError:
                raise HTTPException(422, "The provider URL is not valid") from None
    shown = f"[{host}]" if ":" in host else host
    port = f":{parsed.port}" if parsed.port else ""
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{shown}{port}{path}"


def _validate_codex_auth(raw: str) -> None:
    try:
        value = json.loads(raw)
    except ValueError:
        raise HTTPException(422, "The Codex auth file is not valid JSON") from None
    if not isinstance(value, dict):
        raise HTTPException(422, "The Codex auth file has an unexpected shape")
    tokens = value.get("tokens")
    key = value.get("OPENAI_API_KEY")
    if not (isinstance(tokens, dict) and tokens.get("access_token")) and not key:
        raise HTTPException(422, "The Codex auth file has no usable token")


def _hint(secret: dict, backend: str) -> str:
    if backend == "openai":
        key = str(secret.get("api_key") or "")
        return f"••••{key[-4:]}" if len(key) >= 4 else ("set" if key else "")
    if backend == "codex":
        try:
            tokens = json.loads(str(secret.get("auth_json") or "{}")).get("tokens") or {}
            account = str(tokens.get("account_id") or "")
        except (ValueError, AttributeError):
            account = ""
        return f"account ••••{account[-6:]}" if account else "auth file"
    return ""


def _candidate(workspace_id: str, data: ProviderInput) -> tuple[dict | None, Provider]:
    record = load_record(workspace_id)
    existing = _secret(record)
    backend = data.backend
    if backend == "inherit":
        return None, server_provider()

    model = (data.model or "").strip()
    base_url = (data.base_url or "").strip()
    api_key = (data.api_key or "").strip()
    auth_json = (data.auth_json or "").strip()

    if backend == "openai":
        api_key = api_key or str(existing.get("api_key") or "")
        if not api_key:
            raise HTTPException(422, "Add an API key for this provider")
        base_url = check_base_url(base_url or str(existing.get("base_url") or ""))
        model = model or str(existing.get("model") or "") or DEFAULT_OPENAI_MODEL
    elif backend == "codex":
        auth_json = auth_json or str(existing.get("auth_json") or "")
        if auth_json:
            _validate_codex_auth(auth_json)
        model = model or str(existing.get("model") or "") or DEFAULT_CODEX_MODEL
    else:
        model, base_url, api_key, auth_json = "", "", "", ""

    secret = {"api_key": api_key, "auth_json": auth_json} if backend != "stub" else {}
    stored = {
        "version": 1,
        "backend": backend,
        "model": model,
        "base_url": base_url,
        "secret": _fernet().encrypt(json.dumps(secret).encode("utf-8")).decode("ascii") if secret else "",
        "hint": _hint(secret, backend),
        "updated_at": datetime.now(UTC).isoformat(),
    }
    provider = Provider(
        backend=backend, model=model, base_url=base_url, api_key=api_key,
        codex_auth=auth_json, label="workspace",
    )
    return stored, provider


def save(workspace_id: str, data: ProviderInput) -> dict:
    if data.backend == "inherit":
        clear(workspace_id)
        return view(workspace_id)
    stored, _ = _candidate(workspace_id, data)
    assert stored is not None
    _write(_record_path(workspace_id), stored)
    return view(workspace_id)


def clear(workspace_id: str) -> dict:
    try:
        _record_path(workspace_id).unlink()
    except FileNotFoundError:
        pass
    return view(workspace_id)


def resolve(workspace_id: str) -> Provider:
    record = load_record(workspace_id)
    if not record or record.get("backend") in {None, "", "inherit"}:
        return server_provider()
    backend = str(record.get("backend"))
    secret = _secret(record)
    return Provider(
        backend=backend,
        model=str(record.get("model") or ""),
        base_url=str(record.get("base_url") or ""),
        api_key=str(secret.get("api_key") or ""),
        codex_auth=str(secret.get("auth_json") or ""),
        label="workspace",
    )


def candidate_for_test(workspace_id: str, data: ProviderInput | None) -> Provider:
    if data is None:
        return resolve(workspace_id)
    _, provider = _candidate(workspace_id, data)
    return provider


def view(workspace_id: str) -> dict:
    record = load_record(workspace_id) or {}
    server = server_provider()
    backend = str(record.get("backend") or "inherit")
    effective = server if backend == "inherit" else resolve(workspace_id)
    secret = _secret(record) if record else {}
    configured = backend in {"stub"} or bool(secret.get("api_key") or secret.get("auth_json"))
    return {
        "backend": backend,
        "effective_backend": effective.backend,
        "effective_model": effective.model or None,
        "model": record.get("model") or None,
        "base_url": record.get("base_url") or None,
        "hint": record.get("hint") or "",
        "configured": configured,
        "source": "workspace" if record else "server",
        "updated_at": record.get("updated_at"),
        "server_backend": server.backend,
        "server_model": server.model,
        "server_ready": server.backend not in {"", "off"},
        "where": "workspace" if record else "server",
    }
