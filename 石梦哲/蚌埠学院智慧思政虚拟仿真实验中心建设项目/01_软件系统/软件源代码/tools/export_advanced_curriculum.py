"""Package the current advanced review, videos and portable Chinese Maya projects."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import shutil

from export_art_review import OPEN, ROOT, WORKSPACE, archive, digest, maya_copy, read, real_copy, revision, write_json

CATALOG = ROOT / "delivery/3d/catalog.json"
EVIDENCE = ROOT / "docs/evidence/CurriculumAdvanced"
ADVANCED = ROOT / "delivery/3d/advanced"
CACHE = ROOT / ".runtime/advanced"
CODE = (
    "assets3d/maya/scripts/advanced_motion_geometry.py",
    "assets3d/maya/scripts/advanced_motion_program.py",
    "assets3d/maya/scripts/advanced_motion_tracks.py",
    "assets3d/maya/scripts/build_advanced_curriculum.py",
    "assets3d/maya/scripts/advanced_glb_animation.py",
    "assets3d/maya/scripts/render_advanced_scene_views.py",
    "assets3d/maya/scripts/validate_advanced_fbx.py",
    "assets3d/maya/scripts/validate_advanced_portable.py",
    "assets3d/maya/scripts/maya_review_center.py",
    "assets3d/maya/scripts/launch_maya_review_center.mel",
    "static/js/xr-motion.js",
    "static/js/xr-player.js",
    "static/js/xr-editor.js",
    "static/css/xr.css",
    "templates/xr/scene_player.html",
    "templates/xr/scene_editor.html",
    "apps/xr/models.py",
    "apps/xr/permissions.py",
    "apps/xr/services.py",
    "apps/xr/views.py",
    "apps/xr/validation.py",
    "apps/xr/tests.py",
    "apps/xr/migrations/0005_sceneasset_animation_clips.py",
    "apps/xr/migrations/0006_mobile_scene_glb.py",
    "config/xr_websocket.py",
    "tools/showcase_scene_assets.py",
    "tools/index_advanced_curriculum.py",
    "tools/export_advanced_curriculum.py",
    "tools/export_art_review.py",
    "打开全部三维模型.bat",
)
SPECIAL = {
    "ASSET_OPEN_BOOK":"open-book", "GRP_ZONE_HISTORY":"zone-history",
    "ASSET_V3_BOOKCASE":"V3_BookCase","ASSET_V3_SCROLLCASE":"V3_ScrollCase",
    "ASSET_DIGITAL_CONSOLE":"digital-console",
}


def fbx_label(row, document, relative):
    if relative == document["full_fbx"]:
        return "完整带动画模型"
    key = Path(relative).stem.removeprefix(row["scene_id"]+"-")
    asset = SPECIAL.get(key,key)
    return row["asset_display_names"].get(asset,asset)


def package_scene(output,row):
    folder=ROOT/row["advanced"]["folder"]
    document=read(folder/"reports/animation-manifest.json")
    scene_id,title=row["scene_id"],row["title"]
    number=scene_id[-3:]
    target=CACHE/"portable"/f"{number}_{title}"
    target.mkdir(parents=True,exist_ok=True)
    textures=target/"sourceimages"
    textures.mkdir(exist_ok=True)
    for tex in (folder/"textures").iterdir():
        if tex.is_file():
            real_copy(tex, target/"贴图及材质"/tex.name)
            if tex.suffix.lower() in {".png",".jpg",".jpeg",".tif",".tga"}:
                real_copy(tex,textures/tex.name)
    seen=set()
    records=[]
    def record(old,new,kind,sha=""):
        source=folder/old
        dest=target/new
        if new in seen:
            raise ValueError(f"Duplicate Chinese path: {new}")
        seen.add(new)
        if kind=="Maya":
            if digest(source)!=sha:
                raise ValueError(f"Source hash mismatch: {source}")
            checksum=maya_copy(source,dest,textures)
        else:
            checksum=real_copy(source,dest,sha)
        records.append({"scene_id":scene_id,"type":kind,"name":dest.stem,
                        "source":source.relative_to(ROOT).as_posix(),
                        "package_path":new,"sha256":checksum})

    record(document["model"]["file"],f"模型原件/{title}·动态版.ma","Maya",document["model"]["sha256"])
    for fbx in document["split_fbx"]:
        label=fbx_label(row,document,fbx["file"])
        record(fbx["file"],f"FBX三维模型/{title}·{label}.fbx","FBX",fbx["sha256"])
    record(document["runtime_glb"],f"GLB运行模型/{title}·电脑运行版.glb","GLB",document["runtime_sha256"])
    mobile=document["mobile"]
    record(mobile["file"],f"GLB运行模型/{title}·轻量贴图版.glb","GLB",mobile["sha256"])
    for preview in row["advanced"]["previews"]:
        source=ROOT/preview
        real_copy(source,target/"效果图"/source.name)
    for source in (folder/"reports").glob("*.json"):
        real_copy(source,target/"验收记录"/source.name)
    for source in (path for path in CODE if path.startswith("assets3d/maya/scripts/")):
        p=ROOT/source
        real_copy(p,target/"源代码"/p.name)
    (target/"workspace.mel").write_text(WORKSPACE,encoding="ascii")
    (target/"打开Maya模型.bat").write_text(OPEN,encoding="ascii")
    (target/"打开说明.md").write_text(
        "# Maya 动态场景\n\n解压完整目录后双击根目录的打开脚本，或在 Maya 中将本目录设为项目。"
        "按验收记录中的动画清单选择 24 帧/秒时间轴范围。技术审阅候选。\n",encoding="utf-8")
    write_json(target/"中文模型映射.json",records)
    destination=output/f"SmartEdu-Advanced-{number}_{title}.zip"
    archive(destination,[(p.relative_to(target).as_posix(),p) for p in target.rglob("*")
                         if p.is_file() and not any(q.endswith(".fbm") for q in p.relative_to(target).parts)],
            limit=100_000_000)
    return records,{"scene":scene_id,"title":title,"file":destination.name,"bytes":destination.stat().st_size,
                    "sha256":digest(destination)}


def package_review(output, catalog, overview, code, workbook):
    files = [(path,ROOT/path) for path in code]
    for row in catalog["scenes"]:
        folder=ROOT/row["advanced"]["folder"]
        for p in (folder/"viewport-previews").glob("*.png"):
            files.append((f"最新效果图/{row['scene_id']}_{row['title']}/{p.name}",p))
        for p in (folder/"reports").glob("*.json"):
            files.append((f"场景验收/{row['scene_id']}/{p.name}",p))
        for p in (folder/"textures").glob("*.json"):
            files.append((f"展陈正文/{row['scene_id']}/{p.name}",p))
    for file in EVIDENCE.iterdir():
        if file.is_file():
            files.append((f"应用验证/{file.name}",file))
    for p in overview:
        files.append((p.name,p))
    for name in ("模型包与视频索引.json","中文模型名称与路径对照表-V4.csv"):
        files.append((name,output/name))
    files.append(("动画映射.csv",workbook))
    archive(output/"SmartEdu-Advanced-3D-Review.zip",files)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--review-only",action="store_true")
    mode.add_argument("--models-only",action="store_true")
    a=parser.parse_args()
    output=a.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    catalog=read(CATALOG)
    mapping,models,clips=[],[],[]
    for row in catalog["scenes"]:
        if not a.review_only:
            results,item=package_scene(output,row)
            mapping.extend(results)
            models.append(item)
        for clip in read(ROOT/row["advanced"]["folder"]/"reports/animation-manifest.json")["clips"]:
            fields=("id","title","asset_title","start_frame","end_frame","duration_seconds",
                    "hotspot_id","loop","shared","trigger","reset","teaching")
            clips.append({"scene":row["scene_id"],**{key:clip[key] for key in fields}})
    if not a.review_only:
        path=output/"中文模型名称与路径对照表-V4.csv"
        with path.open("w",encoding="utf-8-sig",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(mapping[0]))
            writer.writeheader()
            writer.writerows(mapping)
        media=sorted((CACHE/"video").glob("*.webm"))
        if len(media)!=10:
            raise ValueError("Exactly 10 recorded browser videos expected")
        package=output/"SmartEdu-Advanced-Action-Previews.zip"
        archive(package,[(p.name,p) for p in media],limit=100_000_000)
        write_json(output/"模型包与视频索引.json",{
            "commit":revision(),"status":"技术验证候选","models":models,
            "video":{"file":package.name,"bytes":package.stat().st_size,"sha256":digest(package),
                     "entries":[{"file":p.name,"bytes":p.stat().st_size,"sha256":digest(p)} for p in media]},
        })
    if a.models_only:
        return
    if a.review_only:
        index=output/"模型包与视频索引.json"
        current=read(index)
        current["commit"]=revision()
        write_json(index,current)
    workbook=output/"动画映射-V4.csv"
    with workbook.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(clips[0]))
        writer.writeheader()
        writer.writerows(clips)
    docs=(ROOT/"README.md",ROOT/"docs/用户手册/用户手册.md",
          ROOT/"docs/acceptance/P12-V4动态场景验收.md",ROOT/"docs/product-v1/requirements-matrix.md",
          ROOT/"docs/acceptance/P12-V3展陈资料来源.md",ROOT/"docs/external-blockers.md")
    package_review(output,catalog,docs,(*CODE,"delivery/3d/catalog.json"),workbook)


if __name__=="__main__":
    main()
