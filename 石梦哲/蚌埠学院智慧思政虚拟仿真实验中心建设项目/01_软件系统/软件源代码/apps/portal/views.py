from django.conf import settings
from django.db.models import Case, Exists, OuterRef, Q, Value, When
from django.http import FileResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import cache_control

from apps.accounts.permissions import landing_url_name_for_user
from apps.courses.permissions import can_view_resource
from apps.courses.services import accessible_courses
from apps.resources.models import LearningResource
from apps.xr.models import ScenePracticeAttempt, SceneProject, SceneVisit
from apps.xr.permissions import can_view_scene

from .article_services import public_article_queryset
from .models import Category


def visible_resource_items(user, *, limit=6):
    if not getattr(user, "is_authenticated", False):
        return []
    courses = accessible_courses(user).select_related("teacher")
    resources = (
        LearningResource.objects.filter(course__in=courses, is_active=True)
        .select_related("course", "chapter")
        .order_by("-created_at")
    )
    return [
        {
            "title": resource.title,
            "summary": (
                resource.description
                or f"{resource.course.title} · {resource.get_resource_kind_display()}"
            ),
            "resource_type": resource.get_resource_kind_display(),
            "url": resource.course.get_absolute_url(),
        }
        for resource in resources
        if can_view_resource(user, resource)
    ][:limit]


def visible_simulation_items(user, *, limit=10):
    if not getattr(user, "is_authenticated", False):
        return []
    scenes = (
        SceneProject.objects.filter(status=SceneProject.Status.PUBLISHED)
        .select_related("base_asset", "owner")
        .prefetch_related("classes")
    )
    if not (user.is_superuser or user.role == "admin"):
        if user.role == "student":
            scenes = scenes.filter(
                classes__is_active=True,
                classes__memberships__student=user,
            ).annotate(
                studied=Exists(SceneVisit.objects.filter(
                    scene_id=OuterRef("pk"), student=user, active_seconds__gt=0,
                )),
                passed=Exists(ScenePracticeAttempt.objects.filter(
                    scene_id=OuterRef("pk"), student=user, passed_at__isnull=False,
                )),
            ).annotate(
                priority=Case(When(studied=True, passed=False, then=Value(0)),
                              When(passed=False, then=Value(1)), default=Value(2)),
            ).order_by("priority", "-published_at", "pk")
        else:
            scenes = scenes.filter(Q(owner=user) | Q(co_editors=user))
    return [
        {
            "title": scene.title,
            "cover_url": reverse("xr:asset_preview", args=[scene.base_asset_id])
            if scene.base_asset.preview_image else "",
            "summary": scene.description
            or f"Maya 三维教学场景 · {scene.base_asset.get_category_display()}",
            "url": (
                reverse("xr:scene_player", kwargs={"slug": scene.slug})
                if user.role == "student"
                else reverse("xr:scene_editor", kwargs={"slug": scene.slug})
            ),
            "recommendation": (
                "从上次学习继续" if scene.priority == 0 else
                "探索已授权的新场馆" if scene.priority == 1 else
                "复习已有通过记录的实训"
            ) if hasattr(scene, "priority") else "",
        }
        for scene in scenes.distinct()
        if can_view_scene(user, scene)
    ][:limit]


def home(request):
    """Render the public portal with role-aware account entry points."""
    login_url = reverse("accounts:login")
    news_category = Category.objects.filter(slug="news").first()
    notice_category = Category.objects.filter(slug="notices").first()
    news_items = (
        public_article_queryset(news_category)[:5]
        if news_category
        else []
    )
    notice_items = (
        public_article_queryset(notice_category)[:6]
        if notice_category
        else []
    )
    resource_items = visible_resource_items(request.user)
    simulation_items = visible_simulation_items(request.user)

    context = {
        "current_workspace_url": "",
        "current_role_label": "",
        "current_area": "",
        "account_cta_url": login_url,
        "account_cta_label": "登录工作台",
        "news_items": news_items,
        "notice_items": notice_items,
        "resource_items": resource_items,
        "simulation_items": simulation_items,
    }
    if request.user.is_authenticated:
        if request.user.is_superuser:
            current_area = "admin"
            current_role_label = "技术超级管理员"
        else:
            current_area = request.user.role
            current_role_label = request.user.get_role_display()
        context.update(
            {
                "current_workspace_url": reverse(
                    landing_url_name_for_user(request.user)
                ),
                "current_role_label": current_role_label,
                "current_area": current_area,
                "account_cta_url": reverse(
                    landing_url_name_for_user(request.user)
                ),
                "account_cta_label": "进入我的工作台",
            }
        )

    role_entries = [
        {
            "key": "student",
            "number": "01",
            "icon": "icon-book",
            "label": "学生学习中心",
            "title": "进入课程与资源空间",
            "description": (
                "查看学习任务、开放课程和已授权的教学资源，"
                "管理个人学习记录。"
            ),
        },
        {
            "key": "editor",
            "number": "02",
            "icon": "icon-pen",
            "label": "内容编辑工作台",
            "title": "参与学院内容建设",
            "description": (
                "面向内容建设人员，提供栏目资讯与教学资源的"
                "编辑、整理和提交空间。"
            ),
        },
        {
            "key": "teacher",
            "number": "03",
            "icon": "icon-users",
            "label": "教师教学中心",
            "title": "组织班级与教学课程",
            "description": (
                "管理所授班级、课程与教学资料，跟踪教学组织与课程发布。"
            ),
        },
        {
            "key": "admin",
            "number": "04",
            "icon": "icon-grid",
            "label": "平台管理中心",
            "title": "管理账号与平台服务",
            "description": (
                "管理业务账号、角色分配与平台运行信息，"
                "保障教学服务有序开展。"
            ),
        },
    ]
    for entry in role_entries:
        if not request.user.is_authenticated:
            entry.update(
                {
                    "url": login_url,
                    "available": True,
                    "action_label": f"登录{entry['label']}",
                }
            )
        elif entry["key"] == context["current_area"]:
            entry.update(
                {
                    "url": context["current_workspace_url"],
                    "available": True,
                    "action_label": f"进入{entry['label']}",
                }
            )
        else:
            entry.update(
                {
                    "url": "",
                    "available": False,
                    "action_label": "当前账号无此入口",
                }
            )

    context["role_entries"] = role_entries
    return render(request, "portal/home.html", context)


@cache_control(public=True, max_age=86_400)
def favicon(request):
    """Serve a stable browser icon path without relying on favicon.ico 404s."""
    icon = settings.BASE_DIR / "static" / "favicon.ico"
    return FileResponse(icon.open("rb"), content_type="image/x-icon")
