"""
Account views: registration, login, logout, profile, password reset.
"""
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db import transaction
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authtoken.models import Token
from rest_framework.throttling import ScopedRateThrottle

from customers.models import Customer
from organizations.models import Organization, OrganizationMember
from tasks.services import enqueue

from .access import has_customer_portal_access, has_staff_portal_access
from .models import User
from .serializers import (
    UserSerializer,
    RegisterSerializer,
    LoginSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
    ChangePasswordSerializer,
)


def _trusted_frontend_origins() -> set[str]:
    origins: set[str] = set()
    for setting_name in ("CORS_ALLOWED_ORIGINS", "CSRF_TRUSTED_ORIGINS"):
        for origin in getattr(settings, setting_name, []) or []:
            if isinstance(origin, str) and origin:
                origins.add(origin.rstrip("/"))
    return origins


def _frontend_base_url(request) -> str:
    """Resolve the frontend origin for links.

    Prefer an allow-listed browser Origin so a production frontend does not
    generate links to a stale deployment alias configured in the environment.
    Never trust an arbitrary Origin (password-reset link poisoning).
    """
    request_origin = (request.headers.get("Origin") or "").strip().rstrip("/")
    if request_origin and request_origin in _trusted_frontend_origins():
        return request_origin
    configured = getattr(settings, "FRONTEND_BASE_URL", "") or ""
    return str(configured).rstrip("/")


class _PublicView(APIView):
    permission_classes = [AllowAny]


class RegisterView(_PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save(staff_onboarding=True)
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class CustomerRegisterView(_PublicView):
    """Atomically onboard a self-service customer portal account.

    Creates the user, a personal organization, a CUSTOMER membership, and the
    linked customer profile in one transaction so a failure never leaves a
    half-registered account behind.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save(staff_onboarding=False)
            organization = Organization.objects.create(
                name=user.full_name, owner=user
            )
            OrganizationMember.objects.create(
                user=user,
                organization=organization,
                role=OrganizationMember.Role.CUSTOMER,
                invited_by=user,
            )
            Customer.objects.create(
                organization=organization,
                user=user,
                name=user.full_name,
                email=user.email,
            )
            token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


def _portal_mismatch_response(requested_portal: str, suggested_portal: str):
    if suggested_portal == "staff":
        detail = (
            "This email is registered for the staff portal. Please sign in "
            "through the staff portal to access your account."
        )
    else:
        detail = (
            "This email is registered for the customer portal. Please sign in "
            "through the customer portal to access your account."
        )
    return Response(
        {
            "code": "portal_mismatch",
            "detail": detail,
            "portal": requested_portal,
            "suggested_portal": suggested_portal,
        },
        status=status.HTTP_403_FORBIDDEN,
    )


def _portal_not_available_response(portal: str):
    return Response(
        {
            "code": "portal_not_available",
            "detail": f"This account is not enabled for the {portal} portal.",
            "portal": portal,
        },
        status=status.HTTP_403_FORBIDDEN,
    )


class LoginView(_PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]
        portal = serializer.validated_data["portal"]
        user = authenticate(request, email=email, password=password)
        if not user:
            # Legacy accounts created before email normalization may be stored
            # with uppercase characters. Accept a case-insensitive match only
            # when it identifies exactly one account (never guess among dupes).
            matches = list(User.objects.filter(email__iexact=email)[:2])
            if len(matches) == 1:
                candidate = matches[0]
                if candidate.is_active and candidate.check_password(password):
                    user = candidate
        if not user:
            # Keep unknown-email and wrong-password responses identical, and
            # only reveal a portal mismatch after credentials are verified.
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        staff_access = has_staff_portal_access(user)
        customer_access = has_customer_portal_access(user)
        allowed = customer_access if portal == "customer" else staff_access
        if not allowed:
            other_access = staff_access if portal == "customer" else customer_access
            if other_access:
                suggested = "staff" if portal == "customer" else "customer"
                return _portal_mismatch_response(portal, suggested)
            return _portal_not_available_response(portal)

        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Revoke every API token for this user (works for token and session
        # authenticated requests, and never fails when no token row exists).
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"old_password": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save()
        # Invalidate existing tokens so the user must re-authenticate.
        Token.objects.filter(user=user).delete()
        return Response({"detail": "Password changed successfully."})


class PasswordResetRequestView(_PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        # Always succeed to avoid account enumeration.
        user = User.objects.filter(email=email).first()
        if user is None:
            matches = list(User.objects.filter(email__iexact=email)[:2])
            user = matches[0] if len(matches) == 1 else None
        if user is None:
            return Response({"detail": "If an account exists, a reset link will be sent."})
        token = PasswordResetTokenGenerator().make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        reset_url = f"{_frontend_base_url(request)}/reset-password/{uid}/{token}"
        # Deliver via the background task queue (see `manage.py process_tasks`).
        enqueue(
            "accounts.send_password_reset_email",
            {"email": email, "reset_url": reset_url},
        )
        return Response({"detail": "If an account exists, a reset link will be sent."})


class PasswordResetConfirmView(_PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data["token"]
        password = serializer.validated_data["password"]
        # The token is signed with the user's pk embedded; verify by trying all users.
        # Django's token generator binds to the user, so we look up via uidb64 sent by client.
        uidb64 = request.data.get("uid")
        if not uidb64:
            return Response({"detail": "Missing user id."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except (ValueError, User.DoesNotExist, OverflowError):
            return Response({"detail": "Invalid reset link."}, status=status.HTTP_400_BAD_REQUEST)
        if not PasswordResetTokenGenerator().check_token(user, token):
            return Response({"detail": "Invalid or expired reset link."}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)
        user.save()
        Token.objects.filter(user=user).delete()
        return Response({"detail": "Password has been reset. Please log in."})
