"""Produce advanced Maya, animated FBX and runtime GLB for one existing scene."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import maya.standalone
maya.standalone.initialize(name="python")
import maya.api.OpenMaya as om
import maya.cmds as c
import maya.mel as mel

from advanced_glb_animation import inspect, install_clips
from advanced_motion_geometry import Exhibit, artwork_details, avatar_for_scene, refine_exhibit_architecture
from advanced_motion_program import PROGRAM, SHARED
from advanced_motion_tracks import exhibit_motion

ROOT = Path(__file__).resolve().parents[3]
FPS = 24


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def option(statement):
    mel.eval(statement+";")


def export_fbx(path, nodes, clips, *, animation=True):
    c.currentTime(1,update=True)
    c.select(nodes,replace=True)
    option("FBXResetExport")
    option("FBXExportGenerateLog -v false")
    option("FBXExportSmoothingGroups -v true")
    option("FBXExportEmbeddedTextures -v true")
    option("FBXExportCameras -v false")
    option("FBXExportLights -v false")
    option("FBXExportInputConnections -v true")
    if not animation:
        option("FBXProperty Export|IncludeGrp|Animation -v false")
    option("FBXExportCacheFile -v false")
    option("FBXExportSplitAnimationIntoTakes -c")
    for clip_id, clip in clips.items():
        option(f"FBXExportSplitAnimationIntoTakes -v {clip_id} {clip['start']} {clip['end']}")
    option(f'FBXExport -f "{path.as_posix()}" -s')
    if not path.is_file() or path.stat().st_size < 100:
        raise ValueError(f"Cannot export {path}")


def sample_node(path, frame):
    raw = c.getAttr(path + ".matrix", time=frame)
    matrix = om.MTransformationMatrix(om.MMatrix(raw))
    p = matrix.translation(om.MSpace.kTransform)
    q = matrix.rotation(asQuaternion=True)
    return {"translation":[p[i] / 100.0 for i in range(3)],
            "rotation":[q.x,q.y,q.z,q.w],"scale":list(matrix.scale(om.MSpace.kTransform))}


def samples(exhibit):
    rest, baked = {}, {}
    for clip_id, clip in exhibit.clips.items():
        start,end = clip["start"],clip["end"]
        frames = sorted(set([start,end,*range(start,end,2)]))
        values = {}
        for node, channels in clip["tracks"].items():
            path = exhibit.lookup(node)
            if node not in rest:
                rest[node] = sample_node(path,1)
            sampled = [sample_node(path,frame) for frame in frames]
            values[node] = {channel:[item[channel] for item in sampled] for channel in sorted(channels)}
        baked[clip_id] = {"times":[(f-start)/FPS for f in frames],"samples":values}
    return baked,rest


def check_fbx(path, expected):
    c.file(new=True,force=True)
    c.currentUnit(linear="m",time="film")
    take_count=mel.eval(f'FBXRead -f "{path.as_posix()}"; FBXGetTakeCount;')
    takes=[mel.eval(f"FBXGetTakeName {i};") for i in range(1,take_count+1)]
    option("FBXImportMode -v add")
    option(f'FBXImport -f "{path.as_posix()}"')
    keys = c.ls(type="animCurve") or []
    meshes = [mesh for mesh in c.ls(type="mesh",long=True) if not c.getAttr(mesh + ".intermediateObject")]
    if not keys or not meshes or not set(expected).issubset(set(takes)):
        raise ValueError(f"Incomplete FBX reimport: {len(keys)} curves {len(meshes)} meshes {takes}")
    mod=[mesh for mesh in meshes if c.polyEvaluate(mesh,uvcoord=True)]
    return {"maya":c.about(version=True),"takes":takes,"curve_count":len(keys),"meshes":len(meshes),
            "mesh_uv_count":len(mod),"triangles":sum(c.polyEvaluate(x,triangle=True) for x in meshes),
            "size_m":[round(v,4) for v in c.exactWorldBoundingBox(meshes)]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--scene",required=True,choices=PROGRAM)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--converter",type=Path,required=True)
    a=parser.parse_args()
    catalog=read(ROOT/"delivery/3d/catalog.json")
    old=next(x for x in catalog["scenes"] if x["scene_id"].endswith(a.scene))
    old_folder=ROOT/old["folder"]
    source=read(old_folder/"reports/asset-manifest.json")
    destination=a.output.resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError(f"Output directory already populated: {destination}")
    for n in ("fbx","glb","reports","model-source","viewport-previews"):
        (destination/n).mkdir(parents=True,exist_ok=True)
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(str(old_folder/source["source"]),open=True,force=True)
    c.currentUnit(linear="m",angle="degree",time="film")
    shutil.copytree(old_folder/"textures",destination/"textures",ignore=shutil.ignore_patterns("*.fbm"))
    for tex in c.ls(type="file") or []:
        value=c.getAttr(tex+".fileTextureName")
        if value and (destination/"textures"/Path(value).name).is_file():
            c.setAttr(tex+".fileTextureName",(destination/"textures"/Path(value).name).as_posix(),type="string")
    exhibit=Exhibit(a.scene)
    refine_exhibit_architecture(exhibit,source)
    artwork_details(exhibit)
    digital=ROOT/"delivery/3d/SE-DIGITAL-HUMAN-001/model-source/SE-DIGITAL-HUMAN-001.ma"
    if a.scene in {"007","008"}:
        scope,key,pos=("Courtroom","CourtRole",(-1.40,.01,-3.5)) if a.scene=="007" else (
            "DigitalStation","ClassroomGuide",(-6.7,.01,6.4))
        avatar_for_scene(exhibit,digital,scope,key,pos)
    scopes={
        "open-book":"ASSET_OPEN_BOOK","zone-history":"GRP_ZONE_HISTORY",
        "V3_BookCase":"ASSET_V3_BOOKCASE","V3_ScrollCase":"ASSET_V3_SCROLLCASE",
        "digital-console":"ASSET_DIGITAL_CONSOLE",
    }
    clip_rows, base_frame, features = [], 1, {}
    for clip_id,title,asset,hotspot,teaching,motion,loop in PROGRAM[a.scene]:
        scope=scopes.get(asset,asset)
        duration=72 if loop else 96
        end=base_frame+duration
        exhibit.begin(clip_id,base_frame,end)
        focus=exhibit_motion(exhibit,motion,scope,clip_id)
        features.setdefault(scope,{})[clip_id]=exhibit.active
        if not exhibit.active["tracks"]:
            raise ValueError(f"Empty motion {clip_id}")
        clip_rows.append({"id":clip_id,"title":title,"asset_id":asset,"type":"skeletal" if motion.startswith("avatar_") or motion=="court_roles" else "object",
                          "start_frame":base_frame,"end_frame":end,"duration_seconds":duration/FPS,"loop":loop,
                          "initial_state":"rest_pose","trigger":"on_demand","reset":"restore_rest_pose",
                          "hotspot_id":hotspot,"teaching":teaching,"focus":focus,"platforms":["maya","web"],
                          "shared":clip_id in SHARED,
                          "steps":["定位展件","观察结构变化","结合场景完成教学提示"]})
        base_frame=end+9
    c.currentTime(1,update=True)
    c.playbackOptions(minTime=1,maxTime=base_frame-9,animationStartTime=1,animationEndTime=base_frame-9)
    c.select(clear=True)
    name=source["scene_id"]
    master=destination/"model-source"/f"{name}-Advanced.ma"
    c.file(rename=str(master))
    c.file(save=True,type="mayaAscii")
    data,rest=samples(exhibit)
    full=destination/"fbx"/f"{name}-Advanced-Full.fbx"
    geometry=c.ls("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE",long=True,type="transform")
    export_fbx(full,geometry,exhibit.clips)
    for scope,clips in features.items():
        export_fbx(destination/"fbx"/f"{name}-{scope}.fbx",[exhibit.lookup(scope)],clips)
    glb=destination/"glb"/f"{name}-Advanced-Full.glb"
    subprocess.run([str(a.converter.resolve()),"--binary","--pbr-metallic-roughness",
                    "--compute-normals","missing","--input",str(full),"--output",str(glb.with_suffix(""))],check=True)
    tracks=install_clips(glb,data,rest)
    runtime=inspect(glb)
    if len(runtime["animations"]) != len(clip_rows):
        raise ValueError("Incomplete runtime clips")
    report=check_fbx(full,exhibit.clips)
    existing_hotspots={h["id"].lower().replace("_","-") for h in source["hotspots"]}
    if not all(row["hotspot_id"] in existing_hotspots for row in clip_rows):
        raise ValueError(sorted({r["hotspot_id"] for r in clip_rows} - existing_hotspots))
    mapping=[{"file":p.relative_to(destination).as_posix(),"sha256":digest(p),"bytes":p.stat().st_size}
             for p in sorted((destination/"fbx").glob("*.fbx"))]
    manifest={
        "scene_id":name,"title":old["title"],"version":"V4-dynamic-candidate","frame_rate":FPS,"unit":"m",
        "model":{"file":master.relative_to(destination).as_posix(),"sha256":digest(master)},
        "full_fbx":full.relative_to(destination).as_posix(),"runtime_glb":glb.relative_to(destination).as_posix(),
        "runtime_sha256":digest(glb),"static_split_source":old["folder"],
        "clips":clip_rows,"split_fbx":mapping,"cameras":source["cameras"],
        "colliders":source["collision_proxies"],"fbx_reimport":report,"glb_validation":runtime,
        "motion_validation":tracks,
    }
    write(destination/"reports/animation-manifest.json",manifest)
    print(f"{name}: {len(clip_rows)} verified clips, {len(mapping)} FBX",flush=True)


if __name__=="__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()
