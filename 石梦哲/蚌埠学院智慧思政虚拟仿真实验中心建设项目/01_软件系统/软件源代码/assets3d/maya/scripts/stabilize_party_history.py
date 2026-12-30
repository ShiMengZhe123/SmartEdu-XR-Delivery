"""Repair the current gallery and re-export only affected delivery files."""

import argparse
import json
from pathlib import Path
import re
import subprocess

import maya.cmds as c
import maya.standalone

from advanced_glb_animation import inspect, install_clips, read_glb, write_glb
from advanced_motion_geometry import Exhibit, bounds
from build_advanced_curriculum import export_fbx, samples
from build_final_polish import BASE, CONVERTER, ROOT, digest, process_materials, read, read_track_map, reopen_fbx, write

FINAL = BASE / "final/SE-SCENE-001"


def box(node):
    return c.exactWorldBoundingBox(node)


def repair():
    """Keep a single textured face per panel and leave physical clearance around it."""
    audit = {"boards": [], "duplicates_removed": [], "decoration_offsets_m": {}}
    for number in range(1, 25):
        prefix = f"BOARD_{number:02d}"
        node = f"ASSET_{prefix}"
        face = f"{prefix}_Content"
        back = f"{prefix}_Back"
        old_box = box(face)
        x, y, z = bounds(back)[0]
        center = -15.84 + ((number - 1) % 12) * 2.88
        c.scale(1, 1, .86, node, relative=True, worldSpace=True, pivot=(x,y,z))
        c.move(0, 0, center-z, node, relative=True, worldSpace=True)
        for glow in c.ls(f"{prefix}_WashGlow*", type="transform"):
            current = bounds(glow)[0][2]
            c.move(0,0,center-current,glow,relative=True,worldSpace=True)
        # White wash strips are stacked at the same height and depth after centering.
        strips=sorted(c.ls(f"{prefix}_WashGlow*",type="transform"))
        if len(strips)==2:
            first, second=map(box,strips)
            if max(abs(a-b) for a,b in zip(first,second))<.001:
                c.delete(strips[1])
                audit["duplicates_removed"].append(strips[1])
        n = box(face)
        b = box(back)
        separation = n[0]-b[3] if x<0 else b[0]-n[3]
        if separation < .030:
            c.move((1 if x<0 else -1)*(.032-separation),0,0,face,relative=True,worldSpace=True)
        n=box(face)
        normal=1 if x<0 else -1
        audit["boards"].append({"id":number,"node":face,"old_bounds":old_box,"bounds":n,
                                "anchor":[n[0]+normal*.065,n[4]-.20,(n[2]+n[5])/2]})
    for side in (audit["boards"][:12],audit["boards"][12:]):
        for left,right in zip(side,side[1:]):
            if right["bounds"][2]-left["bounds"][5]<.32:
                raise ValueError("Insufficient board artwork clearance")

    # Two coincident central strips had the same extent and height. Retain the guide strip.
    c.delete("V3_EntryRoute_01")
    audit["duplicates_removed"].append("V3_EntryRoute_01")
    for pattern, delta in (("V3_WallWood_*",.018),("V3_WallInset_*",.029),("V3_WallReveal_*",.021)):
        for mesh in c.ls(pattern,type="transform"):
            direction=1 if bounds(mesh)[0][0]<0 else -1
            c.move(direction*delta,0,0,mesh,relative=True,worldSpace=True)
            audit["decoration_offsets_m"][mesh]=delta
    cover=box("DIG_ScreenGlass")
    screen=box("DIG_ScreenContent")
    c.move(0,cover[4]+.002-screen[4],0,"DIG_ScreenContent",relative=True,worldSpace=True)
    audit["console_face_over_glass_m"]=box("DIG_ScreenContent")[1]-cover[4]
    for camera in c.ls("CAM_*",type="transform"):
        shape=c.listRelatives(camera,shapes=True,type="camera")[0]
        c.setAttr(shape+".nearClipPlane",.09)
        c.setAttr(shape+".farClipPlane",135 if camera=="CAM_TopStructure" else 100)
    return audit


