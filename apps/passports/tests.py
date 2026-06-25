import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import date, timedelta

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization
from apps.organizations.services import create_branch, create_department
from apps.assets.models import Category
from apps.assets.services import create_asset
from apps.assignments.services import assign_asset
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceTicket
from apps.passports.models import AssetVendorInfo, AssetDocument
from apps.passports import selectors, services

User = get_user_model()


@pytest.fixture(autouse=True)
def seeded_roles(db):
    Role.objects.get_or_create(code="SUPER_ADMIN", name="Super Admin", is_system_role=True)
    role, _ = Role.objects.get_or_create(code="ORG_ADMIN", name="Organization Admin", is_system_role=True)
    return role


@pytest.fixture
def admin_client(client, seeded_roles):
    admin_user = create_user(
        email="passport_admin@example.com",
        password="securepassword123",
        first_name="Passport",
        last_name="Admin",
        role_code="ORG_ADMIN",
    )
    client.login(email="passport_admin@example.com", password="securepassword123")
    return client, admin_user


@pytest.fixture
def passport_test_data(db):
    """
    Creates base test data for passports:
    org, branch, department, category, asset, employee.
    """
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Passport Test Org")
        
    branch = create_branch(organization_id=org.id, name="Passport Campus", location="Chicago, US")
    dept = create_department(name="Passport Engineering", branch_id=branch.id)

    category, _ = Category.objects.get_or_create(
        name="Laptop",
        defaults={
            "description": "Laptops",
            "depreciation_rate_annual": 20.0,
            "useful_life_years": 5,
        },
    )

    asset = create_asset(
        category_id=category.id,
        asset_name="MacBook Pro 16",
        brand="Apple",
        model="M3 Max",
        serial_number="SN-MAC-PASSPORT-01",
        purchase_cost=3500.00,
        purchase_date=date.today() - timedelta(days=365),  # 1 year old
        location_id=branch.id,
    )

    employee = Employee.objects.create(
        employee_id="PAS-EMP-A",
        first_name="John",
        last_name="Doe",
        email="john.doe@example.com",
        branch=branch,
        department=dept,
        designation="Engineer",
        joining_date=date.today() - timedelta(days=500),
    )

    return {
        "org": org,
        "branch": branch,
        "dept": dept,
        "category": category,
        "asset": asset,
        "employee": employee,
    }


def test_calculate_health_score(passport_test_data):
    asset = passport_test_data["asset"]
    
    # 1. Base test: 1 year old
    # Deductions: age = 5 points (1 * 5)
    # Score should be 100 - 5 = 95
    health = selectors.calculate_health_score(asset)
    assert health["score"] == 95
    assert health["rating"] == "Excellent"
    
    # 2. Expired Warranty deduction (-20 pts)
    asset.warranty_end = date.today() - timedelta(days=10)
    asset.save()
    health = selectors.calculate_health_score(asset)
    assert health["score"] == 75  # 95 - 20
    
    # 3. Add critical active maintenance ticket (-5 pts in new formula)
    tkt = MaintenanceTicket.objects.create(
        asset=asset,
        issue_description="Screen cracked",
        priority="Critical",
        status="Open"
    )
    health = selectors.calculate_health_score(asset)
    assert health["score"] == 70  # 75 - 5
    assert health["rating"] == "Good"

    # 4. Resolve the ticket (resolving doesn't change total tickets count, so it remains -5)
    tkt.status = "Resolved"
    tkt.resolved_at = timezone.now()
    tkt.save()
    health = selectors.calculate_health_score(asset)
    assert health["score"] == 70



def test_calculate_utilization(passport_test_data):
    asset = passport_test_data["asset"]
    employee = passport_test_data["employee"]
    
    # Asset is new, age = 365 days.
    # If unassigned, total assigned days = 0, utilization rate = 0% (Underutilized)
    util = selectors.calculate_utilization(asset)
    assert util["rate"] == 0
    assert util["status"] == "Underutilized"

    # Assign asset to employee for 150 days
    # Let's create an admin user to issue
    admin_user = create_user(
        email="test_issuer@example.com",
        password="securepassword123",
        first_name="Issuer",
        last_name="User",
        role_code="SUPER_ADMIN"
    )
    
    asm = assign_asset(
        asset_id=asset.id,
        employee_id=employee.id,
        assigned_by_user=admin_user,
        assigned_date=date.today() - timedelta(days=200),
        due_date=date.today() + timedelta(days=30),
    )
    # Currently active, meaning checked out for 200 days.
    # Rate: 200 / 365.25 * 100 = ~55%
    util = selectors.calculate_utilization(asset)
    assert util["rate"] >= 50
    assert util["status"] == "Optimal"


