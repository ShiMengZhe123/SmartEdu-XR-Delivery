"""Open the portable Chinese Maya files and reimport the Chinese FBX copies."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets3d/maya/scripts"))
from validate_glb_set import parse_glb

parser = argparse.ArgumentParser()
parser.add_argument("--mapping", type=Path, required=True)
parser.add_argument("--report", type=Path, required=True)
parser.add_argument("--reuse-copy-verification", action="store_true")
a = parser.parse_args()
root = ROOT / "delivery/中文资产交付/交付V3"
c.loadPlugin("fbxmaya", quiet=True)

with a.mapping.open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))

previous = {}
if a.reuse_copy_verification and a.report.is_file():
    old = json.loads(a.report.read_text(encoding="utf-8"))
    previous = {(x["kind"], x["id"], x["path"]): x for x in old["results"] if x["pass"]}

results = []
for row in rows:
    path = root / row["中文路径"]
    fmt = row["类型"]
    item = {"id": row["内部编号"], "kind": fmt, "path": row["中文路径"], "pass": False}
    try:
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["SHA256"]:
            raise ValueError("SHA-256 mismatch")
        already_checked = previous.get((fmt, item["id"], item["path"]))
        if already_checked and fmt != "Maya" and already_checked.get("sha256") == row["SHA256"]:
            results.append(already_checked)
            continue
        item["sha256"] = row["SHA256"]
        if fmt == "GLB":
            item.update(parse_glb(path))
        else:
            c.file(new=True, force=True)
            c.currentUnit(linear="m")
            if fmt == "Maya":
                workspace = path.parent.parent
                c.workspace(workspace.as_posix(), openWorkspace=True)
                c.file(path.as_posix(), open=True, force=True)
                textures = []
                for node in c.ls(type="file") or []:
                    reference = c.getAttr(node + ".fileTextureName")
                    if reference:
                        resolved = Path(c.workspace(expandName=reference))
                        if not resolved.is_file() or not resolved.resolve().is_relative_to(workspace.resolve()):
                            raise ValueError(f"Unresolved portable texture: {reference} -> {resolved}")
                        textures.append(resolved.name)
                item["textures"] = len(set(textures))
            else:
                mel.eval(f'FBXImport -f "{path.as_posix()}";')
            meshes = [shape for shape in c.ls(type="mesh", long=True)
                      if not c.getAttr(shape + ".intermediateObject")]
            if not meshes or any(not c.polyEvaluate(shape, uvcoord=True) for shape in meshes):
                raise ValueError("Missing mesh or UV coordinates")
            item.update(meshes=len(meshes), bounds_m=c.exactWorldBoundingBox(meshes))
        item["pass"] = True
    except Exception as exc:
        item["error"] = str(exc)
    results.append(item)
summary = {fmt: {"passed": sum(x["pass"] for x in results if x["kind"] == fmt),
                 "total": sum(x["kind"] == fmt for x in results)} for fmt in ("Maya", "FBX", "GLB")}
a.report.parent.mkdir(parents=True, exist_ok=True)
a.report.write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
                    encoding="utf-8")
print(json.dumps(summary), flush=True)
maya.standalone.uninitialize()
raise SystemExit(0 if all(x["pass"] for x in results) else 1)
