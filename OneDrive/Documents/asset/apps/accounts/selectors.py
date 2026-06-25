"""
apps/accounts/selectors.py

Read-Only Query Layer for Accounts.

WHY a selector layer?
──────────────────────
Database reads have different optimisation concerns from writes:
  • We must avoid N+1 queries (solved with select_related / prefetch_related).
  • We may want to return QuerySets (lazy) or dicts (for JSON responses).
  • Query complexity belongs here, not polluting views or templates.

All selectors:
  • Accept keyword-only arguments (*) for clarity at call sites.
  • Return typed QuerySets or Python primitives — never raw SQL.
  • Never mutate data (no .save(), .update(), .delete()).
"""

from django.db.models import QuerySet, Count
from django.contrib.auth import get_user_model

from apps.accounts.models import Profile, Role

User = get_user_model()


# ─────────────────────────────────────────────────────────────────────────────
# User Selectors
# ─────────────────────────────────────────────────────────────────────────────

def get_active_users() -> QuerySet:
    """
    Returns all active users with their role and profile pre-fetched.

    select_related("role", "profile"):
      Performs a SQL JOIN instead of separate queries for each user's
      role and profile. For a list of 100 users this reduces DB round-trips
      from ~201 (1 + 100 roles + 100 profiles) to just 1.
    """
    return (
        User.objects.filter(is_active=True)
        .select_related("role", "profile")
        .order_by("first_name", "last_name")
    )


def get_user_by_email(*, email: str) -> User | None:
    """
    Looks up a single user by email.
    Returns None if not found (instead of raising an exception)
    so callers can handle the missing-user case gracefully.
    """
    return User.objects.filter(email=email).select_related("role", "profile").first()


def get_user_by_id(*, user_id: int) -> User | None:
    """
    Looks up a single user by primary key.
    """
    return User.objects.filter(id=user_id).select_related("role", "profile").first()


def get_users_by_role(*, role_code: str) -> QuerySet:
    """
    Retrieves active users filtered by a specific role code.

    Args:
        role_code: e.g. "ASSET_MANAGER", "EMPLOYEE"

    Returns:
        QuerySet of Users with that role, or an empty QuerySet.
    """
    return (
        User.objects.filter(role__code=role_code, is_active=True)
        .select_related("role", "profile")
        .order_by("first_name", "last_name")
    )


def get_all_users_for_admin() -> QuerySet:
    """
    Returns ALL users (active and inactive) for the admin user management page.
    Admins need to see deactivated accounts to reactivate them.
    """
    return (
        User.objects.all()
        .select_related("role", "profile")
        .order_by("-date_joined")
    )


# ─────────────────────────────────────────────────────────────────────────────
# Role Selectors
# ─────────────────────────────────────────────────────────────────────────────

def get_all_roles() -> QuerySet:
    """
    Returns all Roles ordered alphabetically.
    Used to populate dropdowns in forms and admin pages.
    """
    return Role.objects.all().order_by("name")


def get_role_by_code(*, code: str) -> Role | None:
    """
    Fetches a Role by its machine-readable code.
    Returns None if not found.
    """
    return Role.objects.filter(code=code).first()


def get_user_role_counts() -> list[dict]:
    """
    Aggregates active user counts grouped by role.
    Returns a list of dictionaries with 'role__name' and 'count' keys.
    """
    # Group users by role__name and count how many users have that role
    return list(
        User.objects.values("role__name")
        .annotate(count=Count("id"))
        .order_by("role__name")
    )


# ─────────────────────────────────────────────────────────────────────────────
# Profile Selectors
# ─────────────────────────────────────────────────────────────────────────────

def get_profile_for_user(*, user: User) -> Profile | None:
    """
    Fetches the Profile for a given User.
    Returns None if the profile was never created
    (should not happen in practice as services.create_user always creates one).
    """
    return Profile.objects.filter(user=user).first()
