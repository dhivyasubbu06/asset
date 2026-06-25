from django.db.models import QuerySet
from apps.audit_logs.models import AuditLog


def get_audit_logs() -> QuerySet[AuditLog]:
    """
    Retrieves history of database mutations.
    """
    return AuditLog.objects.select_related('user').all().order_by('-created_at')
