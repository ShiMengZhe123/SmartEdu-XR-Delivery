"""Update the current formal 008 asset from its backed-up Maya master."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

from advanced_glb_animation import inspect, install_clips, read_glb
from advanced_motion_geometry import Exhibit
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import (
    CONVERTER, ROOT, animation_audit, digest, process_materials, read, read_track_map, reopen_fbx, write,
)
from build_local_history_010 import clear_views, polish_glass
from classroom_008 import Classroom, ZONES
import maya.cmds as c

FINAL = ROOT/"delivery/3d/final/SE-SCENE-008"


def describe(path, root):
    return {"file":path.relative_to(root).as_posix(),"sha256":digest(path),"bytes":path.stat().st_size}


def prepare_signs(stage):
    script = Path(__file__).with_name("classroom_008_signs.py")
    subprocess.run([str(ROOT/".venv/Scripts/python.exe"),str(script),str(stage/"textures"),
                    json.dumps([(key,title) for key,title,*_ in ZONES],ensure_ascii=True)],check=True)


def build(stage, origin):
    manifest = read(origin/"reports/animation-manifest.json")
    master = origin/manifest["model"]["file"]
    if digest(master)!=manifest["model"]["sha256"]:
        raise ValueError("Master SHA-256 mismatch")
    for directory in ("model-source","textures","reports","fbx","glb","中文独立模型"):
        (stage/directory).mkdir(parents=True,exist_ok=False)
    prepare_signs(stage)
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(master.as_posix(),open=True,force=True,prompt=False)
    c.currentTime(1,update=True)
    exhibit=Exhibit("008")
    original=read(ROOT/"delivery/3d/SE-SCENE-008-V3-candidate/reports/asset-manifest.json")
    clips={row["id"]:row for row in manifest["clips"]}
    existing,_=read_glb(origin/manifest["runtime_glb"])
    read_track_map(exhibit,existing,clips)
    room=Classroom(exhibit,stage/"textures")
    room.annex()
    room.nameplates()
    seats=room.seats(original["collision_proxies"])
    room.theatre()
    room.other_zones()
    room.record("board","协作电子白板","class","WhiteboardSurface_0471",
                "加入课堂房间后可书写、擦除和撤销自己的笔迹。主持教师可清空房间白板。",
                [5.2,1.76,-6.44],activity="board")
    room.motions(clips)
    boxes=[item for item in original["collision_proxies"]
           if not item["name"].startswith(("COL_NorthWall","COL_StudentDesk","COL_StudentSeat"))]
    boxes.extend(item for item in room.obstacles if "_Student" not in item["name"])
    for row in range(5):
        z=round(-3.73+row*2.27,2)
        for side in (-1,1):
            for kind,offset,width,depth in (("Desk",-.65,5.66,.66),("Seat",0,5.03,.54)):
                boxes.append({"name":f"COL_Classroom{kind}_{row}_{side}","position":[side*4.15,.43,z+offset],
                              "size":[width,.86,depth]})
    clear_views(room.assets,boxes)
    cameras=[]
    aliases=("CAM_Entrance","CAM_InteriorWide","CAM_Digital","CAM_KeyExhibit","CAM_FeatureExhibit")
    for index,(key,title,_,eye,target) in enumerate(ZONES):
        camera=aliases[index] if index<len(aliases) else f"CAM_Classroom_{key}"
        if not c.objExists(camera):
            c.parent(c.rename(c.camera()[0],camera),"GRP_CAMERAS")
        room.camera(camera,title,eye,target,24,cameras)
    room.camera("CAM_TopStructure","课堂与北侧教学空间总览",(44,52,42),(0,0,-6.6),32,cameras)
    description={"scene":"008","title":"沉浸式思政课堂","assetPrefix":"cr-",
                 "camera":{"position":ZONES[0][3],"target":ZONES[0][4]},"routeBounds":[-13.5,13.5,-27.5,18],
                 "entryTrigger":{"minX":-2.15,"maxX":2.15,"minZ":11.7,"maxZ":15.5},"entryMotion":"cr_doors",
                 "galleries":[{"id":key,"label":title,"arrival":arrival,"position":eye,"target":target}
                              for key,title,arrival,eye,target in ZONES],"boards":[],
                 "exhibits":[{**row,"label":row["title"]} for row in room.assets],
                 "seats":seats,"collision_proxies":boxes,
                 "links":{"008-teachingpodium":"TeachingPodium","008-discussionhub":"DiscussionHub",
                          "008-digitalstation":"DigitalStation"}}
    two_models=[("StudentSeat_01_01","教学设施_智能课桌与人体工学座椅"),
                ("TeachingPodium","教学设施_多功能教师讲台"),
                ("DiscussionHub","研讨系统_模块化研讨桌"),
                ("DigitalStation","数字人_课堂教学技术角色")]
    c.playbackOptions(minTime=1,maxTime=776)
    c.currentTime(1,update=True)
    c.select(clear=True)
    saved=stage/manifest["model"]["file"]
    c.file(rename=saved.as_posix())
    c.file(save=True,type="mayaAscii")
    # Save the official 3D source with installed texture locations, keeping the staging copies for FBX export.
    for node in c.ls("LH_SignTexture_c8*",type="file"):
        attribute=node+".fileTextureName"
        value=c.getAttr(attribute)
        c.setAttr(attribute,(FINAL/"textures"/Path(value).name).as_posix(),type="string")
    c.file(save=True,type="mayaAscii")
    for node in c.ls("LH_SignTexture_c8*",type="file"):
        attribute=node+".fileTextureName"
        value=c.getAttr(attribute)
        c.setAttr(attribute,(stage/"textures"/Path(value).name).as_posix(),type="string")
    baked,rest=samples(exhibit)
    write(stage/"reports/maya-motion-samples.json",animation_audit(baked))
    print("Maya retained 32 original stations and added 8 instanced stations",flush=True)

    def export(path,nodes,names):
        export_fbx(path,c.ls(*nodes,long=True,type="transform"),
                   {name:exhibit.clips[name] for name in names},animation=bool(names))

    roots=("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE")
    scopes={"Full":roots,"Architecture":("GRP_ARCHITECTURE",),"Exhibition":("GRP_EXHIBITION",)}
    exports=[]
    for row in manifest["split_fbx"]:
        names=list(clips) if row["key"]=="Full" else row["takes"]
        path=stage/row["file"]
        export(path,scopes.get(row["key"],(row["key"],)),names)
        row.update(describe(path,stage),takes=names)
        exports.append((path,row))
    models=[]
    for i,(node,title) in enumerate([*two_models,*[(row["node"],row["title"]) for row in room.assets if row["id"]!="board"]]):
        temp=stage/f"component-{i:02d}.fbx"
        names=[name for name,row in clips.items() if row["asset_id"]==node or
               f"cr-{next((entry['id'] for entry in room.assets if entry['node']==node),'')}"==row["asset_id"]]
        export(temp,[node],names)
        out=stage/"中文独立模型"/(title+".fbx")
        shutil.copy2(temp,out)
        row={"key":node,**describe(out,stage),"takes":names}
        models.append(row)
        exports.append((temp,row))
    raw=stage/"classroom-mesh.glb"
    fbx=stage/"classroom-mesh.fbx"
    export(fbx,roots,[])
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals","missing",
                    "--input",str(fbx),"--output",str(raw.with_suffix(""))],check=True,stdout=subprocess.DEVNULL)
    motion=install_clips(raw,baked,rest)
    desktop=stage/manifest["runtime_glb"]
    material=process_materials(raw,desktop)
    material.update(glass=polish_glass(desktop),sha256=digest(desktop),bytes=desktop.stat().st_size)
    mobile=stage/manifest["mobile"]["file"]
    profile=subprocess.check_output([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                                     "--mobile",str(desktop),str(mobile)],text=True)
    validation=inspect(desktop)
    if set(validation["animations"])!=set(clips) or inspect(mobile)["animations"]!=validation["animations"]:
        raise ValueError("Runtime animation lists differ")
    fbx_check=[{"file":row["file"],**reopen_fbx(path,row["takes"])} for path,row in exports]
    manifest.update(model=describe(saved,stage),clips=list(clips.values()),cameras=cameras,colliders=boxes,
                    runtime_sha256=digest(desktop),glb_validation=validation,motion_validation=motion,
                    fbx_reimport=fbx_check[0],mobile={**json.loads(profile),**describe(mobile,stage)},
                    independent_fbx=models,footprint={"base_m2":672,"annex_m2":448,"total_m2":1120})
    write(stage/"reports/animation-manifest.json",manifest)
    write(stage/"reports/material-review.json",material)
    write(stage/"reports/fbx-verification.json",{"passed":len(fbx_check),"results":fbx_check})
    write(stage/"reports/classroom-gallery.json",description)
    print(f"Verified both GLBs and reimported {len(fbx_check)} FBX",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",type=Path,required=True)
    parser.add_argument("--origin",type=Path,default=FINAL)
    args=parser.parse_args()
    stage=args.stage.resolve()
    if stage.drive!="D:" or stage.is_relative_to(ROOT) or stage.exists():
        raise ValueError("Choose an unused D-drive scratch directory outside the project")
    build(stage,args.origin.resolve())
