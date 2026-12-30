import hashlib

from django.conf import settings
from django.core.cache import cache


def _client_ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "unknown")


def _attempt_key(username: str, ip_address: str) -> str:
    digest = hashlib.sha256(
        f"{username.strip().casefold()}|{ip_address}".encode("utf-8")
    ).hexdigest()
    return f"smartedu-login-attempts:{digest}"


def is_login_locked(*, username: str, request) -> bool:
    attempts = cache.get(_attempt_key(username, _client_ip(request)), 0)
    return attempts >= settings.LOGIN_MAX_ATTEMPTS


def record_login_failure(*, username: str, request) -> int:
    key = _attempt_key(username, _client_ip(request))
    timeout = settings.LOGIN_LOCKOUT_SECONDS
    if cache.add(key, 1, timeout):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout)
        return 1


def clear_login_failures(*, username: str, request) -> None:
    cache.delete(_attempt_key(username, _client_ip(request)))
