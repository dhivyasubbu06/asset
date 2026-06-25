from django.urls import path
from apps.passports import views

app_name = 'passports'

urlpatterns = [
    path('', views.PassportRegistryView.as_view(), name='registry'),
    path('<uuid:pk>/', views.PassportDetailView.as_view(), name='passport'),
    path('<uuid:pk>/vendor/', views.UpdateVendorInfoView.as_view(), name='update_vendor'),
    path('<uuid:pk>/document/', views.UploadDocumentView.as_view(), name='upload_document'),
    path('<uuid:pk>/document/<uuid:doc_id>/delete/', views.DeleteDocumentView.as_view(), name='delete_document'),
]
