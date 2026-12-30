"""Update the existing 010 master with Maya 2025 using an external D-drive staging folder."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

import maya.cmds as c
import maya.standalone

from advanced_glb_animation import inspect, install_clips, read_glb, write_glb
from advanced_motion_geometry import Exhibit, bounds, short
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import BASE, CONVERTER, ROOT, animation_audit, digest, process_materials, read, read_track_map, reopen_fbx, write
from local_history_010 import Gallery, ZONES
from party_history_guide import build_guide

SCENE="SE-SCENE-010"
FINAL=BASE/"final"/SCENE


def clear_views(items, obstacles):
    """Select an aisle-side viewpoint using the runtime collision radius."""
    def blocked(point):
        x,_,z=point
        return any(abs(x-p["position"][0])<p["size"][0]/2+.32 and
                   abs(z-p["position"][2])<p["size"][2]/2+.32 and
                   p["position"][1]-p["size"][1]/2<1.78 and
                   p["position"][1]+p["size"][1]/2>.04 for p in obstacles)
    for item in items:
        point=item["view"]
        if not blocked(point):
            continue
        x,y,z=point
        inward=-1 if x>0 else 1
        tests=([x+dx*inward,y,z+dz] for dx,dz in
               ((0,.60),(0,1.05),(.55,1.05),(.25,-2),(.85,-2),(1.00,1.05),(2.10,1.05),(0,-2.75)))
        item["view"]=next(candidate for candidate in tests if not blocked(candidate))


def polish_glass(path):
    doc,binary=read_glb(path)
    changes=[]
    for mat in doc["materials"]:
        if not re.fullmatch(r"(?:MAT_glass|ADV_M_Glass001)(?:_[0-9]+)?",mat["name"],re.I):
            continue
        pbr=mat.get("pbrMetallicRoughness",{})
        color=pbr.get("baseColorFactor",[])
        if len(color)!=4 or not 0<color[3]<.65:
            continue
        mat.update(alphaMode="BLEND",doubleSided=False)
        pbr.update(metallicFactor=0,roughnessFactor=.23)
        changes.append(mat["name"])
    if changes:
        write_glb(path,doc,binary)
    return changes


def move_program(gallery, clips):
    e=gallery.e
    program=(
        ("lh_door","玻璃门开合","doors",False,(("LH_door_left","translateX",[0,.81,.81,0]),
                                                ("LH_door_right","translateX",[0,-.81,-.81,0]))),
        ("lh_waterwheel","水车转动","waterwheel",True,(("LH_wheel_axis","rotateX",[0,90,180,270,360]),)),
        ("lh_mill","石磨研磨","mill",True,(("LH_mill_axis","rotateY",[0,90,180,270,360]),)),
        ("lh_cargo","码头货箱装卸","dock",False,(("LH_dock_load","translateX",[0,0,.39,.39,0]),
                                              ("LH_dock_load","translateY",[0,.19,.19,0,0]))),
        ("lh_sherds","三片陶片配对","sherds",False,(("LH_shard_1","translateX",[0,0,.14,.225,.225]),
                                                    ("LH_shard_3","translateX",[0,0,-.12,-.21,-.21]),
                                                    ("LH_shard_1","translateZ",[0,.09,.07,-.12,-.12]),
                                                    ("LH_shard_3","translateZ",[0,-.07,-.06,.12,.12]))),
        ("lh_joinery","榫头垂直装配","joinery",False,(("LH_tenon","translateY",[0,0,-.29,-.345,-.345]),)),
        ("lh_bells","编钟依序摆动","bells",False,tuple(("LH_bell_"+str(i+1),"rotateX",
                   [0]+[12 if j==i else -5 if j==i+1 else 0 for j in range(5)]+[0]) for i in range(4))),
        ("lh_train","铁路客车沿轨道行驶","rail",False,(("LH_railcar","translateX",[0,.42,.88,1.53,2.44]),)),
        ("lh_gong","悬锣受击摆动","gong",False,(("LH_gong_dish","rotateX",[0,8,-5,2,0]),)),
        ("lh_page","地方书籍翻阅","book",False,(("LH_book_hinge","rotateZ",[0,24,91,151,177]),)),
        ("lh_folder","档案封套展开","folder",False,(("LH_folder_flap","rotateX",[0,-20,-72,-112,-115]),)),
        ("lh_roof","木构瓦屋顶拆解","roof",False,(("LH_roof_lid","translateY",[0,0,.34,.54,.54]),)),
    )
    items={row["id"]:row for row in gallery.assets}
    for k,(clip_id,title,key,loop,tracks) in enumerate(program):
        start=1140+105*k
        end=start+96
        e.begin(clip_id,start,end)
        for node,attr,values in tracks:
            e.track(e.lookup(node),attr,values)
        item=items[key]
        clips[clip_id]={"id":clip_id,"title":title,"asset_id":"lh-"+key,"asset_title":item["title"],
                        "hotspot_id":"lh-"+key,"start_frame":start,"end_frame":end,"duration_seconds":4,
                        "loop":loop,"shared":False,"collision_nodes":["LH_door_left","LH_door_right"] if key=="doors" else [],
                        "teaching":item["description"],"steps":["观察起始结构","播放并观察运动","复原后比较"],
                        "focus":{"position":item["view"],"target":item["position"]}}


def board_anchors():
    boards=[]
    for node in c.ls("Board_*Face_*",type="transform"):
        number=int(re.match(r"Board_(\d+)Face_",node)[1])
        center,size=bounds(node)
        center[0]+=.063 if center[0]<0 else -.063
        center[1]+=.37
        boards.append({"id":number,"node":short(node),"anchor":center,"width":size[2],
                       "position":[center[0]+(2.65 if center[0]<0 else -2.65),1.82,center[2]+.38]})
    assert len(boards)==24
    return sorted(boards,key=lambda row:row["id"])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",type=Path,required=True)
    p.add_argument("--source-folder",type=Path,default=FINAL)
    args=p.parse_args()
    stage=args.stage.resolve()
    if stage.drive!="D:" or stage.is_relative_to(FINAL):
        raise ValueError("Staging must stay on D outside the official asset folder")
    for folder in ("model-source","fbx","glb","reports","中文独立模型"):
        (stage/folder).mkdir(parents=True,exist_ok=True)
    origin=args.source_folder.resolve()
    if origin.drive!="D:":
        raise ValueError("Existing master or its verified recovery copy must be on D")
    prior=read(origin/"reports/animation-manifest.json")
    source=origin/prior["model"]["file"]
    if digest(source)!=prior["model"]["sha256"]:
        raise ValueError("Existing 010 master differs from its manifest")
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(source.as_posix(),open=True,force=True,prompt=False)
    if c.objExists("LH_entry_gate"):
        raise ValueError("The master already contains this extension. Open it directly for further edits.")
    c.currentTime(1,update=True)
    exhibit=Exhibit("010")
    clips={item["id"]:item for item in prior["clips"]}
    glb,_=read_glb(origin/prior["runtime_glb"])
    read_track_map(exhibit,glb,clips)
    gallery=Gallery(exhibit,FINAL/"textures")
    gallery.architecture()
    gallery.exhibits()
    gallery.finish_entry()
    print("Maya construction complete.",flush=True)
    guide,guide_clips=build_guide(exhibit,BASE/"SE-DIGITAL-HUMAN-001/model-source/SE-DIGITAL-HUMAN-001.ma",
                                 location=(-2.8,.005,10.77),angle=143)
    gallery.record("guide","地方文化技术讲解员","entry",guide,
                   "选择欢迎、指引或讲解动作。现行角色为项目原创技术模型。",
                   [-.55,1.54,13.75],kind="guide",anchorNode="PHGuide:DH_chest",motion="guide_welcome")
    for clip in guide_clips.values():
        clip.update(asset_id="lh-guide",asset_title="地方文化技术讲解员",hotspot_id="lh-guide",
                    focus={"position":[-.55,1.54,13.75],"target":[-2.8,1.32,10.77]})
    clips.update(guide_clips)
    legacy=read(BASE/"SE-SCENE-010-V3-candidate/reports/asset-manifest.json")
    obstacles=[p for p in legacy["collision_proxies"] if not p["name"].startswith("COL_NorthWall")]
    clear_views(gallery.assets,obstacles+gallery.obstacles)
    move_program(gallery,clips)
    cameras=gallery.add_cameras()
    boards=board_anchors()
    c.currentTime(1,update=True)
    c.playbackOptions(minTime=1,maxTime=max(x["end_frame"] for x in clips.values()))
    c.select(clear=True)
    updated=stage/prior["model"]["file"]
    c.file(rename=updated.as_posix())
    c.file(save=True,type="mayaAscii")
    guide_source=stage/"model-source"/f"{SCENE}-Guide.ma"
    c.select(guide,replace=True)
    c.file(guide_source.as_posix(),type="mayaAscii",exportSelected=True,force=True)
    baked,rest=samples(exhibit)
    write(stage/"reports/maya-motion-samples.json",animation_audit(baked))
    split=[]
    for row in prior["split_fbx"]:
        key=row["key"]
        scope={"Full":("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE"),
               "Architecture":("GRP_ARCHITECTURE",),"Exhibition":("GRP_EXHIBITION",)}.get(key,(key,))
        takes=list(clips) if key=="Full" else row["takes"]
        fbx=stage/row["file"]
        export_fbx(fbx,c.ls(*scope,long=True,type="transform"),{i:exhibit.clips[i] for i in takes})
        split.append({**row,"takes":takes,"sha256":digest(fbx),"bytes":fbx.stat().st_size})
    independent=[]
    labels=dict((key,title) for key,title,*_ in ZONES)
    for i,item in enumerate(gallery.assets):
        out=stage/"中文独立模型"/f"{labels[item['zone']]}_{item['title']}.fbx"
        ascii_fbx=stage/f"exhibit-{i:02d}.fbx"
        matching={clip_id:exhibit.clips[clip_id] for clip_id,clip in clips.items()
                  if clip["asset_id"]=="lh-"+item["id"]}
        export_fbx(ascii_fbx,[exhibit.lookup(item["node"])],matching)
        shutil.copy2(ascii_fbx,out)
        independent.append({"key":item["id"],"file":out.relative_to(stage).as_posix(),"bytes":out.stat().st_size,
                            "sha256":digest(out),"takes":list(matching),"ascii":ascii_fbx})
    def convert(fbx,glb_path):
        subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals","missing",
                        "--input",str(fbx),"--output",str(glb_path.with_suffix(""))],
                       check=True,stdout=subprocess.DEVNULL)
    raw=stage/"full-converted.glb"
    conversion_fbx=stage/"full-rest.fbx"
    export_fbx(conversion_fbx,c.ls("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE",long=True,type="transform"),
               {},animation=False)
    convert(conversion_fbx,raw)
    motion=install_clips(raw,baked,rest)
    desktop=stage/prior["runtime_glb"]
    corrections=process_materials(raw,desktop)
    corrections.update(glass=polish_glass(desktop),sha256=digest(desktop),bytes=desktop.stat().st_size)
    mobile=stage/prior["mobile"]["file"]
    metadata=subprocess.check_output([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                                      "--mobile",str(desktop),str(mobile)],text=True)
    guide_glb=stage/"glb"/f"{SCENE}-Guide.glb"
    guide_conversion=stage/"guide-rest.fbx"
    export_fbx(guide_conversion,[guide],{},animation=False)
    convert(guide_conversion,guide_glb)
    install_clips(guide_glb,{key:baked[key] for key in guide_clips},rest)
    runtime=inspect(desktop)
    assert set(runtime["animations"])==set(clips) and runtime["animations"]==inspect(mobile)["animations"]
    assert set(inspect(guide_glb)["animations"])==set(guide_clips)
    print("Desktop, mobile and standalone guide animation structures verified.",flush=True)
    checked=[]
    for item in split+independent:
        ascii_fbx=item.pop("ascii",None) or stage/item["file"]
        checked.append({"file":item["file"],**reopen_fbx(ascii_fbx,item["takes"])})
    for item in gallery.assets:
        item["label"]=item["title"]
    configuration={
        "title":"地方历史文化馆","scene":"010","entryTrigger":{"minX":-1.7,"maxX":1.7,"minZ":14.7,"maxZ":18.2},
        "galleries":[{"id":key,"label":title,"arrival":arrival,"position":eye,"target":target}
                     for key,title,arrival,eye,target in ZONES],"exhibits":gallery.assets,"boards":boards,
        "collision_proxies":obstacles+gallery.obstacles,
        "camera":{"position":[0,1.7,21.3],"target":[0,2.55,14.5]},
        "links":{f"010-{name.lower()}":name for name in ("Archaeology","HuaiHistoryWall","HuaiTimberHouse",
                 "HuaiNavigation","BengbuTransport","DigitalStation")},
    }
    prior.update(model={"file":updated.relative_to(stage).as_posix(),"sha256":digest(updated),"bytes":updated.stat().st_size},
                 runtime_sha256=digest(desktop),glb_validation=runtime,clips=list(clips.values()),split_fbx=split,
                 independent_fbx=independent,fbx_reimport=checked[0],motion_validation=motion,cameras=cameras,
                 mobile={**json.loads(metadata),"file":prior["mobile"]["file"],"sha256":digest(mobile)},
                 guide={"maya":guide_source.relative_to(stage).as_posix(),"maya_sha256":digest(guide_source),
                        "glb":guide_glb.relative_to(stage).as_posix(),"glb_sha256":digest(guide_glb),"clips":list(guide_clips)},
                 footprint={"previous_m2":900,"annex_m2":840,"gross_m2":1740,"width_m":30,"depth_m":58},
                 teaching_exhibits=len(gallery.assets))
    write(stage/"reports/fbx-verification.json",{"passed":len(checked),"results":checked})
    write(stage/"reports/material-review.json",corrections)
    write(stage/"reports/local-history-gallery.json",configuration)
    write(stage/"reports/animation-manifest.json",prior)
    print(f"{len(gallery.assets)} exhibits, {len(clips)} clips, {len(checked)} FBX reimports.",flush=True)


if __name__=="__main__":
    maya.standalone.initialize()
    try:
        main()
    finally:
        maya.standalone.uninitialize()
