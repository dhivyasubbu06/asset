from django.db.models import QuerySet, Q
from apps.maintenance.models import MaintenanceTicket


def get_all_tickets(**filters) -> QuerySet[MaintenanceTicket]:
    """
    Retrieves all maintenance tickets, applying optional filters.
    Optimized with select_related for asset and technician.
    """
    queryset = MaintenanceTicket.objects.select_related('asset', 'technician')
    
    # Filter by specific keys if present in filters
    status = filters.get('status')
    if status:
        queryset = queryset.filter(status=status)
        
    priority = filters.get('priority')
    if priority:
        queryset = queryset.filter(priority=priority)

    technician = filters.get('technician')
    if technician:
        queryset = queryset.filter(technician=technician)

    asset = filters.get('asset')
    if asset:
        queryset = queryset.filter(asset=asset)

    return queryset


def get_ticket_by_id(ticket_id: str) -> MaintenanceTicket:
    """
    Retrieves a single maintenance ticket by its primary key.
    Raises MaintenanceTicket.DoesNotExist if not found.
    """
    return MaintenanceTicket.objects.select_related('asset', 'technician').get(id=ticket_id)


def search_tickets(query: str) -> QuerySet[MaintenanceTicket]:
    """
    Performs a case-insensitive search across ticket number, issue description,
    asset name, asset code, and technician name/username.
    """
    if not query:
        return get_all_tickets()

    q = Q(ticket_number__icontains=query) | \
        Q(issue_description__icontains=query) | \
        Q(asset__asset_name__icontains=query) | \
        Q(asset__asset_code__icontains=query) | \
        Q(technician__first_name__icontains=query) | \
        Q(technician__last_name__icontains=query) | \
        Q(technician__email__icontains=query)

    return get_all_tickets().filter(q)



def get_active_tickets_for_asset(asset_id: str) -> QuerySet[MaintenanceTicket]:
    """
    Retrieves active (Open / In Progress) tickets for a specific asset.
    """
    return MaintenanceTicket.objects.filter(
        asset_id=asset_id,
        status__in=['Open', 'In Progress']
    )
