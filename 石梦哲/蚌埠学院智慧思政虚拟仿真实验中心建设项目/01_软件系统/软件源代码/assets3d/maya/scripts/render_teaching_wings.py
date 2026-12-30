"""Capture the three installed teaching wings using Maya Viewport 2.0."""
import os
from pathlib import Path
import traceback

import maya.cmds as c
from build_final_report_helpers import save_json
from maya_review_center import open_scene, read, set_camera, visible_model_panel

ROOT=Path(__file__).resolve().parents[3]
STABLE={
    "CAM_Entrance":"01_入口效果图.png","CAM_InteriorWide":"02_室内广角效果图.png",
    "CAM_KeyExhibit":"03_重点展区效果图.png","CAM_FeatureExhibit":"04_特色展品效果图.png",
    "CAM_Digital":"05_数字互动区效果图.png","CAM_TopStructure":"06_整体建筑俯视图.png",
    "CAM_Wing_Detail":"07_精细展品特写.png",
}


def capture(code):
    folder=ROOT/"delivery/3d/final"/f"SE-SCENE-{code}"
    data=read(folder/"reports/animation-manifest.json")
    cameras=data["cameras"]
    entry={"id":data["scene_id"],"path":folder,"source":folder/data["model"]["file"],
           "cameras":[row["name"] for row in cameras]}
    textures=open_scene(entry,"CAM_Entrance",interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    panel=visible_model_panel()
    previews=[]
    for row in cameras:
        name=row["name"]
        set_camera(name,panel)
        c.modelEditor(panel,edit=True,useDefaultMaterial=False,displayTextures=True,displayLights="default")
        c.currentTime(1,update=True)
        c.refresh(force=True)
        target=folder/"viewport-previews"/STABLE.get(name,row["title"]+".png")
        c.playblast(frame=1,format="image",compression="png",completeFilename=target.as_posix(),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not target.is_file() or target.stat().st_size<10000:
            raise ValueError(target)
        previews.append({"camera":name,"label":row["title"],"path":target.relative_to(folder).as_posix(),
                         "bytes":target.stat().st_size,"frame":1})
    save_json(folder/"reports/viewport-manifest.json",{"maya":c.about(version=True),"renderer":"Viewport 2.0",
              "textures":len(textures["resolved"]),"previews":previews})


def run():
    work=Path(os.environ["SMARTEDU_WING_WORK"])
    results={}
    for code in os.environ.get("SMARTEDU_WING_CODES","002 003 004").split():
        try:
            capture(code)
            results[code]=True
        except Exception:
            results[code]=traceback.format_exc()
    save_json(work/"maya-viewport.json",results)
    c.quit(force=True,exitCode=int(any(row is not True for row in results.values())))
