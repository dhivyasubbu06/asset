import datetime
from django.utils import timezone
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.contrib.auth import get_user_model
from apps.assets.models import Asset, AssetHealthHistory
from apps.assignments.models import Assignment

User = get_user_model()


def calculate_asset_health(asset: Asset, save: bool = True) -> dict:
    """
    Computes health score and status for a single asset.
    Formula: 100 - (Asset Age * 5) - (Maintenance Count * 5) - (Warranty Expired * 20)
    Clamped to [0, 100].
    """
    today = timezone.now().date()

    # Parse purchase_date if it is passed as a string (common in tests/fixtures)
    purchase_date = asset.purchase_date
    if isinstance(purchase_date, str):
        try:
            purchase_date = datetime.datetime.strptime(purchase_date, "%Y-%m-%d").date()
        except ValueError:
            purchase_date = today

    # 1. Calculate Age
    age_days = (today - purchase_date).days
    age_years = max(0.0, age_days / 365.25)
    age_deduction = round(age_years * 5, 2)

    # 2. Calculate Maintenance Count
    maint_count = asset.maintenance_tickets.count()
    maint_deduction = maint_count * 5

    # 3. Calculate Warranty Expiration
    warranty_expired = False
    warranty_deduction = 0
    warranty_end = asset.warranty_end
    if isinstance(warranty_end, str):
        try:
            warranty_end = datetime.datetime.strptime(warranty_end, "%Y-%m-%d").date()
        except ValueError:
            warranty_end = None

    if warranty_end:
        if warranty_end < today:
            warranty_expired = True
            warranty_deduction = 20


    # Calculate final score
    score = 100 - age_deduction - maint_deduction - warranty_deduction
    score = int(max(0, min(100, round(score))))

    # Determine status & recommendation
    if score >= 80:
        status = 'Excellent'
        color_class = 'success'
        recommendation = "Asset is in optimal condition. Continue routine maintenance."
    elif score >= 60:
        status = 'Good'
        color_class = 'primary'
        recommendation = "Asset is performing well. Monitor for minor wear."
    elif score >= 40:
        status = 'Fair'
        color_class = 'warning'
        recommendation = "Asset shows signs of aging. Schedule a preventive maintenance check."
    elif score >= 20:
        status = 'Poor'
        color_class = 'danger'
        recommendation = "Significant wear or frequent repairs. Plan for replacement or major service."
    else:
        status = 'Critical'
        color_class = 'dark'
        recommendation = "High risk of failure. Immediate inspection or decommission recommended."

    result = {
        'score': score,
        'status': status,
        'color_class': color_class,
        'recommendation': recommendation,
        'factors': [
            {'label': f'Age depreciation ({age_years:.1f} years)', 'impact': -float(age_deduction)},
            {'label': f'Maintenance tickets ({maint_count} ticket(s))', 'impact': -float(maint_deduction)},
            {'label': 'Warranty expired' if warranty_expired else 'Warranty active/none', 'impact': -float(warranty_deduction)}
        ]
    }

    if save:
        # Load previous values to check for transitions
        old_score = asset.health_score
        
        # Update database fields using queryset.update to prevent recursive save signals
        now = timezone.now()
        Asset.objects.filter(id=asset.id).update(
            health_score=score,
            health_status=status,
            last_health_calculated=now
        )
        
        # Update in-memory fields on instance
        asset.health_score = score
        asset.health_status = status
        asset.last_health_calculated = now

        # Record history snapshot if score changed or if no history exists
        history_exists = AssetHealthHistory.objects.filter(asset=asset).exists()
        if not history_exists or old_score != score:
            AssetHealthHistory.objects.create(
                asset=asset,
                score=score,
                status=status,
                recorded_at=now
            )

        # Trigger notification checks
        # Only notify if score crossed a threshold from above (or if this is the first calculation)
        if score < 40:
            trigger_alert = False
            title = ""
            message = ""
            verb = ""

            if score < 20:
                # Critical notification
                if old_score is None or old_score >= 20:
                    trigger_alert = True
                    title = f"CRITICAL: Asset {asset.asset_code} Health Critical"
                    message = f"Asset {asset.asset_name} ({asset.asset_code}) health score dropped to {score} ({status}). Immediate action is recommended. Suggestion: {recommendation}"
                    verb = "HEALTH_CRITICAL"
            else:
                # Warning notification
                if old_score is None or old_score >= 40:
                    trigger_alert = True
                    title = f"WARNING: Asset {asset.asset_code} Health Degraded"
                    message = f"Asset {asset.asset_name} ({asset.asset_code}) health score dropped to {score} ({status}). Suggestion: {recommendation}"
                    verb = "HEALTH_WARNING"

            if trigger_alert:
                send_health_notification(asset, title, message, verb)

    return result


