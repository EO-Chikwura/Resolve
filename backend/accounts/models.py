"""
Account models.

Custom user model using email as the username, plus platform-level role
flags. Organization-scoped roles live on OrganizationMember in the
organizations app so a user can belong to many organizations with
potentially different roles in each.
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.contrib.auth.base_user import BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    @classmethod
    def normalize_email(cls, email):
        """Lowercase the whole address so case variants can't create duplicates."""
        return (email or "").strip().lower()

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_platform_admin", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Platform user. Email is the unique identifier used for authentication.
    """

    class Role(models.TextChoices):
        PLATFORM_ADMIN = "platform_admin", "Platform Administrator"
        MEMBER = "member", "Organization Member"

    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=150, blank=True)
    is_platform_admin = models.BooleanField(
        default=False,
        help_text="Global platform administrator. Bypasses organization isolation.",
    )
    is_staff = models.BooleanField(
        default=False,
        help_text="Can access the Django admin site.",
    )
    staff_onboarding = models.BooleanField(
        default=False,
        help_text=(
            "Set only when the account was created through the staff sign-up "
            "flow and has not completed organization onboarding yet."
        ),
    )
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["email"]
        verbose_name = "user"
        verbose_name_plural = "users"

    def __str__(self):
        return self.full_name or self.email

    def get_short_name(self):
        return self.email

    def get_organizations(self):
        """Return active organizations the user is a member of."""
        from organizations.models import OrganizationMember

        return OrganizationMember.objects.filter(
            user=self, is_active=True
        ).select_related("organization")

    def get_organization_ids(self):
        return list(
            self.get_organizations().values_list("organization_id", flat=True)
        )

    def is_member_of(self, organization):
        from organizations.models import OrganizationMember

        return OrganizationMember.objects.filter(
            user=self, organization=organization, is_active=True
        ).exists()

    def membership_for(self, organization):
        from organizations.models import OrganizationMember

        return OrganizationMember.objects.filter(
            user=self, organization=organization, is_active=True
        ).first()

    def has_org_role(self, organization, roles):
        if isinstance(roles, str):
            roles = [roles]
        membership = self.membership_for(organization)
        if not membership:
            return False
        return membership.role in roles

    def can_access_organization(self, organization):
        """Organization-level data access check."""
        if self.is_platform_admin or self.is_superuser:
            return True
        return self.is_member_of(organization)
