import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.templatetags.static import static
from django.urls import reverse_lazy

BASE_DIR = Path(__file__).resolve().parent.parent


def csv_env(name, default):
    return [
        value.strip() for value in os.getenv(name, default).split(",") if value.strip()
    ]


debug_setting = os.getenv("DJANGO_DEBUG", "true").lower()
if debug_setting not in {"true", "false"}:
    raise ImproperlyConfigured("DJANGO_DEBUG must be true or false.")
DEBUG = debug_setting == "true"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY") or (
    "django-insecure-local-development-only-key-for-clothing" if DEBUG else ""
)
ALLOWED_HOSTS = csv_env(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend" if DEBUG else ""
)
if not SECRET_KEY or not ALLOWED_HOSTS or (not DEBUG and len(SECRET_KEY) < 32):
    raise ImproperlyConfigured("Configure DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS.")
CORS_ALLOWED_ORIGINS = csv_env(
    "CORS_ALLOWED_ORIGINS", "http://localhost:3000" if DEBUG else ""
)
PUBLIC_BACKEND_ORIGIN = os.getenv(
    "PUBLIC_BACKEND_ORIGIN", "http://localhost:8000"
).rstrip("/")
origin = urlsplit(PUBLIC_BACKEND_ORIGIN)
if (
    origin.scheme not in {"http", "https"}
    or not origin.hostname
    or (origin.path or origin.query or origin.fragment or origin.username)
):
    raise ImproperlyConfigured("PUBLIC_BACKEND_ORIGIN must be an HTTP(S) origin.")

db_password = os.getenv("POSTGRES_PASSWORD", "")
if not DEBUG and not db_password:
    raise ImproperlyConfigured("Configure POSTGRES_PASSWORD.")
try:
    db_port = int(os.getenv("DB_PORT", "5432"))
    if not 1 <= db_port <= 65535:
        raise ValueError
except ValueError:
    raise ImproperlyConfigured("DB_PORT must be a valid TCP port.") from None
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "clothing"),
        "USER": os.getenv("POSTGRES_USER", "clothing"),
        "PASSWORD": db_password,
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": db_port,
    }
}

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.forms",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    *[
        f"apps.{app}.apps.ModuleConfig"
        for app in ("identity", "catalog", "inventory", "cart", "orders", "payments")
    ],
]
MIDDLEWARE = [
    "common.http.RequestLogMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
AUTH_USER_MODEL = "identity.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
TIME_ZONE = "UTC"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DEFAULT_PARSER_CLASSES": ("rest_framework.parsers.JSONParser",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "common.http.api_exception_handler",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": False,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Clothing Store API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}


def admin_link(title, icon, app, model):
    permission = f"{app}.view_{model}"
    return {
        "title": title,
        "icon": icon,
        "link": reverse_lazy(f"admin:{app}_{model}_changelist"),
        "permission": lambda request: (
            request.user.has_perm(permission)
            or request.user.has_perm(f"{app}.change_{model}")
        ),
    }


UNFOLD = {
    "SITE_TITLE": "FORMA Administration",
    "SITE_HEADER": "FORMA Administration",
    "COLORS": {
        "base": {
            "50": "#FCFBF7",
            "100": "#EEE9DE",
            "200": "#DEDBD1",
            "300": "#C9C2B5",
            "400": "#A69D8E",
            "500": "#665F53",
            "600": "#575147",
            "700": "#474338",
            "800": "#37382D",
            "900": "#272820",
            "950": "#191A15",
        },
        "primary": {
            "50": "#F5F6EF",
            "100": "#E8ECDB",
            "200": "#D3DCBD",
            "300": "#B8C69E",
            "400": "#A0AE83",
            "500": "#657143",
            "600": "#343E2C",
            "700": "#2D3626",
            "800": "#252D20",
            "900": "#1E251A",
            "950": "#151C12",
        },
    },
    "STYLES": [lambda request: static("forma/admin.css")],
    "SIDEBAR": {
        "navigation": [
            {
                "title": "Catalog",
                "items": [
                    admin_link("Categories", "category", "catalog", "category"),
                    admin_link("Products", "checkroom", "catalog", "product"),
                    admin_link("Variants", "style", "catalog", "variant"),
                ],
            },
            {
                "title": "Inventory",
                "items": [admin_link("Stock", "inventory_2", "inventory", "stock")],
            },
            {
                "title": "Orders",
                "items": [
                    admin_link("Orders", "orders", "orders", "order"),
                    admin_link("Order lines", "list_alt", "orders", "orderitem"),
                ],
            },
            {
                "title": "Payments",
                "items": [
                    admin_link("Legacy payments", "payments", "payments", "payment")
                ],
            },
            {
                "title": "Customers",
                "items": [admin_link("Users", "group", "identity", "user")],
            },
        ]
    },
}
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "common.http.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "loggers": {
        name: {
            "handlers": ["console"],
            "level": os.getenv("LOG_LEVEL", "INFO"),
            "propagate": False,
        }
        for name in ("clothing", "django", "django.server")
    },
}
