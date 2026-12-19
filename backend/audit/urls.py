from django.urls import path
from . import views

urlpatterns = [
    path("", views.AuditLogListView.as_view(), name="audit-log-list"),
    path(
        "tickets/<int:ticket_id>/",
        views.TicketAuditLogView.as_view(),
        name="ticket-audit-log",
    ),
]
