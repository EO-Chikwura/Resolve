from rest_framework import serializers

from .models import Message, Attachment
from accounts.serializers import UserSerializer


class AttachmentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id",
            "message",
            "ticket",
            "file_url",
            "filename",
            "content_type",
            "size",
            "uploaded_by",
            "created_at",
        ]
        read_only_fields = ["id", "file_url", "uploaded_by", "created_at"]

    def get_file_url(self, obj):
        # Always point at the authenticated download endpoint — never expose
        # the underlying storage URL of a private attachment.
        path = f"/api/conversations/attachments/{obj.id}/download/"
        request = self.context.get("request")
        if request:
            return request.build_absolute_uri(path)
        return path


class MessageSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    attachments = AttachmentSerializer(many=True, read_only=True)
    is_internal = serializers.BooleanField(read_only=True)

    class Meta:
        model = Message
        fields = [
            "id",
            "ticket",
            "author",
            "customer",
            "body",
            "message_type",
            "is_internal",
            "is_edited",
            "attachments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "ticket", "author", "customer", "created_at", "updated_at"]

    def validate(self, attrs):
        return attrs
