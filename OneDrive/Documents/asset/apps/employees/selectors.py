"""
apps/employees/selectors.py

Read-only query layer for the Employee module.

Design Rules:
─────────────────────────────────────────────────────────
• Selectors ONLY read — no writes happen here.
• select_related() is used to pre-join FK tables in a single SQL
  query, preventing N+1 query problems.
• search_employees() uses Q objects for multi-field OR search,
  and icontains for case-insensitive substring matching.
"""

from django.db.models import Q, QuerySet

from apps.employees.models import Employee


def get_employee_list() -> QuerySet[Employee]:
    """
    Returns all employees with pre-fetched relations to avoid N+1 queries.
    Ordered alphabetically by first_name then last_name.
    """
    return (
        Employee.objects
        .select_related('department', 'branch', 'manager', 'user')
        .order_by('first_name', 'last_name')
    )


def search_employees(
    *,
    query:           str  = '',
    status:          str  = '',
    department_id    = None,
    branch_id        = None,
    employment_type: str  = '',
) -> QuerySet[Employee]:
    """
    Executes a filtered, searched queryset.

    PostgreSQL uses the db_index on first_name, last_name, email, and
    employee_id to resolve the icontains lookups without a full scan.

    Args:
        query          : Free-text search across name / email / employee_id / designation.
        status         : Exact match on status (Active / Inactive / Resigned).
        department_id  : Filter by department FK.
        branch_id      : Filter by branch FK.
        employment_type: Filter by employment type (Permanent / Contract / Intern).
    """
    qs = get_employee_list()

    if query:
        qs = qs.filter(
            Q(first_name__icontains=query)  |
            Q(last_name__icontains=query)   |
            Q(email__icontains=query)       |
            Q(employee_id__icontains=query) |
            Q(designation__icontains=query)
        )

    if status:
        qs = qs.filter(status=status)

    if department_id:
        qs = qs.filter(department_id=department_id)

    if branch_id:
        qs = qs.filter(branch_id=branch_id)

    if employment_type:
        qs = qs.filter(employment_type=employment_type)

    return qs


def get_employee_by_id(*, employee_id) -> Employee:
    """
    Retrieves a single employee by UUID primary key (not employee_id string).
    """
    return (
        Employee.objects
        .select_related('department', 'branch', 'manager', 'user')
        .get(id=employee_id)
    )
