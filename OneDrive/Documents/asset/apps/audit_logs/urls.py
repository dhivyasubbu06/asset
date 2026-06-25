from django.urls import path
from apps.audit_logs import views

urlpatterns = [
    path('', views.audit_logs_list_view, name='list'),
]
