"""Render six advanced scene stills per editable Maya master in Viewport 2.0."""
from pathlib import Path
import json
import os
import traceback

import maya.cmds as c

from maya_review_center import VIEWS, open_scene, set_camera, visible_model_panel

ROOT = Path(__file__).resolve().parents[3]


def capture(folder):
    manifest=json.loads((folder/"reports/animation-manifest.json").read_text(encoding="utf-8"))
    record={"id":manifest["scene_id"],"path":folder,"source":folder/manifest["model"]["file"],
            "cameras":[row["name"] for row in manifest["cameras"]]}
    textures=open_scene(record,interactive=False)
    if textures["missing"]:
        raise ValueError(textures["missing"])
    c.currentTime(1,update=True)
    panel=visible_model_panel()
    previews=[]
    for camera,(label,filename) in VIEWS.items():
        set_camera(camera,panel)
        path=folder/"viewport-previews"/filename
        c.refresh(force=True)
        c.playblast(frame=1,format="image",compression="png",completeFilename=str(path),
                    forceOverwrite=True,percent=100,widthHeight=(1600,900),viewer=False,
                    showOrnaments=False,offScreen=True,quality=100)
        if not path.is_file() or path.stat().st_size<10000:
            raise ValueError(f"Missing viewport image: {path}")
        previews.append({"camera":camera,"label":label,"path":path.relative_to(folder).as_posix(),
                         "bytes":path.stat().st_size})
    set_camera(record["cameras"][0],panel)
    motion=manifest["clips"][0]
    c.currentTime((motion["start_frame"]+motion["end_frame"])//2,update=True)
    c.refresh(force=True)
    c.currentTime(1,update=True)
    report={"maya":c.about(version=True),"renderer":c.modelEditor(panel,q=True,rendererName=True),
            "textures":len(textures["resolved"]),"previews":previews,
            "timeline_sample":{"clip":motion["id"],"keyed_curves":len(c.ls(type="animCurve") or [])}}
    (folder/"reports/viewport-manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")


def run():
    base=ROOT/"delivery/3d/advanced"
    report={}
    scenes=os.getenv("SMARTEDU_ADVANCED_SCENES","").split()
    for folder in sorted(base.glob("SE-SCENE-*")):
        if scenes and folder.name[-3:] not in scenes:
            continue
        try:
            capture(folder)
            report[folder.name]="pass"
        except Exception:
            report[folder.name]=traceback.format_exc()
    (ROOT/".runtime/advanced/gui-views.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    c.quit(force=True,exitCode=int(any(value!="pass" for value in report.values())))
