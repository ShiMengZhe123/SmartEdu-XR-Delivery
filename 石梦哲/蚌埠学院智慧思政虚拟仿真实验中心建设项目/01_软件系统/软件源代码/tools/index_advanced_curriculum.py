"""Index the validated advanced scenes and add a texture-optimized runtime profile."""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"assets3d/maya/scripts"))
from advanced_glb_animation import inspect, read_glb, write_glb

BASE = ROOT/"delivery/3d"
CATALOG = BASE/"catalog.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mobile_profile(source,target):
    document,binary=read_glb(source)
    replacements={}
    total_pixels=0
    reduced_pixels=0
    for image in document.get("images",[]):
        index=image.get("bufferView")
        if index is None:
            continue
        view=document["bufferViews"][index]
        offset=view.get("byteOffset",0)
        payload=binary[offset:offset+view["byteLength"]]
        with Image.open(BytesIO(payload)) as raw:
            total_pixels += raw.width*raw.height
            if max(raw.size)<=1024:
                reduced_pixels += raw.width*raw.height
                continue
            decoded=raw.convert("RGBA")
            decoded.thumbnail((1024,1024),Image.Resampling.LANCZOS)
            reduced_pixels += decoded.width*decoded.height
            stream=BytesIO()
            if decoded.getchannel("A").getextrema()==(255,255):
                decoded.convert("RGB").save(stream,format="JPEG",quality=88,optimize=True)
                image["mimeType"]="image/jpeg"
            else:
                decoded.save(stream,format="PNG",optimize=True)
                image["mimeType"]="image/png"
            replacements[index]=stream.getvalue()
    reduced=bytearray()
    for index,view in enumerate(document.get("bufferViews",[])):
        origin=view.get("byteOffset",0)
        length=view["byteLength"]
        data=replacements.get(index,binary[origin:origin+length])
        reduced.extend(b"\0"*(-len(reduced)%4))
        view["byteOffset"]=len(reduced)
        view["byteLength"]=len(data)
        reduced.extend(data)
    document["buffers"][0]["byteLength"]=len(reduced)
    write_glb(target,document,reduced)
    return {"bytes":target.stat().st_size,"textures_reduced":len(replacements),
            "desktop_texture_pixels":total_pixels,"mobile_texture_pixels":reduced_pixels,
            "geometry_profile":"same_meshes","max_texture_edge":1024}


def build():
    catalog=read(CATALOG)
    for item in catalog["scenes"]:
        root=BASE/"advanced"/item["scene_id"]
        manifest_path=root/"reports/animation-manifest.json"
        report=read(manifest_path)
        detailed=root/report["runtime_glb"]
        mobile=detailed.with_name(detailed.stem+"-Mobile.glb")
        if "mobile" not in report or not mobile.is_file():
            details=mobile_profile(detailed,mobile)
            actual=inspect(mobile)
            if actual["animations"] != report["glb_validation"]["animations"]:
                raise ValueError(f"Mobile lost animation channels: {mobile}")
            report["mobile"]={**details,"file":mobile.relative_to(root).as_posix(),
                              "sha256":digest(mobile)}
        for clip in report["clips"]:
            clip["asset_title"]=item["asset_display_names"].get(clip["asset_id"],clip["title"])
            dynamic={
                "rail_motion":["ADV_RailCars"],"farm_tractor_motion":["Tractor"],
                "boat_route":["ADV_RiverBoat"],"mock_court_roles":["ADV_CourtRole"],
                "classroom_idle":["ADV_ClassroomGuide"],"classroom_walk":["ADV_ClassroomGuide"],
                "classroom_sit":["ADV_ClassroomGuide"],"classroom_stand":["ADV_ClassroomGuide"],
                "classroom_raise":["ADV_ClassroomGuide"],"classroom_talk":["ADV_ClassroomGuide"],
            }
            if clip["id"] in dynamic:
                clip["collision_nodes"]=dynamic[clip["id"]]
        write(manifest_path,report)
        rendered=read(root/"reports/viewport-manifest.json")
        previews=[root/r["path"] for r in rendered["previews"]]
        if len(previews)<6 or any(not p.is_file() for p in previews):
            raise ValueError(f"Missing views for {item['scene_id']}")
        item["advanced"]={"folder":root.relative_to(ROOT).as_posix(),"version":report["version"],
                          "clips":len(report["clips"]),"desktop_glb_bytes":detailed.stat().st_size,
                          "mobile_glb_bytes":mobile.stat().st_size,
                          "previews":[p.relative_to(ROOT).as_posix() for p in previews]}
    catalog["advanced_status"]="技术验证候选，待逐馆艺术签收"
    write(CATALOG,catalog)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mobile",nargs=2,type=Path,metavar=("SOURCE","TARGET"))
    args=parser.parse_args()
    if args.mobile:
        print(json.dumps(mobile_profile(*args.mobile)))
    else:
        build()
