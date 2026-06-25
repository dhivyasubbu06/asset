from django import forms
from apps.assets.models import Category, Asset
from apps.organizations.models import Branch


class CategoryForm(forms.ModelForm):
    """
    ModelForm for creating and editing asset categories.

    Uses Bootstrap 5 styles for clean templates.
    """

    class Meta:
        model = Category
        fields = [
            'name',
            'description',
            'depreciation_rate_annual',
            'useful_life_years',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Laptop',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Brief description of what assets fit into this category...',
            }),
            'depreciation_rate_annual': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': 'e.g. 20.00',
            }),
            'useful_life_years': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 5',
            }),
        }

    def clean_depreciation_rate_annual(self):
        rate = self.cleaned_data.get('depreciation_rate_annual')
        if rate is not None and rate < 0:
            raise forms.ValidationError("Depreciation rate cannot be negative.")
        if rate is not None and rate > 100:
            raise forms.ValidationError("Depreciation rate cannot exceed 100%.")
        return rate

    def clean_useful_life_years(self):
        years = self.cleaned_data.get('useful_life_years')
        if years is not None and years <= 0:
            raise forms.ValidationError("Useful life must be at least 1 year.")
        return years


class AssetForm(forms.ModelForm):
    """
    ModelForm for creating and editing assets.

    Includes full field styling for Bootstrap 5 and customized validation.
    """

    class Meta:
        model = Asset
        fields = [
            'asset_name',
            'category',
            'brand',
            'model',
            'serial_number',
            'vendor',
            'purchase_cost',
            'purchase_date',
            'warranty_start',
            'warranty_end',
            'status',
            'location',
        ]
        widgets = {
            'asset_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. MacBook Pro 16"',
            }),
            'category': forms.Select(attrs={
                'class': 'form-select',
            }),
            'brand': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Apple',
            }),
            'model': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. M3 Max',
            }),
            'serial_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. C02X1234G567',
            }),
            'vendor': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Apple Authorized Reseller',
            }),
            'purchase_cost': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': 'e.g. 2499.00',
            }),
            'purchase_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'warranty_start': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'warranty_end': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'status': forms.Select(attrs={
                'class': 'form-select',
            }),
            'location': forms.Select(attrs={
                'class': 'form-select',
            }),
        }

    def clean_purchase_cost(self):
        cost = self.cleaned_data.get('purchase_cost')
        if cost is not None and cost < 0:
            raise forms.ValidationError("Purchase cost cannot be negative.")
        return cost

    def clean(self):
        cleaned_data = super().clean()
        w_start = cleaned_data.get('warranty_start')
        w_end = cleaned_data.get('warranty_end')

        if w_start and w_end and w_end < w_start:
            self.add_error('warranty_end', "Warranty end date cannot be earlier than warranty start date.")

        return cleaned_data
