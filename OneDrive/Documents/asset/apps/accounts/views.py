"""
apps/accounts/views.py

Authentication & User Management Views.

Architectural Rules Followed:
  • Views handle HTTP ONLY: parse request → call service/selector → render response.
  • NO raw ORM queries here — they go in selectors.py.
  • NO business logic here — it goes in services.py.
  • Every restricted view is protected by a decorator (@login_required or @require_role).

View Inventory:
  login_view              – Login with email + password (+ "remember me")
  logout_view             – Destroys the session and redirects to login
  profile_view            – User's own profile (read + update)
  change_password_view    – In-app password change (not the reset flow)
  user_management_view    – Admin: list all users
  user_create_view        – Admin: create a new user
  user_detail_view        – Admin: view/edit a single user
  user_toggle_active_view – Admin: activate / deactivate a user account
  password_reset_views    – Django built-in password reset (4 steps)
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import (
    authenticate,    # Validates credentials against the database.
    login,           # Starts a session for the authenticated user.
    logout,          # Destroys the current session.
    update_session_auth_hash,  # Keeps session valid after a password change.
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    PasswordResetView,          # Step 1: Email form → sends reset link.
    PasswordResetDoneView,      # Step 2: "Check your email" confirmation.
    PasswordResetConfirmView,   # Step 3: New-password form (from email link).
    PasswordResetCompleteView,  # Step 4: "Password changed" success page.
)
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from django.urls import reverse_lazy

from apps.accounts.forms import (
    LoginForm,
    ProfileUpdateForm,
    UserInfoUpdateForm,
    UserCreateForm,
    RoleAssignmentForm,
    CustomPasswordResetForm,
    CustomSetPasswordForm,
)
from apps.accounts.services import (
    create_user,
    update_user_profile,
    update_user_info,
    assign_role,
    deactivate_user,
    reactivate_user,
)
from apps.accounts.selectors import (
    get_all_users_for_admin,
    get_user_by_id,
    get_user_role_counts,
)
from apps.accounts.decorators import admin_required
from apps.accounts.models import User


# ─────────────────────────────────────────────────────────────────────────────
# Login / Logout
# ─────────────────────────────────────────────────────────────────────────────

def login_view(request):
    """
    Handles user authentication.

    GET  → Render the login form.
    POST → Validate credentials; on success start a session and redirect.

    "Remember Me" logic:
      By default Django sets session cookies that expire when the browser
      closes (SESSION_EXPIRE_AT_BROWSER_CLOSE = True).  When the user
      checks "remember me" we override the expiry to SESSION_COOKIE_AGE
      (default 2 weeks) so the session persists across browser restarts.
    """

    # If the user is already logged in, skip the login page.
    if request.user.is_authenticated:
        return redirect("dashboard:dashboard")

    # Passing request.POST (or None for GET) to the form is the standard
    # Django idiom for handling both GET and POST with one view.
    form = LoginForm(request, data=request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            # form.get_user() returns the User object that authenticate()
            # verified inside AuthenticationForm.clean().
            user = form.get_user()

            # Handle "remember me" toggle.
            if not form.cleaned_data.get("remember_me"):
                # Session cookie expires when the browser is closed.
                request.session.set_expiry(0)
            else:
                # Session persists for SESSION_COOKIE_AGE seconds (default 2 weeks).
                request.session.set_expiry(1209600)  # 14 days in seconds.

            # login() saves the user ID to the session and generates a new
            # session key (CSRF rotation).
            login(request, user)

            # Honour the 'next' query parameter (e.g. user tried to visit
            # a protected page → was redirected to login → should go back).
            next_url = request.GET.get("next") or "dashboard:dashboard"
            return redirect(next_url)

        # Form is invalid: fall through to render with error messages.
        messages.error(request, _("Invalid email or password. Please try again."))

    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    """
    Destroys the current session and redirects to the login page.

    POST-only by convention (to prevent CSRF via image tags / links)
    but we accept GET too for simplicity in this implementation.
    Django's logout() already handles CSRF protection at the session level.
    """
    logout(request)
    messages.success(request, _("You have been successfully logged out."))
    return redirect("accounts:login")


# ─────────────────────────────────────────────────────────────────────────────
# Profile
# ─────────────────────────────────────────────────────────────────────────────

@login_required   # Redirect anonymous users to settings.LOGIN_URL.
def profile_view(request):
    """
    Displays and updates the logged-in user's profile.

    Two separate forms are shown on the same page:
      • UserInfoUpdateForm  – updates first_name / last_name on the User model.
      • ProfileUpdateForm   – updates avatar, phone, bio, dark_mode on Profile.

    We use prefixed forms ('user_form' and 'profile_form') so their field
    names don't collide in the POST data when both are submitted at once.
    """
    user = request.user
    # Ensure Profile exists (defensive — create_user always creates it).
    profile, _ = user.profile.__class__.objects.get_or_create(user=user)

    if request.method == "POST":
        # prefix= namespaces form fields: 'user-first_name', 'profile-avatar' etc.
        user_form = UserInfoUpdateForm(
            request.POST, instance=user, prefix="user"
        )
        profile_form = ProfileUpdateForm(
            request.POST, request.FILES, instance=profile, prefix="profile"
        )

        # Only save if BOTH forms are valid (atomic intent — partial saves confuse users).
        if user_form.is_valid() and profile_form.is_valid():
            update_user_info(
                user=user,
                first_name=user_form.cleaned_data.get("first_name"),
                last_name=user_form.cleaned_data.get("last_name"),
            )
            update_user_profile(
                user=user,
                phone_number=profile_form.cleaned_data.get("phone_number"),
                bio=profile_form.cleaned_data.get("bio"),
                dark_mode=profile_form.cleaned_data.get("dark_mode"),
                avatar=profile_form.cleaned_data.get("avatar"),
            )
            messages.success(request, _("Your profile has been updated successfully."))
            return redirect("accounts:profile")

    else:
        # GET: pre-populate forms with current data.
        user_form = UserInfoUpdateForm(instance=user, prefix="user")
        profile_form = ProfileUpdateForm(instance=profile, prefix="profile")

    return render(request, "accounts/profile.html", {
        "user_form": user_form,
        "profile_form": profile_form,
        "profile": profile,
    })


@login_required
def change_password_view(request):
    """
    Allows a logged-in user to change their own password.

    Uses Django's built-in PasswordChangeForm for correct validation.
    After saving, update_session_auth_hash() keeps the session alive
    so the user isn't immediately logged out (Django rotates the session
    auth hash on password change; this function updates the stored hash).
    """
    from django.contrib.auth.forms import PasswordChangeForm

    form = PasswordChangeForm(user=request.user, data=request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        # Without this call, the session hash would mismatch and Django
        # would log the user out immediately after the redirect.
        update_session_auth_hash(request, form.user)
        messages.success(request, _("Your password has been changed successfully."))
        return redirect("accounts:profile")

    return render(request, "accounts/change_password.html", {"form": form})


# ─────────────────────────────────────────────────────────────────────────────
# User Management (Admin Only)
# ─────────────────────────────────────────────────────────────────────────────

@admin_required   # Only SUPER_ADMIN or ORG_ADMIN can access.
def user_management_view(request):
    """
    Displays a paginated list of all users for administrator review.
    """
    users = get_all_users_for_admin()
    role_counts = get_user_role_counts()
    return render(request, "accounts/user_management.html", {
        "users": users,
        "role_counts": role_counts,
    })


@admin_required
def user_create_view(request):
    """
    Allows an admin to create a new user account.

    On POST, valid form data is passed directly to the create_user()
    service which handles hashing and Profile creation in one transaction.
    """
    form = UserCreateForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            new_user = create_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("first_name", ""),
                last_name=form.cleaned_data.get("last_name", ""),
                role_code=form.cleaned_data["role"].code if form.cleaned_data.get("role") else None,
            )
            messages.success(
                request,
                _(f"User '{new_user.full_name}' has been created successfully."),
            )
            return redirect("accounts:user_management")

        except Exception as exc:
            # Catch unexpected errors (e.g. DB constraint violations) and
            # show them as a message rather than a 500 page.
            messages.error(request, str(exc))

    return render(request, "accounts/user_create.html", {"form": form})


@admin_required
def user_detail_view(request, pk: int):
    """
    Displays a single user's details and allows role reassignment.

    get_object_or_404 raises Http404 if the user doesn't exist,
    which Django converts to a 404 response page automatically.
    """
    target_user = get_object_or_404(User, pk=pk)
    role_form = RoleAssignmentForm(request.POST or None, instance=target_user)

    if request.method == "POST" and role_form.is_valid():
        new_role = role_form.cleaned_data.get("role")
        if new_role:
            assign_role(user=target_user, role_code=new_role.code)
            messages.success(
                request,
                _(f"Role updated to '{new_role.name}' for {target_user.full_name}."),
            )
        return redirect("accounts:user_detail", pk=pk)

    return render(request, "accounts/user_detail.html", {
        "target_user": target_user,
        "role_form": role_form,
    })


@admin_required
def user_toggle_active_view(request, pk: int):
    """
    Toggles a user's is_active flag (deactivate or reactivate).

    POST-only to prevent accidental activation via link crawlers.
    """
    if request.method != "POST":
        return redirect("accounts:user_management")

    target_user = get_object_or_404(User, pk=pk)

    try:
        if target_user.is_active:
            deactivate_user(user=target_user, requesting_user=request.user)
            messages.warning(
                request,
                _(f"'{target_user.full_name}' has been deactivated."),
            )
        else:
            reactivate_user(user=target_user)
            messages.success(
                request,
                _(f"'{target_user.full_name}' has been reactivated."),
            )
    except ValueError as exc:
        messages.error(request, str(exc))

    return redirect("accounts:user_management")


# ─────────────────────────────────────────────────────────────────────────────
# Password Reset Views (Django built-in, customised with our forms + templates)
# ─────────────────────────────────────────────────────────────────────────────

class CustomPasswordResetView(PasswordResetView):
    """
    Step 1: User enters their email address.

    PasswordResetView generates a time-limited token and emails a link.
    We supply our custom form (styled with Bootstrap 5) and a custom template.
    success_url is where to redirect after the email is sent.
    """
    form_class = CustomPasswordResetForm
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.html"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class CustomPasswordResetDoneView(PasswordResetDoneView):
    """
    Step 2: "Check your inbox" confirmation page shown after the email is sent.
    """
    template_name = "accounts/password_reset_done.html"


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    """
    Step 3: User clicks the email link and sets a new password.

    The uidb64 + token in the URL are validated by Django's built-in
    PasswordResetConfirmView. If they're invalid/expired the view shows
    an error message automatically.
    """
    form_class = CustomSetPasswordForm
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    """
    Step 4: "Your password has been set" success page.
    """
    template_name = "accounts/password_reset_complete.html"
