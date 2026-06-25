from django.db import transaction
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from apps.assets.models import Asset
from apps.passports.models import AssetVendorInfo, AssetDocument

User = get_user_model()


@transaction.atomic
def create_or_update_vendor_info(
    *,
    asset: Asset,
    vendor_name: str,
    contact_name: str = "",
    contact_email: str = "",
    contact_phone: str = "",
    support_website: str = "",
    support_sla: str = "",
    notes: str = ""
) -> AssetVendorInfo:
    """
    Creates or updates the extended vendor support and SLA information for an asset.
    """
    if not vendor_name:
        raise ValidationError("Vendor name is required.")

    vendor_info, created = AssetVendorInfo.objects.update_or_create(
        asset=asset,
        defaults={
            'vendor_name': vendor_name,
            'contact_name': contact_name,
            'contact_email': contact_email,
            'contact_phone': contact_phone,
            'support_website': support_website,
            'support_sla': support_sla,
            'notes': notes,
        }
    )
    return vendor_info


@transaction.atomic
def upload_asset_document(
    *,
    asset: Asset,
    name: str,
    document_type: str,
    file,
    uploaded_by: User,
    description: str = ""
) -> AssetDocument:
    """
    Validates and saves a new document attachment associated with an asset.
    """
    if not name:
        raise ValidationError("Document name is required.")
    if not file:
        raise ValidationError("File upload is required.")

    # Validate document type choice
    valid_types = [t[0] for t in AssetDocument.DOCUMENT_TYPE_CHOICES]
    if document_type not in valid_types:
        raise ValidationError(f"Invalid document type. Allowed types are: {', '.join(valid_types)}.")

    document = AssetDocument.objects.create(
        asset=asset,
        name=name,
        document_type=document_type,
        file=file,
        uploaded_by=uploaded_by,
        description=description
    )
    return document


@transaction.atomic
def delete_asset_document(*, document_id: str) -> bool:
    """
    Deletes an asset document record and removes its physical file from disk.
    """
    try:
        doc = AssetDocument.objects.get(id=document_id)
        # Delete file from storage
        if doc.file:
            doc.file.delete(save=False)
        doc.delete()
        return True
    except AssetDocument.DoesNotExist:
        return False
