from django.urls import path
from . import views

urlpatterns = [
    path(
        "organizations/<int:organization_id>/customers/",
        views.CustomerListCreateView.as_view(),
        name="customer-list-create",
    ),
    path(
        "organizations/<int:organization_id>/customers/<int:customer_id>/",
        views.CustomerDetailView.as_view(),
        name="customer-detail",
    ),
    path(
        "organizations/<int:organization_id>/customers/<int:customer_id>/tickets/",
        views.CustomerTicketsView.as_view(),
        name="customer-tickets",
    ),
]
