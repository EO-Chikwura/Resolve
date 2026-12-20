"""Safety helpers for deleting accounts and their empty onboarding organizations.

The checks in this module intentionally cover every foreign key that points at
``User`` or at an ``Organization`` owned by that user. Deletion is refused when
the account has real activity or shares an organization, because deleting it
would either destroy records (CASCADE) or silently strip attribution/data
(SET_NULL). Callers must run the checks and deletion inside one transaction.
"""
from accounts.models import User
from audit.models import AuditLog
from conversations.models import Attachment, Message
from customers.models import Customer
from notifications.models import Notification
from organizations.models import Organization, OrganizationMember
from teams.models import Team, TeamMember
from tickets.models import Ticket


def account_deletion_blockers(user: User) -> list[str]:
    """Return human-readable reasons this account must not be auto-deleted."""
    blockers: list[str] = []

    def add(message: str) -> None:
        if message not in blockers:
            blockers.append(message)

    if user.is_platform_admin or user.is_superuser or user.is_staff:
        add("privileged account")

    # Direct user references. SET_NULL references are blocked too so deletion
    # cannot silently strip attribution from existing records.
    if Ticket.objects.filter(requested_by=user).exists():
        add("has requested tickets")
    if Ticket.objects.filter(assigned_agent=user).exists():
        add("has assigned tickets")
    if Message.objects.filter(author=user).exists():
        add("has authored messages")
    if Attachment.objects.filter(uploaded_by=user).exists():
        add("has uploaded attachments")
    if Customer.objects.filter(user=user).exists():
        add("has linked customer profile(s)")
    if TeamMember.objects.filter(user=user).exists():
        add("has team memberships")
    if Team.objects.filter(manager=user).exists():
        add("manages a team")
    if Notification.objects.filter(recipient=user).exists():
        add("has notifications")
    if AuditLog.objects.filter(actor=user).exists():
        add("has audit log entries as actor")
    if OrganizationMember.objects.filter(invited_by=user).exists():
        add("has sent organization invitations")

    memberships = list(
        OrganizationMember.objects.filter(user=user).select_related("organization")
    )
    owned_orgs = list(Organization.objects.filter(owner=user))

    checked_org_ids: set[int] = set()

    def check_org(org: Organization) -> None:
        if org.id in checked_org_ids:
            return
        checked_org_ids.add(org.id)
        if org.memberships.exclude(user=user).exists():
            add(f"organization {org.name!r} has other members")
        if org.customers.exists():
            add(f"organization {org.name!r} has customers")
        if org.tickets.exists():
            add(f"organization {org.name!r} has tickets")
        if org.teams.exists():
            add(f"organization {org.name!r} has teams")
        if org.categories.exists():
            add(f"organization {org.name!r} has ticket categories")
        if org.audit_entries.exists():
            add(f"organization {org.name!r} has audit log entries")
        if org.notifications.exists():
            add(f"organization {org.name!r} has notifications")

    # A membership in an organization owned by someone else is shared data:
    # deleting the user would remove that membership, so refuse it.
    for membership in memberships:
        org = membership.organization
        if org.owner_id != user.id:
            add(f"member of shared organization {org.name!r}")
            continue
        check_org(org)

    # Owned organizations without a membership row still need the same checks.
    for org in owned_orgs:
        check_org(org)

    return blockers


def delete_account_with_owned_empty_orgs(user: User) -> None:
    """Delete ``user`` and their empty owned onboarding organizations.

    Callers must have already verified ``account_deletion_blockers(user)`` is
    empty inside the same transaction, with the user/org rows locked.
    """
    for org in Organization.objects.filter(owner=user):
        org.delete()
    user.delete()
