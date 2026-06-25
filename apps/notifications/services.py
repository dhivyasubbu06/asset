from django.db import transaction
from apps.notifications.models import Notification
from django.contrib.auth import get_user_model

User = get_user_model()


@transaction.atomic
def send_notification(*, recipient_id: int, title: str, message: str, verb: str = "") -> Notification:
    """
    Creates a new notification database record.
    """
    recipient = User.objects.get(id=recipient_id)
    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        verb=verb,
        read_status=False
    )


@transaction.atomic
def mark_notification_as_read(*, notification: Notification) -> Notification:
    """
    Flags notification as read.
    """
    notification.read_status = True
    notification.save()
    return notification
