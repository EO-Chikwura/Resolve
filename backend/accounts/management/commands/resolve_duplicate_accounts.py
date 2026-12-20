"""
Find and safely clean up accounts that share the same email address ignoring
case (created before email normalization was enforced).

Dry-run by default: prints each duplicate group and what would happen.
Pass ``--apply --keep-id <id>`` to remove the other accounts in a group. The
command refuses to delete an account that has real activity (tickets,
messages, customer profiles, team memberships, or shared organizations), so
those cases can be merged manually.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import Lower

from accounts.account_cleanup import (
    account_deletion_blockers,
    delete_account_with_owned_empty_orgs,
)
from accounts.models import User
from organizations.models import Organization, OrganizationMember


class Command(BaseCommand):
    help = (
        "Audit and remove accidental duplicate accounts whose emails differ "
        "only by capitalization. Dry-run unless --apply is passed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            help="Only inspect the duplicate group for this email (case-insensitive).",
        )
        parser.add_argument(
            "--keep-id",
            type=int,
            help="User id to keep. Validated in dry-run previews and required with --apply.",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Delete the other accounts in the selected group after safety checks.",
        )

    def handle(self, *args, **options):
        email = (options.get("email") or "").strip()
        keep_id = options.get("keep_id")
        apply_changes = options["apply"]

        if apply_changes and not keep_id:
            raise CommandError("--apply requires --keep-id <user id>.")
        if keep_id and not email:
            raise CommandError("--keep-id requires --email to select a duplicate group.")

        groups = self._duplicate_groups(email)
        if not groups:
            self.stdout.write(self.style.SUCCESS("No duplicate email accounts found."))
            return

        selected = None
        keep = None
        if keep_id is not None:
            selected = [g for g in groups if g["email"].lower() == email.lower()]
            if not selected:
                raise CommandError(f"No duplicate group found for {email}.")
            if len(selected) != 1:
                raise CommandError(f"Ambiguous duplicate group for {email}.")
            users = selected[0]["users"]
            keep = next((u for u in users if u.id == keep_id), None)
            if keep is None:
                ids = ", ".join(str(u.id) for u in users)
                raise CommandError(
                    f"User id {keep_id} is not in the duplicate group for {email} "
                    f"(found ids: {ids})."
                )

        for group in groups:
            self._report_group(group, keep_id=keep_id)

        if not apply_changes:
            self.stdout.write(
                "\nDry run only. Re-run with --email <email> --keep-id <id> --apply "
                "to remove the duplicates."
            )
            return

        duplicates = [u for u in selected[0]["users"] if u.id != keep.id]
        with transaction.atomic():
            locked_duplicates = [
                User.objects.select_for_update().get(pk=duplicate.pk)
                for duplicate in duplicates
            ]
            for duplicate in locked_duplicates:
                problems = account_deletion_blockers(duplicate)
                if problems:
                    raise CommandError(
                        f"Refusing to delete user {duplicate.id} ({duplicate.email}): "
                        + "; ".join(problems)
                        + ". Resolve this account manually."
                    )
            for duplicate in locked_duplicates:
                list(
                    Organization.objects.select_for_update().filter(owner=duplicate)
                )
                delete_account_with_owned_empty_orgs(duplicate)
        self.stdout.write(
            self.style.SUCCESS(
                f"Kept user {keep.id} ({keep.email}) and deleted "
                f"{len(duplicates)} duplicate account(s)."
            )
        )

    def _duplicate_groups(self, email=None):
        qs = User.objects.annotate(email_key=Lower("email"))
        if email:
            qs = qs.filter(email__iexact=email)
        duplicate_keys = (
            qs.values("email_key")
            .annotate(total=Count("id"))
            .filter(total__gt=1)
            .values_list("email_key", flat=True)
        )
        groups = []
        for key in duplicate_keys:
            users = list(
                User.objects.filter(email__iexact=key)
                .order_by("date_joined", "id")
            )
            groups.append({"email": key, "users": users})
        return groups

    def _report_group(self, group, keep_id=None):
        self.stdout.write(
            self.style.WARNING(
                f"\nDuplicate email group: {group['email']} "
                f"({len(group['users'])} accounts)"
            )
        )
        for user in group["users"]:
            blockers = account_deletion_blockers(user)
            if user.id == keep_id:
                status = "would keep"
            elif blockers:
                status = "protected: " + "; ".join(blockers)
            elif keep_id is not None:
                status = "would delete"
            else:
                status = "safe to delete if not kept"
            self.stdout.write(
                f"  id={user.id} email={user.email} name={user.full_name!r} "
                f"active={user.is_active} joined={user.date_joined:%Y-%m-%d} "
                f"platform_admin={user.is_platform_admin} staff={user.is_staff} "
                f"-> {status}"
            )
            memberships = list(
                OrganizationMember.objects.filter(user=user).select_related(
                    "organization"
                )
            )
            if memberships:
                self.stdout.write(
                    "    memberships: "
                    + ", ".join(
                        f"{m.organization.name} [{m.organization_id}] ({m.role})"
                        for m in memberships
                    )
                )
            owned = list(Organization.objects.filter(owner=user))
            if owned:
                self.stdout.write(
                    "    owned organizations: "
                    + ", ".join(f"{o.name} [{o.id}]" for o in owned)
                )
