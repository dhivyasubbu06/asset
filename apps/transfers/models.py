from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel, UUIDModel
from apps.assets.models import Asset
from apps.employees.models import Employee
from apps.assignments.models import Assignment


class AssetTransfer(UUIDModel, TimeStampedModel):
    """
    Records the transfer of an asset's custody from one employee to another.

    Architecture Decisions:
    ─────────────────────────────────────────────────────────────
    1. UUIDModel        - Non-guessable primary keys for URLs.
    2. TimeStampedModel - Auto-tracked created_at / updated_at.
    3. from_assignment  - Links to the closed (returned) assignment record.
    4. to_assignment    - Links to the newly created assignment record.
    5. transferred_by   - Audit: which system user authorised the transfer.
    6. db_index=True    - On transfer_date for chronological queries.
    """

    # ── Core Transfer Data ───────────────────────────────────
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name='transfers',
        help_text="The asset being transferred."
    )
    from_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name='outgoing_transfers',
        help_text="Employee relinquishing custody."
    )
    to_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name='incoming_transfers',
        help_text="Employee receiving custody."
    )
    transfer_date = models.DateField(db_index=True)
    remarks = models.TextField(blank=True)

    # ── Audit Trail ──────────────────────────────────────────
    transferred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='authorised_transfers',
        help_text="System user who authorised this transfer."
    )

    # ── Assignment Linkage ───────────────────────────────────
    from_assignment = models.ForeignKey(
        Assignment,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='transfer_out',
        help_text="The assignment record that was closed by this transfer."
    )
    to_assignment = models.ForeignKey(
        Assignment,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='transfer_in',
        help_text="The new assignment record created by this transfer."
    )

    # ── Meta ─────────────────────────────────────────────────
    class Meta:
        ordering = ['-transfer_date', '-created_at']
        verbose_name = 'Asset Transfer'
        verbose_name_plural = 'Asset Transfers'
        indexes = [
            models.Index(fields=['asset', '-transfer_date'], name='idx_transfer_asset_date'),
        ]

    def __str__(self):
        return (
            f"{self.asset.asset_name}: "
            f"{self.from_employee.full_name} → {self.to_employee.full_name} "
            f"({self.transfer_date})"
        )
