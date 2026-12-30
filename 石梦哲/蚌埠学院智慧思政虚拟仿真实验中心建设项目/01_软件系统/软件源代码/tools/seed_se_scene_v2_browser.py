"""Register real V2 candidate assets in an isolated browser database."""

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


SOURCE = PROJECT_ROOT / "delivery" / "3d" / "SE-SCENE-001-V2-candidate-09"
ASSETS = {
    "full": (
        "demo-se-scene-001-v2-full",
        "【演示】党史教育展馆 V2 完整场景",
        "fbx/SE-SCENE-001-V2-Full.fbx",
        "glb/SE-SCENE-001-V2-Full.glb",
    ),
    "floor": (
        "demo-se-scene-001-v2-floor",
        "【演示】V2 建筑地面",
        "fbx/SE-SCENE-001-V2-floor.fbx",
        "glb/SE-SCENE-001-V2-floor.glb",
    ),
    "walls": (
        "demo-se-scene-001-v2-walls",
        "【演示】V2 建筑墙体",
        "fbx/SE-SCENE-001-V2-walls.fbx",
        "glb/SE-SCENE-001-V2-walls.glb",
    ),
    "open-book": (
        "demo-se-scene-001-v2-open-book",
        "【演示】V2 序厅曲面书页装置",
        "fbx/SE-SCENE-001-V2-open-book.fbx",
        "glb/SE-SCENE-001-V2-open-book.glb",
    ),
    "history-zone": (
        "demo-se-scene-001-v2-history-zone",
        "【演示】V2 历史发展展区组合",
        "fbx/SE-SCENE-001-V2-zone-history.fbx",
        "glb/SE-SCENE-001-V2-zone-history.glb",
    ),
}


def require_isolated_database():
    if os.getenv("SMARTEDU_BROWSER_DEMO") != "1":
        raise SystemExit("Set SMARTEDU_BROWSER_DEMO=1 for an isolated database.")
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Database filename must contain 'browser'.")
    if not SOURCE.is_dir():
        raise SystemExit(f"Missing V2 candidate: {SOURCE}")


def copy_file(field, path, name):
    if field:
        return
    with path.open("rb") as source:
        field.save(name, File(source), save=False)


def main():
    require_isolated_database()
    admin = User.objects.get(username="浏览器管理员")
    result = {}
    preview = SOURCE / "viewport-previews" / "01-CAM_Entrance.png"
    for key, (slug, name, fbx_rel, glb_rel) in ASSETS.items():
        asset, _ = SceneAsset.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "category": SceneAsset.Category.ARCHITECTURE,
                "description": "隔离浏览器验收用 V2 实际 FBX/GLB 资产。",
                "source_scene_id": "SE-SCENE-001-V2-candidate-07",
                "version": 2,
                "license": "项目原创候选资产，正式艺术许可与字体授权待核验",
                "created_by": admin,
                "is_active": True,
            },
        )
        copy_file(asset.source_fbx, SOURCE / fbx_rel, Path(fbx_rel).name)
        copy_file(asset.runtime_glb, SOURCE / glb_rel, Path(glb_rel).name)
        copy_file(asset.preview_image, preview, "SE-SCENE-001-V2-Entrance.png")
        asset.save()
        result[key] = asset.pk

    destination = PROJECT_ROOT / "collaboration" / "feedback" / "SE-SCENE-001-V2-browser-assets.json"
    destination.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
