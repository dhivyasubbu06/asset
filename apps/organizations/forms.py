from django import forms
from apps.organizations.models import Organization, Branch, Department


class OrganizationForm(forms.ModelForm):
    class Meta:
        model = Organization
        fields = [
            'name', 
            'email', 
            'phone', 
            'address', 
            'logo', 
            'status', 
            'registration_number', 
            'tax_id'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Acme Corp'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'info@company.com'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 (555) 123-4567'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': '123 Main St, City, Country'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'registration_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'REG-12345'}),
            'tax_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'TAX-98765'}),
        }


class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ['name', 'location', 'timezone']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'London Branch'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'London, UK'}),
            'timezone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Europe/London'}),
        }


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ['name', 'branch', 'parent_department', 'cost_center_code']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Engineering'}),
            'branch': forms.Select(attrs={'class': 'form-select'}),
            'parent_department': forms.Select(attrs={'class': 'form-select'}),
            'cost_center_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ENG-001'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['parent_department'].required = False
        self.fields['parent_department'].empty_label = "--- No Parent (Root) ---"
        self.fields['parent_department'].widget.attrs['class'] = 'form-select'
        self.fields['branch'].widget.attrs['class'] = 'form-select'
