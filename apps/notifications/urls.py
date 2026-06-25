from django.urls import path
from apps.notifications import views

urlpatterns = [
    path('', views.notifications_list_view, name='list'),
]
