import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from datetime import date, timedelta

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization
from apps.organizations.services import create_branch, create_department
from apps.assets.models import Category
from apps.assets.services import create_asset
from apps.assignments.models import Assignment
from apps.assignments.services import assign_asset
from apps.employees.models import Employee
from apps.transfers.models import AssetTransfer
from apps.transfers.services import transfer_asset
from apps.transfers.selectors import (
    get_all_transfers,
    get_transfer_by_id,
    get_asset_transfer_history,
    get_employee_transfer_history,
    search_transfers,
)

User = get_user_model()


# ── Fixtures ────────────────────────────────────────────────────


@pytest.fixture
def seeded_roles(db):
    Role.objects.get_or_create(code="SUPER_ADMIN", name="Super Admin", is_system_role=True)
    role, _ = Role.objects.get_or_create(code="ORG_ADMIN", name="Organization Admin", is_system_role=True)
    return role


@pytest.fixture
def admin_client(client, seeded_roles):
    admin_user = create_user(
        email="transfer_admin@example.com",
        password="securepassword123",
        first_name="Transfer",
        last_name="Admin",
        role_code="ORG_ADMIN",
    )
    client.login(email="transfer_admin@example.com", password="securepassword123")
    return client, admin_user


@pytest.fixture
def transfer_test_data(db):
    """
    Creates base test data for transfer tests:
    org, branch, department, category, asset (assigned to employee_a),
    employee_a (current custodian), employee_b (transfer target).
    """
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Transfer Test Org")
    branch = create_branch(organization_id=org.id, name="Transfer Campus", location="Berlin, DE")
    dept = create_department(name="Transfer Engineering", branch_id=branch.id)

    category, _ = Category.objects.get_or_create(
        name="Monitor",
        defaults={
            "description": "Monitors",
            "depreciation_rate_annual": 15.0,
            "useful_life_years": 5,
        },
    )

    asset = create_asset(
        category_id=category.id,
        asset_name="Dell U2723QE",
        brand="Dell",
        model="U2723QE",
        serial_number="SN-DELL-MON-001",
        purchase_cost=650.00,
        purchase_date=date.today(),
        location_id=branch.id,
    )

    employee_a = Employee.objects.create(
        employee_id="TRF-EMP-A",
        first_name="Alice",
        last_name="Sender",
        email="alice.sender@example.com",
        branch=branch,
        department=dept,
        designation="Designer",
        joining_date=date.today() - timedelta(days=365),
    )

    employee_b = Employee.objects.create(
        employee_id="TRF-EMP-B",
        first_name="Bob",
        last_name="Receiver",
        email="bob.receiver@example.com",
        branch=branch,
        department=dept,
        designation="Engineer",
        joining_date=date.today() - timedelta(days=180),
    )

    return {
        "org": org,
        "branch": branch,
        "dept": dept,
        "category": category,
        "asset": asset,
        "employee_a": employee_a,
        "employee_b": employee_b,
    }


def _assign_asset_to_employee(asset, employee, admin_user):
    """Helper: assign an asset to an employee and return the Assignment."""
    return assign_asset(
        asset_id=str(asset.id),
        employee_id=str(employee.id),
        assigned_by_user=admin_user,
        assigned_date=date.today(),
    )


# ── Service Layer Tests ─────────────────────────────────────────


@pytest.mark.django_db
def test_successful_transfer(transfer_test_data, admin_client):
    """Happy path: asset transferred from employee_a to employee_b."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]
    emp_b = data["employee_b"]

    # Pre-condition: assign asset to employee_a
    original_assignment = _assign_asset_to_employee(asset, emp_a, admin_user)

    # Execute transfer
    transfer = transfer_asset(
        asset_id=str(asset.id),
        from_employee_id=str(emp_a.id),
        to_employee_id=str(emp_b.id),
        transferred_by_user=admin_user,
        transfer_date=date.today(),
        remarks="Team restructuring",
    )

    # Verify transfer record
    assert transfer.id is not None
    assert transfer.asset == asset
    assert transfer.from_employee == emp_a
    assert transfer.to_employee == emp_b
    assert transfer.remarks == "Team restructuring"
    assert transfer.from_assignment is not None
    assert transfer.to_assignment is not None

    # Verify old assignment is closed
    original_assignment.refresh_from_db()
    assert original_assignment.status == "returned"
    assert original_assignment.return_date == date.today()
    assert emp_b.full_name in original_assignment.remarks

    # Verify new assignment was created
    new_assignment = Assignment.objects.get(asset=asset, status="active")
    assert new_assignment.employee == emp_b
    assert emp_a.full_name in new_assignment.remarks

    # Verify asset status is still Assigned
    asset.refresh_from_db()
    assert asset.status == "Assigned"


@pytest.mark.django_db
def test_cannot_transfer_unassigned_asset(transfer_test_data, admin_client):
    """Business Rule 1: Asset must be 'Assigned'."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]  # status is 'Available'

    with pytest.raises(ValidationError) as excinfo:
        transfer_asset(
            asset_id=str(asset.id),
            from_employee_id=str(data["employee_a"].id),
            to_employee_id=str(data["employee_b"].id),
            transferred_by_user=admin_user,
            transfer_date=date.today(),
        )
    assert "Only assets with status 'Assigned' can be transferred" in str(excinfo.value)


