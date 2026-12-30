import hashlib
import math
import secrets
import time
import uuid
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from .models import (
    SceneAsset,
    SceneAuditLog,
    SceneProject,
    SceneRevision,
    SceneRoom,
    SceneRoomMessage,
    SceneRoomPresence,
    SceneVisit,
)
from .permissions import can_manage_assets, can_manage_scene, can_view_scene
from .media import scene_media_resources
from .validation import validate_scene_definition


def protects_gallery(scene):
    source = scene.base_asset.source_scene_id
    if source == "SE-SCENE-001":
        return scene.slug == "demo-party-history-hall"
    return source in {f"SE-SCENE-{number:03d}" for number in range(2, 11)} and scene.slug == f"demo-{source.lower()}"


def record_scene_action(*, actor, scene, action, summary):
    return SceneAuditLog.objects.create(
        actor=actor,
        scene=scene,
        scene_title=scene.title,
        action=action,
        revision=scene.revision,
        summary=summary[:255],
    )


@transaction.atomic
def create_scene_project(form, *, actor):
    if not (actor.role == "teacher" or can_manage_assets(actor)):
        raise PermissionDenied("当前账号无权创建三维场景。")
    scene = form.save(commit=False)
    scene.owner = actor
    scene.definition = {
        "schema": 1,
        "objects": [
            {
                "id": "base-scene",
                "name": scene.base_asset.name,
                "asset_id": scene.base_asset_id,
                "transform": {
                    "position": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                },
                "material_color": "#ffffff",
                "visible": True,
            }
        ],
        "hotspots": [],
        "environment": {},
    }
    scene.save()
    form.save_m2m()
    SceneRevision.objects.create(
        scene=scene,
        revision=scene.revision,
        definition=scene.definition,
        created_by=actor,
    )
    record_scene_action(
        actor=actor,
        scene=scene,
        action=SceneAuditLog.Action.CREATED,
        summary="创建三维场景",
    )
    return scene


class SceneRevisionConflict(ValidationError):
    pass


@transaction.atomic
def save_scene_definition(*, scene, actor, definition, expected_revision=None):
    scene = SceneProject.objects.select_for_update().get(pk=scene.pk)
    if not can_manage_scene(actor, scene):
        raise PermissionDenied("当前账号无权编辑该场景。")
    if protects_gallery(scene):
        raise PermissionDenied("正式展馆为只读。请在自己创建的场景中编辑。")
    if expected_revision is not None and scene.revision != expected_revision:
        raise SceneRevisionConflict("场景已被其他用户更新，请重新加载后编辑。")
    allowed_assets = {
        asset.pk: asset
        for asset in SceneAsset.objects.filter(is_active=True)
    }
    hotspots = definition.get("hotspots") if isinstance(definition, dict) else None
    resource_ids = {
        item["resource_id"]
        for item in hotspots
        if isinstance(item, dict) and type(item.get("resource_id")) is int
    } if isinstance(hotspots, list) else set()
    normalized = validate_scene_definition(
        definition,
        allowed_assets=allowed_assets,
        allowed_resources=scene_media_resources(actor, resource_ids) if resource_ids else None,
    )
    scene.definition = normalized
    scene.revision += 1
    scene.save(update_fields=["definition", "revision", "updated_at"])
    SceneRevision.objects.create(
        scene=scene,
        revision=scene.revision,
        definition=normalized,
        created_by=actor,
    )
    record_scene_action(
        actor=actor,
        scene=scene,
        action=SceneAuditLog.Action.SAVED,
        summary=(
            f"保存 {len(normalized['objects'])} 个对象、"
            f"{len(normalized['hotspots'])} 个热点"
        ),
    )
    return scene


@transaction.atomic
def restore_scene_revision(*, scene, actor, revision):
    if not can_manage_scene(actor, scene):
        raise PermissionDenied("当前账号无权恢复该场景版本。")
    snapshot = SceneRevision.objects.get(scene=scene, revision=revision)
    scene = save_scene_definition(
        scene=scene,
        actor=actor,
        definition=snapshot.definition,
    )
    return scene