def fix_glass(path):
    """FBX converter exports low alpha but declares glass OPAQUE."""
    doc,binary=read_glb(path)
    changes=[]
    for material in doc["materials"]:
        if not re.fullmatch(r"(?:MAT_glass|ADV_M_Glass001)(?:_[0-9]+)?",material["name"],re.I):
            continue
        pbr=material["pbrMetallicRoughness"]
        alpha=pbr["baseColorFactor"][3]
        if not 0 < alpha < .65:
            raise ValueError(f"Unexpected glass alpha: {material['name']} {alpha}")
        material["alphaMode"]="BLEND"
        material["doubleSided"]=False
        pbr.update(metallicFactor=0,roughnessFactor=.24)
        changes.append({"material":material["name"],"alpha":alpha})
    if changes:
        write_glb(path,doc,binary)
    return changes


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",type=Path,required=True)
    args=parser.parse_args()
    stage=args.stage.resolve()
    if not stage.is_relative_to(ROOT/".runtime"):
        raise ValueError("Use project runtime staging")
    manifest=read(FINAL/"reports/animation-manifest.json")
    prior_hash=manifest["model"]["sha256"]
    source=FINAL/manifest["model"]["file"]
    if digest(source)!=prior_hash:
        raise ValueError("Current Maya master hash has changed")
    for prefix in ("model-source","fbx","glb","reports"):
        (stage/prefix).mkdir(parents=True,exist_ok=True)
    c.loadPlugin("fbxmaya",quiet=True)
    c.file(source.as_posix(),open=True,force=True,prompt=False)
    c.currentTime(1,update=True)
    audit=repair()
    exhibit=Exhibit("001")
    clips={clip["id"]:clip for clip in manifest["clips"]}
    previous,_=read_glb(FINAL/manifest["runtime_glb"])
    read_track_map(exhibit,previous,clips)
    baked, rest=samples(exhibit)
    updated=stage/manifest["model"]["file"]
    c.file(rename=updated.as_posix())
    c.file(save=True,type="mayaAscii")
    manifest["model"].update(sha256=digest(updated),bytes=updated.stat().st_size)
    scopes={
        "Full":("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE"),
        "Architecture":("GRP_ARCHITECTURE",),
        "Exhibition":("GRP_EXHIBITION",),
        "digital-console":("ASSET_DIGITAL_CONSOLE",),
    }
    affected=[item for item in manifest["split_fbx"] if item["key"] in scopes]
    for item in affected:
        roots=c.ls(*scopes[item["key"]],long=True,type="transform")
        takes={key:exhibit.clips[key] for key in item["takes"]}
        export_fbx(stage/item["file"],roots,takes)
        path=stage/item["file"]
        item.update(sha256=digest(path),bytes=path.stat().st_size)
    raw=stage/"full-raw.glb"
    subprocess.run([str(CONVERTER),"--binary","--pbr-metallic-roughness","--compute-normals","missing",
                    "--input",str(stage/manifest["full_fbx"]),"--output",str(raw.with_suffix(""))],check=True)
    manifest["motion_validation"]=install_clips(raw,baked,rest)
    desktop=stage/manifest["runtime_glb"]
    correction=process_materials(raw,desktop)
    audit["glass"]=fix_glass(desktop)
    correction.update(sha256=digest(desktop),bytes=desktop.stat().st_size,glass=audit["glass"])
    manifest["runtime_sha256"]=digest(desktop)
    manifest["glb_validation"]=inspect(desktop)
    mobile=stage/manifest["mobile"]["file"]
    payload=subprocess.check_output([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"tools/index_advanced_curriculum.py"),
                                     "--mobile",str(desktop),str(mobile)],text=True)
    manifest["mobile"].update(json.loads(payload),sha256=digest(mobile))
    if manifest["glb_validation"]["animations"]!=inspect(mobile)["animations"] or set(clips)!=set(inspect(mobile)["animations"]):
        raise ValueError("Unexpected motion after gallery stabilization")
    tests=read(FINAL/"reports/fbx-verification.json")
    checks={item["file"]:item for item in tests["results"]}
    for item in affected:
        validation=reopen_fbx(stage/item["file"],item["takes"])
        checks[item["file"]]={"file":item["file"],**validation}
    manifest["fbx_reimport"]=checks[manifest["full_fbx"]]
    audit.update(baseline_sha256=prior_hash,verified_fbx=[item["file"] for item in affected])
    gallery=read(FINAL/"reports/party-history-gallery.json")
    gallery["boards"]=audit["boards"]
    write(stage/"reports/party-history-gallery.json",gallery)
    write(stage/"reports/visual-stability.json",audit)
    write(stage/"reports/animation-manifest.json",manifest)
    write(stage/"reports/fbx-verification.json",{"passed":len(checks),"results":list(checks.values())})
    write(stage/"reports/material-review.json",correction)
    print(f"Repaired {len(audit['boards'])} boards, updated {len(affected)} FBX, {len(audit['glass'])} glass materials.",flush=True)


if __name__=="__main__":
    maya.standalone.initialize()
    try:
        main()
    finally:
        maya.standalone.uninitialize()
