from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import AccountAuditLog, User

from .audit import record_account_action


ROLE_GROUP_NAMES = {
    User.Role.ADMIN: "SmartEdu 业务管理员",
    User.Role.TEACHER: "SmartEdu 教师",
    User.Role.EDITOR: "SmartEdu 内容编辑",
    User.Role.STUDENT: "SmartEdu 学生",
}

# Groups carry future model capabilities. Business access is decided by the
# authoritative User.role field, and technical access is decided by is_superuser.
ROLE_GROUP_PERMISSIONS = {
    User.Role.ADMIN: {
        ("accounts", "view_user"),
        ("courses", "view_course"),
        ("courses", "view_teachingclass"),
        ("resources", "view_learningresource"),
        ("assessments", "view_question"),
        ("assessments", "view_assignment"),
        ("assessments", "view_exam"),
        ("assessments", "view_submission"),
        ("assessments", "view_graderecord"),
        ("learning", "view_courseprogress"),
        ("learning", "view_learningsession"),
        ("learning", "view_coursequestion"),
        ("learning", "view_practicetask"),
        ("learning", "view_practicesubmission"),
        ("portal", "view_article"),
        ("portal", "view_articleauditlog"),
    },
    User.Role.TEACHER: {
        ("courses", "view_course"),
        ("courses", "view_coursechapter"),
        ("courses", "view_teachingclass"),
        ("courses", "view_classmembership"),
        ("resources", "view_learningresource"),
        ("assessments", "view_question"),
        ("assessments", "view_assignment"),
        ("assessments", "view_exam"),
        ("assessments", "view_submission"),
        ("assessments", "view_graderecord"),
        ("learning", "view_courseprogress"),
        ("learning", "view_learningsession"),
        ("learning", "view_coursequestion"),
        ("learning", "view_practicetask"),
        ("learning", "view_practicesubmission"),
    },
    User.Role.EDITOR: {
        ("portal", "view_category"),
        ("portal", "view_article"),
        ("portal", "view_articleauditlog"),
    },
    User.Role.STUDENT: {
        ("courses", "view_course"),
        ("courses", "view_coursechapter"),
        ("resources", "view_learningresource"),
        ("assessments", "view_assignment"),
        ("assessments", "view_exam"),
        ("assessments", "view_submission"),
        ("assessments", "view_graderecord"),
        ("learning", "view_courseprogress"),
        ("learning", "view_learningsession"),
        ("learning", "view_coursequestion"),
        ("learning", "view_practicetask"),
        ("learning", "view_practicesubmission"),
    },
}


def _permissions_for_role(role: str):
    requested = ROLE_GROUP_PERMISSIONS[role]
    if not requested:
        return Permission.objects.none()
    query = Permission.objects.none()
    for app_label, codename in requested:
        query = query | Permission.objects.filter(
            content_type__app_label=app_label,
            codename=codename,
        )
    return query


@transaction.atomic
def initialize_role_groups() -> dict[str, Group]:
    """Create the four standard groups and reconcile managed permissions."""
    groups = {}
    for role, group_name in ROLE_GROUP_NAMES.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        group.permissions.set(_permissions_for_role(role))
        groups[role] = group
    return groups


def sync_user_role_groups(user: User) -> None:
    """Make managed group membership follow the authoritative business role."""
    group_name = ROLE_GROUP_NAMES.get(user.role)
    if not group_name:
        return

    managed_names = set(ROLE_GROUP_NAMES.values())
    user.groups.remove(*Group.objects.filter(name__in=managed_names))
    group, _ = Group.objects.get_or_create(name=group_name)
    user.groups.add(group)


def sync_all_user_role_groups() -> int:
    """Reconcile managed group membership for every existing business user."""
    users = User.objects.all().iterator()
    count = 0
    for user in users:
        sync_user_role_groups(user)
        count += 1
    return count


def active_business_admin_count() -> int:
    return User.objects.filter(
        role=User.Role.ADMIN,
        is_active=True,
        is_superuser=False,
    ).count()


def lock_active_business_admins() -> list[User]:
    """Lock all active non-technical administrators for an atomic transition."""
    return list(
        User.objects.select_for_update().filter(
            role=User.Role.ADMIN,
            is_active=True,
            is_superuser=False,
        )
    )


def validate_role_change(user: User, new_role: str, *, lock: bool = False) -> None:
    valid_roles = {choice.value for choice in User.Role}
    if new_role not in valid_roles:
        raise ValidationError("无效的业务角色。")

    if user.is_superuser and new_role != User.Role.ADMIN:
        raise ValidationError("技术超级管理员的业务角色必须保持为管理员。")

    active_admin_ids = (
        {item.pk for item in lock_active_business_admins()}
        if lock
        else set(
            User.objects.filter(
                role=User.Role.ADMIN,
                is_active=True,
                is_superuser=False,
            ).values_list("pk", flat=True)
        )
    )
    removes_last_business_admin = (
        user.is_active
        and not user.is_superuser
        and user.role == User.Role.ADMIN
        and new_role != User.Role.ADMIN
        and len(active_admin_ids) <= 1
        and user.pk in active_admin_ids
    )
    if removes_last_business_admin:
        raise ValidationError("不能移除最后一个有效业务管理员。")


@transaction.atomic
def assign_business_role(
    *,
    user: User,
    new_role: str,
    actor=None,
    request=None,
) -> User:
    user = User.objects.select_for_update().get(pk=user.pk)
    validate_role_change(user, new_role, lock=True)
    old_role = user.role
    if old_role == new_role:
        return user

    user.role = new_role
    user.save(update_fields=["role"])
    sync_user_role_groups(user)
    record_account_action(
        actor=actor,
        target_user=user,
        action=AccountAuditLog.Action.ROLE_CHANGED,
        summary=f"业务角色由 {old_role} 调整为 {new_role}",
        request=request,
    )
    return user
