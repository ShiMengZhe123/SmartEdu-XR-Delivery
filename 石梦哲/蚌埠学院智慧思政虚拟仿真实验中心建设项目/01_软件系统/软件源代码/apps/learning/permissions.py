from apps.accounts.models import User
from apps.accounts.permissions import is_active_user
from apps.courses.permissions import can_manage_course, can_view_course


def can_manage_learning_course(user, course) -> bool:
    return is_active_user(user) and can_manage_course(user, course)


def can_view_learning_course(user, course) -> bool:
    return is_active_user(user) and can_view_course(user, course)


def can_manage_practice(user, task) -> bool:
    return can_manage_learning_course(user, task.course)


def can_access_practice_task(user, task) -> bool:
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    if task.status not in {"published", "closed"}:
        return False
    return task.classes.filter(
        is_active=True,
        memberships__student=user,
    ).exists()


def can_view_practice_submission(user, submission) -> bool:
    if not is_active_user(user):
        return False
    if submission.student_id == user.pk:
        return can_access_practice_task(user, submission.task)
    return can_manage_practice(user, submission.task)
