from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from organizations.models import Organization, OrganizationMember

User = get_user_model()


class OrganizationUpdatePermissionTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Patch Org", slug="patch-org")
        self.owner = User.objects.create_user(
            email="owner@patch.example", full_name="Owner", password="Pass123!"
        )
        self.agent = User.objects.create_user(
            email="agent@patch.example", full_name="Agent", password="Pass123!"
        )
        self.customer = User.objects.create_user(
            email="customer@patch.example", full_name="Customer", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.owner, organization=self.org, role=OrganizationMember.Role.OWNER
        )
        OrganizationMember.objects.create(
            user=self.agent, organization=self.org, role=OrganizationMember.Role.AGENT
        )
        OrganizationMember.objects.create(
            user=self.customer,
            organization=self.org,
            role=OrganizationMember.Role.CUSTOMER,
        )
        self.client = APIClient()

    def test_customer_and_agent_cannot_update_organization(self):
        for user in (self.customer, self.agent):
            self.client.force_authenticate(user=user)
            resp = self.client.patch(
                f"/api/organizations/{self.org.id}/", {"name": "Hacked"}, format="json"
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, "Patch Org")

    def test_owner_can_update_organization(self):
        self.client.force_authenticate(user=self.owner)
        resp = self.client.patch(
            f"/api/organizations/{self.org.id}/", {"name": "Renamed"}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK, resp.data)
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, "Renamed")
