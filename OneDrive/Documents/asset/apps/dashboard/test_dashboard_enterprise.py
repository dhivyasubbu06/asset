import datetime
import pytest
from django.utils import timezone
from django.contrib.auth import get_user_model

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization
from apps.organizations.services import create_branch, create_department
from apps.employees.models import Employee
from apps.assignments.models import Assignment
from apps.assets.models import Category, Asset
from apps.dashboard.selectors import get_dashboard_metrics

User = get_user_model()


@pytest.fixture
def dashboard_setup(db):
    # Setup Organization and Branch
    org = Organization.objects.first() or Organization.objects.create(name="Test Org")
    branch = create_branch(organization_id=org.id, name="Test Branch", location="Test Location")
    dept = create_department(name="Test Dept", branch_id=branch.id)

    # Setup Category
    category = Category.objects.create(
        name="Laptops",
        description="Office laptops",
        depreciation_rate_annual=20.0,
        useful_life_years=5
    )

    # Setup User Roles
    Role.objects.get_or_create(code="SUPER_ADMIN", name="Super Admin", is_system_role=True)
    Role.objects.get_or_create(code="EMPLOYEE", name="Employee", is_system_role=True)

    # Setup Admin User
    admin_user = create_user(
        email="admin_dash@example.com",
        password="securepassword123",
        first_name="Dash",
        last_name="Admin",
        role_code="SUPER_ADMIN"
    )

    # Setup Custodian Employee
    employee_user = create_user(
        email="custodian_dash@example.com",
        password="securepassword123",
        first_name="Dash",
        last_name="User",
        role_code="EMPLOYEE"
    )

    employee = Employee.objects.create(
        employee_id="EMP-DASH-01",
        first_name="Dash",
        last_name="User",
        email="custodian_dash@example.com",
        user=employee_user,
        designation="Developer",
        branch=branch,
        department=dept,
        joining_date=timezone.now().date(),
        employment_type="Permanent",
        status="Active"
    )

    return {
        'branch': branch,
        'department': dept,
        'category': category,
        'admin_user': admin_user,
        'employee': employee
    }


def test_dashboard_metrics_aggregation(dashboard_setup):
    setup = dashboard_setup
    today = timezone.now().date()

    # Clear existing assets to ensure precise numbers
    Asset.objects.all().delete()

    # 1. Available Asset with Warranty expiring in 15 days (Available, Total, Expiring)
    asset_avail = Asset.objects.create(
        category=setup['category'],
        asset_name="Avail Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-DASH-01",
        purchase_cost=1000.00,
        current_value=1000.00,
        purchase_date=today - datetime.timedelta(days=10),
        warranty_end=today + datetime.timedelta(days=15),
        status="Available",
        location=setup['branch']
    )

    # 2. Assigned Asset with Health Score < 40 (Assigned, Total, Critical)
    asset_assigned = Asset.objects.create(
        category=setup['category'],
        asset_name="Assigned Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-DASH-02",
        purchase_cost=1000.00,
        current_value=800.00,
        purchase_date=today - datetime.timedelta(days=365 * 13),
        warranty_end=today - datetime.timedelta(days=365 * 12),
        status="Assigned",
        location=setup['branch']
    )

    # Create active assignment for the assigned asset
    Assignment.objects.create(
        asset=asset_assigned,
        employee=setup['employee'],
        assigned_by=setup['admin_user'],
        assigned_date=today - datetime.timedelta(days=15),
        status='active'
    )

    # 3. Maintenance Asset (Maintenance, Total)
    Asset.objects.create(
        category=setup['category'],
        asset_name="Maint Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-DASH-03",
        purchase_cost=1000.00,
        current_value=850.00,
        purchase_date=today - datetime.timedelta(days=20),
        status="Maintenance",
        location=setup['branch']
    )

    # 4. Idle Asset (Idle/Unused, Total) - purchased 80 days ago, never assigned
    Asset.objects.create(
        category=setup['category'],
        asset_name="Idle Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-DASH-04",
        purchase_cost=1000.00,
        current_value=700.00,
        purchase_date=today - datetime.timedelta(days=80),
        status="Available",
        location=setup['branch']
    )

    metrics = get_dashboard_metrics()

    # KPIs check
    assert metrics['total_assets'] == 4
    assert metrics['assigned_assets'] == 1
    assert metrics['available_assets'] == 2  # Avail Laptop + Idle Laptop
    assert metrics['maintenance_assets'] == 1
    assert metrics['critical_assets'] == 1   # Assigned Laptop has score 35
    assert metrics['warranty_expiring_assets'] == 1  # Avail Laptop expires in 15 days
    assert metrics['idle_assets'] == 1       # Idle Laptop is Idle tier

    # Category chart check
    assert metrics['asset_distribution']['Laptops'] == 4

    # Department usage check
    assert metrics['department_usage']['Test Dept']['count'] == 1
    assert metrics['department_usage']['Test Dept']['value'] == 800.00
