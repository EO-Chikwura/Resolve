"""
Team views.
"""
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, NotFound

from organizations.models import OrganizationMember
from common.permissions import OrganizationScoped, IsOrgManager, IsOrgStaff

from .models import Team, TeamMember
from .serializers import TeamSerializer, TeamMemberSerializer


class TeamListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamSerializer
    # Team names, managers and head-counts are internal staff data.
    permission_classes = [IsAuthenticated, IsOrgStaff]

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            if not OrganizationMember.objects.filter(
                user=user, organization_id=org_id, is_active=True
            ).exists():
                from rest_framework.exceptions import NotFound

                raise NotFound()
        return Team.objects.filter(organization_id=org_id)

    def perform_create(self, serializer):
        org_id = self.kwargs["organization_id"]
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=org_id, is_active=True
            ).first()
            if not membership or not membership.is_manager:
                raise PermissionDenied("Only managers can create teams.")
        serializer.save(organization_id=org_id)


class TeamDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TeamSerializer
    permission_classes = [IsAuthenticated, IsOrgStaff, OrganizationScoped]
    lookup_url_kwarg = "team_id"

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        return Team.objects.filter(organization_id=org_id)

    def perform_update(self, serializer):
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            team = self.get_object()
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=team.organization_id, is_active=True
            ).first()
            if not membership or not membership.is_manager:
                raise PermissionDenied("Only managers can update teams.")
        serializer.save()

    def perform_destroy(self, instance):
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=instance.organization_id, is_active=True
            ).first()
            if not membership or not membership.is_manager:
                raise PermissionDenied("Only managers can delete teams.")
        instance.delete()


class TeamMemberListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamMemberSerializer
    permission_classes = [IsAuthenticated, IsOrgManager]

    def get_queryset(self):
        team = self._get_team()
        return team.memberships.select_related("user").all()

    def perform_create(self, serializer):
        team = self._get_team()
        serializer.save(team=team)

    def _get_team(self):
        org_id = self.kwargs["organization_id"]
        team_id = self.kwargs["team_id"]
        team = get_object_or_404(Team, id=team_id, organization_id=org_id)
        self.check_object_permissions(self.request, team)
        return team


class TeamMemberDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TeamMemberSerializer
    permission_classes = [IsAuthenticated, IsOrgManager]
    lookup_url_kwarg = "membership_id"

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        team_id = self.kwargs["team_id"]
        return TeamMember.objects.filter(team_id=team_id, team__organization_id=org_id)

    def perform_destroy(self, instance):
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            if instance.user_id == user.id:
                raise PermissionDenied("You cannot remove yourself from a team.")
        instance.delete()
