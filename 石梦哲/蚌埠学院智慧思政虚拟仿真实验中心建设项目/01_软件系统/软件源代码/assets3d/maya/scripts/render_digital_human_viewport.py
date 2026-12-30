"""Render the digital-human portrait from a Maya GUI session."""

from pathlib import Path
import json
import os

import maya.cmds as c

out = Path(os.environ["SMARTEDU_DIGITAL_HUMAN_OUTPUT"]).resolve()
source = out / "model-source" / "SE-DIGITAL-HUMAN-001.ma"
c.file(str(source), open=True, force=False)
panels = c.getPanel(type="modelPanel") or []
if not panels:
    raise RuntimeError("A Maya model panel is required.")
panel = panels[0]
c.setFocus(panel)
c.select(clear=True)
rig = (c.ls("SE_DH_RIG") or [None])[0]
if rig:
    c.hide(rig)
c.modelEditor(
    panel,
    edit=True,
    rendererName="vp2Renderer",
    displayAppearance="smoothShaded",
    displayTextures=True,
    grid=False,
    headsUpDisplay=False,
    wireframeOnShaded=False,
    locators=False,
    lights=False,
    cameras=False,
)
try:
    c.modelEditor(panel, edit=True, displayLights="all", shadows=True, ssaoEnable=True)
except (RuntimeError, TypeError):
    c.modelEditor(panel, edit=True, displayLights="default")
c.modelEditor(panel, edit=True, camera="DH_CAM_Portrait")
c.refresh(force=True)
path = out / "renders" / "digital-human-portrait.png"
path.parent.mkdir(exist_ok=True)
c.playblast(
    frame=100,
    format="image",
    compression="png",
    completeFilename=str(path),
    forceOverwrite=True,
    percent=100,
    widthHeight=(1600, 900),
    viewer=False,
    showOrnaments=False,
    offScreen=True,
    quality=100,
)
if not path.is_file() or path.stat().st_size == 0:
    raise RuntimeError("Digital-human preview was not produced")
if rig:
    c.showHidden(rig)
manifest_path = out / "reports" / "digital-human-manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
manifest["renders"] = [{"camera": "DH_CAM_Portrait", "path": str(path.relative_to(out)), "bytes": path.stat().st_size}]
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print("Digital-human portrait rendered")
