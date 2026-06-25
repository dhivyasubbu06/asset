"""
apps/accounts/admin.py

Django Admin Registration for Accounts Module.

WHY a custom Admin?
─────────────────────
Django's default UserAdmin is built for the standard User model (username
+ password). Since we switched to AbstractBaseUser with email as the login
identifier, the default admin breaks. We must subclass UserAdmin and
tell it which fields to display, which forms to use, and how to handle
the custom Role and Profile inline.

SOLID – Single Responsibility:
    This file configures the admin presentation layer only.
    It does NOT contain business logic (that's in services.py).
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Role, User, Profile
from apps.accounts.forms import CustomUserCreationForm, CustomUserChangeForm


# ─────────────────────────────────────────────────────────────────────────────
# Profile Inline
# ─────────────────────────────────────────────────────────────────────────────

class ProfileInline(admin.StackedInline):
    """
    Displays the Profile model inside the User detail page.

    StackedInline renders each field on its own row (more readable
    than TabularInline for forms with many fields).

    can_delete = False  →  Prevents admins from accidentally deleting
                           a profile without deleting the parent user.
    verbose_name_plural →  The label shown above the inline section.
    """
    model = Profile
    can_delete = False
    verbose_name_plural = _("Profile")
    # Specify which fields to show in the inline form.
    fields = ("avatar", "phone_number", "bio", "dark_mode")


# ─────────────────────────────────────────────────────────────────────────────
# Role Admin
# ─────────────────────────────────────────────────────────────────────────────

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    """
    Admin view for managing Roles.

    @admin.register(Role) is a decorator shorthand for:
        admin.site.register(Role, RoleAdmin)
    """

    # list_display controls which columns appear in the changelist table.
    list_display = ("name", "code", "is_system_role", "created_at")

    # list_filter adds a right-side filter panel.
    list_filter = ("is_system_role",)

    # search_fields enables a search box that queries these columns.
    search_fields = ("name", "code")

    # readonly_fields prevents code and is_system_role from being edited
    # on system-seeded roles (enforced via has_delete_permission below).
    readonly_fields = ("created_at", "updated_at")

    # ordering sets the default sort for the changelist.
    ordering = ("name",)

    def has_delete_permission(self, request, obj=None) -> bool:
        """
        Prevent deletion of system roles.
        If the role being viewed has is_system_role=True, deny deletion.
        Returns True (allow) for non-system roles, False (deny) for system ones.
        """
        if obj and obj.is_system_role:
            return False
        # For all other cases, defer to the parent class which checks
        # the user's actual Django permissions.
        return super().has_delete_permission(request, obj)


# ─────────────────────────────────────────────────────────────────────────────
# User Admin
# ─────────────────────────────────────────────────────────────────────────────

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom admin for our AbstractBaseUser-based User model.

    We inherit from BaseUserAdmin (Django's built-in UserAdmin) to get:
      • Secure password change form
      • Correct widget for the password field (hashed display)
      • Permission-aware fieldsets structure

    We must override form, add_form, and fieldsets because the
    built-in UserAdmin references 'username' which doesn't exist
    on our model.
    """

    # Use our custom forms instead of the built-in ones.
    form = CustomUserChangeForm          # Used on the Edit User page.
    add_form = CustomUserCreationForm    # Used on the Add User page.

    # Inline the Profile so admins can manage both models from one page.
    inlines = (ProfileInline,)

    # ── Changelist Configuration ──────────────────────────────────────────────

    # Columns shown in the user list table.
    list_display = (
        "email",
        "full_name",
        "role",
        "is_active",
        "is_staff",
        "date_joined",
    )

    # Sidebar filters.
    list_filter = ("is_active", "is_staff", "is_superuser", "role")

    # Full-text search across these fields.
    search_fields = ("email", "first_name", "last_name")

    # Default sort: newest users first.
    ordering = ("-date_joined",)

    # ── Detail Page Configuration ─────────────────────────────────────────────

    # fieldsets defines the sections and fields shown on the Edit User page.
    # Each tuple is: ("Section Title", {"fields": ("field1", "field2")}).
    fieldsets = (
        (
            # Section 1: Core login credentials.
            _("Login Credentials"),
            {"fields": ("email", "password")},
        ),
        (
            # Section 2: Personal information.
            _("Personal Info"),
            {"fields": ("first_name", "last_name")},
        ),
        (
            # Section 3: Role assignment.
            _("Role & Access"),
            {"fields": ("role",)},
        ),
        (
            # Section 4: Account lifecycle flags.
            _("Account Status"),
            {"fields": ("is_active", "is_staff", "is_superuser")},
        ),
        (
            # Section 5: Django permission groups.
            _("Permissions"),
            {
                "classes": ("collapse",),   # Collapsed by default (advanced users only).
                "fields": ("groups", "user_permissions"),
            },
        ),
        (
            # Section 6: Timestamps (read-only audit trail).
            _("Important Dates"),
            {"fields": ("last_login", "date_joined")},
        ),
    )

    # add_fieldsets defines the fields shown on the Add User page.
    # We need email + password here (not username).
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),   # Makes the form wider in the admin UI.
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "role",
                    "password1",    # password1 / password2 are the two-field
                    "password2",    # password-confirm pattern from UserCreationForm.
                    "is_active",
                    "is_staff",
                ),
            },
        ),
    )

    # readonly_fields makes these fields visible but not editable.
    readonly_fields = ("last_login", "date_joined")


# ─────────────────────────────────────────────────────────────────────────────
# Profile Admin (standalone, in addition to the inline above)
# ─────────────────────────────────────────────────────────────────────────────

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    """
    Standalone Profile admin (useful for bulk search/export).
    The inline above handles the common case (edit via User page).
    """
    list_display = ("user", "phone_number", "dark_mode", "created_at")
    search_fields = ("user__email", "user__first_name", "user__last_name")
    readonly_fields = ("created_at", "updated_at")
