"""Render four actual Maya Viewport 2.0 views for a curriculum candidate.

Run from Maya GUI, not mayapy. SMARTEDU_SCENE_OUTPUT points to the candidate
directory produced by build_curriculum_scenes.py.
"""

import os
import json
from pathlib import Path

import maya.cmds as c

out = Path(os.environ["SMARTEDU_SCENE_OUTPUT"]).resolve()
source = out / "model-source" / f"{out.name}.ma"
if not source.is_file():
    raise RuntimeError(f"Missing Maya source: {source}")
if c.file(query=True, modified=True):
    raise RuntimeError("Save existing Maya work before opening a candidate.")
c.file(str(source), open=True, force=False)
panels = c.getPanel(type="modelPanel") or []
if not panels:
    raise RuntimeError("A Maya model panel is required.")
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
)
try:
    c.modelEditor(panel, edit=True, displayLights="all", shadows=True, ssaoEnable=True)
except (RuntimeError, TypeError):
    c.modelEditor(panel, edit=True, displayLights="default")
preview_dir = out / "viewport-previews"
preview_dir.mkdir(exist_ok=True)
results = []
ceiling_group = (c.ls("GRP_CEILING") or [None])[0]
ceiling_visibility = (
    c.getAttr(ceiling_group + ".visibility") if ceiling_group else True
)
for index, camera in enumerate(
    ["CAM_Entrance", "CAM_InteriorWide", "CAM_KeyExhibit", "CAM_TopStructure"],
    1,
):
    if ceiling_group:
        c.setAttr(
            ceiling_group + ".visibility",
            False if camera == "CAM_TopStructure" else ceiling_visibility,
        )
    c.modelEditor(panel, edit=True, camera=camera)
    c.refresh(force=True)
    path = preview_dir / f"{index:02d}-{camera}.png"
    c.playblast(
        frame=1,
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
        raise RuntimeError(f"Preview not produced: {path}")
    results.append(
        {
            "camera": camera,
            "path": str(path.relative_to(out)),
            "bytes": path.stat().st_size,
        }
    )
if ceiling_group:
    c.setAttr(ceiling_group + ".visibility", ceiling_visibility)
(out / "reports" / "viewport-previews.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"Rendered {len(results)} viewport previews for {out.name}")
