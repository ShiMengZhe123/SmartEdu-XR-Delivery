"""Shared notification counters for authenticated web pages."""

from .models import ClientNotification


def notification_context(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"unread_notification_count": 0}
    return {
        "unread_notification_count": ClientNotification.objects.filter(
            user=user,
            is_read=False,
        ).count()
    }
