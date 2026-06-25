from django.urls import path
from apps.organizations import views

urlpatterns = [
    # Organization Settings
    path('settings/', views.org_settings_view, name='settings'),
    
    # Branches CRUD
    path('branches/', views.branches_view, name='branches'),
    path('branches/add/', views.branch_create_view, name='branch_create'),
    path('branches/<int:pk>/edit/', views.branch_edit_view, name='branch_edit'),
    path('branches/<int:pk>/delete/', views.branch_delete_view, name='branch_delete'),
    
    # Departments CRUD
    path('departments/', views.departments_view, name='departments'),
    path('departments/add/', views.department_create_view, name='department_create'),
    path('departments/<int:pk>/edit/', views.department_edit_view, name='department_edit'),
    path('departments/<int:pk>/delete/', views.department_delete_view, name='department_delete'),
]
