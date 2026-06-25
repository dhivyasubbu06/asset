"""
apps/accounts/models.py

Authentication Models for SAMS.

Design Decisions:
  1. AbstractBaseUser  – gives us a blank slate: just password hashing
     and session token management. We define every other field ourselves.
  2. PermissionsMixin  – wires in Django's group / permission system
     (is_superuser, groups, user_permissions) without re-implementing it.
  3. Explicit Role model – storing roles in the DB (not just in code)
     lets administrators add/edit roles via Django Admin without
     touching source code or running migrations.
  4. Profile model – separates identity (User: email/password) from
     personal metadata (Profile: phone, avatar, preferences).  This keeps
     the User table small and fast for authentication queries.

SOLID Principles Applied:
  - Single Responsibility : each model has one clear purpose.
  - Open/Closed           : add new role capabilities by extending Role,
                            not by modifying User.
  - Liskov Substitution   : User replaces Django's built-in User everywhere.
  - Interface Segregation : lightweight User table; extra data in Profile.
  - Dependency Inversion  : views depend on the User abstraction,
                            not a concrete implementation detail.
"""

from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.accounts.managers import UserManager


# ─────────────────────────────────────────────────────────────────────────────
# Role
# ─────────────────────────────────────────────────────────────────────────────

class Role(TimeStampedModel):
    """
    Represents a system-defined or administrator-defined access role.

    WHY a separate model instead of a simple CharField?
    ────────────────────────────────────────────────────
    • Roles can be created/renamed by admins without code changes.
    • We can attach extra metadata (description, is_system_role).
    • Each Role can map to one or more Django Permission groups,
      giving us fine-grained RBAC on top of Django's built-in system.

    Predefined system role codes (used throughout views/decorators):
        SUPER_ADMIN     – unrestricted system access
        ORG_ADMIN       – manages the organisation settings
        ASSET_MANAGER   – creates/modifies assets and assignments
        MANAGEMENT      – read-only analytics and reports
        EMPLOYEE        – view own asset assignments only
    """

    # Short, machine-readable code stored in code (e.g. "ASSET_MANAGER").
    # Kept uppercase by convention; unique so code can be used as a lookup key.
    code = models.CharField(
        max_length=50,
        unique=True,
        help_text=_("Short identifier used in code (e.g. SUPER_ADMIN, EMPLOYEE)."),
    )

    # Human-readable display name shown in the UI.
    name = models.CharField(max_length=100)

    # Optional explanation shown to administrators in the Django Admin panel.
    description = models.TextField(blank=True)

    # Flags system-seed roles so they cannot be deleted accidentally
    # via the admin panel (enforced in admin.py).
    is_system_role = models.BooleanField(
        default=False,
        help_text=_("System roles cannot be deleted via the admin interface."),
    )

    class Meta:
        verbose_name = _("Role")
        verbose_name_plural = _("Roles")
        ordering = ["name"]

    def __str__(self) -> str:
        # Displays as "Asset Manager (ASSET_MANAGER)" in Django Admin dropdowns.
        return f"{self.name} ({self.code})"


# ─────────────────────────────────────────────────────────────────────────────
# User
# ─────────────────────────────────────────────────────────────────────────────

