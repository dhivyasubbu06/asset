from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.urls import reverse
from django.http import HttpResponseRedirect
from django.core.exceptions import ValidationError
from django.contrib import messages

from apps.maintenance.models import MaintenanceTicket
from apps.maintenance.forms import RaiseTicketForm, UpdateTicketForm
from apps.maintenance.selectors import get_all_tickets, get_ticket_by_id, search_tickets
from apps.maintenance.services import (
    raise_maintenance_ticket,
    update_maintenance_ticket,
    resolve_maintenance_ticket,
    close_maintenance_ticket
)


class TicketListView(LoginRequiredMixin, ListView):
    """
    Searchable and filterable list of maintenance tickets.
    """
    model = MaintenanceTicket
    template_name = 'maintenance/list.html'
    context_object_name = 'tickets'
    paginate_by = 10

    def get_queryset(self):
        query = self.request.GET.get('q', '').strip()
        status_filter = self.request.GET.get('status', '').strip()
        priority_filter = self.request.GET.get('priority', '').strip()

        if query:
            queryset = search_tickets(query)
        else:
            queryset = get_all_tickets()

        if status_filter:
            queryset = queryset.filter(status=status_filter)

        if priority_filter:
            queryset = queryset.filter(priority=priority_filter)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_q'] = self.request.GET.get('q', '')
        context['current_status'] = self.request.GET.get('status', '')
        context['current_priority'] = self.request.GET.get('priority', '')
        context['status_choices'] = MaintenanceTicket.STATUS_CHOICES
        context['priority_choices'] = MaintenanceTicket.PRIORITY_CHOICES
        return context


class TicketDetailView(LoginRequiredMixin, DetailView):
    """
    Detailed audit card of a maintenance ticket with action transitions.
    """
    model = MaintenanceTicket
    template_name = 'maintenance/detail.html'
    context_object_name = 'ticket'

    def get_object(self, queryset=None):
        return get_ticket_by_id(str(self.kwargs.get('pk')))


class TicketCreateView(LoginRequiredMixin, CreateView):
    """
    Raise a new maintenance ticket via service layer.
    """
    model = MaintenanceTicket
    form_class = RaiseTicketForm
    template_name = 'maintenance/ticket_form.html'

    def get_initial(self):
        initial = super().get_initial()
        asset_id = self.request.GET.get('asset_id')
        if asset_id:
            initial['asset'] = asset_id
        return initial

    def form_valid(self, form):

        try:
            self.object = raise_maintenance_ticket(
                asset_id=str(form.cleaned_data['asset'].id),
                issue_description=form.cleaned_data['issue_description'],
                priority=form.cleaned_data['priority'],
                technician_id=form.cleaned_data['technician'].id if form.cleaned_data['technician'] else None
            )
            messages.success(self.request, f"Maintenance Ticket {self.object.ticket_number} raised successfully.")
            return HttpResponseRedirect(self.get_success_url())
        except ValidationError as e:
            form.add_error(None, e)
            return self.form_invalid(form)

    def get_success_url(self):
        return reverse('maintenance:detail', kwargs={'pk': self.object.id})


class TicketUpdateView(LoginRequiredMixin, UpdateView):
    """
    Update ticket details via service layer.
    """
    model = MaintenanceTicket
    form_class = UpdateTicketForm
    template_name = 'maintenance/ticket_form.html'

    def get_object(self, queryset=None):
        return get_ticket_by_id(str(self.kwargs.get('pk')))

    def form_valid(self, form):
        try:
            self.object = update_maintenance_ticket(
                ticket_id=str(self.object.id),
                issue_description=form.cleaned_data['issue_description'],
                priority=form.cleaned_data['priority'],
                technician_id=form.cleaned_data['technician'].id if form.cleaned_data['technician'] else None,
                status=form.cleaned_data['status']
            )
            messages.success(self.request, f"Ticket {self.object.ticket_number} updated successfully.")
            return HttpResponseRedirect(self.get_success_url())
        except ValidationError as e:
            form.add_error(None, e)
            return self.form_invalid(form)

    def get_success_url(self):
        return reverse('maintenance:detail', kwargs={'pk': self.object.id})


class TicketResolveView(LoginRequiredMixin, View):
    """
    Resolve ticket action.
    """
    def post(self, request, pk, *args, **kwargs):
        try:
            ticket = resolve_maintenance_ticket(ticket_id=str(pk))
            messages.success(request, f"Ticket {ticket.ticket_number} has been resolved.")
        except ValidationError as e:
            messages.error(request, str(e))
        return redirect('maintenance:detail', pk=pk)


class TicketCloseView(LoginRequiredMixin, View):
    """
    Close ticket action.
    """
    def post(self, request, pk, *args, **kwargs):
        try:
            ticket = close_maintenance_ticket(ticket_id=str(pk))
            messages.success(request, f"Ticket {ticket.ticket_number} has been closed.")
        except ValidationError as e:
            messages.error(request, str(e))
        return redirect('maintenance:detail', pk=pk)
