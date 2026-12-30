"""Re-import every SE-SCENE-001 FBX in Maya and verify structure."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.cmds as cmds  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
SCENE_ID = "SE-SCENE-001"
FBX_DIR = ROOT / "assets3d" / "exports" / "fbx" / SCENE_ID
OUTPUT = ROOT / "assets3d" / "manifests" / f"{SCENE_ID}-reimport-validation.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    fb_files = sorted(FBX_DIR.glob("*.fbx"))
    if not fb_files:
        raise RuntimeError("No FBX files found")
    cmds.loadPlugin("fbxmaya", quiet=True)
    results = []
    for path in fb_files:
        cmds.file(new=True, force=True)
        cmds.currentUnit(linear="m")
        before_nodes = set(cmds.ls(dag=True, long=True) or [])
        before_materials = set(cmds.ls(materials=True) or [])
        cmds.file(
            str(path),
            i=True,
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
            namespace=f"verify_{path.stem.replace('-', '_')}",
        )
        all_nodes = cmds.ls(dag=True, long=True) or []
        imported_nodes = [node for node in all_nodes if node not in before_nodes]
        meshes = cmds.ls(imported_nodes, type="mesh") or []
        transforms = cmds.ls(imported_nodes, type="transform") or []
        cameras = cmds.ls(imported_nodes, type="camera") or []
        lights = cmds.ls(imported_nodes, type="light") or []
        used_materials = set(cmds.ls(materials=True) or []) - before_materials
        bbox = cmds.exactWorldBoundingBox(meshes) if meshes else None
        uv_meshes = [
            mesh
            for mesh in meshes
            if (cmds.polyEvaluate(mesh, uvcoord=True) or 0) > 0
        ]
        hierarchy_depth = 0
        imported_set = set(transforms)
        for transform in transforms:
            depth = 1
            current = transform
            while True:
                parents = cmds.listRelatives(current, parent=True, fullPath=True) or []
                if not parents:
                    break
                current = parents[0]
                depth += 1
            if current in imported_set:
                depth -= 1
            hierarchy_depth = max(hierarchy_depth, depth)
        size = (
            [round(bbox[3] - bbox[0], 4), round(bbox[4] - bbox[1], 4), round(bbox[5] - bbox[2], 4)]
            if bbox
            else None
        )
        passed = bool(
            meshes
            and len(uv_meshes) == len(meshes)
            and used_materials
            and size
            and all(value > 0 for value in size)
            and hierarchy_depth >= 2
        )
        results.append(
            {
                "file": path.name,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "imported": True,
                "transformCount": len(transforms),
                "meshCount": len(meshes),
                "uvMeshCount": len(uv_meshes),
                "materialCount": len(used_materials),
                "cameraCount": len(cameras),
                "lightCount": len(lights),
                "boundsSizeMeters": size,
                "hierarchyDepth": hierarchy_depth,
                "passed": passed,
            }
        )
    report = {
        "sceneId": SCENE_ID,
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "mayaVersion": cmds.about(version=True),
        "status": "passed" if all(item["passed"] for item in results) else "failed",
        "files": results,
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    if report["status"] != "passed":
        raise RuntimeError("One or more FBX files failed re-import validation")


if __name__ == "__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()

