"""Portal eligibility checks derived from explicit roles and customer links.

Portal access is derived from existing data instead of trusting an email
address:

* Staff portal: platform admin/superuser, an active owner/manager/agent
  organization membership, or an explicitly flagged staff sign-up account that
  is still in onboarding (no memberships and no linked customer profile).
* Customer portal: an active ``customer`` organization membership linked to an
  active ``Customer`` profile for the same user.

A user can satisfy both checks (for example, staff in one organization and a
customer in another) and may sign in through either portal.
"""
from customers.models import Customer
from organizations.models import OrganizationMember

STAFF_PORTAL_ROLES = (
    OrganizationMember.Role.OWNER,
    OrganizationMember.Role.MANAGER,
    OrganizationMember.Role.AGENT,
)


def has_staff_portal_access(user) -> bool:
    """Return whether ``user`` may authenticate through the staff portal."""
    if not user or not getattr(user, "is_active", False):
        return False
    if getattr(user, "is_platform_admin", False) or getattr(
        user, "is_superuser", False
    ):
        return True

    memberships = OrganizationMember.objects.filter(user=user)
    if memberships.filter(
        is_active=True, role__in=STAFF_PORTAL_ROLES
    ).exists():
        return True

    # The onboarding exception is only for accounts explicitly created by the
    # staff sign-up flow. It must never be inferred from an absence of data:
    # ordinary accounts, customers whose membership/profile was removed, and
    # partially onboarded accounts all remain ineligible.
    if not getattr(user, "staff_onboarding", False):
        return False
    if memberships.exists():
        return False
    if Customer.objects.filter(user=user).exists():
        return False
    return True


def has_customer_portal_access(user) -> bool:
    """Return whether ``user`` may authenticate through the customer portal.

    Requires both an active customer membership and an active linked customer
    profile in an organization where that membership applies. Email matches
    alone are never enough.
    """
    if not user or not getattr(user, "is_active", False):
        return False
    return Customer.objects.filter(
        user=user,
        is_active=True,
        organization__memberships__user=user,
        organization__memberships__role=OrganizationMember.Role.CUSTOMER,
        organization__memberships__is_active=True,
    ).exists()
