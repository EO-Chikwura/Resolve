"""
Conversation views (private message attachments).
Message list/create lives in the tickets app since messages belong to a ticket.

Attachments are private tenant data:
- Uploads/downloads/deletes require access to the message's ticket and message
  visibility (customers can only touch public messages on their own tickets).
- Files are never served from a public /media directory; downloads are streamed
  through an authenticated endpoint (works for local and private S3 storage).
"""
import os
from django.conf import settings
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from organizations.models import OrganizationMember
from .models import ALLOWED_ATTACHMENT_EXTENSIONS, Attachment, Message
from .serializers import AttachmentSerializer


def _is_platform_admin(user) -> bool:
    return bool(
        getattr(user, "is_platform_admin", False)
        or getattr(user, "is_superuser", False)
    )


def _accessible_message(user, message_id):
    """Return the message only if ``user`` may see it; otherwise raise 404."""
    message = get_object_or_404(
        Message.objects.select_related("ticket", "ticket__customer"), id=message_id
    )
    if _is_platform_admin(user):
        return message

    ticket = message.ticket
    membership = OrganizationMember.objects.filter(
        user=user, organization_id=ticket.organization_id, is_active=True
    ).first()
    if not membership:
        raise NotFound()

    if membership.is_agent:
        return message

    # Customer: only their own tickets and only public messages. Internal
    # notes must look non-existent to customers.
    if not ticket.customer or ticket.customer.user_id != user.id:
        raise NotFound()
    if message.message_type == Message.Type.INTERNAL:
        raise NotFound()
    return message


def _safe_filename(name: str) -> str:
    # Strip any directory components (Unix or Windows) and limit length.
    base = os.path.basename(name.replace("\\", "/")).strip()
    return base[:255]


def _validate_upload(uploaded_file):
    if uploaded_file.size <= 0:
        return "The uploaded file is empty."
    max_bytes = getattr(settings, "ATTACHMENT_MAX_SIZE_BYTES", 10 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        return f"File too large. Maximum allowed size is {max_mb:g} MB."
    safe_name = _safe_filename(uploaded_file.name or "")
    extension = os.path.splitext(safe_name)[1].lower().lstrip(".")
    if not safe_name or extension not in ALLOWED_ATTACHMENT_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_ATTACHMENT_EXTENSIONS))
        return f"Unsupported file type. Allowed extensions: {allowed}."
    return None


class AttachmentCreateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, message_id):
        message = _accessible_message(request.user, message_id)

        if not request.FILES.get("file"):
            return Response(
                {"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST
            )

        uploaded_file = request.FILES["file"]
        error = _validate_upload(uploaded_file)
        if error:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)

        safe_name = _safe_filename(uploaded_file.name)
        uploaded_file.name = safe_name
        attachment = Attachment.objects.create(
            message=message,
            ticket=message.ticket,
            file=uploaded_file,
            filename=safe_name,
            content_type=uploaded_file.content_type or "application/octet-stream",
            size=uploaded_file.size,
            uploaded_by=request.user,
        )
        return Response(
            AttachmentSerializer(attachment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AttachmentDownloadView(APIView):
    """Authenticated download; streams the private file through Django."""

    permission_classes = [IsAuthenticated]

    def get(self, request, attachment_id):
        attachment = get_object_or_404(
            Attachment.objects.select_related(
                "message", "message__ticket", "message__ticket__customer"
            ),
            pk=attachment_id,
        )
        _accessible_message(request.user, attachment.message_id)
        if not attachment.file:
            raise NotFound()

        try:
            file_handle = attachment.file.open("rb")
        except (FileNotFoundError, OSError):
            raise NotFound()

        response = FileResponse(
            file_handle,
            content_type=attachment.content_type or "application/octet-stream",
        )
        response["Content-Disposition"] = content_disposition_header(
            True, attachment.filename or "attachment"
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


class AttachmentDetailView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AttachmentSerializer
    lookup_url_kwarg = "attachment_id"

    def get_object(self):
        attachment = get_object_or_404(
            Attachment.objects.select_related(
                "message", "message__ticket", "message__ticket__customer"
            ),
            pk=self.kwargs["attachment_id"],
        )
        _accessible_message(self.request.user, attachment.message_id)
        self.check_object_permissions(self.request, attachment)
        return attachment

    def perform_destroy(self, instance):
        user = self.request.user
        if not _is_platform_admin(user) and instance.uploaded_by_id != user.id:
            raise PermissionDenied("You can only delete your own attachments.")
        if instance.file:
            instance.file.delete(save=False)
        instance.delete()
