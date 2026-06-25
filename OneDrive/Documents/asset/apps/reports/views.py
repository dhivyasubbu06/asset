"""
SAMS Reporting Module — Views
Provides the reporting hub and individual report pages with filter + export support.
"""
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views import View
from django.utils import timezone

from apps.assets.models import Asset, Category
from apps.organizations.models import Branch
from apps.reports.selectors import (
    get_asset_inventory_data,
    get_assignment_report_data,
    get_maintenance_report_data,
    get_warranty_report_data,
    get_health_score_report_data,
    get_idle_report_data,
    get_report_exports,
)
from apps.reports import services as export_svc


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_format(request) -> str:
    """Returns 'pdf', 'excel', or '' (html view)."""
    return request.GET.get('format', '').lower()


# ─────────────────────────────────────────────────────────────────────────────
# Reports Hub
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def reports_hub_view(request):
    """Landing page with report cards and export history."""
    exports = get_report_exports()[:10]
    return render(request, 'reports/hub.html', {'recent_exports': exports})


# ─────────────────────────────────────────────────────────────────────────────
# 1. Asset Inventory Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class AssetInventoryReportView(View):
    template_name = 'reports/asset_inventory.html'

    def get(self, request):
        status      = request.GET.get('status', '')
        category_id = request.GET.get('category', '')
        location_id = request.GET.get('location', '')

        qs = get_asset_inventory_data(status, category_id, location_id)
        fmt = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_asset_inventory_pdf(qs)
        if fmt == 'excel':
            return export_svc.export_asset_inventory_excel(qs)

        return render(request, self.template_name, {
            'assets': qs,
            'categories': Category.objects.all().order_by('name'),
            'locations': Branch.objects.all().order_by('name'),
            'filters': {'status': status, 'category': category_id, 'location': location_id},
            'total': qs.count(),
            'report_title': 'Asset Inventory Report',
        })


# ─────────────────────────────────────────────────────────────────────────────
# 2. Assignment Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class AssignmentReportView(View):
    template_name = 'reports/assignment.html'

    def get(self, request):
        status    = request.GET.get('status', '')
        date_from = request.GET.get('date_from', '')
        date_to   = request.GET.get('date_to', '')

        qs  = get_assignment_report_data(status, date_from, date_to)
        fmt = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_assignment_pdf(qs)
        if fmt == 'excel':
            return export_svc.export_assignment_excel(qs)

        return render(request, self.template_name, {
            'assignments': qs,
            'filters': {'status': status, 'date_from': date_from, 'date_to': date_to},
            'total': qs.count(),
            'report_title': 'Asset Assignment Report',
        })


# ─────────────────────────────────────────────────────────────────────────────
# 3. Maintenance Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class MaintenanceReportView(View):
    template_name = 'reports/maintenance.html'

    def get(self, request):
        status    = request.GET.get('status', '')
        priority  = request.GET.get('priority', '')
        date_from = request.GET.get('date_from', '')
        date_to   = request.GET.get('date_to', '')

        qs  = get_maintenance_report_data(status, priority, date_from, date_to)
        fmt = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_maintenance_pdf(qs)
        if fmt == 'excel':
            return export_svc.export_maintenance_excel(qs)

        return render(request, self.template_name, {
            'tickets': qs,
            'filters': {
                'status': status, 'priority': priority,
                'date_from': date_from, 'date_to': date_to,
            },
            'total': qs.count(),
            'report_title': 'Maintenance Report',
        })


# ─────────────────────────────────────────────────────────────────────────────
# 4. Warranty Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class WarrantyReportView(View):
    template_name = 'reports/warranty.html'

    def get(self, request):
        filter_type = request.GET.get('filter_type', 'all')
        today       = timezone.now().date()

        qs  = get_warranty_report_data(filter_type)
        fmt = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_warranty_pdf(qs)
        if fmt == 'excel':
            return export_svc.export_warranty_excel(qs)

        # Annotate days_remaining in Python (avoid DB function quirks)
        assets_with_days = []
        for a in qs:
            remaining = (a.warranty_end - today).days if a.warranty_end else None
            assets_with_days.append({'asset': a, 'days_remaining': remaining})

        return render(request, self.template_name, {
            'assets_with_days': assets_with_days,
            'filters': {'filter_type': filter_type},
            'total': qs.count(),
            'report_title': 'Warranty Tracking Report',
            'today': today,
        })


# ─────────────────────────────────────────────────────────────────────────────
# 5. Health Score Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class HealthScoreReportView(View):
    template_name = 'reports/health_score.html'

    def get(self, request):
        status_filter = request.GET.get('health_status', '')
        try:
            min_score = int(request.GET.get('min_score', 0))
            max_score = int(request.GET.get('max_score', 100))
        except (ValueError, TypeError):
            min_score, max_score = 0, 100

        qs  = get_health_score_report_data(status_filter, min_score, max_score)
        fmt = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_health_pdf(qs)
        if fmt == 'excel':
            return export_svc.export_health_excel(qs)

        return render(request, self.template_name, {
            'assets': qs,
            'filters': {
                'health_status': status_filter,
                'min_score': min_score,
                'max_score': max_score,
            },
            'total': qs.count(),
            'report_title': 'Asset Health Score Report',
            'health_statuses': ['Excellent', 'Good', 'Fair', 'Poor', 'Critical'],
        })


# ─────────────────────────────────────────────────────────────────────────────
# 6. Idle Asset Report
# ─────────────────────────────────────────────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class IdleAssetReportView(View):
    template_name = 'reports/idle_asset.html'

    def get(self, request):
        tier_filter = request.GET.get('tier', '')
        data = get_idle_report_data(tier_filter)
        fmt  = _get_format(request)

        if fmt == 'pdf':
            return export_svc.export_idle_pdf(data)
        if fmt == 'excel':
            return export_svc.export_idle_excel(data)

        total_savings = sum(d['estimated_savings'] for d in data)
        return render(request, self.template_name, {
            'idle_data': data,
            'filters': {'tier': tier_filter},
            'total': len(data),
            'total_savings': total_savings,
            'report_title': 'Idle Asset Detection Report',
            'tier_choices': ['Active', 'Low Usage', 'Idle', 'Unused'],
        })
