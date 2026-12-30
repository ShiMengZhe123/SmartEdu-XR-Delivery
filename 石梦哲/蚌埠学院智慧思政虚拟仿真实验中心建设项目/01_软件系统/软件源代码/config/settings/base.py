"""Shared SmartEdu settings.

The base module keeps environment-independent configuration. Development and
production modules supply environment-specific security settings.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-smartedu-w01-local-development-only",
)
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.accounts",
    "apps.portal",
    "apps.resources",
    "apps.courses",
    "apps.assessments",
    "apps.learning",
    "apps.api",
    "apps.analytics",
    "apps.xr",
    "apps.ai_workspace",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.api.client_workspace.ClientWorkspaceSessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.portal.navigation.public_navigation",
                "apps.api.context_processors.notification_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if os.getenv("SMARTEDU_DB_ENGINE", "sqlite").strip().lower() in {
    "postgres",
    "postgresql",
}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("SMARTEDU_DB_NAME", "smartedu"),
            "USER": os.getenv("SMARTEDU_DB_USER", "smartedu"),
            "PASSWORD": os.getenv("SMARTEDU_DB_PASSWORD", ""),
            "HOST": os.getenv("SMARTEDU_DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("SMARTEDU_DB_PORT", "5432"),
            "CONN_MAX_AGE": int(os.getenv("SMARTEDU_DB_CONN_MAX_AGE", "60")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(os.getenv("DJANGO_DB_PATH", BASE_DIR / "db.sqlite3")),
            "OPTIONS": {"timeout": 20},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation.MinimumLengthValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation.CommonPasswordValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation.NumericPasswordValidator"
        )
    },
]

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:workspace"
LOGOUT_REDIRECT_URL = "accounts:login"

LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_LOCKOUT_SECONDS = int(os.getenv("LOGIN_LOCKOUT_SECONDS", "900"))

SMARTEDU_ROOM_RECONCILE_SECONDS = max(0, float(os.getenv("SMARTEDU_ROOM_RECONCILE_SECONDS", "0")))
APP_VERSION = os.getenv("SMARTEDU_APP_VERSION", "1.0.0")
MINIMUM_CLIENT_VERSION = os.getenv("SMARTEDU_MIN_CLIENT_VERSION", "0.1.0")
RECOMMENDED_CLIENT_VERSION = os.getenv("SMARTEDU_CLIENT_VERSION", "0.1.0")
SMARTEDU_AI_INFERENCE_ENABLED = env_bool("SMARTEDU_AI_INFERENCE_ENABLED", True)
SMARTEDU_AI_ONLINE_ENABLED = env_bool("SMARTEDU_AI_ONLINE_ENABLED", False)
SMARTEDU_AI_CUSTOM_BASES = env_list("SMARTEDU_AI_CUSTOM_BASES")
SMARTEDU_AI_VAULT_FILE = os.getenv("SMARTEDU_AI_VAULT_FILE", "")
ROOM_CHAT_BLOCKED_TERMS = env_list(
    "SMARTEDU_ROOM_BLOCKED_TERMS",
    "赌博,色情,暴力,辱骂",
)
API_ACCESS_TOKEN_SECONDS = int(os.getenv("SMARTEDU_API_ACCESS_SECONDS", "3600"))
API_REFRESH_TOKEN_SECONDS = int(
    os.getenv("SMARTEDU_API_REFRESH_SECONDS", str(30 * 24 * 60 * 60))
)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.api.authentication.ClientTokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "apps.api.exceptions.api_exception_handler",
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "smartedu-auth-throttle",
    }
}
if os.getenv("SMARTEDU_REDIS_URL", "").strip():
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": os.getenv("SMARTEDU_REDIS_URL").strip(),
            "TIMEOUT": 900,
        }
    }

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.getenv("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Baseline browser-security defaults. TLS-only settings belong in production.py.
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
