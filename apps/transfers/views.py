import json
from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect
from django.contrib import messages
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import ListView, DetailView, FormView

from apps.transfers.forms import TransferForm
from apps.transfers.selectors import get_all_transfers, get_transfer_by_id
from apps.transfers.services import transfer_asset
from apps.assignments.models import Assignment


class TransferListView(LoginRequiredMixin, ListView):
    """Paginated, searchable list of all asset transfers."""
    template_name = 'transfers/list.html'
    context_object_name = 'transfers'
    paginate_by = 15

    def get_queryset(self):
        search = self.request.GET.get('q', '')
        return get_all_transfers(search=search)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        return context


class TransferDetailView(LoginRequiredMixin, DetailView):
    """Full detail view for a single transfer record."""
    template_name = 'transfers/detail.html'
    context_object_name = 'transfer'

    def get_object(self, queryset=None):
        return get_transfer_by_id(self.kwargs['pk'])


class TransferCreateView(LoginRequiredMixin, FormView):
    """
    Handles asset transfer initiation.
    GET  → renders transfer form with assigned-asset and active-employee dropdowns.
    POST → validates form, delegates to service layer, redirects to detail.
    """
    template_name = 'transfers/initiate_form.html'
    form_class = TransferForm

    def form_valid(self, form):
        try:
            transfer = transfer_asset(
                asset_id=str(form.cleaned_data['asset'].id),
                from_employee_id=str(form.cleaned_data['from_employee'].id),
                to_employee_id=str(form.cleaned_data['to_employee'].id),
                transferred_by_user=self.request.user,
                transfer_date=form.cleaned_data['transfer_date'],
                remarks=form.cleaned_data.get('remarks', ''),
            )
            messages.success(
                self.request,
                f"Asset '{transfer.asset.asset_name}' transferred from "
                f"{transfer.from_employee.full_name} to "
                f"{transfer.to_employee.full_name} successfully."
            )
            return redirect('transfers:detail', pk=transfer.id)

        except ValidationError as e:
            # Surface service-layer business rule errors on the form
            for error in e.messages:
                form.add_error(None, error)
            return self.form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Initiate Asset Transfer'
        return context


class AssetCustodianAPIView(LoginRequiredMixin, View):
    """
    Lightweight JSON API that returns the current custodian of an asset.
    Used by the transfer form's inline JavaScript to auto-populate from_employee.

    GET /transfers/api/asset-custodian/<uuid:asset_id>/
    Response: {"employee_id": "...", "employee_name": "...", "employee_pk": "..."}
    """

    def get(self, request, asset_id):
        active = Assignment.objects.filter(
            asset_id=asset_id,
            status='active'
        ).select_related('employee').first()

        if active is None:
            return JsonResponse(
                {'error': 'No active custodian found for this asset.'},
                status=404
            )

        return JsonResponse({
            'employee_id': str(active.employee.id),
            'employee_name': active.employee.full_name,
            'employee_display': str(active.employee),
        })
