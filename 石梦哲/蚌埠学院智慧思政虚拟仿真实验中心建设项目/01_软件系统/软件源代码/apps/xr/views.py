import base64
import json
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError
from django.db.models import Q
from django.http import FileResponse, Http404, HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required

from .classroom import classroom_action, classroom_config, classroom_lessons, classroom_state
from .forms import SceneProjectForm
from .media import scene_media_resources
from .practice_catalog import BY_ID, GALLERY_SLUGS
from .practice_tasks import MOTION_BY_ID, MOTION_TASKS
from .practice_sources import SOURCE_TASKS
from .models import SceneAsset, ScenePracticeAttempt, SceneProject, SceneRevision, SceneRoom
from .permissions import (
    can_access_asset,
    can_manage_assets,
    can_manage_scene,
    can_view_scene,
)
from .services import (
    SceneRevisionConflict,
    create_scene_project,
    create_scene_room,
    join_scene_room,
    run_with_sqlite_retry as _run_with_sqlite_retry,
    record_visit_heartbeat,
    room_members,
    room_message_payload,
    publish_scene,
    protects_gallery,
    restore_scene_revision,
    save_scene_definition,
    update_room_presence,
)


GALLERY_SCENES = {f"SE-SCENE-{number:03d}" for number in range(1, 11)}


def _manageable_scene(user, slug):
    scene = get_object_or_404(
        SceneProject.objects.select_related("base_asset", "owner"),
        slug=slug,
    )
    if not can_manage_scene(user, scene):
        raise PermissionDenied("当前账号无权编辑该三维场景。")
    return scene


def _viewable_scene(user, slug):
    scene = get_object_or_404(
        SceneProject.objects.select_related("base_asset", "owner"),
        slug=slug,
    )
    if not can_view_scene(user, scene):
        raise PermissionDenied("当前账号无权访问该三维场景。")
    return scene


