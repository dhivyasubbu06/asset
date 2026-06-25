from django.contrib import admin
from apps.passports.models import AssetVendorInfo, AssetDocument


@admin.register(AssetVendorInfo)
class AssetVendorInfoAdmin(admin.ModelAdmin):
    list_display = ('asset', 'vendor_name', 'contact_name', 'contact_email', 'support_sla')
    search_fields = ('asset__asset_code', 'asset__asset_name', 'vendor_name', 'contact_name')
    raw_id_fields = ('asset',)


@admin.register(AssetDocument)
class AssetDocumentAdmin(admin.ModelAdmin):
    list_display = ('name', 'asset', 'document_type', 'uploaded_by', 'uploaded_at')
    list_filter = ('document_type', 'uploaded_at')
    search_fields = ('name', 'asset__asset_code', 'asset__asset_name', 'description')
    raw_id_fields = ('asset', 'uploaded_by')
