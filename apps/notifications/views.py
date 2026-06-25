from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from apps.notifications.selectors import get_unread_notifications


@login_required
def notifications_list_view(request):
    notifications = get_unread_notifications(user=request.user)
    return render(request, 'notifications/list.html', {'notifications': notifications})
