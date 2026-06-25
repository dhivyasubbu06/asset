"""
SAMS Reporting Module — Selectors
Provides optimized querysets and aggregated data for all 6 report types.
"""
from django.db.models import (
    QuerySet, Q, Count, Sum, Avg, F, Value, CharField, Case, When
)
from django.utils import timezone

from apps.assets.models import Asset
from apps.assignments.models import Assignment
from apps.maintenance.models import MaintenanceTicket
from apps.assets.idle_asset_service import calculate_asset_idle_days, TIER_ACTIVE


# ─────────────────────────────────────────────────────────────────────────────
# 1. Asset Inventory Report
# ─────────────────────────────────────────────────────────────────────────────

def get_asset_inventory_data(
    status: str = '',
    category_id: str = '',
    location_id: str = '',
) -> QuerySet:
    """
    Returns all non-disposed assets with optional filters.
    Optimized with select_related to avoid N+1 queries.
    """
    qs = Asset.objects.exclude(is_deleted=True).select_related('category', 'location')

    if status:
        qs = qs.filter(status=status)
    if category_id:
        qs = qs.filter(category_id=category_id)
    if location_id:
        qs = qs.filter(location_id=location_id)

    return qs.order_by('category__name', 'asset_code')


# ─────────────────────────────────────────────────────────────────────────────
# 2. Assignment Report
# ─────────────────────────────────────────────────────────────────────────────

def get_assignment_report_data(
    status: str = '',
    date_from: str = '',
    date_to: str = '',
) -> QuerySet:
    """
    Returns assignment records with optional status and date range filters.
    """
    qs = Assignment.objects.select_related(
        'asset', 'asset__category', 'employee', 'assigned_by'
    ).order_by('-assigned_date')

    if status:
        qs = qs.filter(status=status)
    if date_from:
        qs = qs.filter(assigned_date__gte=date_from)
    if date_to:
        qs = qs.filter(assigned_date__lte=date_to)

    return qs


# ─────────────────────────────────────────────────────────────────────────────
# 3. Maintenance Report
# ─────────────────────────────────────────────────────────────────────────────

def get_maintenance_report_data(
    status: str = '',
    priority: str = '',
    date_from: str = '',
    date_to: str = '',
) -> QuerySet:
    """
    Returns maintenance ticket data with optional filters.
    """
    qs = MaintenanceTicket.objects.select_related(
        'asset', 'asset__category', 'technician'
    ).order_by('-created_at')

    if status:
        qs = qs.filter(status=status)
    if priority:
        qs = qs.filter(priority=priority)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    return qs


# ─────────────────────────────────────────────────────────────────────────────
# 4. Warranty Report
# ─────────────────────────────────────────────────────────────────────────────

def get_warranty_report_data(filter_type: str = 'all') -> QuerySet:
    """
    Returns assets with warranty information.
    filter_type:
      - 'all'      : All assets with warranty data
      - 'active'   : Warranty still valid (warranty_end >= today)
      - 'expired'  : Warranty expired (warranty_end < today)
      - 'expiring' : Expiring within 30 days
    """
    today = timezone.now().date()
    expiry_threshold = today + timezone.timedelta(days=30)

    qs = Asset.objects.exclude(is_deleted=True).filter(
        warranty_end__isnull=False
    ).select_related('category', 'location').order_by('warranty_end')

    if filter_type == 'active':
        qs = qs.filter(warranty_end__gte=today)
    elif filter_type == 'expired':
        qs = qs.filter(warranty_end__lt=today)
    elif filter_type == 'expiring':
        qs = qs.filter(warranty_end__gte=today, warranty_end__lte=expiry_threshold)

    return qs


# ─────────────────────────────────────────────────────────────────────────────
# 5. Health Score Report
# ─────────────────────────────────────────────────────────────────────────────

def get_health_score_report_data(
    status_filter: str = '',
    min_score: int = 0,
    max_score: int = 100,
) -> QuerySet:
    """
    Returns assets with health score data.
    Relies on the cached health_score field populated by the Health Engine.
    """
    qs = Asset.objects.exclude(is_deleted=True).select_related(
        'category', 'location'
    ).order_by('health_score')

    if status_filter:
        qs = qs.filter(health_status=status_filter)

    qs = qs.filter(health_score__gte=min_score, health_score__lte=max_score)

    return qs


# ─────────────────────────────────────────────────────────────────────────────
# 6. Idle Asset Report
# ─────────────────────────────────────────────────────────────────────────────

def get_idle_report_data(tier_filter: str = '') -> list:
    """
    Returns a list of asset idle analysis dicts.
    Optional tier_filter: 'Active' | 'Low Usage' | 'Idle' | 'Unused'
    """
    from apps.assignments.models import Assignment
    from django.db.models import Prefetch

    assets = Asset.objects.exclude(
        status__in=['Disposed', 'Retired', 'Lost']
    ).select_related('category', 'location').prefetch_related(
        Prefetch(
            'assignments',
            queryset=Assignment.objects.filter(
                status='returned',
                return_date__isnull=False
            ).order_by('-return_date')
        )
    )

    results = []
    for asset in assets:
        data = calculate_asset_idle_days(asset)
        if tier_filter and data['tier'] != tier_filter:
            continue
        results.append({
            'asset': asset,
            **data,
        })

    # Sort by idle_days descending
    results.sort(key=lambda x: x['idle_days'], reverse=True)
    return results


# ─────────────────────────────────────────────────────────────────────────────
# Export History
# ─────────────────────────────────────────────────────────────────────────────

def get_report_exports():
    from apps.reports.models import ReportExport
    return ReportExport.objects.select_related('generated_by').order_by('-created_at')
