from django.db.models import Q
from apps.transfers.models import AssetTransfer


def get_all_transfers(*, search: str = "", **filters):
    """
    Returns a queryset of all transfers with related objects prefetched.
    Supports keyword filtering (e.g. asset_id=...) and full-text search.
    """
    qs = AssetTransfer.objects.select_related(
        'asset', 'from_employee', 'to_employee',
        'transferred_by', 'from_assignment', 'to_assignment'
    )

    if search:
        qs = qs.filter(
            Q(asset__asset_name__icontains=search) |
            Q(asset__asset_code__icontains=search) |
            Q(from_employee__first_name__icontains=search) |
            Q(from_employee__last_name__icontains=search) |
            Q(from_employee__employee_id__icontains=search) |
            Q(to_employee__first_name__icontains=search) |
            Q(to_employee__last_name__icontains=search) |
            Q(to_employee__employee_id__icontains=search)
        )

    if filters:
        qs = qs.filter(**filters)

    return qs


def get_transfer_by_id(transfer_id: str) -> AssetTransfer:
    """Returns a single transfer by its UUID with all relations prefetched."""
    return AssetTransfer.objects.select_related(
        'asset', 'from_employee', 'to_employee',
        'transferred_by', 'from_assignment', 'to_assignment'
    ).get(id=transfer_id)


def get_asset_transfer_history(asset_id: str):
    """Returns all transfers for a specific asset, newest first."""
    return get_all_transfers(asset_id=asset_id)


def get_employee_transfer_history(employee_id: str):
    """Returns all transfers where employee is either source or destination."""
    return AssetTransfer.objects.select_related(
        'asset', 'from_employee', 'to_employee', 'transferred_by'
    ).filter(
        Q(from_employee_id=employee_id) | Q(to_employee_id=employee_id)
    ).order_by('-transfer_date')


def search_transfers(query: str):
    """Full-text search across transfer records."""
    return get_all_transfers(search=query)
