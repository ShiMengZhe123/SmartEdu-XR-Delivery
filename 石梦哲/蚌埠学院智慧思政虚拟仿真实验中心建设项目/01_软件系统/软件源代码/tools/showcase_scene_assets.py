"""Import checked-in curriculum candidates into the isolated demo data."""

import hashlib
import json

from django.core.files import File
from django.db import transaction

from apps.xr.models import SceneAsset, SceneProject, SceneRevision
from apps.xr.validation import validate_scene_definition


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def copy_asset_file(field, source, expected_hash=""):
    if not source.is_file():
        raise FileNotFoundError(source)
    if field and field.storage.exists(field.name):
        if not expected_hash:
            return
        with field.open("rb") as uploaded:
            if hashlib.file_digest(uploaded, "sha256").hexdigest() == expected_hash:
                return
    with source.open("rb") as handle:
        if expected_hash and hashlib.file_digest(handle, "sha256").hexdigest() != expected_hash:
            raise ValueError(f"SHA-256 mismatch: {source}")
        handle.seek(0)
        field.save(source.name, File(handle), save=False)


def asset_mode(key):
    if key == "Full":
        return SceneAsset.CompositionMode.FULL
    if key in {"Central", "Architecture", "Exhibition", "TeachingBoards"}:
        return SceneAsset.CompositionMode.ASSEMBLY
    return SceneAsset.CompositionMode.COMPONENT


def asset_category(key):
    if key in {"Full", "Architecture", "floor", "walls", "ceiling"}:
        return SceneAsset.Category.ARCHITECTURE
    if "Seat" in key or "bench" in key:
        return SceneAsset.Category.FURNITURE
    return SceneAsset.Category.EXHIBITION


