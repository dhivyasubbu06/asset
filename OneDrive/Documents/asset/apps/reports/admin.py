"""
SAMS Reporting Module — Admin
"""
from django.contrib import admin
from apps.reports.models import ReportExport


@admin.register(ReportExport)
class ReportExportAdmin(admin.ModelAdmin):
    list_display  = ('report_type', 'file_type', 'generated_by', 'created_at')
    list_filter   = ('report_type', 'file_type')
    search_fields = ('report_type', 'generated_by__email')
    readonly_fields = ('created_at', 'updated_at')
    ordering      = ('-created_at',)
