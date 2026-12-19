from rest_framework import serializers

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    ticket_count = serializers.SerializerMethodField(read_only=True)
    open_ticket_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id",
            "organization",
            "user",
            "name",
            "email",
            "phone",
            "company",
            "is_active",
            "created_at",
            "updated_at",
            "ticket_count",
            "open_ticket_count",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]

    def get_ticket_count(self, obj):
        return obj.ticket_count

    def get_open_ticket_count(self, obj):
        return obj.open_ticket_count
