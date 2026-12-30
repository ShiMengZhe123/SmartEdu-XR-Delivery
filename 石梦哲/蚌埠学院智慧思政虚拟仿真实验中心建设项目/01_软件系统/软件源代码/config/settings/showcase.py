"""Settings for the localhost showcase launcher."""

import os
from pathlib import Path

from .dev import *  # noqa: F403
from apps.accounts.demo import SHOWCASE_DATABASE, SHOWCASE_PROFILES
from django.core.exceptions import ImproperlyConfigured

ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]
SHOWCASE_PROFILE = os.environ.get("SMARTEDU_SHOWCASE_PROFILE", "")
SHOWCASE_LOGIN_PASSWORD = os.environ.get("SMARTEDU_BROWSER_PASSWORD", "")

if (
    SHOWCASE_PROFILE not in SHOWCASE_PROFILES
    or len(SHOWCASE_LOGIN_PASSWORD) < 16
    or DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3"
    or Path(DATABASES["default"]["NAME"]).resolve()
    != (BASE_DIR / ".runtime" / SHOWCASE_PROFILE / SHOWCASE_DATABASE).resolve()
):
    raise ImproperlyConfigured("请通过项目根目录的演示启动入口运行本机演示环境。")
