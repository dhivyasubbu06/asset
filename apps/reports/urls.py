from django.urls import path
from apps.reports import views

app_name = 'reports'

urlpatterns = [
    # Reports hub
    path('', views.reports_hub_view, name='hub'),

    # Individual report pages (HTML + ?format=pdf|excel)
    path('asset-inventory/', views.AssetInventoryReportView.as_view(), name='asset_inventory'),
    path('assignments/',     views.AssignmentReportView.as_view(),     name='assignments'),
    path('maintenance/',     views.MaintenanceReportView.as_view(),    name='maintenance'),
    path('warranty/',        views.WarrantyReportView.as_view(),       name='warranty'),
    path('health-score/',    views.HealthScoreReportView.as_view(),    name='health_score'),
    path('idle-assets/',     views.IdleAssetReportView.as_view(),      name='idle_assets'),
]
