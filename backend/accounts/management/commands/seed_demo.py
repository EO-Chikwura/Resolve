"""
Seed demonstration data for local development.

Creates one demonstration organization with staff, customers, tickets,
conversations, internal notes and notifications. Only runs when
DJANGO_DEBUG=True unless --force is passed. Never use in production.
"""
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from accounts.models import User
from organizations.models import Organization, OrganizationMember
from teams.models import Team, TeamMember
from customers.models import Customer
from tickets.models import Ticket, TicketCategory
from conversations.models import Message
from notifications.models import Notification
from audit.models import AuditLog


class Command(BaseCommand):
    help = "Seed demonstration data for local development."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force seeding even when DEBUG is False.",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing demo data before seeding.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            self.stdout.write(
                self.style.ERROR(
                    "Refusing to seed demo data: DJANGO_DEBUG is False. "
                    "Use --force only in a designated demo environment."
                )
            )
            return

        if options["clear"]:
            self._clear()

        with transaction.atomic():
            self.stdout.write("Seeding demonstration data...")
            org = self._create_organization()
            users = self._create_users(org)
            teams = self._create_teams(org, users)
            customers = self._create_customers(org, users)
            self._create_categories(org)
            tickets = self._create_tickets(org, users, customers, teams)
            self._create_conversations(tickets, users, customers)
            self._create_notifications(org, users, tickets)

        self.stdout.write(self.style.SUCCESS("Demonstration data seeded."))
        self.stdout.write("")
        self.stdout.write("Demonstration credentials (development only):")
        for label, email, password in [
            ("Organization Owner", "owner@demo.resolve.local", "DemoPass123!"),
            ("Support Manager", "manager@demo.resolve.local", "DemoPass123!"),
            ("Support Agent", "agent@demo.resolve.local", "DemoPass123!"),
            ("Customer", "customer@demo.resolve.local", "DemoPass123!"),
        ]:
            self.stdout.write(f"  {label}: {email} / {password}")
        self.stdout.write("")

    def _clear(self):
        from django.contrib.auth.models import Group

        # Non-destructive-ish: only remove data created by this seeder.
        User.objects.filter(email__endswith="@demo.resolve.local").delete()
        self.stdout.write("Cleared previous demo users.")

    def _create_organization(self):
        org = Organization.objects.create(
            name="Demo Corporation",
            slug="demo-corp",
            email="support@demo.resolve.local",
            phone="+15550100",
            address="123 Demo Street, Demo City",
            settings={"default_priority": "normal"},
            is_active=True,
        )
        return org

    def _create_user(self, email, full_name, password, platform_admin=False):
        user = User.objects.create_user(
            email=email,
            full_name=full_name,
            password=password,
            is_platform_admin=platform_admin,
        )
        return user

    def _create_users(self, org):
        users = {}
        owner = self._create_user(
            "owner@demo.resolve.local", "Demo Owner", "DemoPass123!"
        )
        OrganizationMember.objects.create(
            user=owner, organization=org, role=OrganizationMember.Role.OWNER
        )
        org.owner = owner
        org.save()
        users["owner"] = owner

        manager = self._create_user(
            "manager@demo.resolve.local", "Sam Manager", "DemoPass123!"
        )
        OrganizationMember.objects.create(
            user=manager, organization=org, role=OrganizationMember.Role.MANAGER
        )
        users["manager"] = manager

        for i, (email, name) in enumerate(
            [
                ("agent@demo.resolve.local", "Alex Agent"),
                ("agent2@demo.resolve.local", "Blake Agent"),
            ],
            start=1,
        ):
            user = self._create_user(email, name, "DemoPass123!")
            OrganizationMember.objects.create(
                user=user, organization=org, role=OrganizationMember.Role.AGENT
            )
            users[f"agent{i}"] = user

        for i, (email, name) in enumerate(
            [
                ("customer@demo.resolve.local", "Casey Customer"),
                ("customer2@demo.resolve.local", "Drew Customer"),
            ],
            start=1,
        ):
            user = self._create_user(email, name, "DemoPass123!")
            OrganizationMember.objects.create(
                user=user, organization=org, role=OrganizationMember.Role.CUSTOMER
            )
            users[f"customer{i}"] = user

        return users

    def _create_teams(self, org, users):
        team1 = Team.objects.create(
            organization=org,
            name="Technical Support",
            slug="technical-support",
            description="Hardware and software issues",
            manager=users["manager"],
        )
        Team.objects.create(
            organization=org,
            name="Billing",
            slug="billing",
            description="Billing and account enquiries",
            manager=users["manager"],
        )
        for team in Team.objects.filter(organization=org):
            for user in [users["owner"], users["manager"], users["agent1"]]:
                TeamMember.objects.create(
                    team=team, user=user, role=TeamMember.Role.MEMBER
                )
        return Team.objects.filter(organization=org)

    def _create_customers(self, org, users):
        customer_profiles = []
        customer_data = [
            ("Casey Customer", "customer@demo.resolve.local", "+15550101", "Acme Ltd"),
            ("Drew Customer", "customer2@demo.resolve.local", "+15550102", "Globex Corp"),
            ("Robin Lead", "robin@example.com", "+15550103", "Initech"),
        ]
        for name, email, phone, company in customer_data:
            linked_user = users.get("customer1") if email == "customer@demo.resolve.local" else None
            customer_profiles.append(
                Customer.objects.create(
                    organization=org,
                    user=linked_user,
                    name=name,
                    email=email,
                    phone=phone,
                    company=company,
                )
            )
        return customer_profiles

    def _create_categories(self, org):
        for name, color in [
            ("Technical", "#6366f1"),
            ("Billing", "#10b981"),
            ("General", "#6b7280"),
        ]:
            TicketCategory.objects.create(
                organization=org, name=name, color=color
            )

    def _create_tickets(self, org, users, customers, teams):
        categories = list(TicketCategory.objects.filter(organization=org))
        tech_cat = categories[0] if categories else None
        billing_cat = categories[1] if len(categories) > 1 else None
        general_cat = categories[2] if len(categories) > 2 else None

        now = timezone.now()
        agent1 = users["agent1"]
        manager = users["manager"]

        ticket_specs = [
            {
                "subject": "Cannot log in to the customer portal",
                "description": "I get an error when trying to sign in after the recent update.",
                "customer": customers[0],
                "priority": Ticket.Priority.URGENT,
                "status": Ticket.Status.OPEN,
                "category": tech_cat,
                "team": teams.first(),
                "agent": agent1,
                "created_offset": -2,
            },
            {
                "subject": "Invoice #2024-089 was charged twice",
                "description": "My credit card was charged two times for the same invoice.",
                "customer": customers[1],
                "priority": Ticket.Priority.HIGH,
                "status": Ticket.Status.RESOLVED,
                "category": billing_cat,
                "team": teams.last() if teams.count() > 1 else teams.first(),
                "agent": manager,
                "created_offset": -5,
            },
            {
                "subject": "Feature request: export ticket history",
                "description": "It would be useful to export my ticket history as CSV.",
                "customer": customers[0],
                "priority": Ticket.Priority.LOW,
                "status": Ticket.Status.NEW,
                "category": general_cat,
                "team": None,
                "agent": None,
                "created_offset": -1,
            },
            {
                "subject": "Application crashes on startup",
                "description": "The desktop app crashes immediately after launch on macOS.",
                "customer": customers[1],
                "priority": Ticket.Priority.HIGH,
                "status": Ticket.Status.PENDING,
                "category": tech_cat,
                "team": teams.first(),
                "agent": agent1,
                "created_offset": -3,
            },
            {
                "subject": "Request for VAT receipt",
                "description": "I need a VAT receipt for my last payment for accounting.",
                "customer": customers[1],
                "priority": Ticket.Priority.NORMAL,
                "status": Ticket.Status.CLOSED,
                "category": billing_cat,
                "team": teams.last() if teams.count() > 1 else teams.first(),
                "agent": manager,
                "created_offset": -10,
            },
        ]

        tickets = []
        for spec in ticket_specs:
            ticket = Ticket.objects.create(
                reference=f"DEMO-{spec['created_offset'] * -1:04d}",
                subject=spec["subject"],
                description=spec["description"],
                status=spec["status"],
                priority=spec["priority"],
                category=spec["category"],
                customer=spec["customer"],
                organization=org,
                team=spec["team"],
                assigned_agent=spec["agent"],
                requested_by=users["owner"],
            )
            # Backfill timestamps for realism (QuerySet.update bypasses auto_now).
            created_at = now + timedelta(days=spec["created_offset"])
            updates = {
                "created_at": created_at,
                "updated_at": created_at + timedelta(hours=2),
            }
            if ticket.status == Ticket.Status.RESOLVED:
                updates["resolved_at"] = created_at + timedelta(hours=8)
            if ticket.status == Ticket.Status.CLOSED:
                updates["closed_at"] = created_at + timedelta(days=1)
            Ticket.objects.filter(pk=ticket.pk).update(**updates)
            ticket.refresh_from_db()
            AuditLog.objects.create(
                actor=users["owner"],
                organization=org,
                action="ticket_created",
                object_type="Ticket",
                object_id=ticket.id,
                object_repr=ticket.reference,
                details={"status": ticket.status, "priority": ticket.priority},
            )
            tickets.append(ticket)
        return tickets

    def _create_conversations(self, tickets, users, customers):
        agent1 = users["agent1"]
        manager = users["manager"]
        customer1 = customers[0]
        customer2 = customers[1]

        now = timezone.now()

        def _create_message(ticket, author, customer, body, message_type, offset):
            message = Message.objects.create(
                ticket=ticket,
                author=author,
                customer=customer,
                body=body,
                message_type=message_type,
            )
            Message.objects.filter(pk=message.pk).update(
                created_at=ticket.created_at + offset
            )
            return message

        # Ticket 0 - open login issue with public exchange.
        t0 = tickets[0]
        _create_message(
            t0, customer1.user, customer1,
            "I cannot log in to the portal. I keep getting 'invalid credentials' even after resetting my password.",
            Message.Type.PUBLIC,
            timedelta(minutes=5),
        )
        _create_message(
            t0, agent1, None,
            "Hi Casey, I've reset your account from our end. Please try logging in again and let me know if it works.",
            Message.Type.PUBLIC,
            timedelta(hours=1),
        )
        _create_message(
            t0, agent1, None,
            "Escalate to engineering if the issue persists after 24 hours.",
            Message.Type.INTERNAL,
            timedelta(hours=1, minutes=10),
        )
        _create_message(
            t0, customer1.user, customer1,
            "It works now, thank you!",
            Message.Type.PUBLIC,
            timedelta(hours=3),
        )

        # Ticket 1 - resolved billing issue.
        t1 = tickets[1]
        _create_message(
            t1, customer2.user, customer2,
            "I was charged twice for invoice 2024-089. Please refund the duplicate.",
            Message.Type.PUBLIC,
            timedelta(minutes=10),
        )
        _create_message(
            t1, manager, None,
            "Refund processed. You should see it within 3-5 business days.",
            Message.Type.PUBLIC,
            timedelta(hours=4),
        )

        # Ticket 4 - closed VAT receipt.
        t4 = tickets[4]
        _create_message(
            t4, customer2.user, customer2,
            "Please send me a VAT receipt for my last payment.",
            Message.Type.PUBLIC,
            timedelta(minutes=15),
        )
        _create_message(
            t4, manager, None,
            "VAT receipt emailed to the billing contact on file.",
            Message.Type.PUBLIC,
            timedelta(hours=6),
        )

    def _create_notifications(self, org, users, tickets):
        staff = [users["owner"], users["manager"], users["agent1"]]
        for ticket in tickets[:3]:
            recipient = ticket.assigned_agent or staff[0]
            Notification.objects.create(
                recipient=recipient,
                organization=org,
                ticket=ticket,
                notification_type=Notification.Type.TICKET_ASSIGNED,
                title=f"New ticket assigned: {ticket.reference}",
                message=ticket.subject,
                link=f"/tickets/{ticket.reference}",
            )
