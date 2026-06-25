from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from apps.assets.models import Asset
from apps.maintenance.models import MaintenanceTicket
from apps.assets.asset_health_service import calculate_asset_health


@receiver(post_save, sender=Asset)
def asset_post_save(sender, instance, created, **kwargs):
    """
    Triggers health recalculation when relevant asset fields are updated.
    To avoid recursion, we only calculate on creation or if fields affecting health changed.
    But since calculate_asset_health uses queryset.update(), it won't fire post_save recursively anyway!
    So we can safely run it on every save.
    """
    calculate_asset_health(instance, save=True)


@receiver(post_save, sender=MaintenanceTicket)
def ticket_post_save(sender, instance, **kwargs):
    """
    Triggers health recalculation of the associated asset when a ticket is created or updated.
    """
    if instance.asset:
        calculate_asset_health(instance.asset, save=True)


@receiver(post_delete, sender=MaintenanceTicket)
def ticket_post_delete(sender, instance, **kwargs):
    """
    Triggers health recalculation of the associated asset when a ticket is deleted.
    """
    if instance.asset:
        calculate_asset_health(instance.asset, save=True)
