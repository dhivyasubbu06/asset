from django import forms
from apps.employees.models import Employee
from apps.organizations.models import Department, Branch


class EmployeeForm(forms.ModelForm):
    """
    ModelForm for creating and editing employees.

    Uses ModelForm so Django auto-validates field types
    (e.g. unique email, valid date) without duplicating rules.

    Widgets are explicitly set to inject Bootstrap 5 classes so
    the templates stay clean (no per-field class juggling in HTML).
    """

    class Meta:
        model  = Employee
        fields = [
            'employee_id',
            'first_name',
            'last_name',
            'email',
            'phone',
            'department',
            'branch',
            'designation',
            'employment_type',
            'joining_date',
            'status',
            'manager',
            'profile_photo',
            'notes',
        ]
        widgets = {
            'employee_id':     forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'EMP-0001',
            }),
            'first_name':      forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'John',
            }),
            'last_name':       forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Doe',
            }),
            'email':           forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'john.doe@company.com',
            }),
            'phone':           forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '+1 (555) 0100',
            }),
            'department':      forms.Select(attrs={'class': 'form-select'}),
            'branch':          forms.Select(attrs={'class': 'form-select'}),
            'designation':     forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Senior Software Engineer',
            }),
            'employment_type': forms.Select(attrs={'class': 'form-select'}),
            'joining_date':    forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'status':          forms.Select(attrs={'class': 'form-select'}),
            'manager':         forms.Select(attrs={'class': 'form-select'}),
            'profile_photo':   forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'notes':           forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Any additional notes about this employee…',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Manager field: only show current active employees and allow empty
        self.fields['manager'].queryset = Employee.objects.filter(
            status='Active'
        ).order_by('first_name', 'last_name')
        self.fields['manager'].required = False
        self.fields['manager'].empty_label = '— No Manager —'
        self.fields['notes'].required = False
        self.fields['phone'].required = False
        self.fields['profile_photo'].required = False
