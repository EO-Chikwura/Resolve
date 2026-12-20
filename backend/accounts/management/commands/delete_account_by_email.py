"""Targeted, dry-run-by-default deletion of one account by exact email.

Unlike ``resolve_duplicate_accounts`` (which only handles case-variant
duplicate groups), this command targets a single account by email. It refuses
to run unless the case-insensitive lookup matches exactly one account, and it
refuses deletion when any related record would be cascaded or have its
attribution cleared.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.authtoken.models import Token

from accounts.account_cleanup import (
    account_deletion_blockers,
    delete_account_with_owned_empty_orgs,
)
from accounts.models import User
from audit.models import AuditLog
from conversations.models import Attachment, Message
from customers.models import Customer
from notifications.models import Notification
from organizations.models import Organization, OrganizationMember
from teams.models import Team, TeamMember
from tickets.models import Ticket


class Command(BaseCommand):
    help = (
        "Preview or delete exactly one account by exact email address. "
        "Dry-run unless --apply is passed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            required=True,
            help="Exact email address to target (looked up case-insensitively).",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Delete the matched account after safety checks.",
        )

    def handle(self, *args, **options):
        email = (options.get("email") or "").strip()
        apply_changes = options["apply"]
        if not email:
            raise CommandError("--email must not be empty.")

        matches = list(User.objects.filter(email__iexact=email).order_by("id"))
        if not matches:
            raise CommandError(
                f"No account found with email {email!r} (case-insensitive lookup)."
            )
        if len(matches) > 1:
            ids = ", ".join(str(user.id) for user in matches)
            raise CommandError(
                f"Multiple accounts ({len(matches)}) match {email!r} "
                f"case-insensitively (ids: {ids}). Refusing targeted deletion."
            )

        user = matches[0]
        self._report_account(user)
        blockers = account_deletion_blockers(user)
        if blockers:
            self.stdout.write(self.style.ERROR("\nDeletion blockers:"))
            for blocker in blockers:
                self.stdout.write(f"  - {blocker}")
            message = (
                f"Refusing to delete account {user.id} ({user.email}): "
                + "; ".join(blockers)
                + ". Preserve the account and its related data; rename/release "
                "the email manually if it must be reused."
            )
            if apply_changes:
                raise CommandError(message)
            self.stdout.write(
                "\nDry run only; deletion would be refused. No changes were made."
            )
            return

        self._report_proposed_actions(user)
        if not apply_changes:
            self.stdout.write(
                "\nDry run only. Re-run with --email "
                f"{email} --apply to delete this account."
            )
            return

        with transaction.atomic():
            locked_matches = list(
                User.objects.select_for_update()
                .filter(email__iexact=email)
                .order_by("id")
            )
            if len(locked_matches) != 1 or locked_matches[0].pk != user.pk:
                raise CommandError(
                    "Account set changed while preparing deletion; aborting."
                )
            locked_user = locked_matches[0]
            list(
                Organization.objects.select_for_update().filter(owner=locked_user)
            )
            problems = account_deletion_blockers(locked_user)
            if problems:
                raise CommandError(
                    f"Refusing to delete account {locked_user.id} "
                    f"({locked_user.email}): "
                    + "; ".join(problems)
                    + ". No changes were made."
                )
            delete_account_with_owned_empty_orgs(locked_user)

        self.stdout.write(
            self.style.SUCCESS(
                f"Deleted account {user.id} ({user.email}) and any empty owned "
                "onboarding organizations."
            )
        )

    def _report_account(self, user):
        self.stdout.write(
            self.style.WARNING(f"\nTarget account: id={user.id} email={user.email}")
        )
        self.stdout.write(
            f"  name={user.full_name!r} active={user.is_active} "
            f"joined={user.date_joined:%Y-%m-%d} last_login={user.last_login} "
            f"platform_admin={user.is_platform_admin} staff={user.is_staff} "
            f"superuser={user.is_superuser}"
        )

        memberships = list(
            OrganizationMember.objects.filter(user=user)
            .select_related("organization")
            .order_by("organization_id")
        )
        if memberships:
            self.stdout.write(
                "  memberships: "
                + ", ".join(
                    f"{m.organization.name} [{m.organization_id}] "
                    f"role={m.role} active={m.is_active} "
                    f"owned_by_user={m.organization.owner_id == user.id}"
                    for m in memberships
                )
            )
        else:
            self.stdout.write("  memberships: none")

        owned = list(Organization.objects.filter(owner=user).order_by("id"))
        if owned:
            self.stdout.write("  owned organizations:")
            for org in owned:
                self.stdout.write(
                    f"    id={org.id} name={org.name!r} slug={org.slug} "
                    f"memberships={org.memberships.count()} "
                    f"other_members={org.memberships.exclude(user=user).count()} "
                    f"customers={org.customers.count()} "
                    f"tickets={org.tickets.count()} "
                    f"teams={org.teams.count()} "
                    f"categories={org.categories.count()} "
                    f"audit_entries={org.audit_entries.count()} "
                    f"notifications={org.notifications.count()}"
                )
        else:
            self.stdout.write("  owned organizations: none")

        self.stdout.write(
            "  related records: "
            f"tokens={Token.objects.filter(user=user).count()} "
            f"requested_tickets={Ticket.objects.filter(requested_by=user).count()} "
            f"assigned_tickets={Ticket.objects.filter(assigned_agent=user).count()} "
            f"authored_messages={Message.objects.filter(author=user).count()} "
            f"uploaded_attachments={Attachment.objects.filter(uploaded_by=user).count()} "
            f"linked_customer_profiles={Customer.objects.filter(user=user).count()} "
            f"team_memberships={TeamMember.objects.filter(user=user).count()} "
            f"managed_teams={Team.objects.filter(manager=user).count()} "
            f"notifications={Notification.objects.filter(recipient=user).count()} "
            f"audit_actor_entries={AuditLog.objects.filter(actor=user).count()} "
            f"sent_invitations={OrganizationMember.objects.filter(invited_by=user).count()}"
        )

    def _report_proposed_actions(self, user):
        owned = list(Organization.objects.filter(owner=user).order_by("id"))
        self.stdout.write("\nProposed deletion (inside one transaction):")
        if owned:
            for org in owned:
                self.stdout.write(
                    f"  - delete empty owned onboarding organization "
                    f"{org.name!r} [{org.id}]"
                )
        else:
            self.stdout.write("  - no owned organizations to delete")
        self.stdout.write(
            f"  - delete user id={user.id} email={user.email} "
            f"(cascades {Token.objects.filter(user=user).count()} API token(s) "
            f"and {OrganizationMember.objects.filter(user=user).count()} "
            "membership(s))"
        )