def send_health_notification(asset: Asset, title: str, message: str, verb: str):
    """
    Dispatches notifications to the active custodian and all administrator/manager accounts.
    """
    from apps.notifications.services import send_notification
    
    # Get active custodian
    active_assignment = Assignment.objects.filter(asset=asset, status='active').select_related('employee', 'employee__user').first()
    recipients = []
    
    if active_assignment and active_assignment.employee and active_assignment.employee.user:
        recipients.append(active_assignment.employee.user)
        
    # Get all admins/managers
    admins = User.objects.filter(
        Q(is_superuser=True) | 
        Q(role__code__in=['SUPER_ADMIN', 'ASSET_MANAGER', 'ORG_ADMIN'])
    ).exclude(is_active=False)
    
    for admin in admins:
        if admin not in recipients:
            recipients.append(admin)
            
    # Send notifications asynchronously/in database
    for recipient in recipients:
        try:
            send_notification(
                recipient_id=recipient.id,
                title=title,
                message=message,
                verb=verb
            )
        except Exception:
            pass # Gracefully handle send failures during calculations


def get_fleet_health_summary() -> dict:
    """
    Queries, aggregates, and retrieves active asset fleet health metrics.
    Optimized to run in minimal database hits.
    """
    active_assets = Asset.objects.exclude(status__in=['Retired', 'Disposed'])
    
    # 1. Average Fleet Health
    avg_score = active_assets.aggregate(avg=Avg('health_score'))['avg'] or 100.0
    avg_score = round(float(avg_score), 1)

    # 2. Health Distribution (Excellent, Good, Fair, Poor, Critical)
    distribution = {
        'Excellent': 0,
        'Good': 0,
        'Fair': 0,
        'Poor': 0,
        'Critical': 0
    }
    dist_counts = active_assets.values('health_status').annotate(count=Count('id'))
    for item in dist_counts:
        status = item['health_status']
        if status in distribution:
            distribution[status] = item['count']

    # 3. Top Critical Assets
    critical_assets = active_assets.filter(health_score__lt=40).order_by('health_score')[:5]

    # 4. Trend over the last 30 days
    # Aggregated daily average score of health snapshots
    thirty_days_ago = timezone.now() - datetime.timedelta(days=30)
    
    trend_data = []
    # Fetch snapshots from the last 30 days
    snapshots = AssetHealthHistory.objects.filter(
        recorded_at__gte=thirty_days_ago
    ).extra(select={'day': "DATE(recorded_at)"}).values('day').annotate(avg_score=Avg('score')).order_by('day')
    
    for snapshot in snapshots:
        # Convert date to string format (YYYY-MM-DD)
        day_str = snapshot['day']
        if isinstance(day_str, datetime.date):
            day_str = day_str.strftime('%Y-%m-%d')
        trend_data.append({
            'date': day_str,
            'avg_score': round(float(snapshot['avg_score']), 1)
        })

    return {
        'avg_health': avg_score,
        'health_distribution': distribution,
        'critical_assets': critical_assets,
        'health_trend': trend_data
    }
