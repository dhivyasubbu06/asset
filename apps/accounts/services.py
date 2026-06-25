"""
apps/accounts/services.py

Business Logic Layer — Write Operations for Accounts.

WHY a service layer?
─────────────────────
Views should only handle HTTP concerns (request parsing, response rendering).
Models should only define schema and field relationships.
Everything in between — business rules, transactions, side effects — lives here.

This means:
  • Services are independently testable without HTTP context.
  • If we later move to an API (DRF), the same services power it.
  • One bug-fix location: if create_user() is wrong, fix it once here.

SOLID – Single Responsibility:
    Each function does ONE operation: create, update, or delete a record.

Every service function:
  • Uses keyword-only arguments (*) to prevent positional argument bugs.
  • Is wrapped in @transaction.atomic so all DB writes succeed together
    or roll back entirely — no partial saves.
"""

from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Profile, Role

# get_user_model() returns the active AUTH_USER_MODEL (our custom User).
# Using it instead of importing User directly avoids circular import issues.
User = get_user_model()


# ─────────────────────────────────────────────────────────────────────────────
# User Creation
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def create_user(
    *,
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    role_code: str | None = None,
    is_staff: bool = False,
) -> User:
    """
    Creates a new User account and automatically provisions a linked Profile.

    The Profile is created in the same atomic transaction so we never
    have a User without a Profile — a broken state that would cause
    AttributeError in templates that reference request.user.profile.

    Args:
        email       : Unique email address (acts as login identifier).
        password    : Plain-text password — hashed inside create_user().
        first_name  : Optional first name.
        last_name   : Optional last name.
        role_code   : Optional role code string (e.g. "ASSET_MANAGER").
                      If None, the user is created with no role.
        is_staff    : Whether the user can access Django Admin.

    Returns:
        User: The freshly created User instance.

    Raises:
        Role.DoesNotExist : If role_code is provided but not found in the DB.
        ValueError        : If email is empty (raised by UserManager).
    """

    # Resolve the Role FK before creating the user.
    role = None
    if role_code:
        # This raises Role.DoesNotExist if the code is wrong — intentional.
        # The caller (view/admin) should validate role_code before calling.
        role = Role.objects.get(code=role_code)

    # Use our custom manager's create_user() method, which:
    #   • normalises the email domain to lowercase
    #   • hashes the password via set_password()
    #   • calls user.save()
    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        role=role,
        is_staff=is_staff,
    )

    # Automatically create an empty Profile for the new user.
    # get_or_create is used defensively in case a signal already created one.
    Profile.objects.get_or_create(user=user)

    return user


# ─────────────────────────────────────────────────────────────────────────────
# Profile Updates
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def update_user_profile(
    *,
    user: User,
    phone_number: str | None = None,
    bio: str | None = None,
    dark_mode: bool | None = None,
    avatar=None,                        # Accepts an InMemoryUploadedFile from a form.
) -> Profile:
    """
    Updates the personal metadata fields on the user's Profile.

    Uses None as the sentinel value: if a caller passes None for a field,
    that field is left unchanged. This allows partial updates without
    overwriting unrelated fields.

    Args:
        user         : The User whose Profile to update.
        phone_number : New phone number (or None to leave unchanged).
        bio          : New bio text (or None to leave unchanged).
        dark_mode    : New theme preference (or None to leave unchanged).
        avatar       : New avatar image file (or None to leave unchanged).

    Returns:
        Profile: The updated Profile instance.
    """

    # get_or_create handles the edge case where Profile was never provisioned.
    profile, _ = Profile.objects.get_or_create(user=user)

    if phone_number is not None:
        profile.phone_number = phone_number
    if bio is not None:
        profile.bio = bio
    if dark_mode is not None:
        profile.dark_mode = dark_mode
    if avatar is not None:
        profile.avatar = avatar

    # save() only writes fields that changed (update_fields would be faster
    # at scale, but for a single-user profile save() is fine).
    profile.save()
    return profile


@transaction.atomic
def update_user_info(
    *,
    user: User,
    first_name: str | None = None,
    last_name: str | None = None,
) -> User:
    """
    Updates the User's own name fields.
    Email changes are intentionally NOT supported here
    (they require a separate email-verification flow).
    """
    if first_name is not None:
        user.first_name = first_name
    if last_name is not None:
        user.last_name = last_name
    user.save()
    return user


# ─────────────────────────────────────────────────────────────────────────────
# Role Assignment
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def assign_role(*, user: User, role_code: str) -> User:
    """
    Reassigns a User to a different Role.

    This is a privileged operation: only ORG_ADMIN / SUPER_ADMIN should
    call it (enforced in the view via the @admin_required decorator).

    Args:
        user      : The target User whose role will change.
        role_code : The code of the new role to assign.

    Returns:
        User: The updated User instance.

    Raises:
        Role.DoesNotExist: If no Role with the given code exists.
    """
    role = Role.objects.get(code=role_code)
    user.role = role
    user.save(update_fields=["role", "updated_at"])
    return user


# ─────────────────────────────────────────────────────────────────────────────
# User Deactivation / Reactivation
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def deactivate_user(*, user: User, requesting_user: User) -> User:
    """
    Soft-deletes a user by setting is_active=False.

    WHY not hard-delete?
      Foreign keys across Assignments, AuditLogs, etc. would be
      orphaned or cascade-deleted, destroying the audit trail.
      Soft-delete keeps data integrity while blocking login.

    Args:
        user            : The User to deactivate.
        requesting_user : The admin performing the action (for audit log context).

    Raises:
        ValueError: If an admin tries to deactivate their own account.
    """
    if user == requesting_user:
        raise ValueError(_("You cannot deactivate your own account."))

    user.is_active = False
    user.save(update_fields=["is_active", "updated_at"])
    return user


@transaction.atomic
def reactivate_user(*, user: User) -> User:
    """
    Re-enables a previously deactivated user account.
    """
    user.is_active = True
    user.save(update_fields=["is_active", "updated_at"])
    return user
