"""Render and verify editable scenes using the live Maya GUI."""
import hashlib
import os
import traceback
from pathlib import Path

import maya.cmds as c

from maya_review_center import VIEWS, open_scene, read, set_camera, visible_model_panel
import json

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = ROOT / ".runtime/final-art"


def render(scene):
    path = ROOT / f"delivery/3d/SE-SCENE-{scene}-V3-candidate"
    manifest = read(path / "reports/asset-manifest.json")
    record = {"id": manifest["scene_id"], "path": path, "source": path / manifest["source"],
              "cameras": [row["name"] for row in manifest["cameras"]]}
    info = open_scene(record, interactive=False)
    if info["missing"] or len(info["resolved"]) < 8:
        raise RuntimeError(f"Unresolved Maya textures: {info}")
    panel = visible_model_panel()
    results = []
    for camera, (_, filename) in VIEWS.items():
        set_camera(camera, panel)
        target = path / "viewport-previews" / filename
        c.playblast(frame=1, format="image", compression="png", completeFilename=str(target),
                    forceOverwrite=True, percent=100, widthHeight=(1600, 900),
                    viewer=False, showOrnaments=False, offScreen=True, quality=100)
        if not target.is_file() or target.stat().st_size < 10_000:
            raise RuntimeError(f"Viewport preview missing or blank: {target}")
        results.append({"camera": camera, "path": target.relative_to(path).as_posix(),
                        "bytes": target.stat().st_size, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    set_camera("CAM_Entrance", panel)
    (path / "reports/viewport-previews.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (path / "reports/maya-source-verification.json").write_text(json.dumps({
        "maya": c.about(version=True), "renderer": c.modelEditor(panel, query=True, rendererName=True),
        "mesh_count": len(c.ls(type="mesh")), "linear_unit": c.currentUnit(query=True, linear=True),
        "texture_count": len(info["resolved"]), "missing_textures": info["missing"], "cameras": list(VIEWS),
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def run():
    report = {}
    for scene in os.environ["SMARTEDU_RENDER_SCENES"].split():
        try:
            render(scene)
            report[scene] = "pass"
        except Exception:
            report[scene] = traceback.format_exc()
        (SCRATCH / "gui-render-results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    c.quit(force=True, exitCode=0 if all(result == "pass" for result in report.values()) else 1)
