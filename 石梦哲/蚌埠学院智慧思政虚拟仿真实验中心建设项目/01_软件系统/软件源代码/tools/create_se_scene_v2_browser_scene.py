"""Create full and split-edit V2 scenes in an isolated browser database."""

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

from apps.accounts.models import User  # noqa: E402
from apps.courses.models import TeachingClass  # noqa: E402
from apps.xr.models import SceneAsset, SceneProject  # noqa: E402
from apps.xr.services import publish_scene, save_scene_definition  # noqa: E402


def require_isolated_database():
    if os.getenv("SMARTEDU_BROWSER_DEMO") != "1":
        raise SystemExit("Set SMARTEDU_BROWSER_DEMO=1 for an isolated database.")
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Database filename must contain 'browser'.")


def ensure_scene(*, slug, title, definition, owner, scene_class, assets, base_asset):
    scene, _ = SceneProject.objects.get_or_create(
        slug=slug,
        defaults={
            "title": title,
            "description": "隔离浏览器验收场景，使用 Maya 实际导出 V2 资产。",
            "base_asset": base_asset,
            "owner": owner,
            "revision": 0,
            "status": SceneProject.Status.DRAFT,
        },
    )
    scene.base_asset = base_asset
    scene.owner = owner
    scene.save(update_fields=["base_asset", "owner", "updated_at"])
    scene.classes.set([scene_class])
    scene = save_scene_definition(scene=scene, actor=owner, definition=definition)
    return scene


def main():
    require_isolated_database()
    asset_ids = json.loads(
        (
            PROJECT_ROOT
            / "collaboration"
            / "feedback"
            / "SE-SCENE-001-V2-browser-assets.json"
        ).read_text(encoding="utf-8")
    )
    full_definition = json.loads(
        (
            PROJECT_ROOT
            / "collaboration"
            / "feedback"
            / "SE-SCENE-001-V2-full-scene-definition.json"
        ).read_text(encoding="utf-8")
    )
    teacher = User.objects.get(username="浏览器教师")
    admin = User.objects.get(username="浏览器管理员")
    scene_class = TeachingClass.objects.get(code="DEMO-2026-01")
    assets = {
        key: SceneAsset.objects.get(pk=pk)
        for key, pk in asset_ids.items()
    }

    full = ensure_scene(
        slug="demo-se-scene-001-v2-full",
        title="【演示】党史教育展馆 V2",
        definition=full_definition,
        owner=teacher,
        scene_class=scene_class,
        assets=assets,
        base_asset=assets["full"],
    )
    publish_scene(scene=full, actor=admin)

    hotspots = full_definition.get("hotspots", [])
    split_definition = {
        "schema": 1,
        "objects": [
            {
                "id": "v2-floor",
                "name": "V2 建筑地面",
                "asset_id": assets["floor"].pk,
                "transform": {
                    "position": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                },
                "material_color": "#ffffff",
                "visible": True,
            },
            {
                "id": "v2-walls",
                "name": "V2 建筑墙体",
                "asset_id": assets["walls"].pk,
                "transform": {
                    "position": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                },
                "material_color": "#ffffff",
                "visible": True,
            },
            {
                "id": "v2-open-book",
                "name": "V2 曲面书页装置",
                "asset_id": assets["open-book"].pk,
                "transform": {
                    "position": [0, 0, 13.5],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                },
                "material_color": "#ffffff",
                "visible": True,
            },
            {
                "id": "v2-history-zone",
                "name": "V2 历史发展展区",
                "asset_id": assets["history-zone"].pk,
                "transform": {
                    "position": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                },
                "material_color": "#ffffff",
                "visible": True,
            },
        ],
        "hotspots": hotspots,
        "environment": full_definition.get("environment", {}),
    }
    split = ensure_scene(
        slug="demo-se-scene-001-v2-split-edit",
        title="【演示】党史教育展馆 V2 分块编辑",
        definition=split_definition,
        owner=teacher,
        scene_class=scene_class,
        assets=assets,
        base_asset=assets["floor"],
    )
    print(
        json.dumps(
            {
                "full": {"id": full.pk, "slug": full.slug, "revision": full.revision},
                "split": {"id": split.pk, "slug": split.slug, "revision": split.revision},
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
