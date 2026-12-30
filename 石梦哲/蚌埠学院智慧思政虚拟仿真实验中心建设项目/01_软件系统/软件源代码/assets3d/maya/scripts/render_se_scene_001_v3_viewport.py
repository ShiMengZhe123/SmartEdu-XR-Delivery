"""Render six actual Maya Viewport 2.0 images for SE-SCENE-001 V3."""

from pathlib import Path
import os
import json

import maya.cmds as c

out = Path(os.environ["SMARTEDU_V3_OUTPUT"]).resolve()
source = out / "model-source" / "SE-SCENE-001-V3.ma"
if not source.is_file():
    raise RuntimeError(f"Missing V3 source: {source}")
if c.file(query=True, modified=True):
    raise RuntimeError("Save existing Maya work before opening V3.")
c.file(str(source), open=True, force=False)
for node in c.ls(type="file"):
    old = c.getAttr(node + ".fileTextureName")
    candidate = out / "textures" / Path(old).name
    if candidate.is_file():
        c.setAttr(node + ".fileTextureName", str(candidate), type="string")

panels = c.getPanel(type="modelPanel") or []
if not panels:
    raise RuntimeError("A Maya GUI model panel is required.")
panel = panels[0]
c.setFocus(panel)
c.select(clear=True)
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
    backfaceCulling=False,
)
try:
    c.modelEditor(
        panel,
        edit=True,
        displayLights="all",
        shadows=True,
        ssaoEnable=True,
        ssaoAmount=1.35,
        ssaoRadius=0.35,
    )
except (RuntimeError, TypeError):
    c.modelEditor(panel, edit=True, displayLights="default")
try:
    c.setAttr("hardwareRenderingGlobals.multiSampleEnable", True)
    c.setAttr("hardwareRenderingGlobals.multiSampleCount", 4)
except (RuntimeError, ValueError):
    pass

preview_data = [
    ("CAM_Entrance", "01_入口效果图.png"),
    ("CAM_InteriorWide", "02_室内广角效果图.png"),
    ("CAM_KeyExhibit", "03_重点展区效果图.png"),
    ("CAM_FeatureExhibit", "04_特色展品效果图.png"),
    ("CAM_Digital", "05_数字互动区效果图.png"),
    ("CAM_TopStructure", "06_整体建筑俯视图.png"),
]
dest = out / "viewport-previews"
dest.mkdir(exist_ok=True)
ceiling = (c.ls("GRP_CEILING") or [None])[0]
old_visibility = c.getAttr(ceiling + ".visibility") if ceiling else True
results = []
try:
    for camera, filename in preview_data:
        if ceiling:
            c.setAttr(
                ceiling + ".visibility",
                False if camera == "CAM_TopStructure" else old_visibility,
            )
        c.modelEditor(panel, edit=True, camera=camera)
        c.refresh(force=True)
        path = dest / filename
        c.playblast(
            frame=1,
            format="image",
            compression="png",
            completeFilename=str(path),
            forceOverwrite=True,
            percent=100,
            widthHeight=(1920, 1080),
            viewer=False,
            showOrnaments=False,
            offScreen=True,
            quality=100,
        )
        if not path.is_file() or path.stat().st_size < 10_000:
            raise RuntimeError(f"Preview not produced: {path}")
        results.append(
            {
                "camera": camera,
                "path": str(path.relative_to(out)),
                "bytes": path.stat().st_size,
            }
        )
finally:
    if ceiling:
        c.setAttr(ceiling + ".visibility", old_visibility)
(out / "reports" / "viewport-previews.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"V3 previews: {len(results)}")
