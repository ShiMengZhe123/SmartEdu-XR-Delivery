"""Independent Maya FBX reimport smoke/geometry validation.
Run in mayapy after the builder. A pass is not an art or device acceptance.
"""
from pathlib import Path
import argparse,json,hashlib,math
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel
p=argparse.ArgumentParser()
p.add_argument("--output",required=True)
a=p.parse_args(); out=Path(a.output).resolve()
manifest=json.loads((out/"reports"/"asset-manifest.json").read_text(encoding="utf-8"))
results=[]
c.loadPlugin("fbxmaya",quiet=True)
for rec in manifest["exports"]:
    file=out/rec["fbx"]
    info={"key":rec["key"],"path":rec["fbx"],"pass":False}
    try:
        if hashlib.sha256(file.read_bytes()).hexdigest()!=rec["sha256"]: raise ValueError("Hash mismatch")
        c.file(new=True,force=True); c.currentUnit(linear="m")
        c.upAxis(axis="y")
        mel.eval('FBXImport -f "%s";'%file.as_posix())
        shapes=[s for s in c.ls(type="mesh",long=True) if not c.getAttr(s+".intermediateObject")]
        if not shapes: raise ValueError("No mesh")
        uvs=[s for s in shapes if c.polyEvaluate(s,uvcoord=True)>0]
        if len(uvs)!=len(shapes): raise ValueError("Mesh without UV")
        bbox=c.exactWorldBoundingBox(shapes)
        size=[round(bbox[i+3]-bbox[i],4) for i in range(3)]
        if not all(math.isfinite(x) and x>0 for x in size): raise ValueError("Invalid bounds")
        if rec["key"]=="Full" and not (23.5<size[0]<25 and 35.5<size[2]<37 and 5<size[1]<6):
            raise ValueError("Full scene dimensions outside design range: "+str(size))
        info.update({"pass":True,"meshes":len(shapes),"uv_meshes":len(uvs),"bounds_m":bbox,"size_m":size,
                     "triangles":sum(c.polyEvaluate(s,triangle=True) for s in shapes)})
    except Exception as e:
        info["error"]=repr(e)
    results.append(info)
report={"passed":sum(r["pass"] for r in results),"total":len(results),"results":results}
(out/"reports"/"fbx-reimport-validation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
maya.standalone.uninitialize()
if report["passed"]!=report["total"]: raise SystemExit(1)
