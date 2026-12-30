"""Extend the existing 009 asset and validate staged Maya exports."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

import maya.cmds as c
import maya.standalone

from advanced_glb_animation import inspect, install_clips, read_glb
from advanced_motion_geometry import Exhibit
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import BASE, CONVERTER, ROOT, animation_audit, digest, process_materials, read, read_track_map, reopen_fbx, write
from build_local_history_010 import board_anchors, clear_views, polish_glass
from party_history_guide import build_guide
from rural_village_009 import RuralGallery, ZONES, BRASS, RED

ID="SE-SCENE-009"
FINAL=BASE/"final"/ID


def motions(exhibit, rows, clips):
    prefix="LH_"
    program=(
        ("door","玻璃门开合","doors",False,(("door_left","translateX",[0,.77,.77,0]),("door_right","translateX",[0,-.77,-.77,0]))),
        ("home_door","民居木门开合","farmhouse",False,(("farmhouse_door","rotateY",[0,-42,-74,-74,-2]),)),
        ("water","渠道水流","waterway",True,(("current","translateZ",[0,-.35,-.72,-1.06,-1.47]),)),
        ("sluice","水闸开合","sluice",False,(("sluice_leaf","translateY",[0,.26,.59,.67,.67]),)),
        ("irrigation","支渠供水","irrigation",True,(("flow","scaleZ",[.08,.62,1,1,.08]),)),
        *((key+"_growth",title+"生长阶段",key,False,((key+"_plant","scaleY",[-.89,-.63,-.36,0]),))
          for key,title in (("rice","水稻"),("wheat","小麦"),("maize","玉米"),("leafy","叶菜"))),
        ("fan","温室风机","fan",True,(("fan_axis","rotateZ",[0,90,180,270,360]),)),
        ("shade","温室遮阳帘","shade",False,(("shade_panel","translateZ",[0,-.60,-1.27,-1.83,-1.83]),)),
        ("drip","滴灌短周期","drip",True,(("drip_model","translateY",[0,-.074,-.121,0]),)),
        ("tiller","旋耕器升降","tiller",False,(("tiller","rotateZ",[0,-12,-26,-26,0]),)),
        ("drone_lift","巡田机起降","drone",False,(("drone_body","translateY",[0,1,2.9,2.9,0]),)),
        ("drone_patrol","巡田机航线","drone",False,(("drone_body","translateY",[0,1.6,2.4,2.4,1.3,0]),
                     ("drone_body","translateX",[0,0,-3.4,-3.4,0,0]),("drone_body","translateZ",[0,0,-2.1,1.9,0,0]))),
        ("belt","周转筐输送","belt",False,(("crate_run","translateX",[0,1.1,2.5,4.2,5.9]),)),
        ("sort","分拣拨臂动作","sorter",False,(("sort_arm","rotateY",[0,29,61,22,0]),)),
        ("pack","包装压板循环","pack",False,(("press_head","translateY",[0,-.32,-.49,-.21,0]),)),
        ("orchard","果实生长示意","orchard",False,(("orchard_fruits","scaleY",[-.26,-.19,-.09,0]),)),
        ("solar","光伏支架角度","solar",False,(("solar_axis","rotateX",[0,-14,-25,-36,-36]),)),
        ("wind","三叶片风力机","wind",True,(("wind_rotor","rotateZ",[0,90,180,270,360]),)),
    )
    for i,(name,title,key,loop,tracks) in enumerate(program):
        clip_id="rv_"+name
        row=rows[key]
        start=908+i*105
        exhibit.begin(clip_id,start,start+96)
        for joint,attribute,offsets in tracks:
            exhibit.track(exhibit.lookup(prefix+joint),attribute,offsets)
        clips[clip_id]={"id":clip_id,"title":title,"asset_id":"rv-"+key,"asset_title":row["title"],
                        "hotspot_id":"rv-"+key,"start_frame":start,"end_frame":start+96,"duration_seconds":4,
                        "loop":loop,"shared":False,"collision_nodes":["LH_door_left","LH_door_right"] if key=="doors" else [],
                        "focus":{"position":row["view"],"target":row["position"]},
                        "teaching":row["description"],"steps":["观察初始状态","播放或调整观察时间","停止并复原"]}


def build(stage,origin):
    for folder in ("model-source","fbx","glb","reports","中文独立模型"):
        (stage/folder).mkdir(parents=True,exist_ok=True)
    prior=read(origin/"reports/animation-manifest.json")
    master=origin/prior["model"]["file"]
    if digest(master)!=prior["model"]["sha256"]:
        raise ValueError("Baseline Maya master digest mismatch")
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(master.as_posix(),open=True,force=True,prompt=False)
    if c.objExists("LH_main_road"):
        raise ValueError("The source already includes the outdoor extension")
    c.currentTime(1,update=True)
    exhibit=Exhibit("009")
    clips={row["id"]:row for row in prior["clips"]}
    previous,_=read_glb(origin/prior["runtime_glb"])
    read_track_map(exhibit,previous,clips)
    gallery=RuralGallery(exhibit,FINAL/"textures")
    gallery.entry_and_landscape()
    gallery.residences()
    gallery.field_and_greenhouse()
    gallery.orchard()
    gallery.industry_and_machines()
    gallery.energy_and_water()
    gallery.legacy()
    people={}
    rig=BASE/"SE-DIGITAL-HUMAN-001/model-source/SE-DIGITAL-HUMAN-001.ma"
    for ordinal,(key,tag,title,zone,xyz,eye,coat,scarf,description) in enumerate((
        ("guide","PHGuide","乡村技术讲解员","entry",(-2.7,.005,8.75),(.15,1.65,10.68),
         ("VillageJacket",(.76,.68,.50),0),RED,"介绍室内五大振兴主题及室外分区。"),
        ("tech","PHGuideTech","农业技术员","greenhouse",(-15.6,.005,-41.03),(-13,1.9,-39.61),
         ("TechJacket",(.08,.28,.36),0),BRASS,"介绍通风、遮阳、滴灌和补光如何协同。"),
        ("resident","PHGuideResident","乡村村民","orchard",(-13,.005,-51.15),(-10.8,1.76,-49.5),
         ("ResidentJacket",(.30,.41,.20),0),("BrownScarf",(.35,.13,.068),0),"介绍果树、栈道与本地生产空间。"),
    )):
        node,motion=build_guide(exhibit,rig,location=xyz,angle=151,tag=tag,jacket=coat,scarf_material=scarf,
                               prefix="rv_"+key,offset=2400+ordinal*450)
        gallery.record(key,title,zone,node,description,eye,kind="guide",anchorNode=tag+":DH_chest",
                       motion="rv_"+key+"_welcome")
        people[key]={"node":node,"clips":list(motion)}
        for row in motion.values():
            row.update(asset_id="rv-"+key,asset_title=title,hotspot_id="rv-"+key,
                       focus={"position":eye,"target":[xyz[0],1.17,xyz[2]]})
        clips.update(motion)
    legacy=read(BASE/"SE-SCENE-009-V3-candidate/reports/asset-manifest.json")
    obstacles=[row for row in legacy["collision_proxies"] if not row["name"].startswith("COL_NorthWall")]
    obstacles.extend(gallery.obstacles)
    clear_views(gallery.assets,obstacles)
    motions(exhibit,{row["id"]:row for row in gallery.assets},clips)
    cameras=gallery.cameras()
    c.currentTime(1,update=True)
    c.playbackOptions(minTime=1,maxTime=max(row["end_frame"] for row in clips.values()))
    c.select(clear=True)
    updated=stage/prior["model"]["file"]
    c.file(rename=updated.as_posix())
    c.file(save=True,type="mayaAscii")
    baked,rest=samples(exhibit)
    boards=board_anchors()
    print(f"Built Maya master, {len(gallery.assets)} records, {len(clips)} named clips.",flush=True)
    write(stage/"reports/maya-motion-samples.json",animation_audit(baked))
    def export(path,nodes,names,animation=True):
        targets=c.ls(*nodes,long=True,type="transform")
        export_fbx(path,targets,{i:exhibit.clips[i] for i in names},animation=animation)
    def convert(fbx,output):
        subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals","missing",
                        "--input",str(fbx),"--output",str(output.with_suffix(""))],
                       check=True,stdout=subprocess.DEVNULL)
    full=("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE")
    split=[]
    for row in prior["split_fbx"]:
        key=row["key"]
        scope={"Full":full,"Architecture":("GRP_ARCHITECTURE",),"Exhibition":("GRP_EXHIBITION",)}.get(key,(key,))
        names=list(clips) if key=="Full" else row["takes"]
        file=stage/row["file"]
        export(file,scope,names,animation=bool(names))
        split.append({**row,"takes":names,"sha256":digest(file),"bytes":file.stat().st_size})
    raw=stage/"mesh.glb"
    rest_fbx=stage/"mesh.fbx"
    export(rest_fbx,full,[],animation=False)
    convert(rest_fbx,raw)
    motion=install_clips(raw,baked,rest)
    desktop=stage/prior["runtime_glb"]
    correction=process_materials(raw,desktop)
    correction.update(glass=polish_glass(desktop),sha256=digest(desktop),bytes=desktop.stat().st_size)
    mobile=stage/prior["mobile"]["file"]
    profile=subprocess.check_output([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                                      "--mobile",str(desktop),str(mobile)],text=True)
    validation=inspect(desktop)
    assert set(validation["animations"])==set(clips) and validation["animations"]==inspect(mobile)["animations"]
    print("Desktop and mobile verified.",flush=True)
    standalone=[]
    for key,person in people.items():
        role=stage/"model-source"/f"{ID}-{key}.ma"
        c.select(person["node"],replace=True)
        c.file(role.as_posix(),type="mayaAscii",exportSelected=True,force=True)
        fbx=stage/f"character-{key}.fbx"
        export(fbx,[person["node"]],[],animation=False)
        glb=stage/"glb"/f"{ID}-{key}.glb"
        convert(fbx,glb)
        install_clips(glb,{name:baked[name] for name in person["clips"]},rest)
        assert set(inspect(glb)["animations"])==set(person["clips"])
        standalone.append({"id":key,"maya":role.relative_to(stage).as_posix(),"maya_sha256":digest(role),
                           "glb":glb.relative_to(stage).as_posix(),"glb_sha256":digest(glb),"clips":person["clips"]})
    labels={key:title for key,title,*_ in ZONES}
    independent=[]
    for i,item in enumerate(gallery.assets):
        out=stage/"中文独立模型"/f"{labels[item['zone']]}_{item['title']}.fbx"
        temp=stage/f"object-{i:02d}.fbx"
        names=[name for name,row in clips.items() if row["asset_id"]=="rv-"+item["id"]]
        if item["id"].startswith("old-"):
            stable_surfaces={"old-plan":"RiverAndPlan","old-tractor":"Tractor","old-greenhouse":"Greenhouse",
                             "old-field":"CropField","old-produce":"Produce"}
            names=[name for name,row in clips.items() if row["asset_id"]==stable_surfaces.get(item["id"])]
            if item["id"]=="old-tractor":
                names.append("rv_tiller")
        export(temp,[item["node"]],names,animation=bool(names))
        shutil.copy2(temp,out)
        independent.append({"key":item["id"],"file":out.relative_to(stage).as_posix(),"sha256":digest(out),
                            "bytes":out.stat().st_size,"takes":names,"temp":temp})
    checked=[]
    for row in split+independent:
        input_path=row.pop("temp",None) or stage/row["file"]
        checked.append({"file":row["file"],**reopen_fbx(input_path,row["takes"])})
    for item in gallery.assets:
        item["label"]=item["title"]
    configured={"scene":"009","title":"乡村振兴实践馆","assetPrefix":"rv-",
                "entryTrigger":{"minX":-1.85,"maxX":1.85,"minZ":11.8,"maxZ":16.2},"entryMotion":"rv_door",
                "routeBounds":[-30,30,-61,19.5],"galleries":[
                    {"id":key,"label":title,"arrival":arrival,"position":eye,"target":target}
                    for key,title,arrival,eye,target in ZONES],
                "camera":{"position":[0,1.7,19.5],"target":[0,2.73,12.4]},
                "boards":boards,"exhibits":gallery.assets,"collision_proxies":obstacles,
                "links":{f"009-{name.lower()}":name for name in ("VillageCourt","Tractor","Greenhouse",
                         "Produce","RiverAndPlan","CropField","DigitalStation")}}
    prior.update(model={"file":updated.relative_to(stage).as_posix(),"sha256":digest(updated),"bytes":updated.stat().st_size},
                 clips=list(clips.values()),split_fbx=split,independent_fbx=independent,characters=standalone,
                 runtime_sha256=digest(desktop),glb_validation=validation,motion_validation=motion,cameras=cameras,
                 fbx_reimport=checked[0],mobile={**json.loads(profile),"file":prior["mobile"]["file"],"sha256":digest(mobile)},
                 footprint={"indoor_m2":768,"outdoor_m2":3100,"total_m2":3868},teaching_exhibits=len(independent))
    write(stage/"reports/animation-manifest.json",prior)
    write(stage/"reports/material-review.json",correction)
    write(stage/"reports/rural-village-gallery.json",configured)
    write(stage/"reports/fbx-verification.json",{"passed":len(checked),"results":checked})
    print(f"Verified {len(checked)} FBX, including {len(independent)} Chinese independent components.",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",type=Path,required=True)
    parser.add_argument("--origin",type=Path,default=FINAL)
    args=parser.parse_args()
    stage,origin=args.stage.resolve(),args.origin.resolve()
    if stage.drive!="D:" or origin.drive!="D:" or stage.is_relative_to(FINAL):
        raise ValueError("Use D-drive staging outside the current asset folder")
    maya.standalone.initialize()
    try:
        build(stage,origin)
    finally:
        maya.standalone.uninitialize()


if __name__=="__main__":
    main()
