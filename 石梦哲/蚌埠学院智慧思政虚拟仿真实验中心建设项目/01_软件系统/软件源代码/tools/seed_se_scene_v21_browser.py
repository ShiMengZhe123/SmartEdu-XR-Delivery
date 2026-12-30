"""Register real V2.1 candidate assets in an isolated browser database."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.files import File  # noqa: E402

from apps.accounts.models import User  # noqa: E402
from apps.xr.models import SceneAsset  # noqa: E402


SOURCE = PROJECT_ROOT / "delivery" / "3d" / "SE-SCENE-001-V21-candidate-01"
SOURCE_ID = "SE-SCENE-001-V21-candidate-01"
ASSET_SPECS = {
    "full": ("demo-v21-full", "【演示】党史教育展馆 V2.1 完整场景", "full"),
    "architecture": ("demo-v21-architecture", "【演示】V2.1 建筑组合", "assembly"),
    "floor": ("demo-v21-floor", "【演示】V2.1 建筑地面", "component"),
    "walls": ("demo-v21-walls", "【演示】V2.1 建筑墙体", "component"),
    "ceiling": ("demo-v21-ceiling", "【演示】V2.1 吊顶与灯槽", "component"),
    "foyer-feature": ("demo-v21-foyer-feature", "【演示】V2.1 序厅组合资产", "assembly"),
    "open-book": ("demo-v21-open-book", "【演示】V2.1 曲面书页装置", "component"),
    "zone-history": ("demo-v21-zone-history", "【演示】V2.1 历史发展展区", "assembly"),
    "zone-achievement": ("demo-v21-zone-achievement", "【演示】V2.1 建设成就展区", "assembly"),
    "zone-special": ("demo-v21-zone-special", "【演示】V2.1 专题教育展区", "assembly"),
    "zone-digital": ("demo-v21-zone-digital", "【演示】V2.1 数字互动展区", "assembly"),
    "digital-console": ("demo-v21-digital-console", "【演示】V2.1 数字互动台", "component"),
}


def require_isolated_database():
    if os.getenv("SMARTEDU_BROWSER_DEMO") != "1":
        raise SystemExit("Set SMARTEDU_BROWSER_DEMO=1 for an isolated database.")
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Database filename must contain 'browser'.")
    if not SOURCE.is_dir():
        raise SystemExit(f"Missing V2.1 candidate: {SOURCE}")


def copy_file(field, path, name):
    if field:
        return
    with path.open("rb") as source:
        field.save(name, File(source), save=False)


def selected_collisions(key, collision_proxies):
    if key == "full":
        return collision_proxies
    if key == "architecture":
        wall_markers = (
            "West",
            "East",
            "North",
            "South",
            "Spine",
            "Gallery",
        )
        return [
            proxy
            for proxy in collision_proxies
            if any(marker.lower() in proxy["name"].lower() for marker in wall_markers)
        ]
    prefixes = {
        "foyer-feature": ("FoyerFeature", "OpenBook"),
        "history-zone": ("history",),
        "achievement-zone": ("achievement",),
        "special-zone": ("special",),
        "digital-zone": ("digital",),
        "digital-console": ("DigitalConsole",),
    }
    if key == "zone-history":
        prefixes["zone-history"] = ("history",)
    if key == "zone-achievement":
        prefixes["zone-achievement"] = ("achievement",)
    if key == "zone-special":
        prefixes["zone-special"] = ("special",)
    if key == "zone-digital":
        prefixes["zone-digital"] = ("digital",)
    filters = prefixes.get(key, ())
    return [
        proxy
        for proxy in collision_proxies
        if not filters or any(value.lower() in proxy["name"].lower() for value in filters)
    ]


def selected_hotspots(key, hotspots):
    if key == "full":
        return hotspots
    prefixes = {
        "foyer-feature": ("foyer-",),
        "zone-history": ("history-",),
        "zone-achievement": ("achievement-",),
        "zone-special": ("special-",),
        "zone-digital": ("digital-",),
        "digital-console": ("digital-task",),
    }
    filters = prefixes.get(key, ())
    return [
        hotspot
        for hotspot in hotspots
        if not filters or any(hotspot["id"].startswith(value) for value in filters)
    ]


def main():
    require_isolated_database()
    admin = User.objects.get(username="浏览器管理员")
    manifest = json.loads(
        (SOURCE / "reports" / "asset-manifest.json").read_text(encoding="utf-8")
    )
    exports = {item["key"]: item for item in manifest["exports"]}
    result = {}
    conflict_map = {
        "foyer-feature": ["demo-v21-open-book"],
        "architecture": [
            "demo-v21-floor",
            "demo-v21-walls",
            "demo-v21-ceiling",
        ],
    }
    previews = {
        "full": "01-CAM_Entrance.png",
        "architecture": "02-CAM_InteriorWide.png",
        "foyer-feature": "01-CAM_Entrance.png",
        "zone-history": "03-CAM_KeyExhibit.png",
        "zone-digital": "05-CAM_Digital.png",
    }
    for key, (slug, name, mode) in ASSET_SPECS.items():
        export = exports[{"full": "Full", "architecture": "Architecture"}.get(key, key)]
        asset, _ = SceneAsset.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "category": SceneAsset.Category.ARCHITECTURE,
                "description": "隔离浏览器验收用 V2.1 实际 FBX/GLB 资产。",
                "source_scene_id": SOURCE_ID,
                "origin": export["origin"],
                "composition_mode": mode,
                "conflict_slugs": conflict_map.get(key, []),
                "collision_proxies": selected_collisions(
                    key,
                    manifest.get("collision_proxies", []),
                ),
                "hotspots": selected_hotspots(key, manifest.get("hotspots", [])),
                "version": 21,
                "license": "项目原创候选资产，正式艺术与字体许可待核验",
                "created_by": admin,
                "is_active": True,
            },
        )
        asset.origin = export["origin"]
        asset.composition_mode = mode
        asset.conflict_slugs = conflict_map.get(key, [])
        asset.collision_proxies = selected_collisions(
            key,
            manifest.get("collision_proxies", []),
        )
        asset.hotspots = selected_hotspots(key, manifest.get("hotspots", []))
        copy_file(
            asset.source_fbx,
            SOURCE / export["fbx"],
            Path(export["fbx"]).name,
        )
        copy_file(
            asset.runtime_glb,
            SOURCE / export["glb"],
            Path(export["glb"]).name,
        )
        preview = SOURCE / "viewport-previews" / previews.get(
            key,
            "02-CAM_InteriorWide.png",
        )
        copy_file(asset.preview_image, preview, f"{key}.png")
        asset.save()
        result[key] = asset.pk

    destination = PROJECT_ROOT / "collaboration" / "feedback" / "SE-SCENE-001-V21-browser-assets.json"
    destination.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
