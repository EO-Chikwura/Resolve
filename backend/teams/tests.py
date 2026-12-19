from django.test import TestCase
from rest_framework.test import APITestCase, APIClient
from rest_framework import status

from accounts.models import User
from organizations.models import Organization, OrganizationMember
from teams.models import Team, TeamMember


class TeamTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="T", slug="t")
        self.manager = User.objects.create_user(
            email="m@example.com", full_name="M", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.manager, organization=self.org, role=OrganizationMember.Role.MANAGER
        )
        self.agent = User.objects.create_user(
            email="a@example.com", full_name="A", password="Pass123!"
        )
        OrganizationMember.objects.create(
            user=self.agent, organization=self.org, role=OrganizationMember.Role.AGENT
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.manager)

    def test_manager_can_create_team(self):
        resp = self.client.post(
            f"/api/organizations/{self.org.id}/teams/",
            {"name": "Hardware", "slug": "hardware"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertTrue(Team.objects.filter(slug="hardware").exists())

    def test_agent_cannot_create_team(self):
        self.client.force_authenticate(user=self.agent)
        resp = self.client.post(
            f"/api/organizations/{self.org.id}/teams/",
            {"name": "Hardware", "slug": "hardware"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_team_member_management(self):
        team = Team.objects.create(
            organization=self.org, name="Team", slug="team"
        )
        resp = self.client.post(
            f"/api/organizations/{self.org.id}/teams/{team.id}/members/",
            {"user_id": self.agent.id, "role": TeamMember.Role.MEMBER},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        member_id = resp.data["id"]
        self.assertTrue(TeamMember.objects.filter(team=team, user=self.agent).exists())

        resp = self.client.delete(
            f"/api/organizations/{self.org.id}/teams/{team.id}/members/{member_id}/"
        )
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(TeamMember.objects.filter(id=member_id).exists())


class SecurityTests(APITestCase):
    def test_unauthenticated_requests_are_rejected(self):
        endpoints = [
            "/api/tickets/",
            "/api/organizations/",
            "/api/notifications/unread-count/",
        ]
        for url in endpoints:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
