from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from apps.dashboard.selectors import get_dashboard_metrics


@login_required
def dashboard_view(request):
    """
    Renders the central system dashboard.
    """
    metrics = get_dashboard_metrics()
    return render(request, 'dashboard/dashboard.html', {'metrics': metrics})
