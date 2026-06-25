from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel, UUIDModel
from apps.organizations.models import Department, Branch


class Employee(UUIDModel, TimeStampedModel):
    """
    Tracks corporate employee details, distinct from system account login properties.

    Architecture Decisions:
    ─────────────────────────────────────────────────────────────
    1. UUIDModel      - UUID primary key (non-guessable IDs in URLs).
    2. TimeStampedModel - Auto-tracked created_at / updated_at.
    3. No job_title   - 'designation' is the single source of truth.
    4. full_name      - Computed property; never stored in DB.
    5. db_index=True  - Added on searchable/filterable columns so
                        PostgreSQL can satisfy queries without full scans.
    """

    # ── Choices ──────────────────────────────────────────────
    EMPLOYMENT_TYPE_CHOICES = (
        ('Permanent', 'Permanent'),
        ('Contract', 'Contract'),
        ('Intern',   'Intern'),
    )

    STATUS_CHOICES = (
        ('Active',   'Active'),
        ('Inactive', 'Inactive'),
        ('Resigned', 'Resigned'),
    )

    # ── Identity ─────────────────────────────────────────────
    employee_id = models.CharField(
        max_length=50, unique=True, db_index=True,
        help_text="Human-readable staff number e.g. EMP-0001"
    )
    first_name  = models.CharField(max_length=150, db_index=True)
    last_name   = models.CharField(max_length=150, db_index=True)
    email       = models.EmailField(unique=True, db_index=True)
    phone       = models.CharField(max_length=50, blank=True)
    profile_photo = models.ImageField(
        upload_to='employee_photos/', null=True, blank=True
    )

    # ── Organisational ───────────────────────────────────────
    department  = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name='employees'
    )
    branch      = models.ForeignKey(
        Branch, on_delete=models.PROTECT, related_name='employees'
    )
    manager     = models.ForeignKey(
        'self', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='direct_reports'
    )
    user        = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='employee_profile'
    )

    # ── Position ─────────────────────────────────────────────
    designation     = models.CharField(max_length=150)
    employment_type = models.CharField(
        max_length=20, choices=EMPLOYMENT_TYPE_CHOICES, default='Permanent'
    )
    joining_date    = models.DateField()

    # ── Status ───────────────────────────────────────────────
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='Active', db_index=True
    )

    # ── Extra ────────────────────────────────────────────────
    notes = models.TextField(blank=True)

    # ── Meta ─────────────────────────────────────────────────
    class Meta:
        ordering = ['first_name', 'last_name']
        verbose_name = 'Employee'
        verbose_name_plural = 'Employees'

    # ── Properties ───────────────────────────────────────────
    @property
    def full_name(self) -> str:
        """Computed full name — not stored in the database."""
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.full_name} ({self.employee_id})"
