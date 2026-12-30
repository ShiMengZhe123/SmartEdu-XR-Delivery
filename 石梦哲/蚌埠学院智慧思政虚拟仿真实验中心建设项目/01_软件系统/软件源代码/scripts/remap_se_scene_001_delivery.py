"""Repoint a delivered SE-SCENE-001 Maya file to packaged textures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.cmds as cmds  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", required=True)
    parser.add_argument("--textures", required=True)
    args = parser.parse_args()
    scene = Path(args.scene).resolve()
    texture_dir = Path(args.textures).resolve()
    if not scene.exists() or not texture_dir.exists():
        raise FileNotFoundError("Delivered scene or texture directory is missing")
    cmds.file(str(scene), open=True, force=True)
    remapped = []
    for file_node in cmds.ls(type="file") or []:
        old = cmds.getAttr(f"{file_node}.fileTextureName")
        candidate = texture_dir / Path(old).name
        if candidate.exists():
            cmds.setAttr(
                f"{file_node}.fileTextureName",
                candidate.as_posix(),
                type="string",
            )
            remapped.append(
                {
                    "node": file_node,
                    "oldPath": old,
                    "newPath": candidate.as_posix(),
                }
            )
    cmds.file(save=True, type="mayaAscii")
    print(json.dumps({"remapped": remapped}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()

