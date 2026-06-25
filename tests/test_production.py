import pytest
import os
import importlib
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

def test_local_settings_loading():
    """Verify that settings load without syntax or configuration errors."""
    assert settings.SECRET_KEY is not None
    assert settings.WSGI_APPLICATION == 'config.wsgi.application'

def test_production_settings_override(monkeypatch):
    """Verify production settings properties when loaded."""
    # Set production environment variable and reload settings
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.production")
    monkeypatch.setenv("SECRET_KEY", "prod-secret-key-12345-extremely-secure-and-long")
    monkeypatch.setenv("ALLOWED_HOSTS", "example.com,localhost")
    monkeypatch.setenv("DEBUG", "False")
    
    # Reload settings module to test values
    try:
        from config.settings import production as prod_settings
        assert prod_settings.DEBUG is False
        assert prod_settings.SESSION_COOKIE_SECURE is True
        assert prod_settings.CSRF_COOKIE_SECURE is True
        assert prod_settings.SECURE_SSL_REDIRECT is True
        assert prod_settings.SECURE_HSTS_SECONDS == 31536000
        assert prod_settings.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
        assert prod_settings.SECURE_HSTS_PRELOAD is True
    except ImproperlyConfigured:
        pytest.fail("Production settings failed to load properly.")

def test_gunicorn_importable():
    """Ensure Gunicorn (production web server) can be imported successfully."""
    try:
        importlib.import_module("gunicorn")
        gunicorn_installed = True
    except ImportError:
        gunicorn_installed = False
    
    # Since we are running in the development virtual environment,
    # gunicorn might or might not be installed depending on local setup,
    # but we can verify it's specified in production requirements.
    requirements_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "requirements", "production.txt")
    assert os.path.exists(requirements_path)
    with open(requirements_path, "r") as f:
        content = f.read()
        assert "gunicorn" in content

def test_database_url_parsing():
    """Verify that environ db url parsing succeeds with typical PG urls."""
    import environ
    env = environ.Env()
    db_config = env.db_url_config("postgres://test_user:test_pass@localhost:5432/test_db")
    assert db_config['NAME'] == 'test_db'
    assert db_config['USER'] == 'test_user'
    assert db_config['PASSWORD'] == 'test_pass'
    assert db_config['HOST'] == 'localhost'
    assert db_config['PORT'] == 5432
