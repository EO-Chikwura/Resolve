"""
Customer views.
"""
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied

from organizations.models import OrganizationMember
from common.permissions import OrganizationScoped, IsOrgStaff

from .models import Customer
from .serializers import CustomerSerializer


class CustomerListCreateView(generics.ListCreateAPIView):
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, IsOrgStaff]

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            if not OrganizationMember.objects.filter(
                user=user, organization_id=org_id, is_active=True
            ).exists():
                raise NotFound()
        return Customer.objects.filter(organization_id=org_id)

    def perform_create(self, serializer):
        org_id = self.kwargs["organization_id"]
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=org_id, is_active=True
            ).first()
            if not membership or not membership.is_agent:
                raise PermissionDenied("Only staff can create customers.")
        serializer.save(organization_id=org_id)


class CustomerDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, IsOrgStaff, OrganizationScoped]
    lookup_url_kwarg = "customer_id"

    def get_queryset(self):
        org_id = self.kwargs["organization_id"]
        return Customer.objects.filter(organization_id=org_id)


class CustomerTicketsView(generics.ListAPIView):
    """Tickets belonging to a customer. Accessible to staff in the org or the customer's linked user."""

    serializer_class = None  # set dynamically below
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        from tickets.models import Ticket
        from tickets.serializers import TicketSerializer

        self.serializer_class = TicketSerializer
        customer = get_object_or_404(
            Customer, id=self.kwargs["customer_id"], organization_id=self.kwargs["organization_id"]
        )
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            from organizations.models import OrganizationMember

            membership = OrganizationMember.objects.filter(
                user=user, organization_id=customer.organization_id, is_active=True
            ).first()
            if membership and membership.is_agent:
                return Ticket.objects.filter(customer=customer)
            if customer.user_id == user.id:
                return Ticket.objects.filter(customer=customer)
            return Ticket.objects.none()
        return Ticket.objects.filter(customer=customer)

    def get_serializer_class(self):
        return self.serializer_class
