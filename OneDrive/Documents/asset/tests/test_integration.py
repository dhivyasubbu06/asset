import pytest
from datetime import date, timedelta
from django.contrib.auth import get_user_model
from apps.accounts.models import Role, Profile
from apps.accounts.services import (
    create_user,
    update_user_profile,
    update_user_info,
    assign_role,
    deactivate_user,
    reactivate_user,
)
from apps.organizations.models import Organization, Branch, Department
from apps.organizations.services import (
    create_organization,
    create_branch,
    create_department,
)
from apps.employees.models import Employee
from apps.employees.services import (
    create_employee,
    update_employee,
)
from apps.assets.models import Category, Asset
from apps.assets.services import (
    create_asset,
    update_asset_depreciation,
    decommission_asset,
)
from apps.assignments.models import Assignment
from apps.assignments.services import (
    assign_asset,
    return_asset,
)
from apps.maintenance.models import MaintenanceTicket
from apps.maintenance.services import (
    raise_maintenance_ticket,
    resolve_maintenance_ticket,
)
from apps.dashboard.selectors import get_dashboard_metrics
from apps.notifications.models import Notification
from apps.notifications.services import (
    send_notification,
    mark_notification_as_read,
)
from apps.notifications.selectors import get_unread_notifications
from apps.reports.models import ReportExport
from apps.reports.services import log_report_export
from apps.reports.selectors import get_report_exports
from apps.audit_logs.models import AuditLog
from apps.audit_logs.services import log_action
from apps.audit_logs.selectors import get_audit_logs

User = get_user_model()


@pytest.fixture
def seeded_roles():
    roles = {}
    for code, name in [
        ("SUPER_ADMIN", "Super Admin"),
        ("ORG_ADMIN", "Organization Admin"),
        ("ASSET_MANAGER", "Asset Manager"),
        ("MANAGEMENT", "Management"),
        ("EMPLOYEE", "Employee"),
    ]:
        role, _ = Role.objects.get_or_create(code=code, name=name, is_system_role=True)
        roles[code] = role
    return roles


