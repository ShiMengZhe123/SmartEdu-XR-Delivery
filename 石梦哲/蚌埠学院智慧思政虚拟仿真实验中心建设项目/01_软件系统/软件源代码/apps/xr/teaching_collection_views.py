import json
from functools import lru_cache
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from integrations.voice.adapter import VoiceProviderError
from integrations.voice.windows_speech import synthesize, voices

from .anhui_spaces import BOUNDS, SPACE_ROOT, SPACE_TITLES, SPACES, SPAWN, collider
from .models import SceneProject
from .permissions import can_manage_scene, can_view_scene
from .practice_catalog import GALLERY_SLUGS
from .practice_views import RESOURCES, supports_practice
from .teaching_collections import ANHUI_SOURCES, ANHUI_TOPICS, THREE_D_RESOURCES, course_mapping
from .teaching_models import MODELS, TOPIC_MODELS


ANHUI_MEDIA_ROOT = "delivery/3d/teaching/anhui"
MODEL_ROOT = "delivery/3d/teaching/models"


def authorized_practices(request, ids):
    exercises = {key: RESOURCES[key] for key in ids}
    slugs = {GALLERY_SLUGS[activity.scene] for activity in exercises.values()}
    scenes = {
        scene.slug: scene for scene in SceneProject.objects.filter(slug__in=slugs)
        .select_related("base_asset")
        if can_view_scene(request.user, scene) and scene.base_asset.runtime_glb
        and scene.base_asset.runtime_glb.storage.exists(scene.base_asset.runtime_glb.name)
    }
    result = {}
    for key, activity in exercises.items():
        scene = scenes.get(GALLERY_SLUGS[activity.scene])
        if supports_practice(activity, scene):
            result[key] = (activity, scene)
    return result


@login_required
@require_safe
def resource_library(request):
    available = authorized_practices(request, (row.exercise for row in THREE_D_RESOURCES))
    categories = tuple(dict.fromkeys(row.theme for row in THREE_D_RESOURCES if row.exercise in available))
    category = request.GET.get("category", "")
    cards = [
        (row, available[row.exercise][1]) for row in THREE_D_RESOURCES
        if row.exercise in available and (not category or row.theme == category)
    ]
    return render(request, "xr/teaching_collection_index.html", {
        "title": "3D 思政资源库",
        "summary": "按教学主题浏览授权资源。打开资源可预览展项、查阅学习目标并直接进入对应三维练习。",
        "rows": cards, "categories": categories, "category": category, "details_url": "xr:resource_detail",
    })


@login_required
@require_safe
def resource_detail(request, key):
    row = next((item for item in THREE_D_RESOURCES if item.key == key), None)
    if not row:
        raise Http404
    result = authorized_practices(request, (row.exercise,)).get(row.exercise)
    if not result:
        raise Http404
    activity, scene = result
    return render(request, "xr/teaching_collection_detail.html", {
        "row": row, "scene": scene, "course": course_mapping(activity)[0],
        "objective": activity.goal, "lesson": row.prompt, "artifact": row.learning_output,
        "exercises": [result], "index_url": "xr:resource_library",
        "models": teaching_models("catalog", row),
    })


@login_required
@require_safe
def anhui_library(request):
    available = authorized_practices(request, {key for row in ANHUI_TOPICS for key in row.exercises})
    return render(request, "xr/teaching_collection_index.html", {
        "title": "安徽思政专题",
        "summary": "通过专题导读、馆内展项和独立实训学习安徽案例。现有内容可用于校本审校和试教。",
        "rows": [(row, available[row.exercises[0]][1]) for row in ANHUI_TOPICS if row.exercises[0] in available],
        "details_url": "xr:anhui_detail",
    })


