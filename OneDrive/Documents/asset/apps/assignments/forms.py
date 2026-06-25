from django import forms
from apps.assignments.models import Assignment
from apps.assets.models import Asset
from apps.employees.models import Employee
from datetime import date


class AssignmentForm(forms.ModelForm):
    """
    Form for issuing custody of an asset to an employee.
    Restricts the asset field to 'Available' assets.
    """

    class Meta:
        model = Assignment
        fields = [
            'asset',
            'employee',
            'assigned_date',
            'due_date',
            'remarks',
        ]
        widgets = {
            'asset': forms.Select(attrs={
                'class': 'form-select',
            }),
            'employee': forms.Select(attrs={
                'class': 'form-select',
            }),
            'assigned_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'due_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'remarks': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter checkout notes, asset condition, or setup info...',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter asset list to only include Available assets
        self.fields['asset'].queryset = Asset.objects.filter(status='Available', is_deleted=False)
        # Ensure employee queryset is active employees only (if status exists)
        if hasattr(Employee, 'status'):
            self.fields['employee'].queryset = Employee.objects.filter(status='Active')
        # Default assigned_date to today
        self.fields['assigned_date'].initial = date.today()

    def clean(self):
        cleaned_data = super().clean()
        assigned_date = cleaned_data.get('assigned_date')
        due_date = cleaned_data.get('due_date')

        if assigned_date and due_date and due_date < assigned_date:
            self.add_error('due_date', "Due date cannot be earlier than assigned date.")

        return cleaned_data


class ReturnAssetForm(forms.Form):
    """
    Form for returning an asset from custody.
    """
    return_date = forms.DateField(
        initial=date.today,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        })
    )
    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Enter remarks about asset condition upon return...',
        })
    )

    def __init__(self, *args, **kwargs):
        self.assignment = kwargs.pop('assignment', None)
        super().__init__(*args, **kwargs)

    def clean_return_date(self):
        ret_date = self.cleaned_data.get('return_date')
        if self.assignment and ret_date and ret_date < self.assignment.assigned_date:
            raise forms.ValidationError("Return date cannot be earlier than the assignment date.")
        return ret_date
