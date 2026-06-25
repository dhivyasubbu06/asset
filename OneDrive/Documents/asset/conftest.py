"""
conftest.py — Root pytest configuration.

pytest-django needs to know which settings module to load before
importing any Django models or apps.  Setting DJANGO_SETTINGS_MODULE
here avoids having to pass --ds on every test invocation.
"""

import django
from django.conf import settings


def pytest_configure():
    """Tell pytest-django which settings file to use."""
    settings.DJANGO_SETTINGS_MODULE = "config.settings.local"


# Ensure pytest-django picks up the setting via its own ini option as well.
# (Works in tandem with the pytest.ini / pyproject.toml approach)
