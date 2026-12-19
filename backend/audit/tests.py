from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from audit.models import AuditLog
from organizations.models import Organization, OrganizationMember

User = get_user_model()


class AuditLogPermissionTests(APITestCase):
    def setUp(self):
        self.org_a = Organization.objects.create(name="Audit A", slug="audit-a")
        self.org_b = Organization.objects.create(name="Audit B", slug="audit-b")
        self.staff_a = User.objects.create_user(
            email="staff-a@audit.example", full_name="Staff A", password="Pass123!"
        )
        self.customer_a = User.objects.create_user(
            email="cust-a@audit.example", full_name="Cust A", password="Pass123!"
        )
        self.staff_b = User.objects.create_user(
            email="staff-b@audit.example", full_name="Staff B", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.staff_a, organization=self.org_a, role=OrganizationMember.Role.AGENT
        )
        OrganizationMember.objects.create(
            user=self.customer_a, organization=self.org_a, role=OrganizationMember.Role.CUSTOMER
        )
        OrganizationMember.objects.create(
            user=self.staff_b, organization=self.org_b, role=OrganizationMember.Role.AGENT
        )
        self.log_a = AuditLog.objects.create(
            actor=self.staff_a,
            organization=self.org_a,
            action="ticket_created",
            object_type="Ticket",
            object_id=1,
            object_repr="A-1",
        )
        self.log_b = AuditLog.objects.create(
            actor=self.staff_b,
            organization=self.org_b,
            action="ticket_created",
            object_type="Ticket",
            object_id=2,
            object_repr="B-1",
        )
        self.client = APIClient()

    def test_customer_cannot_list_audit_logs(self):
        self.client.force_authenticate(user=self.customer_a)
        resp = self.client.get("/api/audit/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_only_sees_own_organization_audit_logs(self):
        self.client.force_authenticate(user=self.staff_a)
        resp = self.client.get("/api/audit/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [row["id"] for row in resp.data["results"]]
        self.assertEqual(ids, [self.log_a.id])
        self.assertNotIn(self.log_b.id, ids)
