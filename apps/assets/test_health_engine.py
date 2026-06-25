import datetime
import pytest
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization
from apps.organizations.services import create_branch, create_department

from apps.employees.models import Employee
from apps.assignments.services import assign_asset
from apps.assets.models import Category, Asset, AssetHealthHistory
from apps.maintenance.models import MaintenanceTicket
from apps.maintenance.services import raise_maintenance_ticket, resolve_maintenance_ticket
from apps.notifications.models import Notification
from apps.assets.asset_health_service import calculate_asset_health, get_fleet_health_summary
from apps.dashboard.selectors import get_dashboard_metrics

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
    Role.objects.get_or_create(code="ASSET_MANAGER", name="Asset Manager", is_system_role=True)
    Role.objects.get_or_create(code="ORG_ADMIN", name="Organization Admin", is_system_role=True)
    Role.objects.get_or_create(code="EMPLOYEE", name="Employee", is_system_role=True)

    # Setup Admin User
    admin_user = create_user(
        email="admin_health@example.com",
        password="securepassword123",
        first_name="Health",
        last_name="Admin",
        role_code="ASSET_MANAGER"
    )

    # Setup Custodian Employee
    employee_user = create_user(
        email="custodian@example.com",
        password="securepassword123",
        first_name="Asset",
        last_name="User",
        role_code="EMPLOYEE"
    )

    employee = Employee.objects.create(
        employee_id="EMP-HEALTH-01",
        first_name="Asset",
        last_name="User",
        email="custodian@example.com",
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
        'employee': employee,
        'employee_user': employee_user
    }


def test_calculate_health_score_standard(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # 1. Test brand new asset (Score should be 100)
    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Test MacBook",
        brand="Apple",
        model="Pro",
        serial_number="SN-HEALTH-111",
        purchase_cost=2000.00,
        purchase_date=today,
        location=setup['branch'],
        warranty_start=today,
        warranty_end=today + datetime.timedelta(days=365)
    )

    res = calculate_asset_health(asset, save=True)
    assert res['score'] == 100
    assert res['status'] == 'Excellent'
    assert asset.health_score == 100
    assert asset.health_status == 'Excellent'

    # 2. Test aging asset (2 years old)
    # Age deduction: 2 * 5 = 10 points
    # Score should be 90
    asset.purchase_date = today - datetime.timedelta(days=730)
    asset.save()  # Triggers signal

    asset.refresh_from_db()
    assert asset.health_score == 90
    assert asset.health_status == 'Excellent'

    # 3. Test expired warranty
    # Warranty expired: -20 points
    # Score: 100 - (2 * 5) - 20 = 70 (Good)
    asset.warranty_end = today - datetime.timedelta(days=10)
    asset.save()

    asset.refresh_from_db()
    assert asset.health_score == 70
    assert asset.health_status == 'Good'


def test_maintenance_tickets_impact_and_signals(test_setup):
    setup = test_setup
    today = timezone.now().date()

    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Test ThinkPad",
        brand="Lenovo",
        model="T14",
        serial_number="SN-HEALTH-222",
        purchase_cost=1200.00,
        purchase_date=today,
        location=setup['branch']
    )

    assert asset.health_score == 100

    # Raise maintenance ticket
    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Broken Screen",
        priority="High"
    )

    # Recalculated health score: 100 - (0 * 5) - (1 * 5) = 95
    asset.refresh_from_db()
    assert asset.health_score == 95

    # Create another ticket
    ticket2 = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Battery Issue",
        priority="Medium"
    )

    # Recalculated health score: 100 - (2 * 5) = 90
    asset.refresh_from_db()
    assert asset.health_score == 90


def test_health_history_snapshots(test_setup):
    setup = test_setup
    today = timezone.now().date()

    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Snap Dell",
        brand="Dell",
        model="XPS",
        serial_number="SN-HEALTH-333",
        purchase_cost=1500.00,
        purchase_date=today,
        location=setup['branch']
    )

    # First calculate creates history record
    assert AssetHealthHistory.objects.filter(asset=asset).count() == 1

    # Update asset with same stats, history count remains 1
    calculate_asset_health(asset, save=True)
    assert AssetHealthHistory.objects.filter(asset=asset).count() == 1

    # Change purchase date to trigger score drop
    asset.purchase_date = today - datetime.timedelta(days=730)
    asset.save()

    # History count should now be 2
    assert AssetHealthHistory.objects.filter(asset=asset).count() == 2
    history = AssetHealthHistory.objects.filter(asset=asset).order_by('-recorded_at')
    assert history[0].score == 90
    assert history[1].score == 100


