"""Maya validation of every advanced full and split FBX and its UVs."""
from pathlib import Path
import hashlib,json
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel

root = Path(__file__).resolve().parents[3]
c.loadPlugin("fbxmaya",quiet=True)
for path in sorted((root/"delivery/3d/advanced").glob("*/reports/animation-manifest.json")):
    folder=path.parent.parent
    doc=json.loads(path.read_text(encoding="utf-8"))
    results=[]
    for file in doc["split_fbx"]:
        payload=folder/file["file"]
        if hashlib.sha256(payload.read_bytes()).hexdigest()!=file["sha256"]:
            raise ValueError(f"FBX hash mismatch: {payload}")
        c.file(new=True,force=True)
        c.currentUnit(linear="m",time="film")
        take_count=mel.eval(f'FBXRead -f "{payload.as_posix()}"; FBXGetTakeCount;')
        takes=[mel.eval(f"FBXGetTakeName {i};") for i in range(1,take_count+1)]
        mel.eval(f'FBXImport -f "{payload.as_posix()}";')
        meshes=[m for m in c.ls(type="mesh",long=True) if not c.getAttr(m+".intermediateObject")]
        uvs=sum(bool(c.polyEvaluate(mesh,uvcoord=True)) for mesh in meshes)
        curves=len(c.ls(type="animCurve") or [])
        if not meshes or not curves or uvs != len(meshes) or take_count<2:
            raise ValueError(f"FBX mesh/UV/clip validation failed in {payload} ({len(meshes)}, {uvs}, {curves}, {takes})")
        results.append({"file":file["file"],"meshes":len(meshes),"uv_meshes":uvs,"curves":curves,
                        "takes":takes,"skins":len(c.ls(type="skinCluster") or []),
                        "bounds_m":[round(v,4) for v in c.exactWorldBoundingBox(meshes)]})
    (path.parent/"fbx-verification.json").write_text(
        json.dumps({"scene_id":doc["scene_id"],"passed":len(results),"results":results},ensure_ascii=False,indent=2),
        encoding="utf-8")
    print(doc["scene_id"],len(results),flush=True)
maya.standalone.uninitialize()
