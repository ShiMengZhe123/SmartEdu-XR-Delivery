import re
from pathlib import Path

from django.core.exceptions import ValidationError

from .practice_catalog import BY_ID
from .practice_sources import SOURCE_TASKS
from .practice_tasks import TASKS

RULE_PRACTICES = set(BY_ID) | {item.id for item in (*TASKS, *SOURCE_TASKS)}
MAX_GUIDE_STOPS = 24


MAX_FBX_SIZE = 250 * 1024 * 1024
MAX_GLB_SIZE = 150 * 1024 * 1024
MAX_PREVIEW_SIZE = 5 * 1024 * 1024
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _head(uploaded_file, size=32):
    uploaded_file.seek(0)
    data = uploaded_file.read(size)
    uploaded_file.seek(0)
    return data


def validate_fbx(uploaded_file) -> None:
    if Path(uploaded_file.name).suffix.lower() != ".fbx":
        raise ValidationError("源资产必须为 FBX 文件。")
    if uploaded_file.size <= 0 or uploaded_file.size > MAX_FBX_SIZE:
        raise ValidationError("FBX 文件大小无效或超过 250 MB。")
    head = _head(uploaded_file, 64)
    if not (
        head.startswith(b"Kaydara FBX Binary")
        or head.lstrip().startswith(b"; FBX")
    ):
        raise ValidationError("FBX 文件头无效。")


def validate_glb(uploaded_file) -> None:
    if Path(uploaded_file.name).suffix.lower() != ".glb":
        raise ValidationError("运行资产必须为 GLB 文件。")
    if uploaded_file.size <= 0 or uploaded_file.size > MAX_GLB_SIZE:
        raise ValidationError("GLB 文件大小无效或超过 150 MB。")
    if not _head(uploaded_file, 12).startswith(b"glTF"):
        raise ValidationError("GLB 文件头无效。")


def validate_preview(uploaded_file) -> None:
    if not uploaded_file:
        return
    if Path(uploaded_file.name).suffix.lower() not in {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
    }:
        raise ValidationError("预览图仅支持 PNG、JPEG 或 WebP。")
    if uploaded_file.size > MAX_PREVIEW_SIZE:
        raise ValidationError("预览图不能超过 5 MB。")


def _finite_number(value, message):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(message) from None
    if not (-100000 <= number <= 100000):
        raise ValidationError(message)
    return round(number, 4)


def _normalize_collision_proxies(proxies) -> list[dict]:
    if proxies in (None, ""):
        return []
    if not isinstance(proxies, list) or len(proxies) > 100:
        raise ValidationError("碰撞代理必须是数组且不能超过 100 个。")
    normalized = []
    for proxy in proxies:
        if not isinstance(proxy, dict):
            raise ValidationError("碰撞代理格式无效。")
        size = proxy.get("size", [])
        position = proxy.get("position", [])
        if not (
            isinstance(size, list)
            and len(size) == 3
            and isinstance(position, list)
            and len(position) == 3
        ):
            raise ValidationError("碰撞代理尺寸和位置必须是三维数组。")
        normalized_size = [_finite_number(value, "碰撞代理尺寸无效。") for value in size]
        if any(value <= 0 or value > 1000 for value in normalized_size):
            raise ValidationError("碰撞代理尺寸必须大于 0 且不超过 1000。")
        normalized.append(
            {
                "name": str(proxy.get("name", "COL_Unknown"))[:120],
                "size": normalized_size,
                "position": [
                    _finite_number(value, "碰撞代理位置无效。")
                    for value in position
                ],
            }
        )
    return normalized


