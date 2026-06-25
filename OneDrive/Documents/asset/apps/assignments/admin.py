from django.contrib import admin
from apps.assignments.models import Assignment


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = (
        'asset',
        'employee',
        'assigned_date',
        'due_date',
        'return_date',
        'status',
        'assigned_by'
    )
    list_filter = ('status', 'assigned_date', 'return_date')
    search_fields = (
        'asset__asset_name',
        'asset__asset_code',
        'employee__first_name',
        'employee__last_name',
        'employee__employee_id'
    )
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-assigned_date',)
