from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from django.utils import timezone

from organizations.models import Organization, OrganizationMember
from teams.models import Team
from customers.models import Customer
from tickets.models import Ticket, TicketCategory
from conversations.models import Message
from notifications.models import Notification
from audit.models import AuditLog

User = get_user_model()


def make_user(email, org, role=OrganizationMember.Role.AGENT, full_name=None):
    user = User.objects.create_user(
        email=email, full_name=full_name or email, password="Pass123!"
    )
    OrganizationMember.objects.create(user=user, organization=org, role=role)
    return user


class TicketLifecycleTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", slug="test-org")
        self.owner = make_user("owner@t.example", self.org, OrganizationMember.Role.OWNER, "Owner")
        self.manager = make_user("manager@t.example", self.org, OrganizationMember.Role.MANAGER, "Manager")
        self.agent = make_user("agent@t.example", self.org, OrganizationMember.Role.AGENT, "Agent")
        self.category = TicketCategory.objects.create(
            organization=self.org, name="Technical", slug="technical"
        )
        self.customer = Customer.objects.create(
            organization=self.org, name="Cust One", email="cust1@example.com"
        )
        self.team = Team.objects.create(
            organization=self.org, name="Support Team", slug="support-team"
        )
        self.client = APIClient()

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def test_staff_can_create_ticket(self):
        self._auth(self.agent)
        resp = self.client.post(
            "/api/tickets/",
            {
                "subject": "Broken widget",
                "description": "The widget does not work.",
                "priority": Ticket.Priority.HIGH,
                "customer_id": self.customer.id,
                "category_id": self.category.id,
                "team_id": self.team.id,
                "assigned_agent_id": self.agent.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        ticket = Ticket.objects.get(reference=resp.data["reference"])
        self.assertEqual(ticket.organization, self.org)
        self.assertEqual(ticket.requested_by, self.agent)
        self.assertTrue(
            AuditLog.objects.filter(
                action="ticket_created", object_type="Ticket"
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(ticket=ticket).exists()
        )

    def test_customer_can_create_own_ticket(self):
        customer_user = User.objects.create_user(
            email="custuser@example.com", full_name="Cust User", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=customer_user, organization=self.org, role=OrganizationMember.Role.CUSTOMER
        )
        customer = Customer.objects.create(
            organization=self.org, name="Cust User", email="custuser@example.com", user=customer_user
        )
        self._auth(customer_user)
        resp = self.client.post(
            "/api/tickets/",
            {
                "subject": "My issue",
                "description": "Please help.",
                "priority": Ticket.Priority.NORMAL,
                "customer_id": customer.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(Ticket.objects.get(id=resp.data["id"]).customer, customer)

    def test_customer_cannot_create_ticket_for_another_customer(self):
        other = Customer.objects.create(
            organization=self.org, name="Other", email="other@example.com"
        )
        customer_user = User.objects.create_user(
            email="custuser2@example.com", full_name="C2", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=customer_user, organization=self.org, role=OrganizationMember.Role.CUSTOMER
        )
        Customer.objects.create(
            organization=self.org, name="Cust User 2",
            email="custuser2@example.com", user=customer_user,
        )
        self._auth(customer_user)
        resp = self.client.post(
            "/api/tickets/",
            {
                "subject": "Someone else's ticket",
                "description": "x",
                "priority": Ticket.Priority.NORMAL,
                "customer_id": other.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_ticket_list_is_organization_isolated(self):
        self._auth(self.agent)
        Ticket.objects.create(
            reference="T-0001", subject="A", description="a",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.NEW,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        other_org = Organization.objects.create(name="Other", slug="other")
        other_customer = Customer.objects.create(
            organization=other_org, name="Other C", email="o@example.com"
        )
        Ticket.objects.create(
            reference="T-0002", subject="B", description="b",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.NEW,
            customer=other_customer, organization=other_org, requested_by=self.agent,
        )
        resp = self.client.get("/api/tickets/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 1)

    def test_status_transitions_are_validated(self):
        self._auth(self.manager)
        ticket = Ticket.objects.create(
            reference="T-0100", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.NEW,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        # NEW -> OPEN is valid
        resp = self.client.patch(
            f"/api/tickets/{ticket.id}/",
            {"status": Ticket.Status.OPEN}, format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK, resp.data)
        # OPEN -> NEW is invalid
        resp = self.client.patch(
            f"/api/tickets/{ticket.id}/",
            {"status": Ticket.Status.NEW}, format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_assignment_notification_and_audit(self):
        self._auth(self.manager)
        ticket = Ticket.objects.create(
            reference="T-0200", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.NEW,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        resp = self.client.patch(
            f"/api/tickets/{ticket.id}/",
            {"assigned_agent_id": self.agent.id}, format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Notification.objects.filter(
                ticket=ticket,
                notification_type=Notification.Type.TICKET_ASSIGNED,
            ).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(action="ticket_updated").exists()
        )

    def test_cannot_transition_closed_to_new_directly(self):
        self._auth(self.manager)
        ticket = Ticket.objects.create(
            reference="T-0300", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.CLOSED,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        resp = self.client.patch(
            f"/api/tickets/{ticket.id}/",
            {"status": Ticket.Status.NEW}, format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class ConversationTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", slug="test-org")
        self.agent = make_user("agent@c.example", self.org, OrganizationMember.Role.AGENT, "Agent")
        self.customer_user = User.objects.create_user(
            email="cust@c.example", full_name="Customer", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.customer_user, organization=self.org, role=OrganizationMember.Role.CUSTOMER
        )
        self.customer = Customer.objects.create(
            organization=self.org, name="Customer", email="cust@c.example", user=self.customer_user
        )
        self.ticket = Ticket.objects.create(
            reference="T-CONV", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.OPEN,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        self.client = APIClient()

    def test_staff_can_add_internal_note_hidden_from_customers(self):
        self.client.force_authenticate(user=self.agent)
        resp = self.client.post(
            f"/api/tickets/{self.ticket.id}/messages/",
            {
                "body": "Internal investigation notes.",
                "message_type": Message.Type.INTERNAL,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)

        # Staff list includes internal notes
        staff_resp = self.client.get(
            f"/api/tickets/{self.ticket.id}/messages/"
        )
        self.assertEqual(len(staff_resp.data["results"]), 1)
        self.assertEqual(staff_resp.data["results"][0]["message_type"], "internal")

        # Customer list excludes internal notes
        self.client.force_authenticate(user=self.customer_user)
        cust_resp = self.client.get(
            f"/api/tickets/{self.ticket.id}/messages/"
        )
        self.assertEqual(len(cust_resp.data["results"]), 0)

    def test_customer_cannot_create_internal_note(self):
        self.client.force_authenticate(user=self.customer_user)
        resp = self.client.post(
            f"/api/tickets/{self.ticket.id}/messages/",
            {
                "body": "Trying to sneak an internal note.",
                "message_type": Message.Type.INTERNAL,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_can_add_public_reply(self):
        self.client.force_authenticate(user=self.customer_user)
        resp = self.client.post(
            f"/api/tickets/{self.ticket.id}/messages/",
            {
                "body": "Public reply from customer.",
                "message_type": Message.Type.PUBLIC,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        # Staff can see it
        self.client.force_authenticate(user=self.agent)
        staff_resp = self.client.get(
            f"/api/tickets/{self.ticket.id}/messages/"
        )
        self.assertEqual(len(staff_resp.data["results"]), 1)


class BulkActionPermissionTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Bulk Org", slug="bulk-org")
        self.agent = make_user("agent@b.example", self.org, OrganizationMember.Role.AGENT)
        self.customer_user = User.objects.create_user(
            email="custb@example.com", full_name="Cust B", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.customer_user,
            organization=self.org,
            role=OrganizationMember.Role.CUSTOMER,
        )
        self.customer = Customer.objects.create(
            organization=self.org,
            name="Cust B",
            email="custb@example.com",
            user=self.customer_user,
        )
        self.ticket = Ticket.objects.create(
            reference="T-BULK", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.OPEN,
            customer=self.customer, organization=self.org, requested_by=self.agent,
        )
        self.client = APIClient()

    def test_customer_cannot_use_bulk_actions(self):
        self.client.force_authenticate(user=self.customer_user)
        resp = self.client.post(
            "/api/tickets/bulk/",
            {"ticket_ids": [self.ticket.id], "action": "priority", "priority": "urgent"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.priority, Ticket.Priority.NORMAL)

    def test_staff_bulk_priority_and_invalid_values(self):
        self.client.force_authenticate(user=self.agent)
        bad = self.client.post(
            "/api/tickets/bulk/",
            {"ticket_ids": [self.ticket.id], "action": "priority", "priority": "nonsense"},
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        good = self.client.post(
            "/api/tickets/bulk/",
            {"ticket_ids": [self.ticket.id], "action": "priority", "priority": "urgent"},
            format="json",
        )
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        self.assertEqual(good.data["updated"], 1)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.priority, Ticket.Priority.URGENT)


class NotificationTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", slug="test-org")
        self.user = make_user("n@example.com", self.org, OrganizationMember.Role.AGENT, "N User")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_unread_count_and_mark_read(self):
        Notification.objects.create(
            recipient=self.user, organization=self.org,
            notification_type=Notification.Type.TICKET_ASSIGNED,
            title="T1", link="/tickets/1",
        )
        Notification.objects.create(
            recipient=self.user, organization=self.org,
            notification_type=Notification.Type.STATUS_CHANGE,
            title="T2", is_read=True,
        )
        resp = self.client.get("/api/notifications/unread-count/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["unread_count"], 1)

        resp = self.client.get("/api/notifications/")
        self.assertEqual(len(resp.data["results"]), 2)

        notif = Notification.objects.filter(is_read=False).first()
        resp = self.client.post(f"/api/notifications/{notif.id}/read/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["is_read"])

        resp = self.client.post("/api/notifications/read-all/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.filter(is_read=False).count(), 0)

    def test_notifications_are_user_scoped(self):
        other = make_user("n2@example.com", self.org, OrganizationMember.Role.AGENT, "N2")
        Notification.objects.create(
            recipient=self.user, organization=self.org,
            notification_type=Notification.Type.TICKET_ASSIGNED,
            title="Private", link="/tickets/1",
        )
        Notification.objects.create(
            recipient=other, organization=self.org,
            notification_type=Notification.Type.TICKET_ASSIGNED,
            title="Others", link="/tickets/2",
        )
        resp = self.client.get("/api/notifications/")
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["title"], "Private")


class DashboardCalculationTests(TestCase):
    def test_resolution_time_uses_real_data(self):
        org = Organization.objects.create(name="D", slug="d")
        user = make_user("dash@example.com", org, OrganizationMember.Role.AGENT)
        customer = Customer.objects.create(
            organization=org, name="Dash C", email="dash@example.com"
        )
        started = timezone.now() - timezone.timedelta(days=2)
        resolved = timezone.now() - timezone.timedelta(days=1)
        ticket = Ticket.objects.create(
            reference="T-DASH", subject="S", description="d",
            priority=Ticket.Priority.NORMAL, status=Ticket.Status.RESOLVED,
            customer=customer, organization=org, requested_by=user,
        )
        Ticket.objects.filter(pk=ticket.pk).update(
            created_at=started, resolved_at=resolved,
        )
        ticket.refresh_from_db()
        delta = ticket.resolution_time
        self.assertIsNotNone(delta)
        self.assertAlmostEqual(delta.total_seconds(), 86400, delta=60)


class StaffOnlyEndpointTests(APITestCase):
    """Customers must not reach org-wide staff data (dashboard stats, teams)."""

    def setUp(self):
        self.org = Organization.objects.create(name="SEC Org", slug="sec-org")
        self.agent = make_user(
            "agent@sec.example", self.org, OrganizationMember.Role.AGENT
        )
        self.customer = make_user(
            "cust@sec.example", self.org, OrganizationMember.Role.CUSTOMER
        )
        Team.objects.create(organization=self.org, name="Ops", slug="ops")
        self.client = APIClient()

    def test_customer_cannot_view_dashboard_stats(self):
        self.client.force_authenticate(user=self.customer)
        resp = self.client.get("/api/tickets/dashboard/stats/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_view_dashboard_stats(self):
        self.client.force_authenticate(user=self.agent)
        resp = self.client.get("/api/tickets/dashboard/stats/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_customer_cannot_list_teams(self):
        self.client.force_authenticate(user=self.customer)
        resp = self.client.get(f"/api/organizations/{self.org.id}/teams/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_agent_can_list_teams(self):
        self.client.force_authenticate(user=self.agent)
        resp = self.client.get(f"/api/organizations/{self.org.id}/teams/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class MixedRoleIsolationTests(APITestCase):
    """A user who is staff in one org and a customer in another must not
    inherit staff visibility in the customer-only org."""

    def setUp(self):
        self.customer_org = Organization.objects.create(name="Cust Org", slug="mix-cust")
        self.staff_org = Organization.objects.create(name="Staff Org", slug="mix-staff")
        self.user = User.objects.create_user(
            email="dual@mix.example", full_name="Dual Role", password="Pass123!"
        )
        # Create the staff membership first so a naive `.first()` lookup would
        # treat the user as staff everywhere.
        OrganizationMember.objects.create(
            user=self.user,
            organization=self.staff_org,
            role=OrganizationMember.Role.AGENT,
        )
        OrganizationMember.objects.create(
            user=self.user,
            organization=self.customer_org,
            role=OrganizationMember.Role.CUSTOMER,
        )
        self.own_customer = Customer.objects.create(
            organization=self.customer_org,
            name="Own Profile",
            email="dual@mix.example",
            user=self.user,
        )
        self.other_customer = Customer.objects.create(
            organization=self.customer_org,
            name="Other Customer",
            email="other@mix.example",
        )
        self.staff_org_customer = Customer.objects.create(
            organization=self.staff_org, name="Staff Org Customer", email="s@mix.example"
        )

        def ticket(reference, org, customer):
            return Ticket.objects.create(
                reference=reference,
                subject="Subject",
                description="d",
                priority=Ticket.Priority.NORMAL,
                status=Ticket.Status.OPEN,
                customer=customer,
                organization=org,
                requested_by=self.user,
            )

        self.own_ticket = ticket("MIX-1", self.customer_org, self.own_customer)
        self.other_ticket = ticket("MIX-2", self.customer_org, self.other_customer)
        self.staff_ticket = ticket("MIX-3", self.staff_org, self.staff_org_customer)
        self.client = APIClient()

    def test_ticket_list_applies_role_per_organization(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.get("/api/tickets/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = {row["id"] for row in resp.data["results"]}
        self.assertIn(self.own_ticket.id, ids)
        self.assertIn(self.staff_ticket.id, ids)
        self.assertNotIn(self.other_ticket.id, ids)
