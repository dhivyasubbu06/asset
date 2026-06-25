from django.db import models
from django.conf import settings
from apps.core.models import UUIDModel, TimeStampedModel
from apps.assets.models import Asset


class AssetVendorInfo(UUIDModel, TimeStampedModel):
    """
    Enriches an Asset with detailed vendor specifications, support channels, and SLA agreements.
    """
    asset = models.OneToOneField(
        Asset,
        on_delete=models.CASCADE,
        related_name='vendor_info',
        help_text="The asset this vendor info is associated with."
    )
    vendor_name = models.CharField(max_length=150, db_index=True)
    contact_name = models.CharField(max_length=150, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=50, blank=True)
    support_website = models.URLField(blank=True)
    support_sla = models.CharField(
        max_length=255, 
        blank=True, 
        help_text="e.g. 24/7 Phone Support, Next Business Day Onsite"
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Asset Vendor Information"
        verbose_name_plural = "Asset Vendor Informations"

    def __str__(self):
        return f"Vendor details for {self.asset.asset_code} ({self.vendor_name})"


class AssetDocument(UUIDModel, TimeStampedModel):
    """
    Tracks and stores uploaded attachments (invoices, manuals, contract, etc.) for a specific asset.
    """
    DOCUMENT_TYPE_CHOICES = (
        ('Invoice', 'Invoice'),
        ('Manual', 'User Manual'),
        ('Warranty', 'Warranty Card'),
        ('Insurance', 'Insurance Policy'),
        ('Contract', 'Vendor Contract'),
        ('Other', 'Other Support Doc'),
    )

    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        related_name='documents',
        help_text="The asset this document is linked to."
    )
    name = models.CharField(max_length=150, db_index=True)
    document_type = models.CharField(
        max_length=50,
        choices=DOCUMENT_TYPE_CHOICES,
        default='Other',
        db_index=True
    )
    file = models.FileField(upload_to='asset_documents/')
    description = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_asset_documents'
    )

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = "Asset Document"
        verbose_name_plural = "Asset Documents"

    def __str__(self):
        return f"{self.name} ({self.document_type}) for {self.asset.asset_code}"