@login_required
@require_safe
def anhui_detail(request, key):
    row = next((item for item in ANHUI_TOPICS if item.key == key), None)
    if not row:
        raise Http404
    available = authorized_practices(request, row.exercises)
    if row.exercises[0] not in available:
        raise Http404
    folder = settings.BASE_DIR / ANHUI_MEDIA_ROOT
    video = None
    if (folder / f"{row.key}.mp4").is_file() and (folder / "manifest.json").is_file():
        with (folder / "manifest.json").open(encoding="utf-8") as source:
            video = json.load(source)["topics"].get(row.key)
        if video:
            video = video | {
                "url": reverse("xr:anhui_media", args=[row.key, "video"]),
                "subtitles_url": reverse("xr:anhui_media", args=[row.key, "subtitles"]),
            }
    return render(request, "xr/teaching_collection_detail.html", {
        "row": row, "scene": available[row.exercises[0]][1], "course": row.course,
        "objective": row.objective, "lesson": row.lesson, "artifact": row.artifact,
        "exercises": [available[key] for key in row.exercises if key in available], "index_url": "xr:anhui_library",
        "video": video, "models": teaching_models("anhui", row), "sources": ANHUI_SOURCES[row.key],
        "space_url": reverse("xr:anhui_space", args=[row.key])
        if (settings.BASE_DIR / SPACE_ROOT / f"{row.key}.glb").is_file() else "",
        "space_title": SPACE_TITLES[row.key],
    })


def _topic_space(request, key):
    row = next((item for item in ANHUI_TOPICS if item.key == key), None)
    path = settings.BASE_DIR / SPACE_ROOT / f"{key}.glb"
    if not row or not path.is_file() or not authorized_practices(request, (row.exercises[0],)):
        raise Http404
    return row, path


@lru_cache(maxsize=18)
def _station_audio(title, evidence):
    voice = next((name for name in voices() if "Huihui" in name), None)
    if not voice:
        raise VoiceProviderError("本机普通话音色不可用。")
    return synthesize(f"{title}。{evidence}", voice, queue_timeout=3)


@login_required
@require_http_methods(["GET", "POST"])
def anhui_space(request, key):
    row, _ = _topic_space(request, key)
    stops = SPACES[key]
    if request.method == "POST":
        station = request.POST.get("station", "")
        answer = request.POST.get("answer", "")
        if station not in ("0", "1", "2") or answer not in ("0", "1", "2"):
            return JsonResponse({"error": "请选择有效的展项和答案。"}, status=400)
        correct = stops[int(station)].correct == int(answer)
        session_key = f"anhui_stops_{key}"
        passed = set(request.session.get(session_key, []))
        if correct:
            passed.add(int(station))
            request.session[session_key] = sorted(passed)
        return JsonResponse({"correct": correct, "passed": sorted(passed)})
    return render(request, "xr/anhui_space.html", {
        "row": row, "title": SPACE_TITLES[key], "sources": ANHUI_SOURCES[key],
        "exercise_url": reverse("xr:practice_detail", args=[row.exercises[0]]),
        "space_config": {
            "model": reverse("xr:anhui_space_media", args=[key, "glb"]),
            "spawn": SPAWN, "bounds": BOUNDS, "passed": request.session.get(f"anhui_stops_{key}", []),
            "stops": [
                {"title": stop.title, "position": stop.position, "size": stop.size, "collision": collider(stop),
                 "rotation": stop.rotation,
                 "evidence": stop.evidence, "question": stop.question, "options": stop.options,
                 "audio": reverse("xr:anhui_space_media", args=[key, f"voice-{index}"]),
                 "model": reverse("xr:teaching_model_media", args=["anhui", key, stop.model, "glb"])
                 if stop.model else ""}
                for index, stop in enumerate(stops)
            ],
        },
    })


@login_required
@require_safe
def anhui_space_media(request, key, kind):
    _, path = _topic_space(request, key)
    if kind == "glb":
        response = FileResponse(path.open("rb"), content_type="model/gltf-binary")
    elif kind in ("voice-0", "voice-1", "voice-2"):
        stop = SPACES[key][int(kind[-1])]
        try:
            response = HttpResponse(_station_audio(stop.title, stop.evidence), content_type="audio/wav")
        except VoiceProviderError:
            return HttpResponse("本机语音暂时不可用，可阅读展项讲稿。", status=503)
    else:
        raise Http404
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_safe
def anhui_media(request, key, kind):
    row = next((item for item in ANHUI_TOPICS if item.key == key), None)
    if not row or not authorized_practices(request, (row.exercises[0],)):
        raise Http404
    if kind == "video":
        extension, media_type = "mp4", "video/mp4"
    elif kind == "subtitles":
        extension, media_type = "vtt", "text/vtt"
    else:
        raise Http404
    try:
        file = (settings.BASE_DIR / ANHUI_MEDIA_ROOT / f"{row.key}.{extension}").open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    response = FileResponse(file, content_type=media_type)
    response["Cache-Control"] = "private, no-store"
    return response


