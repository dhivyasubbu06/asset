from django import forms
from apps.passports.models import AssetVendorInfo, AssetDocument


class VendorInfoForm(forms.ModelForm):
    class Meta:
        model = AssetVendorInfo
        fields = [
            'vendor_name', 'contact_name', 'contact_email', 
            'contact_phone', 'support_website', 'support_sla', 'notes'
        ]
        widgets = {
            'vendor_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Dell Enterprise Division'}),
            'contact_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Jane Doe'}),
            'contact_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'e.g. enterprise.support@dell.com'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. +1-800-123-4567'}),
            'support_website': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'e.g. https://support.dell.com'}),
            'support_sla': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 24/7 Phone support, Next Business Day Onsite'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Additional vendor agreements or support contract numbers...'}),
        }


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = AssetDocument
        fields = ['name', 'document_type', 'file', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Dell XPS Invoice'}),
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Optional document summary or serial/policy numbers...'}),
        }
