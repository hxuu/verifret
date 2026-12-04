"""Reviewer-facing API actions for corpus replay using a real reviewer session."""
import json
from pathlib import Path
from urllib.parse import quote

import httpx


class PilotAPI:
    def __init__(self, url: str, authorization: str):
        self.client = httpx.Client(base_url=f"{url}/api/pilot/", headers={
            "Authorization": authorization,
        }, timeout=25)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.client.close()

    def call(self, method, path, expected=200, **options):
        response = self.client.request(method, path, **options)
        assert response.status_code == expected, (
            f"{method} returned HTTP {response.status_code}, expected {expected}"
        )
        return response

    def create(self, name):
        return self.call("POST", "operations", 201, json={
            "title": name, "company": "Verifret Synthetic Imports",
        }).json()["id"]

    def upload(self, operation, path: Path, origin, document_type, status=None, replaces=None,
               expected=201):
        metadata = {
            "filename": path.name, "origin": origin, "document_type": document_type, "status": status,
        }
        if replaces:
            metadata["replaces"] = replaces
        return self.call("POST", f"operations/{operation}/documents", expected, headers={
            "Content-Type": "application/octet-stream",
            "X-Document-Metadata": quote(json.dumps(metadata)),
        }, content=path.read_bytes()).json()

    def register(self, operation, document, field, source, value, unit=None, scope="shipment"):
        return self.call(
            "POST", f"operations/{operation}/documents/{document}/fields", 201,
            json={"field": field, "scope": scope, "source": source, "status": "confirmed",
                  "value": value, "unit": unit},
        ).json()

    def run(self, operation):
        return self.call("POST", f"operations/{operation}/runs", 201).json()
