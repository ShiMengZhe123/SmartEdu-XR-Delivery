"""Capture 001 directly in the installed Maya Viewport 2.0."""

import json
from pathlib import Path
import traceback

import maya.cmds as c

from maya_review_center import open_scene, set_camera, visible_model_panel

ROOT = Path(__file__).resolve().parents[3]
GALLERY = ROOT / "delivery/3d/final/SE-SCENE-001"


def run():
    try:
        capture()
    except Exception:
        (ROOT/".runtime/001-renewal/viewport-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        c.quit(force=True,exitCode=1)
    c.quit(force=True,exitCode=0)


def capture():
    manifest=json.loads((GALLERY/"reports/animation-manifest.json").read_text(encoding="utf-8"))
    record={"id":manifest["scene_id"],"path":GALLERY,"source":GALLERY/manifest["model"]["file"],
            "cameras":[row["name"] for row in manifest["cameras"]]}
    textures=open_scene(record,"CAM_Entrance",interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    panel=visible_model_panel()
    output=GALLERY/"viewport-previews"
    previews=[]
    for index, camera in enumerate(manifest["cameras"], 1):
        path=output/f"{index+7:02d}_{camera['title']}.png"
        set_camera(camera["name"],panel)
        frame=831 if camera["name"]=="CAM_PH_avatar" else 1
        c.currentTime(frame,update=True)
        c.refresh(force=True)
        c.playblast(frame=frame,format="image",compression="png",completeFilename=str(path),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if path.stat().st_size<10000:
            raise ValueError(path)
        previews.append({"camera":camera["name"],"label":camera["title"],"path":path.relative_to(GALLERY).as_posix(),
                         "frame":frame,"bytes":path.stat().st_size})
    stats={"maya":c.about(version=True),"renderer":c.modelEditor(panel,q=True,rendererName=True),
           "textures":len(textures["resolved"]),"previews":previews,"guide_joints":len(c.ls("PHGuide:*",type="joint")),
           "guide_meshes":len(c.ls("PHGuide:*",type="mesh")),"keyed_curves":len(c.ls(type="animCurve") or [])}
    (GALLERY/"reports/viewport-manifest.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
