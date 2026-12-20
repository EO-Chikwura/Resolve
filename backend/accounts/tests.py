from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase, APIClient
from rest_framework.authtoken.models import Token
from rest_framework import status

from customers.models import Customer
from organizations.models import Organization, OrganizationMember
from tasks.models import QueuedTask
from tickets.models import Ticket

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
        self.assertEqual(resp.data["owner"], self.user.id)
        self.assertEqual(resp.data["slug"], "test-org")
        self.assertIn("id", resp.data)
        org = Organization.objects.get(slug="test-org")
        self.assertEqual(org.id, resp.data["id"])
        self.assertEqual(org.owner, self.user)
        self.assertTrue(
            OrganizationMember.objects.filter(
                user=self.user, organization=org, role=OrganizationMember.Role.OWNER
            ).exists()
        )

    def test_create_organization_rejects_duplicate_slug(self):
        first = self.client.post(
            "/api/organizations/",
            {"name": "First Org", "slug": "shared-slug"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post(
            "/api/organizations/",
            {"name": "Second Org", "slug": "shared-slug"},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", second.data)
        self.assertEqual(Organization.objects.filter(slug="shared-slug").count(), 1)

    def test_create_organization_generates_unique_slug_when_omitted(self):
        first = self.client.post(
            "/api/organizations/", {"name": "Acme Support"}, format="json"
        )
        second = self.client.post(
            "/api/organizations/", {"name": "Acme Support"}, format="json"
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED, second.data)
        self.assertEqual(first.data["slug"], "acme-support")
        self.assertEqual(second.data["slug"], "acme-support-2")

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


class RegisterValidationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_register_rejects_invalid_input_without_creating_user(self):
        cases = [
            ({"email": "bad-email", "full_name": "Test User", "password": "LongEnough1"}, "email"),
            ({"email": "short@example.com", "full_name": "Test User", "password": "short"}, "password"),
            ({"email": "missing@example.com", "password": "LongEnough1"}, "full_name"),
        ]
        for payload, field in cases:
            with self.subTest(field=field):
                resp = self.client.post("/api/auth/register/", payload, format="json")
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, resp.data)
        self.assertEqual(User.objects.count(), 0)

    def test_register_rejects_duplicate_email(self):
        payload = {
            "email": "duplicate@example.com",
            "full_name": "First User",
            "password": "LongEnough1",
        }
        first = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post(
            "/api/auth/register/",
            {**payload, "full_name": "Second User"},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", second.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_rejects_duplicate_email_with_different_case(self):
        first = self.client.post(
            "/api/auth/register/",
            {
                "email": "olachikwura@gmail.com",
                "full_name": "First User",
                "password": "LongEnough1",
            },
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post(
            "/api/auth/register/",
            {
                "email": "Olachikwura@gmail.com",
                "full_name": "Second User",
                "password": "LongEnough1",
            },
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", second.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_stores_email_lowercased(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "email": "MixedCase@Example.COM",
                "full_name": "Mixed Case",
                "password": "LongEnough1",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["user"]["email"], "mixedcase@example.com")
        self.assertEqual(User.objects.get().email, "mixedcase@example.com")


class EmailNormalizationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_customer_registration_rejects_existing_staff_email_ignoring_case(self):
        staff = self.client.post(
            "/api/auth/register/",
            {
                "email": "olachikwura@gmail.com",
                "full_name": "Staff User",
                "password": "StrongPass123!",
            },
            format="json",
        )
        self.assertEqual(staff.status_code, status.HTTP_201_CREATED)
        customer = self.client.post(
            "/api/auth/register/customer/",
            {
                "email": "Olachikwura@gmail.com",
                "full_name": "Customer User",
                "password": "StrongPass123!",
            },
            format="json",
        )
        self.assertEqual(customer.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", customer.data)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Organization.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    def test_login_accepts_different_email_case(self):
        User.objects.create_user(
            email="login@example.com", full_name="Login User", password="StrongPass123!"
        )
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "LOGIN@Example.COM", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK, resp.data)
        self.assertEqual(resp.data["user"]["email"], "login@example.com")

    def test_login_accepts_legacy_mixed_case_account(self):
        # Simulate an account created before normalization.
        legacy = User(email="Legacy@Example.com", full_name="Legacy User")
        legacy.set_password("StrongPass123!")
        legacy.save()
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "legacy@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK, resp.data)
        self.assertEqual(resp.data["user"]["email"], "Legacy@Example.com")

    def test_password_reset_finds_account_case_insensitively(self):
        User.objects.create_user(
            email="resetcase@example.com", full_name="Reset User", password="StrongPass123!"
        )
        resp = self.client.post(
            "/api/auth/password-reset/request/",
            {"email": "ResetCase@Example.com"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            QueuedTask.objects.filter(name="accounts.send_password_reset_email").count(), 1
        )


class CustomerRegistrationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _payload(self, **overrides):
        data = {
            "full_name": "Casey Customer",
            "email": "casey@example.com",
            "password": "StrongPass123!",
        }
        data.update(overrides)
        return data

    def test_customer_registration_onboards_linked_portal_account(self):
        resp = self.client.post(
            "/api/auth/register/customer/", self._payload(), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertIn("token", resp.data)
        user = User.objects.get(email="casey@example.com")
        self.assertTrue(user.check_password("StrongPass123!"))
        org = Organization.objects.get(owner=user)
        self.assertEqual(org.name, "Casey Customer")
        self.assertEqual(org.slug, "casey-customer")
        membership = OrganizationMember.objects.get(user=user, organization=org)
        self.assertEqual(membership.role, OrganizationMember.Role.CUSTOMER)
        customer = Customer.objects.get(user=user, organization=org)
        self.assertEqual(customer.name, "Casey Customer")
        self.assertEqual(customer.email, "casey@example.com")
        self.assertEqual(resp.data["user"]["organization_ids"], [org.id])

        # The freshly registered customer can use the portal endpoints.
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {resp.data['token']}")
        memberships = self.client.get("/api/organizations/memberships/")
        self.assertEqual(memberships.status_code, status.HTTP_200_OK)
        self.assertEqual(len(memberships.data["results"]), 1)
        self.assertEqual(
            memberships.data["results"][0]["user_membership_role"], "customer"
        )
        ticket = self.client.post(
            "/api/tickets/",
            {
                "subject": "Need help",
                "description": "My first portal ticket.",
                "priority": "normal",
            },
            format="json",
        )
        self.assertEqual(ticket.status_code, status.HTTP_201_CREATED, ticket.data)
        created = Ticket.objects.get(id=ticket.data["id"])
        self.assertEqual(created.organization, org)
        self.assertEqual(created.customer, customer)

    def test_customer_registration_generates_unique_org_slugs(self):
        first = self.client.post(
            "/api/auth/register/customer/",
            self._payload(email="casey1@example.com"),
            format="json",
        )
        second = self.client.post(
            "/api/auth/register/customer/",
            self._payload(email="casey2@example.com"),
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED, second.data)
        slugs = set(Organization.objects.values_list("slug", flat=True))
        self.assertEqual(slugs, {"casey-customer", "casey-customer-2"})

    def test_customer_registration_duplicate_email_creates_nothing(self):
        first = self.client.post(
            "/api/auth/register/customer/", self._payload(), format="json"
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post(
            "/api/auth/register/customer/",
            self._payload(full_name="Another Name"),
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", second.data)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Organization.objects.count(), 1)
        self.assertEqual(Customer.objects.count(), 1)

    def test_customer_registration_rejects_invalid_input(self):
        resp = self.client.post(
            "/api/auth/register/customer/",
            self._payload(email="not-an-email", password="short"),
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", resp.data)
        self.assertIn("password", resp.data)
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Organization.objects.count(), 0)

    def test_customer_registration_is_atomic_on_onboarding_failure(self):
        with patch(
            "customers.models.Customer.objects.create",
            side_effect=RuntimeError("onboarding failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    "/api/auth/register/customer/", self._payload(), format="json"
                )
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Organization.objects.count(), 0)
        self.assertEqual(OrganizationMember.objects.count(), 0)


class PasswordResetLinkTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(
            email="reset@example.com", full_name="Reset User", password="Pass123!"
        )

    @override_settings(
        FRONTEND_BASE_URL="https://stale-deploy.vercel.app",
        CORS_ALLOWED_ORIGINS=["https://resolve-peach-rho.vercel.app"],
        CSRF_TRUSTED_ORIGINS=["https://resolve-peach-rho.vercel.app"],
    )
    def test_password_reset_link_prefers_trusted_request_origin(self):
        resp = self.client.post(
            "/api/auth/password-reset/request/",
            {"email": self.user.email},
            format="json",
            HTTP_ORIGIN="https://resolve-peach-rho.vercel.app",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        task = QueuedTask.objects.get(name="accounts.send_password_reset_email")
        self.assertTrue(
            task.payload["reset_url"].startswith(
                "https://resolve-peach-rho.vercel.app/reset-password/"
            )
        )

    @override_settings(
        FRONTEND_BASE_URL="https://configured.example",
        CORS_ALLOWED_ORIGINS=["https://resolve-peach-rho.vercel.app"],
        CSRF_TRUSTED_ORIGINS=["https://resolve-peach-rho.vercel.app"],
    )
    def test_password_reset_link_ignores_untrusted_origin(self):
        resp = self.client.post(
            "/api/auth/password-reset/request/",
            {"email": self.user.email},
            format="json",
            HTTP_ORIGIN="https://attacker.example",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        task = QueuedTask.objects.get(name="accounts.send_password_reset_email")
        self.assertTrue(
            task.payload["reset_url"].startswith(
                "https://configured.example/reset-password/"
            )
        )


class ResolveDuplicateAccountsCommandTests(TestCase):
    def _make_legacy_user(self, email, full_name, with_empty_org=False):
        user = User(email=email, full_name=full_name)
        user.set_password("StrongPass123!")
        user.save()
        if with_empty_org:
            org = Organization.objects.create(name=full_name, owner=user)
            OrganizationMember.objects.create(
                user=user,
                organization=org,
                role=OrganizationMember.Role.OWNER,
            )
        return user

    def _run(self, **options):
        from io import StringIO
        from django.core.management import call_command

        out = StringIO()
        call_command("resolve_duplicate_accounts", stdout=out, **options)
        return out.getvalue()

    def test_dry_run_reports_duplicates_without_deleting(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user(
            "Olachikwura@gmail.com", "Duplicate User", with_empty_org=True
        )
        output = self._run(email="olachikwura@gmail.com")
        self.assertIn("Duplicate email group", output)
        self.assertIn(f"id={staff.id}", output)
        self.assertIn(f"id={dup.id}", output)
        self.assertIn("Dry run only", output)
        self.assertTrue(User.objects.filter(id=staff.id).exists())
        self.assertTrue(User.objects.filter(id=dup.id).exists())
        self.assertTrue(Organization.objects.filter(owner=dup).exists())

    def test_apply_removes_safe_duplicate_and_its_empty_org(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user(
            "Olachikwura@gmail.com", "Duplicate User", with_empty_org=True
        )
        output = self._run(
            email="OLACHIKWURA@gmail.com",
            keep_id=staff.id,
            apply=True,
        )
        self.assertIn("Kept user", output)
        self.assertTrue(User.objects.filter(id=staff.id).exists())
        self.assertFalse(User.objects.filter(id=dup.id).exists())
        self.assertFalse(Organization.objects.filter(owner_id=dup.id).exists())
        self.assertFalse(
            OrganizationMember.objects.filter(user_id=dup.id).exists()
        )

    def test_apply_refuses_duplicate_with_customer_profile(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user(
            "Olachikwura@gmail.com", "Duplicate User", with_empty_org=True
        )
        org = Organization.objects.get(owner=dup)
        Customer.objects.create(
            organization=org, user=dup, name="Duplicate User", email=dup.email
        )
        from django.core.management.base import CommandError

        with self.assertRaisesMessage(CommandError, "Refusing to delete"):
            self._run(email="olachikwura@gmail.com", keep_id=staff.id, apply=True)
        self.assertTrue(User.objects.filter(id=dup.id).exists())
        self.assertTrue(Organization.objects.filter(owner=dup).exists())

    def test_apply_refuses_keep_id_not_in_group(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        self._make_legacy_user("Olachikwura@gmail.com", "Duplicate User")
        outsider = User.objects.create_user(
            email="other@example.com", full_name="Other", password="StrongPass123!"
        )
        from django.core.management.base import CommandError

        with self.assertRaisesMessage(CommandError, "is not in the duplicate group"):
            self._run(email="olachikwura@gmail.com", keep_id=outsider.id, apply=True)
        self.assertTrue(User.objects.filter(id=staff.id).exists())

    def test_dry_run_preview_with_keep_id_shows_proposed_actions(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user(
            "Olachikwura@gmail.com", "Duplicate User", with_empty_org=True
        )
        output = self._run(email="olachikwura@gmail.com", keep_id=staff.id)
        self.assertIn("would keep", output)
        self.assertIn("would delete", output)
        self.assertIn("Dry run only", output)
        self.assertTrue(User.objects.filter(id=staff.id).exists())
        self.assertTrue(User.objects.filter(id=dup.id).exists())

    def test_apply_refuses_duplicate_in_shared_organization(self):
        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user("Olachikwura@gmail.com", "Duplicate User")
        other = User.objects.create_user(
            email="other@example.com", full_name="Other", password="StrongPass123!"
        )
        shared = Organization.objects.create(name="Shared Org", owner=other)
        OrganizationMember.objects.create(
            user=dup, organization=shared, role=OrganizationMember.Role.CUSTOMER
        )
        from django.core.management.base import CommandError

        with self.assertRaisesMessage(CommandError, "shared organization"):
            self._run(email="olachikwura@gmail.com", keep_id=staff.id, apply=True)
        self.assertTrue(User.objects.filter(id=dup.id).exists())
        self.assertTrue(Organization.objects.filter(id=shared.id).exists())

    def test_apply_refuses_duplicate_with_team_or_audit_activity(self):
        from django.core.management.base import CommandError
        from audit.models import AuditLog
        from teams.models import Team, TeamMember

        staff = self._make_legacy_user("olachikwura@gmail.com", "Staff User")
        dup = self._make_legacy_user(
            "Olachikwura@gmail.com", "Duplicate User", with_empty_org=True
        )
        org = Organization.objects.get(owner=dup)
        team = Team.objects.create(organization=org, name="Support", slug="support")
        TeamMember.objects.create(team=team, user=dup)
        with self.assertRaisesMessage(CommandError, "team memberships"):
            self._run(email="olachikwura@gmail.com", keep_id=staff.id, apply=True)
        TeamMember.objects.all().delete()
        Team.objects.all().delete()

        AuditLog.objects.create(
            actor=dup,
            organization=org,
            action="test_action",
            object_type="Test",
            object_id=1,
        )
        with self.assertRaisesMessage(CommandError, "audit log entries as actor"):
            self._run(email="olachikwura@gmail.com", keep_id=staff.id, apply=True)
        self.assertTrue(User.objects.filter(id=dup.id).exists())
        self.assertTrue(Organization.objects.filter(id=org.id).exists())
