"""Render four required viewport views for SE-SCENE-001 in Maya GUI."""

from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from pathlib import Path

import maya.cmds as cmds


ROOT = Path(__file__).resolve().parents[3]
SCENE_ID = "SE-SCENE-001"
RENDER_DIR = ROOT / "assets3d" / "maya" / "renders" / SCENE_ID
MANIFEST_DIR = ROOT / "assets3d" / "manifests"
LOG_PATH = MANIFEST_DIR / "SE-SCENE-001-render.log"
VIEWS = (
    ("entrance", "01-entrance", "CAM_Entrance"),
    ("interior_wide", "02-interior-wide", "CAM_InteriorWide"),
    ("key_exhibit", "03-key-exhibit", "CAM_KeyExhibit"),
    ("top_structure", "04-top-structure", "CAM_TopStructure"),
)


def active_model_panel() -> str:
    panels = cmds.getPanel(type="modelPanel") or []
    if not panels:
        raise RuntimeError("Maya did not create a model panel")
    for panel in panels:
        if cmds.modelPanel(panel, query=True, camera=True):
            cmds.setFocus(panel)
            return panel
    cmds.setFocus(panels[0])
    return panels[0]


def render_view(panel: str, camera: str, filename: str) -> dict[str, object]:
    cmds.modelEditor(panel, edit=True, camera=camera)
    output = RENDER_DIR / filename
    cmds.playblast(
        frame=1,
        format="image",
        compression="png",
        filename=str(output),
        percent=100,
        widthHeight=(1440, 900),
        viewer=False,
        showOrnaments=False,
        offScreen=True,
        quality=100,
        clearCache=True,
    )
    png = output.with_suffix(".png")
    generated = sorted(RENDER_DIR.glob(f"{filename}.*.png"))
    if generated:
        generated[-1].replace(png)
    return {
        "camera": camera,
        "name": filename,
        "path": str(png.relative_to(ROOT)).replace("\\", "/"),
        "success": png.exists() and png.stat().st_size > 0,
        "bytes": png.stat().st_size if png.exists() else 0,
    }


def main() -> None:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    panel = active_model_panel()
    cmds.modelEditor(
        panel,
        edit=True,
        rendererName="vp2Renderer",
        displayAppearance="smoothShaded",
        displayTextures=True,
        grid=False,
        headsUpDisplay=False,
        wireframeOnShaded=False,
    )
    try:
        cmds.modelEditor(panel, edit=True, shadows=True, ssaoEnable=True)
    except (RuntimeError, TypeError):
        pass
    try:
        cmds.displayRGBColor("backgroundTop", 0.07, 0.11, 0.16)
        cmds.displayRGBColor("backgroundBottom", 0.012, 0.02, 0.03)
    except (RuntimeError, TypeError):
        pass

    results = []
    ceiling_group = "GRP_CEILING"
    ceiling_was_visible = True
    try:
        for key, filename, camera in VIEWS:
            if key == "top_structure" and cmds.objExists(ceiling_group):
                ceiling_was_visible = bool(
                    cmds.getAttr(f"{ceiling_group}.visibility")
                )
                cmds.setAttr(f"{ceiling_group}.visibility", False)
            result = render_view(panel, camera, filename)
            result["view"] = key
            results.append(result)
            if key == "top_structure" and cmds.objExists(ceiling_group):
                cmds.setAttr(f"{ceiling_group}.visibility", ceiling_was_visible)
    finally:
        if cmds.objExists(ceiling_group):
            cmds.setAttr(f"{ceiling_group}.visibility", ceiling_was_visible)

    manifest_path = MANIFEST_DIR / f"{SCENE_ID}-renders.json"
    manifest_path.write_text(
        json.dumps(
            {
                "sceneId": SCENE_ID,
                "renderer": "Viewport 2.0 / playblast",
                "resolution": "1440x900",
                "topViewCeilingHidden": True,
                "generatedAt": datetime.now(timezone.utc).isoformat(),
                "views": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    LOG_PATH.write_text(
        f"{datetime.now(timezone.utc).isoformat()} SE-SCENE-001 render completed.\n",
        encoding="utf-8",
    )
    print(json.dumps({"views": results}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        LOG_PATH.write_text(traceback.format_exc(), encoding="utf-8")
        raise

