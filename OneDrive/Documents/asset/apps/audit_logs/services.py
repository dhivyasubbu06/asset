from django.db import transaction
from apps.audit_logs.models import AuditLog
from django.contrib.auth import get_user_model

User = get_user_model()


@transaction.atomic
def log_action(*, user: User = None, action: str, target_model: str, target_id: str = "", changes: dict = None) -> AuditLog:
    """
    Creates an audit log entry for user or system activities.
    """
    if changes is None:
        changes = {}
    return AuditLog.objects.create(
        user=user,
        action=action,
        target_model=target_model,
        target_id=str(target_id),
        changes=changes
    )
