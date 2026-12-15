"""Investor demo only; never import from production settings."""
from .settings import *
import dj_database_url

DATABASES = {"default": dj_database_url.parse(os.environ["DATABASE_URL"], ssl_require=True)}
ALLOWED_HOSTS = [os.environ["RENDER_EXTERNAL_HOSTNAME"], "localhost", "127.0.0.1"]
DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
SMS_BACKEND = "core.sms.ConsoleSMSBackend"
MIDDLEWARE.insert(0, "transport_platform.demo_settings.DemoReadOnly")
MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1, "whitenoise.middleware.WhiteNoiseMiddleware")
STATIC_URL = "/static/"

class DemoReadOnly:
    """Visitors can browse and log in, but cannot create or change business data."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import JsonResponse
        if request.method == "POST" and request.path in {
            "/api/auth/otp/request/", "/api/auth/otp/resend/",
            "/api/auth/otp/login/", "/api/auth/otp/verify/",
        }:
            import json
            try:
                phone = json.loads(request.body).get("phone", "")
            except (ValueError, AttributeError):
                return JsonResponse({"detail": "Invalid request."}, status=400)
            if phone not in {"+000000000002", "+000000000003"}:
                return JsonResponse({"detail": "Compte de démonstration non autorisé."}, status=403)
            from core.models import CustomUser
            if not CustomUser.objects.filter(phone=phone, is_active=True, is_staff=False,
                    is_superuser=False, deleted_at__isnull=True,
                    email__in=["customer@demo.example.invalid", "driver@demo.example.invalid"]).exists():
                return JsonResponse({"detail": "Compte de démonstration non autorisé."}, status=403)
            return self.get_response(request)
        import re
        from datetime import datetime, timezone
        course_action = re.fullmatch(r"/api/courses/([^/]+)/(accept|arriving|picked-up|complete|cancel)/", request.path)
        create = request.method == "POST" and request.path == "/api/courses/"
        online = request.method == "PATCH" and request.path == "/api/drivers/set-online/"
        if create or online or (request.method == "POST" and course_action):
            from rest_framework_simplejwt.authentication import JWTAuthentication
            from rest_framework.exceptions import AuthenticationFailed
            from rest_framework_simplejwt.exceptions import InvalidToken
            from core.models import Course
            try:
                if datetime.now(timezone.utc) >= datetime.fromisoformat(os.environ.get("DEMO_OTP_EXPIRES", "")):
                    return JsonResponse({"detail": "Demo expired."}, status=403)
                auth = JWTAuthentication().authenticate(request)
            except (AuthenticationFailed, InvalidToken, ValueError, TypeError):
                return JsonResponse({"detail": "Demo authentication required."}, status=401)
            if not auth:
                return JsonResponse({"detail": "Demo authentication required."}, status=401)
            user = auth[0]
            customer = user.email == "customer@demo.example.invalid" and user.user_type == "customer"
            driver = user.email == "driver@demo.example.invalid" and user.user_type == "driver"
            if user.is_staff or user.is_superuser or not user.is_active or user.deleted_at is not None:
                return JsonResponse({"detail": "Forbidden."}, status=403)
            allowed = (create and customer) or (online and driver)
            if course_action and request.method == "POST":
                pk, action = course_action.groups()
                from django.core.exceptions import ValidationError
                try:
                    qs = Course.objects.filter(pk=pk, deleted_at__isnull=True,
                        customer__user__email="customer@demo.example.invalid")
                    if action == "accept" and driver:
                        allowed = qs.filter(driver__isnull=True, status="requested").exists()
                    elif action == "cancel" and customer:
                        allowed = qs.filter(customer__user=user).exists()
                    elif driver and action in {"arriving", "picked-up", "complete", "cancel"}:
                        allowed = qs.filter(driver__user=user).exists()
                except (ValueError, ValidationError):
                    allowed = False
            if allowed:
                return self.get_response(request)
            return JsonResponse({"detail": "Demo operation forbidden."}, status=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not (
            request.method == "POST" and request.path in {
                "/api/auth/token/", "/api/auth/token/refresh/", "/api/auth/logout/"
            }
        ):
            return JsonResponse({"detail": "Démonstration en lecture seule."}, status=403)
        return self.get_response(request)
