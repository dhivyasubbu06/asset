from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel


class ReportExport(TimeStampedModel):
    """
    Logs and keeps track of generated/exported documents.
    """
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reports')
    report_type = models.CharField(max_length=100) # e.g. "ASSET_INVENTORY", "MAINTENANCE_LOG"
    file_type = models.CharField(max_length=10, choices=(('csv', 'CSV'), ('pdf', 'PDF')))
    file_path = models.CharField(max_length=500, blank=True)

    def __str__(self):
        return f"{self.report_type} ({self.file_type}) by {self.generated_by.email} on {self.created_at}"
