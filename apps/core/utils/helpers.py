from datetime import date


def calculate_straight_line_depreciation(purchase_price: float, salvage_value: float, useful_life_years: int, purchase_date: date) -> float:
    """
    Calculates straight-line depreciation for an asset.
    """
    if useful_life_years <= 0:
        return 0.0
        
    annual_depreciation = (purchase_price - salvage_value) / useful_life_years
    days_since_purchase = (date.today() - purchase_date).days
    years_since_purchase = max(0.0, days_since_purchase / 365.25)
    
    current_value = purchase_price - (annual_depreciation * years_since_purchase)
    return max(salvage_value, round(current_value, 2))
