"""Capture the formal 008 classroom cameras in Maya Viewport 2.0."""

import os
from pathlib import Path
import traceback

import maya.cmds as c

from build_final_report_helpers import save_json
from maya_review_center import open_scene, read, set_camera, visible_model_panel

ROOT=Path(__file__).resolve().parents[3]
FOLDER=ROOT/"delivery/3d/final/SE-SCENE-008"
FILENAMES={
    "CAM_Entrance":"01_入口效果图.png","CAM_InteriorWide":"02_室内广角效果图.png",
    "CAM_KeyExhibit":"03_重点展区效果图.png","CAM_FeatureExhibit":"04_特色展品效果图.png",
    "CAM_Digital":"05_数字互动区效果图.png","CAM_TopStructure":"06_整体建筑俯视图.png",
    "CAM_Classroom_practice":"07_精细展品特写.png",
}


def capture():
    manifest=read(FOLDER/"reports/animation-manifest.json")
    entry={"id":manifest["scene_id"],"path":FOLDER,"source":FOLDER/manifest["model"]["file"],
           "cameras":[camera["name"] for camera in manifest["cameras"]]}
    textures=open_scene(entry,"CAM_Entrance",interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    panel=visible_model_panel()
    c.ogs(reset=True)
    c.refresh(force=True)
    seats=c.ls("StudentSeat_??_??",type="transform")
    if len(seats)!=40:
        raise ValueError(f"Expected 40 seats, found {len(seats)}")
    rows=[]
    for camera in manifest["cameras"]:
        name=camera["name"]
        set_camera(name,panel)
        c.modelEditor(panel,edit=True,useDefaultMaterial=False,displayTextures=True,displayLights="default")
        c.currentTime(1,update=True)
        c.refresh(force=True)
        path=FOLDER/"viewport-previews"/FILENAMES.get(name,camera["title"]+".png")
        c.playblast(frame=1,format="image",compression="png",completeFilename=path.as_posix(),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not path.is_file() or path.stat().st_size<10000:
            raise ValueError(path)
        rows.append({"camera":name,"label":camera["title"],"path":path.relative_to(FOLDER).as_posix(),
                     "bytes":path.stat().st_size,"frame":1})
    save_json(FOLDER/"reports/viewport-manifest.json",{"maya":c.about(version=True),"renderer":"Viewport 2.0",
              "textures":len(textures["resolved"]),"seats":len(seats),"previews":rows})


def run():
    try:
        capture()
    except Exception:
        Path(os.environ["SMARTEDU_CLASSROOM_SCRATCH"],"render-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        c.quit(force=True,exitCode=1)
    c.quit(force=True,exitCode=0)
