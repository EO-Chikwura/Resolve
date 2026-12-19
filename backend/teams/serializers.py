from rest_framework import serializers

from accounts.models import User
from .models import Team, TeamMember
from accounts.serializers import UserSerializer


class TeamSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField(read_only=True)
    open_ticket_count = serializers.SerializerMethodField(read_only=True)
    manager_name = serializers.CharField(source="manager.full_name", read_only=True)

    class Meta:
        model = Team
        fields = [
            "id",
            "organization",
            "name",
            "slug",
            "description",
            "manager",
            "manager_name",
            "is_active",
            "created_at",
            "updated_at",
            "member_count",
            "open_ticket_count",
        ]
        read_only_fields = ["id", "organization", "slug", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.member_count

    def get_open_ticket_count(self, obj):
        return obj.open_ticket_count()


class TeamMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )

    class Meta:
        model = TeamMember
        fields = ["id", "team", "user", "user_id", "role", "is_active", "created_at"]
        read_only_fields = ["id", "team", "created_at"]
