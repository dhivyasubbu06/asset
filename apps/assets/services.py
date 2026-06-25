from django.db import transaction
from apps.assets.models import Asset, Category
from apps.organizations.models import Branch
from apps.core.utils.helpers import calculate_straight_line_depreciation
from datetime import date


@transaction.atomic
def create_asset(
    *,
    category_id: int,
    asset_name: str,
    brand: str,
    model: str,
    serial_number: str,
    vendor: str = "",
    purchase_cost: float,
    purchase_date: date,
    warranty_start: date = None,
    warranty_end: date = None,
    status: str = "Available",
    location_id: int,
    requesting_user = None
) -> Asset:
    """
    Creates a new asset and initializes current value to the purchase cost.
    """
    category = Category.objects.get(id=category_id)
    location = Branch.objects.get(id=location_id)

    asset = Asset.objects.create(
        category=category,
        asset_name=asset_name,
        brand=brand,
        model=model,
        serial_number=serial_number,
        vendor=vendor,
        purchase_cost=purchase_cost,
        current_value=purchase_cost,
        purchase_date=purchase_date,
        warranty_start=warranty_start,
        warranty_end=warranty_end,
        status=status,
        location=location
    )

    from apps.audit_logs.services import log_action
    log_action(
        user=requesting_user,
        action='created',
        target_model='Asset',
        target_id=str(asset.id),
        changes={
            'asset_code': asset.asset_code,
            'asset_name': asset.asset_name,
            'category': category.name,
            'status': status
        }
    )
    return asset


@transaction.atomic
def update_asset(
    *,
    asset: Asset,
    category_id: int,
    asset_name: str,
    brand: str,
    model: str,
    serial_number: str,
    vendor: str = "",
    purchase_cost: float,
    purchase_date: date,
    warranty_start: date = None,
    warranty_end: date = None,
    status: str,
    location_id: int,
    requesting_user = None
) -> Asset:
    """
    Updates an existing asset's properties.
    """
    category = Category.objects.get(id=category_id)
    location = Branch.objects.get(id=location_id)

    changes = {}
    if asset.asset_name != asset_name:
        changes['asset_name'] = [asset.asset_name, asset_name]
    if asset.category != category:
        changes['category'] = [asset.category.name, category.name]
    if asset.status != status:
        changes['status'] = [asset.status, status]
    if asset.location != location:
        changes['location'] = [asset.location.name, location.name]
    if float(asset.purchase_cost) != float(purchase_cost):
        changes['purchase_cost'] = [float(asset.purchase_cost), float(purchase_cost)]

    asset.category = category
    asset.asset_name = asset_name
    asset.brand = brand
    asset.model = model
    asset.serial_number = serial_number
    asset.vendor = vendor
    asset.purchase_cost = purchase_cost
    asset.purchase_date = purchase_date
    asset.warranty_start = warranty_start
    asset.warranty_end = warranty_end
    asset.status = status
    asset.location = location
    asset.save()

    if changes:
        from apps.audit_logs.services import log_action
        log_action(
            user=requesting_user,
            action='updated',
            target_model='Asset',
            target_id=str(asset.id),
            changes=changes
        )
    return asset


@transaction.atomic
def update_asset_depreciation(*, asset: Asset) -> Asset:
    """
    Updates the asset's current value based on category parameters and purchase duration.
    """
    salvage_value = 0.0  # Standard assumption
    current_val = calculate_straight_line_depreciation(
        purchase_price=float(asset.purchase_cost),
        salvage_value=salvage_value,
        useful_life_years=asset.category.useful_life_years,
        purchase_date=asset.purchase_date
    )
    asset.current_value = current_val
    asset.save()
    return asset


@transaction.atomic
def decommission_asset(*, asset: Asset, disposal_price: float = None, disposal_reason: str = "") -> Asset:
    """
    Decommissions/Disposes of an asset.
    """
    asset.status = 'Disposed'
    asset.disposal_price = disposal_price
    asset.disposal_reason = disposal_reason
    asset.save()
    return asset


@transaction.atomic
def delete_asset(*, asset: Asset) -> None:
    """
    Soft deletes an asset by setting is_deleted=True.
    """
    asset.delete()


@transaction.atomic
def create_category(
    *,
    name: str,
    description: str = "",
    depreciation_rate_annual: float,
    useful_life_years: int
) -> Category:
    """
    Creates a new asset category.
    """
    return Category.objects.create(
        name=name,
        description=description,
        depreciation_rate_annual=depreciation_rate_annual,
        useful_life_years=useful_life_years,
    )


@transaction.atomic
def update_category(
    *,
    category: Category,
    name: str,
    description: str = "",
    depreciation_rate_annual: float,
    useful_life_years: int
) -> Category:
    """
    Updates an existing asset category.
    """
    category.name = name
    category.description = description
    category.depreciation_rate_annual = depreciation_rate_annual
    category.useful_life_years = useful_life_years
    category.save()
    return category


@transaction.atomic
def delete_category(*, category: Category) -> None:
    """
    Deletes an asset category.
    Raises ProtectedError if assets are assigned to this category.
    """
    category.delete()
