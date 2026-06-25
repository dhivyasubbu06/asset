from django.db.models import Q, QuerySet
from apps.assets.models import Asset, Category


def get_assets_list() -> QuerySet[Asset]:
    """
    Returns all non-deleted registered assets with prefetched location and category details.
    """
    return Asset.objects.select_related('category', 'location').all().order_by('-purchase_date')


def get_assets_by_status(*, status: str) -> QuerySet[Asset]:
    """
    Retrieves assets filtering by status.
    """
    return Asset.objects.filter(status=status).select_related('category', 'location')


def search_assets(
    *,
    query: str = "",
    status: str = "",
    category_id: str = "",
    location_id: str = ""
) -> QuerySet[Asset]:
    """
    Query-optimized search and filter selector for Assets.
    Efficiently searches across code, name, serial number, brand, model, and vendor.
    """
    qs = get_assets_list()

    if query:
        qs = qs.filter(
            Q(asset_code__icontains=query) |
            Q(asset_name__icontains=query) |
            Q(serial_number__icontains=query) |
            Q(brand__icontains=query) |
            Q(model__icontains=query) |
            Q(vendor__icontains=query)
        )

    if status:
        qs = qs.filter(status=status)

    if category_id:
        qs = qs.filter(category_id=category_id)

    if location_id:
        qs = qs.filter(location_id=location_id)

    return qs


def get_asset_by_id(*, asset_id: str) -> Asset:
    """
    Retrieves a single non-deleted Asset by its UUID.
    """
    return Asset.objects.select_related('category', 'location').get(id=asset_id)


def get_category_list() -> QuerySet[Category]:
    """
    Returns all asset categories ordered by name.
    """
    return Category.objects.all().order_by('name')


def search_categories(*, query: str = "") -> QuerySet[Category]:
    """
    Filters categories by case-insensitive name or description matching.
    """
    qs = get_category_list()
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return qs


def get_category_by_id(*, category_id: int) -> Category:
    """
    Retrieves a single Category by its database ID.
    """
    return Category.objects.get(id=category_id)
