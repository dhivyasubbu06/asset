import datetime
from django.utils import timezone
from django.db.models import Max, Prefetch
from apps.assets.models import Asset
from apps.assignments.models import Assignment


# ─────────────────────────────────────────────────────────────────────────────
# Classification Constants
# ─────────────────────────────────────────────────────────────────────────────

TIER_ACTIVE = 'Active'
TIER_LOW_USAGE = 'Low Usage'
TIER_IDLE = 'Idle'
TIER_UNUSED = 'Unused'

SALVAGE_FALLBACK_RATE = 0.15  # Default 15% of purchase cost if no disposal_price


# ─────────────────────────────────────────────────────────────────────────────
# Helper Functions
# ─────────────────────────────────────────────────────────────────────────────

def _classify_idle_tier(idle_days: int) -> dict:
    """
    Maps idle_days into a tier classification with color class and action advice.
    """
    if idle_days <= 30:
        return {
            'tier': TIER_ACTIVE,
            'color_class': 'success',
            'badge_class': 'bg-success-subtle text-success',
            'description': 'Actively in use or recently assigned.',
            'recommendation': 'Keep deployed. Normal operation continues.'
        }
    elif idle_days <= 60:
        return {
            'tier': TIER_LOW_USAGE,
            'color_class': 'primary',
            'badge_class': 'bg-primary-subtle text-primary',
            'description': f'Unassigned for {idle_days} days. Light usage detected.',
            'recommendation': 'Monitor closely and consider reassignment if usage remains low.'
        }
    elif idle_days <= 90:
        return {
            'tier': TIER_IDLE,
            'color_class': 'warning',
            'badge_class': 'bg-warning-subtle text-warning',
            'description': f'Unassigned for {idle_days} days. Asset is going idle.',
            'recommendation': 'Repurpose: Reassign to an active employee or another branch to avoid new procurement.'
        }
    else:
        return {
            'tier': TIER_UNUSED,
            'color_class': 'danger',
            'badge_class': 'bg-danger-subtle text-danger',
            'description': f'Unassigned for {idle_days} days. Potentially unused capital.',
            'recommendation': 'Decommission: Sell for salvage value or formally write-off to recover capital.'
        }


def _estimate_cost_savings(asset: Asset, tier: str) -> float:
    """
    Estimates the potential cost savings from repurposing or decommissioning the asset.

    - Idle (61-90 days): Returns the book value (current_value) as procurement savings
      if the asset is reassigned instead of buying new.
    - Unused (90+ days): Returns disposal_price if set; otherwise falls back to
      SALVAGE_FALLBACK_RATE * purchase_cost.
    """
    if tier == TIER_IDLE:
        return float(asset.current_value or 0)
    elif tier == TIER_UNUSED:
        if asset.disposal_price:
            return float(asset.disposal_price)
        purchase_cost = float(asset.purchase_cost or 0)
        return round(purchase_cost * SALVAGE_FALLBACK_RATE, 2)
    return 0.0


# ─────────────────────────────────────────────────────────────────────────────
# Per-Asset Calculation
# ─────────────────────────────────────────────────────────────────────────────

def calculate_asset_idle_days(asset: Asset) -> dict:
    """
    Calculates the idle state of a single asset.

    Returns a dict with:
      - idle_days: int
      - tier: str (Active | Low Usage | Idle | Unused)
      - color_class: str
      - badge_class: str
      - description: str
      - recommendation: str
      - estimated_savings: float
    """
    today = timezone.now().date()

    # If asset is currently assigned, idle_days = 0
    if asset.status == 'Assigned':
        classification = _classify_idle_tier(0)
        return {
            'idle_days': 0,
            'estimated_savings': 0.0,
            **classification
        }

    # Find the most recent return_date from completed assignments
    last_return = asset.assignments.filter(
        status='returned',
        return_date__isnull=False
    ).order_by('-return_date').values_list('return_date', flat=True).first()

    if last_return:
        idle_days = (today - last_return).days
    else:
        # Never assigned — idle since purchase date
        purchase_date = asset.purchase_date
        if isinstance(purchase_date, str):
            try:
                purchase_date = datetime.datetime.strptime(purchase_date, "%Y-%m-%d").date()
            except ValueError:
                purchase_date = today
        idle_days = (today - purchase_date).days

    idle_days = max(0, idle_days)
    classification = _classify_idle_tier(idle_days)
    estimated_savings = _estimate_cost_savings(asset, classification['tier'])

    return {
        'idle_days': idle_days,
        'estimated_savings': estimated_savings,
        **classification
    }


# ─────────────────────────────────────────────────────────────────────────────
# Bulk Fleet Report (Dashboard Integration)
# ─────────────────────────────────────────────────────────────────────────────

def get_idle_assets_report() -> dict:
    """
    Generates a fleet-wide idle asset report optimized for dashboard display.

    Returns:
        counts: dict of tier -> count
        total_estimated_savings: float
        top_idle_assets: list of dicts (top 8 assets by idle duration)
        distribution: dict for chart (same as counts)
    """
    # Query all active assets (exclude Disposed, Retired, Lost, Maintenance)
    active_assets = Asset.objects.exclude(
        status__in=['Disposed', 'Retired', 'Lost', 'Maintenance']
    ).select_related('category', 'location').prefetch_related(
        Prefetch(
            'assignments',
            queryset=Assignment.objects.filter(
                status='returned',
                return_date__isnull=False
            ).order_by('-return_date')
        )
    )

    counts = {
        TIER_ACTIVE: 0,
        TIER_LOW_USAGE: 0,
        TIER_IDLE: 0,
        TIER_UNUSED: 0
    }
    total_savings = 0.0
    analyzed = []

    for asset in active_assets:
        result = calculate_asset_idle_days(asset)
        tier = result['tier']
        counts[tier] += 1
        total_savings += result['estimated_savings']

        if tier in (TIER_IDLE, TIER_UNUSED):
            analyzed.append({
                'asset': asset,
                'idle_days': result['idle_days'],
                'tier': tier,
                'color_class': result['color_class'],
                'badge_class': result['badge_class'],
                'recommendation': result['recommendation'],
                'estimated_savings': result['estimated_savings']
            })

    # Sort by idle_days descending (worst first)
    analyzed.sort(key=lambda x: x['idle_days'], reverse=True)

    return {
        'counts': {
            'active': counts[TIER_ACTIVE],
            'low_usage': counts[TIER_LOW_USAGE],
            'idle': counts[TIER_IDLE],
            'unused': counts[TIER_UNUSED],
            'total_underutilized': counts[TIER_LOW_USAGE] + counts[TIER_IDLE] + counts[TIER_UNUSED]
        },
        'total_estimated_savings': round(total_savings, 2),
        'top_idle_assets': analyzed[:8],
        'distribution': counts
    }
