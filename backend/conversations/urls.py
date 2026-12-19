from django.urls import path
from . import views

urlpatterns = [
    path(
        "messages/<int:message_id>/attachments/",
        views.AttachmentCreateView.as_view(),
        name="attachment-create",
    ),
    path(
        "attachments/<int:attachment_id>/download/",
        views.AttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
    path(
        "attachments/<int:attachment_id>/",
        views.AttachmentDetailView.as_view(),
        name="attachment-detail",
    ),
]
