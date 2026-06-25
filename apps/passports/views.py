from django.views import View
from django.views.generic import TemplateView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.urls import reverse

from apps.assets.models import Asset, Category
from apps.organizations.models import Branch
from apps.passports.models import AssetVendorInfo, AssetDocument
from apps.passports.forms import VendorInfoForm, DocumentUploadForm
from apps.passports import selectors, services


class PassportRegistryView(LoginRequiredMixin, TemplateView):
    """
    Renders the Digital Passports search directory.
    """
    template_name = 'passports/registry.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get query parameters
        search = self.request.GET.get('search', '')
        category_id = self.request.GET.get('category', '')
        branch_id = self.request.GET.get('branch', '')
        health_status = self.request.GET.get('health_status', '')
        utilization_status = self.request.GET.get('utilization_status', '')

        # Fetch passports using the selector
        passports = selectors.get_all_passports_for_registry(
            search=search,
            category=category_id,
            branch=branch_id,
            health_status=health_status,
            utilization_status=utilization_status
        )

        # Filters metadata dropdowns
        context['categories'] = Category.objects.all().order_by('name')
        context['branches'] = Branch.objects.all().order_by('name')
        context['passports'] = passports
        
        # Keep query parameters in template
        context['search'] = search
        context['selected_category'] = category_id
        context['selected_branch'] = branch_id
        context['selected_health'] = health_status
        context['selected_utilization'] = utilization_status
        
        return context


class PassportDetailView(LoginRequiredMixin, DetailView):
    """
    The flagship view rendering the Asset Digital Passport dashboard.
    """
    model = Asset
    template_name = 'passports/passport.html'
    context_object_name = 'asset'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        asset_id = str(self.object.id)
        
        # Gather passport metrics and histories using selector
        passport_data = selectors.get_asset_passport_data(asset_id)
        context.update(passport_data)
        
        # Prepopulate Forms
        vendor_inst = passport_data['vendor_info']
        context['vendor_form'] = VendorInfoForm(instance=vendor_inst) if vendor_inst else VendorInfoForm()
        context['document_form'] = DocumentUploadForm()
        
        return context


class UpdateVendorInfoView(LoginRequiredMixin, View):
    """
    Processes vendor profile updates.
    """
    def post(self, request, pk):
        asset = get_object_or_404(Asset, id=pk)
        vendor_info = AssetVendorInfo.objects.filter(asset=asset).first()
        
        form = VendorInfoForm(request.POST, instance=vendor_info)
        if form.is_valid():
            services.create_or_update_vendor_info(
                asset=asset,
                vendor_name=form.cleaned_data['vendor_name'],
                contact_name=form.cleaned_data['contact_name'],
                contact_email=form.cleaned_data['contact_email'],
                contact_phone=form.cleaned_data['contact_phone'],
                support_website=form.cleaned_data['support_website'],
                support_sla=form.cleaned_data['support_sla'],
                notes=form.cleaned_data['notes']
            )
            messages.success(request, f"Vendor credentials updated for {asset.asset_code}.")
        else:
            messages.error(request, "Failed to save vendor credentials. Please check the inputs.")
            
        return redirect(reverse('passports:passport', kwargs={'pk': pk}))


class UploadDocumentView(LoginRequiredMixin, View):
    """
    Processes document attachment uploads.
    """
    def post(self, request, pk):
        asset = get_object_or_404(Asset, id=pk)
        form = DocumentUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            services.upload_asset_document(
                asset=asset,
                name=form.cleaned_data['name'],
                document_type=form.cleaned_data['document_type'],
                file=form.cleaned_data['file'],
                uploaded_by=request.user,
                description=form.cleaned_data['description']
            )
            messages.success(request, "Document uploaded and attached successfully.")
        else:
            messages.error(request, "Failed to upload document. Ensure all required fields are filled.")
            
        return redirect(reverse('passports:passport', kwargs={'pk': pk}))


class DeleteDocumentView(LoginRequiredMixin, View):
    """
    Deletes a passport attachment.
    """
    def post(self, request, pk, doc_id):
        success = services.delete_asset_document(document_id=doc_id)
        if success:
            messages.success(request, "Document attachment deleted.")
        else:
            messages.error(request, "Failed to delete document attachment.")
            
        return redirect(reverse('passports:passport', kwargs={'pk': pk}))
