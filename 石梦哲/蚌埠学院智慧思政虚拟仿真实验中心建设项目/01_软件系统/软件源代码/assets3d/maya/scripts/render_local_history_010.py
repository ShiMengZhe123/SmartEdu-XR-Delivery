"""Capture the official 010 Maya scene with stable preview paths."""

from pathlib import Path
import traceback

import maya.cmds as c

from maya_review_center import open_scene, set_camera, visible_model_panel
from build_final_report_helpers import save_json
from maya_review_center import read

ROOT=Path(__file__).resolve().parents[3]
FOLDER=ROOT/"delivery/3d/final/SE-SCENE-010"
FILES={
    "CAM_Entrance":"01_入口效果图.png","CAM_InteriorWide":"02_室内广角效果图.png",
    "CAM_KeyExhibit":"03_重点展区效果图.png","CAM_FeatureExhibit":"04_特色展品效果图.png",
    "CAM_Digital":"05_数字互动区效果图.png","CAM_TopStructure":"06_整体建筑俯视图.png",
    "CAM_LH_detail":"07_精细展品特写.png","CAM_LH_farm":"08_农耕文明展区.png",
    "CAM_LH_boats":"09_舟船桥梁展区.png","CAM_LH_city":"10_城市发展展区.png",
    "CAM_LH_folk":"11_非遗民俗展区.png","CAM_LH_practice":"12_互动实践教学区.png",
    "CAM_LH_guide":"13_讲解员动作特写.png","CAM_LH_walk":"14_主通道步行视角.png",
}


def capture():
    data=read(FOLDER/"reports/animation-manifest.json")
    entry={"id":data["scene_id"],"path":FOLDER,"source":FOLDER/data["model"]["file"],
           "cameras":[cam["name"] for cam in data["cameras"]]}
    textures=open_scene(entry,"CAM_Entrance",interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    panel=visible_model_panel()
    previews=[]
    for camera in data["cameras"]:
        name=camera["name"]
        set_camera(name,panel)
        if name=="CAM_Entrance":
            c.modelEditor(panel,edit=True,useDefaultMaterial=False,displayTextures=True,displayLights="default")
            texture="LH_SignTexture_entry.fileTextureName"
            saved=c.getAttr(texture)
            c.setAttr(texture,"",type="string")
            c.setAttr(texture,saved,type="string")
        frame=827 if name=="CAM_LH_guide" else 1
        c.currentTime(frame,update=True)
        c.refresh(force=True)
        path=FOLDER/"viewport-previews"/FILES[name]
        c.playblast(frame=frame,format="image",compression="png",completeFilename=str(path),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not path.is_file() or path.stat().st_size<15_000:
            raise ValueError(f"Missing viewport frame {path}")
        previews.append({"camera":name,"label":camera["title"],"path":path.relative_to(FOLDER).as_posix(),
                         "bytes":path.stat().st_size,"frame":frame})
    save_json(FOLDER/"reports/viewport-manifest.json",{"maya":c.about(version=True),"renderer":"Viewport 2.0",
        "textures":len(textures["resolved"]),"joints":len(c.ls("PHGuide:*",type="joint")),"previews":previews})


def run():
    try:
        capture()
    except Exception:
        Path("D:/PycharmProjects/SmartEdu-010-Work/maya-render-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        c.quit(force=True,exitCode=1)
    c.quit(force=True,exitCode=0)
