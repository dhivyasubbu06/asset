from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.maintenance.models import MaintenanceTicket
from apps.assets.models import Asset

User = get_user_model()


@transaction.atomic
def raise_maintenance_ticket(
    *,
    asset_id: str,
    issue_description: str,
    priority: str = 'Medium',
    technician_id: int = None
) -> MaintenanceTicket:
    """
    Raises a new maintenance ticket for an asset.
    Validates that the asset is not in a disposed, retired, or lost state.
    Shifts the asset status to 'Maintenance'.
    """
    try:
        asset = Asset.objects.get(id=asset_id)
    except Asset.DoesNotExist:
        raise ValidationError("Asset does not exist.")

    if asset.status in ['Disposed', 'Retired', 'Lost']:
        raise ValidationError(f"Cannot raise a maintenance ticket for an asset in '{asset.status}' state.")

    # Assign technician if provided
    technician = None
    if technician_id:
        try:
            technician = User.objects.get(id=technician_id)
        except User.DoesNotExist:
            raise ValidationError("Technician user does not exist.")

    # Shift asset status to Maintenance
    asset.status = 'Maintenance'
    asset.save()

    # Create ticket
    ticket = MaintenanceTicket.objects.create(
        asset=asset,
        issue_description=issue_description,
        priority=priority,
        status='Open',
        technician=technician
    )

    if technician:
        from apps.notifications.services import send_notification
        send_notification(
            recipient_id=technician.id,
            title="Maintenance Ticket Assigned",
            message=f"Ticket #{ticket.ticket_number} (Priority: {priority}) has been assigned to you for asset {asset.asset_name} ({asset.asset_code}).",
            verb="MAINTENANCE"
        )
    return ticket


@transaction.atomic
def update_maintenance_ticket(
    *,
    ticket_id: str,
    issue_description: str = None,
    priority: str = None,
    technician_id: int = None,
    status: str = None
) -> MaintenanceTicket:
    """
    Updates an existing maintenance ticket's details and manages status transitions.
    If the ticket is already 'Closed', reject updates.
    """
    try:
        ticket = MaintenanceTicket.objects.get(id=ticket_id)
    except MaintenanceTicket.DoesNotExist:
        raise ValidationError("Maintenance ticket does not exist.")

    if ticket.status == 'Closed':
        raise ValidationError("Cannot update a closed maintenance ticket.")

    # Update description if provided
    if issue_description is not None:
        ticket.issue_description = issue_description

    # Update priority if provided
    if priority is not None:
        if priority not in dict(MaintenanceTicket.PRIORITY_CHOICES):
            raise ValidationError("Invalid priority choice.")
        ticket.priority = priority

    # Update technician if provided (or None if explicitly cleared)
    if technician_id is not None:
        try:
            ticket.technician = User.objects.get(id=technician_id)
        except User.DoesNotExist:
            raise ValidationError("Technician user does not exist.")

    # Handle status changes
    if status is not None:
        if status not in dict(MaintenanceTicket.STATUS_CHOICES):
            raise ValidationError("Invalid status choice.")

        if status == 'Resolved':
            ticket = resolve_maintenance_ticket(ticket_id=str(ticket.id))
        elif status == 'Closed':
            ticket = close_maintenance_ticket(ticket_id=str(ticket.id))
        else:
            ticket.status = status
            ticket.save()
    else:
        ticket.save()

    # If technician was updated, send notification
    if technician_id is not None and ticket.technician:
        from apps.notifications.services import send_notification
        send_notification(
            recipient_id=ticket.technician.id,
            title="Maintenance Ticket Updated",
            message=f"Ticket #{ticket.ticket_number} has been updated/assigned to you. Status: {ticket.status}.",
            verb="MAINTENANCE"
        )

    return ticket


@transaction.atomic
def resolve_maintenance_ticket(*, ticket_id: str) -> MaintenanceTicket:
    """
    Resolves a maintenance ticket, records resolved time, and reverts asset status.
    """
    try:
        ticket = MaintenanceTicket.objects.get(id=ticket_id)
    except MaintenanceTicket.DoesNotExist:
        raise ValidationError("Maintenance ticket does not exist.")

    ticket.status = 'Resolved'
    ticket.resolved_at = timezone.now()
    ticket.save()

    # Revert asset status if no other active (Open/In Progress) tickets remain
    revert_asset_status_if_clean(ticket.asset)

    # Notify technician
    from apps.notifications.services import send_notification
    if ticket.technician:
        send_notification(
            recipient_id=ticket.technician.id,
            title="Maintenance Ticket Resolved",
            message=f"Ticket #{ticket.ticket_number} for {ticket.asset.asset_name} has been resolved.",
            verb="MAINTENANCE"
        )

    # Notify custodian if asset has an active assignment
    active_assignment = ticket.asset.assignments.filter(status='active').first()
    if active_assignment and active_assignment.employee.user:
        send_notification(
            recipient_id=active_assignment.employee.user.id,
            title="Asset Maintenance Resolved",
            message=f"Maintenance for your assigned asset {ticket.asset.asset_name} ({ticket.asset.asset_code}) has been resolved.",
            verb="MAINTENANCE"
        )

    return ticket


@transaction.atomic
def close_maintenance_ticket(*, ticket_id: str) -> MaintenanceTicket:
    """
    Clves a maintenance ticket. Reverts asset status.
    """
    try:
        ticket = MaintenanceTicket.objects.get(id=ticket_id)
    except MaintenanceTicket.DoesNotExist:
        raise ValidationError("Maintenance ticket does not exist.")

    ticket.status = 'Closed'
    if not ticket.resolved_at:
        ticket.resolved_at = timezone.now()
    ticket.save()

    # Revert asset status if no other active (Open/In Progress) tickets remain
    revert_asset_status_if_clean(ticket.asset)

    # Notify technician
    from apps.notifications.services import send_notification
    if ticket.technician:
        send_notification(
            recipient_id=ticket.technician.id,
            title="Maintenance Ticket Closed",
            message=f"Ticket #{ticket.ticket_number} for {ticket.asset.asset_name} has been closed.",
            verb="MAINTENANCE"
        )

    return ticket


def revert_asset_status_if_clean(asset: Asset):
    """
    Helper to restore an asset's status to 'Available' if there are no other active
    (Open or In Progress) maintenance tickets for this asset.
    """
    active_tickets = MaintenanceTicket.objects.filter(
        asset=asset,
        status__in=['Open', 'In Progress']
    )
    if any(f.name == 'is_deleted' for f in MaintenanceTicket._meta.get_fields()):
        active_tickets = active_tickets.exclude(is_deleted=True)
    
    if not active_tickets.exists():
        asset.status = 'Available'
        asset.save()

