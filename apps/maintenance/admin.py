from django.contrib import admin
from apps.maintenance.models import MaintenanceTicket


@admin.register(MaintenanceTicket)
class MaintenanceTicketAdmin(admin.ModelAdmin):
    list_display = ['ticket_number', 'asset', 'priority', 'status', 'technician', 'created_at', 'resolved_at']
    list_filter = ['status', 'priority', 'created_at']
    search_fields = ['ticket_number', 'asset__asset_name', 'asset__asset_code', 'issue_description']
    readonly_fields = ['id', 'ticket_number', 'created_at', 'updated_at', 'resolved_at']
    ordering = ['-created_at']