def _asset_payload(asset):
    revision_query = f"v={asset.version}"
    if asset.source_scene_id in GALLERY_SCENES:
        revision_query += f"&r={int(asset.updated_at.timestamp())}"
    return {
        "id": asset.pk,
        "slug": asset.slug,
        "name": asset.name,
        "category": asset.get_category_display(),
        "category_key": asset.category,
        "version": asset.version,
        "license": asset.license,
        "source_scene_id": asset.source_scene_id,
        "origin": asset.origin,
        "composition_mode": asset.composition_mode,
        "conflict_slugs": asset.conflict_slugs,
        "collision_proxies": asset.collision_proxies,
        "hotspots": asset.hotspots,
        "animation_clips": asset.animation_clips,
        "runtime_url": reverse("xr:asset_runtime", args=[asset.pk]) + f"?{revision_query}",
        "mobile_url": (
            reverse("xr:asset_runtime", args=[asset.pk]) + f"?profile=mobile&{revision_query}"
            if asset.mobile_glb else ""
        ),
        "preview_url": (
            reverse("xr:asset_preview", args=[asset.pk])
            if asset.preview_image
            else ""
        ),
    }


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def scene_library(request):
    scenes = SceneProject.objects.select_related("base_asset", "owner")
    if not can_manage_assets(request.user):
        scenes = scenes.filter(
            Q(owner=request.user) | Q(co_editors=request.user)
        ).distinct()
    assets = SceneAsset.objects.filter(is_active=True).order_by(
        "category", "name"
    )
    return render(
        request,
        "xr/scene_library.html",
        {
            "scenes": scenes,
            "protected_gallery_ids": {scene.pk for scene in scenes if protects_gallery(scene)},
            "asset_count": assets.count(),
            "assets": assets,
            "form": SceneProjectForm(user=request.user),
        },
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
@require_POST
def scene_create(request):
    form = SceneProjectForm(request.POST, user=request.user)
    if form.is_valid():
        try:
            scene = create_scene_project(form, actor=request.user)
        except (PermissionDenied, ValidationError) as error:
            messages.error(
                request,
                error.messages[0] if hasattr(error, "messages") else str(error),
            )
        else:
            messages.success(request, "三维场景已创建，可以开始编辑。")
            return redirect("xr:scene_editor", slug=scene.slug)
    else:
        messages.error(request, "场景信息不完整，请检查名称、标识和基础资产。")
    return redirect("xr:scene_library")


@role_required(User.Role.ADMIN, User.Role.TEACHER)
def scene_editor(request, slug):
    scene = _manageable_scene(request.user, slug)
    if protects_gallery(scene):
        return redirect("xr:scene_player", slug=slug)
    assets = SceneAsset.objects.filter(is_active=True).order_by(
        "category", "name"
    )
    revisions = scene.revisions.select_related("created_by")[:12]
    return render(
        request,
        "xr/scene_editor.html",
        {
            "scene": scene,
            "assets": assets,
            "media_resources": scene_media_resources(request.user).values(),
            "rule_practices": MOTION_TASKS + SOURCE_TASKS,
            "assets_payload": [_asset_payload(asset) for asset in assets],
            "revisions": revisions,
            "scene_definition": scene.definition,
            "audit_entries": scene.audit_entries.select_related("actor")[:8],
        },
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
@require_POST
def scene_save(request, slug):
    scene = _manageable_scene(request.user, slug)
    if request.content_type != "application/json":
        return JsonResponse(
            {"ok": False, "message": "请使用 JSON 格式保存场景。"},
            status=415,
        )
    if len(request.body) > 2 * 1024 * 1024:
        return JsonResponse(
            {"ok": False, "message": "场景数据超过 2 MB 限制。"},
            status=413,
        )
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse(
            {"ok": False, "message": "场景数据格式无效。"},
            status=400,
        )
    definition = payload.get("definition") if isinstance(payload, dict) else None
    expected_revision = (
        payload.get("expected_revision") if isinstance(payload, dict) else None
    )
    if expected_revision is not None and (
        type(expected_revision) is not int or expected_revision < 1
    ):
        return JsonResponse(
            {"ok": False, "message": "版本号无效。"},
            status=400,
        )
    try:
        scene = save_scene_definition(
            scene=scene,
            actor=request.user,
            definition=definition,
            expected_revision=expected_revision,
        )
    except SceneRevisionConflict as error:
        return JsonResponse(
            {"ok": False, "message": error.messages[0]},
            status=409,
        )
    except ValidationError as error:
        return JsonResponse(
            {"ok": False, "message": error.messages[0]},
            status=400,
        )
    return JsonResponse(
        {
            "ok": True,
            "message": "场景已保存。",
            "revision": scene.revision,
            "definition": scene.definition,
        }
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
@require_POST
def scene_publish(request, slug):
    scene = _manageable_scene(request.user, slug)
    try:
        publish_scene(scene=scene, actor=request.user)
    except (PermissionDenied, ValidationError) as error:
        messages.error(
            request,
            error.messages[0] if hasattr(error, "messages") else str(error),
        )
    else:
        messages.success(request, "三维场景已发布到授权班级。")
    return redirect("xr:scene_editor", slug=scene.slug)


@role_required(User.Role.ADMIN, User.Role.TEACHER)
@require_POST
def scene_revision_restore(request, slug, revision):
    scene = _manageable_scene(request.user, slug)
    try:
        restore_scene_revision(
            scene=scene,
            actor=request.user,
            revision=revision,
        )
    except SceneRevision.DoesNotExist:
        messages.error(request, "所选历史版本不存在。")
    except (PermissionDenied, ValidationError) as error:
        messages.error(
            request,
            error.messages[0] if hasattr(error, "messages") else str(error),
        )
    else:
        messages.success(request, f"已恢复场景版本 V{revision}。")
    return redirect("xr:scene_editor", slug=scene.slug)


@require_GET
def asset_runtime(request: HttpRequest, pk):
    if not request.user.is_authenticated:
        raise PermissionDenied("请先登录。")
    asset = get_object_or_404(SceneAsset, pk=pk)
    if not can_access_asset(request.user, asset):
        raise PermissionDenied("当前账号无权读取该三维资产。")
    mobile = request.GET.get("profile") == "mobile"
    field = asset.mobile_glb if mobile and asset.mobile_glb else asset.runtime_glb
    try:
        source = asset.open_runtime(mobile=mobile)
    except (FileNotFoundError, OSError) as error:
        raise Http404("三维运行资产不存在。") from error
    response = FileResponse(source, content_type="model/gltf-binary")
    response["Content-Disposition"] = (
        f'inline; filename="{Path(field.name).name}"'
    )
    response["Cache-Control"] = "private, max-age=300"
    return response


@require_GET
def asset_preview(request, pk):
    if not request.user.is_authenticated:
        raise PermissionDenied("请先登录。")
    asset = get_object_or_404(SceneAsset, pk=pk)
    if not asset.preview_image:
        raise Http404
    if not can_access_asset(request.user, asset):
        raise PermissionDenied("当前账号无权读取该素材封面。")
    try:
        source = asset.preview_image.open("rb")
    except (FileNotFoundError, OSError) as error:
        raise Http404("素材封面不存在。") from error
    suffix = Path(asset.preview_image.name).suffix.lower()
    content_type = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(suffix, "application/octet-stream")
    return FileResponse(source, content_type=content_type)


@role_required(User.Role.STUDENT)
def student_scene_list(request):
    scenes = SceneProject.objects.filter(
        status=SceneProject.Status.PUBLISHED,
        classes__is_active=True,
        classes__memberships__student=request.user,
    ).select_related("base_asset").distinct()
    return render(request, "xr/student_scene_list.html", {"scenes": scenes})


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
def scene_player(request, slug):
    scene = _viewable_scene(request.user, slug)
    return render_scene_player(request, scene)


def render_scene_player(request, scene, *, offline=False, offline_expires="", offline_practices=None):
    from apps.ai_workspace.scene_study import ROLE_SCENES

    slug = scene.slug
    assets = SceneAsset.objects.filter(is_active=True)
    asset_ids = {scene.base_asset_id}
    asset_ids.update(
        item.get("asset_id")
        for item in scene.definition.get("objects", [])
        if isinstance(item, dict)
    )
    assets = assets.filter(pk__in=asset_ids)
    party_history = None
    if scene.base_asset.source_scene_id in GALLERY_SCENES:
        party_history = scene.definition.get("environment", {}).get("party_history")
        if party_history and party_history.get("boards"):
            party_history = {**party_history, "boards": [
                {**board, "image": (f"files/board-{board['id']}.png" if offline else
                                    reverse("xr:party_history_board", args=[slug, board["id"]]))}
                for board in party_history["boards"]
            ]}
    classroom = scene.base_asset.source_scene_id == "SE-SCENE-008"
    court = scene.base_asset.source_scene_id == "SE-SCENE-007" and bool(classroom_config(scene))
    classroom_course = ""
    classroom_return = ""
    if request.GET.get("from_classroom") == "1" and not classroom:
        classroom_project = SceneProject.objects.filter(slug="demo-se-scene-008").first()
        if classroom_project and can_view_scene(request.user, classroom_project):
            classroom_return = reverse("xr:scene_player", args=[classroom_project.slug])
    if classroom:
        from django.utils.text import slugify

        course_slug = scene.definition.get("environment", {}).get("course_slug", "")
        if isinstance(course_slug, str) and course_slug == slugify(course_slug):
            classroom_course = course_slug
    media_ids = {row.get("resource_id") for row in scene.definition.get("hotspots", [])
                 if isinstance(row, dict) and type(row.get("resource_id")) is int}
    media = {
        pk: {"url": reverse("courses:resource_preview", args=[pk]), "title": resource.title,
             "mime": resource.content_type, "kind": resource.resource_kind,
             "slides": reverse("xr:media_slides", args=[scene.slug, pk])
             if Path(resource.original_filename).suffix.lower() == ".pptx" else ""}
        for pk, resource in scene_media_resources(request.user, media_ids).items()
    } if media_ids and not offline else {}
    task = None if offline else MOTION_BY_ID.get(request.GET.get("task"))
    if task and GALLERY_SLUGS[task.scene] != scene.slug:
        task = None
    activity = task or (None if offline else BY_ID.get(request.GET.get("practice")))
    practice_clip = activity.clip if activity and GALLERY_SLUGS[activity.scene] == scene.slug else ""
    asset_payload = [_asset_payload(asset) for asset in assets]
    if offline:
        for asset in asset_payload:
            asset["runtime_url"] = f"static/offline-model-{asset['id']}.glb"
            asset["mobile_url"] = ""
            asset["preview_url"] = ""
    response = render(
        request,
        "xr/scene_player.html",
        {
            "scene": scene,
            "assets_payload": asset_payload,
            "scene_definition": scene.definition,
            "media_payload": media,
            "media_completion_url": (reverse("xr:completed_scene_practices", args=[scene.slug])
                                     if media and request.user.role == "student" and any(
                                         row.get("media_event") == "complete"
                                         for row in scene.definition.get("hotspots", [])) else ""),
            "practice_clip": practice_clip,
            "practice_task": bool(task),
            "offline_scene": offline,
            "scene_ai_manager": not offline and can_manage_scene(request.user, scene),
            "scene_ai_role": scene.base_asset.source_scene_id in ROLE_SCENES,
            "offline_expires": offline_expires,
            "offline_practices": offline_practices,
            "browser_offline_scope": (f"{request.user.pk}:{scene.pk}" if not offline and not activity
                                      and request.user.role == "student" and slug in GALLERY_SLUGS.values() else ""),
            "is_classroom": classroom,
            "is_court": court,
            "party_history": party_history,
            "classroom_course": classroom_course,
            "classroom_return": classroom_return,
            "classroom_lessons": classroom_lessons(scene) if classroom or court else None,
            "classroom_missions": [
                {"title": project.title, "url": reverse("xr:scene_player",args=[project.slug])}
                for project in SceneProject.objects.select_related("base_asset").filter(
                    Q(slug__startswith="demo-se-scene-") | Q(slug="demo-party-history-hall"),
                    base_asset__source_scene_id__in=[
                        f"SE-SCENE-{number:03d}" for number in (1,2,3,4,5,6,7,9,10)
                    ],
                ).order_by("base_asset__source_scene_id")
                if can_view_scene(request.user,project)
            ] if classroom and not offline else [],

            "can_create_room": not offline and (request.user.is_superuser
            or request.user.role in {User.Role.ADMIN, User.Role.TEACHER}),
        },
    )
    if task:
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


@require_GET
@login_required
def media_slides(request, slug, resource_id):
    from apps.courses.presentation_documents import MAX_UPLOAD, parse_slides
    scene = _viewable_scene(request.user, slug)
    if not any(row.get("resource_id") == resource_id for row in scene.definition.get("hotspots", [])):
        raise Http404
    resource = scene_media_resources(request.user, {resource_id}).get(resource_id)
    if not resource or Path(resource.original_filename).suffix.lower() != ".pptx":
        raise Http404
    try:
        with resource.file.open("rb") as source:
            data = source.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            return JsonResponse({"text": "课件超过在线预览上限。"}, status=422)
        pages = []
        remaining = 6 * 1024 * 1024
        for page in parse_slides(data):
            image = page["image"]
            preview = ""
            if image and len(image) <= remaining:
                remaining -= len(image)
                preview = "data:image/png;base64," + base64.b64encode(image).decode("ascii")
            pages.append({"title": page["title"], "text": page["text"], "image": preview})
    except (OSError, KeyError, ValueError, ValidationError):
        return JsonResponse({"text": "课件无法预览，请检查 PPTX 原件。"}, status=422)
    response = JsonResponse({"pages": pages}, json_dumps_params={"ensure_ascii": False})
    response["Cache-Control"] = "private, no-store"
    return response


@require_GET
@login_required
def completed_scene_practices(request, slug):
    scene = _viewable_scene(request.user, slug)
    expected = {row.get("media_practice") for row in scene.definition.get("hotspots", [])
                if row.get("media_event") == "complete"}
    completed = list(ScenePracticeAttempt.objects.filter(
        student=request.user, activity_id__in=expected, passed_at__isnull=False,
    ).values_list("activity_id", flat=True))
    response = JsonResponse({"completed": completed})
    response["Cache-Control"] = "private, no-store"
    return response


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
@require_GET
def party_history_board(request, slug, number):
    scene = _viewable_scene(request.user, slug)
    scene_id = scene.base_asset.source_scene_id
    if scene_id not in GALLERY_SCENES - {"SE-SCENE-008"} or not 1 <= number <= 24:
        raise Http404
    source = settings.BASE_DIR / "delivery/3d/final" / scene_id / "textures" / f"board_{number:02d}.png"
    if not source.is_file():
        raise Http404
    return FileResponse(source.open("rb"), content_type="image/png")


@role_required(User.Role.STUDENT)
@require_POST
def scene_heartbeat(request, slug):
    scene = _viewable_scene(request.user, slug)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "message": "请求格式无效。"}, status=400)
    try:
        session_key = payload["session_key"]
        visit = _run_with_sqlite_retry(
            lambda: record_visit_heartbeat(
                scene=scene,
                student=request.user,
                session_key=session_key,
                position=payload.get("position", {}),
                hotspot=payload.get("hotspot", ""),
            )
        )
    except OperationalError:
        response = JsonResponse(
            {"ok": False, "message": "学习记录暂时繁忙，请稍后重试。"},
            status=503,
        )
        response["Retry-After"] = "1"
        return response
    except (KeyError, ValueError, ValidationError, PermissionDenied) as error:
        message = (
            error.messages[0]
            if hasattr(error, "messages")
            else "学习会话无效或已过期。"
        )
        return JsonResponse({"ok": False, "message": message}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "active_seconds": visit.active_seconds,
            "server_time": visit.last_heartbeat_at.isoformat(),
        }
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER)
@require_POST
def room_create(request, slug):
    scene = _manageable_scene(request.user, slug)
    room = create_scene_room(scene=scene, host=request.user)
    return JsonResponse({"ok": True, "code": room.code})


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
@require_POST
def room_join(request, code):
    room = SceneRoom.objects.select_related("scene").filter(code=code).first()
    if room is None:
        return JsonResponse(
            {"ok": False, "message": "找不到教学房间。请确认师生打开同一个访问地址，并核对房间编号。"},
            status=404,
        )
    if not can_view_scene(request.user, room.scene):
        return JsonResponse({"ok": False, "message": "当前账号无权加入该房间。"}, status=403)
    if request.content_type == "application/json" and request.body:
        try:
            payload = json.loads(request.body)
            if not isinstance(payload, dict):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"ok": False, "message": "请求格式无效。"}, status=400)
        if "scene_slug" in payload and payload["scene_slug"] != room.scene.slug:
            return JsonResponse(
                {"ok": False, "message": "请打开教师分享的场馆链接，再加入该房间。"}, status=409,
            )
    try:
        presence = _run_with_sqlite_retry(
            lambda: join_scene_room(room=room, user=request.user)
        )
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=409)
    except OperationalError:
        response = JsonResponse(
            {"ok": False, "message": "房间暂时繁忙，请稍后重试。"},
            status=503,
        )
        response["Retry-After"] = "1"
        return response
    return JsonResponse(
        {
            "ok": True,
            "room": room.code,
            "session_key": str(presence.session_key),
            "scene_slug": room.scene.slug,
        }
    )


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
@require_POST
def room_sync(request, code):
    room = get_object_or_404(SceneRoom, code=code)
    if not can_view_scene(request.user, room.scene):
        raise PermissionDenied("当前账号无权访问该房间。")
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "message": "请求格式无效。"}, status=400)
    def synchronize():
        presence = room.presences.filter(user=request.user).first()
        if not presence:
            presence = join_scene_room(room=room, user=request.user)
        update_room_presence(
            room=room,
            presence=presence,
            position=payload.get("position", {}),
            heading=payload.get("heading", 0),
            actor_motion=payload.get("actor_motion"),
        )
        return [
            {
                "member_id": str(item.pk),
                "is_self": item.user_id == request.user.pk,
                "name": item.display_name,
                "position": item.position,
                "heading": item.heading,
                "actor_motion": item.position.get("actor_motion", "idle"),
                "seat_id": item.seat_id,
            }
            for item in room_members(room=room)
        ]

    try:
        members = _run_with_sqlite_retry(synchronize)
    except OperationalError:
        response = JsonResponse(
            {"ok": False, "message": "房间状态暂时繁忙，请稍后重试。"},
            status=503,
        )
        response["Retry-After"] = "1"
        return response
    messages = [
        room_message_payload(message)
        for message in room.messages.select_related("sender")[:50][::-1]
    ]
    return JsonResponse({
        "ok": True, "animation": room.state.get("animation"), "members": members, "messages": messages,
        "classroom": classroom_state(room), "is_host": room.host_id == request.user.pk,
    })


@role_required(User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
@require_POST
def room_classroom(request, code):
    room = get_object_or_404(SceneRoom, code=code)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "message": "请求格式无效。"}, status=400)
    try:
        result = _run_with_sqlite_retry(lambda: classroom_action(room_id=room.pk, actor=request.user, data=data))
    except PermissionDenied as error:
        return JsonResponse({"ok": False, "message": str(error)}, status=403)
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=409)
    except (IntegrityError, OperationalError):
        return JsonResponse({"ok": False, "message": "房间状态暂时繁忙，请稍后重试。"}, status=503)
    return JsonResponse({"ok": True, **result})
