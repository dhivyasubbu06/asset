from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Core applications
    path('', RedirectView.as_view(pattern_name='dashboard:dashboard', permanent=False), name='home'),
    path('accounts/', include(('apps.accounts.urls', 'accounts'), namespace='accounts')),
    path('org/', include(('apps.organizations.urls', 'organizations'), namespace='organizations')),
    path('employees/', include(('apps.employees.urls', 'employees'), namespace='employees')),
    path('assets/', include(('apps.assets.urls', 'assets'), namespace='assets')),
    path('assignments/', include(('apps.assignments.urls', 'assignments'), namespace='assignments')),
    path('transfers/', include(('apps.transfers.urls', 'transfers'), namespace='transfers')),
    path('maintenance/', include(('apps.maintenance.urls', 'maintenance'), namespace='maintenance')),
    path('dashboard/', include(('apps.dashboard.urls', 'dashboard'), namespace='dashboard')),
    path('reports/', include(('apps.reports.urls', 'reports'), namespace='reports')),
    path('notifications/', include(('apps.notifications.urls', 'notifications'), namespace='notifications')),
    path('audit-logs/', include(('apps.audit_logs.urls', 'audit_logs'), namespace='audit_logs')),
    path('passports/', include(('apps.passports.urls', 'passports'), namespace='passports')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

