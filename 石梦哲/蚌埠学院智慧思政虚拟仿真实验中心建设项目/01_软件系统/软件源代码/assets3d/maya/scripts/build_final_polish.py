"""Build one isolated review candidate from its accepted V4 generation inputs."""
from __future__ import annotations

import argparse
import copy
import os
from pathlib import Path
import re
import shutil
import subprocess

from build_advanced_curriculum import c, digest, export_fbx, option, read, samples, write
from advanced_glb_animation import inspect, install_clips, read_glb
from advanced_motion_geometry import Exhibit, bounds
from advanced_motion_program import PROGRAM
from final_polish_art import ceiling, details, edit_motion, finish_materials, panels
from polish_glb_materials import chunks, polish

import json
import maya.standalone
import maya.mel as mel

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "delivery/3d"
CONVERTER=ROOT/"assets3d/tools/fbx2gltf/node_modules/fbx2gltf/bin/Windows_NT/FBX2glTF.exe"
PORTABLE = re.compile(rb'(setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+)"([^"]+)"')


def reopen_fbx(path, expected):
    c.file(new=True,force=True)
    c.currentUnit(linear="m",time="film")
    n=mel.eval(f'FBXRead -f "{path.as_posix()}"; FBXGetTakeCount;')
    takes=[mel.eval(f"FBXGetTakeName {i};") for i in range(1,n+1)]
    option("FBXImportMode -v add")
    try:
        option("FBXImportGenerateLog -v false")
    except RuntimeError:
        pass
    option(f'FBXImport -f "{path.as_posix()}"')
    meshes=[m for m in c.ls(type="mesh",long=True) if not c.getAttr(m+".intermediateObject")]
    with_uv=sum(bool(c.polyEvaluate(m,uvcoord=True)) for m in meshes)
    if not meshes or with_uv!=len(meshes) or not set(expected).issubset(takes):
        raise ValueError(f"{path} import: {len(meshes)} meshes, {with_uv} UV, {takes}")
    return {"takes":takes,"mesh_count":len(meshes),"uv_count":with_uv,
            "curve_count":len(c.ls(type="animCurve") or []),
            "bounds_m":c.exactWorldBoundingBox(meshes)}


def read_track_map(exhibit, doc, clips):
    for animation in doc["animations"]:
        metadata=clips[animation["name"]]
        exhibit.begin(animation["name"],metadata["start_frame"],metadata["end_frame"])
        for channel in animation["channels"]:
            node=doc["nodes"][channel["target"]["node"]]["name"]
            exhibit.active["tracks"].setdefault(node,set()).add(channel["target"]["path"])


def process_materials(source, destination):
    blob=source.read_bytes()
    replaced, changes, skipped=polish(blob)
    # Check against the actual byte chunks and nested properties, including material extensions.
    groups_before=chunks(blob)
    groups_after=chunks(replaced)
    before,after=[json.loads(groups[0][1]) for groups in (groups_before,groups_after)]
    for entry in changes:
        for key in ("metallicFactor","roughnessFactor"):
            pbr=before["materials"][entry["index"]]["pbrMetallicRoughness"]
            pbr[key]=after["materials"][entry["index"]]["pbrMetallicRoughness"][key]
    if before!=after or groups_before[1:]!=groups_after[1:]:
        raise ValueError("The supplied material utility changed additional data")
    with destination.open("xb") as out:
        out.write(replaced)
    return {"source_sha256":digest(source),"sha256":digest(destination),
            "bytes":destination.stat().st_size,"changes":changes,"skipped":skipped}