def validate_scene_definition(definition, *, allowed_assets: dict, allowed_resources=None) -> dict:
    if not isinstance(definition, dict):
        raise ValidationError("场景定义必须是 JSON 对象。")
    objects = definition.get("objects", [])
    hotspots = definition.get("hotspots", [])
    if not isinstance(objects, list) or len(objects) > 300:
        raise ValidationError("场景对象必须是数组且不能超过 300 个。")
    if not isinstance(hotspots, list) or len(hotspots) > 300:
        raise ValidationError("热点必须是数组且不能超过 300 个。")
    normalized_objects = []
    object_ids = set()
    clip_ids_by_object = {}
    for item in objects:
        if not isinstance(item, dict):
            raise ValidationError("场景对象格式无效。")
        object_id = str(item.get("id", ""))
        if not SAFE_ID.match(object_id) or object_id in object_ids:
            raise ValidationError("场景对象 ID 无效或重复。")
        object_ids.add(object_id)
        asset_id = int(item.get("asset_id", 0))
        asset = allowed_assets.get(asset_id)
        if asset is None:
            raise ValidationError("场景引用了无权使用的素材。")
        clip_ids_by_object[object_id] = {
            clip["id"] for clip in asset.animation_clips
            if isinstance(clip, dict) and isinstance(clip.get("id"), str)
        }
        transform = item.get("transform") or {}
        if not isinstance(transform, dict):
            raise ValidationError("对象变换格式无效。")
        position = transform.get("position", [0, 0, 0])
        rotation = transform.get("rotation", [0, 0, 0])
        scale = transform.get("scale", [1, 1, 1])
        if not all(isinstance(values, list) and len(values) == 3 for values in (position, rotation, scale)):
            raise ValidationError("对象位置、旋转和缩放必须是三维数组。")
        normalized_scale = [_finite_number(value, "对象缩放无效。") for value in scale]
        if any(value < 0.01 or value > 100 for value in normalized_scale):
            raise ValidationError("对象缩放必须在 0.01 到 100 之间。")
        color = str(item.get("material_color", "#ffffff"))
        if not HEX_COLOR.match(color):
            raise ValidationError("对象材质颜色必须是六位十六进制颜色。")
        normalized_objects.append(
            {
                "id": object_id,
                "name": str(item.get("name", "未命名对象"))[:120],
                "asset_id": asset_id,
                "transform": {
                    "position": [_finite_number(value, "对象位置无效。") for value in position],
                    "rotation": [_finite_number(value, "对象旋转无效。") for value in rotation],
                    "scale": normalized_scale,
                },
                "material_color": color.lower(),
                "visible": bool(item.get("visible", True)),
                "collision_proxies": _normalize_collision_proxies(
                    item.get("collision_proxies", asset.collision_proxies)
                ),
            }
        )
    selected_assets = [
        allowed_assets[item["asset_id"]]
        for item in normalized_objects
    ]
    selected_slugs = {asset.slug for asset in selected_assets}
    for asset in selected_assets:
        conflicts = set(asset.conflict_slugs or []) & selected_slugs
        if conflicts:
            raise ValidationError(f"素材“{asset.name}”不能与以下素材同时使用：{'、'.join(sorted(conflicts))}。")
        if asset.composition_mode == asset.CompositionMode.FULL:
            related = [
                other
                for other in selected_assets
                if other.pk != asset.pk
                and other.source_scene_id
                and other.source_scene_id == asset.source_scene_id
            ]
            if related:
                raise ValidationError("完整场景不能与同场景的拆分资产重复叠加。")
        if (
            asset.composition_mode != asset.CompositionMode.COMPONENT
            and selected_assets.count(asset) > 1
        ):
            raise ValidationError("组合资产或完整场景不能重复添加。")
    normalized_hotspots = []
    hotspot_ids = set()
    for item in hotspots:
        if not isinstance(item, dict):
            raise ValidationError("热点格式无效。")
        hotspot_id = str(item.get("id", ""))
        if not SAFE_ID.match(hotspot_id) or hotspot_id in hotspot_ids:
            raise ValidationError("热点 ID 无效或重复。")
        hotspot_ids.add(hotspot_id)
        position = item.get("position", [0, 0, 0])
        if not isinstance(position, list) or len(position) != 3:
            raise ValidationError("热点位置必须是三维数组。")
        normalized_hotspots.append(
            {
                "id": hotspot_id,
                "label": str(item.get("label", "未命名热点"))[:120],
                "position": [_finite_number(value, "热点位置无效。") for value in position],
                "content": str(item.get("content", ""))[:2000],
                "target_url": str(item.get("target_url", ""))[:500],
                "owner_object_id": str(item.get("owner_object_id", ""))[:64],
            }
        )
        if (
            normalized_hotspots[-1]["owner_object_id"]
            and normalized_hotspots[-1]["owner_object_id"] not in object_ids
        ):
            raise ValidationError("热点关联的场景对象不存在。")
        resource_id = item.get("resource_id")
        if resource_id is not None:
            if type(resource_id) is not int or resource_id not in (allowed_resources or {}):
                raise ValidationError("请绑定当前账号有权预览的课程资料。")
            normalized_hotspots[-1]["resource_id"] = resource_id
            media_event = item.get("media_event", "click")
            if media_event not in ("click", "near", "enter", "leave", "start", "complete"):
                raise ValidationError("课程资料触发条件无效。")
            if media_event != "click":
                radius = _finite_number(item.get("media_radius", 3), "触发距离无效。")
                if not 1 <= radius <= 12:
                    raise ValidationError("触发距离须为 1 至 12 米。")
                normalized_hotspots[-1].update(media_event=media_event, media_radius=radius)
            if media_event == "complete":
                practice = item.get("media_practice")
                if not isinstance(practice, str) or practice not in RULE_PRACTICES:
                    raise ValidationError("请选择有效的完成练习。")
                normalized_hotspots[-1]["media_practice"] = practice
        animation_id = item.get("animation_id", "")
        if animation_id:
            owner = normalized_hotspots[-1]["owner_object_id"]
            if not isinstance(animation_id, str) or animation_id not in clip_ids_by_object.get(owner, set()):
                raise ValidationError("热点动画必须来自关联对象的素材。")
            trigger = item.get("animation_trigger", "select")
            if trigger not in ("select", "play"):
                raise ValidationError("热点动画触发方式无效。")
            normalized_hotspots[-1].update(
                animation_id=animation_id,
                animation_trigger=trigger,
                animation_note=str(item.get("animation_note", ""))[:500],
            )
        sequence = item.get("media_sequence")
        if resource_id is not None and sequence is not None:
            allowed = ("media", "intro", "animation", "panorama")
            if (not isinstance(sequence, list) or not 1 <= len(sequence) <= 4
                    or any(value not in allowed for value in sequence)
                    or len(set(sequence)) != len(sequence)):
                raise ValidationError("选择有效且不重复的行为顺序。")
            if "animation" in sequence and not animation_id:
                raise ValidationError("请先绑定动作序列使用的动画。")
            if "panorama" in sequence and getattr(allowed_resources[resource_id], "resource_kind", "") != "panorama":
                raise ValidationError("全景跳转须绑定全景图片。")
            normalized_hotspots[-1]["media_sequence"] = sequence
    route = definition.get("guide_route", [])
    if not isinstance(route, list) or len(route) > MAX_GUIDE_STOPS:
        raise ValidationError("讲解路线最多包括 24 个点位。")
    guides = {
        item["id"] for item in normalized_objects
        if allowed_assets[item["asset_id"]].slug == "smartedu-classroom-guide" and item["visible"]
    }
    guide_stops = {
        item["id"] for item in normalized_hotspots
        if item["owner_object_id"] in guides
        and item.get("animation_id") == "guide-talk"
        and 1 <= len(item["content"].strip()) <= 1200
    }
    if any(not isinstance(key, str) or key not in guide_stops for key in route) or len(set(route)) != len(route):
        raise ValidationError("讲解路线须使用不同的可见数字人讲解点，每段讲稿为 1 至 1200 字。")
    leader = definition.get("guide_leader", "")
    if not isinstance(leader, str) or (leader and (leader not in guides or not route)):
        raise ValidationError("请选择场景中可见的原创数字人作为带路讲解员。")
    return {
        "schema": 1,
        "objects": normalized_objects,
        "hotspots": normalized_hotspots,
        "guide_route": route,
        "guide_leader": leader,
        "environment": definition.get("environment", {})
        if isinstance(definition.get("environment", {}), dict)
        else {},
    }
