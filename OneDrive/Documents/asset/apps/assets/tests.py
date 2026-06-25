import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.db.models import ProtectedError

from apps.accounts.models import Role
from apps.accounts.services import create_user
from apps.organizations.models import Organization, Branch
from apps.organizations.services import create_branch
from apps.assets.models import Category, Asset
from apps.assets.services import (
    create_category, update_category, delete_category,
    create_asset, update_asset, delete_asset
)
from apps.assets.selectors import (
    get_category_list, search_categories, get_category_by_id,
    get_assets_list, search_assets, get_asset_by_id
)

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
def org_and_branch(db):
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Test Org")
    branch = create_branch(organization_id=org.id, name="Test Branch", location="Test Location")
    return org, branch


# ── Category Tests ────────────────────────────────────────────

@pytest.mark.django_db
def test_default_categories_seeded():
    laptop = Category.objects.filter(name="Laptop").first()
    assert laptop is not None
    assert laptop.useful_life_years == 3
    assert float(laptop.depreciation_rate_annual) == 33.33


@pytest.mark.django_db
def test_category_services():
    cat = create_category(
        name="Mobile Phone",
        description="Smartphones",
        depreciation_rate_annual=50.00,
        useful_life_years=2,
    )
    assert cat.id is not None
    assert cat.name == "Mobile Phone"

    updated_cat = update_category(
        category=cat,
        name="Mobile Devices",
        description="Smartphones & Tablets",
        depreciation_rate_annual=40.00,
        useful_life_years=3,
    )
    assert updated_cat.name == "Mobile Devices"
    assert updated_cat.useful_life_years == 3

    delete_category(category=updated_cat)
    assert not Category.objects.filter(name="Mobile Devices").exists()


@pytest.mark.django_db
def test_category_selectors():
    cats = list(get_category_list())
    assert len(cats) >= 9

    laptop = Category.objects.get(name="Laptop")
    assert get_category_by_id(category_id=laptop.id) == laptop

    results = search_categories(query="Laptop")
    assert laptop in results


@pytest.mark.django_db
def test_category_views_crud(admin_client, org_and_branch):
    client, admin_user = admin_client
    _, branch = org_and_branch

    url_list = reverse("assets:category_list")
    response = client.get(url_list)
    assert response.status_code == 200

    url_create = reverse("assets:category_create")
    data = {
        "name": "Tablet",
        "description": "Handheld tablets",
        "depreciation_rate_annual": "33.33",
        "useful_life_years": 3,
    }
    response = client.post(url_create, data=data)
    assert response.status_code == 302
    cat = Category.objects.get(name="Tablet")
    assert cat.useful_life_years == 3

    url_detail = reverse("assets:category_detail", kwargs={"pk": cat.pk})
    response = client.get(url_detail)
    assert response.status_code == 200
    assert "Tablet" in response.content.decode()

    url_edit = reverse("assets:category_edit", kwargs={"pk": cat.pk})
    data["description"] = "Handheld touchscreen devices"
    response = client.post(url_edit, data=data)
    assert response.status_code == 302
    cat.refresh_from_db()
    assert cat.description == "Handheld touchscreen devices"

    url_delete = reverse("assets:category_delete", kwargs={"pk": cat.pk})
    response = client.post(url_delete)
    assert response.status_code == 302
    assert not Category.objects.filter(pk=cat.pk).exists()


@pytest.mark.django_db
def test_category_delete_protection(admin_client, org_and_branch):
    client, admin_user = admin_client
    _, branch = org_and_branch

    cat = create_category(
        name="Protected Cat",
        description="Cannot be deleted",
        depreciation_rate_annual=20.00,
        useful_life_years=5,
    )
    asset = create_asset(
        category_id=cat.id,
        asset_name="Asset 1",
        brand="Apple",
        model="Pro",
        serial_number="SN-PROT-1",
        purchase_cost=1000.0,
        purchase_date="2026-01-01",
        location_id=branch.id,
    )

    with pytest.raises(ProtectedError):
        delete_category(category=cat)

    url_delete = reverse("assets:category_delete", kwargs={"pk": cat.pk})
    response = client.post(url_delete)
    assert response.status_code == 200
    assert "Cannot delete category" in response.content.decode()
    assert Category.objects.filter(pk=cat.pk).exists()


# ── Asset Management Tests ────────────────────────────────────

@pytest.mark.django_db
def test_asset_code_auto_generation(org_and_branch):
    _, branch = org_and_branch
    cat = Category.objects.get(name="Laptop")  # Prefix LAP

    asset1 = create_asset(
        category_id=cat.id,
        asset_name="MacBook Pro",
        brand="Apple",
        model="16 inch",
        serial_number="SN-MAC-1",
        purchase_cost=2500.0,
        purchase_date="2026-01-01",
        location_id=branch.id,
    )
    assert asset1.asset_code == "LAP-0001"

    asset2 = create_asset(
        category_id=cat.id,
        asset_name="ThinkPad T14s",
        brand="Lenovo",
        model="Gen 4",
        serial_number="SN-THINK-2",
        purchase_cost=1500.0,
        purchase_date="2026-01-02",
        location_id=branch.id,
    )
    assert asset2.asset_code == "LAP-0002"


