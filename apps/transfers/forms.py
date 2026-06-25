from django import forms
from apps.assets.models import Asset
from apps.employees.models import Employee


class TransferForm(forms.Form):
    """
    Form for initiating an asset transfer.

    Design decisions:
    - asset queryset limited to 'Assigned' assets only.
    - from_employee is auto-populated via AJAX when asset is selected,
      but still validated server-side.
    - to_employee queryset limited to 'Active' employees.
    - clean() enforces from != to at form level.
    """

    asset = forms.ModelChoiceField(
        queryset=Asset.objects.filter(status='Assigned'),
        empty_label="— Select an assigned asset —",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'id_asset',
        }),
        help_text="Only assets currently assigned to an employee are shown."
    )

    from_employee = forms.ModelChoiceField(
        queryset=Employee.objects.filter(status='Active'),
        empty_label="— Current custodian (auto-filled) —",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'id_from_employee',
        }),
        help_text="The employee who currently holds this asset."
    )

    to_employee = forms.ModelChoiceField(
        queryset=Employee.objects.filter(status='Active'),
        empty_label="— Select receiving employee —",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'id_to_employee',
        }),
        help_text="The employee who will receive this asset."
    )

    transfer_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
        }),
        help_text="Date the transfer takes effect."
    )

    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Optional transfer remarks...',
        }),
    )

    def clean(self):
        cleaned_data = super().clean()
        from_emp = cleaned_data.get('from_employee')
        to_emp = cleaned_data.get('to_employee')

        if from_emp and to_emp and from_emp.id == to_emp.id:
            raise forms.ValidationError(
                "Source and destination employees cannot be the same."
            )

        return cleaned_data
