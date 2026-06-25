from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from apps.maintenance.models import MaintenanceTicket
from apps.assets.models import Asset

User = get_user_model()


class RaiseTicketForm(forms.ModelForm):
    """
    Form used to raise a new maintenance ticket.
    """
    asset = forms.ModelChoiceField(
        queryset=Asset.objects.none(),
        widget=forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'})
    )
    technician = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'})
    )

    class Meta:
        model = MaintenanceTicket
        fields = ['asset', 'issue_description', 'priority', 'technician']
        widgets = {
            'issue_description': forms.Textarea(attrs={
                'class': 'form-control form-control-sm',
                'rows': 4,
                'placeholder': 'Describe the maintenance issue...',
                'style': 'border-radius: 8px;'
            }),
            'priority': forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only allow assets that are not Disposed, Retired, or Lost, and are not soft-deleted
        self.fields['asset'].queryset = Asset.objects.exclude(status__in=['Disposed', 'Retired', 'Lost'])


class UpdateTicketForm(forms.ModelForm):
    """
    Form used to update details of an existing maintenance ticket.
    """
    technician = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'})
    )

    class Meta:
        model = MaintenanceTicket
        fields = ['issue_description', 'priority', 'technician', 'status']
        widgets = {
            'issue_description': forms.Textarea(attrs={
                'class': 'form-control form-control-sm',
                'rows': 4,
                'style': 'border-radius: 8px;'
            }),
            'priority': forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'}),
            'status': forms.Select(attrs={'class': 'form-select form-select-sm', 'style': 'border-radius: 8px;'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if self.instance and self.instance.status == 'Closed':
            raise ValidationError("Cannot modify a closed maintenance ticket.")
        return cleaned_data
