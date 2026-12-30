"""Open packaged Chinese Maya masters with their portable workspace rules."""
from pathlib import Path
import json
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as c

audit=[]
root=Path(".runtime/advanced/portable").resolve()
for folder in sorted(root.iterdir()):
    master=next(folder.glob("模型原件/*.ma"))
    source=json.loads((folder/"验收记录/animation-manifest.json").read_text(encoding="utf-8"))
    c.workspace(folder.as_posix(),openWorkspace=True)
    c.file(master.as_posix(),open=True,force=True)
    for node in c.ls(type="file") or []:
        value=c.getAttr(node+".fileTextureName")
        file=Path(c.workspace(expandName=value)) if value else None
        if file is not None and (not file.is_file() or not file.is_relative_to(folder)):
            raise ValueError(f"Missing portable texture: {folder} {value}")
    if c.currentUnit(q=True,time=True)!="film" or not c.ls(type="animCurve"):
        raise ValueError(f"Unusable animation: {master}")
    first=source["clips"][0]
    c.currentTime((first["start_frame"]+first["end_frame"])//2)
    audit.append({"scene":source["scene_id"],"file":master.name,"curves":len(c.ls(type="animCurve")),
                  "fps":24,"textures":len(c.ls(type="file") or [])})
assert len(audit)==10
Path("docs/evidence/CurriculumAdvanced/portable-maya.json").write_text(
    json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
print("Chinese portable Maya projects opened: 10/10")
maya.standalone.uninitialize()
