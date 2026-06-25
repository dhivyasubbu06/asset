from django.db import transaction
from django.core.exceptions import ValidationError
from apps.assignments.models import Assignment
from apps.assets.models import Asset
from apps.employees.models import Employee
from django.contrib.auth import get_user_model
from datetime import date

User = get_user_model()


@transaction.atomic
def assign_asset(
    *,
    asset_id: str,
    employee_id: str,
    assigned_by_user: User,
    assigned_date: date,
    due_date: date = None,
    remarks: str = ""
) -> Assignment:
    """
    Assigns an asset to an employee and updates the asset's status to 'Assigned'.
    Enforces business rules:
      - Asset must be Available.
      - Asset cannot already have an active assignment.
    """
    asset = Asset.objects.get(id=asset_id)
    employee = Employee.objects.get(id=employee_id)

    # Business Rule: Only available assets can be assigned.
    if asset.status != 'Available':
        raise ValidationError(f"Asset status is '{asset.status}'. Only Available assets can be assigned.")

    # Business Rule: Asset cannot be assigned twice.
    if Assignment.objects.filter(asset=asset, status='active').exists():
        raise ValidationError("This asset is already assigned to an employee and cannot be assigned again.")

    # Update asset status
    asset.status = 'Assigned'
    asset.save()

    assignment = Assignment.objects.create(
        asset=asset,
        employee=employee,
        assigned_by=assigned_by_user,
        assigned_date=assigned_date,
        due_date=due_date,
        remarks=remarks,
        status='active'
    )

    # Log action
    from apps.audit_logs.services import log_action
    log_action(
        user=assigned_by_user,
        action='created',
        target_model='Assignment',
        target_id=str(assignment.id),
        changes={
            'asset_code': asset.asset_code,
            'employee': employee.full_name,
            'assigned_date': str(assigned_date)
        }
    )

    # Send Notification
    if employee.user:
        from apps.notifications.services import send_notification
        send_notification(
            recipient_id=employee.user.id,
            title="Asset Assigned",
            message=f"You have been assigned the asset {asset.asset_name} ({asset.asset_code}).",
            verb="ASSIGNED"
        )

    return assignment


@transaction.atomic
def return_asset(
    *,
    assignment: Assignment,
    return_date: date,
    remarks: str = ""
) -> Assignment:
    """
    Processes asset return. Updates asset status back to 'Available'.
    """
    assignment.return_date = return_date
    if remarks:
        if assignment.remarks:
            assignment.remarks += f"\nReturn Remarks: {remarks}"
        else:
            assignment.remarks = remarks
    assignment.status = 'returned'
    assignment.save()

    # Reset asset status
    asset = assignment.asset
    asset.status = 'Available'
    asset.save()

    # Log action
    from apps.audit_logs.services import log_action
    log_action(
        user=None,
        action='updated',
        target_model='Assignment',
        target_id=str(assignment.id),
        changes={
            'status': 'returned',
            'return_date': str(return_date)
        }
    )

    # Send Notification
    if assignment.employee.user:
        from apps.notifications.services import send_notification
        send_notification(
            recipient_id=assignment.employee.user.id,
            title="Asset Returned",
            message=f"The asset {asset.asset_name} ({asset.asset_code}) has been marked as returned.",
            verb="RETURNED"
        )

    return assignment


