"""Temporary HTTPS review, isolated from the localhost showcase and live data."""

import json
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .production import *  # noqa: F403

REVIEW_HOME = Path(os.environ["SMARTEDU_REVIEW_HOME"]).resolve()
REVIEW_DELIVERY = Path(os.environ["SMARTEDU_REVIEW_DELIVERY"]).resolve()
REVIEW_CLASSIFIED_DELIVERY = (REVIEW_DELIVERY / "02_三维模型" / "资产校验及版本.json").is_file()
REVIEW_INVENTORY = REVIEW_DELIVERY / (
    "02_三维模型/资产校验及版本.json" if REVIEW_CLASSIFIED_DELIVERY else "资产校验及版本.json"
)
if (
    len(SECRET_KEY) < 48
    or DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3"
    or Path(DATABASES["default"]["NAME"]).resolve() != REVIEW_HOME / "review-browser.sqlite3"
    or MEDIA_ROOT.resolve() != REVIEW_HOME / "media"
    or not REVIEW_INVENTORY.is_file()
    or len(ALLOWED_HOSTS) != 1
    or "*" in ALLOWED_HOSTS[0]
):
    raise ImproperlyConfigured("线上检查必须使用独立数据库、媒体目录、密钥及专用主机名。")

ROOT_URLCONF = "config.online_review"
SERVE_REVIEW_STATIC = True
SESSION_COOKIE_NAME = "smartedu_review_session"
CSRF_COOKIE_NAME = "smartedu_review_csrf"
SMARTEDU_AI_ONLINE_ENABLED = False
SMARTEDU_AI_CUSTOM_BASES = []
SMARTEDU_AI_VAULT_FILE = str(REVIEW_HOME / "private" / "ai-vault.key")
FILE_UPLOAD_TEMP_DIR = str(REVIEW_HOME / "uploads")
MIDDLEWARE = [*MIDDLEWARE, "config.online_review.review_limits"]

if os.getenv("SMARTEDU_REVIEW_LOOPBACK") == "1":
    if ALLOWED_HOSTS != ["127.0.0.1"]:
        raise ImproperlyConfigured("本机检查只能使用回环地址。")
    SECURE_PROXY_SSL_HEADER = None
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_HSTS_SECONDS = 0
    CSRF_TRUSTED_ORIGINS = []
    REVIEW_LOCAL_ACCOUNTS = json.loads(
        (REVIEW_HOME / "private" / "体验账号.json").read_text(encoding="utf-8")
    )["accounts"]
