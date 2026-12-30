"""Run from a fresh Maya GUI session, not mayapy.
Set SMARTEDU_V2_OUTPUT to the generated V2 directory; this script opens its MA.
"""
import os, json
from pathlib import Path
import maya.cmds as c
OUT=Path(os.environ["SMARTEDU_V2_OUTPUT"]).resolve()
source=OUT/"model-source"/"SE-SCENE-001-V21.ma"
if c.file(query=True,modified=True):
    raise RuntimeError("Save existing Maya work before opening the V2 candidate.")
c.file(str(source),open=True,force=False)
# Rebase texture paths after moving the portable output directory.
for node in c.ls(type="file"):
    old=c.getAttr(node+".fileTextureName")
    candidate=OUT/"textures"/Path(old).name
    if candidate.is_file(): c.setAttr(node+".fileTextureName",str(candidate),type="string")
panels=c.getPanel(type="modelPanel") or []
if not panels: raise RuntimeError("A Maya GUI model panel is required.")
panel=panels[0]; c.setFocus(panel)
c.select(clear=True)
c.modelEditor(panel,edit=True,rendererName="vp2Renderer",displayAppearance="smoothShaded",
              displayTextures=True,grid=False,headsUpDisplay=False,wireframeOnShaded=False,
              locators=False,lights=False,cameras=False)
try:
    c.modelEditor(panel,edit=True,displayLights="all",shadows=True,ssaoEnable=True)
except (RuntimeError,TypeError):
    c.modelEditor(panel,edit=True,displayLights="default")
dest=OUT/"viewport-previews"; dest.mkdir(exist_ok=True)
roof=c.getAttr("GRP_CEILING.visibility")
results=[]
try:
    for i,cam in enumerate(["CAM_Entrance","CAM_InteriorWide","CAM_KeyExhibit","CAM_TopStructure","CAM_Digital"],1):
        c.setAttr("GRP_CEILING.visibility",False if cam=="CAM_TopStructure" else roof)
        c.modelEditor(panel,edit=True,camera=cam)
        c.refresh(force=True)
        path=dest/("%02d-%s.png"%(i,cam))
        c.playblast(frame=1,format="image",compression="png",completeFilename=str(path),
                    forceOverwrite=True,percent=100,widthHeight=(1920,1080),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError("Preview was not produced: "+str(path))
        results.append({"camera":cam,"path":str(path.relative_to(OUT)),"bytes":path.stat().st_size})
finally:
    c.setAttr("GRP_CEILING.visibility",roof)
(OUT/"reports"/"viewport-previews.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
print("Maya Viewport 2.0 preview files:",len(results))
