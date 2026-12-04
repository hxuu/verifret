from hashlib import sha256

import httpx
from fastapi import HTTPException

from .auth import PilotSession, supabase_client
from .models import PilotDocument

BUCKET = "verification-originals"
MAX_UPLOAD = 10 * 1024 * 1024


def object_path(document: PilotDocument) -> str:
    return f"{BUCKET}/{document.workspace_id}/{document.operation_id}/{document.id}"


def store_original(session: PilotSession, document: PilotDocument, content: bytes) -> None:
    try:
        with supabase_client(session.token) as client:
            response = client.post(
                f"/storage/v1/object/{object_path(document)}",
                headers={"Content-Type": "application/octet-stream", "x-upsert": "false"},
                content=content,
            )
            response.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(503, "Private file storage is unavailable") from None


def read_original(session: PilotSession, document: PilotDocument) -> bytes:
    try:
        with supabase_client(session.token) as client:
            url = f"/storage/v1/object/authenticated/{object_path(document)}"
            with client.stream("GET", url) as response:
                response.raise_for_status()
                content = bytearray()
                for chunk in response.iter_bytes():
                    if len(content) + len(chunk) > MAX_UPLOAD:
                        raise HTTPException(502, "Original file could not be verified")
                    content.extend(chunk)
    except httpx.HTTPError:
        raise HTTPException(503, "Private file storage is unavailable") from None
    if sha256(content).hexdigest() != document.digest:
        raise HTTPException(502, "Original file could not be verified")
    return bytes(content)
