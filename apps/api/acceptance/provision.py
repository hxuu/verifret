"""Create a synthetic invitation and enroll its reviewer in the disposable stack."""
from dataclasses import dataclass
from uuid import uuid4

import httpx
import psycopg


@dataclass(frozen=True)
class Invitation:
    address: str
    reviewer_id: str
    workspace_id: str
    link: str


def provision(supabase_url: str, service_key: str, postgres_url: str, web_url: str) -> Invitation:
    address = f"reviewer-{uuid4().hex[:12]}@verifret.example.com"
    with httpx.Client(base_url=supabase_url, headers={
        "apikey": service_key, "Authorization": f"Bearer {service_key}",
    }) as auth:
        result = auth.post("/auth/v1/admin/generate_link", json={
            "type": "invite", "email": address, "redirect_to": f"{web_url}/workspace",
        })
        result.raise_for_status()
        invite = result.json()
    reviewer_id = invite["id"]
    with psycopg.connect(postgres_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "insert into verification.workspaces (reviewer_id) values (%s) returning id",
                (reviewer_id,),
            )
            workspace_id = str(cursor.fetchone()[0])
    return Invitation(address, reviewer_id, workspace_id, invite["action_link"])
