from django.urls import path
from . import views

urlpatterns = [
    path("", views.TicketListCreateView.as_view(), name="ticket-list-create"),
    path("<int:ticket_id>/", views.TicketDetailView.as_view(), name="ticket-detail"),
    path(
        "categories/",
        views.TicketCategoryListCreateView.as_view(),
        name="ticket-category-list-create",
    ),
    path(
        "<int:ticket_id>/messages/",
        views.TicketMessageListCreateView.as_view(),
        name="ticket-message-list-create",
    ),
    path("bulk/", views.TicketBulkActionView.as_view(), name="ticket-bulk-action"),
    path("dashboard/stats/", views.DashboardStatsView.as_view(), name="dashboard-stats"),
]
