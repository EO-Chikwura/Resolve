"""
Shared permission classes enforcing organization-level data isolation.

Every object-level permission checks that the requesting user belongs to the
same organization as the object (unless they are a platform administrator).
"""
from rest_framework.permissions import BasePermission, SAFE_METHODS

from accounts.models import User
from organizations.models import Organization, OrganizationMember


def user_organization_ids(user):
    """Return the set of organization ids the user can access."""
    if not user or not user.is_authenticated:
        return set()
    if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
        return None  # None means "all organizations"
    return set(
        OrganizationMember.objects.filter(user=user, is_active=True).values_list(
            "organization_id", flat=True
        )
    )


class IsPlatformAdmin(BasePermission):
    """Only platform administrators may pass."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_platform_admin or request.user.is_superuser)
        )


class IsAuthenticatedOrgMember(BasePermission):
    """User must be authenticated and belong to at least one organization."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and user_organization_ids(request.user)
        )


class IsOrgStaff(BasePermission):
    """User must be an organization owner, manager, or agent (not a customer)."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.is_platform_admin or request.user.is_superuser:
            return True
        org_id = (
            view.kwargs.get("organization_id")
            or view.kwargs.get("organization_pk")
            or request.data.get("organization")
        )
        # Cache per organization id so a request checking multiple orgs can
        # never reuse a membership from a different organization.
        cache = getattr(request.user, "_cached_staff_memberships", None)
        if cache is None:
            cache = {}
            request.user._cached_staff_memberships = cache
        key = str(org_id)
        if key not in cache:
            cache[key] = OrganizationMember.objects.filter(
                user=request.user, organization_id=org_id, is_active=True
            ).first()
        membership = cache[key]
        return bool(membership and membership.is_agent)


class IsOrgManager(BasePermission):
    """User must be an organization owner or manager."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.is_platform_admin or request.user.is_superuser:
            return True
        from organizations.models import OrganizationMember

        org_id = (
            view.kwargs.get("organization_id")
            or view.kwargs.get("organization_pk")
            or request.data.get("organization")
        )
        membership = OrganizationMember.objects.filter(
            user=request.user, organization_id=org_id, is_active=True
        ).first()
        return bool(membership and membership.is_manager)


class OrganizationScoped(BasePermission):
    """
    Object-level permission: the object's organization must be one the user
    belongs to (or the user is a platform admin).
    """

    def _org_id(self, obj):
        if isinstance(obj, Organization):
            return obj.pk
        org_id = getattr(obj, "organization_id", None)
        if org_id is None and hasattr(obj, "organization"):
            org_id = obj.organization_id
        return org_id

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_platform_admin or user.is_superuser:
            return True
        org_id = self._org_id(obj)
        if org_id is None:
            return False
        return OrganizationMember.objects.filter(
            user=user, organization_id=org_id, is_active=True
        ).exists()


class CanManageTicket(BasePermission):
    """Ticket-level permissions for staff actions."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_platform_admin or user.is_superuser:
            return True
        from organizations.models import OrganizationMember

        return OrganizationMember.objects.filter(
            user=user,
            organization_id=obj.organization_id,
            is_active=True,
            role__in=[OrganizationMember.Role.OWNER, OrganizationMember.Role.MANAGER, OrganizationMember.Role.AGENT],
        ).exists()


class CanViewCustomerData(BasePermission):
    """
    Customers may only access their own objects; staff may access objects in
    their own organization.
    """

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_platform_admin or user.is_superuser:
            return True
        from organizations.models import OrganizationMember

        org_id = getattr(obj, "organization_id", None)
        if org_id is None:
            return False
        org_membership = OrganizationMember.objects.filter(
            user=user, organization_id=org_id, is_active=True
        ).first()
        if org_membership and org_membership.is_agent:
            return True
        # Customer: must belong to the org and own the customer-linked object.
        if not org_membership:
            return False
        customer_id = getattr(obj, "customer_id", None)
        if customer_id is None:
            return False
        from customers.models import Customer

        try:
            customer = Customer.objects.only("id", "user_id", "organization_id").get(
                id=customer_id, organization_id=org_id
            )
        except Customer.DoesNotExist:
            return False
        return customer.user_id == user.id
