from datetime import datetime

from sqlalchemy.orm import Session

from app.models import AuditLog, StaffUser

FORBIDDEN_WORDS = ("password", "token", "secret", "hash")


def _check_details(details: dict | None) -> None:
    if details is None:
        return
    for key in details:
        if any(word in str(key).lower() for word in FORBIDDEN_WORDS):
            raise ValueError(f"Audit details must not contain secrets ({key!r}).")


def record(
    db: Session,
    user: StaffUser,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: dict | None = None,
    now: datetime | None = None,
) -> AuditLog:
    """Add an audit entry. The caller commits, so the change and its record save together."""
    _check_details(details)
    entry = AuditLog(
        user_id=user.id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    if now is not None:
        entry.occurred_at = now
    db.add(entry)
    return entry
