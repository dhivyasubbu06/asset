from django.contrib import admin
from apps.transfers.models import AssetTransfer


@admin.register(AssetTransfer)
class AssetTransferAdmin(admin.ModelAdmin):
    """Admin interface for viewing and managing asset transfer records."""

    list_display = [
        'asset', 'from_employee', 'to_employee',
        'transfer_date', 'transferred_by', 'created_at',
    ]
    list_filter = ['transfer_date']
    search_fields = [
        'asset__asset_name', 'asset__asset_code',
        'from_employee__first_name', 'from_employee__last_name',
        'from_employee__employee_id',
        'to_employee__first_name', 'to_employee__last_name',
        'to_employee__employee_id',
    ]
    readonly_fields = [
        'id', 'from_assignment', 'to_assignment',
        'transferred_by', 'created_at', 'updated_at',
    ]
    list_select_related = [
        'asset', 'from_employee', 'to_employee', 'transferred_by',
    ]
