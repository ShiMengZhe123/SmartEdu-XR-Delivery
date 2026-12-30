from django.contrib.sessions.models import Session
from django.utils import timezone


def terminate_user_sessions(user_id: int) -> int:
    """Delete active sessions belonging to one user."""
    deleted = 0
    expected_id = str(user_id)
    for session in Session.objects.filter(expire_date__gt=timezone.now()):
        data = session.get_decoded()
        if data.get("_auth_user_id") == expected_id:
            session.delete()
            deleted += 1
    return deleted
