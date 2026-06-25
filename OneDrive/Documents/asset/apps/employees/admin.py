from django.contrib import admin
from apps.employees.models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """
    Admin configuration for the Employee model.

    Features:
    ─────────────────────────────────────────────────────────
    • list_display    – shows key columns in the changelist.
    • list_filter     – sidebar filters for status, employment_type, department, branch.
    • search_fields   – uses icontains on first_name, last_name, email, employee_id.
    • raw_id_fields   – prevents loading every employee into a <select> for manager FK.
    • list_per_page   – paginated at 25 rows for fast loads.
    """
    list_display   = (
        'employee_id', 'full_name_display', 'email', 'designation',
        'department', 'branch', 'employment_type', 'status',
    )
    list_filter    = ('status', 'employment_type', 'department', 'branch')
    search_fields  = ('first_name', 'last_name', 'email', 'employee_id', 'designation')
    raw_id_fields  = ('manager', 'user')
    list_per_page  = 25
    ordering       = ('first_name', 'last_name')
    readonly_fields = ('id', 'created_at', 'updated_at')

    fieldsets = (
        ('Identity', {
            'fields': ('id', 'employee_id', 'first_name', 'last_name', 'email', 'phone', 'profile_photo')
        }),
        ('Organisation', {
            'fields': ('department', 'branch', 'manager', 'user')
        }),
        ('Position', {
            'fields': ('designation', 'employment_type', 'joining_date', 'status')
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    @admin.display(description='Full Name')
    def full_name_display(self, obj):
        return obj.full_name
