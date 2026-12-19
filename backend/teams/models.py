"""
Support team models.

Teams group support agents within an organization and can be assigned
tickets. Team workload is derived from tickets assigned to the team.
"""
from django.db import models

from accounts.models import User
from organizations.models import Organization


class Team(models.Model):
    """A support team inside an organization."""

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="teams"
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=100)
    description = models.TextField(blank=True)
    manager = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_teams",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["organization__name", "name"]
        unique_together = [("organization", "slug")]
        verbose_name = "team"
        verbose_name_plural = "teams"

    def __str__(self):
        return f"{self.name} ({self.organization.name})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify

            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def member_count(self):
        return self.memberships.filter(is_active=True).count()

    def open_ticket_count(self):
        from tickets.models import Ticket

        return Ticket.objects.filter(
            team=self, status__in=["new", "open", "pending"]
        ).count()


class TeamMember(models.Model):
    """Links a user to a team with an optional lead role."""

    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        LEAD = "lead", "Team Lead"

    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="team_memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["team__name", "user__email"]
        unique_together = [("team", "user")]
        verbose_name = "team member"
        verbose_name_plural = "team members"

    def __str__(self):
        return f"{self.user.email} in {self.team.name}"

    def save(self, *args, **kwargs):
        # A user can only belong to teams in the same organization.
        if self.team_id and self.user_id:
            from organizations.models import OrganizationMember

            membership = OrganizationMember.objects.filter(
                user=self.user, organization=self.team.organization, is_active=True
            ).first()
            if not membership:
                raise ValueError(
                    "User must be an active member of the team's organization."
                )
        super().save(*args, **kwargs)
