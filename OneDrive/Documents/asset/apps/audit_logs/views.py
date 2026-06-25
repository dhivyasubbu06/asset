from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from apps.audit_logs.selectors import get_audit_logs


@login_required
def audit_logs_list_view(request):
    logs = get_audit_logs()
    return render(request, 'audit_logs/list.html', {'logs': logs})
