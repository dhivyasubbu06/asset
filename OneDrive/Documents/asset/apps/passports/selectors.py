import datetime
from django.utils import timezone
from django.db.models import Q
from apps.assets.models import Asset
from apps.assignments.models import Assignment
from apps.transfers.models import AssetTransfer
from apps.maintenance.models import MaintenanceTicket
from apps.passports.models import AssetVendorInfo, AssetDocument


from apps.assets.asset_health_service import calculate_asset_health


def calculate_health_score(asset: Asset) -> dict:
    """
    Delegates to the central SAMS Asset Health Score Engine for single source of truth calculations.
    """
    res = calculate_asset_health(asset, save=False)
    return {
        'score': res['score'],
        'rating': res['status'],
        'color_class': res['color_class'],
        'factors': res['factors']
    }



def calculate_utilization(asset: Asset) -> dict:
    """
    Calculates asset utilization status and percentage rate.
    """
    if asset.status in ['Retired', 'Disposed', 'Lost']:
        return {
            'rate': 0,
            'status': 'Inactive',
            'badge_class': 'bg-secondary-subtle text-secondary'
        }
    
    if asset.status == 'Maintenance':
        return {
            'rate': 0,
            'status': 'Maintenance Downtime',
            'badge_class': 'bg-warning-subtle text-warning'
        }

    today = timezone.now().date()
    age_days = (today - asset.purchase_date).days
    total_active_days = max(1, age_days)

    # Calculate total days checked out / assigned
    assignments = Assignment.objects.filter(asset=asset)
    assigned_days = 0

    for asm in assignments:
        start_date = asm.assigned_date
        end_date = asm.return_date if asm.return_date else today
        
        # Clip to purchase date just in case
        if start_date < asset.purchase_date:
            start_date = asset.purchase_date
            
        duration = (end_date - start_date).days
        assigned_days += max(0, duration)

    # Bound assigned_days to total_active_days
    assigned_days = min(assigned_days, total_active_days)
    rate = round((assigned_days / total_active_days) * 100)

    if rate > 85:
        status = 'Highly Utilized'
        badge_class = 'bg-danger-subtle text-danger'
    elif rate >= 30:
        status = 'Optimal'
        badge_class = 'bg-success-subtle text-success'
    elif asset.status == 'Available' and total_active_days < 30:
        status = 'New / Ready'
        badge_class = 'bg-primary-subtle text-primary'
    else:
        status = 'Underutilized'
        badge_class = 'bg-warning-subtle text-warning'

    return {
        'rate': rate,
        'status': status,
        'badge_class': badge_class
    }


