from django.urls import path
from apps.employees import views

urlpatterns = [
    path('', views.EmployeeListView.as_view(), name='list'),
    path('add/', views.EmployeeCreateView.as_view(), name='create'),
    path('<uuid:pk>/', views.EmployeeDetailView.as_view(), name='detail'),
    path('<uuid:pk>/edit/', views.EmployeeUpdateView.as_view(), name='edit'),
    path('<uuid:pk>/delete/', views.EmployeeDeleteView.as_view(), name='delete'),
]
