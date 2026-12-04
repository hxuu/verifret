"""Exercise workspace and object isolation with independently invited users."""
import json
from urllib.parse import quote

import httpx


def verify_operations(api_url, first, second, operation, document, source):
    base = f"{api_url}/api/pilot"
    first_headers = {"Authorization": first}
    second_headers = {"Authorization": second, "X-Actor": "reviewer@example.com"}
    with httpx.Client(base_url=base, timeout=20) as client:
        assert client.get(f"/operations/{operation}", headers=first_headers).status_code == 200
        assert client.get(f"/operations/{operation}", headers=second_headers).status_code == 404
        listing = client.get("/operations", headers=second_headers)
        assert listing.status_code == 200
        assert operation not in [row["id"] for row in listing.json()]
        assert client.get(f"/operations/{operation}/documents", headers=second_headers).status_code == 404
        assert client.get(
            f"/operations/{operation}/documents/{document}/preview?page=1",
            headers=second_headers,
        ).status_code == 404
        forbidden = client.post(
            f"/operations/{operation}/documents",
            headers={
                **second_headers,
                "Content-Type": "application/octet-stream",
                "X-Document-Metadata": quote(json.dumps({
                    "filename": source.name,
                    "origin": "exporter",
                    "document_type": "commercial_invoice",
                    "status": None,
                })),
            },
            content=source.read_bytes(),
        )
        assert forbidden.status_code == 404
        original = f"/operations/{operation}/documents/{document}/original"
        assert client.get(original, headers=first_headers).content == source.read_bytes()
        assert client.get(original, headers=second_headers).status_code == 404
        legacy = client.get(f"{api_url}/api/operations", headers=second_headers)
        assert legacy.status_code == 404


def verify_original(supabase_url, key, first, second, workspace, operation, document, original):
    base = f"{supabase_url}/storage/v1"
    object_path = f"verification-originals/{workspace}/{operation}/{document}"
    with httpx.Client(base_url=base, timeout=20) as client:
        first_headers = {"apikey": key, "Authorization": first}
        second_headers = {"apikey": key, "Authorization": second}
        owner = client.get(f"/object/authenticated/{object_path}", headers=first_headers)
        assert owner.status_code == 200
        assert owner.content == original
        other = client.get(f"/object/authenticated/{object_path}", headers=second_headers)
        assert other.status_code in {400, 403, 404}
        write = client.post(
            f"/object/{object_path}-forbidden",
            headers={**second_headers, "Content-Type": "application/octet-stream"},
            content=original,
        )
        assert write.status_code in {400, 403, 404}


def verify_row_policy(database_url, reviewer_id, operation, foreign_workspace):
    from uuid import uuid4

    import psycopg

    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("set local role verifret_runtime")
            cursor.execute("select set_config('request.jwt.claim.sub', %s, true)", (reviewer_id,))
            cursor.execute("select id from verification.operations where id = %s", (operation,))
            assert cursor.fetchone() is None
            cursor.execute("select id from verification.documents where operation_id = %s", (operation,))
            assert cursor.fetchone() is None
            try:
                cursor.execute(
                    "insert into verification.operations (id, workspace_id, title, company, created_at) "
                    "values (%s, %s, 'Test', 'Test', now())",
                    (str(uuid4()), foreign_workspace),
                )
            except psycopg.errors.InsufficientPrivilege:
                connection.rollback()
            else:
                raise AssertionError("The runtime role wrote a row for another workspace")
