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
from apps.assets.idle_asset_service import (
    calculate_asset_idle_days,
    get_idle_assets_report,
    TIER_ACTIVE,
    TIER_LOW_USAGE,
    TIER_IDLE,
    TIER_UNUSED
)

User = get_user_model()


@pytest.fixture
def test_setup(db):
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
        email="admin_idle@example.com",
        password="securepassword123",
        first_name="Idle",
        last_name="Admin",
        role_code="SUPER_ADMIN"
    )

    # Setup Custodian Employee
    employee_user = create_user(
        email="custodian_idle@example.com",
        password="securepassword123",
        first_name="Asset",
        last_name="User",
        role_code="EMPLOYEE"
    )

    employee = Employee.objects.create(
        employee_id="EMP-IDLE-01",
        first_name="Asset",
        last_name="User",
        email="custodian_idle@example.com",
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
        'category': category,
        'admin_user': admin_user,
        'employee': employee
    }


def test_calculate_idle_days_never_assigned(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # 1. Brand new asset purchased today (0 idle days, Active)
    asset_new = Asset.objects.create(
        category=setup['category'],
        asset_name="New Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-01",
        purchase_cost=1000.00,
        current_value=1000.00,
        purchase_date=today,
        status="Available",
        location=setup['branch']
    )
    result = calculate_asset_idle_days(asset_new)
    assert result['idle_days'] == 0
    assert result['tier'] == TIER_ACTIVE
    assert result['estimated_savings'] == 0.0

    # 2. Asset purchased 45 days ago (45 idle days, Low Usage)
    asset_low = Asset.objects.create(
        category=setup['category'],
        asset_name="Low Usage Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-02",
        purchase_cost=1000.00,
        current_value=900.00,
        purchase_date=today - datetime.timedelta(days=45),
        status="Available",
        location=setup['branch']
    )
    result = calculate_asset_idle_days(asset_low)
    assert result['idle_days'] == 45
    assert result['tier'] == TIER_LOW_USAGE
    assert result['estimated_savings'] == 0.0

    # 3. Asset purchased 75 days ago (75 idle days, Idle)
    asset_idle = Asset.objects.create(
        category=setup['category'],
        asset_name="Idle Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-03",
        purchase_cost=1000.00,
        current_value=800.00,
        purchase_date=today - datetime.timedelta(days=75),
        status="Available",
        location=setup['branch']
    )
    result = calculate_asset_idle_days(asset_idle)
    assert result['idle_days'] == 75
    assert result['tier'] == TIER_IDLE
    # Idle assets estimate savings based on book value (current_value)
    assert result['estimated_savings'] == 800.00

    # 4. Asset purchased 100 days ago (100 idle days, Unused)
    asset_unused = Asset.objects.create(
        category=setup['category'],
        asset_name="Unused Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-04",
        purchase_cost=1000.00,
        current_value=700.00,
        purchase_date=today - datetime.timedelta(days=100),
        status="Available",
        location=setup['branch']
    )
    result = calculate_asset_idle_days(asset_unused)
    assert result['idle_days'] == 100
    assert result['tier'] == TIER_UNUSED
    # Unused assets fallback to 15% salvage if disposal_price not set
    assert result['estimated_savings'] == 150.00

    # 5. Asset purchased 100 days ago with disposal_price set
    asset_unused_disposal = Asset.objects.create(
        category=setup['category'],
        asset_name="Unused Laptop with disposal",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-05",
        purchase_cost=1000.00,
        current_value=700.00,
        disposal_price=300.00,
        purchase_date=today - datetime.timedelta(days=100),
        status="Available",
        location=setup['branch']
    )
    result = calculate_asset_idle_days(asset_unused_disposal)
    assert result['idle_days'] == 100
    assert result['tier'] == TIER_UNUSED
    assert result['estimated_savings'] == 300.00


def test_calculate_idle_days_currently_assigned(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # Asset assigned (assigned date 80 days ago)
    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Assigned Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-06",
        purchase_cost=1000.00,
        current_value=800.00,
        purchase_date=today - datetime.timedelta(days=80),
        status="Assigned",
        location=setup['branch']
    )

    Assignment.objects.create(
        asset=asset,
        employee=setup['employee'],
        assigned_by=setup['admin_user'],
        assigned_date=today - datetime.timedelta(days=80),
        status='active'
    )

    # Even though it was purchased 80 days ago, it is currently assigned (status="Assigned")
    result = calculate_asset_idle_days(asset)
    assert result['idle_days'] == 0
    assert result['tier'] == TIER_ACTIVE
    assert result['estimated_savings'] == 0.0


def test_calculate_idle_days_previously_assigned(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # Asset returned 70 days ago
    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Previously Assigned Laptop",
        brand="Apple",
        model="Pro",
        serial_number="SN-IDLE-07",
        purchase_cost=1000.00,
        current_value=800.00,
        purchase_date=today - datetime.timedelta(days=100),
        status="Available",
        location=setup['branch']
    )

    Assignment.objects.create(
        asset=asset,
        employee=setup['employee'],
        assigned_by=setup['admin_user'],
        assigned_date=today - datetime.timedelta(days=100),
        return_date=today - datetime.timedelta(days=70),
        status='returned'
    )

    result = calculate_asset_idle_days(asset)
    assert result['idle_days'] == 70
    assert result['tier'] == TIER_IDLE
    assert result['estimated_savings'] == 800.00


def test_get_idle_assets_report(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # Clean existing assets to have a deterministic report
    Asset.objects.all().delete()

    # Active
    Asset.objects.create(
        category=setup['category'],
        asset_name="A1",
        brand="B",
        model="M",
        serial_number="SN-01",
        purchase_cost=1000.00,
        current_value=1000.00,
        purchase_date=today,
        status="Available",
        location=setup['branch']
    )

    # Low Usage (40 days)
    Asset.objects.create(
        category=setup['category'],
        asset_name="A2",
        brand="B",
        model="M",
        serial_number="SN-02",
        purchase_cost=1000.00,
        current_value=900.00,
        purchase_date=today - datetime.timedelta(days=40),
        status="Available",
        location=setup['branch']
    )

    # Idle (80 days) -> Savings: 800.00 (book value)
    Asset.objects.create(
        category=setup['category'],
        asset_name="A3",
        brand="B",
        model="M",
        serial_number="SN-03",
        purchase_cost=1000.00,
        current_value=800.00,
        purchase_date=today - datetime.timedelta(days=80),
        status="Available",
        location=setup['branch']
    )

    # Unused (100 days) -> Savings: 150.00 (15% salvage fallback)
    Asset.objects.create(
        category=setup['category'],
        asset_name="A4",
        brand="B",
        model="M",
        serial_number="SN-04",
        purchase_cost=1000.00,
        current_value=700.00,
        purchase_date=today - datetime.timedelta(days=100),
        status="Available",
        location=setup['branch']
    )

    # Excluded status (Retired)
    Asset.objects.create(
        category=setup['category'],
        asset_name="A5",
        brand="B",
        model="M",
        serial_number="SN-05",
        purchase_cost=1000.00,
        current_value=500.00,
        purchase_date=today - datetime.timedelta(days=120),
        status="Retired",
        location=setup['branch']
    )

    report = get_idle_assets_report()

    assert report['counts']['active'] == 1
    assert report['counts']['low_usage'] == 1
    assert report['counts']['idle'] == 1
    assert report['counts']['unused'] == 1
    assert report['counts']['total_underutilized'] == 3  # low_usage + idle + unused

    # Total savings: 800 (Idle current_value) + 150 (Unused salvage) = 950.00
    assert report['total_estimated_savings'] == 950.00

    # Top idle assets should contain Idle and Unused, sorted by idle days (Unused: 100 days, then Idle: 80 days)
    assert len(report['top_idle_assets']) == 2
    assert report['top_idle_assets'][0]['asset'].asset_name == "A4"
    assert report['top_idle_assets'][0]['idle_days'] == 100
    assert report['top_idle_assets'][1]['asset'].asset_name == "A3"
    assert report['top_idle_assets'][1]['idle_days'] == 80
