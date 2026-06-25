from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel, UUIDModel
from apps.assets.models import Asset


class MaintenanceTicket(UUIDModel, TimeStampedModel):
    """
    Asset maintenance and repairs ticketing record.
    """
    PRIORITY_CHOICES = (
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
        ('Critical', 'Critical'),
    )

    STATUS_CHOICES = (
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    )

    ticket_number = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text="Unique sequential ticket number e.g. TCK-0001"
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name='maintenance_tickets'
    )
    issue_description = models.TextField()
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default='Medium',
        db_index=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Open',
        db_index=True
    )
    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='assigned_maintenance_tickets'
    )
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Maintenance Ticket'
        verbose_name_plural = 'Maintenance Tickets'

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            # Generate sequential ticket number like TCK-0001
            # Retrieve latest ticket by chronological ordering
            last_ticket = MaintenanceTicket.objects.all().order_by('-created_at').first()
            if last_ticket and last_ticket.ticket_number:
                try:
                    last_num = int(last_ticket.ticket_number.split('-')[-1])
                    next_num = last_num + 1
                except (ValueError, IndexError):
                    next_num = 1
            else:
                next_num = 1
            self.ticket_number = f"TCK-{next_num:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket_number} - {self.asset.asset_name} ({self.status})"
