"""Create authenticated in-app notifications for real workflow transitions."""

from .models import ClientNotification


def notify_users(
    users,
    *,
    kind: str,
    title: str,
    body: str = "",
    action_url: str = "",
):
    """Create one notification per active user, skipping anonymous/inactive rows."""
    unique = {}
    for user in users:
        if user is not None and user.pk and user.is_active:
            unique[user.pk] = user
    return ClientNotification.objects.bulk_create(
        [
            ClientNotification(
                user=user,
                kind=kind,
                title=title[:180],
                body=body[:4000],
                action_url=action_url[:255],
            )
            for user in unique.values()
        ]
    )


def notify_class_students(
    teaching_classes,
    *,
    kind: str,
    title: str,
    body: str = "",
    action_url: str = "",
):
    students = []
    for teaching_class in teaching_classes:
        students.extend(
            teaching_class.memberships.select_related("student").values_list(
                "student",
                flat=True,
            )
        )
    from apps.accounts.models import User

    return notify_users(
        User.objects.filter(pk__in=students, is_active=True),
        kind=kind,
        title=title,
        body=body,
        action_url=action_url,
    )
