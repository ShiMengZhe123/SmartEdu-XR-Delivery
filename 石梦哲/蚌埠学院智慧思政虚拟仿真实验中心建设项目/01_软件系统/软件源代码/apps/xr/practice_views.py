from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import SceneProject, ScenePracticeAttempt
from .permissions import can_view_scene
from .practice_catalog import GALLERY_SLUGS
from .practice_offline import redeem_record, validate_record
from .practice_sources import SOURCE_TASKS, SourceTask, assess_source_step, source_items
from .practice_tasks import MOTION_TASKS, PLAYBACK_FIELDS, assess_step
from .services import run_with_sqlite_retry


CATALOG = MOTION_TASKS + SOURCE_TASKS
RESOURCES = {task.id: task for task in CATALOG}


def _submit_record(user, raw):
    values = validate_record(raw, user,
                             lambda pk: SceneProject.objects.select_related("base_asset").filter(pk=pk).first())
    passed, feedback, repeated = run_with_sqlite_retry(lambda: redeem_record(user, *values))
    return {"passed": passed, "text": feedback, "repeated": repeated, "saved": True}


@require_http_methods(["GET", "POST"])
def practice_sync_json(request):
    if not request.user.is_authenticated:
        return JsonResponse({"text": "请在平台登录后继续同步。"}, status=401)
    if request.user.role != "student":
        return JsonResponse({"text": "请切换至下载练习的学生账号。"}, status=403)
    if request.method == "GET":
        response = JsonResponse({"csrf": get_token(request), "student": request.user.pk})
        response["Cache-Control"] = "private, no-store"
        return response
    try:
        return JsonResponse(_submit_record(request.user, request.POST.get("record")))
    except ValueError as error:
        return JsonResponse({"text": str(error), "saved": False}, status=422)


@login_required
@require_http_methods(["GET", "POST"])
def practice_sync(request):
    if request.user.role != "student":
        return HttpResponseForbidden("学生账号才能同步自己的离线实训。")
    result = None
    if request.method == "POST":
        try:
            result = _submit_record(request.user, request.POST.get("record"))
        except ValueError as error:
            result = {"text": str(error), "saved": False}
    return render(request, "xr/practice_sync.html", {"result": result})


def supports_practice(activity, scene):
    if isinstance(activity, SourceTask):
        if not scene or not scene.base_asset.is_active:
            return False
        if len(source_items(activity, scene)) != len(activity.sources):
            return False
        if activity.scene == "008":
            return True
        boards = scene.definition.get("environment", {}).get("party_history", {}).get("boards", [])
        return set(activity.sources) <= {board["id"] for board in boards}
    return (scene and scene.base_asset.is_active and scene.base_asset.runtime_glb
            and any(clip["id"] == activity.clip for clip in scene.base_asset.animation_clips))


@login_required
def practice_index(request):
    gallery = request.GET.get("gallery", "").strip()
    search = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "").strip()
    scenes = {scene.slug: scene for scene in SceneProject.objects.filter(
        slug__in=GALLERY_SLUGS.values(),
    ).select_related("base_asset")}
    allowed = {slug for slug, scene in scenes.items() if can_view_scene(request.user, scene)}
    completed = set(ScenePracticeAttempt.objects.filter(
        student=request.user, passed_at__isnull=False,
    ).values_list("activity_id", flat=True))
    activities = []
    for activity in CATALOG:
        slug = GALLERY_SLUGS[activity.scene]
        scene = scenes.get(slug)
        if slug not in allowed or not supports_practice(activity, scene):
            continue
        if ((gallery and activity.scene != gallery) or
                (category and activity.category != category) or
                (search and search.casefold() not in
                 f"{activity.title} {activity.goal} {activity.category} {scene.title}".casefold())):
            continue
        activities.append((activity, scene, activity.id in completed))
    return render(request, "xr/practice_index.html", {
        "activities": activities, "search": search, "category": category, "gallery": gallery,
        "seen_galleries": [(code, scenes[slug].title) for code, slug in GALLERY_SLUGS.items() if slug in allowed],
        "categories": sorted({activity.category for activity in CATALOG}),
        "panorama_available": GALLERY_SLUGS["002"] in allowed,
    })


@login_required
@require_http_methods(["GET", "POST"])
def practice_detail(request, activity_id):
    activity = RESOURCES.get(activity_id)
    if not activity:
        raise Http404
    scene = get_object_or_404(SceneProject.objects.select_related("base_asset"), slug=GALLERY_SLUGS[activity.scene])
    if not can_view_scene(request.user, scene):
        raise PermissionDenied
    if not supports_practice(activity, scene):
        raise Http404("三维练习所需的模型或动画当前不可用。")
    return _task_detail(request, activity, scene)


def _task_detail(request, activity, scene):
    is_source = isinstance(activity, SourceTask)
    clip = None if is_source else next(
        clip for clip in scene.base_asset.animation_clips if clip["id"] == activity.clip
    )
    attempts = ScenePracticeAttempt.objects.filter(student=request.user, activity_id=activity.id)
    attempt = attempts.first()
    position = attempt.task_position if attempt else 0
    revision = attempt.attempts if attempt else 0
    next_step = activity.steps[position][0] if position < len(activity.steps) else ""

    if request.method == "POST":
        if request.user.role != "student":
            raise PermissionDenied("仅学生可提交练习记录。")
        step = request.POST.get("step")
        if request.POST.get("revision") != str(revision) or step not in {"reset", next_step} or not step:
            messages.info(request, "练习进度已变化，请按当前步骤继续。")
        else:
            attempt, _ = ScenePracticeAttempt.objects.get_or_create(
                student=request.user, activity_id=activity.id, defaults={"scene": scene},
            )
            current = attempts.filter(pk=attempt.pk, attempts=revision, task_position=position)
            updates = {"attempts": F("attempts") + 1, "updated_at": timezone.now()}
            if step == "reset":
                updates.update(task_position=0, last_answer=None)
                feedback = "本次操作进度已重置，已通过记录保留。"
            else:
                if is_source:
                    accepted, feedback = assess_source_step(activity, step, request.POST)
                else:
                    accepted, feedback = assess_step(
                        activity, step, request.POST, authored_duration=clip.get("duration_seconds"),
                    )
                if accepted:
                    updates["task_position"] = position + 1
                    if step == "identify":
                        updates["last_answer"] = activity.correct
                    if position + 1 == len(activity.steps) and attempt.passed_at is None:
                        updates["passed_at"] = timezone.now()
            if not current.update(**updates):
                feedback = "练习进度已变化，请按当前步骤继续。"
            messages.info(request, feedback)
        return redirect("xr:practice_detail", activity_id=activity.id)

    context = {
        "activity": activity, "scene": scene, "attempt": attempt, "position": position,
        "revision": revision, "step": next_step, "choices": enumerate(activity.options),
    }
    if is_source:
        context["sources"] = [
            (number, hotspot, reverse("xr:party_history_board", args=[scene.slug, number])
             if activity.scene != "008" else "")
            for number, hotspot in sorted(source_items(activity, scene).items())
        ]
        return render(request, "xr/practice_sources.html", context)
    return render(request, "xr/practice_task.html", context | {
        "clip": clip,
        "playback_fields": PLAYBACK_FIELDS,
        "scene_url": reverse("xr:scene_player", args=[scene.slug], query={"task": activity.id}),
    })
