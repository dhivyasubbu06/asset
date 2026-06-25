"""
apps/accounts/urls.py

URL Routing for the Accounts Module.

All URLs are namespaced under 'accounts' (set in config/urls.py as:
    path('accounts/', include(('apps.accounts.urls', 'accounts'), namespace='accounts'))

So in templates and reverse() calls:
    {% url 'accounts:login' %}
    reverse('accounts:profile')
"""

from django.urls import path
from apps.accounts import views

# app_name lets us use the namespace even without declaring it in include().
app_name = "accounts"

urlpatterns = [
    # ── Authentication ────────────────────────────────────────────────────────
    path("login/",  views.login_view,  name="login"),
    path("logout/", views.logout_view, name="logout"),

    # ── Profile ───────────────────────────────────────────────────────────────
    path("profile/",         views.profile_view,         name="profile"),
    path("change-password/", views.change_password_view, name="change_password"),

    # ── User Management (Admin) ───────────────────────────────────────────────
    path("users/",                        views.user_management_view,   name="user_management"),
    path("users/create/",                 views.user_create_view,        name="user_create"),
    path("users/<int:pk>/",               views.user_detail_view,        name="user_detail"),
    path("users/<int:pk>/toggle-active/", views.user_toggle_active_view, name="user_toggle_active"),

    # ── Password Reset (4-step flow) ──────────────────────────────────────────
    # Step 1: Enter email.
    path(
        "password-reset/",
        views.CustomPasswordResetView.as_view(),
        name="password_reset",
    ),
    # Step 2: "Check your inbox" confirmation.
    path(
        "password-reset/done/",
        views.CustomPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    # Step 3: Set new password (link from email; uidb64 + token in URL).
    path(
        "password-reset/confirm/<uidb64>/<token>/",
        views.CustomPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    # Step 4: "Password changed successfully" confirmation.
    path(
        "password-reset/complete/",
        views.CustomPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]
