"""
Audit log views.
"""
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from organizations.models import OrganizationMember
from common.permissions import OrganizationScoped

from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = AuditLog.objects.select_related("actor").all()
        if user.is_platform_admin or user.is_superuser:
            qs = qs
        else:
            # Audit history is staff-only org data; customers must not see
            # other tickets, actors or internal-note activity.
            staff_roles = [
                OrganizationMember.Role.OWNER,
                OrganizationMember.Role.MANAGER,
                OrganizationMember.Role.AGENT,
            ]
            staff_org_ids = list(
                OrganizationMember.objects.filter(
                    user=user, is_active=True, role__in=staff_roles
                ).values_list("organization_id", flat=True)
            )
            if not staff_org_ids:
                raise PermissionDenied("Only support staff can view audit logs.")
            qs = qs.filter(organization_id__in=staff_org_ids)

        organization = self.request.query_params.get("organization")
        if organization and (user.is_platform_admin or user.is_superuser):
            qs = qs.filter(organization_id=organization)
        object_type = self.request.query_params.get("object_type")
        if object_type:
            qs = qs.filter(object_type=object_type)
        object_id = self.request.query_params.get("object_id")
        if object_id:
            qs = qs.filter(object_id=object_id)
        return qs


class TicketAuditLogView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, OrganizationScoped]

    def get_queryset(self):
        ticket = get_object_or_404(
            __import__("tickets.models", fromlist=["Ticket"]).Ticket,
            id=self.kwargs["ticket_id"],
        )
        self.check_object_permissions(self.request, ticket)
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            if not OrganizationMember.objects.filter(
                user=user, organization_id=ticket.organization_id, is_active=True
            ).exists():
                from rest_framework.exceptions import NotFound

                raise NotFound()
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=ticket.organization_id, is_active=True
            ).first()
            if membership.role == OrganizationMember.Role.CUSTOMER:
                if ticket.customer.user_id != user.id:
                    raise NotFound()
        return AuditLog.objects.filter(
            object_type="Ticket", object_id=ticket.id
        ).order_by("-created_at")
