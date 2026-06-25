from django.db.models import QuerySet
from apps.notifications.models import Notification
from django.contrib.auth import get_user_model

User = get_user_model()


def get_unread_notifications(*, user: User) -> QuerySet[Notification]:
    """
    Returns unread notifications for a user.
    """
    return Notification.objects.filter(recipient=user, read_status=False).order_by('-created_at')
