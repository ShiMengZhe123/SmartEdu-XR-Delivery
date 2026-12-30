from django.contrib import messages
from django.conf import settings
from django.contrib.auth import (
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http.request import split_domain_port
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .demo import DEMO_ACCOUNTS, SHOWCASE_BUILD, SHOWCASE_BUILD_HEADER, SHOWCASE_HEADER

from .forms import (
    AccountPasswordResetForm,
    AccountProfileForm,
    BusinessUserCreateForm,
    BusinessUserUpdateForm,
    SmartEduAuthenticationForm,
    SmartEduPasswordChangeForm,
)
from .models import AccountAuditLog, User
from .permissions import (
    ensure_can_manage_target,
    landing_url_name_for_user,
    role_required,
)
from .services import (
    create_business_account,
    record_account_action,
    set_business_account_active,
    terminate_user_sessions,
    update_business_account,
)
from .throttling import (
    clear_login_failures,
    is_login_locked,
    record_login_failure,
)


def _role_landing_url(user) -> str:
    return reverse(landing_url_name_for_user(user))


def _safe_next_url(request, candidate: str | None) -> str:
    if (
        candidate
        and candidate.startswith("/")
        and not candidate.startswith("//")
        and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
    ):
        return candidate
    return _role_landing_url(request.user)


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect(_role_landing_url(request.user))

    next_url = request.POST.get("next") or request.GET.get("next", "")
    host, _ = split_domain_port(request.get_host())
    loopback = request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}
    review_accounts = (
        {name: info for name, info in getattr(settings, "REVIEW_LOCAL_ACCOUNTS", {}).items()
         if info["role"] in {User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT}}
        if loopback and host == "127.0.0.1" else {}
    )
    data = request.POST or None
    selected = request.POST.get("review_account", "")
    if selected in review_accounts:
        data = request.POST.copy()
        data.update({"username": selected, "password": review_accounts[selected]["password"]})
    form = SmartEduAuthenticationForm(request, data=data)
    status = 200
    username = data.get("username", "").strip() if data else ""

    if request.method == "POST":
        if is_login_locked(username=username, request=request):
            form.add_error(
                None,
                "登录尝试过于频繁，请稍后再试。",
            )
            status = 429
        elif form.is_valid():
            user = form.get_user()
            clear_login_failures(username=username, request=request)
            auth_login(request, user)
            messages.success(request, f"欢迎回来，{user}。")
            return redirect(_safe_next_url(request, next_url))
        else:
            record_login_failure(username=username, request=request)
            disabled_user = User.objects.filter(username__iexact=username).first()
            supplied_password = data.get("password", "") if data else ""
            if (
                disabled_user
                and not disabled_user.is_active
                and disabled_user.check_password(supplied_password)
            ):
                return render(
                    request,
                    "accounts/account_disabled.html",
                    {"target_username": disabled_user.username},
                    status=403,
                )
            if is_login_locked(username=username, request=request):
                status = 429
                form.add_error(None, "登录尝试过于频繁，请稍后再试。")
            elif not form.non_field_errors():
                form.add_error(None, "账号或密码不正确，请重新输入。")

    context = {"form": form, "next": next_url,
               "review_accounts": {name: info["label"] for name, info in review_accounts.items()}}
    profile = getattr(settings, "SHOWCASE_PROFILE", "")
    password = getattr(settings, "SHOWCASE_LOGIN_PASSWORD", "")
    if profile and password:
        if loopback and host in {"127.0.0.1", "localhost", "[::1]"}:
            context.update(demo_accounts=DEMO_ACCOUNTS, demo_password=password)
    response = render(request, "accounts/login.html", context, status=status)
    if "demo_accounts" in context:
        response[SHOWCASE_HEADER] = profile
        response[SHOWCASE_BUILD_HEADER] = SHOWCASE_BUILD
    return response


@require_POST
@login_required
def logout_view(request):
    auth_logout(request)
    messages.success(request, "已安全退出登录。")
    return redirect("accounts:login")


@login_required
def workspace_redirect(request):
    return redirect(_role_landing_url(request.user))


@role_required(User.Role.ADMIN)
def admin_workspace(request):
    from apps.courses.models import Course
    from apps.learning.models import PracticeTask
    from apps.portal.models import Article
    from apps.xr.models import SceneProject

    role_counts = {
        role: User.objects.filter(role=role).count() for role, _ in User.Role.choices
    }
    recent_actions = AccountAuditLog.objects.select_related(
        "actor", "target_user"
    )[:8]
    context = {
        "total_accounts": User.objects.count(),
        "active_accounts": User.objects.filter(is_active=True).count(),
        "technical_superusers": User.objects.filter(is_superuser=True).count(),
        "role_counts": [
            (label, role_counts[value]) for value, label in User.Role.choices
        ],
        "recent_actions": recent_actions,
        "pending_articles": Article.objects.filter(
            status=Article.Status.PENDING
        ).count(),
        "pending_courses": Course.objects.filter(
            status=Course.Status.PENDING
        ).count(),
        "published_courses": Course.objects.filter(
            status=Course.Status.PUBLISHED
        ).count(),
        "practice_task_count": PracticeTask.objects.count(),
        "scene_count": SceneProject.objects.filter(
            status=SceneProject.Status.PUBLISHED
        ).count(),
    }
    return render(request, "accounts/admin_workspace.html", context)


