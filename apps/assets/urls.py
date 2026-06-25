from django.urls import path
from apps.assets import views

app_name = 'assets'

urlpatterns = [
    # Assets URL mappings
    path('', views.AssetListView.as_view(), name='list'),
    path('add/', views.AssetCreateView.as_view(), name='create'),
    path('<uuid:pk>/', views.AssetDetailView.as_view(), name='detail'),
    path('<uuid:pk>/edit/', views.AssetUpdateView.as_view(), name='edit'),
    path('<uuid:pk>/delete/', views.AssetDeleteView.as_view(), name='delete'),

    # Category URL mappings
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category_create'),
    path('categories/<int:pk>/', views.CategoryDetailView.as_view(), name='category_detail'),
    path('categories/<int:pk>/edit/', views.CategoryUpdateView.as_view(), name='category_edit'),
    path('categories/<int:pk>/delete/', views.CategoryDeleteView.as_view(), name='category_delete'),
]
