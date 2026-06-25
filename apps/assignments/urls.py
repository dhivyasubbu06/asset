from django.urls import path
from apps.assignments import views

app_name = 'assignments'

urlpatterns = [
    path('', views.AssignmentListView.as_view(), name='list'),
    path('assign/', views.AssignmentCreateView.as_view(), name='assign'),
    path('<uuid:pk>/', views.AssignmentDetailView.as_view(), name='detail'),
    path('<uuid:pk>/return/', views.AssignmentReturnView.as_view(), name='return'),
]