@transaction.atomic
def publish_scene(*, scene, actor):
    if not can_manage_assets(actor):
        raise PermissionDenied("只有管理员可以发布三维场景。")
    scene = SceneProject.objects.select_for_update().get(pk=scene.pk)
    scene.status = SceneProject.Status.PUBLISHED
    scene.published_at = timezone.now()
    scene.save(update_fields=["status", "published_at", "updated_at"])
    record_scene_action(
        actor=actor,
        scene=scene,
        action=SceneAuditLog.Action.PUBLISHED,
        summary="发布三维教学场景",
    )
    from django.urls import reverse

    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_class_students

    notify_class_students(
        scene.classes.filter(is_active=True),
        kind=ClientNotification.Kind.COURSE,
        title=f"新的三维教学场景：{scene.title}",
        body=scene.description or "教师已发布新的三维教学空间。",
        action_url=reverse("xr:student_scene_list"),
    )
    return scene


def asset_download_metadata(asset, field_name):
    field = getattr(asset, field_name)
    if not field:
        raise ValidationError("素材文件不存在。")
    size = getattr(field, "size", 0)
    checksum = ""
    if size and size <= 150 * 1024 * 1024:
        digest = hashlib.sha256()
        with field.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        checksum = digest.hexdigest()
    return {
        "size": size,
        "checksum_sha256": checksum,
        "filename": field.name.rsplit("/", 1)[-1],
    }


@transaction.atomic
def record_visit_heartbeat(
    *,
    scene,
    student,
    session_key,
    position,
    hotspot="",
    now=None,
):
    if not can_view_scene(student, scene):
        raise PermissionDenied("当前账号无权访问该三维场景。")
    now = now or timezone.now()
    try:
        visit = SceneVisit.objects.select_for_update().get(
            scene=scene,
            student=student,
            session_key=session_key,
        )
    except SceneVisit.DoesNotExist:
        visit = SceneVisit(
            scene=scene,
            student=student,
            session_key=session_key,
            last_heartbeat_at=now,
        )
    elapsed = max(0, int((now - visit.last_heartbeat_at).total_seconds()))
    if 3 <= elapsed <= 90:
        visit.active_seconds += elapsed
    visit.last_heartbeat_at = now
    visit.last_position = position if isinstance(position, dict) else {}
    visit.last_hotspot = str(hotspot or "")[:120]
    visit.save()
    return visit


def run_with_sqlite_retry(callback, *, attempts=5):
    last_error = None
    for attempt in range(attempts):
        try:
            return callback()
        except OperationalError as error:
            if "locked" not in str(error).lower():
                raise
            last_error = error
            time.sleep(0.15 * (2**attempt))
    raise last_error


def create_scene_room(*, scene, host):
    if not can_manage_scene(host, scene):
        raise PermissionDenied("当前账号无权创建多人教学房间。")
    for _ in range(12):
        code = secrets.token_hex(3).upper()
        try:
            return SceneRoom.objects.create(code=code, scene=scene, host=host)
        except IntegrityError:
            continue
    raise ValidationError("暂时无法生成房间编号，请稍后重试。")


@transaction.atomic
def join_scene_room(*, room, user):
    if room.status != SceneRoom.Status.ACTIVE:
        raise ValidationError("该教学房间已关闭。")
    if not can_view_scene(user, room.scene):
        raise PermissionDenied("当前账号无权加入该房间。")
    presence, created = SceneRoomPresence.objects.get_or_create(
        room=room,
        user=user,
        defaults={
            "display_name": user.display_name or user.username,
        },
    )
    if created:
        presence.session_key = uuid.uuid4()
        presence.save(update_fields=["session_key"])
    presence.last_seen_at = timezone.now()
    presence.save(update_fields=["last_seen_at"])
    return presence


ROOM_ACTOR_MOTIONS = {"idle", "walk", "run", "jump", "wave", "like", "dance"}


