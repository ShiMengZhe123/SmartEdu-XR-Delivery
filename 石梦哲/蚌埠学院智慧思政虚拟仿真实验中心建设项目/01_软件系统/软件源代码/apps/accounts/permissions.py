from functools import wraps
from urllib.parse import urlencode

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from .models import User


def is_active_user(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active)


def is_technical_superuser(user) -> bool:
    return is_active_user(user) and user.is_superuser


def is_business_admin(user) -> bool:
    return (
        is_active_user(user)
        and not user.is_superuser
        and user.role == User.Role.ADMIN
    )


def is_teacher(user) -> bool:
    return is_active_user(user) and user.role == User.Role.TEACHER


def can_manage_accounts(user) -> bool:
    return is_technical_superuser(user) or is_business_admin(user)


def landing_url_name_for_user(user) -> str:
    if is_technical_superuser(user) or user.role == User.Role.ADMIN:
        return "accounts:admin_workspace"
    if user.role == User.Role.TEACHER:
        return "courses:teacher_workspace"
    if user.role == User.Role.EDITOR:
        return "accounts:editor_workspace"
    return "accounts:student_workspace"


def role_required(*roles, allow_superuser=True):
    """Require an active business role, with an explicit technical bypass."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                if "_auth_user_id" in request.session:
                    query = urlencode(
                        {
                            "next": request.get_full_path(),
                            "reason": "expired",
                        }
                    )
                    return redirect(f"{reverse('accounts:login')}?{query}")
                return redirect_to_login(request.get_full_path())
            if not user.is_active:
                return redirect("accounts:inactive")
            if allow_superuser and user.is_superuser:
                return view_func(request, *args, **kwargs)
            if user.role not in roles:
                raise PermissionDenied("当前账号没有访问该业务区域的权限。")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator


def ensure_can_manage_target(actor, target: User) -> None:
    if not can_manage_accounts(actor):
        raise PermissionDenied("当前账号没有账号管理权限。")
    if target == actor:
        raise PermissionDenied("请通过个人信息页面管理自己的账号。")
    if target.is_superuser:
        raise PermissionDenied("技术超级管理员账号仅通过技术维护后台管理。")
