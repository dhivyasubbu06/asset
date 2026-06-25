"""
apps/accounts/decorators.py

Role-Based Access Control (RBAC) Decorators.

WHY decorators instead of if-statements in views?
──────────────────────────────────────────────────
• DRY – Write the role check once, apply it anywhere with @require_role(...)
• Readable – the intent is declared at the top of the view function.
• Composable – stack multiple decorators when needed.
• Testable – test the decorator independently of the view logic.

SOLID – Single Responsibility:
  Each decorator does exactly one thing: gate access by role.
"""

from functools import wraps                           # Preserves original function metadata.
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.contrib import messages
from django.utils.translation import gettext_lazy as _


def require_role(*role_codes: str):
    """
    Decorator factory that restricts a view to users whose role
    matches any of the provided role_codes.

    USAGE:
        @require_role("SUPER_ADMIN", "ORG_ADMIN")
        def my_view(request):
            ...

    HOW IT WORKS:
        1. The outer function (require_role) receives the role_codes tuple.
        2. It returns 'decorator', a function that wraps a view.
        3. 'wrapper' is the actual function called instead of the view.
           It checks the role and either runs the view or redirects.

    Args:
        *role_codes: One or more role code strings (e.g. "SUPER_ADMIN").

    Returns:
        A decorator function.
    """

    def decorator(view_func):
        # @login_required ensures anonymous users are redirected to login
        # before we even check the role.
        @login_required
        @wraps(view_func)   # Copies __name__, __doc__ etc. from view_func to wrapper.
        def wrapper(request, *args, **kwargs):
            # has_role() is defined on our custom User model in models.py.
            if not request.user.has_role(*role_codes):
                # Add a flash message so the user knows why they were redirected.
                messages.error(
                    request,
                    _("You do not have permission to access that page."),
                )
                # Redirect to the dashboard rather than showing a blank 403 page.
                return redirect("dashboard:dashboard")

            # All checks passed – run the original view.
            return view_func(request, *args, **kwargs)

        return wrapper
    return decorator


# ─────────────────────────────────────────────────────────────────────────────
# Convenience shorthand decorators for common role combinations
# ─────────────────────────────────────────────────────────────────────────────

def admin_required(view_func):
    """Requires SUPER_ADMIN or ORG_ADMIN role."""
    return require_role("SUPER_ADMIN", "ORG_ADMIN")(view_func)


def asset_manager_required(view_func):
    """Requires SUPER_ADMIN, ORG_ADMIN, or ASSET_MANAGER role."""
    return require_role("SUPER_ADMIN", "ORG_ADMIN", "ASSET_MANAGER")(view_func)


def management_required(view_func):
    """Requires SUPER_ADMIN, ORG_ADMIN, or MANAGEMENT role."""
    return require_role("SUPER_ADMIN", "ORG_ADMIN", "MANAGEMENT")(view_func)
