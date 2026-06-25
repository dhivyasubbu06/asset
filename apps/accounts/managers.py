"""
apps/accounts/managers.py

Custom Manager for the SAMS User Model.

WHY:
  Django's default UserManager assumes a 'username' field as the login
  identifier and ties user creation to the default User model.
  Because we extend AbstractBaseUser, we must supply our own
  manager that knows how to create ordinary users and superusers
  using 'email' as the unique identifier.

SOLID – Single Responsibility:
  This file does ONE thing: manage the lifecycle of User objects
  (creation, validation).  Business logic (role assignment, profile
  creation) lives in services.py.
"""

from django.contrib.auth.base_user import BaseUserManager
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """
    Custom manager for the SAMS User model.

    Inheriting from BaseUserManager gives us:
      - normalize_email()   — lowercases the domain part of an address
      - make_password()     — hashes plain-text passwords
      - _create_user()      — private helper we can override
    """

    def _create_user(self, email: str, password: str, **extra_fields) -> "User":
        """
        Shared private helper called by both create_user() and create_superuser().

        Args:
            email    : The user's email address (used as login identifier).
            password : Plain-text password that will be hashed before storage.
            **extra_fields : Any additional model fields (is_staff, role, etc.)

        Returns:
            User: The saved User instance.

        Raises:
            ValueError: When no email is supplied.
        """
        # Guard: email is our USERNAME_FIELD – it must be provided.
        if not email:
            raise ValueError(_("The Email field is required and must be set."))

        # normalize_email() lowercases the domain part (foo@EXAMPLE.COM → foo@example.com)
        # ensuring uniqueness checks work correctly regardless of casing.
        email = self.normalize_email(email)

        # self.model refers to the class that this manager is attached to (User).
        # We pass all keyword arguments directly so callers can set any field.
        user = self.model(email=email, **extra_fields)

        # set_password() hashes the plain-text password using Django's password
        # hasher (PBKDF2-SHA256 by default) and stores the hash in user.password.
        user.set_password(password)

        # self._db respects Django's multi-database routing.
        user.save(using=self._db)
        return user

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_user(self, email: str, password: str = None, **extra_fields) -> "User":
        """
        Creates and saves a standard (non-privileged) User.

        Defaults:
          - is_staff     = False   (cannot access /admin/)
          - is_superuser = False   (no object-level permissions bypass)
          - is_active    = True    (account is immediately usable)

        Using setdefault() means callers CAN override these if needed,
        but most of the time the safe defaults just work.
        """
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_active", True)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str, **extra_fields) -> "User":
        """
        Creates and saves a SuperUser with full system privileges.

        We FORCE is_staff and is_superuser to True here.
        If the caller tries to pass False for either we raise ValueError –
        this prevents accidental misconfiguration via the CLI.
        """
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        # Defensive checks – the flags must really be True.
        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self._create_user(email, password, **extra_fields)
