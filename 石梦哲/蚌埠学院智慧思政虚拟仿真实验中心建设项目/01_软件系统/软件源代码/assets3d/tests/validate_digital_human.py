"""Validate the SmartEdu digital-human FBX rig and GLB animation payload."""

from pathlib import Path
import argparse
import hashlib
import json
import struct

import maya.standalone

maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
out = Path(args.output).resolve()
manifest = json.loads((out / "reports" / "digital-human-manifest.json").read_text(encoding="utf-8"))
fbx = out / manifest["fbxPath"]
glb = out / manifest["modelPath"]

c.loadPlugin("fbxmaya", quiet=True)
c.file(new=True, force=True)
c.currentUnit(linear="m")
c.upAxis(axis="y")
mel.eval(f'FBXImport -f "{fbx.as_posix()}";')
meshes = [
    shape
    for shape in c.ls(type="mesh", long=True)
    if not c.getAttr(shape + ".intermediateObject")
]
joints = c.ls(type="joint") or []
skins = c.ls(type="skinCluster") or []
curves = c.ls(type="animCurve") or []
if not meshes or not joints or not skins:
    raise SystemExit("Digital-human FBX is missing meshes, joints or skin clusters")
if not curves:
    raise SystemExit("Digital-human FBX has no animation curves")

raw = glb.read_bytes()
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
if magic != 0x46546C67 or version != 2 or not document:
    raise SystemExit("Digital-human GLB is not a valid glTF 2 binary")
if not document.get("animations"):
    raise SystemExit("Digital-human GLB has no animation")
if not document.get("skins"):
    raise SystemExit("Digital-human GLB has no skin")

report = {
    "status": "passed",
    "fbx_sha256": hashlib.sha256(fbx.read_bytes()).hexdigest(),
    "glb_sha256": hashlib.sha256(raw).hexdigest(),
    "fbx_meshes": len(meshes),
    "fbx_joints": len(joints),
    "fbx_skin_clusters": len(skins),
    "fbx_animation_curves": len(curves),
    "glb_animations": len(document.get("animations", [])),
    "glb_skins": len(document.get("skins", [])),
    "glb_meshes": len(document.get("meshes", [])),
    "glb_nodes": len(document.get("nodes", [])),
    "animations": manifest["animations"],
}
(out / "reports" / "digital-human-validation.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(json.dumps(report, ensure_ascii=False, indent=2))
maya.standalone.uninitialize()
