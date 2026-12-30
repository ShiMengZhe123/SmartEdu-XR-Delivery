"""Build the latest ten-scene index from Maya manifests in the working tree."""

import json
from pathlib import Path

from scene_asset_labels import TITLES, display_label

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "delivery/3d"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def build():
    scenes = []
    for i, title in enumerate(TITLES, 1):
        scene_id = f"SE-SCENE-{i:03}"
        folder = DELIVERY / (scene_id + ("-V3-candidate-05" if i == 1 else "-V3-candidate"))
        manifest = read(folder / "reports/asset-manifest.json")
        validation = read(folder / "reports/fbx-reimport-validation.json")
        rendered = read(folder / "reports/viewport-previews.json")
        content = read(folder / "textures/content.json")
        boards = content["boards"]
        assert manifest["scene_id"] == scene_id and len(rendered) == 6
        assert validation["passed"] == validation["total"] == len(manifest["exports"])
        previews = [folder / row["path"] for row in rendered]
        assert all(path.is_file() for path in previews)
        assets = {record["key"]: display_label(record["key"], boards) for record in manifest["exports"]}
        scenes.append({
            "scene_id": scene_id, "title": title, "folder": folder.relative_to(ROOT).as_posix(),
            "status": "candidate-awaiting-art-and-owner-acceptance", "version": manifest["version"],
            "shape": manifest.get("shape", "party-history"), "mesh_count": manifest["mesh_count"],
            "board_count": len(boards), "exports": len(assets), "asset_display_names": assets,
            "fbx_reimport": {key: validation[key] for key in ("passed", "total")},
            "hotspots": len(manifest["hotspots"]), "collision_proxies": len(manifest["collision_proxies"]),
            "previews": [path.relative_to(ROOT).as_posix() for path in previews],
            "showcase_slug": "demo-party-history-hall" if i == 1 else f"demo-se-scene-{i:03}",
        })
    return {"schemaVersion": 1, "product": "智慧思政教育教学中心平台 V1.0", "count": len(scenes),
            "acceptance_note": "Maya 技术验收候选，待项目负责人评审。", "scenes": scenes}


if __name__ == "__main__":
    path = DELIVERY / "catalog.json"
    path.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path)
