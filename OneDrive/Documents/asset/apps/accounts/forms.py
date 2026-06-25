"""
apps/accounts/forms.py

Authentication & User Management Forms.

WHY separate forms from views?
───────────────────────────────
Forms are the validation boundary between raw HTTP data and our models.
Keeping them in forms.py means:
  • Each form has ONE responsibility: validate and clean input.
  • Views stay thin — they just call form.is_valid() and hand off to services.
  • Forms are reusable (the same form is used in admin AND in the public UI).

SOLID – Open/Closed:
  New fields can be added by subclassing existing forms,
  not by modifying them.
"""

from django import forms
from django.contrib.auth.forms import (
    UserCreationForm,       # Provides password1 / password2 with matching validation.
    UserChangeForm,         # Provides a password-hash display widget.
    AuthenticationForm,     # Provides credential validation against the database.
    PasswordResetForm,      # Provides email-based reset token generation.
    SetPasswordForm,        # Provides the "new password + confirm" step.
)
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User, Profile, Role


# ─────────────────────────────────────────────────────────────────────────────
# Bootstrap 5 Widget Mixin
# ─────────────────────────────────────────────────────────────────────────────

class BootstrapMixin:
    """
    A reusable mixin that injects Bootstrap 5 classes into every
    text-like widget automatically.

    WHY a mixin and not per-field widget kwargs?
      Applying Bootstrap classes per-field in every form is repetitive.
      The mixin centralises the styling rule so changing the CSS
      framework later only requires updating ONE place.

    USAGE:
        class MyForm(BootstrapMixin, forms.Form):
            ...
    """

    def __init__(self, *args, **kwargs):
        # Call the parent __init__ first so all fields are built.
        super().__init__(*args, **kwargs)

        for field_name, field in self.fields.items():
            widget = field.widget

            # Apply 'form-control' to all standard input types.
            if isinstance(widget, (
                forms.TextInput,
                forms.EmailInput,
                forms.PasswordInput,
                forms.NumberInput,
                forms.Textarea,
                forms.URLInput,
            )):
                existing = widget.attrs.get("class", "")
                widget.attrs["class"] = f"{existing} form-control".strip()

            # Apply 'form-select' to dropdowns (Select / SelectMultiple).
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                existing = widget.attrs.get("class", "")
                widget.attrs["class"] = f"{existing} form-select".strip()

            # Apply 'form-check-input' to checkboxes.
            elif isinstance(widget, forms.CheckboxInput):
                existing = widget.attrs.get("class", "")
                widget.attrs["class"] = f"{existing} form-check-input".strip()


# ─────────────────────────────────────────────────────────────────────────────
# Admin Forms (used by UserAdmin in admin.py)
# ─────────────────────────────────────────────────────────────────────────────

class CustomUserCreationForm(UserCreationForm):
    """
    Used on the Django Admin "Add User" page.

    Inherits from UserCreationForm which provides:
      • password1 (raw password field)
      • password2 (confirm password field)
      • Validation that password1 == password2
      • Django's built-in password strength validators

    We override Meta.model to point to our custom User model
    and declare which fields appear on the admin creation form.
    """

    class Meta(UserCreationForm.Meta):
        # Override the model from Django's User to our custom User.
        model = User
        # Fields shown in the "Add User" admin form.
        fields = ("email", "first_name", "last_name", "role")


class CustomUserChangeForm(UserChangeForm):
    """
    Used on the Django Admin "Change User" page.

    Inherits from UserChangeForm which provides:
      • A read-only password hash display widget
      • A link to the password change form

    We override Meta.model and fields to match our custom User.
    """

    class Meta:
        model = User
        # All user fields editable from the admin detail page.
        fields = (
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )


# ─────────────────────────────────────────────────────────────────────────────
# Login Form
# ─────────────────────────────────────────────────────────────────────────────

