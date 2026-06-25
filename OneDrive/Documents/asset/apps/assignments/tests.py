import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from datetime import date, timedelta

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization, Branch
from apps.organizations.services import create_branch
from apps.assets.models import Category, Asset
from apps.assets.services import create_asset
from apps.assignments.models import Assignment
from apps.assignments.services import assign_asset, return_asset
from apps.assignments.selectors import (
    get_assignments_list, get_current_assignments,
    get_overdue_assignments, get_assignment_by_id, search_assignments
)
from apps.employees.models import Employee

User = get_user_model()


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


@pytest.fixture
def test_data(db):
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Test Org")
    branch = create_branch(organization_id=org.id, name="London Campus", location="London, UK")
    
    from apps.organizations.services import create_department
    dept = create_department(name="Engineering", branch_id=branch.id)
    
    category, _ = Category.objects.get_or_create(
        name="Laptop",
        defaults={
            "description": "Laptops",
            "depreciation_rate_annual": 20.0,
            "useful_life_years": 5
        }
    )
    
    asset = create_asset(
        category_id=category.id,
        asset_name="ThinkPad T14",
        brand="Lenovo",
        model="T14 Gen 4",
        serial_number="SN-THINK-T14",
        purchase_cost=1200.0,
        purchase_date=date.today(),
        location_id=branch.id,
    )
    
    employee = Employee.objects.create(
        employee_id="EMP001",
        first_name="John",
        last_name="Doe",
        email="john.doe@example.com",
        branch=branch,
        department=dept,
        designation="Software Developer",
        joining_date=date.today()
    )


    
    return {
        "org": org,
        "branch": branch,
        "category": category,
        "asset": asset,
        "employee": employee
    }


# ── Service Layer and Business Rule Tests ───────────────────────

@pytest.mark.django_db
def test_successful_asset_assignment(test_data, admin_client):
    _, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    assignment = assign_asset(
        asset_id=str(asset.id),
        employee_id=employee.id,
        assigned_by_user=admin_user,
        assigned_date=date.today(),
        due_date=date.today() + timedelta(days=30),
        remarks="Check out to new hire"
    )

    assert assignment.id is not None
    assert assignment.status == 'active'
    assert assignment.asset == asset
    assert assignment.employee == employee
    assert assignment.remarks == "Check out to new hire"
    
    asset.refresh_from_db()
    assert asset.status == 'Assigned'


@pytest.mark.django_db
def test_cannot_assign_non_available_asset(test_data, admin_client):
    _, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    # Manually change asset status to Maintenance
    asset.status = 'Maintenance'
    asset.save()

    with pytest.raises(ValidationError) as excinfo:
        assign_asset(
            asset_id=str(asset.id),
            employee_id=employee.id,
            assigned_by_user=admin_user,
            assigned_date=date.today()
        )
    assert "Only Available assets can be assigned" in str(excinfo.value)


@pytest.mark.django_db
def test_cannot_assign_asset_twice(test_data, admin_client):
    _, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    # First assignment
    assign_asset(
        asset_id=str(asset.id),
        employee_id=employee.id,
        assigned_by_user=admin_user,
        assigned_date=date.today()
    )

    # Second assignment should fail — either the status-check or the active-custody
    # check will fire. Both are valid guards against double-assignment.
    with pytest.raises(ValidationError) as excinfo:
        assign_asset(
            asset_id=str(asset.id),
            employee_id=employee.id,
            assigned_by_user=admin_user,
            assigned_date=date.today()
        )
    error_msg = str(excinfo.value)
    assert (
        "already assigned to an employee" in error_msg or
        "Only Available assets can be assigned" in error_msg
    ), f"Unexpected error: {error_msg}"


@pytest.mark.django_db
def test_return_asset(test_data, admin_client):
    _, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    assignment = assign_asset(
        asset_id=str(asset.id),
        employee_id=employee.id,
        assigned_by_user=admin_user,
        assigned_date=date.today()
    )

    returned_assignment = return_asset(
        assignment=assignment,
        return_date=date.today(),
        remarks="Returned in good condition"
    )

    assert returned_assignment.status == 'returned'
    assert returned_assignment.return_date == date.today()
    assert "Returned in good condition" in returned_assignment.remarks
    
    asset.refresh_from_db()
    assert asset.status == 'Available'


# ── Selectors Tests ─────────────────────────────────────────────

@pytest.mark.django_db
def test_assignment_selectors(test_data, admin_client):
    _, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    assignment = assign_asset(
        asset_id=str(asset.id),
        employee_id=employee.id,
        assigned_by_user=admin_user,
        assigned_date=date.today() - timedelta(days=5),
        due_date=date.today() - timedelta(days=1)  # Overdue
    )

    assert assignment in get_assignments_list()
    assert assignment in get_current_assignments()
    assert assignment in get_overdue_assignments()
    assert get_assignment_by_id(assignment_id=str(assignment.id)) == assignment

    # Test search query
    assert assignment in search_assignments(query="Doe")
    assert assignment in search_assignments(query="ThinkPad")
    assert assignment in search_assignments(status="active")
    assert assignment not in search_assignments(status="returned")


# ── Views and HTTP Form Tests ───────────────────────────────────

@pytest.mark.django_db
def test_assignment_views(admin_client, test_data):
    client, admin_user = admin_client
    asset = test_data["asset"]
    employee = test_data["employee"]

    # 1. Access ListView
    url_list = reverse("assignments:list")
    response = client.get(url_list)
    assert response.status_code == 200

    # 2. Checkout via CreateView
    url_create = reverse("assignments:assign")
    form_data = {
        "asset": str(asset.id),
        "employee": employee.id,
        "assigned_date": date.today().isoformat(),
        "due_date": (date.today() + timedelta(days=14)).isoformat(),
        "remarks": "Form test checkout"
    }
    response = client.post(url_create, data=form_data)
    assert response.status_code == 302
    
    assignment = Assignment.objects.get(asset=asset, status='active')
    assert assignment.remarks == "Form test checkout"
    
    # 3. Access DetailView
    url_detail = reverse("assignments:detail", kwargs={"pk": assignment.pk})
    response = client.get(url_detail)
    assert response.status_code == 200
    assert "Form test checkout" in response.content.decode()

    # 4. Return via FormView
    url_return = reverse("assignments:return", kwargs={"pk": assignment.pk})
    return_data = {
        "return_date": date.today().isoformat(),
        "remarks": "Returned via web form"
    }
    response = client.post(url_return, data=return_data)
    assert response.status_code == 302
    
    assignment.refresh_from_db()
    assert assignment.status == 'returned'
    assert "Returned via web form" in assignment.remarks
