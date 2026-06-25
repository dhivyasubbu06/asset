from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel, UUIDModel
from apps.assets.models import Asset
from apps.employees.models import Employee
from datetime import date


class Assignment(UUIDModel, TimeStampedModel):
    """
    Tracks asset custody, assignments, and returns with UUID keys and audit trails.
    """
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('returned', 'Returned'),
        ('overdue', 'Overdue'),
    )

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name='assignments')
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='assignments')
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='issued_assignments'
    )
    assigned_date = models.DateField(default=date.today, db_index=True)
    due_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True, db_index=True)
    remarks = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', db_index=True)

    class Meta:
        ordering = ['-assigned_date']

    def __str__(self):
        return f"{self.asset.asset_name} assigned to {self.employee.first_name} {self.employee.last_name}"

