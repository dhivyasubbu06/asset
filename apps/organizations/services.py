from django.db import transaction
from apps.organizations.models import Organization, Branch, Department


@transaction.atomic
def create_organization(*, name: str, registration_number: str = "", tax_id: str = "", address: str = "", contact_email: str = "", email: str = "", phone: str = "", logo=None, status: str = "active") -> Organization:
    """
    Creates the main organization instance.
    """
    return Organization.objects.create(
        name=name,
        registration_number=registration_number,
        tax_id=tax_id,
        address=address,
        contact_email=contact_email,
        email=email,
        phone=phone,
        logo=logo,
        status=status
    )


@transaction.atomic
def update_organization(*, organization: Organization, name: str, email: str, phone: str, address: str, logo=None, status: str = 'active', registration_number: str = "", tax_id: str = "") -> Organization:
    """
    Updates the organization settings (singleton).
    """
    organization.name = name
    organization.email = email
    organization.phone = phone
    organization.address = address
    organization.status = status
    organization.registration_number = registration_number
    organization.tax_id = tax_id
    if logo is not None:
        organization.logo = logo
    organization.save()
    return organization


@transaction.atomic
def create_branch(*, organization_id: int, name: str, location: str = "", timezone: str = "UTC") -> Branch:
    """
    Spawns a new branch for the organization.
    """
    org = Organization.objects.get(id=organization_id)
    return Branch.objects.create(
        organization=org,
        name=name,
        location=location,
        timezone=timezone
    )


@transaction.atomic
def update_branch(*, branch: Branch, name: str, location: str = "", timezone: str = "UTC") -> Branch:
    """
    Updates branch details.
    """
    branch.name = name
    branch.location = location
    branch.timezone = timezone
    branch.save()
    return branch


@transaction.atomic
def delete_branch(*, branch: Branch) -> None:
    """
    Deletes a branch.
    """
    branch.delete()


@transaction.atomic
def create_department(*, name: str, branch_id: int, parent_department_id: int = None, cost_center_code: str = "") -> Department:
    """
    Sets up a department within a physical branch.
    """
    branch = Branch.objects.get(id=branch_id)
    parent = None
    if parent_department_id:
        parent = Department.objects.get(id=parent_department_id)
        
    return Department.objects.create(
        name=name,
        branch=branch,
        parent_department=parent,
        cost_center_code=cost_center_code
    )


@transaction.atomic
def update_department(*, department: Department, name: str, branch_id: int, parent_department_id: int = None, cost_center_code: str = "") -> Department:
    """
    Updates department details.
    """
    branch = Branch.objects.get(id=branch_id)
    parent = None
    if parent_department_id:
        parent = Department.objects.get(id=parent_department_id)
        
    department.name = name
    department.branch = branch
    department.parent_department = parent
    department.cost_center_code = cost_center_code
    department.save()
    return department


@transaction.atomic
def delete_department(*, department: Department) -> None:
    """
    Deletes a department.
    """
    department.delete()

