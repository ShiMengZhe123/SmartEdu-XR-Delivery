from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import AccountAuditLog, User

from .audit import record_account_action
from .roles import (
    assign_business_role,
    lock_active_business_admins,
    sync_user_role_groups,
)
from .sessions import terminate_user_sessions


@transaction.atomic
def create_business_account(*, account: User, role: str, actor, request=None) -> User:
    valid_roles = {choice.value for choice in User.Role}
    if role not in valid_roles:
        raise ValidationError("无效的业务角色。")

    account.role = role
    account.is_staff = False
    account.is_superuser = False
    account.is_active = True
    account.save()
    sync_user_role_groups(account)
    record_account_action(
        actor=actor,
        target_user=account,
        action=AccountAuditLog.Action.CREATED,
        summary=f"创建业务账号，角色为 {account.get_role_display()}",
        request=request,
    )
    return account


@transaction.atomic
def update_business_account(
    *,
    account: User,
    cleaned_data: dict,
    actor,
    request=None,
) -> User:
    # ModelForm validation assigns cleaned values to its instance in memory.
    # Reload persisted state so role-change protection evaluates the real old role.
    account.refresh_from_db()
    old_role = account.role
    profile_fields = ("username", "display_name", "email", "organization")
    changed_fields = []
    for field in profile_fields:
        new_value = cleaned_data[field]
        if getattr(account, field) != new_value:
            setattr(account, field, new_value)
            changed_fields.append(field)
    if changed_fields:
        account.save(update_fields=changed_fields)

    new_role = cleaned_data["role"]
    if old_role != new_role:
        account = assign_business_role(
            user=account,
            new_role=new_role,
            actor=actor,
            request=request,
        )
    else:
        sync_user_role_groups(account)

    if changed_fields:
        record_account_action(
            actor=actor,
            target_user=account,
            action=AccountAuditLog.Action.UPDATED,
            summary="更新了业务账号资料",
            request=request,
        )
    return account


@transaction.atomic
def set_business_account_active(
    *,
    account: User,
    actor,
    is_active: bool,
    request=None,
) -> User:
    account = User.objects.select_for_update().get(pk=account.pk)
    if account == actor:
        raise ValidationError("管理员不能停用或启用自己的账号。")
    if account.is_superuser:
        raise ValidationError("技术超级管理员账号只能通过技术维护后台管理。")
    if (
        not is_active
        and account.role == User.Role.ADMIN
        and len(lock_active_business_admins()) <= 1
    ):
        raise ValidationError("不能停用最后一个有效业务管理员。")

    account.is_active = is_active
    account.save(update_fields=["is_active"])
    if not is_active:
        terminate_user_sessions(account.pk)
    record_account_action(
        actor=actor,
        target_user=account,
        action=(
            AccountAuditLog.Action.ACTIVATED
            if is_active
            else AccountAuditLog.Action.DEACTIVATED
        ),
        summary="启用了账号" if is_active else "停用了账号",
        request=request,
    )
    return account
