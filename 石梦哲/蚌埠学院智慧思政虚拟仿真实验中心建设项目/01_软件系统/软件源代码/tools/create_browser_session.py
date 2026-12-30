"""Create isolated browser auth sessions without exposing account passwords."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.sessions.backends.db import SessionStore  # noqa: E402

from apps.accounts.models import User  # noqa: E402


def main():
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Refusing to create test sessions outside a browser database.")
    usernames = sys.argv[1:]
    if not usernames:
        raise SystemExit("Pass one or more usernames.")
    result = {}
    backend = "django.contrib.auth.backends.ModelBackend"
    for username in usernames:
        user = User.objects.get(username=username)
        session = SessionStore()
        session["_auth_user_id"] = str(user.pk)
        session["_auth_user_backend"] = backend
        session["_auth_user_hash"] = user.get_session_auth_hash()
        session.create()
        result[username] = session.session_key
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