@role_required(User.Role.EDITOR, User.Role.ADMIN)
def editor_workspace(request):
    from apps.portal.models import Article

    articles = Article.objects.filter(author=request.user).select_related("category")
    return render(
        request,
        "accounts/editor_workspace.html",
        {
            "recent_articles": articles[:6],
            "draft_count": articles.filter(status=Article.Status.DRAFT).count(),
            "pending_count": articles.filter(status=Article.Status.PENDING).count(),
            "published_count": articles.filter(status=Article.Status.PUBLISHED).count(),
            "rejected_count": articles.filter(status=Article.Status.REJECTED).count(),
        },
    )


@role_required(User.Role.STUDENT, User.Role.EDITOR, User.Role.ADMIN)
def student_workspace(request):
    from apps.courses.services import accessible_classes, accessible_courses
    from apps.assessments.models import AssessmentStatus, Assignment, Exam, Submission
    from apps.learning.models import PracticeSubmission, PracticeStatus, PracticeTask
    from apps.learning.services import student_learning_summary

    classes = accessible_classes(request.user)
    courses = accessible_courses(request.user)
    summary = student_learning_summary(request.user)
    assignments = Assignment.objects.filter(
        course__in=courses,
        status=AssessmentStatus.PUBLISHED,
        classes__memberships__student=request.user,
    ).distinct()
    exams = Exam.objects.filter(
        course__in=courses,
        status=AssessmentStatus.PUBLISHED,
        classes__memberships__student=request.user,
    ).distinct()
    submitted_ids = Submission.objects.filter(
        student=request.user,
        status__in={
            Submission.Status.SUBMITTED,
            Submission.Status.GRADED,
            Submission.Status.PUBLISHED,
        },
    )
    pending_assignments = assignments.exclude(
        pk__in=submitted_ids.exclude(assignment=None).values("assignment_id")
    ).count()
    pending_exams = exams.exclude(
        pk__in=submitted_ids.exclude(exam=None).values("exam_id")
    ).count()
    practice_tasks = PracticeTask.objects.filter(
        course__in=courses,
        status=PracticeStatus.PUBLISHED,
        classes__memberships__student=request.user,
    ).distinct()
    completed_practice = PracticeSubmission.objects.filter(
        student=request.user,
        task__in=practice_tasks,
        status__in={
            PracticeSubmission.Status.SUBMITTED,
            PracticeSubmission.Status.GRADED,
            PracticeSubmission.Status.PUBLISHED,
        },
    ).values("task_id")
    return render(
        request,
        "accounts/student_workspace.html",
        {
            "class_count": classes.count(),
            "course_count": courses.count(),
            "recent_classes": classes.select_related("teacher")[:4],
            "recent_courses": courses.select_related("teacher")[:4],
            "learning_summary": summary,
            "pending_assignments": pending_assignments,
            "pending_exams": pending_exams,
            "pending_practice": practice_tasks.exclude(pk__in=completed_practice).count(),
            "published_grade_count": summary["published_grades"].count(),
        },
    )


@login_required
def profile_view(request):
    if request.method == "POST":
        form = AccountProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            record_account_action(
                actor=request.user,
                target_user=request.user,
                action=AccountAuditLog.Action.PROFILE_UPDATED,
                summary="更新了个人资料",
                request=request,
            )
            messages.success(request, "个人信息已更新。")
            return redirect("accounts:profile")
    else:
        form = AccountProfileForm(instance=request.user)
    return render(request, "accounts/profile.html", {"form": form})


@login_required
def notification_inbox(request):
    from apps.api.models import ClientNotification

    notifications = ClientNotification.objects.filter(
        user=request.user
    ).order_by("-created_at")
    return render(
        request,
        "accounts/notifications.html",
        {
            "notifications": notifications[:100],
            "unread_count": notifications.filter(is_read=False).count(),
        },
    )


@login_required
@require_POST
def notification_mark_read(request, pk: int):
    from apps.api.models import ClientNotification

    notification = get_object_or_404(
        ClientNotification,
        pk=pk,
        user=request.user,
    )
    if not notification.is_read:
        from django.utils import timezone

        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    messages.success(request, "消息已标记为已读。")
    return redirect("accounts:notifications")


@login_required
@require_POST
def notification_mark_all_read(request):
    from apps.api.models import ClientNotification
    from django.utils import timezone

    ClientNotification.objects.filter(
        user=request.user,
        is_read=False,
    ).update(is_read=True, read_at=timezone.now())
    messages.success(request, "全部消息已标记为已读。")
    return redirect("accounts:notifications")


