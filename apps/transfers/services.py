from django.db import transaction
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from datetime import date

from apps.transfers.models import AssetTransfer
from apps.assignments.models import Assignment
from apps.assets.models import Asset
from apps.employees.models import Employee

User = get_user_model()


@transaction.atomic
def transfer_asset(
    *,
    asset_id: str,
    from_employee_id: str,
    to_employee_id: str,
    transferred_by_user: User,
    transfer_date: date,
    remarks: str = ""
) -> AssetTransfer:
    """
    Transfers custody of an asset from one employee to another.

    Atomic workflow:
        1. Validate all business rules.
        2. Close the existing Assignment (mark 'returned').
        3. Create a new Assignment for the receiving employee.
        4. Create an AssetTransfer audit record linking both assignments.

    Business Rules:
        - Asset must currently be 'Assigned'.
        - from_employee must be the active custodian of the asset.
        - from_employee and to_employee must be different.
        - to_employee must have status 'Active'.

    Returns:
        The created AssetTransfer instance.
    """
    asset = Asset.objects.get(id=asset_id)
    from_employee = Employee.objects.get(id=from_employee_id)
    to_employee = Employee.objects.get(id=to_employee_id)

    # ── Business Rule 1: Asset must be Assigned ──────────────
    if asset.status != 'Assigned':
        raise ValidationError(
            f"Asset status is '{asset.status}'. Only assets with status "
            f"'Assigned' can be transferred."
        )

    # ── Business Rule 2: from_employee is active custodian ───
    active_assignment = Assignment.objects.filter(
        asset=asset,
        employee=from_employee,
        status='active'
    ).select_for_update().first()

    if active_assignment is None:
        raise ValidationError(
            f"'{from_employee.full_name}' is not the current custodian of "
            f"'{asset.asset_name}'. Transfer cannot proceed."
        )

    # ── Business Rule 3: Cannot transfer to same employee ────
    if from_employee.id == to_employee.id:
        raise ValidationError(
            "Source and destination employees are the same. "
            "Cannot transfer an asset to its current custodian."
        )

    # ── Business Rule 4: to_employee must be Active ──────────
    if to_employee.status != 'Active':
        raise ValidationError(
            f"'{to_employee.full_name}' has status '{to_employee.status}'. "
            f"Assets can only be transferred to active employees."
        )

    # ── Step 1: Close the existing assignment ────────────────
    active_assignment.status = 'returned'
    active_assignment.return_date = transfer_date
    transfer_remark = f"Transferred to {to_employee.full_name} on {transfer_date}"
    if active_assignment.remarks:
        active_assignment.remarks += f"\n{transfer_remark}"
    else:
        active_assignment.remarks = transfer_remark
    active_assignment.save()

    # ── Step 2: Create new assignment for to_employee ────────
    new_assignment = Assignment.objects.create(
        asset=asset,
        employee=to_employee,
        assigned_by=transferred_by_user,
        assigned_date=transfer_date,
        remarks=f"Received via transfer from {from_employee.full_name}",
        status='active'
    )

    # ── Step 3: Create the transfer audit record ─────────────
    transfer = AssetTransfer.objects.create(
        asset=asset,
        from_employee=from_employee,
        to_employee=to_employee,
        transferred_by=transferred_by_user,
        transfer_date=transfer_date,
        remarks=remarks,
        from_assignment=active_assignment,
        to_assignment=new_assignment,
    )

    # Log action
    from apps.audit_logs.services import log_action
    log_action(
        user=transferred_by_user,
        action='created',
        target_model='AssetTransfer',
        target_id=str(transfer.id),
        changes={
            'asset_code': asset.asset_code,
            'from_employee': from_employee.full_name,
            'to_employee': to_employee.full_name,
            'transfer_date': str(transfer_date)
        }
    )

    # Send Notifications
    from apps.notifications.services import send_notification
    if from_employee.user:
        send_notification(
            recipient_id=from_employee.user.id,
            title="Asset Transferred (Custody Released)",
            message=f"Your custody of asset {asset.asset_name} ({asset.asset_code}) has been transferred to {to_employee.full_name}.",
            verb="TRANSFERRED"
        )
    if to_employee.user:
        send_notification(
            recipient_id=to_employee.user.id,
            title="Asset Transferred (Custody Received)",
            message=f"Custody of asset {asset.asset_name} ({asset.asset_code}) has been transferred to you from {from_employee.full_name}.",
            verb="TRANSFERRED"
        )

    # Note: asset.status stays 'Assigned' — custody simply moved.
    return transfer