@pytest.mark.django_db
def test_sams_workflow(seeded_roles):
    # 1. Accounts: create users
    admin_user = create_user(
        email="admin@example.com",
        password="securepassword123",
        first_name="Admin",
        last_name="User",
        role_code="ORG_ADMIN",
    )
    assert admin_user.email == "admin@example.com"
    assert admin_user.role.code == "ORG_ADMIN"
    assert Profile.objects.filter(user=admin_user).exists()

    employee_user = create_user(
        email="emp@example.com",
        password="securepassword123",
        first_name="Emp",
        last_name="Loyee",
        role_code="EMPLOYEE",
    )
    assert employee_user.email == "emp@example.com"
    assert employee_user.role.code == "EMPLOYEE"

    # Update Profile
    profile = update_user_profile(
        user=employee_user,
        phone_number="+1234567890",
        bio="Software Engineer",
        dark_mode=True,
    )
    assert profile.phone_number == "+1234567890"
    assert profile.dark_mode is True

    # Update user info
    employee_user = update_user_info(user=employee_user, first_name="Employee", last_name="One")
    assert employee_user.first_name == "Employee"

    # Assign role
    assign_role(user=employee_user, role_code="ASSET_MANAGER")
    employee_user.refresh_from_db()
    assert employee_user.role.code == "ASSET_MANAGER"

    # 2. Organizations: test singleton bootstrap, settings updates, branch/department CRUD
    from apps.organizations.selectors import get_organization_details
    from apps.organizations.services import (
        update_organization,
        update_branch,
        delete_branch,
        update_department,
        delete_department
    )
    
    # Verify auto-bootstrap
    org = get_organization_details()
    assert org is not None
    assert org.name == "Default Organization"
    
    # Verify update organization details
    org = update_organization(
        organization=org,
        name="Acme Corp",
        email="info@acme.com",
        phone="+1 (555) 123-4567",
        address="123 Main St",
        registration_number="REG123",
        tax_id="TAX456",
        status="active"
    )
    assert org.name == "Acme Corp"
    assert org.email == "info@acme.com"

    # Create Branch
    branch = create_branch(
        organization_id=org.id,
        name="London Campus",
        location="London, UK",
        timezone="Europe/London",
    )
    assert branch.name == "London Campus"
    
    # Update Branch
    branch = update_branch(
        branch=branch,
        name="London Campus HQ",
        location="London, City",
        timezone="Europe/London"
    )
    assert branch.name == "London Campus HQ"

    # Create dummy branch and delete it
    dummy_branch = create_branch(organization_id=org.id, name="Dummy Branch")
    delete_branch(branch=dummy_branch)

    # Create Department
    dept = create_department(
        name="Engineering",
        branch_id=branch.id,
        cost_center_code="ENG-001",
    )
    assert dept.name == "Engineering"
    
    # Update Department
    dept = update_department(
        department=dept,
        name="Engineering Dept",
        branch_id=branch.id,
        cost_center_code="ENG-002"
    )
    assert dept.name == "Engineering Dept"
    assert dept.cost_center_code == "ENG-002"

    # Create dummy department and delete it
    dummy_dept = create_department(name="Dummy Dept", branch_id=branch.id)
    delete_department(department=dummy_dept)


    # 3. Employees: create employee
    emp = create_employee(
        employee_id="EMP0001",
        first_name="Employee",
        last_name="One",
        email="emp@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Senior Engineer",
        joining_date=date.today(),
        user_id=employee_user.id,
    )
    assert emp.employee_id == "EMP0001"
    assert emp.user == employee_user

    # Update employee
    emp = update_employee(
        employee=emp,
        first_name="Employee",
        last_name="Updated",
        email="emp@example.com",
        department_id=dept.id,
        branch_id=branch.id,
        designation="Lead Engineer",
        joining_date=date.today(),
        status="Active",
    )
    assert emp.last_name == "Updated"
    assert emp.designation == "Lead Engineer"

    # 4. Assets: create category and asset
    category = Category.objects.create(
        name="Laptops",
        description="Company issued laptops",
        depreciation_rate_annual=15.00,
        useful_life_years=5,
    )
    
    asset = create_asset(
        category_id=category.id,
        asset_name="MacBook Pro 16",
        brand="Apple",
        model="A2141",
        serial_number="C02X8765JJG",
        purchase_cost=3000.00,
        purchase_date=date.today() - timedelta(days=365), # 1 year ago
        location_id=branch.id,
    )
    assert asset.status == "Available"
    assert float(asset.current_value) == 3000.00

    # Test depreciation logic
    asset = update_asset_depreciation(asset=asset)
    # 3000 purchase price. useful life 5 years, annual depreciation is 3000 / 5 = 600.
    # 1 year has passed, so current value should be around 2400.
    assert float(asset.current_value) < 3000.00
    assert float(asset.current_value) == pytest.approx(2400.00, rel=1e-2)

    # 5. Assignments: assign asset, verify, return asset
    assignment = assign_asset(
        asset_id=str(asset.id),
        employee_id=emp.id,
        assigned_by_user=admin_user,
        assigned_date=date.today(),
        due_date=date.today() + timedelta(days=90),
        remarks="Brand new",
    )
    assert assignment.status == "active"
    asset.refresh_from_db()
    assert asset.status == "Assigned"

    # Check dashboard metrics
    metrics = get_dashboard_metrics()
    assert metrics["total_assets"] == 1
    assert metrics["active_custodies"] == 1
    assert metrics["pending_repairs"] == 0

    # Return asset
    assignment = return_asset(
        assignment=assignment,
        return_date=date.today() + timedelta(days=30),
        remarks="Minor scratch",
    )
    assert assignment.status == "returned"
    asset.refresh_from_db()
    assert asset.status == "Available"

    # 6. Maintenance: raise, verify, resolve
    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Screen flickering",
        priority="Medium"
    )
    assert ticket.status == "Open"
    asset.refresh_from_db()
    assert asset.status == "Maintenance"

    # Check dashboard metrics while in maintenance
    metrics = get_dashboard_metrics()
    assert metrics["pending_repairs"] == 1

    # Resolve maintenance
    ticket = resolve_maintenance_ticket(
        ticket_id=str(ticket.id)
    )
    assert ticket.status == "Resolved"
    asset.refresh_from_db()
    assert asset.status == "Available"


    # 7. Notifications: send, verify, mark read
    notif = send_notification(
        recipient_id=employee_user.id,
        title="Asset Assigned",
        message="A new laptop has been assigned to you.",
        verb="ASSIGNED",
    )
    assert notif.read_status is False
    assert notif.recipient == employee_user

    unread = get_unread_notifications(user=employee_user)
    assert unread.count() == 3
    assert unread.first() == notif

    mark_notification_as_read(notification=notif)
    assert get_unread_notifications(user=employee_user).count() == 2

    # 8. Reports: log report, view exports
    report = log_report_export(
        user=admin_user,
        report_type="ASSET_INVENTORY",
        file_type="csv",
        file_path="/exports/reports/asset_inv_2026.csv",
    )
    assert report.report_type == "ASSET_INVENTORY"

    reports_history = get_report_exports()
    assert reports_history.count() == 1
    assert reports_history.first() == report

    # 9. Audit logs: log action, query logs
    log = log_action(
        user=admin_user,
        action="updated",
        target_model="Asset",
        target_id=str(asset.id),
        changes={"status": ["active", "purchased"]},
    )
    assert log.action == "updated"
    assert log.target_model == "Asset"

    logs = get_audit_logs()
    assert logs.count() == 4
    assert logs.first() == log

    # 10. User deactivation
    deactivate_user(user=employee_user, requesting_user=admin_user)
    employee_user.refresh_from_db()
    assert employee_user.is_active is False

    reactivate_user(user=employee_user)
    employee_user.refresh_from_db()
    assert employee_user.is_active is True
