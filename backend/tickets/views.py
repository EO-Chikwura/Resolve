"""
Ticket views with filtering, search, pagination, and lifecycle management.
"""
from django.db.models import Q, Count, Avg, F
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError

from accounts.models import User
from organizations.models import OrganizationMember
from teams.models import Team
from customers.models import Customer
from common.permissions import OrganizationScoped, CanManageTicket

from .models import Ticket, TicketCategory
from .serializers import TicketSerializer, TicketCategorySerializer
from conversations.models import Message
from conversations.serializers import MessageSerializer
from notifications.models import Notification
from audit.models import AuditLog


def _audit(user, organization, action, object_type, object_id, object_repr="", details=None):
    AuditLog.objects.create(
        actor=user,
        organization=organization,
        action=action,
        object_type=object_type,
        object_id=object_id,
        object_repr=str(object_repr),
        details=details or {},
    )


def _notify(recipient, organization, ticket, notification_type, title, message="", link=""):
    if recipient:
        Notification.objects.create(
            recipient=recipient,
            organization=organization,
            ticket=ticket,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link or f"/tickets/{ticket.reference}",
        )


class TicketListCreateView(generics.ListCreateAPIView):
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        base = Ticket.objects.select_related(
            "category", "customer", "team", "assigned_agent", "requested_by"
        ).order_by("-created_at")
        if user.is_platform_admin or user.is_superuser:
            queryset = base.all()
        else:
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
            customer_org_ids = list(
                OrganizationMember.objects.filter(
                    user=user,
                    is_active=True,
                    role=OrganizationMember.Role.CUSTOMER,
                ).values_list("organization_id", flat=True)
            )
            # Staff see every ticket in their staff orgs; in orgs where the
            # user is only a customer they see strictly their own tickets.
            queryset = base.filter(
                Q(organization_id__in=staff_org_ids)
                | Q(organization_id__in=customer_org_ids, customer__user=user)
            ).distinct()

        # Filters
        status = self.request.query_params.get("status")
        if status:
            queryset = queryset.filter(status=status)
        priority = self.request.query_params.get("priority")
        if priority:
            queryset = queryset.filter(priority=priority)
        team = self.request.query_params.get("team")
        if team:
            queryset = queryset.filter(team_id=team)
        assigned_agent = self.request.query_params.get("assigned_agent")
        if assigned_agent:
            queryset = queryset.filter(assigned_agent_id=assigned_agent)
        customer = self.request.query_params.get("customer")
        if customer:
            queryset = queryset.filter(customer_id=customer)
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category_id=category)
        organization = self.request.query_params.get("organization")
        if organization and (user.is_platform_admin or user.is_superuser):
            queryset = queryset.filter(organization_id=organization)

        # My tickets shortcuts
        mine = self.request.query_params.get("mine")
        if mine == "true":
            queryset = queryset.filter(assigned_agent=user)
        unassigned = self.request.query_params.get("unassigned")
        if unassigned == "true":
            queryset = queryset.filter(assigned_agent__isnull=True)

        # Search
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(reference__icontains=search)
                | Q(subject__icontains=search)
                | Q(description__icontains=search)
                | Q(customer__name__icontains=search)
                | Q(customer__email__icontains=search)
            )
        return queryset.distinct()

    def perform_create(self, serializer):
        user = self.request.user
        is_admin = user.is_platform_admin or user.is_superuser
        customer = serializer.validated_data.get("customer")
        if is_admin:
            if not customer:
                raise ValidationError({"customer_id": ["This field is required."]})
            organization = customer.organization
        else:
            if customer:
                organization = customer.organization
                membership = OrganizationMember.objects.filter(
                    user=user, organization=organization, is_active=True
                ).first()
                if not membership:
                    raise PermissionDenied("You are not a member of this organization.")
                if (
                    membership.role == OrganizationMember.Role.CUSTOMER
                    and customer.user_id != user.id
                ):
                    raise PermissionDenied("Customers can only create their own tickets.")
            else:
                # Customers may omit customer_id; default to their own profile.
                membership = OrganizationMember.objects.filter(
                    user=user, is_active=True, role=OrganizationMember.Role.CUSTOMER
                ).first()
                if membership:
                    customer = Customer.objects.filter(
                        organization_id=membership.organization_id, user=user
                    ).first()
                if not customer:
                    raise ValidationError({"customer_id": ["This field is required."]})
                organization = customer.organization
        ticket = serializer.save(
            organization=organization, customer=customer, requested_by=user
        )
        _audit(
            user, organization, "ticket_created", "Ticket", ticket.id,
            ticket.reference, {"status": ticket.status, "priority": ticket.priority},
        )
        _notify(
            ticket.assigned_agent, organization, ticket,
            Notification.Type.TICKET_CREATED,
            f"New ticket {ticket.reference}",
            ticket.subject,
        )


class TicketDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated, OrganizationScoped]
    lookup_url_kwarg = "ticket_id"

    def get_queryset(self):
        user = self.request.user
        base = Ticket.objects.select_related(
            "category", "customer", "team", "assigned_agent", "requested_by"
        )
        if user.is_platform_admin or user.is_superuser:
            return base.all()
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
        customer_org_ids = list(
            OrganizationMember.objects.filter(
                user=user,
                is_active=True,
                role=OrganizationMember.Role.CUSTOMER,
            ).values_list("organization_id", flat=True)
        )
        # Staff see all tickets in their staff orgs; customers only see their
        # own tickets in orgs where they hold the customer role.
        return base.filter(
            Q(organization_id__in=staff_org_ids)
            | Q(organization_id__in=customer_org_ids, customer__user=user)
        ).distinct()

    def perform_update(self, serializer):
        user = self.request.user
        ticket = self.get_object()
        old_status = ticket.status
        old_agent = ticket.assigned_agent_id
        old_team = ticket.team_id
        old_priority = ticket.priority

        # Staff-only actions check: customers may only edit certain own fields.
        if not (user.is_platform_admin or user.is_superuser):
            membership = OrganizationMember.objects.filter(
                user=user, organization_id=ticket.organization_id, is_active=True
            ).first()
            is_staff = bool(membership and membership.is_agent)
            if not is_staff:
                # Customer: only allow status -> closed/reopen on own ticket and no staff fields.
                allowed = {"status"}
                for field in list(serializer.validated_data.keys()):
                    if field not in allowed:
                        raise PermissionDenied(
                            f"Customers cannot update the {field} field."
                        )
                if ticket.customer.user_id != user.id:
                    raise PermissionDenied("Customers can only update their own tickets.")

        updated = serializer.save()

        changes = {}
        if old_status != updated.status:
            changes["status"] = {"from": old_status, "to": updated.status}
            if updated.status == Ticket.Status.RESOLVED and not updated.resolved_at:
                pass  # resolved_at set by model
        if old_priority != updated.priority:
            changes["priority"] = {"from": old_priority, "to": updated.priority}
        if old_team != updated.team_id:
            changes["team"] = {"from": old_team, "to": updated.team_id}
        if old_agent != updated.assigned_agent_id:
            changes["assigned_agent"] = {"from": old_agent, "to": updated.assigned_agent_id}

        if changes:
            _audit(
                user,
                ticket.organization,
                "ticket_updated",
                "Ticket",
                ticket.id,
                ticket.reference,
                changes,
            )
            # Notifications for assignment / status / priority changes.
            if "assigned_agent" in changes:
                to_agent = changes["assigned_agent"]["to"]
                from_agent = changes["assigned_agent"]["from"]
                if to_agent:
                    _notify(
                        updated.assigned_agent,
                        ticket.organization,
                        ticket,
                        Notification.Type.TICKET_ASSIGNED,
                        f"You were assigned to {ticket.reference}",
                        ticket.subject,
                    )
                if from_agent and from_agent != to_agent:
                    _notify(
                        User.objects.filter(id=from_agent).first(),
                        ticket.organization,
                        ticket,
                        Notification.Type.TICKET_UNASSIGNED,
                        f"You were unassigned from {ticket.reference}",
                        ticket.subject,
                    )
            if "status" in changes:
                _notify(
                    ticket.assigned_agent,
                    ticket.organization,
                    ticket,
                    Notification.Type.STATUS_CHANGE,
                    f"{ticket.reference} status changed to {updated.status}",
                    ticket.subject,
                )
            if "priority" in changes:
                _notify(
                    ticket.assigned_agent,
                    ticket.organization,
                    ticket,
                    Notification.Type.PRIORITY_CHANGE,
                    f"{ticket.reference} priority changed to {updated.priority}",
                    ticket.subject,
                )


class TicketCategoryListCreateView(generics.ListCreateAPIView):
    serializer_class = TicketCategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = TicketCategory.objects.all()
        if not (user.is_platform_admin or user.is_superuser):
            org_ids = user.get_organization_ids()
            qs = qs.filter(organization_id__in=org_ids)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            org_id = serializer.validated_data["organization"].id
            if not OrganizationMember.objects.filter(
                user=user, organization_id=org_id, is_active=True, role__in=[
                    OrganizationMember.Role.OWNER,
                    OrganizationMember.Role.MANAGER,
                ],
            ).exists():
                raise PermissionDenied("Only managers can create categories.")
        serializer.save()


