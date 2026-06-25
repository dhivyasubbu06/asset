from django.db import models
from django.utils import timezone
from apps.core.models import TimeStampedModel, UUIDModel, SoftDeleteModel
from apps.organizations.models import Branch


class Category(TimeStampedModel):
    """
    Asset categories defining base financial parameters.
    """
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    depreciation_rate_annual = models.DecimalField(
        max_digits=5, decimal_places=2, help_text="Annual depreciation rate in percentage (e.g. 15.50)"
    )
    useful_life_years = models.PositiveIntegerField(help_text="Standard useful lifespan of asset class in years")

    def __str__(self):
        return self.name


class Asset(UUIDModel, TimeStampedModel, SoftDeleteModel):
    """
    Asset registration properties with UUID primary key, audit trails, and soft-delete capabilities.
    """
    STATUS_CHOICES = (
        ('Available', 'Available'),
        ('Assigned', 'Assigned'),
        ('Maintenance', 'Maintenance'),
        ('Lost', 'Lost'),
        ('Retired', 'Retired'),
        ('Disposed', 'Disposed'),
    )

    asset_code = models.CharField(max_length=50, unique=True, db_index=True)
    asset_name = models.CharField(max_length=255, db_index=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='assets')
    brand = models.CharField(max_length=100, db_index=True)
    model = models.CharField(max_length=100, db_index=True)
    serial_number = models.CharField(max_length=100, unique=True, db_index=True)
    vendor = models.CharField(max_length=150, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2)
    current_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    purchase_date = models.DateField()
    warranty_start = models.DateField(null=True, blank=True)
    warranty_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Available', db_index=True)
    location = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name='assets', db_index=True)
    disposal_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    disposal_reason = models.TextField(blank=True)

    # Health Cache Fields
    health_score = models.IntegerField(default=100, db_index=True)
    health_status = models.CharField(max_length=30, default='Excellent', db_index=True)
    last_health_calculated = models.DateTimeField(null=True, blank=True)


    class Meta:
        ordering = ['-purchase_date']
        verbose_name = 'Asset'
        verbose_name_plural = 'Assets'

    def save(self, *args, **kwargs):
        if not self.asset_code:
            # Prefix from category (first 3 chars capitalized)
            prefix = self.category.name[:3].upper()
            # Fetch the latest asset code sequence for this prefix
            last_asset = Asset.all_objects.filter(
                asset_code__startswith=f"{prefix}-"
            ).order_by('-asset_code').first()

            if last_asset and last_asset.asset_code:
                try:
                    last_num = int(last_asset.asset_code.split('-')[-1])
                    next_num = last_num + 1
                except ValueError:
                    next_num = 1
            else:
                next_num = 1
            self.asset_code = f"{prefix}-{next_num:04d}"

        if self.current_value is None:
            self.current_value = self.purchase_cost

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.asset_name} ({self.asset_code})"


class AssetHealthHistory(UUIDModel, TimeStampedModel):
    """
    Historical health score snapshots for trend analysis.
    """
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name='health_histories')
    score = models.IntegerField()
    status = models.CharField(max_length=30)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-recorded_at']
        verbose_name = 'Asset Health History'
        verbose_name_plural = 'Asset Health Histories'

    def __str__(self):
        return f"{self.asset.asset_code} - {self.score} on {self.recorded_at.date()}"

