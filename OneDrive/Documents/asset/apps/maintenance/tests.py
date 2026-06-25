import pytest
from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from apps.assets.models import Category, Asset
from apps.organizations.models import Organization, Branch, Department
from apps.maintenance.models import MaintenanceTicket
from apps.maintenance.services import (
    raise_maintenance_ticket,
    update_maintenance_ticket,
    resolve_maintenance_ticket,
    close_maintenance_ticket
)
from apps.maintenance.selectors import (
    get_all_tickets,
    get_ticket_by_id,
    search_tickets,
    get_active_tickets_for_asset
)

User = get_user_model()


@pytest.fixture
def base_setup(db):
    org = Organization.objects.first()
    if not org:
        org = Organization.objects.create(name="Test Org")
    branch = Branch.objects.create(organization=org, name="London HQ")
    dept = Department.objects.create(branch=branch, name="IT Support")

    category = Category.objects.filter(name="Laptop").first()
    if not category:
        category = Category.objects.create(
            name="Laptop",
            depreciation_rate_annual=10.0,
            useful_life_years=5
        )

    asset = Asset.objects.create(
        asset_name="MacBook Pro",
        category=category,
        brand="Apple",
        model="M1 Max",
        serial_number="XYZ987654",
        purchase_cost=2500.00,
        purchase_date=date.today(),
        location=branch
    )

    admin_user = User.objects.create_superuser(
        email="admin@sams.com",
        password="password123"
    )
    technician = User.objects.create_user(
        email="tech@sams.com",
        password="password123"
    )

    return {
        "asset": asset,
        "admin_user": admin_user,
        "technician": technician,
        "branch": branch,
        "dept": dept,
        "category": category
    }


def test_raise_maintenance_ticket(base_setup):
    asset = base_setup["asset"]
    tech = base_setup["technician"]

    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Keyboard keys not working",
        priority="High",
        technician_id=tech.id
    )

    assert ticket.ticket_number == "TCK-0001"
    assert ticket.status == "Open"
    assert ticket.priority == "High"
    assert ticket.technician == tech
    assert ticket.issue_description == "Keyboard keys not working"

    asset.refresh_from_db()
    assert asset.status == "Maintenance"


def test_cannot_raise_ticket_on_invalid_asset_status(base_setup):
    asset = base_setup["asset"]
    
    # Retire asset
    asset.status = "Retired"
    asset.save()

    with pytest.raises(ValidationError, match="Cannot raise a maintenance ticket for an asset in 'Retired' state."):
        raise_maintenance_ticket(
            asset_id=str(asset.id),
            issue_description="Testing validation rules"
        )


def test_update_maintenance_ticket(base_setup):
    asset = base_setup["asset"]
    tech = base_setup["technician"]

    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Keyboard keys not working",
        priority="High"
    )
    assert ticket.technician is None

    # Update description, priority, and assign technician
    updated = update_maintenance_ticket(
        ticket_id=str(ticket.id),
        issue_description="Keyboard keys not working and trackpad dead",
        priority="Critical",
        technician_id=tech.id,
        status="In Progress"
    )

    assert updated.priority == "Critical"
    assert updated.technician == tech
    assert updated.status == "In Progress"
    assert updated.issue_description == "Keyboard keys not working and trackpad dead"


def test_cannot_update_closed_ticket(base_setup):
    asset = base_setup["asset"]
    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Battery swelling"
    )

    # Close ticket
    close_maintenance_ticket(ticket_id=str(ticket.id))

    with pytest.raises(ValidationError, match="Cannot update a closed maintenance ticket."):
        update_maintenance_ticket(
            ticket_id=str(ticket.id),
            priority="Critical"
        )


def test_resolve_maintenance_ticket(base_setup):
    asset = base_setup["asset"]
    ticket = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Battery replacement"
    )

    asset.refresh_from_db()
    assert asset.status == "Maintenance"


    # Resolve ticket
    resolved = resolve_maintenance_ticket(ticket_id=str(ticket.id))
    assert resolved.status == "Resolved"
    assert resolved.resolved_at is not None

    asset.refresh_from_db()
    assert asset.status == "Available"


def test_multiple_active_tickets_on_same_asset(base_setup):
    asset = base_setup["asset"]
    
    # Raise ticket 1
    t1 = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Display replacement"
    )

    # Raise ticket 2
    t2 = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Speaker static sound"
    )

    asset.refresh_from_db()
    assert asset.status == "Maintenance"

    # Resolve ticket 1
    resolve_maintenance_ticket(ticket_id=str(t1.id))
    
    # Asset status must STILL be Maintenance because t2 is still Open
    asset.refresh_from_db()
    assert asset.status == "Maintenance"

    # Close ticket 2
    close_maintenance_ticket(ticket_id=str(t2.id))

    # Now that all active tickets are cleared, status must revert to Available
    asset.refresh_from_db()
    assert asset.status == "Available"


def test_selectors_and_search(base_setup):
    asset = base_setup["asset"]
    tech = base_setup["technician"]

    t1 = raise_maintenance_ticket(
        asset_id=str(asset.id),
        issue_description="Flickering screen",
        priority="Medium",
        technician_id=tech.id
    )

    assert get_ticket_by_id(str(t1.id)) == t1
    assert get_active_tickets_for_asset(str(asset.id)).count() == 1

    # Filter/Select tickets
    all_t = get_all_tickets(priority="Medium")
    assert t1 in all_t

    # Search tickets
    results = search_tickets("Flickering")
    assert t1 in results

    results_code = search_tickets(asset.asset_code)
    assert t1 in results_code


def test_views(client, base_setup):
    asset = base_setup["asset"]
    admin = base_setup["admin_user"]
    tech = base_setup["technician"]

    # Log in
    client.force_login(admin)

    # List view
    response = client.get(reverse("maintenance:list"))
    assert response.status_code == 200

    # Raise Ticket View (POST)
    response = client.post(reverse("maintenance:raise"), {
        "asset": str(asset.id),
        "issue_description": "Clean and re-paste thermal compound",
        "priority": "Low",
        "technician": str(tech.id)
    })
    assert response.status_code == 302  # redirects to detail page

    # Verify ticket created
    ticket = MaintenanceTicket.objects.get(issue_description="Clean and re-paste thermal compound")
    assert ticket.priority == "Low"
    assert ticket.ticket_number == "TCK-0001"

    # Detail view
    response = client.get(reverse("maintenance:detail", kwargs={"pk": ticket.id}))
    assert response.status_code == 200

    # Update Ticket View (POST)
    response = client.post(reverse("maintenance:update", kwargs={"pk": ticket.id}), {
        "issue_description": "Clean and re-paste thermal compound, fans replaced",
        "priority": "Medium",
        "technician": str(tech.id),
        "status": "In Progress"
    })
    assert response.status_code == 302
    ticket.refresh_from_db()
    assert ticket.status == "In Progress"
    assert ticket.priority == "Medium"

    # Resolve Ticket View (POST)
    response = client.post(reverse("maintenance:resolve", kwargs={"pk": ticket.id}))
    assert response.status_code == 302
    ticket.refresh_from_db()
    assert ticket.status == "Resolved"
    assert ticket.resolved_at is not None

    # Close Ticket View (POST)
    response = client.post(reverse("maintenance:close", kwargs={"pk": ticket.id}))
    assert response.status_code == 302
    ticket.refresh_from_db()
    assert ticket.status == "Closed"