class TicketMessageListCreateView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        ticket = self._get_ticket()
        user = self.request.user
        qs = Message.objects.filter(ticket=ticket).select_related("author")
        if not (user.is_platform_admin or user.is_superuser):
            from organizations.models import OrganizationMember

            membership = OrganizationMember.objects.filter(
                user=user, organization_id=ticket.organization_id, is_active=True
            ).first()
            is_staff = bool(membership and membership.is_agent)
            if not is_staff:
                # Customers see only public messages.
                qs = qs.filter(message_type=Message.Type.PUBLIC)
        return qs.order_by("created_at")

    def _get_ticket(self):
        ticket = get_object_or_404(Ticket, id=self.kwargs["ticket_id"])
        self.check_object_permissions(self.request, ticket)
        user = self.request.user
        if not (user.is_platform_admin or user.is_superuser):
            from organizations.models import OrganizationMember

            membership = OrganizationMember.objects.filter(
                user=user, organization_id=ticket.organization_id, is_active=True
            ).first()
            if not membership:
                raise NotFound()
            if membership.role == OrganizationMember.Role.CUSTOMER:
                if ticket.customer.user_id != user.id:
                    raise NotFound()
        return ticket

    def perform_create(self, serializer):
        ticket = self._get_ticket()
        user = self.request.user
        from organizations.models import OrganizationMember

        membership = OrganizationMember.objects.filter(
            user=user, organization_id=ticket.organization_id, is_active=True
        ).first()
        is_staff = bool(membership and membership.is_agent)

        message_type = serializer.validated_data.get("message_type", Message.Type.PUBLIC)
        if message_type == Message.Type.INTERNAL and not is_staff:
            raise PermissionDenied("Only staff can create internal notes.")

        customer = None
        if not is_staff:
            customer = ticket.customer

        message = serializer.save(
            ticket=ticket,
            author=user,
            customer=customer,
            message_type=message_type,
        )

        # Audit
        AuditLog.objects.create(
            actor=user,
            organization=ticket.organization,
            action=("internal_note_added" if message_type == Message.Type.INTERNAL else "public_reply_added"),
            object_type="Message",
            object_id=message.id,
            object_repr=ticket.reference,
            details={"ticket": ticket.reference, "message_type": message_type},
        )

        # Notify the ticket's assigned agent / staff of new activity (excluding author).
        actors = {user.id}
        if ticket.assigned_agent_id:
            actors.add(ticket.assigned_agent_id)
        # Notify staff in org except author
        staff_users = (
            OrganizationMember.objects.filter(
                organization=ticket.organization, is_active=True,
                role__in=[OrganizationMember.Role.OWNER, OrganizationMember.Role.MANAGER, OrganizationMember.Role.AGENT],
            )
            .exclude(user_id__in=actors)
            .values_list("user", flat=True)
        )
        title = f"New internal note on {ticket.reference}" if message_type == Message.Type.INTERNAL else f"New reply on {ticket.reference}"
        for staff_id in staff_users:
            Notification.objects.create(
                recipient_id=staff_id,
                organization=ticket.organization,
                ticket=ticket,
                notification_type=(
                    Notification.Type.INTERNAL_NOTE if message_type == Message.Type.INTERNAL else Notification.Type.STAFF_REPLY
                ),
                title=title,
                message=message.body[:200],
                link=f"/tickets/{ticket.reference}",
            )


class DashboardStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not (user.is_platform_admin or user.is_superuser):
            # Dashboard metrics are org-wide staff data — customers must not
            # see them (they only ever get their own tickets via the portal).
            if not OrganizationMember.objects.filter(
                user=user,
                is_active=True,
                role__in=[
                    OrganizationMember.Role.OWNER,
                    OrganizationMember.Role.MANAGER,
                    OrganizationMember.Role.AGENT,
                ],
            ).exists():
                raise PermissionDenied(
                    "Only support staff can view dashboard statistics."
                )
        tickets = Ticket.objects.all()
        if not (user.is_platform_admin or user.is_superuser):
            org_ids = user.get_organization_ids()
            tickets = tickets.filter(organization_id__in=org_ids)

        total = tickets.count()
        open_tickets = tickets.filter(
            status__in=[Ticket.Status.NEW, Ticket.Status.OPEN, Ticket.Status.PENDING]
        ).count()
        pending = tickets.filter(status=Ticket.Status.PENDING).count()
        resolved = tickets.filter(status=Ticket.Status.RESOLVED).count()
        closed = tickets.filter(status=Ticket.Status.CLOSED).count()
        unassigned = tickets.filter(assigned_agent__isnull=True).count()

        resolved_tickets_qs = tickets.filter(
            status=Ticket.Status.RESOLVED, resolved_at__isnull=False
        )
        avg = resolved_tickets_qs.aggregate(
            avg_seconds=Avg(F("resolved_at") - F("created_at"))
        )["avg_seconds"]
        average_resolution_time = avg.total_seconds() if avg else None

        by_status = dict(
            tickets.values_list("status").annotate(c=Count("id")).values_list("status", "c")
        )
        by_priority = dict(
            tickets.values_list("priority").annotate(c=Count("id")).values_list("priority", "c")
        )

        # Volume over last 30 days
        from datetime import timedelta

        since = timezone.now() - timedelta(days=29)
        over_time = (
            tickets.filter(created_at__gte=since)
            .extra(select={"date": "date(created_at)"})
            .values("date")
            .annotate(c=Count("id"))
            .order_by("date")
        )
        tickets_over_time = [
            {"date": str(row["date"]), "count": row["c"]} for row in over_time
        ]

        # Team workload
        team_workload = []
        teams_qs = Team.objects.all()
        if not (user.is_platform_admin or user.is_superuser):
            teams_qs = teams_qs.filter(organization_id__in=user.get_organization_ids())
        for team in teams_qs:
            total_t = team.tickets.count()
            open_t = team.tickets.filter(
                status__in=[Ticket.Status.NEW, Ticket.Status.OPEN, Ticket.Status.PENDING]
            ).count()
            team_workload.append({
                "team": team.name,
                "open": open_t,
                "total": total_t,
            })

        return Response({
            "total_tickets": total,
            "open_tickets": open_tickets,
            "pending_tickets": pending,
            "resolved_tickets": resolved,
            "closed_tickets": closed,
            "unassigned_tickets": unassigned,
            "average_resolution_time": average_resolution_time,
            "tickets_by_status": by_status,
            "tickets_by_priority": by_priority,
            "tickets_over_time": tickets_over_time,
            "team_workload": team_workload,
        })


class TicketBulkActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ticket_ids = request.data.get("ticket_ids", [])
        action = request.data.get("action")
        if not ticket_ids or not action:
            return Response({"detail": "ticket_ids and action are required."}, status=status.HTTP_400_BAD_REQUEST)
        if action not in ("assign", "status", "priority"):
            return Response({"detail": "Unsupported bulk action."}, status=status.HTTP_400_BAD_REQUEST)
        if action == "priority" and request.data.get("priority") not in Ticket.Priority.values:
            return Response({"detail": "Invalid priority."}, status=status.HTTP_400_BAD_REQUEST)
        if action == "status" and request.data.get("status") not in Ticket.Status.values:
            return Response({"detail": "Invalid status."}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        staff_roles = [
            OrganizationMember.Role.OWNER,
            OrganizationMember.Role.MANAGER,
            OrganizationMember.Role.AGENT,
        ]
        if user.is_platform_admin or user.is_superuser:
            tickets = Ticket.objects.filter(id__in=ticket_ids)
        else:
            staff_org_ids = list(
                OrganizationMember.objects.filter(
                    user=user, is_active=True, role__in=staff_roles
                ).values_list("organization_id", flat=True)
            )
            if not staff_org_ids:
                raise PermissionDenied("Only support staff can perform bulk actions.")
            tickets = Ticket.objects.filter(
                id__in=ticket_ids, organization_id__in=staff_org_ids
            )
        if not tickets.exists():
            return Response({"detail": "No accessible tickets found."}, status=status.HTTP_404_NOT_FOUND)

        updated = 0
        for ticket in tickets:
            if action == "assign" and request.data.get("assigned_agent_id"):
                agent_id = request.data["assigned_agent_id"]
                if not OrganizationMember.objects.filter(
                    user_id=agent_id,
                    organization_id=ticket.organization_id,
                    is_active=True,
                    role__in=staff_roles,
                ).exists():
                    continue
                ticket.assigned_agent_id = agent_id
                ticket.save()
                updated += 1
            elif action == "status" and request.data.get("status"):
                if ticket.can_transition_to(request.data["status"]):
                    ticket.status = request.data["status"]
                    ticket.save()
                    updated += 1
            elif action == "priority" and request.data.get("priority"):
                ticket.priority = request.data["priority"]
                ticket.save()
                updated += 1
        return Response({"updated": updated})