def test_vendor_services(passport_test_data):
    asset = passport_test_data["asset"]
    
    # Create vendor info
    vendor = services.create_or_update_vendor_info(
        asset=asset,
        vendor_name="Apple Enterprise Support",
        contact_name="Tim Apple",
        contact_email="tim@apple.com",
        contact_phone="+1-800-MY-APPLE",
        support_website="https://apple.com/business",
        support_sla="Next Business Day Replacement",
        notes="Premium agreement #998877"
    )
    
    assert AssetVendorInfo.objects.filter(asset=asset).count() == 1
    assert vendor.vendor_name == "Apple Enterprise Support"
    assert vendor.support_sla == "Next Business Day Replacement"

    # Update vendor info
    services.create_or_update_vendor_info(
        asset=asset,
        vendor_name="Apple Enterprise Support V2",
    )
    vendor.refresh_from_db()
    assert vendor.vendor_name == "Apple Enterprise Support V2"
    assert vendor.contact_name == ""  # Defaults updated it


def test_document_services(passport_test_data):
    asset = passport_test_data["asset"]
    admin_user = create_user(
        email="uploader@example.com",
        password="securepassword123",
        first_name="Uploader",
        last_name="User",
        role_code="SUPER_ADMIN"
    )
    
    # Mock file upload
    test_file = SimpleUploadedFile("invoice.pdf", b"invoice content", content_type="application/pdf")
    
    doc = services.upload_asset_document(
        asset=asset,
        name="Purchase Invoice",
        document_type="Invoice",
        file=test_file,
        uploaded_by=admin_user,
        description="Invoice from Apple Reseller"
    )
    
    assert AssetDocument.objects.filter(asset=asset).count() == 1
    assert doc.name == "Purchase Invoice"
    assert doc.document_type == "Invoice"
    assert doc.file.name.endswith(".pdf")
    
    # Delete document
    success = services.delete_asset_document(document_id=doc.id)
    assert success is True
    assert AssetDocument.objects.filter(id=doc.id).count() == 0


def test_passport_detail_view(admin_client, passport_test_data):
    client, admin_user = admin_client
    asset = passport_test_data["asset"]
    
    url = reverse("passports:passport", kwargs={"pk": asset.id})
    response = client.get(url)
    
    assert response.status_code == 200
    assert "asset" in response.context
    assert response.context["health"]["score"] == 95

    assert "timeline" in response.context


def test_passport_registry_view(admin_client, passport_test_data):
    client, admin_user = admin_client
    
    url = reverse("passports:registry")
    response = client.get(url)
    
    assert response.status_code == 200
    assert "passports" in response.context
    assert len(response.context["passports"]) == 1


def test_update_vendor_info_endpoint(admin_client, passport_test_data):
    client, admin_user = admin_client
    asset = passport_test_data["asset"]
    
    url = reverse("passports:update_vendor", kwargs={"pk": asset.id})
    payload = {
        "vendor_name": "Dell Support",
        "contact_name": "John Dell",
        "contact_email": "john@dell.com",
        "contact_phone": "+1-800-DELL",
        "support_website": "https://dell.com",
        "support_sla": "24/7 Support",
        "notes": "Premium",
    }
    
    response = client.post(url, data=payload)
    assert response.status_code == 302  # Redirect
    
    vendor_info = AssetVendorInfo.objects.get(asset=asset)
    assert vendor_info.vendor_name == "Dell Support"
    assert vendor_info.contact_email == "john@dell.com"


def test_upload_document_endpoint(admin_client, passport_test_data):
    client, admin_user = admin_client
    asset = passport_test_data["asset"]
    
    url = reverse("passports:upload_document", kwargs={"pk": asset.id})
    test_file = SimpleUploadedFile("specs.txt", b"specifications", content_type="text/plain")
    
    payload = {
        "name": "Asset Specs",
        "document_type": "Manual",
        "file": test_file,
        "description": "Text document",
    }
    
    response = client.post(url, data=payload)
    assert response.status_code == 302
    
    docs = AssetDocument.objects.filter(asset=asset)
    assert docs.count() == 1
    assert docs.first().name == "Asset Specs"
    assert docs.first().document_type == "Manual"