@pytest.mark.django_db
def test_asset_services(org_and_branch):
    _, branch = org_and_branch
    cat = Category.objects.get(name="Monitor")

    # Create
    asset = create_asset(
        category_id=cat.id,
        asset_name="UltraWide Monitor",
        brand="Dell",
        model="U3419W",
        serial_number="SN-DELL-MON",
        vendor="Dell Store",
        purchase_cost=800.0,
        purchase_date="2026-01-01",
        warranty_start="2026-01-01",
        warranty_end="2029-01-01",
        status="Available",
        location_id=branch.id,
    )
    assert asset.id is not None
    assert asset.asset_code == "MON-0001"
    assert asset.current_value == 800.0

    # Update
    updated_asset = update_asset(
        asset=asset,
        category_id=cat.id,
        asset_name="Dell Curved Monitor",
        brand="Dell",
        model="U3419W-Curved",
        serial_number="SN-DELL-MON",
        vendor="Dell Store",
        purchase_cost=750.0,
        purchase_date="2026-01-01",
        warranty_start="2026-01-01",
        warranty_end="2029-01-01",
        status="Assigned",
        location_id=branch.id,
    )
    assert updated_asset.asset_name == "Dell Curved Monitor"
    assert updated_asset.status == "Assigned"

    # Soft Delete
    delete_asset(asset=updated_asset)
    assert not Asset.objects.filter(id=updated_asset.id).exists()
    assert Asset.all_objects.filter(id=updated_asset.id).exists()


@pytest.mark.django_db
def test_asset_selectors_filtering(org_and_branch):
    _, branch = org_and_branch
    cat = Category.objects.get(name="Laptop")

    asset1 = create_asset(
        category_id=cat.id,
        asset_name="Standard Laptop",
        brand="HP",
        model="EliteBook",
        serial_number="SN-HP-1",
        purchase_cost=1200.0,
        purchase_date="2026-01-01",
        status="Available",
        location_id=branch.id,
    )
    asset2 = create_asset(
        category_id=cat.id,
        asset_name="Developer Laptop",
        brand="Apple",
        model="MacBook",
        serial_number="SN-AP-2",
        purchase_cost=2000.0,
        purchase_date="2026-01-02",
        status="Assigned",
        location_id=branch.id,
    )

    # Search query
    assert asset1 in search_assets(query="HP")
    assert asset2 not in search_assets(query="HP")

    # Status filter
    assert asset2 in search_assets(status="Assigned")
    assert asset1 not in search_assets(status="Assigned")

    # Category filter
    assert asset1 in search_assets(category_id=cat.id)


@pytest.mark.django_db
def test_asset_views_crud(admin_client, org_and_branch):
    client, admin_user = admin_client
    _, branch = org_and_branch
    cat = Category.objects.get(name="Printer")

    # List view
    url_list = reverse("assets:list")
    response = client.get(url_list)
    assert response.status_code == 200

    # Create view
    url_create = reverse("assets:create")
    data = {
        "asset_name": "LaserJet Pro",
        "category": cat.id,
        "brand": "HP",
        "model": "M404dn",
        "serial_number": "SN-PRINTER-404",
        "vendor": "Office Depot",
        "purchase_cost": "350.00",
        "purchase_date": "2026-06-24",
        "warranty_start": "2026-06-24",
        "warranty_end": "2027-06-24",
        "status": "Available",
        "location": branch.id,
    }
    response = client.post(url_create, data=data)
    assert response.status_code == 302
    asset = Asset.objects.get(serial_number="SN-PRINTER-404")
    assert asset.asset_code == "PRI-0001"

    # Detail view
    url_detail = reverse("assets:detail", kwargs={"pk": asset.pk})
    response = client.get(url_detail)
    assert response.status_code == 200
    assert "LaserJet Pro" in response.content.decode()

    # Update view
    url_edit = reverse("assets:edit", kwargs={"pk": asset.pk})
    data["model"] = "M404dn-Updated"
    response = client.post(url_edit, data=data)
    assert response.status_code == 302
    asset.refresh_from_db()
    assert asset.model == "M404dn-Updated"

    # Delete view (soft deletion confirmation & action)
    url_delete = reverse("assets:delete", kwargs={"pk": asset.pk})
    response = client.post(url_delete)
    assert response.status_code == 302
    assert not Asset.objects.filter(pk=asset.pk).exists()
    assert Asset.all_objects.filter(pk=asset.pk).exists()
