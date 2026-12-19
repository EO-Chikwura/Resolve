from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_email",
            "organization",
            "action",
            "object_type",
            "object_id",
            "object_repr",
            "details",
            "created_at",
        ]
        read_only_fields = fields