class LoginForm(BootstrapMixin, AuthenticationForm):
    """
    Public-facing login form.

    Inherits from AuthenticationForm which:
      • Declares username + password fields.
      • Overrides clean() to call authenticate() and check is_active.
      • Sets self.user_cache so the view can call login(request, form.get_user()).

    We override 'username' field label to "Email Address" because
    Django's AuthenticationForm still calls it 'username' internally
    (it's the value of USERNAME_FIELD on the User model) but we
    want the UI label to match what users actually enter.
    """

    # Rename the label from "Username" to "Email Address".
    username = forms.EmailField(
        label=_("Email Address"),
        widget=forms.EmailInput(attrs={
            "autofocus": True,          # Cursor jumps to this field on page load.
            "placeholder": _("Enter your email"),
            "autocomplete": "email",    # Helps browser autofill.
        }),
    )

    password = forms.CharField(
        label=_("Password"),
        strip=False,                    # Preserve leading/trailing spaces in passwords.
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password",
            "placeholder": _("Enter your password"),
        }),
    )

    # remember_me is a custom field (NOT in AuthenticationForm).
    # We handle it in the view to set session expiry.
    remember_me = forms.BooleanField(
        required=False,                 # Unchecked is OK.
        label=_("Remember me"),
        widget=forms.CheckboxInput(),
    )

    error_messages = {
        # Override the default error message to use "email" instead of "username".
        "invalid_login": _(
            "Please enter a correct email address and password. "
            "Note that both fields may be case-sensitive."
        ),
        "inactive": _("This account is inactive. Please contact your administrator."),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Password Reset Forms
# ─────────────────────────────────────────────────────────────────────────────

class CustomPasswordResetForm(BootstrapMixin, PasswordResetForm):
    """
    Step 1 of password reset: collect the user's email address.

    PasswordResetForm.save() generates a one-time token, builds the
    reset URL, and calls send_mail(). We inherit this behaviour.
    We only override the widget styling via BootstrapMixin.
    """

    email = forms.EmailField(
        label=_("Email Address"),
        max_length=254,
        widget=forms.EmailInput(attrs={
            "placeholder": _("Enter your registered email"),
            "autocomplete": "email",
        }),
    )


class CustomSetPasswordForm(BootstrapMixin, SetPasswordForm):
    """
    Step 2 of password reset: set the new password after clicking the link.

    SetPasswordForm validates that new_password1 == new_password2 and
    runs Django's password validators.
    """

    new_password1 = forms.CharField(
        label=_("New Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "new-password",
            "placeholder": _("Enter new password"),
        }),
        help_text="",    # Suppress the default validator list from the widget.
    )

    new_password2 = forms.CharField(
        label=_("Confirm New Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "new-password",
            "placeholder": _("Confirm new password"),
        }),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Profile Update Form
# ─────────────────────────────────────────────────────────────────────────────

class ProfileUpdateForm(BootstrapMixin, forms.ModelForm):
    """
    Lets a logged-in user update their personal metadata.

    ModelForm reads the field types directly from the Profile model,
    so we don't need to duplicate field declarations.
    We just specify which fields to expose.
    """

    class Meta:
        model = Profile
        fields = ("avatar", "phone_number", "bio", "dark_mode")
        widgets = {
            # Override bio to use a smaller textarea (default is 40 rows).
            "bio": forms.Textarea(attrs={"rows": 4}),
        }


class UserInfoUpdateForm(BootstrapMixin, forms.ModelForm):
    """
    Lets a logged-in user update their basic account info (name).
    Email changes are intentionally excluded to avoid identity hijacking;
    email updates require a separate verification flow.
    """

    class Meta:
        model = User
        fields = ("first_name", "last_name")


# ─────────────────────────────────────────────────────────────────────────────
# User Management Forms (for admin users managing other users)
# ─────────────────────────────────────────────────────────────────────────────

class UserCreateForm(BootstrapMixin, forms.ModelForm):
    """
    Used by Org Admins and Super Admins to create a new user account
    from the SAMS frontend (not the Django /admin/ panel).

    We add password1/password2 manually (ModelForm doesn't add them
    automatically because password is a hashed field on the model).
    """

    password1 = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": _("Set password")}),
    )
    password2 = forms.CharField(
        label=_("Confirm Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": _("Confirm password")}),
    )

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "role", "is_active")

    def clean_password2(self):
        """
        Cross-field validation: ensure both password fields match.
        Django calls clean_<fieldname>() after the per-field validators.
        """
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            # raise ValidationError feeds the message back into the form's error list.
            raise forms.ValidationError(_("Passwords do not match."))
        return p2

    def clean_email(self):
        """
        Ensure the email is not already in use.
        Although the DB has a unique constraint, raising here gives a
        clean form validation error instead of a 500 IntegrityError.
        """
        email = self.cleaned_data.get("email")
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError(_("A user with this email already exists."))
        return email


class RoleAssignmentForm(BootstrapMixin, forms.ModelForm):
    """
    Simple form used to reassign a role to an existing user.
    Used by the Admin in the user detail management page.
    """

    class Meta:
        model = User
        fields = ("role",)