def animation_audit(data):
    result={}
    for name, record in data.items():
        times=record["times"]
        samples_list=list(record["samples"].values())
        offsets=[0,len(times)//2,len(times)-1]
        result[name]={
            "seconds":[times[i] for i in offsets],
            "target_count":len(samples_list),
            "samples":{node:{kind:[values[i] for i in offsets] for kind,values in state.items()}
                       for node,state in record["samples"].items()},
        }
    return result


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("code",choices=PROGRAM)
    cli.add_argument("--scratch",type=Path,required=True)
    args=cli.parse_args()
    code=args.code
    stable=f"SE-SCENE-{code}"
    row=next(row for row in read(BASE/"catalog.json")["scenes"] if row["scene_id"]==stable)
    original=BASE/"advanced"/stable
    old=read(original/"reports/animation-manifest.json")
    out=BASE/"final"/stable
    if out.exists() and any(out.iterdir()):
        raise RuntimeError(f"Refusing to overwrite candidate {out}")
    staging=args.scratch.resolve()/stable
    staging.mkdir(parents=True,exist_ok=True)
    for folder in ("reports","fbx","glb","viewport-previews","model-source"):
        (out/folder).mkdir(parents=True,exist_ok=True)
    shutil.copytree(original/"textures",out/"textures")
    c.loadPlugin("fbxmaya",quiet=True)
    c.file((original/old["model"]["file"]).as_posix(),open=True,force=True)
    for attribute in c.ls(type="file") or []:
        texture=out/"textures"/Path(c.getAttr(attribute+".fileTextureName")).name
        if not texture.is_file():
            raise FileNotFoundError(texture)
        c.setAttr(attribute+".fileTextureName",texture.as_posix(),type="string")
    c.currentTime(1,update=True)
    exhibit=Exhibit(code)
    ceiling(exhibit,code)
    fixes=panels()
    featured=details(exhibit,code)
    shaders=finish_materials()
    clips={clip["id"]:clip for clip in old["clips"]}
    prior,_=read_glb(original/old["runtime_glb"])
    read_track_map(exhibit,prior,clips)
    edits=edit_motion(code,clips,exhibit)
    c.currentTime(1,update=True)
    feature,bounding=bounds(exhibit.lookup(featured))
    c.select(clear=True)
    source=out/"model-source"/f"{stable}-Final.ma"
    c.file(rename=source.as_posix())
    c.file(save=True,type="mayaAscii")
    data,rest=samples(exhibit)
    write(out/"reports/maya-motion-samples.json",animation_audit(data))
    full=out/"fbx"/f"{stable}-Final-Full.fbx"
    geometry=c.ls("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE",long=True,type="transform")
    export_fbx(full,geometry,exhibit.clips)
    scopes={ "open-book":"ASSET_OPEN_BOOK","zone-history":"GRP_ZONE_HISTORY",
             "V3_BookCase":"ASSET_V3_BOOKCASE","V3_ScrollCase":"ASSET_V3_SCROLLCASE",
             "digital-console":"ASSET_DIGITAL_CONSOLE"}
    split=[{"file":full.relative_to(out).as_posix(),"key":"Full","takes":list(clips)}]
    for group,key in (("GRP_ARCHITECTURE","Architecture"),("GRP_EXHIBITION","Exhibition"),("GRP_FURNITURE","Furniture")):
        paths=c.ls(group,long=True,type="transform")
        if paths and c.listRelatives(paths[0],allDescendents=True,type="mesh"):
            path=out/"fbx"/f"{stable}-{key}.fbx"
            export_fbx(path,paths,{})
            split.append({"file":path.relative_to(out).as_posix(),"key":key,"takes":[]})
    for asset in dict.fromkeys(item["asset_id"] for item in clips.values()):
        scope=scopes.get(asset,asset)
        range_map={k:exhibit.clips[k] for k,v in clips.items() if v["asset_id"]==asset}
        path=out/"fbx"/f"{stable}-{scope}.fbx"
        export_fbx(path,[exhibit.lookup(scope)],range_map)
        split.append({"file":path.relative_to(out).as_posix(),"key":asset,"takes":list(range_map)})

    raw=staging/"converted.glb"
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals",
                    "missing","--input",full.as_posix(),"--output",raw.with_suffix("").as_posix()],check=True)
    tracks=install_clips(raw,data,rest)
    glb=out/"glb"/f"{stable}-Final-Full.glb"
    correction=process_materials(raw,glb)
    mobile=out/"glb"/f"{stable}-Final-Mobile.glb"
    process=subprocess.run([str(ROOT/".venv/Scripts/python.exe"),
                            str(ROOT/"tools/index_advanced_curriculum.py"),
                            "--mobile",str(glb),str(mobile)],check=True,capture_output=True,text=True)
    mobile_info=json.loads(process.stdout)
    runtime=inspect(glb)
    if inspect(mobile)["animations"]!=runtime["animations"] or set(runtime["animations"])!=set(clips):
        raise ValueError(f"Lost a clip in {stable}")
    for item in split:
        path=out/item["file"]
        item.update(sha256=digest(path),bytes=path.stat().st_size)
    record=copy.deepcopy(old)
    record.update(version="Final-review",model={"file":source.relative_to(out).as_posix(),
                                                "sha256":digest(source),"bytes":source.stat().st_size},
                  full_fbx=full.relative_to(out).as_posix(),split_fbx=split,
                  runtime_glb=glb.relative_to(out).as_posix(),runtime_sha256=digest(glb),
                  mobile={**mobile_info,"file":mobile.relative_to(out).as_posix(),"sha256":digest(mobile)},
                  glb_validation=runtime,motion_validation=tracks,
                  final_art={"shaders":shaders,"board_faces":fixes,"featured_object":featured,
                             "feature_bounds":{"center":feature,"extent":bounding},"motion_changes":edits})
    write(out/"reports/material-review.json",correction)
    validation=[dict(file=item["file"],**reopen_fbx(out/item["file"],item["takes"])) for item in split]
    record["fbx_reimport"]=validation[0]
    write(out/"reports/fbx-verification.json",{"passed":len(validation),"results":validation})
    write(out/"reports/animation-manifest.json",record)
    print(f"{stable}: {len(clips)} animations, {len(split)} FBX, {len(correction['changes'])} material entries",flush=True)


if __name__=="__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()
