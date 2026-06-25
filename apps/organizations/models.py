from django.db import models
from apps.core.models import TimeStampedModel


class Organization(TimeStampedModel):
    """
    Core organization settings representing the single enterprise instance.
    """
    name = models.CharField(max_length=255, db_index=True)
    registration_number = models.CharField(max_length=100, blank=True)
    tax_id = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    logo = models.ImageField(upload_to='org_logos/', null=True, blank=True)
    status = models.CharField(
        max_length=20, 
        default='active', 
        choices=(('active', 'Active'), ('inactive', 'Inactive')), 
        db_index=True
    )

    def __str__(self):
        return self.name


class Branch(TimeStampedModel):
    """
    Physical branches or campuses belonging to the organization.
    """
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255, blank=True)
    timezone = models.CharField(max_length=100, default='UTC')

    def __str__(self):
        return f"{self.name} ({self.location})"


class Department(TimeStampedModel):
    """
    Corporate departments for cost centers and hierarchical grouping.
    """
    name = models.CharField(max_length=255)
    parent_department = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True, related_name='sub_departments'
    )
    cost_center_code = models.CharField(max_length=100, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='departments')

    def __str__(self):
        return f"{self.name} - {self.branch.name}"
