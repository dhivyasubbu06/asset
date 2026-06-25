from .base import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# Database modifications if any (local defaults are in base)
# We can add debug panel settings or console loggers here

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}
