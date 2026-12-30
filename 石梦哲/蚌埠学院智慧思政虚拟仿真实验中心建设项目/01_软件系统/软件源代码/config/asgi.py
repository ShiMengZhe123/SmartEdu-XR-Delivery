"""ASGI entry point for SmartEdu."""

import os

from django.conf import settings
from django.core.asgi import get_asgi_application
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

django_application = get_asgi_application()
if settings.DEBUG or getattr(settings, "SERVE_REVIEW_STATIC", False):
    django_application = ASGIStaticFilesHandler(django_application)

from config.xr_websocket import XRWebSocketApplication  # noqa: E402

application = XRWebSocketApplication(django_application)