def test_notification_alert_triggers(test_setup):
    setup = test_setup
    today = timezone.now().date()

    asset = Asset.objects.create(
        category=setup['category'],
        asset_name="Notify iMac",
        brand="Apple",
        model="iMac",
        serial_number="SN-HEALTH-444",
        purchase_cost=2500.00,
        purchase_date=today,
        location=setup['branch']
    )

    # Assign asset to employee
    assign_asset(
        asset_id=str(asset.id),
        employee_id=str(setup['employee'].id),
        assigned_by_user=setup['admin_user'],
        assigned_date=today,
        due_date=today + datetime.timedelta(days=30)
    )


    # Verify no warning/critical notifications yet
    assert Notification.objects.filter(verb__in=["HEALTH_WARNING", "HEALTH_CRITICAL"]).count() == 0

    # Degrade score below 40 (e.g. 13 maintenance tickets)
    # Deduct: 13 * 5 = 65 points. Score: 35
    for i in range(13):
        MaintenanceTicket.objects.create(
            asset=asset,
            issue_description=f"Issue {i}",
            priority="Medium",
            status="Open"
        )
    # Recalculate manually to save and check alert
    calculate_asset_health(asset, save=True)

    asset.refresh_from_db()
    assert asset.health_score == 35  # Poor (< 40)

    # Notification warnings should have been generated for custodian and admin users
    warnings = Notification.objects.filter(verb="HEALTH_WARNING")
    assert warnings.count() > 0
    # Make sure custodian got notified
    assert warnings.filter(recipient=setup['employee_user']).exists()
    # Make sure admin got notified
    assert warnings.filter(recipient=setup['admin_user']).exists()


def test_dashboard_aggregations(test_setup):
    setup = test_setup
    today = timezone.now().date()

    # Clear existing assets to ensure clean tests
    Asset.objects.all().delete()
    AssetHealthHistory.objects.all().delete()

    # Create 3 assets in different health tiers
    # 1. Excellent (100)
    asset_exc = Asset.objects.create(
        category=setup['category'],
        asset_name="Exc Asset",
        brand="Brand",
        model="Model",
        serial_number="SN-HEALTH-E",
        purchase_cost=1000.00,
        purchase_date=today,
        location=setup['branch']
    )
    # 2. Fair (Score: 100 - 11*5 = 45)
    asset_fair = Asset.objects.create(
        category=setup['category'],
        asset_name="Fair Asset",
        brand="Brand",
        model="Model",
        serial_number="SN-HEALTH-F",
        purchase_cost=1000.00,
        purchase_date=today,
        location=setup['branch']
    )
    for i in range(11):
        MaintenanceTicket.objects.create(
            asset=asset_fair,
            issue_description=f"Issue {i}",
            priority="Medium"
        )
    calculate_asset_health(asset_fair, save=True)

    # 3. Critical (Score: 100 - 18*5 = 10)
    asset_crit = Asset.objects.create(
        category=setup['category'],
        asset_name="Crit Asset",
        brand="Brand",
        model="Model",
        serial_number="SN-HEALTH-C",
        purchase_cost=1000.00,
        purchase_date=today,
        location=setup['branch']
    )
    for i in range(18):
        MaintenanceTicket.objects.create(
            asset=asset_crit,
            issue_description=f"Issue {i}",
            priority="Medium"
        )
    calculate_asset_health(asset_crit, save=True)

    summary = get_fleet_health_summary()
    
    # Check Average score: (100 + 45 + 10) / 3 = 51.7
    assert summary['avg_health'] == 51.7

    # Check Distribution
    assert summary['health_distribution']['Excellent'] == 1
    assert summary['health_distribution']['Fair'] == 1
    assert summary['health_distribution']['Critical'] == 1
    assert summary['health_distribution']['Good'] == 0
    assert summary['health_distribution']['Poor'] == 0

    # Check Critical list
    assert asset_crit in list(summary['critical_assets'])
    assert len(summary['critical_assets']) == 1

    # Check Dashboard view metrics wrapper
    metrics = get_dashboard_metrics()
    assert 'fleet_health' in metrics
    assert metrics['fleet_health']['avg_health'] == 51.7
