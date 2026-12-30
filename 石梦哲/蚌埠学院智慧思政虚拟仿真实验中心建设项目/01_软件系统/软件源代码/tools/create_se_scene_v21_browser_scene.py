"""Create full and split-edit V2.1 scenes in an isolated browser database."""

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


def asset_object(object_id, name, asset):
    origin = asset.origin if len(asset.origin) == 3 else [0, 0, 0]
    return {
        "id": object_id,
        "name": name,
        "asset_id": asset.pk,
        "transform": {
            "position": origin,
            "rotation": [0, 0, 0],
            "scale": [1, 1, 1],
        },
        "material_color": "#ffffff",
        "visible": True,
        "collision_proxies": [
            {
                "name": proxy["name"],
                "size": proxy["size"],
                "position": [
                    round(proxy["position"][index] - origin[index], 4)
                    for index in range(3)
                ],
            }
            for proxy in asset.collision_proxies
        ],
    }


def ensure_scene(*, slug, title, definition, owner, scene_class, base_asset):
    scene, _ = SceneProject.objects.get_or_create(
        slug=slug,
        defaults={
            "title": title,
            "description": "隔离浏览器验收场景，使用 Maya 实际导出 V2.1 资产。",
            "base_asset": base_asset,
            "owner": owner,
            "revision": 0,
            "status": SceneProject.Status.DRAFT,
        },
    )
    scene.base_asset = base_asset
    scene.owner = owner
    scene.status = SceneProject.Status.DRAFT
    scene.published_at = None
    scene.save(update_fields=["base_asset", "owner", "status", "published_at", "updated_at"])
    scene.classes.set([scene_class])
    return save_scene_definition(scene=scene, actor=owner, definition=definition)


def main():
    require_isolated_database()
    asset_ids = json.loads(
        (
            PROJECT_ROOT
            / "collaboration"
            / "feedback"
            / "SE-SCENE-001-V21-browser-assets.json"
        ).read_text(encoding="utf-8")
    )
    assets = {key: SceneAsset.objects.get(pk=pk) for key, pk in asset_ids.items()}
    full_definition = json.loads(
        (
            PROJECT_ROOT
            / "collaboration"
            / "feedback"
            / "SE-SCENE-001-V21-scene-definition-final.json"
        ).read_text(encoding="utf-8")
    )
    teacher = User.objects.get(username="浏览器教师")
    admin = User.objects.get(username="浏览器管理员")
    scene_class = TeachingClass.objects.get(code="DEMO-2026-01")

    full = ensure_scene(
        slug="demo-se-scene-001-v21-full",
        title="【演示】党史教育展馆 V2.1",
        definition=full_definition,
        owner=teacher,
        scene_class=scene_class,
        base_asset=assets["full"],
    )
    full = publish_scene(scene=full, actor=admin)

    split_specs = [
        ("v21-architecture", "V2.1 建筑组合", "architecture"),
        ("v21-foyer-feature", "V2.1 序厅组合", "foyer-feature"),
        ("v21-history-zone", "V2.1 历史发展展区", "zone-history"),
        ("v21-achievement-zone", "V2.1 建设成就展区", "zone-achievement"),
        ("v21-special-zone", "V2.1 专题教育展区", "zone-special"),
        ("v21-digital-zone", "V2.1 数字互动展区", "zone-digital"),
        ("v21-digital-console", "V2.1 数字互动台", "digital-console"),
    ]
    split_objects = [
        asset_object(object_id, name, assets[key])
        for object_id, name, key in split_specs
    ]
    split_hotspots = []
    for object_item, (_, _, key) in zip(split_objects, split_specs):
        asset = assets[key]
        origin = asset.origin if len(asset.origin) == 3 else [0, 0, 0]
        for hotspot in asset.hotspots:
            split_hotspots.append(
                {
                    **hotspot,
                    "id": f"{object_item['id']}-{hotspot['id']}"[:64],
                    "owner_object_id": object_item["id"],
                    "position": [
                        round(hotspot["position"][index] - origin[index], 4)
                        for index in range(3)
                    ],
                }
            )
    split_definition = {
        "schema": 1,
        "objects": split_objects,
        "hotspots": split_hotspots,
        "environment": {
            "camera": full_definition["environment"]["camera"],
            "collision_proxies": full_definition["environment"]["collision_proxies"],
        },
    }
    split = ensure_scene(
        slug="demo-se-scene-001-v21-split-edit",
        title="【演示】党史教育展馆 V2.1 分块编辑",
        definition=split_definition,
        owner=teacher,
        scene_class=scene_class,
        base_asset=assets["architecture"],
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