def teaching_models(collection, row):
    keys = (row.key,) if collection == "catalog" else TOPIC_MODELS[row.key]
    folder = settings.BASE_DIR / MODEL_ROOT
    return [{
        "url": reverse("xr:teaching_model", args=[collection, row.key, model_key]),
        "title": MODEL_TITLES.get(model_key, row.title),
    } for model_key in keys if (folder / f"{model_key}.glb").is_file()]


MODEL_TITLES = {row.key: row.title for row in THREE_D_RESOURCES} | {
    "anhui-technology": "科技专题时间轴",
    "anhui-xiaogang": "小岗村教学沙盘",
    "anhui-dabie": "大别山地形与展陈器具",
    "anhui-liuchixiang": "六尺巷通行空间",
    "anhui-jianghuai": "淮河舟船与航运",
}
MODEL_EXERCISES = {row.key: row.exercise for row in THREE_D_RESOURCES}


def get_teaching_model(request, collection, key, model_key):
    if collection == "catalog":
        row = next((item for item in THREE_D_RESOURCES if item.key == key == model_key), None)
        exercises = (row.exercise,) if row else ()
    elif collection == "anhui" and model_key in TOPIC_MODELS.get(key, ()):
        row = next((item for item in ANHUI_TOPICS if item.key == key), None)
        exercises = row.exercises if row else ()
    else:
        raise Http404
    if not exercises or model_key not in MODELS:
        raise Http404
    model = MODELS[model_key]
    available = authorized_practices(request, exercises)
    if exercises[0] not in available:
        raise Http404
    activity, scene = available.get(MODEL_EXERCISES.get(model_key, exercises[0]), (None, None))
    model_path = settings.BASE_DIR / MODEL_ROOT / f"{model_key}.glb"
    if not activity or activity.scene != model.scene or not model_path.is_file():
        raise Http404
    return row, model, activity, scene, model_path


@login_required
@require_safe
def teaching_model(request, collection, key, model_key, kind="viewer"):
    row, model, activity, scene, path = get_teaching_model(request, collection, key, model_key)
    title = MODEL_TITLES[model_key]
    args = [collection, key, model_key]
    if kind == "viewer":
        return render(request, "xr/teaching_model.html", {
            "title": title,
            "model_url": reverse("xr:teaching_model_media", args=[*args, "glb"]),
            "package_url": reverse("xr:teaching_model_media", args=[*args, "package"])
            if can_manage_scene(request.user, scene) else "",
            "detail_url": reverse("xr:resource_detail" if collection == "catalog" else "xr:anhui_detail", args=[row.key]),
            "exercise": activity,
            "observations": model.observations,
        })
    if kind == "glb":
        response = FileResponse(path.open("rb"), content_type="model/gltf-binary")
    elif kind == "package" and can_manage_scene(request.user, scene):
        manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
        entry = manifest["exhibits"][model_key] | {
            "title": title, "observations": model.observations,
            "license_status": manifest["license_status"], "file": f"{title}.glb",
        }
        package = BytesIO()
        with ZipFile(package, "w", ZIP_DEFLATED) as archive:
            archive.write(path, arcname=entry["file"])
            archive.writestr("资源清单.json", json.dumps(entry, indent=2, ensure_ascii=False))
            archive.writestr(
                "教学使用说明.txt",
                f"{title}\n\n{activity.goal}\n{activity.observe}\n\n"
                "请使用支持 glTF 2.0 的工具导入 GLB，模型包含所需网格、材质及适用动画。\n"
                "此包用于独立展项演示。综合教学、判分及成果记录请进入平台实训。\n"
                f"权限与审校范围：{entry['license_status']}\n",
            )
        package.seek(0)
        response = FileResponse(package, as_attachment=True, filename=f"{title}.zip", content_type="application/zip")
    else:
        raise Http404
    response["Cache-Control"] = "private, no-store"
    return response
