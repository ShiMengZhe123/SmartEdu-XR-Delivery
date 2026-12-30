"""Authorized entry points and resource limits for the HTTPS inspection instance."""

import json
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from config.urls import handler403, urlpatterns as product_urls  # noqa: F401

DOCUMENTS = {
    "manual": ('SmartEdu-XR智慧思政教育教学中心平台用户手册.pdf',
               "SmartEdu-XR智慧思政教育教学中心平台用户手册.pdf"),
    "tender": ("原始招标文件.docx", "原始招标文件.docx"),
    "walkthrough": ("06_成果展示/视频/002全景漫游.mp4", "产品演示视频/002全景漫游.mp4"),
    "courtroom": ("06_成果展示/视频/007法庭连续漫游.webm", "产品演示视频/007法庭连续漫游.webm"),
    "screenshot": ("06_成果展示/截图/教师工作台.png", "产品功能截图/教师工作台.png"),
    "anhui": ("06_成果展示/截图/安徽科技专题.png", "产品功能截图/安徽科技专题.png"),
    "guide": ("06_成果展示/截图/数字人带路实测.png", "产品功能截图/数字人带路实测.png"),
    "verification": ("07_测试验收/阶段交付核验.md", "测试及验收记录/阶段交付核验.md"),
}


def review_limits(get_response):
    def middleware(request):
        request.online_review = True
        # The Django maintenance console and online AI setup are outside this review.
        if request.path_info.startswith(("/admin/", "/ai/models/")) or (
            request.path_info.startswith("/learning/xr/models/") and request.path_info.endswith("/package/")
        ):
            return HttpResponse(status=404)
        if request.method in {"POST", "PUT", "PATCH"}:
            length = request.META.get("CONTENT_LENGTH", "")
            if length.isdecimal() and int(length) > 64 * 1024 * 1024:
                return HttpResponse("上传文件超过 64 MB。", status=413)
            if request.user.is_authenticated and request.path.endswith((
                "/answer/", "/ask/", "/send/", "/ai-lesson/job/", "/generate/",
            )):
                key = f"review-ai:{request.user.pk}:{int(time.time()) // 60}"
                cache.add(key, 0, timeout=120)
                if cache.incr(key) > 12:
                    return HttpResponse("请求过于频繁，请稍后再试。", status=429)
        response = get_response(request)
        response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        return response

    return middleware


@login_required
@never_cache
@require_safe
def review_home(request):
    inventory = json.loads((settings.REVIEW_HOME / "模型成果.json").read_text(encoding="utf-8"))
    return render(request, "review/portal.html", {
        "groups": inventory["groups"],
        "independent_fbx": inventory["independent_fbx"],
        "revision": inventory["revision"][:7],
        "clients": inventory["clients"],
    })


@login_required
@never_cache
@require_safe
def review_document(request, key):
    if key not in DOCUMENTS:
        raise Http404
    root = settings.REVIEW_DELIVERY
    classified, legacy = DOCUMENTS[key]
    relative = classified if getattr(settings, "REVIEW_CLASSIFIED_DELIVERY", False) else legacy
    file = (root / relative).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        raise Http404
    return FileResponse(file.open("rb"), as_attachment=key == "tender", filename=file.name,
                        content_type="text/plain; charset=utf-8" if key == "verification" else None)


urlpatterns = [
    path("review/", review_home, name="online_review"),
    path("review/materials/<slug:key>/", review_document, name="online_review_material"),
    *product_urls,
]