@pytest.mark.django_db
def test_cannot_transfer_wrong_from_employee(transfer_test_data, admin_client):
    """Business Rule 2: from_employee must be the active custodian."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]
    emp_b = data["employee_b"]

    # Assign to employee_a
    _assign_asset_to_employee(asset, emp_a, admin_user)

    # Try to transfer FROM employee_b (who is NOT the custodian)
    with pytest.raises(ValidationError) as excinfo:
        transfer_asset(
            asset_id=str(asset.id),
            from_employee_id=str(emp_b.id),
            to_employee_id=str(emp_a.id),
            transferred_by_user=admin_user,
            transfer_date=date.today(),
        )
    assert "not the current custodian" in str(excinfo.value)


@pytest.mark.django_db
def test_cannot_transfer_to_same_employee(transfer_test_data, admin_client):
    """Business Rule 3: from_employee != to_employee."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]

    _assign_asset_to_employee(asset, emp_a, admin_user)

    with pytest.raises(ValidationError) as excinfo:
        transfer_asset(
            asset_id=str(asset.id),
            from_employee_id=str(emp_a.id),
            to_employee_id=str(emp_a.id),
            transferred_by_user=admin_user,
            transfer_date=date.today(),
        )
    assert "Cannot transfer an asset to its current custodian" in str(excinfo.value)


@pytest.mark.django_db
def test_cannot_transfer_to_inactive_employee(transfer_test_data, admin_client):
    """Business Rule 4: to_employee must be Active."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]
    emp_b = data["employee_b"]

    _assign_asset_to_employee(asset, emp_a, admin_user)

    # Deactivate employee_b
    emp_b.status = "Resigned"
    emp_b.save()

    with pytest.raises(ValidationError) as excinfo:
        transfer_asset(
            asset_id=str(asset.id),
            from_employee_id=str(emp_a.id),
            to_employee_id=str(emp_b.id),
            transferred_by_user=admin_user,
            transfer_date=date.today(),
        )
    assert "Assets can only be transferred to active employees" in str(excinfo.value)


# ── Selector Tests ──────────────────────────────────────────────


@pytest.mark.django_db
def test_transfer_selectors(transfer_test_data, admin_client):
    """Verifies all selector queries work correctly."""
    _, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]
    emp_b = data["employee_b"]

    _assign_asset_to_employee(asset, emp_a, admin_user)

    transfer = transfer_asset(
        asset_id=str(asset.id),
        from_employee_id=str(emp_a.id),
        to_employee_id=str(emp_b.id),
        transferred_by_user=admin_user,
        transfer_date=date.today(),
        remarks="Selector test",
    )

    # get_all_transfers
    all_transfers = get_all_transfers()
    assert transfer in all_transfers

    # get_transfer_by_id
    fetched = get_transfer_by_id(str(transfer.id))
    assert fetched == transfer

    # get_asset_transfer_history
    asset_history = get_asset_transfer_history(str(asset.id))
    assert transfer in asset_history

    # get_employee_transfer_history (both sides)
    emp_a_history = get_employee_transfer_history(str(emp_a.id))
    assert transfer in emp_a_history
    emp_b_history = get_employee_transfer_history(str(emp_b.id))
    assert transfer in emp_b_history

    # search_transfers
    assert transfer in search_transfers("Dell")
    assert transfer in search_transfers("Alice")
    assert transfer in search_transfers("Bob")
    assert transfer in search_transfers("TRF-EMP-A")


# ── View Tests ──────────────────────────────────────────────────


@pytest.mark.django_db
def test_transfer_views(admin_client, transfer_test_data):
    """End-to-end: list view, initiate transfer via form, detail view."""
    client, admin_user = admin_client
    data = transfer_test_data
    asset = data["asset"]
    emp_a = data["employee_a"]
    emp_b = data["employee_b"]

    # Pre-assign asset so it shows up as 'Assigned'
    _assign_asset_to_employee(asset, emp_a, admin_user)

    # 1. ListView returns 200
    url_list = reverse("transfers:list")
    response = client.get(url_list)
    assert response.status_code == 200

    # 2. Initiate form GET returns 200
    url_initiate = reverse("transfers:initiate")
    response = client.get(url_initiate)
    assert response.status_code == 200

    # 3. POST transfer form
    form_data = {
        "asset": str(asset.id),
        "from_employee": str(emp_a.id),
        "to_employee": str(emp_b.id),
        "transfer_date": date.today().isoformat(),
        "remarks": "View test transfer",
    }
    response = client.post(url_initiate, data=form_data)
    assert response.status_code == 302  # redirect to detail

    # Verify transfer created
    transfer = AssetTransfer.objects.get(asset=asset)
    assert transfer.from_employee == emp_a
    assert transfer.to_employee == emp_b

    # 4. DetailView returns 200
    url_detail = reverse("transfers:detail", kwargs={"pk": transfer.pk})
    response = client.get(url_detail)
    assert response.status_code == 200
    assert "View test transfer" in response.content.decode()

    # 5. Custodian API returns JSON
    url_api = reverse("transfers:api_custodian", kwargs={"asset_id": asset.id})
    response = client.get(url_api)
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["employee_name"] == emp_b.full_name