@transaction.atomic
def import_showcase_scenes(root, *, admin, teacher, teaching_class, course, now):
    catalog = read(root / "delivery/3d/catalog.json")
    for record in catalog["scenes"]:
        folder = root / record["folder"]
        manifest = read(folder / "reports/asset-manifest.json")
        binding = read(folder / "reports/scene-binding-template.json")
        advanced = record.get("final") or record.get("advanced")
        dynamic_folder = root / advanced["folder"] if advanced else None
        animation = read(dynamic_folder / "reports/animation-manifest.json") if advanced else None
        gallery_filename = {
            **{f"SE-SCENE-{code}": "teaching-wing-gallery.json" for code in ("002", "003", "004", "005", "006", "007")},
            "SE-SCENE-008": "classroom-gallery.json",
            "SE-SCENE-009": "rural-village-gallery.json",
            "SE-SCENE-010": "local-history-gallery.json",
        }.get(record["scene_id"], "party-history-gallery.json")
        gallery_path = dynamic_folder / "reports" / gallery_filename if dynamic_folder else None
        gallery = read(gallery_path) if gallery_path and gallery_path.is_file() else None
        configured_gallery = gallery and gallery.get("scene") in {"002", "003", "004", "005", "006", "007", "008", "009", "010"}
        collision_proxies = gallery["collision_proxies"] if gallery else manifest["collision_proxies"]
        components_path = dynamic_folder / "components/manifest.json" if dynamic_folder else None
        components = {
            row["key"]: row for row in read(components_path)["exports"]
        } if components_path and components_path.is_file() else {}
        exports = manifest["exports"]
        assets = {}
        for exported in exports:
            key = exported["key"]
            slug = (
                "demo-se-scene-001-candidate"
                if record["scene_id"] == "SE-SCENE-001" and key == "Full"
                else f"demo-{record['scene_id']}-{key}".lower().replace("_", "-")
            )
            name = f"{record['title']} · {record['asset_display_names'][key]}"
            asset, _ = SceneAsset.objects.get_or_create(slug=slug, defaults={"name": name})
            asset.name = name
            asset.category = asset_category(key)
            asset.description = "Maya 2025 中文教学候选，供隔离演示。"
            asset.version = 3
            asset.license = "项目原创教学候选资产，待负责人艺术验收。"
            asset.source_scene_id = record["scene_id"]
            asset.composition_mode = asset_mode(key)
            asset.origin = exported["origin"]
            asset.created_by = admin
            asset.is_active = True
            asset.collision_proxies = collision_proxies if key == "Full" else []
            asset.hotspots = [
                {**item, "id": item["id"].lower().replace("_", "-")} for item in manifest["hotspots"]
            ] if key == "Full" else []
            if key == "Full" and animation:
                runtime = animation["runtime_glb"]
                fbx = next(x for x in animation["split_fbx"] if x["file"] == animation["full_fbx"])
                copy_asset_file(asset.source_fbx, dynamic_folder / fbx["file"], fbx["sha256"])
                copy_asset_file(asset.runtime_glb, dynamic_folder / runtime, animation["runtime_sha256"])
                mobile = animation.get("mobile")
                if mobile:
                    copy_asset_file(asset.mobile_glb, dynamic_folder / mobile["file"], mobile["sha256"])
                asset.version = advanced.get("version", 4)
                asset.animation_clips = animation["clips"]
            elif key in components:
                component = components[key]
                if component["origin"] != exported["origin"]:
                    raise ValueError(f"Component origin changed for {record['scene_id']} {key}")
                copy_asset_file(asset.source_fbx, dynamic_folder / component["fbx"], component["sha256"])
                copy_asset_file(asset.runtime_glb, dynamic_folder / component["glb"], component["glb_sha256"])
                asset.version = advanced["version"]
                asset.animation_clips = []
            else:
                copy_asset_file(asset.source_fbx, folder / exported["fbx"], exported["sha256"])
                copy_asset_file(asset.runtime_glb, folder / exported["glb"], exported["glb_sha256"])
                asset.animation_clips = []

            if key == "Full":
                cover = root / (advanced or record)["previews"][0]
                copy_asset_file(asset.preview_image, cover, hashlib.sha256(cover.read_bytes()).hexdigest())
            asset.save()
            assets[key] = asset

        full = assets["Full"]
        hotspots = [
            {**item, "id": item["id"].lower().replace("_", "-"), "owner_object_id": "base-scene"}
            for item in manifest["hotspots"]
        ]
        if configured_gallery:
            code = gallery["scene"]
            prefix = gallery.get("assetPrefix", "lh-")
            boards = {board["id"]: board for board in gallery["boards"]}
            for item in hotspots:
                if boards and item["id"].startswith(f"se-scene-{code}-topic-"):
                    item["position"] = boards.get(int(item["id"].rsplit("-", 1)[-1]), item).get("anchor", item["position"])
            if gallery.get("seats"):
                hotspots.extend({
                    "id": prefix+seat["id"], "label": seat["title"], "content": "选择席位视角，加入当前教学房间后可入座。",
                    "position": seat["position"], "owner_object_id": "base-scene",
                } for seat in gallery["seats"])
            hotspots.extend({
                "id": prefix + exhibit["id"], "label": exhibit["title"], "content": exhibit["description"],
                "position": exhibit["position"], "owner_object_id": "base-scene",
            } for exhibit in gallery["exhibits"] if not exhibit.get("legacy"))
        elif gallery:
            boards = {f"board-{board['id']:02d}": board["anchor"] for board in gallery.get("boards", [])}
            for item in hotspots:
                if item["id"] == "foyer-intro":
                    item["position"] = [-5.35, 1.13, 13.5]
                if item["id"][:8] in boards:
                    item["position"] = boards[item["id"][:8]]
            hotspots.append({
                "id": "ph-entry", "label": "入口自动玻璃门", "content": "可播放门扇开合，观察两侧门扇行程。",
                "position": [0, 2.5, 17.8], "owner_object_id": "base-scene",
            })
            hotspots.append({
                "id": "ph-guide", "label": "本地技术讲解员", "content": "可观看讲解动作，使用地图前往推荐展区。",
                "position": [3.45, 1.65, 16.2], "owner_object_id": "base-scene",
            })
        for clip in full.animation_clips:
            hotspot = next((entry for entry in hotspots if entry["id"] == clip["hotspot_id"]), None)
            if hotspot and "animation_id" not in hotspot:
                hotspot.update(animation_id=clip["id"], animation_trigger="select", animation_note="")
        definition = {
            "schema": 1,
            "objects": [{"id": "base-scene", "name": full.name, "asset_id": full.pk,
                         "transform": binding["transform"], "material_color": "#ffffff", "visible": True}],
            "hotspots": hotspots,
            "environment": {**binding["environment"], "collision_proxies": collision_proxies},
        }
        if configured_gallery:
            keys = ("scene", "title", "galleries", "exhibits", "boards", "links", "entryTrigger",
                    "assetPrefix", "entryMotion", "routeBounds", "seats")
            definition["environment"].update(
                party_history={key: gallery[key] for key in keys if key in gallery},
                camera=gallery["camera"],
            )
        elif gallery:
            definition["environment"].update(
                party_history={key: gallery[key] for key in ("galleries", "exhibits", "boards") if key in gallery},
                camera={"position": [0, 3.85, 25.2], "target": [0, 3.36, 17.9]},
            )
        if record["scene_id"] == "SE-SCENE-008":
            definition["environment"]["course_slug"] = course.slug
        definition = validate_scene_definition(definition, allowed_assets={full.pk: full})
        project, created = SceneProject.objects.get_or_create(
            slug=record["showcase_slug"], defaults={
                "title": f"【演示】{record['title']}", "owner": teacher, "base_asset": full,
                "definition": definition,
            }
        )
        project.title = f"【演示】{record['title']}"
        project.description = "进入场景查看中文展陈、教学热点与多人研习空间。"
        project.base_asset = full
        project.owner = teacher
        project.status = SceneProject.Status.PUBLISHED
        if project.published_at is None:
            project.published_at = now
        if not created and project.definition != definition:
            project.revision += 1
        project.definition = definition
        project.save()
        project.classes.set([teaching_class])
        SceneRevision.objects.get_or_create(
            scene=project, revision=project.revision, defaults={"definition": definition, "created_by": teacher}
        )
