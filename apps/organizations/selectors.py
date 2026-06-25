from django.db.models import QuerySet
from apps.organizations.models import Organization, Branch, Department


def get_organization_details() -> Organization:
    """
    Returns the singleton organization. Bootstraps a default one if none exists.
    """
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(
            name="Default Organization",
            email="info@company.com",
            phone="+1 (555) 0199",
            address="123 Corporate Blvd",
            status="active"
        )
    return org


def get_branches_list() -> QuerySet[Branch]:
    """
    Retrieves all branches, prefetching the organization to avoid N+1 queries.
    """
    return Branch.objects.select_related('organization').all().order_by('name')


def get_branch_by_id(branch_id: int) -> Branch:
    """
    Retrieves a single branch by ID.
    """
    return Branch.objects.select_related('organization').get(id=branch_id)


def get_department_hierarchy() -> QuerySet[Department]:
    """
    Queries all departments pre-fetching their parent nodes and branches.
    """
    return Department.objects.select_related('parent_department', 'branch').all().order_by('name')


def get_department_by_id(department_id: int) -> Department:
    """
    Retrieves a single department by ID.
    """
    return Department.objects.select_related('parent_department', 'branch').get(id=department_id)

