import datetime
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.assets.models import Asset
from apps.notifications.services import send_notification

User = get_user_model()

def check_warranty_expirations() -> int:
    """
    Checks for active assets whose warranties expire in exactly 30 days,
    and sends a notification to all superusers/administrators.
    Returns the count of assets flagged.
    """
    today = timezone.now().date()
    target_date = today + datetime.timedelta(days=30)
    
    expiring_assets = Asset.objects.filter(
        warranty_end=target_date,
        is_deleted=False
    ).exclude(status__in=['Disposed', 'Retired', 'Lost'])
    
    if not expiring_assets.exists():
        return 0
        
    admin_users = User.objects.filter(is_superuser=True)
    if not admin_users.exists():
        # Fallback to all users if no superuser exists (for test safety)
        admin_users = User.objects.all()
        
    notification_count = 0
    for asset in expiring_assets:
        for admin in admin_users:
            send_notification(
                recipient_id=admin.id,
                title="Warranty Expiration Alert",
                message=f"The warranty for asset '{asset.asset_name}' ({asset.asset_code}) is expiring on {asset.warranty_end} (30 days remaining).",
                verb="WARRANTY_EXPIRY"
            )
            notification_count += 1
            
    return expiring_assets.count()
