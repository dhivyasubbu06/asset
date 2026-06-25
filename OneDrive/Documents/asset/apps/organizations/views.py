from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.organizations.models import Branch, Department
from apps.organizations.selectors import (
    get_organization_details,
    get_branches_list,
    get_department_hierarchy,
)
from apps.organizations.services import (
    update_organization,
    create_branch,
    update_branch,
    delete_branch,
    create_department,
    update_department,
    delete_department,
)
from apps.organizations.forms import OrganizationForm, BranchForm, DepartmentForm


@login_required
def org_settings_view(request):
    org = get_organization_details()
    if request.method == 'POST':
        form = OrganizationForm(request.POST, request.FILES, instance=org)
        if form.is_valid():
            update_organization(
                organization=org,
                name=form.cleaned_data['name'],
                email=form.cleaned_data['email'],
                phone=form.cleaned_data['phone'],
                address=form.cleaned_data['address'],
                logo=request.FILES.get('logo') or org.logo,
                status=form.cleaned_data['status'],
                registration_number=form.cleaned_data['registration_number'],
                tax_id=form.cleaned_data['tax_id'],
            )
            messages.success(request, "Company settings updated successfully.")
            return redirect('organizations:settings')
    else:
        form = OrganizationForm(instance=org)
    
    return render(request, 'organizations/settings.html', {'org': org, 'form': form})


@login_required
def branches_view(request):
    branches = get_branches_list()
    return render(request, 'organizations/branches.html', {'branches': branches})


@login_required
def branch_create_view(request):
    org = get_organization_details()
    if request.method == 'POST':
        form = BranchForm(request.POST)
        if form.is_valid():
            create_branch(
                organization_id=org.id,
                name=form.cleaned_data['name'],
                location=form.cleaned_data['location'],
                timezone=form.cleaned_data['timezone']
            )
            messages.success(request, "Branch created successfully.")
            return redirect('organizations:branches')
    else:
        form = BranchForm()
    return render(request, 'organizations/branch_form.html', {'form': form, 'title': 'Add New Branch'})


@login_required
def branch_edit_view(request, pk):
    branch = get_object_or_404(Branch, pk=pk)
    if request.method == 'POST':
        form = BranchForm(request.POST, instance=branch)
        if form.is_valid():
            update_branch(
                branch=branch,
                name=form.cleaned_data['name'],
                location=form.cleaned_data['location'],
                timezone=form.cleaned_data['timezone']
            )
            messages.success(request, "Branch updated successfully.")
            return redirect('organizations:branches')
    else:
        form = BranchForm(instance=branch)
    return render(request, 'organizations/branch_form.html', {'form': form, 'title': 'Edit Branch', 'branch': branch})


@login_required
def branch_delete_view(request, pk):
    branch = get_object_or_404(Branch, pk=pk)
    if request.method == 'POST':
        delete_branch(branch=branch)
        messages.success(request, "Branch deleted successfully.")
        return redirect('organizations:branches')
    return render(request, 'organizations/branch_confirm_delete.html', {'branch': branch})


@login_required
def departments_view(request):
    departments = get_department_hierarchy()
    return render(request, 'organizations/departments.html', {'departments': departments})


@login_required
def department_create_view(request):
    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            create_department(
                name=form.cleaned_data['name'],
                branch_id=form.cleaned_data['branch'].id,
                parent_department_id=form.cleaned_data['parent_department'].id if form.cleaned_data['parent_department'] else None,
                cost_center_code=form.cleaned_data['cost_center_code']
            )
            messages.success(request, "Department created successfully.")
            return redirect('organizations:departments')
    else:
        form = DepartmentForm()
    return render(request, 'organizations/department_form.html', {'form': form, 'title': 'Add New Department'})


@login_required
def department_edit_view(request, pk):
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            update_department(
                department=department,
                name=form.cleaned_data['name'],
                branch_id=form.cleaned_data['branch'].id,
                parent_department_id=form.cleaned_data['parent_department'].id if form.cleaned_data['parent_department'] else None,
                cost_center_code=form.cleaned_data['cost_center_code']
            )
            messages.success(request, "Department updated successfully.")
            return redirect('organizations:departments')
    else:
        form = DepartmentForm(instance=department)
    return render(request, 'organizations/department_form.html', {'form': form, 'title': 'Edit Department', 'department': department})


@login_required
def department_delete_view(request, pk):
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        delete_department(department=department)
        messages.success(request, "Department deleted successfully.")
        return redirect('organizations:departments')
    return render(request, 'organizations/department_confirm_delete.html', {'department': department})
