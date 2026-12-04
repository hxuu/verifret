"""Append-only audit log with a hash chain: altering or deleting a past row breaks verification."""
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditLog

GENESIS = "0" * 64


def _digest(prev: str, actor: str, action: str, entity: str, entity_id: str, payload: dict) -> str:
    body = json.dumps({"prev": prev, "actor": actor, "action": action, "entity": entity, "id": entity_id, "payload": payload},
                      sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def record(db: Session, actor: str, action: str, entity: str, entity_id: str, payload: dict | None = None) -> AuditLog:
    last = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev = last.hash if last else GENESIS
    payload = payload or {}
    row = AuditLog(actor=actor, action=action, entity=entity, entity_id=entity_id, payload=payload, prev_hash=prev,
                   hash=_digest(prev, actor, action, entity, entity_id, payload))
    db.add(row)
    db.flush()
    return row


def verify(db: Session) -> tuple[bool, int]:
    prev = GENESIS
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    for r in rows:
        if r.prev_hash != prev or r.hash != _digest(prev, r.actor, r.action, r.entity, r.entity_id, r.payload):
            return False, r.id
        prev = r.hash
    return True, len(rows)