@login_required
def password_change_view(request):
    if request.method == "POST":
        form = SmartEduPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            record_account_action(
                actor=user,
                target_user=user,
                action=AccountAuditLog.Action.PASSWORD_CHANGED,
                summary="通过业务账号页面修改了自己的密码",
                request=request,
            )
            messages.success(request, "密码已更新，当前会话保持登录。")
            return redirect(_role_landing_url(user))
    else:
        form = SmartEduPasswordChangeForm(request.user)
    return render(request, "accounts/password_change.html", {"form": form})


@role_required(User.Role.ADMIN)
def account_list(request):
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "").strip()
    status_filter = request.GET.get("status", "").strip()

    accounts = User.objects.prefetch_related("groups").order_by(
        "-is_superuser",
        "username",
    )
    if query:
        accounts = accounts.filter(
            Q(username__icontains=query)
            | Q(display_name__icontains=query)
            | Q(email__icontains=query)
            | Q(organization__icontains=query)
        )
    valid_roles = {value for value, _ in User.Role.choices}
    if role_filter in valid_roles:
        accounts = accounts.filter(role=role_filter)
    else:
        role_filter = ""
    if status_filter == "active":
        accounts = accounts.filter(is_active=True)
    elif status_filter == "inactive":
        accounts = accounts.filter(is_active=False)
    else:
        status_filter = ""

    context = {
        "accounts": accounts,
        "query": query,
        "role_filter": role_filter,
        "status_filter": status_filter,
        "role_choices": User.Role.choices,
    }
    return render(request, "accounts/account_list.html", context)


@role_required(User.Role.ADMIN)
def account_create(request):
    if request.method == "POST":
        form = BusinessUserCreateForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                account = form.save(commit=False)
                create_business_account(
                    account=account,
                    role=form.cleaned_data["role"],
                    actor=request.user,
                    request=request,
                )
            messages.success(request, "业务账号已创建。")
            return redirect("accounts:account_list")
    else:
        form = BusinessUserCreateForm()
    return render(
        request,
        "accounts/account_form.html",
        {"form": form, "page_title": "新增业务账号", "is_create": True},
    )


@role_required(User.Role.ADMIN)
def account_edit(request, pk: int):
    account = get_object_or_404(User, pk=pk)
    ensure_can_manage_target(request.user, account)

    if request.method == "POST":
        form = BusinessUserUpdateForm(
            request.POST,
            instance=account,
            actor=request.user,
        )
        if form.is_valid():
            try:
                account = update_business_account(
                    account=account,
                    cleaned_data=form.cleaned_data,
                    actor=request.user,
                    request=request,
                )
            except ValidationError as error:
                form.add_error(None, error.messages[0])
            else:
                messages.success(request, "账号信息已更新。")
                return redirect("accounts:account_list")
    else:
        form = BusinessUserUpdateForm(instance=account, actor=request.user)
    return render(
        request,
        "accounts/account_form.html",
        {
            "form": form,
            "page_title": f"编辑账号：{account}",
            "account": account,
            "is_create": False,
        },
    )


@role_required(User.Role.ADMIN)
@require_POST
def account_toggle_active(request, pk: int):
    account = get_object_or_404(User, pk=pk)
    ensure_can_manage_target(request.user, account)
    new_state = not account.is_active
    try:
        set_business_account_active(
            account=account,
            actor=request.user,
            is_active=new_state,
            request=request,
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "账号已启用。" if new_state else "账号已停用。")
    return redirect("accounts:account_list")


@role_required(User.Role.ADMIN)
def account_password_reset(request, pk: int):
    account = get_object_or_404(User, pk=pk)
    ensure_can_manage_target(request.user, account)

    if request.method == "POST":
        form = AccountPasswordResetForm(request.POST, target_user=account)
        if form.is_valid():
            account.set_password(form.cleaned_data["new_password1"])
            account.save(update_fields=["password"])
            terminate_user_sessions(account.pk)
            record_account_action(
                actor=request.user,
                target_user=account,
                action=AccountAuditLog.Action.PASSWORD_RESET,
                summary="由业务管理员重置了账号密码",
                request=request,
            )
            messages.success(request, "账号密码已重置，原会话已失效。")
            return redirect("accounts:account_list")
    else:
        form = AccountPasswordResetForm(target_user=account)
    return render(
        request,
        "accounts/account_password_reset.html",
        {"form": form, "account": account},
    )


@role_required(User.Role.ADMIN)
def audit_log(request):
    logs = AccountAuditLog.objects.select_related("actor", "target_user")
    return render(request, "accounts/audit_log.html", {"logs": logs})


def account_disabled(request):
    return render(request, "accounts/account_disabled.html", status=403)


def permission_denied(request, exception=None):
    return render(request, "accounts/403.html", status=403)
