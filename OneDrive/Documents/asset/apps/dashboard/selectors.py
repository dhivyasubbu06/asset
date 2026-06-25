import datetime
from django.utils import timezone
from django.db.models import Sum, Count
from apps.assets.models import Asset
from apps.assignments.models import Assignment
from apps.maintenance.models import MaintenanceTicket
from apps.assets.asset_health_service import get_fleet_health_summary
from apps.assets.idle_asset_service import get_idle_assets_report


def get_dashboard_metrics() -> dict:
    """
    Aggregates overall summary statistics across feature layers, including fleet health.
    """
    today = timezone.now().date()
    thirty_days_later = today + datetime.timedelta(days=30)

    # Fetch basic counts
    total_assets = Asset.objects.exclude(status='Disposed').count()
    assigned_assets = Asset.objects.filter(status='Assigned').count()
    available_assets = Asset.objects.filter(status='Available').count()
    maintenance_assets = Asset.objects.filter(status='Maintenance').count()

    # Valuation
    total_valuation = Asset.objects.exclude(status='Disposed').aggregate(total=Sum('current_value'))['total'] or 0.00
    active_custodies = Assignment.objects.filter(status='active').count()
    pending_repairs = MaintenanceTicket.objects.filter(status__in=['Open', 'In Progress']).count()

    # Fetch Fleet Health metrics
    fleet_health = get_fleet_health_summary()
    critical_assets = Asset.objects.exclude(status='Disposed').filter(health_score__lt=40).count()

    # Fetch Idle Assets report
    idle_report = get_idle_assets_report()
    idle_assets = idle_report['counts']['idle'] + idle_report['counts']['unused']

    # Warranty expiring count
    warranty_expiring_assets = Asset.objects.filter(
        warranty_end__gte=today,
        warranty_end__lte=thirty_days_later
    ).count()

    # Charts: Asset Distribution (by category)
    category_counts = Asset.objects.exclude(status='Disposed').values('category__name').annotate(count=Count('id'))
    asset_distribution = {item['category__name']: item['count'] for item in category_counts if item['category__name']}

    # Charts: Department Usage (assigned assets)
    dept_counts = Assignment.objects.filter(status='active').values('employee__department__name').annotate(
        count=Count('asset__id'),
        value=Sum('asset__current_value')
    )
    department_usage = {
        item['employee__department__name'] or 'General / Operations': {
            'count': item['count'],
            'value': float(item['value'] or 0.0)
        } for item in dept_counts
    }

    # Charts: Status distribution
    status_counts = Asset.objects.values('status').annotate(count=Count('id'))
    chart_data = {item['status']: item['count'] for item in status_counts}

    return {
        'total_assets': total_assets,
        'assigned_assets': assigned_assets,
        'available_assets': available_assets,
        'maintenance_assets': maintenance_assets,
        'idle_assets': idle_assets,
        'critical_assets': critical_assets,
        'warranty_expiring_assets': warranty_expiring_assets,
        'total_valuation': float(total_valuation),
        'active_custodies': active_custodies,
        'pending_repairs': pending_repairs,
        'chart_data': chart_data,
        'fleet_health': fleet_health,
        'idle_report': idle_report,
        'asset_distribution': asset_distribution,
        'department_usage': department_usage,
    }



