from rest_framework import serializers

from accounts.models import User
from customers.models import Customer
from teams.models import Team
from .models import Ticket, TicketCategory
from customers.serializers import CustomerSerializer
from teams.serializers import TeamSerializer
from teams.serializers import TeamSerializer
from accounts.serializers import UserSerializer


class TicketCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketCategory
        fields = [
            "id",
            "organization",
            "name",
            "slug",
            "description",
            "color",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "slug", "created_at"]


class TicketSerializer(serializers.ModelSerializer):
    category = TicketCategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=TicketCategory.objects.all(),
        source="category",
        write_only=True,
        required=False,
        allow_null=True,
    )
    customer = CustomerSerializer(read_only=True)
    customer_id = serializers.PrimaryKeyRelatedField(
        queryset=Customer.objects.all(),
        source="customer",
        write_only=True,
        required=False,
        allow_null=True,
    )
    team = TeamSerializer(read_only=True)
    team_id = serializers.PrimaryKeyRelatedField(
        queryset=Team.objects.all(),
        source="team",
        write_only=True,
        required=False,
        allow_null=True,
    )
    assigned_agent = UserSerializer(read_only=True)
    assigned_agent_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source="assigned_agent",
        write_only=True,
        required=False,
        allow_null=True,
    )
    resolution_time = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Ticket
        fields = [
            "id",
            "reference",
            "subject",
            "description",
            "status",
            "priority",
            "category",
            "category_id",
            "customer",
            "customer_id",
            "organization",
            "team",
            "team_id",
            "assigned_agent",
            "assigned_agent_id",
            "requested_by",
            "created_at",
            "updated_at",
            "resolved_at",
            "closed_at",
            "resolution_time",
        ]
        read_only_fields = [
            "id",
            "reference",
            "organization",
            "requested_by",
            "created_at",
            "updated_at",
            "resolved_at",
            "closed_at",
        ]

    def get_resolution_time(self, obj):
        delta = obj.resolution_time
        return delta.total_seconds() if delta else None

    def validate_status(self, value):
        instance = self.instance
        if instance and instance.status != value:
            if not instance.can_transition_to(value):
                raise serializers.ValidationError(
                    f"Cannot transition from {instance.status} to {value}."
                )
        return value

    def validate(self, attrs):
        # Team and agent must belong to the same organization.
        team = attrs.get("team")
        assigned_agent = attrs.get("assigned_agent")
        organization = None
        if self.instance:
            organization = self.instance.organization
        elif "customer" in attrs:
            organization = attrs["customer"].organization
        if team is not None and organization is not None and team.organization_id != organization.id:
            raise serializers.ValidationError(
                {"team": "Team must belong to the same organization as the ticket."}
            )
        if assigned_agent is not None and organization is not None:
            from organizations.models import OrganizationMember

            if not OrganizationMember.objects.filter(
                user=assigned_agent,
                organization=organization,
                is_active=True,
                role__in=[
                    OrganizationMember.Role.OWNER,
                    OrganizationMember.Role.MANAGER,
                    OrganizationMember.Role.AGENT,
                ],
            ).exists():
                raise serializers.ValidationError(
                    {"assigned_agent": "Assigned agent must be staff in the organization."}
                )
        return attrs
