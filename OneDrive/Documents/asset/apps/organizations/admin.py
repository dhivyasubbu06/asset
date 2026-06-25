from django.contrib import admin
from apps.organizations.models import Organization, Branch, Department


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'phone', 'status', 'created_at', 'updated_at')
    list_filter = ('status',)
    search_fields = ('name', 'email', 'phone')
    ordering = ('name',)


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'organization', 'location', 'timezone', 'created_at')
    list_filter = ('organization', 'timezone')
    search_fields = ('name', 'location')
    ordering = ('name',)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'branch', 'parent_department', 'cost_center_code', 'created_at')
    list_filter = ('branch',)
    search_fields = ('name', 'cost_center_code')
    ordering = ('name',)
