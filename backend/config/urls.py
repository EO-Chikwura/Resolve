from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from django.conf import settings
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from rest_framework.permissions import AllowAny, IsAdminUser


def health_check(request):
    """Liveness probe for load balancers / uptime monitors."""
    return JsonResponse({"status": "ok"})


def _docs_permission():
    # Public docs in local development only; in production they are disabled
    # unless ENABLE_API_DOCS=True, and even then require a Django staff user.
    return [AllowAny] if settings.DEBUG else [IsAdminUser]


class ResolveSchemaView(SpectacularAPIView):
    permission_classes = _docs_permission()


class ResolveSwaggerView(SpectacularSwaggerView):
    permission_classes = _docs_permission()


class ResolveRedocView(SpectacularRedocView):
    permission_classes = _docs_permission()


urlpatterns = [
    path("health", health_check, name="health"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/organizations/", include("organizations.urls")),
    path("api/", include("teams.urls")),
    path("api/", include("customers.urls")),
    path("api/tickets/", include("tickets.urls")),
    path("api/conversations/", include("conversations.urls")),
    path("api/notifications/", include("notifications.urls")),
    path("api/audit/", include("audit.urls")),
]

if settings.ENABLE_API_DOCS:
    urlpatterns += [
        path("api/schema/", ResolveSchemaView.as_view(), name="schema"),
        path(
            "api/docs/",
            ResolveSwaggerView.as_view(url_name="schema"),
            name="swagger-ui",
        ),
        path("api/redoc/", ResolveRedocView.as_view(url_name="schema"), name="redoc"),
    ]

# NOTE: MEDIA_ROOT is intentionally not served by Django or the web server.
# Attachments are private tenant data and are only accessible through the
# authenticated /api/conversations/attachments/<id>/download/ endpoint.
