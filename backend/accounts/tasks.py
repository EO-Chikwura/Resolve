"""Background task handlers owned by the accounts app."""
from django.conf import settings
from django.core.mail import send_mail

from tasks.registry import register


# Sending email is not idempotent: if a worker crashes after SMTP accepted the
# message but before the task was marked DONE, retrying would send a duplicate.
# Keep retry_on_stale=False so stale recovery fails closed (see tasks.services).
@register("accounts.send_password_reset_email", retry_on_stale=False)
def send_password_reset_email(email: str, reset_url: str) -> None:
    # fail_silently=False lets delivery errors propagate so the task queue
    # records them and retries with backoff instead of marking the task DONE.
    send_mail(
        subject="Reset your Resolve password",
        message=f"Follow this link to reset your password: {reset_url}",
        from_email=None,
        recipient_list=[email],
        fail_silently=False,
    )
