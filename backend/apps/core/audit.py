"""Helper for writing audit-log rows. Never raises: auditing must not break a request."""
import logging

from .models import AuditLog

logger = logging.getLogger(__name__)


def log_action(request, action, *, user=None, entity=None, entity_type="", entity_id="", details=None):
    try:
        actor = user
        if actor is None and request is not None:
            candidate = getattr(request, "user", None)
            if candidate is not None and candidate.is_authenticated:
                actor = candidate
        if entity is not None:
            entity_type = entity_type or entity.__class__.__name__
            entity_id = entity_id or str(getattr(entity, "pk", ""))
        meta = getattr(request, "META", {}) if request is not None else {}
        AuditLog.objects.create(
            user=actor,
            username_snapshot=getattr(actor, "username", "") or "",
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details or {},
            # REMOTE_ADDR only: X-Forwarded-For is client-controlled unless a trusted proxy sets it.
            ip_address=meta.get("REMOTE_ADDR") or None,
            user_agent=(meta.get("HTTP_USER_AGENT") or "")[:255],
        )
    except Exception:  # pragma: no cover - defensive
        logger.exception("Failed to write audit log for action %s", action)
