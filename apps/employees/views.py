"""
apps/employees/views.py

Class-Based Views for the Employee Management module.

Design Philosophy:
─────────────────────────────────────────────────────────
• LoginRequiredMixin  – all views require an authenticated session.
• ListView            – handles queryset, pagination, and context.
• DetailView          – retrieves and renders a single employee.
• CreateView / UpdateView – handles form rendering and saving.
• DeleteView          – shows confirmation and performs delete.

Views delegate:
  - Read logic  → selectors.py
  - Write logic → services.py
Views themselves only handle HTTP request/response wiring.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView
)

from apps.employees.models import Employee
from apps.employees.forms import EmployeeForm
from apps.employees.selectors import search_employees
from apps.employees.services import create_employee, update_employee, delete_employee
from apps.organizations.models import Department, Branch


class EmployeeListView(LoginRequiredMixin, ListView):
    """
    Displays the paginated employee directory with search & filters.

    GET params handled:
        q                – free-text search
        status           – Active | Inactive | Resigned
        department_id    – FK id
        branch_id        – FK id
        employment_type  – Permanent | Contract | Intern
    """
    model               = Employee
    template_name       = 'employees/list.html'
    context_object_name = 'employees'
    paginate_by         = 10

    def get_queryset(self):
        params = self.request.GET
        return search_employees(
            query           = params.get('q', '').strip(),
            status          = params.get('status', ''),
            department_id   = params.get('department_id') or None,
            branch_id       = params.get('branch_id') or None,
            employment_type = params.get('employment_type', ''),
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Pass filter options to populate dropdowns
        ctx['departments']       = Department.objects.all().order_by('name')
        ctx['branches']          = Branch.objects.all().order_by('name')
        ctx['employment_types']  = Employee.EMPLOYMENT_TYPE_CHOICES
        ctx['status_choices']    = Employee.STATUS_CHOICES
        # Carry current filter values back to the template for sticky dropdowns
        ctx['current_q']                = self.request.GET.get('q', '')
        ctx['current_status']           = self.request.GET.get('status', '')
        ctx['current_department_id']    = self.request.GET.get('department_id', '')
        ctx['current_branch_id']        = self.request.GET.get('branch_id', '')
        ctx['current_employment_type']  = self.request.GET.get('employment_type', '')
        return ctx


class EmployeeDetailView(LoginRequiredMixin, DetailView):
    """
    Shows the full employee profile sheet.
    Uses select_related via the default queryset to avoid N+1.
    """
    model               = Employee
    template_name       = 'employees/detail.html'
    context_object_name = 'employee'

    def get_queryset(self):
        return (
            Employee.objects
            .select_related('department', 'branch', 'manager', 'user')
        )


class EmployeeCreateView(LoginRequiredMixin, CreateView):
    """
    Renders and processes the Add Employee form.

    On success: redirects to the new employee's detail page.
    On failure: re-renders the form with validation errors.

    WHY call service instead of form.save()?
    The service layer is the single place for onboarding logic — if
    we later add email welcome messages or default assignments, they
    go in the service, not scattered across views and forms.
    """
    model         = Employee
    form_class    = EmployeeForm
    template_name = 'employees/employee_form.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Add New Employee'
        ctx['submit_label'] = 'Create Employee'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = create_employee(
            employee_id     = cd['employee_id'],
            first_name      = cd['first_name'],
            last_name       = cd['last_name'],
            email           = cd['email'],
            phone           = cd.get('phone', ''),
            department_id   = cd['department'].id,
            branch_id       = cd['branch'].id,
            designation     = cd['designation'],
            employment_type = cd['employment_type'],
            joining_date    = cd['joining_date'],
            status          = cd['status'],
            notes           = cd.get('notes', ''),
            manager_id      = cd['manager'].id if cd.get('manager') else None,
            profile_photo   = self.request.FILES.get('profile_photo'),
        )
        messages.success(self.request, f"Employee '{self.object.full_name}' created successfully.")
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse_lazy('employees:detail', kwargs={'pk': self.object.pk})

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class EmployeeUpdateView(LoginRequiredMixin, UpdateView):
    """
    Renders and processes the Edit Employee form.
    Calls update_employee() service so edit logic stays out of the view.
    """
    model         = Employee
    form_class    = EmployeeForm
    template_name = 'employees/employee_form.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f"Edit — {self.object.full_name}"
        ctx['submit_label'] = 'Save Changes'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = update_employee(
            employee        = self.object,
            first_name      = cd['first_name'],
            last_name       = cd['last_name'],
            email           = cd['email'],
            phone           = cd.get('phone', ''),
            department_id   = cd['department'].id,
            branch_id       = cd['branch'].id,
            designation     = cd['designation'],
            employment_type = cd['employment_type'],
            joining_date    = cd['joining_date'],
            status          = cd['status'],
            notes           = cd.get('notes', ''),
            manager_id      = cd['manager'].id if cd.get('manager') else None,
            profile_photo   = self.request.FILES.get('profile_photo'),
        )
        messages.success(self.request, f"'{self.object.full_name}' updated successfully.")
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse_lazy('employees:detail', kwargs={'pk': self.object.pk})

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class EmployeeDeleteView(LoginRequiredMixin, DeleteView):
    """
    Confirmation page + hard delete for an employee record.
    Redirects to the list page after deletion.
    """
    model         = Employee
    template_name = 'employees/employee_confirm_delete.html'
    success_url   = reverse_lazy('employees:list')

    def form_valid(self, form):
        name = self.object.full_name
        success_url = self.get_success_url()
        delete_employee(employee=self.object)
        messages.success(self.request, f"Employee '{name}' has been removed.")
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(success_url)
