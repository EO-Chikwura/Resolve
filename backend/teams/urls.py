from django.urls import path
from . import views

urlpatterns = [
    path(
        "organizations/<int:organization_id>/teams/",
        views.TeamListCreateView.as_view(),
        name="team-list-create",
    ),
    path(
        "organizations/<int:organization_id>/teams/<int:team_id>/",
        views.TeamDetailView.as_view(),
        name="team-detail",
    ),
    path(
        "organizations/<int:organization_id>/teams/<int:team_id>/members/",
        views.TeamMemberListCreateView.as_view(),
        name="team-member-list-create",
    ),
    path(
        "organizations/<int:organization_id>/teams/<int:team_id>/members/<int:membership_id>/",
        views.TeamMemberDetailView.as_view(),
        name="team-member-detail",
    ),
]
