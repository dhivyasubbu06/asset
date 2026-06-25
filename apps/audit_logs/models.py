from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel


class AuditLog(TimeStampedModel):
    """
    Chronological logging for data modifications (write operations).
    """
    ACTION_CHOICES = (
        ('created', 'Created'),
        ('updated', 'Updated'),
        ('deleted', 'Deleted'),
        ('login', 'Login'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    target_model = models.CharField(max_length=150)
    target_id = models.CharField(max_length=100, blank=True)
    changes = models.JSONField(default=dict)

    def __str__(self):
        return f"{self.target_model} #{self.target_id} {self.action} by {self.user.email if self.user else 'System'}"
