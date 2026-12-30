from apps.accounts.models import User
from apps.accounts.permissions import is_active_user, is_technical_superuser


def is_business_admin(user) -> bool:
    return is_active_user(user) and not user.is_superuser and user.role == User.Role.ADMIN


def can_manage_class(user, teaching_class) -> bool:
    if not is_active_user(user):
        return False
    if is_technical_superuser(user) or is_business_admin(user):
        return True
    if user.role != User.Role.TEACHER:
        return False
    return (
        teaching_class.teacher_id == user.pk
        or teaching_class.co_teachers.filter(pk=user.pk).exists()
    )


def can_view_class(user, teaching_class) -> bool:
    if can_manage_class(user, teaching_class):
        return True
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    if not teaching_class.is_active:
        return False
    return teaching_class.memberships.filter(student=user).exists()


def can_manage_course(user, course) -> bool:
    if not is_active_user(user):
        return False
    if is_technical_superuser(user):
        return True
    if user.role != User.Role.TEACHER:
        return False
    return (
        course.teacher_id == user.pk
        or course.co_teachers.filter(pk=user.pk).exists()
    )


def can_review_course(user) -> bool:
    return is_technical_superuser(user) or is_business_admin(user)


def can_edit_course_content(user, course) -> bool:
    return (
        can_manage_course(user, course)
        and course.status
        in {
            course.Status.DRAFT,
            course.Status.REJECTED,
        }
    )


def can_view_course(user, course) -> bool:
    if can_review_course(user):
        return True
    if can_manage_course(user, course):
        return True
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    if course.status != course.Status.PUBLISHED:
        return False
    return course.classes.filter(
        is_active=True,
        memberships__student=user,
    ).exists()


def can_view_resource(user, resource) -> bool:
    if not can_view_course(user, resource.course):
        return False
    if can_manage_course(user, resource.course) or can_review_course(user):
        return True
    if not resource.is_active:
        return False
    chapter = resource.chapter
    if not chapter:
        return True
    if can_manage_course(user, resource.course):
        return True
    current = chapter
    seen = set()
    while current:
        if current.pk in seen or not current.is_visible:
            return False
        seen.add(current.pk)
        current = current.parent
    return True
