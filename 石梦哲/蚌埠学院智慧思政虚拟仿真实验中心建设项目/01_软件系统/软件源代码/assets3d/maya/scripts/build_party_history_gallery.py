"""Author the 001 expansion from the verified recovery copy of its current master."""

import argparse
import copy
import json
from pathlib import Path
import shutil
import subprocess

import maya.standalone
import maya.cmds as c

from advanced_glb_animation import inspect, install_clips, read_glb
from advanced_motion_geometry import Exhibit
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import BASE, CONVERTER, ROOT, animation_audit, digest, process_materials, read, read_track_map, reopen_fbx, write
from party_history_gallery import GALLERIES, create_cameras, expand, place_exhibit_views
from party_history_guide import build_guide
from stabilize_party_history import fix_glass, repair

ID = "SE-SCENE-001"
FINAL = BASE / "final" / ID
SOURCE = Path("model-source") / f"{ID}-Final.ma"
SIGN = "party_history_entrance.png"


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--before", required=True, type=Path)
    cli.add_argument("--stage", required=True, type=Path)
    a = cli.parse_args()
    stage = a.stage.resolve()
    if not stage.is_relative_to(ROOT / ".runtime") or a.before.resolve().drive != ROOT.drive:
        raise ValueError("Stage and recovery copy must be on the project drive")
    for directory in ("model-source","fbx","glb","reports","中文独立模型"):
        (stage/directory).mkdir(parents=True,exist_ok=True)
    before = a.before.resolve()
    prior = read(before/"reports/animation-manifest.json")
    if digest(before/SOURCE) != prior["model"]["sha256"]:
        raise ValueError("Invalid base Maya master")
    c.loadPlugin("fbxmaya",quiet=True)
    c.file((before/SOURCE).as_posix(),open=True,force=True,prompt=False)
    exhibit = Exhibit("001")
    info = {x["id"]:x for x in prior["clips"]}
    old_glb,_ = read_glb(before/prior["runtime_glb"])
    read_track_map(exhibit,old_glb,info)
    assets, objects, barriers, moved = expand(exhibit,FINAL/"textures"/SIGN)
    cameras = create_cameras()
    c.currentTime(1,update=True)
    # The parked entrance doors start clear. The named clip closes and opens both leaves.
    exhibit.begin("entrance_glass_door",631,727)
    for side,name in ((1,"PH_DoorLeft"),(-1,"PH_DoorRight")):
        exhibit.track(name,"translateX",[0,side*.72,side*.72,0],fractions=(0,.24,.75,1))
    info["entrance_glass_door"] = {
        "id":"entrance_glass_door","title":"自动玻璃门","asset_id":"entrance-glass-door","asset_title":"入口自动玻璃门",
        "hotspot_id":"ph-entry","start_frame":631,"end_frame":727,"duration_seconds":4,"loop":False,
        "shared":False,"collision_nodes":["PH_DoorLeft","PH_DoorRight"],
        "teaching":"观察双扇门在导轨中的滑动和开启位置。",
        "steps":["靠近入口触发门扇演示","在动画面板查看导轨和门扇"],
        "focus":{"position":[0,1.68,21.5],"target":[0,1.6,17.98]},
    }
    for key in ("book_page_turn", "document_cabinet_open"):
        clip=info[key]
        if key=="book_page_turn":
            clip["focus"]={"position":[-3.5,1.6,15.5],"target":[-5.35,.71,13.5]}
    guide, guide_clips = build_guide(exhibit, BASE/"SE-DIGITAL-HUMAN-001/model-source/SE-DIGITAL-HUMAN-001.ma")
    info.update(guide_clips)
    assets["数字人_本地技术讲解员"] = guide
    stability = repair()
    c.playbackOptions(minTime=1,maxTime=1121,animationStartTime=1,animationEndTime=1121)
    c.currentTime(1,update=True)
    c.select(clear=True)
    c.file(rename=(stage/SOURCE).as_posix())
    c.file(save=True,type="mayaAscii")
    guide_source = stage/"model-source"/"SE-SCENE-001-Guide.ma"
    c.select(guide,replace=True)
    c.file(guide_source.as_posix(), type="mayaAscii", exportSelected=True, force=True)

    baked,rest=samples(exhibit)
    write(stage/"reports/maya-motion-samples.json",animation_audit(baked))
    runtime_fbx=stage/"fbx"/f"{ID}-Final-Full.fbx"
    geom=c.ls("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE",long=True,type="transform")
    export_fbx(runtime_fbx,geom,exhibit.clips)
    old_parts={"open-book":"ASSET_OPEN_BOOK","zone-history":"GRP_ZONE_HISTORY",
               "V3_BookCase":"ASSET_V3_BOOKCASE","V3_ScrollCase":"ASSET_V3_SCROLLCASE","digital-console":"ASSET_DIGITAL_CONSOLE"}
    split=[{"file":runtime_fbx,"key":"Full","takes":list(info)}]
    for item in prior["split_fbx"]:
        key=item["key"]
        if key=="Full":
            continue
        scope=old_parts.get(key,"GRP_"+key.upper())
        path=stage/item["file"]
        mapping={clip:exhibit.clips[clip] for clip in item["takes"]}
        export_fbx(path,[exhibit.lookup(scope)],mapping)
        split.append({"file":path,"key":key,"takes":list(mapping)})
    independent=[]
    for label,node in assets.items():
        path=stage/"中文独立模型"/f"{label}.fbx"
        is_door=label=="入口系统_自动玻璃门"
        keys = ("entrance_glass_door",) if is_door else tuple(guide_clips) if node==guide else ()
        mapping={key:exhibit.clips[key] for key in keys}
        temporary=stage/f"asset-{len(independent):02d}.fbx"
        export_fbx(temporary,[node],mapping)
        temporary.replace(path)
        independent.append({"file":path,"key":node.rsplit("|",1)[-1],"label":label,"takes":list(mapping)})

    raw=stage/"raw.glb"
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals",
                    "missing","--input",str(runtime_fbx),"--output",str(raw.with_suffix(""))],check=True)
    proof=install_clips(raw,baked,rest)
    desktop=stage/prior["runtime_glb"]
    corrections=process_materials(raw,desktop)
    stability["glass"]=fix_glass(desktop)
    corrections.update(sha256=digest(desktop),bytes=desktop.stat().st_size,glass=stability["glass"])
    guide_path=next(item["file"] for item in independent if item["key"]=="ADV_PHGuide")
    guide_fbx=stage/"guide.fbx"
    shutil.copy2(guide_path,guide_fbx)
    guide_glb=stage/"glb"/"SE-SCENE-001-Guide.glb"
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals",
                    "missing","--input",str(guide_fbx),"--output",str(guide_glb.with_suffix(""))],check=True)
    install_clips(guide_glb,{key:baked[key] for key in guide_clips},rest)
    assert set(inspect(guide_glb)["animations"])==set(guide_clips)
    mobile=stage/prior["mobile"]["file"]
    result=subprocess.run([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                           "--mobile",str(desktop),str(mobile)],check=True,capture_output=True,text=True)
    runtime=inspect(desktop)
    assert runtime["animations"]==inspect(mobile)["animations"] and set(runtime["animations"])==set(info)
    validation=[]
    for item in split + independent:
        path=item["file"]
        if item in independent:
            # The Autodesk MEL importer is reliable with an ASCII scratch filename.
            temp=stage/"independent-reimport.fbx"
            shutil.copy2(path,temp)
            actual=reopen_fbx(temp,item["takes"])
        else:
            actual=reopen_fbx(path,item["takes"])
        item.update(file=path.relative_to(stage).as_posix(),sha256=digest(path),bytes=path.stat().st_size)
        validation.append({"file":item["file"],**actual})
    write(stage/"reports/fbx-verification.json",{"passed":len(validation),"results":validation})
    write(stage/"reports/material-review.json",corrections)
    manifest=copy.deepcopy(prior)
    center,extent=([0,1.19,-25.4],[3.76,1.5,1.85])
    manifest.update(model={"file":SOURCE.as_posix(),"sha256":digest(stage/SOURCE),"bytes":(stage/SOURCE).stat().st_size},
                    full_fbx=runtime_fbx.relative_to(stage).as_posix(),split_fbx=split,clips=list(info.values()),
                    independent_fbx=independent,cameras=cameras,runtime_sha256=digest(desktop),glb_validation=runtime,
                    mobile={**json.loads(result.stdout),"file":prior["mobile"]["file"],"sha256":digest(mobile)},
                    motion_validation=proof,fbx_reimport=validation[0],
                    guide={"maya":guide_source.relative_to(stage).as_posix(),
                           "maya_sha256":digest(guide_source),"glb":guide_glb.relative_to(stage).as_posix(),
                           "glb_sha256":digest(guide_glb),"clips":list(guide_clips),"quality":"本地技术讲解员"},
                    final_art={"featured_object":"PH_CentralBook","feature_bounds":{"center":center,"extent":extent}},
                    footprint={"previous_m2":864,"annex_m2":576,"gross_m2":1440,"width_m":24,"depth_m":60},
                    teaching_exhibits=len(objects),relocated_legacy_boards=moved)
    write(stage/"reports/animation-manifest.json",manifest)
    base_manifest=read(BASE/"SE-SCENE-001-V3-candidate-05/reports/asset-manifest.json")
    remove={"COL_North","COL_FoyerFeature","COL_OpenBook"}
    colliders=[x for x in base_manifest["collision_proxies"] if x["name"] not in remove]+barriers
    place_exhibit_views(objects, colliders)
    galleries=[{"id":key,"label":title,"arrival":[x,z],"position":eye,"target":target}
               for key,title,(x,z),eye,target in GALLERIES]
    write(stage/"reports/party-history-gallery.json",{"galleries":galleries,"exhibits":objects,"collision_proxies":colliders,
                                                     "boards":stability["boards"]})
    write(stage/"reports/visual-stability.json",stability)
    print(f"{ID}: {len(objects)} teaching exhibits, {len(independent)} Chinese FBXs, {len(validation)} reimports",flush=True)


if __name__ == "__main__":
    maya.standalone.initialize()
    try:
        main()
    finally:
        maya.standalone.uninitialize()
