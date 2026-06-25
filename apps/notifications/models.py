from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel


class Notification(TimeStampedModel):
    """
    Standard schema for tracking system notifications sent to users.
    """
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    verb = models.CharField(max_length=100, blank=True) # e.g. "ASSIGNED", "DUE_ALERT"
    read_status = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.title} for {self.recipient.email}"
