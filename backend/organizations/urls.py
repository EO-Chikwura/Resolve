from django.urls import path
from . import views

urlpatterns = [
    path(
        "",
        views.OrganizationListCreateView.as_view(),
        name="organization-list-create",
    ),
    path(
        "<int:organization_id>/",
        views.OrganizationDetailView.as_view(),
        name="organization-detail",
    ),
    path(
        "<int:organization_id>/memberships/",
        views.OrganizationMembershipListCreateView.as_view(),
        name="organization-membership-list-create",
    ),
    path(
        "<int:organization_id>/memberships/<int:membership_id>/",
        views.OrganizationMembershipDetailView.as_view(),
        name="organization-membership-detail",
    ),
    path(
        "memberships/",
        views.UserMembershipsView.as_view(),
        name="user-memberships",
    ),
]
