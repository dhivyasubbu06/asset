from django.urls import path
from apps.transfers.views import (
    TransferListView,
    TransferDetailView,
    TransferCreateView,
    AssetCustodianAPIView,
)

app_name = 'transfers'

urlpatterns = [
    path('', TransferListView.as_view(), name='list'),
    path('initiate/', TransferCreateView.as_view(), name='initiate'),
    path('<uuid:pk>/', TransferDetailView.as_view(), name='detail'),
    path(
        'api/asset-custodian/<uuid:asset_id>/',
        AssetCustodianAPIView.as_view(),
        name='api_custodian'
    ),
]
