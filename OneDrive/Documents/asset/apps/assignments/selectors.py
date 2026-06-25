from django.db.models import Q, QuerySet
from apps.assignments.models import Assignment
from datetime import date


def get_assignments_list() -> QuerySet[Assignment]:
    """
    Returns all custody assignments with prefetched relations.
    """
    return Assignment.objects.select_related('asset', 'employee', 'assigned_by').all().order_by('-assigned_date')


def get_current_assignments() -> QuerySet[Assignment]:
    """
    Retrieves all active assignments.
    """
    return Assignment.objects.filter(status='active').select_related('asset', 'employee', 'assigned_by')


def get_overdue_assignments() -> QuerySet[Assignment]:
    """
    Retrieves active assignments where return due date has passed.
    """
    return Assignment.objects.filter(
        status='active',
        due_date__lt=date.today()
    ).select_related('asset', 'employee', 'assigned_by')


def get_assignment_by_id(*, assignment_id: str) -> Assignment:
    """
    Retrieves a single assignment record.
    """
    return Assignment.objects.select_related('asset', 'employee', 'assigned_by').get(id=assignment_id)


def search_assignments(
    *,
    query: str = "",
    status: str = "",
    employee_id: str = "",
    asset_id: str = ""
) -> QuerySet[Assignment]:
    """
    Optimized search and filter selector for custody records.
    """
    qs = get_assignments_list()

    if query:
        qs = qs.filter(
            Q(asset__asset_name__icontains=query) |
            Q(asset__asset_code__icontains=query) |
            Q(asset__serial_number__icontains=query) |
            Q(employee__first_name__icontains=query) |
            Q(employee__last_name__icontains=query) |
            Q(employee__employee_id__icontains=query)
        )

    if status:
        qs = qs.filter(status=status)

    if employee_id:
        qs = qs.filter(employee_id=employee_id)

    if asset_id:
        qs = qs.filter(asset_id=asset_id)

    return qs

