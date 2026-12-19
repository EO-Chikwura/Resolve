"""
In-app notification models.

Notifications are generated server-side for relevant ticket and assignment
events. They are never email/push unless that infrastructure is configured.
"""
from django.utils import timezone
from django.db import models

from accounts.models import User
from organizations.models import Organization
from tickets.models import Ticket


class Notification(models.Model):
    """An in-app notification for a user within an organization."""

    class Type(models.TextChoices):
        TICKET_ASSIGNED = "ticket_assigned", "Ticket assigned"
        TICKET_UNASSIGNED = "ticket_unassigned", "Ticket unassigned"
        CUSTOMER_REPLY = "customer_reply", "Customer reply"
        STAFF_REPLY = "staff_reply", "Staff reply"
        INTERNAL_NOTE = "internal_note", "Internal note added"
        STATUS_CHANGE = "status_change", "Status changed"
        PRIORITY_CHANGE = "priority_change", "Priority changed"
        TEAM_CHANGE = "team_change", "Team changed"
        TICKET_CREATED = "ticket_created", "Ticket created"
        MENTION = "mention", "Mention"

    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="notifications"
    )
    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications"
    )
    notification_type = models.CharField(max_length=30, choices=Type.choices)
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=500, blank=True, help_text="Deep link, e.g. /tickets/RES-0001")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "notification"
        verbose_name_plural = "notifications"

    def __str__(self):
        return f"{self.notification_type} for {self.recipient.email}"

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])

    def save(self, *args, **kwargs):
        if self.is_read and not self.read_at:
            self.read_at = timezone.now()
        super().save(*args, **kwargs)
