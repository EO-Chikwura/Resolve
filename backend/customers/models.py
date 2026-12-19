"""
Customer directory models.

Customers are the people who raise tickets. A customer may optionally be
linked to a user account so they can sign in to the customer portal.
"""
from django.core.validators import RegexValidator
from django.db import models

from accounts.models import User
from organizations.models import Organization


phone_regex = RegexValidator(
    regex=r"^\+?1?\d{9,15}$",
    message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed.",
)


class Customer(models.Model):
    """A customer profile within an organization."""

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="customers"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_profiles",
        help_text="Linked portal account, if the customer can sign in.",
    )
    name = models.CharField(max_length=150)
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=50, validators=[phone_regex], blank=True)
    company = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "customer"
        verbose_name_plural = "customers"

    def __str__(self):
        return f"{self.name} <{self.email}>"

    @property
    def ticket_count(self):
        return self.tickets.count()

    @property
    def open_ticket_count(self):
        return self.tickets.filter(status__in=["new", "open", "pending"]).count()
