from django.db import transaction
from rest_framework import serializers

from .models import Organization, OrganizationMember
from accounts.models import User
from accounts.serializers import UserSerializer


class OrganizationSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField(read_only=True)
    user_membership_role = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "email",
            "phone",
            "address",
            "website",
            "settings",
            "is_active",
            "created_at",
            "updated_at",
            "owner",
            "member_count",
            "user_membership_role",
        ]
        read_only_fields = ["id", "slug", "owner", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.memberships.filter(is_active=True).count()

    def get_user_membership_role(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        membership = obj.memberships.filter(user=request.user, is_active=True).first()
        return membership.role if membership else None


class OrganizationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "email",
            "phone",
            "address",
            "website",
            "settings",
            "owner",
        ]
        read_only_fields = ["id", "owner"]
        # An omitted/blank slug is generated from the name (with a unique
        # suffix on collision) by Organization.save().
        extra_kwargs = {"slug": {"required": False, "allow_blank": True}}

    def validate(self, attrs):
        if not attrs.get("slug"):
            attrs.pop("slug", None)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context.get("request")
        user = request.user if request and request.user.is_authenticated else None
        organization = Organization.objects.create(owner=user, **validated_data)
        if user:
            OrganizationMember.objects.create(
                user=user,
                organization=organization,
                role=OrganizationMember.Role.OWNER,
                invited_by=user,
            )
            # Creating the first organization completes staff onboarding; from
            # here on staff portal access comes from the explicit owner role.
            if getattr(user, "staff_onboarding", False):
                user.staff_onboarding = False
                user.save(update_fields=["staff_onboarding"])
        return organization


class OrganizationMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )

    class Meta:
        model = OrganizationMember
        fields = [
            "id",
            "user",
            "user_id",
            "role",
            "is_active",
            "created_at",
            "updated_at",
            "invited_by",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "invited_by"]
