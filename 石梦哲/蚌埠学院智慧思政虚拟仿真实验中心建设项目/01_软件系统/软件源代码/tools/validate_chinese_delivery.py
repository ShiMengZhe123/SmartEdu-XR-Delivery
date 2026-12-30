"""Validate Chinese-named delivery FBX files by reimporting them in Maya 2025."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel

parser = argparse.ArgumentParser()
parser.add_argument("--project", required=True, type=Path)
parser.add_argument("--delivery", type=Path)
args = parser.parse_args()
root = args.project.resolve()
delivery = (
    args.delivery.resolve()
    if args.delivery
    else root / "delivery" / "\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8"
)
csv_path = delivery / "模型名称与路径对照表.csv"
rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig", newline="")))
c.loadPlugin("fbxmaya", quiet=True)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def glb_summary(path: Path) -> dict:
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", raw, 0)
    offset = 12
    document = None
    while offset < length:
        size, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        data = raw[offset : offset + size]
        offset += size
        if chunk_type == 0x4E4F534A:
            document = json.loads(data.decode("utf-8"))
    if magic != 0x46546C67 or version != 2 or document is None:
        raise ValueError("invalid GLB")
    return {
        "animations": len(document.get("animations", [])),
        "skins": len(document.get("skins", [])),
        "meshes": len(document.get("meshes", [])),
        "nodes": len(document.get("nodes", [])),
    }


fbx_rows = [
    row
    for row in rows
    if row["kind"] == "model" and row["delivery_path"].lower().endswith(".fbx")
]
results = []
for row in fbx_rows:
    path = delivery / row["delivery_path"].replace("\\", "/")
    result = {
        "asset_id": row["asset_id"],
        "display_name": row["display_name"],
        "path": row["delivery_path"],
        "pass": False,
    }
    try:
        if not path.is_file():
            raise ValueError("missing FBX")
        if digest(path) != row["sha256"]:
            raise ValueError("hash mismatch")
        companion = path.with_suffix(".fbm")
        if not companion.is_dir() or not any(companion.rglob("*")):
            raise ValueError("missing Chinese companion texture directory")
        c.file(new=True, force=True)
        c.currentUnit(linear="m")
        c.upAxis(axis="y")
        mel.eval(f'FBXImport -f "{path.as_posix()}";')
        meshes = [
            shape
            for shape in c.ls(type="mesh", long=True)
            if not c.getAttr(shape + ".intermediateObject")
        ]
        if not meshes:
            raise ValueError("no mesh")
        uv_meshes = [shape for shape in meshes if c.polyEvaluate(shape, uvcoord=True) > 0]
        if len(uv_meshes) != len(meshes):
            raise ValueError("mesh without UV")
        bounds = c.exactWorldBoundingBox(meshes)
        result.update(
            {
                "pass": True,
                "meshes": len(meshes),
                "uv_meshes": len(uv_meshes),
                "joints": len(c.ls(type="joint") or []),
                "skin_clusters": len(c.ls(type="skinCluster") or []),
                "animation_curves": len(c.ls(type="animCurve") or []),
                "bounds_m": bounds,
            }
        )
    except Exception as error:
        result["error"] = str(error)
    results.append(result)

glb_rows = [
    row
    for row in rows
    if row["kind"] == "model" and row["delivery_path"].lower().endswith(".glb")
]
glb_results = []
for row in glb_rows:
    path = delivery / row["delivery_path"].replace("\\", "/")
    item = {"path": row["delivery_path"], "pass": False}
    try:
        if digest(path) != row["sha256"]:
            raise ValueError("hash mismatch")
        item.update({"pass": True, **glb_summary(path)})
    except Exception as error:
        item["error"] = str(error)
    glb_results.append(item)

ma_files = list((delivery / "三维模型").rglob("*.ma"))
report = {
    "status": "passed"
    if all(item["pass"] for item in results)
    and all(item["pass"] for item in glb_results)
    and len(ma_files) >= 11
    else "failed",
    "fbx_total": len(results),
    "fbx_passed": sum(item["pass"] for item in results),
    "glb_total": len(glb_results),
    "glb_passed": sum(item["pass"] for item in glb_results),
    "maya_sources": len(ma_files),
    "fbx_results": results,
    "glb_results": glb_results,
}
(delivery / "中文模型验证报告.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(
    json.dumps(
        {
            "status": report["status"],
            "fbx_passed": report["fbx_passed"],
            "fbx_total": report["fbx_total"],
            "glb_passed": report["glb_passed"],
            "glb_total": report["glb_total"],
            "maya_sources": report["maya_sources"],
        },
        ensure_ascii=False,
        indent=2,
    )
)
maya.standalone.uninitialize()
raise SystemExit(0 if report["status"] == "passed" else 1)