class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """
    Custom SAMS User model that replaces Django's built-in User.

    AbstractBaseUser provides:
      • password field + hashing helpers
      • last_login field
      • get_session_auth_hash(), authenticate(), set_password()

    PermissionsMixin provides:
      • is_superuser            – full DB-level bypass of permission checks
      • groups (M2M)            – attach Django permission Groups
      • user_permissions (M2M)  – attach individual Django Permissions
      • has_perm(), has_module_perms()

    TimeStampedModel provides:
      • created_at, updated_at  – auto-set timestamps

    KEY FIELD: USERNAME_FIELD = "email"
      Django uses this to locate the user during authentication.
      The email field below must therefore be unique.
    """

    # ── Core identity ────────────────────────────────────────────────────────

    email = models.EmailField(
        _("email address"),
        unique=True,
        help_text=_("Used as the primary login identifier."),
    )

    # first_name / last_name are standard personal data fields.
    first_name = models.CharField(_("first name"), max_length=150, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)

    # ── Role (FK to Role table) ───────────────────────────────────────────────

    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,   # When a role is deleted, users keep their account
        null=True,
        blank=True,
        related_name="users",
        help_text=_("The access role assigned to this user."),
    )

    # ── Account Status Flags ──────────────────────────────────────────────────

    # is_active=False soft-deletes the account; the user cannot log in
    # but their foreign-key relationships are preserved.
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts."
        ),
    )

    # is_staff controls access to the Django /admin/ interface.
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the admin site."),
    )

    # date_joined records account creation time for auditing/reporting.
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)

    # ── Manager ───────────────────────────────────────────────────────────────

    # Point Django to our custom manager so create_user / create_superuser work.
    objects = UserManager()

    # ── Auth Configuration ────────────────────────────────────────────────────

    # Tell Django to use email as the login field instead of username.
    USERNAME_FIELD = "email"

    # REQUIRED_FIELDS lists the fields prompted by `createsuperuser` (besides
    # USERNAME_FIELD and password). We want first/last name at creation time.
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = _("User")
        verbose_name_plural = _("Users")
        ordering = ["-date_joined"]

    # ── Helper Properties ─────────────────────────────────────────────────────

    @property
    def full_name(self) -> str:
        """
        Returns a formatted display name.
        Falls back to email if no first/last name set.
        Used in templates: {{ user.full_name }}
        """
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.email

    @property
    def role_code(self) -> str | None:
        """
        Convenience property to avoid role.code null-checks in templates.
        Returns the role code string (e.g. 'ASSET_MANAGER') or None.
        """
        return self.role.code if self.role else None

    # ── Role Checks (RBAC helper methods) ────────────────────────────────────

    def has_role(self, *role_codes: str) -> bool:
        """
        Returns True if the user's role matches ANY of the provided codes.

        Usage in views:
            if request.user.has_role('SUPER_ADMIN', 'ORG_ADMIN'):
                ...

        This is more readable than checking request.user.role.code everywhere.
        """
        if self.is_superuser:
            return True
        return self.role_code in role_codes

    def is_super_admin(self) -> bool:
        return self.has_role("SUPER_ADMIN")

    def is_org_admin(self) -> bool:
        return self.has_role("ORG_ADMIN")

    def is_asset_manager(self) -> bool:
        return self.has_role("ASSET_MANAGER")

    def is_management(self) -> bool:
        return self.has_role("MANAGEMENT")

    def is_employee_role(self) -> bool:
        return self.has_role("EMPLOYEE")

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}>"


# ─────────────────────────────────────────────────────────────────────────────
# Profile
# ─────────────────────────────────────────────────────────────────────────────

class Profile(TimeStampedModel):
    """
    Extends User with personal metadata and preferences.

    WHY separate from User?
    ────────────────────────
    • Authentication queries only need email + password hash.
      Joining the Profile table every time would waste I/O.
    • Different teams may own User vs Profile data.
    • Makes it easy to delete profile data (GDPR right-to-erasure)
      while keeping the audit trail on User.

    OneToOneField + related_name='profile' means we access it as:
        request.user.profile.phone_number
    """

    # OneToOneField ensures exactly one Profile row per User row.
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,     # Deleting the User also deletes their Profile.
        related_name="profile",
        verbose_name=_("user"),
    )

    # User avatar stored as a URL (cloud storage path or static URL).
    avatar = models.ImageField(
        upload_to="avatars/",          # Files land in MEDIA_ROOT/avatars/
        null=True,
        blank=True,
        verbose_name=_("avatar"),
    )

    phone_number = models.CharField(max_length=30, blank=True)

    # bio is displayed on the user's profile page.
    bio = models.TextField(blank=True)

    # UI preference stored per-user so the theme persists across sessions.
    dark_mode = models.BooleanField(default=False)

    class Meta:
        verbose_name = _("Profile")
        verbose_name_plural = _("Profiles")

    def __str__(self) -> str:
        return f"Profile – {self.user.email}"
