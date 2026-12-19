"""
Ticket models.

The ticket lifecycle: New -> Open -> Pending -> Resolved -> Closed, with
reopening allowed from Resolved/Closed back to Open. All status changes are
audited.
"""
from django.db import models
from django.utils import timezone

from accounts.models import User
from customers.models import Customer
from organizations.models import Organization
from teams.models import Team


class TicketCategory(models.Model):
    """Categorization for tickets within an organization."""

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="categories"
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=20, default="#6366f1")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["organization__name", "name"]
        unique_together = [("organization", "slug")]
        verbose_name = "ticket category"
        verbose_name_plural = "ticket categories"

    def __str__(self):
        return f"{self.name} ({self.organization.name})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify

            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Ticket(models.Model):
    """A customer support ticket."""

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class Status(models.TextChoices):
        NEW = "new", "New"
        OPEN = "open", "Open"
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    # Valid status transitions: current status -> allowed next statuses.
    VALID_TRANSITIONS = {
        Status.NEW: [Status.OPEN, Status.CLOSED],
        Status.OPEN: [Status.PENDING, Status.RESOLVED, Status.CLOSED],
        Status.PENDING: [Status.OPEN, Status.RESOLVED, Status.CLOSED],
        Status.RESOLVED: [Status.OPEN, Status.CLOSED],
        Status.CLOSED: [Status.OPEN],
    }

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    subject = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEW
    )
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.NORMAL
    )
    category = models.ForeignKey(
        TicketCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets",
    )
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="tickets"
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="tickets"
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets",
    )
    assigned_agent = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_tickets",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "ticket"
        verbose_name_plural = "tickets"

    def __str__(self):
        return f"{self.reference} - {self.subject}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = self._generate_reference()
        # Track timestamps for status changes.
        if self.pk:
            old = Ticket.objects.only("status", "resolved_at", "closed_at").get(pk=self.pk)
            if old.status != self.status:
                if self.status == self.Status.RESOLVED and not self.resolved_at:
                    self.resolved_at = timezone.now()
                if self.status == self.Status.CLOSED and not self.closed_at:
                    self.closed_at = timezone.now()
                if self.status in (self.Status.OPEN, self.Status.PENDING, self.Status.NEW):
                    self.resolved_at = None
        super().save(*args, **kwargs)

    def _generate_reference(self):
        from django.db.models import Max

        prefix = f"{self.organization.slug.upper()}-"
        last = (
            Ticket.objects.filter(reference__startswith=prefix)
            .aggregate(max_ref=Max("reference"))["max_ref"]
        )
        number = 1
        if last:
            try:
                number = int(last.split("-")[-1]) + 1
            except (ValueError, AttributeError):
                number = 1
        return f"{prefix}{number:04d}"

    def can_transition_to(self, new_status):
        return new_status in self.VALID_TRANSITIONS.get(self.status, [])

    @property
    def is_open(self):
        return self.status in (self.Status.NEW, self.Status.OPEN, self.Status.PENDING)

    @property
    def resolution_time(self):
        if self.resolved_at and self.created_at:
            return self.resolved_at - self.created_at
        return None
