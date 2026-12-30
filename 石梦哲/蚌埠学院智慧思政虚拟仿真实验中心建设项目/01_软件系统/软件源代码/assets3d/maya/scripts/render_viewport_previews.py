"""Create two viewport previews from the editable Maya hall scene."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import maya.cmds as cmds


ROOT = Path(__file__).resolve().parents[3]
RENDERS = ROOT / "assets3d" / "maya" / "renders"
MANIFEST_DIR = ROOT / "assets3d" / "manifests"
CAMERAS = (
    ("CAM_VisitorEye", "hall_visitor_eye"),
    ("CAM_GalleryWide", "hall_gallery_wide"),
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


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


def main() -> None:
    RENDERS.mkdir(parents=True, exist_ok=True)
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
        cmds.displayRGBColor("backgroundTop", 0.055, 0.095, 0.14)
        cmds.displayRGBColor("backgroundBottom", 0.008, 0.025, 0.045)
    except RuntimeError:
        pass

    results = []
    for camera, filename in CAMERAS:
        cmds.modelEditor(panel, edit=True, camera=camera)
        output = RENDERS / filename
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
        generated = sorted(RENDERS.glob(f"{filename}.*.png"))
        if generated:
            generated[-1].replace(png)
        results.append(
            {
                "camera": camera,
                "path": str(png.relative_to(ROOT)).replace("\\", "/"),
                "success": png.exists() and png.stat().st_size > 0,
                "bytes": png.stat().st_size if png.exists() else 0,
                "sha256": sha256_file(png) if png.exists() else "",
            }
        )

    manifest_path = MANIFEST_DIR / "maya-viewport-preview-results.json"
    manifest_path.write_text(
        json.dumps(
            {
                "generatedAt": datetime.now(timezone.utc).isoformat(),
                "renderer": "Viewport 2.0 / playblast",
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    asset_manifest_path = (
        MANIFEST_DIR / "original_ideological_education_hall.manifest.json"
    )
    if asset_manifest_path.exists():
        asset_manifest = json.loads(asset_manifest_path.read_text(encoding="utf-8"))
        asset_manifest["renders"] = results
        asset_manifest["renderedAt"] = datetime.now(timezone.utc).isoformat()
        asset_manifest_path.write_text(
            json.dumps(asset_manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    print(json.dumps({"results": results}, ensure_ascii=False))


if __name__ == "__main__":
    main()

