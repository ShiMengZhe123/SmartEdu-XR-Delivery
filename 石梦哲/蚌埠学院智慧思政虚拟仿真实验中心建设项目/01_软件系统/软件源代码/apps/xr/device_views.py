"""Views for local equipment teaching and device input validation."""

from functools import lru_cache

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from integrations.voice.adapter import VoiceProviderError
from integrations.voice.windows_speech import synthesize, voices

from .device_catalog import MOTION_LESSONS, RIDES, TERRAIN, TIMELINE
from .models import ScenePracticeAttempt, SceneProject
from .permissions import can_view_scene
from .practice_catalog import GALLERY_SLUGS
from .practice_views import RESOURCES, supports_practice


equipment_user = role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
RIDES_BY_ID = {ride.activity: ride for ride in RIDES}


def _permitted_scenes(user, scene_codes):
    by_slug = {GALLERY_SLUGS[code]: code for code in scene_codes}
    scenes = SceneProject.objects.select_related("base_asset").filter(slug__in=by_slug)
    return {by_slug[scene.slug]: scene for scene in scenes if can_view_scene(user, scene)}


def _environment(scene):
    return scene.definition.get("environment", {})


def _viewpoints(scene):
    return {
        zone["id"]: zone
        for zone in _environment(scene).get("party_history", {}).get("galleries", ())
        if zone.get("id") and len(zone.get("position", ())) == len(zone.get("target", ())) == 3
    }


def _scene_payload(scene, view):
    environment = _environment(scene)
    field = scene.base_asset
    base_url = reverse("xr:asset_runtime", args=[field.pk])
    return {
        "asset": f"{base_url}?profile=mobile&v={field.version}",
        "position": view["position"],
        "target": view["target"],
        "route_bounds": environment.get("party_history", {}).get("routeBounds"),
        "collision_proxies": environment.get("collision_proxies", ()),
    }


def _ride_context(user, ride):
    activity = RESOURCES[ride.activity]
    scene = get_object_or_404(
        SceneProject.objects.select_related("base_asset"), slug=GALLERY_SLUGS[activity.scene],
    )
    destination = _viewpoints(scene).get(ride.destination)
    if not can_view_scene(user, scene) or not supports_practice(activity, scene) or not destination:
        raise Http404("骑行教学路线当前不可用。")
    return activity, scene, destination


@equipment_user
@require_GET
def equipment_index(request):
    return render(request, "xr/equipment/index.html")


@equipment_user
@require_GET
def ride_index(request):
    scenes = _permitted_scenes(request.user, {RESOURCES[ride.activity].scene for ride in RIDES})
    completed = set(ScenePracticeAttempt.objects.filter(
        student=request.user, activity_id__in=RIDES_BY_ID, passed_at__isnull=False,
    ).values_list("activity_id", flat=True))
    available = []
    for ride in RIDES:
        activity = RESOURCES[ride.activity]
        scene = scenes.get(activity.scene)
        if scene and supports_practice(activity, scene) and ride.destination in _viewpoints(scene):
            available.append((activity, scene, activity.id in completed))
    return render(request, "xr/equipment/rides.html", {"rides": available})


@equipment_user
@require_GET
def ride_detail(request, activity_id):
    ride = RIDES_BY_ID.get(activity_id)
    if not ride:
        raise Http404
    activity, scene, destination = _ride_context(request.user, ride)
    payload = _scene_payload(scene, destination)
    payload["zone"] = destination["label"]
    return render(request, "xr/equipment/ride.html", {
        "scene": scene, "activity": activity, "ride_config": payload,
    })


@lru_cache(maxsize=len(RIDES))
def _ride_audio(title, goal, observe):
    voice = next((name for name in voices() if "Huihui" in name), None)
    if not voice:
        raise VoiceProviderError("本机未检测到已验证的普通话音色。")
    return synthesize(f"{title}。学习目标：{goal}。观察提示：{observe}", voice)


@equipment_user
@require_GET
def narration(request, activity_id):
    ride = RIDES_BY_ID.get(activity_id)
    if not ride:
        raise Http404
    activity, _, _ = _ride_context(request.user, ride)
    try:
        audio = _ride_audio(activity.title, activity.goal, activity.observe)
    except VoiceProviderError:
        return HttpResponse("本机普通话语音暂不可用，可以阅读同一讲稿。", status=503)
    response = HttpResponse(audio, content_type="audio/wav")
    response["Cache-Control"] = "private, max-age=900"
    return response


@equipment_user
@require_GET
def motion_screen(request):
    scenes = _permitted_scenes(request.user, {
        RESOURCES[row.practice].scene for row in MOTION_LESSONS if row.practice
    })
    lessons = [
        {
            "id": row.id, "title": row.title, "purpose": row.purpose, "prompt": row.prompt,
            "left": row.left, "right": row.right, "answer": row.answer, "rationale": row.rationale,
            "practice_url": reverse("xr:practice_detail", args=[row.practice])
            if row.practice and supports_practice(RESOURCES[row.practice], scenes.get(RESOURCES[row.practice].scene))
            else "",
        }
        for row in MOTION_LESSONS
    ]
    return render(request, "xr/equipment/motion.html", {"lessons": lessons})


@equipment_user
@require_GET
def sand_table(request):
    scene = _permitted_scenes(request.user, {"009"}).get("009")
    if not scene or not scene.base_asset.runtime_glb or not scene.base_asset.is_active:
        raise Http404("乡村振兴沙盘当前未向此账号开放。")
    views = _viewpoints(scene)
    points = [
        {
            **_scene_payload(scene, views[row.destination]),
            "code": row.marker, "title": row.name, "instruction": row.instruction,
            "practice_url": reverse("xr:practice_detail", args=[row.activity]),
        }
        for row in TERRAIN
        if row.destination in views and supports_practice(RESOURCES[row.activity], scene)
    ]
    return render(request, "xr/equipment/sand.html", {"points": points})


@equipment_user
@require_GET
def slide_screen(request):
    stops = [
        {"year": year, "title": title, "task": task}
        for year, title, task in TIMELINE
    ]
    return render(request, "xr/equipment/slide.html", {"stops": stops})