def get_asset_passport_data(asset_id: str) -> dict:
    """
    Compiles all passport information, metrics, history, and timeline events for an asset.
    """
    asset = Asset.objects.select_related('category', 'location').get(id=asset_id)
    
    # Vendor info
    vendor_info = AssetVendorInfo.objects.filter(asset=asset).first()

    # Owner details (active assignment)
    current_assignment = Assignment.objects.filter(
        asset=asset, 
        status__in=['active', 'overdue']
    ).select_related('employee', 'employee__department', 'employee__branch').first()
    
    current_owner = current_assignment.employee if current_assignment else None

    # History Lists
    assignments = Assignment.objects.filter(asset=asset).select_related('employee', 'assigned_by').order_by('-assigned_date')
    transfers = AssetTransfer.objects.filter(asset=asset).select_related('from_employee', 'to_employee', 'transferred_by').order_by('-transfer_date')
    maintenance_tickets = MaintenanceTicket.objects.filter(asset=asset).select_related('technician').order_by('-created_at')
    documents = AssetDocument.objects.filter(asset=asset).select_related('uploaded_by').order_by('-uploaded_at')

    # Metrics
    health = calculate_health_score(asset)
    utilization = calculate_utilization(asset)

    # Timeline Compilation
    timeline = []
    
    # Helper to convert date to timezone-aware datetime at midnight
    def make_aware_dt(d):
        return timezone.make_aware(datetime.datetime.combine(d, datetime.time.min))

    # Event 1: Purchase / Registration
    timeline.append({
        'date': make_aware_dt(asset.purchase_date),
        'title': 'Asset Purchased & Registered',
        'description': f"Asset registered under '{asset.location.name}' with value ${asset.purchase_cost:,.2f}.",
        'actor': 'System',
        'icon': 'bi-cart-fill',
        'badge': 'bg-success-subtle text-success'
    })

    # Event 2: Assignments
    for asm in assignments:
        # Issue
        timeline.append({
            'date': make_aware_dt(asm.assigned_date),
            'title': 'Asset Checked Out',
            'description': f"Assigned to {asm.employee.full_name} ({asm.employee.employee_id}). Due: {asm.due_date if asm.due_date else 'No Due Date'}.",
            'actor': asm.assigned_by.full_name if asm.assigned_by else 'SAMS Administrator',
            'icon': 'bi-person-check-fill',
            'badge': 'bg-primary-subtle text-primary'
        })
        # Return
        if asm.return_date:
            timeline.append({
                'date': make_aware_dt(asm.return_date),
                'title': 'Asset Checked In',
                'description': f"Returned from {asm.employee.full_name}. Remarks: {asm.remarks if asm.remarks else 'None'}",
                'actor': 'System',
                'icon': 'bi-person-x-fill',
                'badge': 'bg-secondary-subtle text-secondary'
            })

    # Event 3: Transfers
    for trf in transfers:
        timeline.append({
            'date': make_aware_dt(trf.transfer_date),
            'title': 'Custody Transferred',
            'description': f"Direct custody transfer from {trf.from_employee.full_name} to {trf.to_employee.full_name}.",
            'actor': trf.transferred_by.full_name if trf.transferred_by else 'SAMS Administrator',
            'icon': 'bi-arrow-left-right',
            'badge': 'bg-info-subtle text-info'
        })

    # Event 4: Maintenance Tickets
    for tkt in maintenance_tickets:
        # Raised
        timeline.append({
            'date': tkt.created_at,
            'title': f"Maintenance Ticket Raised ({tkt.ticket_number})",
            'description': f"Reported issue: \"{tkt.issue_description}\". Priority set to {tkt.priority}.",
            'actor': 'System',
            'icon': 'bi-wrench-adjustable',
            'badge': 'bg-warning-subtle text-warning'
        })
        # Resolved
        if tkt.resolved_at:
            timeline.append({
                'date': tkt.resolved_at,
                'title': f"Maintenance Ticket Resolved ({tkt.ticket_number})",
                'description': f"Resolved by technician: {tkt.technician.full_name if tkt.technician else 'Unassigned'}.",
                'actor': 'Technician',
                'icon': 'bi-patch-check-fill',
                'badge': 'bg-success-subtle text-success'
            })

    # Event 5: Documents
    for doc in documents:
        timeline.append({
            'date': doc.uploaded_at,
            'title': f"Document Added: {doc.name}",
            'description': f"Attachment type: {doc.document_type}. Description: {doc.description if doc.description else 'No description'}.",
            'actor': doc.uploaded_by.full_name if doc.uploaded_by else 'Uploader',
            'icon': 'bi-file-earmark-arrow-up-fill',
            'badge': 'bg-dark-subtle text-dark'
        })

    # Sort chronological timeline descending
    timeline.sort(key=lambda x: x['date'], reverse=True)

    # Financial details
    useful_life_years = asset.category.useful_life_years if asset.category else 5
    age_days = (timezone.now().date() - asset.purchase_date).days
    remaining_days = max(0, (useful_life_years * 365.25) - age_days)
    remaining_years = round(remaining_days / 365.25, 1)

    return {
        'asset': asset,
        'vendor_info': vendor_info,
        'current_assignment': current_assignment,
        'current_owner': current_owner,
        'assignments': assignments,
        'transfers': transfers,
        'maintenance_tickets': maintenance_tickets,
        'documents': documents,
        'health': health,
        'utilization': utilization,
        'timeline': timeline,
        'remaining_years': remaining_years
    }


def get_all_passports_for_registry(*, search="", category="", branch="", health_status="", utilization_status=""):
    """
    Returns list of assets with computed health and utilization ratings.
    Allows registry search and filtering.
    """
    qs = Asset.objects.select_related('category', 'location').filter(is_deleted=False)

    if search:
        qs = qs.filter(
            Q(asset_name__icontains=search) |
            Q(asset_code__icontains=search) |
            Q(brand__icontains=search) |
            Q(model__icontains=search) |
            Q(serial_number__icontains=search)
        )

    if category:
        qs = qs.filter(category_id=category)

    if branch:
        qs = qs.filter(location_id=branch)

    # Compute ratings and filter in memory
    results = []
    for asset in qs:
        health = calculate_health_score(asset)
        utilization = calculate_utilization(asset)

        # Filtering checks
        if health_status and health['rating'].lower() != health_status.lower():
            continue
        if utilization_status and utilization['status'].lower() != utilization_status.lower():
            continue

        results.append({
            'asset': asset,
            'health_score': health['score'],
            'health_rating': health['rating'],
            'health_color': health['color_class'],
            'utilization_rate': utilization['rate'],
            'utilization_status': utilization['status'],
            'utilization_badge': utilization['badge_class']
        })

    return results
