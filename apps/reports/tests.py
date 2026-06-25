"""
SAMS Reporting Module — Test Suite
Tests cover all 6 selectors, export services (bytes returned), and view HTTP status codes.
"""
import datetime
import pytest
from django.test import Client
from django.utils import timezone
from django.contrib.auth import get_user_model

from apps.accounts.models import Role
from apps.organizations.models import Organization, Branch, Department
from apps.employees.models import Employee
from apps.assets.models import Category, Asset
from apps.assignments.models import Assignment
from apps.maintenance.models import MaintenanceTicket

from apps.reports.selectors import (
    get_asset_inventory_data,
    get_assignment_report_data,
    get_maintenance_report_data,
    get_warranty_report_data,
    get_health_score_report_data,
    get_idle_report_data,
)
from apps.reports import services as export_svc

User = get_user_model()


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def org():
    return Organization.objects.create(name='Reports Test Org', email='org@test.com')


@pytest.fixture
def branch(org):
    return Branch.objects.create(organization=org, name='HQ Branch', location='123 Main St')


@pytest.fixture
def department(org, branch):
    return Department.objects.create(branch=branch, name='IT Dept')


@pytest.fixture
def category():
    return Category.objects.create(
        name='Laptop RT',
        depreciation_rate_annual=20,
        useful_life_years=5
    )


@pytest.fixture
def asset(category, branch):
    return Asset.objects.create(
        asset_name='Test Laptop RT',
        category=category,
        brand='Dell',
        model='Latitude',
        serial_number='SN-RT-001',
        purchase_cost=50000,
        purchase_date=timezone.now().date() - datetime.timedelta(days=365),
        location=branch,
        warranty_start=timezone.now().date() - datetime.timedelta(days=365),
        warranty_end=timezone.now().date() + datetime.timedelta(days=60),
        health_score=85,
        health_status='Good',
    )


@pytest.fixture
def asset_expired_warranty(category, branch):
    return Asset.objects.create(
        asset_name='Old Laptop RT',
        category=category,
        brand='HP',
        model='ProBook',
        serial_number='SN-RT-002',
        purchase_cost=30000,
        purchase_date=timezone.now().date() - datetime.timedelta(days=900),
        location=branch,
        warranty_start=timezone.now().date() - datetime.timedelta(days=900),
        warranty_end=timezone.now().date() - datetime.timedelta(days=200),
        health_score=25,
        health_status='Poor',
    )


@pytest.fixture
def user():
    return User.objects.create_user(
        email='reporter@test.com', password='testpass123',
        first_name='Report', last_name='User'
    )


@pytest.fixture
def employee(branch, department, user):
    return Employee.objects.create(
        first_name='John', last_name='Tester',
        email='john.tester@company.com',
        employee_id='EMP-RT-001',
        designation='Analyst',
        branch=branch,
        department=department,
        joining_date=timezone.now().date(),
    )


@pytest.fixture
def assignment(asset, employee, user):
    return Assignment.objects.create(
        asset=asset,
        employee=employee,
        assigned_by=user,
        assigned_date=timezone.now().date() - datetime.timedelta(days=10),
        status='active',
    )


@pytest.fixture
def ticket(asset, user):
    return MaintenanceTicket.objects.create(
        asset=asset,
        issue_description='Screen flickering',
        priority='High',
        status='Open',
        technician=user,
    )


@pytest.fixture
def auth_client(user):
    c = Client()
    c.login(email='reporter@test.com', password='testpass123')
    return c


# ──────────────────────────────────────────────────────────────────────────────
# 1. Selector Tests
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_asset_inventory_selector(asset, asset_expired_warranty):
    """Selector returns all non-deleted assets."""
    qs = get_asset_inventory_data()
    assert qs.count() >= 2


@pytest.mark.django_db
def test_asset_inventory_selector_status_filter(asset):
    """Selector correctly filters by status."""
    asset.status = 'Available'
    asset.save(update_fields=['status'])
    qs = get_asset_inventory_data(status='Available')
    assert all(a.status == 'Available' for a in qs)


@pytest.mark.django_db
def test_assignment_selector(assignment):
    """Selector returns assignment records."""
    qs = get_assignment_report_data()
    assert qs.count() >= 1


@pytest.mark.django_db
def test_assignment_selector_status_filter(assignment):
    """Selector correctly filters assignments by status."""
    qs = get_assignment_report_data(status='active')
    assert all(a.status == 'active' for a in qs)


@pytest.mark.django_db
def test_maintenance_selector(ticket):
    """Selector returns maintenance ticket records."""
    qs = get_maintenance_report_data()
    assert qs.count() >= 1


