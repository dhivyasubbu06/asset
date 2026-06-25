from django.urls import path
from apps.maintenance import views

app_name = 'maintenance'

urlpatterns = [
    path('', views.TicketListView.as_view(), name='list'),
    path('raise/', views.TicketCreateView.as_view(), name='raise'),
    path('<uuid:pk>/', views.TicketDetailView.as_view(), name='detail'),
    path('<uuid:pk>/update/', views.TicketUpdateView.as_view(), name='update'),
    path('<uuid:pk>/resolve/', views.TicketResolveView.as_view(), name='resolve'),
    path('<uuid:pk>/close/', views.TicketCloseView.as_view(), name='close'),
]
