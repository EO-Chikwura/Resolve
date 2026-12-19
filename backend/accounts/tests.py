from django.core.cache import cache
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase, APIClient
from rest_framework.authtoken.models import Token
from rest_framework import status

from organizations.models import Organization, OrganizationMember
from tasks.models import QueuedTask

User = get_user_model()


class AuthTests(APITestCase):
    def test_register_and_login(self):
        resp = self.client.post(
            "/api/auth/register/",
            {"email": "newuser@example.com", "full_name": "New User", "password": "NewPass123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", resp.data)
        user = User.objects.get(email="newuser@example.com")
        self.assertTrue(user.check_password("NewPass123!"))

        # Login
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "newuser@example.com", "password": "NewPass123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["user"]["email"], "newuser@example.com")

        # Bad password
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "newuser@example.com", "password": "wrong"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_endpoint_requires_auth(self):
        resp = self.client.get("/api/auth/me/")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        user = User.objects.create_user(email="me@example.com", full_name="Me", password="Pass123!")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        resp = self.client.get("/api/auth/me/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["email"], "me@example.com")

    def test_logout(self):
        user = User.objects.create_user(email="out@example.com", full_name="Out", password="Pass123!")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        resp = self.client.post("/api/auth/logout/")
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Token.objects.filter(user=user).exists())
        # The revoked token can no longer authenticate.
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_without_token_row_still_succeeds(self):
        user = User.objects.create_user(email="no-token@example.com", full_name="No Token", password="Pass123!")
        self.client.force_authenticate(user=user)
        resp = self.client.post("/api/auth/logout/")
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_password_reset_does_not_enumerate_accounts(self):
        User.objects.create_user(
            email="known@example.com", full_name="Known", password="Pass123!"
        )
        unknown = self.client.post(
            "/api/auth/password-reset/request/",
            {"email": "unknown@example.com"},
            format="json",
        )
        known = self.client.post(
            "/api/auth/password-reset/request/",
            {"email": "known@example.com"},
            format="json",
        )
        self.assertEqual(unknown.status_code, status.HTTP_200_OK)
        self.assertEqual(known.status_code, status.HTTP_200_OK)
        self.assertEqual(unknown.data, known.data)
        # Only the real account gets an email task.
        tasks = QueuedTask.objects.filter(name="accounts.send_password_reset_email")
        self.assertEqual(tasks.count(), 1)
        self.assertEqual(tasks.first().payload["email"], "known@example.com")

    def test_login_is_throttled(self):
        cache.clear()
        self.addCleanup(cache.clear)
        client = APIClient()
        payload = {"email": "nobody@example.com", "password": "wrong"}
        statuses = [
            client.post("/api/auth/login/", payload, format="json").status_code
            for _ in range(11)
        ]
        self.assertEqual(statuses[:10], [status.HTTP_401_UNAUTHORIZED] * 10)
        self.assertEqual(statuses[10], status.HTTP_429_TOO_MANY_REQUESTS)


class OrganizationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="orguser@example.com", full_name="Org User", password="Pass123!"
        )
        self.client.force_authenticate(user=self.user)

    def test_create_organization_makes_user_owner(self):
        resp = self.client.post(
            "/api/organizations/",
            {"name": "Test Org", "slug": "test-org", "email": "o@test.example"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        org = Organization.objects.get(slug="test-org")
        self.assertEqual(org.owner, self.user)
        self.assertTrue(
            OrganizationMember.objects.filter(
                user=self.user, organization=org, role=OrganizationMember.Role.OWNER
            ).exists()
        )

    def test_user_only_sees_own_organizations(self):
        org_a = Organization.objects.create(name="Org A", slug="org-a")
        Organization.objects.create(name="Org B", slug="org-b")
        OrganizationMember.objects.create(
            user=self.user, organization=org_a, role=OrganizationMember.Role.AGENT
        )
        resp = self.client.get("/api/organizations/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["slug"], "org-a")


class OrganizationIsolationTests(APITestCase):
    """Users must never see another organization's data."""

    def setUp(self):
        self.client = APIClient()
        self.org_a = Organization.objects.create(name="Org A", slug="org-a")
        self.org_b = Organization.objects.create(name="Org B", slug="org-b")
        self.user_a = User.objects.create_user(
            email="a@example.com", full_name="User A", password="Pass123!"
        )
        self.user_b = User.objects.create_user(
            email="b@example.com", full_name="User B", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.user_a, organization=self.org_a, role=OrganizationMember.Role.AGENT
        )
        OrganizationMember.objects.create(
            user=self.user_b, organization=self.org_b, role=OrganizationMember.Role.AGENT
        )

    def test_cannot_list_other_orgs_organizations(self):
        self.client.force_authenticate(user=self.user_a)
        resp = self.client.get("/api/organizations/")
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["id"], self.org_a.id)

    def test_cannot_access_other_org_detail(self):
        self.client.force_authenticate(user=self.user_a)
        resp = self.client.get(f"/api/organizations/{self.org_b.id}/")
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
