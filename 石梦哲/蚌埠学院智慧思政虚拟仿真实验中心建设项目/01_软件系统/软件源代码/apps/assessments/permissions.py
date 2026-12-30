from apps.accounts.models import User
from apps.accounts.permissions import is_active_user, is_technical_superuser
from apps.courses.permissions import can_manage_course


def can_manage_question(user, question) -> bool:
    course = getattr(question, "course", question)
    return is_active_user(user) and can_manage_course(user, course)


def can_manage_assessment(user, assessment) -> bool:
    course = getattr(assessment, "course", assessment)
    return is_active_user(user) and can_manage_course(user, course)


def can_review_assessment(user, assessment) -> bool:
    return is_technical_superuser(user) or can_manage_assessment(user, assessment)


def is_assessment_authorized_for_student(user, assessment) -> bool:
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    if assessment.status not in {"published", "closed"}:
        return False
    return assessment.classes.filter(
        is_active=True,
        memberships__student=user,
    ).exists()


def can_view_submission(user, submission) -> bool:
    if not is_active_user(user):
        return False
    if user.role == User.Role.STUDENT and submission.student_id == user.pk:
        return is_assessment_authorized_for_student(user, submission.owner)
    return can_review_assessment(user, submission.owner)


def can_grade_submission(user, submission) -> bool:
    return is_active_user(user) and can_review_assessment(user, submission.owner)
