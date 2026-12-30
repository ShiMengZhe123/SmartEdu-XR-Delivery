"""Render the current 009 master in Maya Viewport 2.0."""

from pathlib import Path
import os
import traceback

import maya.cmds as c
from maya_review_center import open_scene, read, set_camera, visible_model_panel
from build_final_report_helpers import save_json

ROOT=Path(__file__).resolve().parents[3]
FOLDER=ROOT/"delivery/3d/final/SE-SCENE-009"
STABLE_NAMES={
    "CAM_Entrance":"01_入口效果图.png","CAM_InteriorWide":"02_室内广角效果图.png",
    "CAM_KeyExhibit":"03_重点展区效果图.png","CAM_FeatureExhibit":"04_特色展品效果图.png",
    "CAM_Digital":"05_数字互动区效果图.png","CAM_TopStructure":"06_整体建筑俯视图.png",
    "CAM_RV_detail":"07_精细展品特写.png",
}


def capture():
    data=read(FOLDER/"reports/animation-manifest.json")
    entry={"id":data["scene_id"],"path":FOLDER,"source":FOLDER/data["model"]["file"],
           "cameras":[camera["name"] for camera in data["cameras"]]}
    textures=open_scene(entry,"CAM_Entrance",interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    panel=visible_model_panel()
    previews=[]
    group={"CAM_RV_role1":"rv_guide_welcome","CAM_RV_role2":"rv_tech_point","CAM_RV_role3":"rv_resident_speak"}
    clips={item["id"]:item for item in data["clips"]}
    for index,camera in enumerate(data["cameras"],8):
        name=camera["name"]
        set_camera(name,panel)
        if name not in {"CAM_InteriorWide","CAM_RV_walk"}:
            c.modelEditor(panel,edit=True,useDefaultMaterial=False,displayTextures=True,displayLights="default")
        if name=="CAM_Entrance":
            attr="LH_SignTexture_entry.fileTextureName"
            value=c.getAttr(attr)
            c.setAttr(attr,"",type="string")
            c.setAttr(attr,value,type="string")
        pose=clips.get(group.get(name))
        frame=(pose["start_frame"]+pose["end_frame"])//2 if pose else 1
        c.currentTime(frame,update=True)
        c.refresh(force=True)
        file=FOLDER/"viewport-previews"/STABLE_NAMES.get(name,f"{index:02d}_{camera['title']}.png")
        c.playblast(frame=frame,format="image",compression="png",completeFilename=str(file),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not file.is_file() or file.stat().st_size<15_000:
            raise ValueError(file)
        previews.append({"camera":name,"label":camera["title"],"path":file.relative_to(FOLDER).as_posix(),
                         "bytes":file.stat().st_size,"frame":frame})
    save_json(FOLDER/"reports/viewport-manifest.json",{"maya":c.about(version=True),"renderer":"Viewport 2.0",
        "textures":len(textures["resolved"]),"joints":len(c.ls("PHGuide*:*",type="joint")),"previews":previews})


def run():
    try:
        capture()
    except Exception:
        output=Path(os.environ["SMARTEDU_RURAL_WORK"])/"maya-render-error.txt"
        output.write_text(traceback.format_exc(),encoding="utf-8")
        c.quit(force=True,exitCode=1)
    c.quit(force=True,exitCode=0)
