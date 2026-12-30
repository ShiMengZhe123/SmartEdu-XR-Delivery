"""Validate a generated curriculum scene by reimporting every FBX."""

from pathlib import Path
import argparse
import hashlib
import json
import math

import maya.standalone

maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
out = Path(args.output).resolve()
manifest = json.loads((out / "reports" / "asset-manifest.json").read_text(encoding="utf-8"))
c.loadPlugin("fbxmaya", quiet=True)
results = []
for record in manifest["exports"]:
    source = out / record["fbx"]
    result = {"key": record["key"], "path": record["fbx"], "pass": False}
    try:
        if hashlib.sha256(source.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("Hash mismatch")
        c.file(new=True, force=True)
        c.currentUnit(linear="m")
        c.upAxis(axis="y")
        mel.eval(f'FBXImport -f "{source.as_posix()}";')
        meshes = [
            shape
            for shape in c.ls(type="mesh", long=True)
            if not c.getAttr(shape + ".intermediateObject")
        ]
        if not meshes:
            raise ValueError("No mesh")
        uv_meshes = [shape for shape in meshes if c.polyEvaluate(shape, uvcoord=True) > 0]
        if len(uv_meshes) != len(meshes):
            raise ValueError("Mesh without UV")
        bounds = c.exactWorldBoundingBox(meshes)
        size = [round(bounds[index + 3] - bounds[index], 4) for index in range(3)]
        if not all(math.isfinite(value) and value > 0 for value in size):
            raise ValueError("Invalid bounds")
        if record["key"] == "Full" and "room_size_m" in manifest:
            width, height, depth = manifest["room_size_m"]
            for actual, expected in zip(size, (width, height, depth)):
                if not 0.93 <= actual / expected <= 1.22:
                    raise ValueError(f"Full scene is outside expected meter scale: {size}")
        surfaces = c.ls(type="shadingEngine") or []
        if len(surfaces) <= 2:
            raise ValueError("No assigned exhibit materials")
        result.update(
            {
                "pass": True,
                "meshes": len(meshes),
                "uv_meshes": len(uv_meshes),
                "bounds_m": bounds,
                "size_m": size,
                "shading_groups": len(surfaces),
                "triangles": sum(c.polyEvaluate(shape, triangle=True) for shape in meshes),
            }
        )
    except Exception as error:
        result["error"] = repr(error)
    results.append(result)
report = {
    "scene_id": manifest["scene_id"],
    "passed": sum(item["pass"] for item in results),
    "total": len(results),
    "results": results,
}
(out / "reports" / "fbx-reimport-validation.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(json.dumps(report, ensure_ascii=False, indent=2))
maya.standalone.uninitialize()
if report["passed"] != report["total"]:
    raise SystemExit(1)
