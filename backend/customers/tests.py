from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from customers.models import Customer
from organizations.models import Organization, OrganizationMember

User = get_user_model()


class CustomerPermissionTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Cust Org", slug="cust-org")
        self.agent = User.objects.create_user(
            email="agent@cust.example", full_name="Agent", password="Pass123!"
        )
        self.customer_user = User.objects.create_user(
            email="customer@cust.example", full_name="Customer", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.agent, organization=self.org, role=OrganizationMember.Role.AGENT
        )
        OrganizationMember.objects.create(
            user=self.customer_user,
            organization=self.org,
            role=OrganizationMember.Role.CUSTOMER,
        )
        self.customer = Customer.objects.create(
            organization=self.org,
            name="Customer One",
            email="customer@cust.example",
            user=self.customer_user,
        )
        self.client = APIClient()

    def test_customer_cannot_list_or_read_customer_directory(self):
        self.client.force_authenticate(user=self.customer_user)
        listed = self.client.get(f"/api/organizations/{self.org.id}/customers/")
        self.assertEqual(listed.status_code, status.HTTP_403_FORBIDDEN)
        detail = self.client.get(
            f"/api/organizations/{self.org.id}/customers/{self.customer.id}/"
        )
        self.assertEqual(detail.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_list_customers(self):
        self.client.force_authenticate(user=self.agent)
        listed = self.client.get(f"/api/organizations/{self.org.id}/customers/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["results"][0]["id"], self.customer.id)
