"""Capture the actual final candidates and exhibit closeups in Maya Viewport 2.0."""
from __future__ import annotations

from pathlib import Path
import os
import traceback

import maya.cmds as c
import maya.mel as mel

from maya_review_center import configure_viewport, open_scene, read, visible_model_panel
from render_advanced_scene_views import capture
from build_final_report_helpers import aim_camera, save_json

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = ROOT / ".runtime/final-polish"


def closeup(folder, manifest, state):
    panel=visible_model_panel()
    item=manifest["final_art"]["feature_bounds"]
    x,y,z=item["center"]
    width,height,depth=item["extent"]
    edge=max(width,depth,height,.9)
    waypoint=(x+.25*edge,y+.32*edge+.32,z+.98*edge+.52)
    if manifest["scene_id"] == "SE-SCENE-008":
        waypoint=(4.25,2.65,-3.22)
        x,y,z=(.35,1.85,-8.10)
    camera,_=c.camera(name="SmartEduFinalPreview",focalLength=34)
    aim_camera(camera,waypoint,(x,y,z))
    c.modelEditor(panel,edit=True,camera=camera)
    configure_viewport(panel)
    c.currentTime(1,update=True)
    c.refresh(force=True)
    path=folder/"viewport-previews"/"07_精细展品特写.png"
    c.playblast(frame=1,format="image",compression="png",completeFilename=str(path),
                forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                showOrnaments=False,offScreen=True,quality=100)
    c.delete(camera)
    if not path.is_file() or path.stat().st_size<10000:
        raise ValueError(path)
    state["previews"].append({"camera":"SmartEduFinalPreview","label":"精细展品特写",
        "path":path.relative_to(folder).as_posix(),"bytes":path.stat().st_size})



def capture_fbx_reference(folder, manifest):
    c.file(new=True,force=True)
    c.currentUnit(linear="m",time="film")
    c.loadPlugin("fbxmaya",quiet=True)
    fbx=folder/manifest["full_fbx"]
    mel.eval(f'FBXImport -f "{fbx.as_posix()}";')
    for node in c.ls(type="file") or []:
        value=c.getAttr(node+".fileTextureName")
        if value:
            root=folder/"textures"/Path(value).name
            if root.is_file():
                c.setAttr(node+".fileTextureName",root.as_posix(),type="string")
    view=next(x for x in manifest["cameras"] if x["name"]=="CAM_InteriorWide")
    camera,_=c.camera(name="FBXReviewComparison",focalLength=view.get("focal_length",24))
    aim_camera(camera,view["position"],view["target"])
    panel=visible_model_panel()
    c.modelEditor(panel,edit=True,camera=camera)
    configure_viewport(panel)
    c.modelEditor(panel,edit=True,displayLights="default")
    c.refresh(force=True)
    target=SCRATCH/"fbx"/(manifest["scene_id"]+".png")
    target.parent.mkdir(exist_ok=True)
    c.playblast(frame=1,format="image",compression="png",completeFilename=str(target),
                forceOverwrite=True,percent=100,widthHeight=(1280,720),viewer=False,
                showOrnaments=False,offScreen=True,quality=95)
    if not target.is_file() or target.stat().st_size<10000:
        raise ValueError(f"No FBX visual evidence: {target}")
    return target

def run():
    result={}
    codes=set(os.environ.get("SMARTEDU_FINAL_CODES","").split())
    for folder in sorted((ROOT/"delivery/3d/final").glob("SE-SCENE-*")):
        if codes and folder.name[-3:] not in codes:
            continue
        try:
            manifest=read(folder/"reports/animation-manifest.json")
            capture(folder)
            out=folder/"reports/viewport-manifest.json"
            views=read(out)
            closeup(folder,manifest,views)
            save_json(out,views)
            reference=capture_fbx_reference(folder,manifest)
            result[folder.name]={"views":len(views["previews"]),"textures":views["textures"],
                                 "fbx_comparison":reference.name}
        except Exception:
            result[folder.name]={"error":traceback.format_exc()}
        save_json(SCRATCH/"maya-views.json",result)
    if not codes:
        row=next(x for x in __import__("maya_review_center").scene_records() if x["id"]=="SE-DIGITAL-HUMAN-001")
        result[row["id"]]=open_scene(row,interactive=False)
        result[row["id"]]["joints"]=len(c.ls(type="joint"))
        save_json(SCRATCH/"maya-views.json",result)
    c.quit(force=True,exitCode=int(any("error" in x for x in result.values())))
