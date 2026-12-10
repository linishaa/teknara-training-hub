import json
from flask import request
from app.extensions import db
from app.models.system import AuditLog


def record_audit_log(
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    programme_id: int | None = None,
    details: dict | None = None,
) -> None:
    ip_addr = None
    try:
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")[:64]
    except RuntimeError:
        ip_addr = None

    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        programme_id=programme_id,
        details=json.dumps(details) if details else None,
        ip_address=ip_addr,
    )
    db.session.add(entry)
    db.session.commit()