def update_room_presence(*, room, presence, position, heading, actor_motion=None):
    if room.status != SceneRoom.Status.ACTIVE:
        raise ValidationError("该教学房间已关闭。")
    presence = SceneRoomPresence.objects.select_for_update().get(
        pk=presence.pk,
        room=room,
    )
    presence.position = position if isinstance(position, dict) else {}
    presence.position.pop("actor_motion", None)
    if isinstance(actor_motion, str) and actor_motion in ROOM_ACTOR_MOTIONS:
        presence.position["actor_motion"] = actor_motion
    presence.heading = float(heading or 0)
    presence.last_seen_at = timezone.now()
    presence.save(update_fields=["position", "heading", "last_seen_at"])
    return presence


def room_members(*, room, within_seconds=45):
    threshold = timezone.now() - timedelta(seconds=within_seconds)
    return room.presences.filter(last_seen_at__gte=threshold).order_by("joined_at")


def room_message_payload(message):
    return {
        "id": message.pk,
        "kind": message.kind,
        "kind_label": message.get_kind_display(),
        "content": message.content,
        "sender_id": message.sender_id,
        "sender_name": (
            message.sender.display_name
            or message.sender.get_full_name()
            or message.sender.username
            if message.sender
            else "系统"
        ),
        "created_at": message.created_at.isoformat(),
    }


@transaction.atomic
def post_room_message(*, room, sender, text, kind=SceneRoomMessage.Kind.CHAT):
    """Persist a server-validated, length-limited room chat message."""
    if room.status != SceneRoom.Status.ACTIVE:
        raise ValidationError("该教学房间已关闭。")
    if not can_view_scene(sender, room.scene):
        raise PermissionDenied("当前账号无权向该房间发送消息。")
    content = str(text or "").strip()
    if not 1 <= len(content) <= 500:
        raise ValidationError("消息长度必须在 1 到 500 字之间。")
    from django.conf import settings

    blocked_terms = getattr(settings, "ROOM_CHAT_BLOCKED_TERMS", ())
    if any(term and term in content for term in blocked_terms):
        raise ValidationError("消息包含不适当内容，未发送。")
    return SceneRoomMessage.objects.create(
        room=room,
        sender=sender,
        kind=kind,
        content=content,
    )


@transaction.atomic
def update_room_animation(*, room_id, actor, data):
    room = SceneRoom.objects.select_for_update().select_related("scene").get(pk=room_id)
    if room.status != SceneRoom.Status.ACTIVE or room.host_id != actor.pk or not can_manage_scene(actor, room.scene):
        raise PermissionDenied("只有本房间主持教师可以同步教学动画。")

    status = data.get("status")
    object_id = data.get("object_id")
    clip_id = data.get("clip_id")
    if status not in ("playing", "paused", "stopped") or not isinstance(object_id, str) or not isinstance(clip_id, str):
        raise ValidationError("动画状态无效。")
    item = next((item for item in room.scene.definition.get("objects", [])
                 if item["id"] == object_id and item.get("visible", True)), None)
    asset = SceneAsset.objects.filter(pk=item["asset_id"], is_active=True).first() if item else None
    clip = next((clip for clip in asset.animation_clips
                 if clip.get("id") == clip_id and clip.get("shared") is True), None) if asset else None
    if not clip:
        raise ValidationError("该场景中的动画未开放多人同步。")

    try:
        elapsed = float(data.get("time", 0))
        speed = float(data.get("speed", 1))
        duration = float(clip["duration_seconds"])
    except (ValueError, TypeError, KeyError):
        raise ValidationError("动画时间无效。") from None
    if speed not in (.5, 1., 1.5, 2.) or not math.isfinite(elapsed) or not 0 <= elapsed <= duration + .01:
        raise ValidationError("动画时间或速度无效。")
    room.version += 1
    state = {
        "version": room.version, "object_id": object_id, "clip_id": clip_id,
        "status": status, "time": min(elapsed, duration) if status != "stopped" else 0,
        "speed": speed, "loop": data.get("loop", False) is True,
        "updated_at": timezone.now().timestamp(),
    }
    room.state = {**room.state, "animation": state}
    room.save(update_fields=["state", "version", "updated_at"])
    return state