@pytest.mark.django_db
def test_maintenance_selector_priority_filter(ticket):
    """Selector correctly filters by priority."""
    qs = get_maintenance_report_data(priority='High')
    assert all(t.priority == 'High' for t in qs)


@pytest.mark.django_db
def test_warranty_selector_all(asset, asset_expired_warranty):
    """Warranty selector returns all assets with warranty_end set."""
    qs = get_warranty_report_data('all')
    assert qs.count() >= 2


@pytest.mark.django_db
def test_warranty_selector_expired(asset_expired_warranty):
    """Warranty selector filters to expired only."""
    qs = get_warranty_report_data('expired')
    assert all(a.warranty_end < timezone.now().date() for a in qs)


@pytest.mark.django_db
def test_health_score_selector(asset, asset_expired_warranty):
    """Health score selector returns assets and applies score range filter."""
    qs = get_health_score_report_data(max_score=30)
    assert all(a.health_score <= 30 for a in qs)


@pytest.mark.django_db
def test_idle_report_selector(asset):
    """Idle report selector returns list of dicts with required keys."""
    data = get_idle_report_data()
    assert isinstance(data, list)
    if data:
        item = data[0]
        assert 'asset' in item
        assert 'idle_days' in item
        assert 'tier' in item
        assert 'estimated_savings' in item


# ──────────────────────────────────────────────────────────────────────────────
# 2. Export Service Tests
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_asset_inventory_pdf_export(asset):
    """PDF export returns application/pdf response with content."""
    qs = get_asset_inventory_data()
    response = export_svc.export_asset_inventory_pdf(qs)
    assert response.status_code == 200
    assert 'application/pdf' in response['Content-Type']
    assert len(response.content) > 100


@pytest.mark.django_db
def test_asset_inventory_excel_export(asset):
    """Excel export returns xlsx response with content."""
    qs = get_asset_inventory_data()
    response = export_svc.export_asset_inventory_excel(qs)
    assert response.status_code == 200
    assert 'spreadsheetml' in response['Content-Type']
    assert len(response.content) > 100


@pytest.mark.django_db
def test_maintenance_pdf_export(ticket):
    """Maintenance PDF export returns valid response."""
    qs = get_maintenance_report_data()
    response = export_svc.export_maintenance_pdf(qs)
    assert response.status_code == 200
    assert 'application/pdf' in response['Content-Type']


@pytest.mark.django_db
def test_warranty_excel_export(asset, asset_expired_warranty):
    """Warranty Excel export returns valid response."""
    qs = get_warranty_report_data('all')
    response = export_svc.export_warranty_excel(qs)
    assert response.status_code == 200
    assert 'spreadsheetml' in response['Content-Type']


@pytest.mark.django_db
def test_health_pdf_export(asset):
    """Health score PDF export returns valid response."""
    qs = get_health_score_report_data()
    response = export_svc.export_health_pdf(qs)
    assert response.status_code == 200
    assert 'application/pdf' in response['Content-Type']


@pytest.mark.django_db
def test_idle_pdf_export(asset):
    """Idle asset PDF export returns valid response."""
    data = get_idle_report_data()
    response = export_svc.export_idle_pdf(data)
    assert response.status_code == 200
    assert 'application/pdf' in response['Content-Type']


@pytest.mark.django_db
def test_idle_excel_export(asset):
    """Idle asset Excel export returns valid response."""
    data = get_idle_report_data()
    response = export_svc.export_idle_excel(data)
    assert response.status_code == 200
    assert 'spreadsheetml' in response['Content-Type']


# ──────────────────────────────────────────────────────────────────────────────
# 3. View HTTP Status Tests
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_reports_hub_view(auth_client):
    """Reports hub returns HTTP 200."""
    response = auth_client.get('/reports/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_asset_inventory_report_view(auth_client, asset):
    """Asset inventory report view returns HTTP 200."""
    response = auth_client.get('/reports/asset-inventory/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_assignment_report_view(auth_client, assignment):
    """Assignment report view returns HTTP 200."""
    response = auth_client.get('/reports/assignments/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_maintenance_report_view(auth_client, ticket):
    """Maintenance report view returns HTTP 200."""
    response = auth_client.get('/reports/maintenance/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_warranty_report_view(auth_client, asset):
    """Warranty report view returns HTTP 200."""
    response = auth_client.get('/reports/warranty/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_health_score_report_view(auth_client, asset):
    """Health score report view returns HTTP 200."""
    response = auth_client.get('/reports/health-score/')
    assert response.status_code == 200


@pytest.mark.django_db
def test_idle_asset_report_view(auth_client, asset):
    """Idle asset report view returns HTTP 200."""
    response = auth_client.get('/reports/idle-assets/')
    assert response.status_code == 200
