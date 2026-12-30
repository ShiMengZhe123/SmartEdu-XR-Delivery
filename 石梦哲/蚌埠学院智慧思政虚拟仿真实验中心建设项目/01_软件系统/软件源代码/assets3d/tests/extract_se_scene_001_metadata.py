"""Extract camera and lighting metadata from the editable SE-SCENE-001 scene."""

from __future__ import annotations

import json
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.cmds as cmds  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
SCENE = ROOT / "assets3d" / "maya" / "scenes" / "SE-SCENE-001.ma"
OUTPUT = ROOT / "assets3d" / "manifests" / "SE-SCENE-001-cameras.json"


def main() -> None:
    cmds.file(str(SCENE), open=True, force=True)
    cameras = []
    for transform in cmds.ls("CAM_*", type="transform") or []:
        shapes = cmds.listRelatives(transform, shapes=True, type="camera") or []
        if not shapes:
            continue
        shape = shapes[0]
        cameras.append(
            {
                "name": transform,
                "translation": [round(value, 5) for value in cmds.xform(transform, query=True, translation=True, worldSpace=True)],
                "rotation": [round(value, 5) for value in cmds.xform(transform, query=True, rotation=True, worldSpace=True)],
                "focalLengthMm": round(cmds.getAttr(f"{shape}.focalLength"), 4),
                "orthographic": bool(cmds.getAttr(f"{shape}.orthographic")),
                "orthographicWidth": round(cmds.getAttr(f"{shape}.orthographicWidth"), 4),
                "nearClipPlane": round(cmds.getAttr(f"{shape}.nearClipPlane"), 4),
                "farClipPlane": round(cmds.getAttr(f"{shape}.farClipPlane"), 4),
            }
        )
    lights = []
    for shape in cmds.ls(type="light") or []:
        transform = (cmds.listRelatives(shape, parent=True) or [shape])[0]
        if not transform.startswith("LGT_"):
            continue
        lights.append(
            {
                "name": transform,
                "type": cmds.nodeType(shape),
                "translation": [round(value, 5) for value in cmds.xform(transform, query=True, translation=True, worldSpace=True)],
                "rotation": [round(value, 5) for value in cmds.xform(transform, query=True, rotation=True, worldSpace=True)],
                "intensity": round(cmds.getAttr(f"{shape}.intensity"), 4),
                "color": [round(value, 5) for value in cmds.getAttr(f"{shape}.color")[0]],
            }
        )
    OUTPUT.write_text(
        json.dumps(
            {
                "sceneId": "SE-SCENE-001",
                "units": "meters",
                "upAxis": "Y",
                "cameras": cameras,
                "lights": lights,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"cameras": len(cameras), "lights": len(lights)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()
