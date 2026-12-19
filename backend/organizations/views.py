"""
Organization and membership views.
"""
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from .models import Organization, OrganizationMember
from .serializers import (
    OrganizationSerializer,
    OrganizationCreateSerializer,
    OrganizationMemberSerializer,
)
from common.permissions import IsPlatformAdmin, OrganizationScoped, IsOrgManager


class OrganizationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_platform_admin or user.is_superuser:
            return Organization.objects.all()
        return Organization.objects.filter(
            memberships__user=user, memberships__is_active=True
        ).distinct()

    def get_serializer_class(self):
        if self.request.method == "POST":
            return OrganizationCreateSerializer
        return OrganizationSerializer

    def perform_create(self, serializer):
        serializer.save()


class OrganizationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, OrganizationScoped]
    lookup_url_kwarg = "organization_id"

    def get_queryset(self):
        user = self.request.user
        if user.is_platform_admin or user.is_superuser:
            return Organization.objects.all()
        return Organization.objects.filter(
            memberships__user=user, memberships__is_active=True
        ).distinct()

    def perform_destroy(self, instance):
        # Only a platform admin or the org owner may delete an organization.
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            membership = instance.memberships.filter(user=user, is_active=True).first()
            if not membership or membership.role != OrganizationMember.Role.OWNER:
                from rest_framework.exceptions import PermissionDenied

                raise PermissionDenied("Only the organization owner can delete it.")
        instance.delete()

    def perform_update(self, serializer):
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            org = self.get_object()
            membership = org.memberships.filter(user=user, is_active=True).first()
            if not membership or not membership.is_manager:
                from rest_framework.exceptions import PermissionDenied

                raise PermissionDenied(
                    "Only organization owners or managers can update the organization."
                )
        serializer.save()


class OrganizationMembershipListCreateView(generics.ListCreateAPIView):
    serializer_class = OrganizationMemberSerializer
    permission_classes = [IsAuthenticated, IsOrgManager]

    def get_queryset(self):
        org = self._get_organization()
        return org.memberships.select_related("user").all()

    def perform_create(self, serializer):
        org = self._get_organization()
        serializer.save(organization=org, invited_by=self.request.user)

    def _get_organization(self):
        org_id = self.kwargs["organization_id"]
        org = get_object_or_404(Organization, id=org_id)
        self.check_object_permissions(self.request, org)
        return org


class OrganizationMembershipDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrganizationMemberSerializer
    permission_classes = [IsAuthenticated, IsOrgManager]
    lookup_url_kwarg = "membership_id"

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        return OrganizationMember.objects.filter(organization_id=org_id)

    def perform_destroy(self, instance):
        user = self.request.user
        # Prevent a non-platform-admin from removing themselves as the last owner.
        if not (user.is_platform_admin or user.is_superuser):
            if instance.user_id == user.id and instance.role == OrganizationMember.Role.OWNER:
                owner_count = OrganizationMember.objects.filter(
                    organization=instance.organization,
                    role=OrganizationMember.Role.OWNER,
                    is_active=True,
                ).count()
                if owner_count <= 1:
                    from rest_framework.exceptions import PermissionDenied

                    raise PermissionDenied(
                        "Cannot remove the last organization owner."
                    )
        instance.delete()


class UserMembershipsView(generics.ListAPIView):
    """Organizations the current user belongs to (for the org switcher)."""

    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_platform_admin or user.is_superuser:
            return Organization.objects.all()
        return Organization.objects.filter(
            memberships__user=user, memberships__is_active=True
        ).distinct()
