"""Investor demo only; never import from production settings."""
from .settings import *
import dj_database_url

DATABASES = {"default": dj_database_url.parse(os.environ["DATABASE_URL"], ssl_require=True)}
ALLOWED_HOSTS = [os.environ["RENDER_EXTERNAL_HOSTNAME"], "localhost", "127.0.0.1"]
DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
MIDDLEWARE.insert(0, "transport_platform.demo_settings.DemoReadOnly")
MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1, "whitenoise.middleware.WhiteNoiseMiddleware")
STATIC_URL = "/static/"

class DemoReadOnly:
    """Visitors can browse and log in, but cannot create or change business data."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import JsonResponse
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not (
            request.method == "POST" and request.path in {
                "/api/auth/token/", "/api/auth/token/refresh/", "/api/auth/logout/"
            }
        ):
            return JsonResponse({"detail": "Démonstration en lecture seule."}, status=403)
        return self.get_response(request)
