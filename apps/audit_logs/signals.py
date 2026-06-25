from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from apps.audit_logs.services import log_action

@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """
    Automatically log user logins in SAMS audit logs.
    """
    log_action(
        user=user,
        action='login',
        target_model='User',
        target_id=str(user.id),
        changes={'email': user.email, 'status': 'successful_login'}
    )
