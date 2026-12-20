"""
Organization models.

Each organization is a fully isolated data silo. Users are linked to
organizations through OrganizationMember, which carries the org-scoped role.
"""
from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify

from accounts.models import User


def unique_organization_slug(name: str) -> str:
    """Return a unique slug derived from ``name`` (suffixing on collisions)."""
    base = slugify(name)[:100] or "organization"
    slug = base
    suffix = 2
    while Organization.objects.filter(slug=slug).exists():
        suffix_part = f"-{suffix}"
        slug = f"{base[:100 - len(suffix_part)]}{suffix_part}"
        suffix += 1
    return slug


class Organization(models.Model):
    """A business/organization using Resolve."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=100, unique=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    website = models.URLField(blank=True)
    settings = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_organizations",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "organization"
        verbose_name_plural = "organizations"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_organization_slug(self.name)
        super().save(*args, **kwargs)


class OrganizationMember(models.Model):
    """Membership links a user to an organization with a role."""

    class Role(models.TextChoices):
        OWNER = "owner", "Organization Owner"
        MANAGER = "manager", "Support Manager"
        AGENT = "agent", "Support Agent"
        CUSTOMER = "customer", "Customer"

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="organization_memberships"
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.AGENT)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invitations_sent",
    )

    class Meta:
        ordering = ["organization__name", "user__email"]
        unique_together = [("user", "organization")]
        verbose_name = "organization member"
        verbose_name_plural = "organization members"

    def __str__(self):
        return f"{self.user.email} @ {self.organization.name} ({self.role})"

    @property
    def is_owner(self):
        return self.role == self.Role.OWNER

    @property
    def is_manager(self):
        return self.role in (self.Role.OWNER, self.Role.MANAGER)

    @property
    def is_agent(self):
        return self.role in (self.Role.OWNER, self.Role.MANAGER, self.Role.AGENT)
