from datetime import date
import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization, Branch, Department
from apps.organizations.services import create_branch, create_department
from apps.employees.models import Employee
from apps.employees.services import create_employee, update_employee, delete_employee
from apps.employees.selectors import get_employee_list, search_employees, get_employee_by_id

User = get_user_model()


@pytest.fixture
def org_and_branch(db):
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Test Org")
    branch = create_branch(organization_id=org.id, name="Test Branch", location="Test Location")
    dept = create_department(name="Test Dept", branch_id=branch.id)
    return org, branch, dept


@pytest.fixture
def seeded_roles(db):
    Role.objects.get_or_create(code="SUPER_ADMIN", name="Super Admin", is_system_role=True)
    role, _ = Role.objects.get_or_create(code="ORG_ADMIN", name="Organization Admin", is_system_role=True)
    return role


@pytest.fixture
def admin_client(client, seeded_roles):
    admin_user = create_user(
        email="admin@example.com",
        password="securepassword123",
        first_name="Admin",
        last_name="User",
        role_code="ORG_ADMIN",
    )
    client.login(email="admin@example.com", password="securepassword123")
    return client, admin_user


@pytest.mark.django_db
def test_employee_model_properties(org_and_branch):
    _, branch, dept = org_and_branch
    emp = Employee.objects.create(
        employee_id="EMP-100",
        first_name="Jane",
        last_name="Doe",
        email="jane.doe@example.com",
        department=dept,
        branch=branch,
        designation="Developer",
        joining_date=date.today(),
    )
    assert emp.full_name == "Jane Doe"
    assert str(emp) == "Jane Doe (EMP-100)"


@pytest.mark.django_db
def test_employee_services(org_and_branch):
    _, branch, dept = org_and_branch

    # Create
    emp = create_employee(
        employee_id="EMP-200",
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Manager",
        joining_date=date.today(),
        employment_type="Contract",
        phone="555-1234",
        notes="First contract hire",
        status="Active",
    )
    assert emp.id is not None
    assert emp.employee_id == "EMP-200"
    assert emp.employment_type == "Contract"

    # Update
    updated_emp = update_employee(
        employee=emp,
        first_name="Alice",
        last_name="Johnson",
        email="alice.j@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Senior Manager",
        joining_date=date.today(),
        employment_type="Permanent",
        phone="555-4321",
        notes="Updated notes",
        status="Active",
    )
    assert updated_emp.last_name == "Johnson"
    assert updated_emp.email == "alice.j@example.com"
    assert updated_emp.designation == "Senior Manager"
    assert updated_emp.employment_type == "Permanent"

    # Delete
    delete_employee(employee=updated_emp)
    assert not Employee.objects.filter(employee_id="EMP-200").exists()


@pytest.mark.django_db
def test_employee_selectors(org_and_branch):
    _, branch, dept = org_and_branch
    emp1 = create_employee(
        employee_id="EMP-301",
        first_name="Bob",
        last_name="Baker",
        email="bob@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Analyst",
        joining_date=date.today(),
        employment_type="Permanent",
        status="Active",
    )
    emp2 = create_employee(
        employee_id="EMP-302",
        first_name="Charlie",
        last_name="Chaplin",
        email="charlie@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Actor",
        joining_date=date.today(),
        employment_type="Intern",
        status="Inactive",
    )

    # get_employee_list
    assert list(get_employee_list()) == [emp1, emp2]

    # get_employee_by_id
    assert get_employee_by_id(employee_id=emp1.id) == emp1

    # search_employees
    assert emp1 in search_employees(query="Baker")
    assert emp2 not in search_employees(query="Baker")
    assert emp2 in search_employees(query="charlie")

    # filter by status
    assert list(search_employees(status="Active")) == [emp1]
    assert list(search_employees(status="Inactive")) == [emp2]

    # filter by employment type
    assert list(search_employees(employment_type="Intern")) == [emp2]


@pytest.mark.django_db
def test_employee_views_crud(admin_client, org_and_branch):
    client, admin_user = admin_client
    _, branch, dept = org_and_branch

    # List view
    url_list = reverse("employees:list")
    response = client.get(url_list)
    assert response.status_code == 200

    # Create view
    url_create = reverse("employees:create")
    gif_data = (
        b'GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff'
        b'!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;'
    )
    photo = SimpleUploadedFile("avatar.gif", gif_data, content_type="image/gif")
    data = {
        "employee_id": "EMP-400",
        "first_name": "Dev",
        "last_name": "User",
        "email": "dev.user@example.com",
        "phone": "123-456",
        "department": dept.id,
        "branch": branch.id,
        "designation": "Developer",
        "employment_type": "Permanent",
        "joining_date": "2026-06-24",
        "status": "Active",
        "profile_photo": photo,
        "notes": "Developer account",
    }
    response = client.post(url_create, data=data)
    assert response.status_code == 302
    emp = Employee.objects.get(employee_id="EMP-400")
    assert emp.first_name == "Dev"
    assert emp.profile_photo.name.startswith("employee_photos/avatar")
    assert emp.profile_photo.name.endswith(".gif")

    # Detail view
    url_detail = reverse("employees:detail", kwargs={"pk": emp.pk})
    response = client.get(url_detail)
    assert response.status_code == 200
    assert "Dev User" in response.content.decode()

    # Update view
    url_edit = reverse("employees:edit", kwargs={"pk": emp.pk})
    data["last_name"] = "Modified"
    data.pop("profile_photo", None)
    response = client.post(url_edit, data=data)
    if response.status_code != 302:
        print("Update Form Errors:", response.context['form'].errors)
    assert response.status_code == 302
    emp.refresh_from_db()
    assert emp.last_name == "Modified"

    # Delete view
    url_delete = reverse("employees:delete", kwargs={"pk": emp.pk})
    response = client.post(url_delete)
    assert response.status_code == 302
    assert not Employee.objects.filter(pk=emp.pk).exists()
