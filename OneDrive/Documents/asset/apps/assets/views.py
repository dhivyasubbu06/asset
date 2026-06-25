from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.urls import reverse_lazy
from django.db.models import ProtectedError
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView
)
from django.http import HttpResponseRedirect

from apps.assets.models import Asset, Category
from apps.organizations.models import Branch
from apps.assets.forms import CategoryForm, AssetForm
from apps.assets.selectors import (
    get_category_list, search_categories, get_assets_list, search_assets, get_asset_by_id
)
from apps.assets.services import (
    create_category, update_category, delete_category,
    create_asset, update_asset, delete_asset
)


# ── Asset Class-Based Views ───────────────────────────────────

class AssetListView(LoginRequiredMixin, ListView):
    """
    Renders the assets inventory list.
    Supports query search, category/location/status filtering, and pagination.
    """
    model = Asset
    template_name = 'assets/list.html'
    context_object_name = 'assets'
    paginate_by = 10

    def get_queryset(self):
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '').strip()
        category_id = self.request.GET.get('category', '').strip()
        location_id = self.request.GET.get('location', '').strip()
        return search_assets(
            query=query,
            status=status,
            category_id=category_id,
            location_id=location_id
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['current_q'] = self.request.GET.get('q', '')
        ctx['current_status'] = self.request.GET.get('status', '')
        ctx['current_category'] = self.request.GET.get('category', '')
        ctx['current_location'] = self.request.GET.get('location', '')

        # Filter options
        ctx['categories'] = get_category_list()
        ctx['locations'] = Branch.objects.all().order_by('name')
        ctx['status_choices'] = Asset.STATUS_CHOICES
        return ctx


class AssetDetailView(LoginRequiredMixin, DetailView):
    """
    Shows detail page of an asset, including history of assignments.
    """
    model = Asset
    template_name = 'assets/detail.html'
    context_object_name = 'asset'

    def get_object(self, queryset=None):
        return get_asset_by_id(asset_id=self.kwargs.get('pk'))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Prefetch related assignment history if applicable
        ctx['assignments'] = self.object.assignments.select_related('employee', 'assigned_by').all().order_by('-assigned_date')
        return ctx



class AssetCreateView(LoginRequiredMixin, CreateView):
    """
    Create form for asset.
    """
    model = Asset
    form_class = AssetForm
    template_name = 'assets/asset_form.html'
    success_url = reverse_lazy('assets:list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Register New Asset'
        ctx['submit_label'] = 'Register Asset'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = create_asset(
            category_id=cd['category'].id,
            asset_name=cd['asset_name'],
            brand=cd['brand'],
            model=cd['model'],
            serial_number=cd['serial_number'],
            vendor=cd.get('vendor', ''),
            purchase_cost=cd['purchase_cost'],
            purchase_date=cd['purchase_date'],
            warranty_start=cd.get('warranty_start'),
            warranty_end=cd.get('warranty_end'),
            status=cd.get('status', 'Available'),
            location_id=cd['location'].id,
            requesting_user=self.request.user,
        )
        messages.success(self.request, f"Asset '{self.object.asset_name}' registered successfully with code {self.object.asset_code}.")
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class AssetUpdateView(LoginRequiredMixin, UpdateView):
    """
    Edit form for asset.
    """
    model = Asset
    form_class = AssetForm
    template_name = 'assets/asset_form.html'
    success_url = reverse_lazy('assets:list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f"Edit Asset — {self.object.asset_code}"
        ctx['submit_label'] = 'Save Changes'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = update_asset(
            asset=self.object,
            category_id=cd['category'].id,
            asset_name=cd['asset_name'],
            brand=cd['brand'],
            model=cd['model'],
            serial_number=cd['serial_number'],
            vendor=cd.get('vendor', ''),
            purchase_cost=cd['purchase_cost'],
            purchase_date=cd['purchase_date'],
            warranty_start=cd.get('warranty_start'),
            warranty_end=cd.get('warranty_end'),
            status=cd['status'],
            location_id=cd['location'].id,
            requesting_user=self.request.user,
        )
        messages.success(self.request, f"Asset '{self.object.asset_code}' updated successfully.")
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class AssetDeleteView(LoginRequiredMixin, DeleteView):
    """
    Deletion (soft-delete) confirmation and execution for assets.
    """
    model = Asset
    template_name = 'assets/asset_confirm_delete.html'
    success_url = reverse_lazy('assets:list')

    def form_valid(self, form):
        asset = self.get_object()
        delete_asset(asset=asset)
        messages.success(self.request, f"Asset '{asset.asset_code}' has been soft deleted successfully.")
        return HttpResponseRedirect(self.get_success_url())


# ── Category Class-Based Views ─────────────────────────────────

class CategoryListView(LoginRequiredMixin, ListView):
    """
    Renders the asset categories catalog.
    Supports pagination (10 items per page) and search query.
    """
    model = Category
    template_name = 'assets/category_list.html'
    context_object_name = 'categories'
    paginate_by = 10

    def get_queryset(self):
        query = self.request.GET.get('q', '').strip()
        return search_categories(query=query)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['current_q'] = self.request.GET.get('q', '')
        return ctx


class CategoryDetailView(LoginRequiredMixin, DetailView):
    """
    Shows detail page of a category, listing all related assets.
    """
    model = Category
    template_name = 'assets/category_detail.html'
    context_object_name = 'category'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Prefetch related assets with location details
        ctx['assets'] = self.object.assets.select_related('location').all().order_by('-purchase_date')
        return ctx


class CategoryCreateView(LoginRequiredMixin, CreateView):
    """
    Create form for asset categories.
    """
    model = Category
    form_class = CategoryForm
    template_name = 'assets/category_form.html'
    success_url = reverse_lazy('assets:category_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Add New Asset Category'
        ctx['submit_label'] = 'Create Category'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = create_category(
            name=cd['name'],
            description=cd.get('description', ''),
            depreciation_rate_annual=cd['depreciation_rate_annual'],
            useful_life_years=cd['useful_life_years'],
        )
        messages.success(self.request, f"Category '{self.object.name}' created successfully.")
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class CategoryUpdateView(LoginRequiredMixin, UpdateView):
    """
    Edit form for asset categories.
    """
    model = Category
    form_class = CategoryForm
    template_name = 'assets/category_form.html'
    success_url = reverse_lazy('assets:category_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f"Edit Category — {self.object.name}"
        ctx['submit_label'] = 'Save Changes'
        return ctx

    def form_valid(self, form):
        cd = form.cleaned_data
        self.object = update_category(
            category=self.object,
            name=cd['name'],
            description=cd.get('description', ''),
            depreciation_rate_annual=cd['depreciation_rate_annual'],
            useful_life_years=cd['useful_life_years'],
        )
        messages.success(self.request, f"Category '{self.object.name}' updated successfully.")
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class CategoryDeleteView(LoginRequiredMixin, DeleteView):
    """
    Deletion confirmation and execution for asset categories.
    Gracefully prevents deletion of categories holding active/registered assets.
    """
    model = Category
    template_name = 'assets/category_confirm_delete.html'
    success_url = reverse_lazy('assets:category_list')

    def form_valid(self, form):
        category = self.get_object()
        try:
            delete_category(category=category)
            messages.success(self.request, f"Category '{category.name}' has been deleted.")
            return HttpResponseRedirect(self.get_success_url())
        except ProtectedError:
            messages.error(
                self.request,
                f"Cannot delete category '{category.name}' because there are assets registered under it. "
                "Please reassign or delete those assets first."
            )
            return self.render_to_response(self.get_context_data(form=form))
