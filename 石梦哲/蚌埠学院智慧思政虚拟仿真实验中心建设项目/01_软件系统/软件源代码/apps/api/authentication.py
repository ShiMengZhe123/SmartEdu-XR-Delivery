from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import ClientSession
from .services import token_hash


class ClientTokenAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise AuthenticationFailed("Authorization 头格式无效。")
        session = (
            ClientSession.objects.select_related("user")
            .filter(access_token_hash=token_hash(parts[1]))
            .first()
        )
        now = timezone.now()
        if not session or session.revoked_at is not None:
            raise AuthenticationFailed("访问令牌无效或已撤销。")
        if session.access_expires_at <= now or not session.user.is_active:
            raise AuthenticationFailed("访问令牌已过期或账号已停用。")
        if not session.last_seen_at or (now - session.last_seen_at).total_seconds() > 300:
            ClientSession.objects.filter(pk=session.pk).update(last_seen_at=now)
            session.last_seen_at = now
        return session.user, session

    def authenticate_header(self, request):
        return self.keyword
