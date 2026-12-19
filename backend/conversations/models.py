"""
Conversation models.

Two message types exist:
- public: visible to customers and staff
- internal: visible only to authorized organization staff (never returned
  to customer-facing API consumers)
"""
from django.core.validators import FileExtensionValidator
from django.db import models

from accounts.models import User
from customers.models import Customer
from organizations.models import Organization
from tickets.models import Ticket

# Keep in sync with the FileExtensionValidator on Attachment.file.
ALLOWED_ATTACHMENT_EXTENSIONS = frozenset(
    {
        "pdf", "png", "jpg", "jpeg", "gif", "webp",
        "txt", "csv", "doc", "docx", "xls", "xlsx",
        "zip", "msg",
    }
)


class Message(models.Model):
    """A message within a ticket conversation."""

    class Type(models.TextChoices):
        PUBLIC = "public", "Public reply"
        INTERNAL = "internal", "Internal note"

    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name="messages"
    )
    author = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="messages"
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="messages",
        help_text="Customer author when the message has no linked user account.",
    )
    body = models.TextField()
    message_type = models.CharField(max_length=10, choices=Type.choices, default=Type.PUBLIC)
    is_edited = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "message"
        verbose_name_plural = "messages"

    def __str__(self):
        return f"{self.get_message_type_display()} on {self.ticket.reference}"

    @property
    def is_internal(self):
        return self.message_type == self.Type.INTERNAL


def attachment_upload_to(instance, filename):
    return f"attachments/ticket_{instance.ticket_id}/{filename}"


class Attachment(models.Model):
    """A file attached to a message (and therefore a ticket)."""

    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="attachments"
    )
    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(
        upload_to=attachment_upload_to,
        validators=[
            FileExtensionValidator(
                allowed_extensions=[
                    "pdf", "png", "jpg", "jpeg", "gif", "webp",
                    "txt", "csv", "doc", "docx", "xls", "xlsx",
                    "zip", "msg",
                ]
            )
        ],
    )
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(help_text="File size in bytes")
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "attachment"
        verbose_name_plural = "attachments"

    def __str__(self):
        return self.filename

    def save(self, *args, **kwargs):
        if self.file and not self.filename:
            self.filename = self.file.name
        super().save(*args, **kwargs)

    @property
    def is_safe_image(self):
        return self.content_type.startswith("image/")
