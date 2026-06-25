from django.shortcuts import render, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.urls import reverse_lazy, reverse
from django.views.generic import ListView, DetailView, CreateView, FormView
from django.http import HttpResponseRedirect
from django.core.exceptions import ValidationError

from apps.assignments.models import Assignment
from apps.assignments.forms import AssignmentForm, ReturnAssetForm
from apps.assignments.selectors import search_assignments, get_assignment_by_id
from apps.assignments.services import assign_asset, return_asset


class AssignmentListView(LoginRequiredMixin, ListView):
    """
    Lists assignments with search capabilities, status filters, and pagination.
    """
    model = Assignment
    template_name = 'assignments/list.html'
    context_object_name = 'assignments'
    paginate_by = 10

    def get_queryset(self):
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '').strip()
        return search_assignments(query=query, status=status)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['current_q'] = self.request.GET.get('q', '')
        ctx['current_status'] = self.request.GET.get('status', '')
        ctx['status_choices'] = Assignment.STATUS_CHOICES
        return ctx


class AssignmentDetailView(LoginRequiredMixin, DetailView):
    """
    Displays the detail of a single custody handover.
    """
    model = Assignment
    template_name = 'assignments/detail.html'
    context_object_name = 'assignment'

    def get_object(self, queryset=None):
        return get_assignment_by_id(assignment_id=self.kwargs.get('pk'))


class AssignmentCreateView(LoginRequiredMixin, CreateView):
    """
    Assigns an asset to an employee, handling validation and database locking.
    """
    model = Assignment
    form_class = AssignmentForm
    template_name = 'assignments/assign_form.html'
    success_url = reverse_lazy('assignments:list')

    def form_valid(self, form):
        cd = form.cleaned_data
        try:
            self.object = assign_asset(
                asset_id=str(cd['asset'].id),
                employee_id=cd['employee'].id,
                assigned_by_user=self.request.user,
                assigned_date=cd['assigned_date'],
                due_date=cd.get('due_date'),
                remarks=cd.get('remarks', '')
            )
            messages.success(
                self.request,
                f"Asset '{self.object.asset.asset_name}' ({self.object.asset.asset_code}) has been successfully assigned to {self.object.employee.full_name}."
            )
            return HttpResponseRedirect(self.get_success_url())
        except ValidationError as e:
            form.add_error(None, e.message)
            return self.form_invalid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class AssignmentReturnView(LoginRequiredMixin, FormView):
    """
    Processes custody return for an asset.
    """
    form_class = ReturnAssetForm
    template_name = 'assignments/return_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        self.assignment = get_object_or_404(Assignment, id=self.kwargs.get('pk'))
        kwargs['assignment'] = self.assignment
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['assignment'] = self.assignment
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        return_asset(
            assignment=self.assignment,
            return_date=cd['return_date'],
            remarks=cd.get('remarks', '')
        )
        messages.success(
            self.request,
            f"Asset '{self.assignment.asset.asset_name}' has been successfully returned."
        )
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse('assignments:detail', kwargs={'pk': self.assignment.pk})

