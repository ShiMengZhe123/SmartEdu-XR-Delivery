"""Extend the three formal Maya masters and validate their synchronized assets."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

import maya.cmds as c

from advanced_glb_animation import inspect, install_clips, read_glb
from advanced_motion_geometry import Exhibit, short
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import (
    CONVERTER, ROOT, animation_audit, digest, process_materials, read, read_track_map, reopen_fbx, write,
)
from build_local_history_010 import board_anchors, polish_glass
from party_history_guide import build_guide
from teaching_wings_002_004 import TeachingWing, blocked
from workshop_wings_005_007 import DETAIL, GUIDE_NOTES, WorkshopWing

EXPECTED_ZONES = {"002":12,"003":12,"004":14,"005":15,"006":14,"007":12}

GUIDES = {
    "002": ("纪念馆讲解员", (3.9,.005,13.67), 176, (.43,.32,.24),
            "先观察档案的出处和形成时间，再到通信展项看电报键的工作顺序。"),
    "003": ("精神谱系讲解员", (3.75,.005,11.73), 172, (.47,.22,.24),
            "中央装置可打开专题地图和图文。可带着一个问题前往两个专题比较。"),
    "004": ("成就馆讲解员", (3.83,.005,11.74), 174, (.19,.39,.49),
            "可在年代生活区比较器物，在贸易区观察货箱起升、平移和落位。"),
}


def guide(room, clips):
    title, at, angle, color, description = (GUIDES | GUIDE_NOTES)[room.code]
    x, _, z = at
    view = [x + .85, 1.60, z+2.65]
    tag = "WingGuide" + room.code
    prefix = "wing_" + room.code + "_guide"
    rig = ROOT/"delivery/3d/SE-DIGITAL-HUMAN-001/model-source/SE-DIGITAL-HUMAN-001.ma"
    root, animations = build_guide(
        room.e, rig, location=at, angle=angle, tag=tag, jacket=("Jacket"+room.code,color,0),
        prefix=prefix, offset=max(row["end_frame"] for row in clips.values())+24-736,
    )
    room.record("guide",title,"entry",root,description,view,kind="guide",
                anchorNode=tag+":DH_chest",motion=prefix+"_welcome")
    room.assets[-1]["source"]="项目已有可编辑技术角色，讲解内容为本馆参观提示。"
    for row in animations.values():
        row.update(asset_id="wg-guide",asset_title=title,hotspot_id="wg-guide",
                   focus={"position":view,"target":[x,1.25,z]},teaching=description)
    clips.update(animations)
    room.exports.append((root,"数字人_"+title,"guide"))
    return root


def describe(path, stage):
    return {"file":path.relative_to(stage).as_posix(),"sha256":digest(path),"bytes":path.stat().st_size}


def build(code, stage, origin):
    folder=ROOT/"delivery/3d/final"/f"SE-SCENE-{code}"
    prior=read(origin/"reports/animation-manifest.json")
    source=origin/prior["model"]["file"]
    if digest(source)!=prior["model"]["sha256"]:
        raise ValueError("Master digest differs from baseline.")
    for directory in ("model-source","textures","reports","fbx","glb","中文独立模型"):
        (stage/directory).mkdir(parents=True,exist_ok=False)
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(source.as_posix(),open=True,force=True,prompt=False)
    c.currentTime(1,update=True)
    exhibit=Exhibit(code)
    room_type = WorkshopWing if code in DETAIL else TeachingWing
    room=room_type(exhibit,stage/"textures",code)
    signs=[("entry",room.title),*((key,title) for key,title,_ in room.rooms)]
    subprocess.run([str(ROOT/".venv/Scripts/python.exe"),str(Path(__file__).with_name("teaching_wings_signs.py")),
                    str(stage/"textures"),code,json.dumps(signs,ensure_ascii=True)],check=True)
    old=read(ROOT/"delivery/3d"/f"SE-SCENE-{code}-V3-candidate/reports/asset-manifest.json")
    clips={item["id"]:item for item in prior["clips"]}
    original,_=read_glb(origin/prior["runtime_glb"])
    read_track_map(exhibit,original,clips)
    room.shell()
    room.entrance()
    room.build_rooms()
    boxes=[row for row in old["collision_proxies"] if not row["name"].startswith("COL_NorthWall")]
    boxes.extend(room.obstacles)
    room.existing(boxes)
    room.bake(clips)
    guide_root = guide(room, clips)
    assert len(room.zones)==EXPECTED_ZONES[code], len(room.zones)
    for zone in room.zones:
        if blocked(zone["position"],boxes):
            x,y,z=zone["position"]
            point=next(([x+dx,y,z+dz] for dx,dz in ((0,.8),(0,-.8),(-.85,0),(.85,0),(0,1.4))
                        if not blocked([x+dx,y,z+dz],boxes)),None)
            if point is None:
                raise ValueError(zone)
            zone.update(position=point,arrival=point[::2])
    cameras=[]
    camera_aliases={"entry":"CAM_Entrance",room.rooms[0][0]:"CAM_KeyExhibit",
                    room.rooms[2][0]:"CAM_FeatureExhibit",room.rooms[-1][0]:"CAM_Digital",
                    room.original[0][2]:"CAM_InteriorWide"}
    for zone in room.zones:
        name=camera_aliases.get(zone["id"],"CAM_Wing_"+zone["id"])
        if not c.objExists(name):
            c.parent(c.rename(c.camera()[0],name),"GRP_CAMERAS")
        room.camera(name,zone["label"],zone["position"],zone["target"],25,cameras)
    room.camera("CAM_TopStructure","原馆及北翼俯视",(54,83,80),(0,0,(room.end+room.depth/2)/2),28,cameras)
    shape=c.listRelatives("CAM_TopStructure",shapes=True,type="camera")[0]
    c.setAttr(shape+".farClipPlane",230)
    if not c.objExists("CAM_Wing_Detail"):
        c.parent(c.rename(c.camera()[0],"CAM_Wing_Detail"),"GRP_CAMERAS")
    target=next(item for item in room.assets if item["id"]==({"002":"signals","003":"science","004":"trade"} | DETAIL)[code])
    x,y,z=target["anchor"]
    room.camera("CAM_Wing_Detail",target["title"]+"特写",(x+.85,2.14,z+3.39),[x,y,z],31,cameras)

    face = room.assets[-1]
    c.parent(c.rename(c.camera()[0],"CAM_Wing_Guide"),"GRP_CAMERAS")
    room.camera("CAM_Wing_Guide",face["title"],face["view"],clips[face["motion"]]["focus"]["target"],40,cameras)

    texpaths={}
    for node in c.ls(f"LH_SignTexture_{code}*",type="file"):
        plug=node+".fileTextureName"
        texpaths[plug]=c.getAttr(plug)
        c.setAttr(plug,(folder/"textures"/Path(texpaths[plug]).name).as_posix(),type="string")
    saved=stage/prior["model"]["file"]
    c.playbackOptions(minTime=1,maxTime=max(item["end_frame"] for item in clips.values()))
    c.currentTime(1,update=True)
    c.select(clear=True)
    c.file(rename=saved.as_posix())
    c.file(save=True,type="mayaAscii")
    standalone = stage/"model-source"/f"SE-SCENE-{code}-Guide.ma"
    c.select(guide_root,replace=True)
    c.file(standalone.as_posix(),type="mayaAscii",exportSelected=True,force=True)
    for plug,value in texpaths.items():
        c.setAttr(plug,value,type="string")
    baked,rest=samples(exhibit)
    write(stage/"reports/maya-motion-samples.json",animation_audit(baked))

    def export(path, nodes, names):
        export_fbx(path,c.ls(*nodes,long=True,type="transform"),
                   {name:exhibit.clips[name] for name in names},animation=bool(names))

    all_geo=("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE")
    groups={"Full":all_geo,"Architecture":("GRP_ARCHITECTURE",),"Exhibition":("GRP_EXHIBITION",)}
    checked=[]
    for item in prior["split_fbx"]:
        key=item["key"]
        names=list(clips) if key=="Full" else item["takes"]
        path=stage/item["file"]
        export(path,groups.get(key,(key,)),names)
        item.update(describe(path,stage),takes=names)
        checked.append((path,item))
    independent=[]
    for ordinal,(node,title,key) in enumerate(room.exports):
        fname=stage/"中文独立模型"/(title+".fbx")
        ascii_path=stage/f"component-{ordinal:02d}.fbx"
        names=[name for name,item in clips.items() if item["asset_id"] in (short(node),"wg-"+key)]
        export(ascii_path,[node],names)
        shutil.copy2(ascii_path,fname)
        item={"key":short(node),**describe(fname,stage),"takes":names}
        independent.append(item)
        checked.append((ascii_path,item))
    raw=stage/"raw.glb"
    mesh=stage/"mesh.fbx"
    export(mesh,all_geo,[])
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals","missing",
                    "--input",str(mesh),"--output",str(raw.with_suffix(""))],check=True,stdout=subprocess.DEVNULL)
    motion=install_clips(raw,baked,rest)
    desktop=stage/prior["runtime_glb"]
    material=process_materials(raw,desktop)
    material.update(glass=polish_glass(desktop),sha256=digest(desktop),bytes=desktop.stat().st_size)
    mobile=stage/prior["mobile"]["file"]
    profile=subprocess.check_output([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                                    "--mobile",str(desktop),str(mobile)],text=True)
    validation=inspect(desktop)
    if set(validation["animations"])!=set(clips) or inspect(mobile)["animations"]!=validation["animations"]:
        raise ValueError("Animation list differs between runtime profiles.")
    boards=board_anchors()
    evidence=[{"file":item["file"],**reopen_fbx(path,item["takes"])} for path,item in checked]
    a=room.width*room.depth
    b=room.width*room.extension
    prior.update(model=describe(saved,stage),clips=list(clips.values()),cameras=cameras,colliders=boxes,
                 runtime_sha256=digest(desktop),glb_validation=validation,motion_validation=motion,
                 mobile={**json.loads(profile),**describe(mobile,stage)},independent_fbx=independent,
                 guide=describe(standalone,stage),footprint={"base_m2":a,"annex_m2":b,"total_m2":a+b},fbx_reimport=evidence[0])
    gallery={"scene":code,"title":room.title,"assetPrefix":"wg-","galleries":room.zones,
             "exhibits":[{**item,"label":item["title"]} for item in room.assets],"links":room.links,
             "camera":{"position":room.zones[0]["position"],"target":room.zones[0]["target"]},
             "routeBounds":[-room.half+.5,room.half-.5,room.end+.5,room.depth/2+6.5],
             "entryTrigger":{"minX":-1.52,"maxX":1.52,"minZ":room.depth/2+.5,"maxZ":room.depth/2+3.6},
             "entryMotion":f"wing_{code}_door","boards":boards,"collision_proxies":boxes}
    if code=="007":
        gallery["seats"]=room.court_seats()
    write(stage/"reports/animation-manifest.json",prior)
    write(stage/"reports/teaching-wing-gallery.json",gallery)
    write(stage/"reports/fbx-verification.json",{"passed":len(evidence),"results":evidence})
    write(stage/"reports/material-review.json",material)
    print(f"{code}: {len(clips)} clips, {len(evidence)} FBX reimports and validated desktop/mobile GLB",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("code",choices=tuple(EXPECTED_ZONES))
    parser.add_argument("--stage",type=Path,required=True)
    parser.add_argument("--origin",type=Path,required=True)
    args=parser.parse_args()
    stage=args.stage.resolve()
    if stage.drive!="D:" or stage.is_relative_to(ROOT) or stage.exists():
        raise ValueError("Choose an unused D-drive staging folder outside the project.")
    build(args.code,stage,args.origin.resolve())
