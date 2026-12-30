"""Apply V2 collision proxies to isolated browser scenes."""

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
from apps.xr.models import SceneProject  # noqa: E402
from apps.xr.services import save_scene_definition  # noqa: E402


def main():
    if os.getenv("SMARTEDU_BROWSER_DEMO") != "1":
        raise SystemExit("Set SMARTEDU_BROWSER_DEMO=1 for an isolated database.")
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Database filename must contain 'browser'.")
    full = SceneProject.objects.get(slug="demo-se-scene-001-v2-full")
    split = SceneProject.objects.get(slug="demo-se-scene-001-v2-split-edit")
    teacher = User.objects.get(username="浏览器教师")
    source = json.loads(
        (
            PROJECT_ROOT
            / "collaboration"
            / "feedback"
            / "SE-SCENE-001-V2-full-scene-definition-collisions.json"
        ).read_text(encoding="utf-8")
    )
    colliders = source["environment"]["collision_proxies"]
    for scene in (full, split):
        definition = scene.definition
        definition["environment"]["collision_proxies"] = colliders
        save_scene_definition(scene=scene, actor=teacher, definition=definition)
    print({"full_revision": full.revision, "split_revision": split.revision})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
