"""
apps/employees/services.py

Write-only business logic for the Employee module.

Design Rules:
─────────────────────────────────────────────────────────
• Every service is keyword-only (*) to prevent positional arg bugs.
• Every service is wrapped in @transaction.atomic so partial saves
  are impossible — either the full operation commits or it rolls back.
• No HTTP concerns here; views call services, not the other way around.
"""

from datetime import date

from django.db import transaction

from apps.employees.models import Employee
from apps.organizations.models import Department, Branch


@transaction.atomic
def create_employee(
    *,
    employee_id:     str,
    first_name:      str,
    last_name:       str,
    email:           str,
    department_id:   int,
    branch_id:       int,
    designation:     str,
    joining_date:    date,
    employment_type: str = 'Permanent',
    phone:           str = '',
    notes:           str = '',
    status:          str = 'Active',
    manager_id       = None,   # UUID or None
    user_id          = None,   # int or None
    profile_photo    = None,   # InMemoryUploadedFile or None
) -> Employee:
    """
    Registers a new employee in the system.

    All FK lookups are done here (not in the view) so the view layer
    never needs to import model classes directly.
    """
    from django.contrib.auth import get_user_model
    User = get_user_model()

    department = Department.objects.get(id=department_id)
    branch     = Branch.objects.get(id=branch_id)

    manager = None
    if manager_id:
        manager = Employee.objects.get(id=manager_id)

    user = None
    if user_id:
        user = User.objects.get(id=user_id)

    employee = Employee.objects.create(
        employee_id     = employee_id,
        first_name      = first_name,
        last_name       = last_name,
        email           = email,
        department      = department,
        branch          = branch,
        designation     = designation,
        joining_date    = joining_date,
        employment_type = employment_type,
        phone           = phone,
        notes           = notes,
        status          = status,
        manager         = manager,
        user            = user,
    )

    if profile_photo:
        employee.profile_photo = profile_photo
        employee.save(update_fields=['profile_photo'])

    return employee


@transaction.atomic
def update_employee(
    *,
    employee:        Employee,
    first_name:      str,
    last_name:       str,
    email:           str,
    department_id:   int,
    branch_id:       int,
    designation:     str,
    joining_date:    date,
    employment_type: str = 'Permanent',
    phone:           str = '',
    notes:           str = '',
    status:          str = 'Active',
    manager_id       = None,
    profile_photo    = None,
) -> Employee:
    """
    Updates an existing employee's details.
    Uses None as sentinel — a None photo means "don't change the existing one".
    """
    department = Department.objects.get(id=department_id)
    branch     = Branch.objects.get(id=branch_id)

    manager = None
    if manager_id:
        manager = Employee.objects.get(id=manager_id)

    employee.first_name      = first_name
    employee.last_name       = last_name
    employee.email           = email
    employee.department      = department
    employee.branch          = branch
    employee.designation     = designation
    employee.joining_date    = joining_date
    employee.employment_type = employment_type
    employee.phone           = phone
    employee.notes           = notes
    employee.status          = status
    employee.manager         = manager

    if profile_photo:
        employee.profile_photo = profile_photo

    employee.save()
    return employee


@transaction.atomic
def delete_employee(*, employee: Employee) -> None:
    """
    Hard-deletes an employee record.

    WHY not soft-delete here?
    Assignment and audit records already cascade to SET_NULL / CASCADE,
    so removing the employee won't destroy history — assignments keep
    their records, and audit logs reference the UUID.
    """
    employee.delete()
