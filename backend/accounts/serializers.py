"""
Account serializers.
"""
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    organization_ids = serializers.SerializerMethodField(read_only=True)
    is_platform_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "is_platform_admin",
            "is_active",
            "date_joined",
            "organization_ids",
        ]
        read_only_fields = ["id", "email", "date_joined", "is_platform_admin", "organization_ids"]

    def get_organization_ids(self, obj):
        return obj.get_organization_ids()


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=True)
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            staff_onboarding=validated_data.get("staff_onboarding", False),
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)
    portal = serializers.ChoiceField(
        choices=("staff", "customer"),
        required=False,
        default="staff",
        help_text="Portal being signed in to: staff or customer.",
    )

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate_email(self, value):
        # Never reveal whether an account exists; the view always returns the
        # same response and only enqueues an email when a user is found.
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)
    password = serializers.CharField(write_only=True, min_length=8)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, min_length=8)
