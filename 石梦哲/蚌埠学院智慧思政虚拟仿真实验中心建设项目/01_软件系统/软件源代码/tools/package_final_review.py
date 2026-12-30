"""Create the final-review archive and per-scene portable Chinese model packages."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from export_art_review import ROOT, WORKSPACE, archive, digest, maya_copy, read, real_copy, write_json

WORK=ROOT/".runtime/final-polish"
AUDIT=ROOT/"docs/evidence/CurriculumFinal"
FINAL=ROOT/"delivery/3d/final"
CATALOG=ROOT/"delivery/3d/catalog.json"
BASE_COMMIT="568445b"
MAYA_SOURCES=[
    "advanced_glb_animation.py", "advanced_motion_geometry.py", "advanced_motion_program.py",
    "advanced_motion_tracks.py", "build_advanced_curriculum.py", "build_final_polish.py",
    "build_final_report_helpers.py", "export_final_components.py", "final_polish_art.py",
    "maya_review_center.py", "polish_glb_materials.py",
    "render_advanced_scene_views.py", "render_final_polish.py", "launch_maya_review_center.mel",
]
PORTABLE_OPEN = r'''@echo off
setlocal
if not defined SMARTEDU_MAYA_EXE set "SMARTEDU_MAYA_EXE=E:\Maya2025\bin\maya.exe"
if not exist "%SMARTEDU_MAYA_EXE%" (
  echo Maya 2025 not found. Set SMARTEDU_MAYA_EXE to maya.exe.
  pause
  exit /b 1
)
set "MAYA_APP_DIR=%~dp0.runtime\maya"
if not exist "%MAYA_APP_DIR%\temp" mkdir "%MAYA_APP_DIR%\temp"
set "TEMP=%MAYA_APP_DIR%\temp"
set "TMP=%TEMP%"
for /r "%~dp0." %%F in (*.ma) do start "" "%SMARTEDU_MAYA_EXE%" -proj "%~dp0." -file "%%~fF"
'''


def csv_file(path, values):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(values[0]))
        writer.writeheader()
        writer.writerows(values)


def asset_path(folder,name):
    p=folder/name
    if not p.resolve().is_relative_to(folder.resolve()):
        raise ValueError(f"Unsafe path from manifest: {name}")
    return p


def portable_scene(row, output, pack):
    scene_id=row["scene_id"]
    name=row["title"]
    code=scene_id[-3:]
    folder=ROOT/row["final"]["folder"]
    info=read(folder/"reports/animation-manifest.json")
    portable=WORK/"portable"/f"{code}_{name}"
    textures=portable/"sourceimages"
    textures.mkdir(parents=True,exist_ok=True)
    for path in (folder/"textures").iterdir():
        if path.is_file():
            group="sourceimages" if path.suffix.lower() in (".jpg",".jpeg",".png",".tiff",".tif") else "贴图及材质"
            real_copy(path,portable/group/path.name)
    for path in (folder/"reports").glob("*.json"):
        real_copy(path,portable/"验收记录"/path.name)
    for rel in row["final"]["previews"]:
        picture=ROOT/rel
        real_copy(picture,portable/"效果图"/picture.name)
    for script in MAYA_SOURCES:
        real_copy(ROOT/"assets3d/maya/scripts"/script,portable/"源代码"/script)
    for script in ("export_art_review.py","index_advanced_curriculum.py","index_final_polish.py","package_final_review.py"):
        real_copy(ROOT/"tools"/script,portable/"源代码"/script)
    target=portable/"模型原件"/f"{name}·最终审阅.ma"
    source=asset_path(folder,info["model"]["file"])
    if digest(source)!=info["model"]["sha256"]:
        raise ValueError(f"{scene_id} Maya hash mismatch")
    ma_hash=maya_copy(source,target,textures)
    mapping=[{"scene":scene_id,"id":"Full","profile":"可编辑原件","format":"Maya","label":target.stem,
              "repository_path":source.relative_to(ROOT).as_posix(),
              "package_path":target.relative_to(portable).as_posix(),"bytes":target.stat().st_size,"sha256":ma_hash}]

    def add_asset(key,path,fmt,label,checksum):
        source=asset_path(folder,path)
        relative=f"{'FBX三维模型' if fmt=='FBX' else 'GLB运行模型'}/{name}·{label}.{fmt.lower()}"
        actual=real_copy(source,portable/relative,checksum)
        mapping.append({"scene":scene_id,"id":key,"profile":"场景及动画","format":fmt,"label":label,
                        "repository_path":source.relative_to(ROOT).as_posix(),"package_path":relative,
                        "bytes":source.stat().st_size,"sha256":actual})

    fallback={"Full":"完整动画模型","Architecture":"建筑模型","Exhibition":"展陈模型","Furniture":"家具"}
    for export in info["split_fbx"]:
        label=fallback.get(export["key"],row["asset_display_names"].get(export["key"]))
        if not label:
            label=next(clip["asset_title"] for clip in info["clips"] if clip["asset_id"]==export["key"])
        add_asset(export["key"],export["file"],"FBX",label,export["sha256"])
    add_asset("Full",info["runtime_glb"],"GLB","电脑运行版",info["runtime_sha256"])
    add_asset("Full/mobile",info["mobile"]["file"],"GLB","轻量贴图版",info["mobile"]["sha256"])

    (portable/"workspace.mel").write_text(WORKSPACE,encoding="ascii")
    (portable/"打开Maya模型.bat").write_text(PORTABLE_OPEN,encoding="ascii")
    (portable/"打开说明.md").write_text(
        "# 打开可编辑 Maya 场景\n\n在本地解压完整目录后双击打开脚本。"
        "替代方法是在 Maya 中把此目录设为项目，再打开模型原件。sourceimages 保存与模型对应的贴图和材质资源。"
        "独立编辑器组件及影片另见总索引所列分包。送审状态以验收记录为准。\n",
        encoding="utf-8")
    write_json(portable/"中文模型映射.json",mapping)
    if pack:
        path=output/f"SmartEdu-Final-{code}_{name}.zip"
        archive(path,[(x.relative_to(portable).as_posix(),x) for x in portable.rglob("*")
                      if x.is_file() and not any(p==".runtime" for p in x.relative_to(portable).parts)],
                limit=100_000_000)
        return mapping,{"id":scene_id,"title":name,"file":path.name,"size":path.stat().st_size,"sha256":digest(path),
                         "original_ma":info["model"]["file"],"retained_v3":row["folder"],"retained_v4":row["advanced"]["folder"]}
    return mapping,None


def package_components(row, output):
    scene_id = row["scene_id"]
    title = row["title"]
    folder = ROOT / row["final"]["folder"]
    manifest = folder / "components/manifest.json"
    stage = WORK / "component-packages" / scene_id
    entries = [("组件重导入记录.json", manifest)]
    mapping = []
    for asset in read(manifest)["exports"]:
        label = row["asset_display_names"][asset["key"]]
        for suffix, group, sha_key in (
            ("fbx", "FBX独立组件", "sha256"), ("glb", "GLB独立组件", "glb_sha256"),
        ):
            source = asset_path(folder, asset[suffix])
            relative = f"{group}/{title}·{label}.{suffix}"
            target = stage / relative
            checksum = real_copy(source, target, asset[sha_key])
            entries.append((relative, target))
            mapping.append({
                "scene": scene_id, "id": asset["key"], "profile": "编辑器独立组件",
                "format": suffix.upper(), "label": label, "repository_path": source.relative_to(ROOT).as_posix(),
                "package_path": relative, "bytes": target.stat().st_size, "sha256": checksum,
            })
    relative = "中文组件映射.json"
    write_json(stage / relative, mapping)
    entries.append((relative, stage / relative))
    path = output / f"SmartEdu-Final-Components-{scene_id[-3:]}_{title}.zip"
    archive(path, entries, limit=100_000_000)
    return mapping, {"id": scene_id, "title": title, "file": path.name, "size": path.stat().st_size,
                     "sha256": digest(path), "component_pairs": len(mapping) // 2}


def package_digital_human(output):
    scene_id = "SE-DIGITAL-HUMAN-001"
    title = "思政课堂原创数字人"
    folder = ROOT / "delivery/3d" / scene_id
    reports = folder / "reports"
    manifest = read(reports / "digital-human-manifest.json")
    stage = WORK / "digital-human-package"
    mapping = []
    entries = []
    for fmt, path_key, checksum_key, group in (
        ("Maya", "sourcePath", "sourceSha256", "模型原件"), ("FBX", "fbxPath", "fbxSha256", "FBX三维模型"),
        ("GLB", "modelPath", "glbSha256", "GLB运行模型"),
    ):
        source = asset_path(folder, manifest[path_key])
        relative = f"{group}/{title}{source.suffix}"
        target = stage / relative
        checksum = real_copy(source, target, manifest[checksum_key])
        entries.append((relative, target))
        mapping.append({
            "scene": scene_id, "id": "Full", "profile": "独立数字人", "format": fmt, "label": title,
            "repository_path": source.relative_to(ROOT).as_posix(), "package_path": relative,
            "bytes": target.stat().st_size, "sha256": checksum,
        })
    for name, text in (("workspace.mel", WORKSPACE), ("打开Maya模型.bat", PORTABLE_OPEN)):
        generated = stage / name
        generated.write_text(text, encoding="ascii")
        entries.append((name, generated))
    entries.extend((f"验收记录/{p.name}", p) for p in reports.glob("*.json"))
    for record in manifest["renders"]:
        entries.append(("效果图/数字人正面.png", asset_path(folder, record["path"])))
    for name in ("build_digital_human.py", "render_digital_human_viewport.py"):
        entries.append((f"源代码/{name}", ROOT / "assets3d/maya/scripts" / name))
    archive_path = output / "SmartEdu-Final-Digital-Human.zip"
    archive(archive_path, entries, limit=100_000_000)
    return mapping, {"id": scene_id, "title": title, "file": archive_path.name, "size": archive_path.stat().st_size,
                     "sha256": digest(archive_path), "original_ma": mapping[0]["repository_path"]}


def gather(output,catalog):
    entries=[]
    def add(path,name=None):
        entries.append((name or path.relative_to(ROOT).as_posix(),path))
    changed=subprocess.check_output(["git","diff","--name-only","-z",f"{BASE_COMMIT}..HEAD"],cwd=ROOT)
    allowed={".py",".html",".css",".js",".ps1",".bat",".cs",".xaml",".md",".mel"}
    for text in changed.decode("utf-8").split("\0"):
        path=ROOT/text
        if text and path.is_file() and path.suffix.lower() in allowed and not text.startswith("delivery/"):
            add(path)
    for row in catalog["scenes"]:
        folder=ROOT/row["final"]["folder"]
        for rel in row["final"]["previews"]:
            image=ROOT/rel
            add(image,f"场景效果图/{row['scene_id']}/{image.name}")
        for path in (folder/"reports").glob("*.json"):
            add(path,f"场景验证/{row['scene_id']}/{path.name}")
        add(folder/"components/manifest.json",f"场景验证/{row['scene_id']}/编辑器组件.json")
        content=folder/"textures"/"content.json"
        if content.is_file():
            add(content,f"场景验证/{row['scene_id']}/展陈内容.json")
    for path in AUDIT.iterdir():
        if path.is_file():
            add(path)
    for path in (ROOT/"docs/招标文件").iterdir():
        if path.is_file():
            add(path)
    for text in ("catalog.json","V3原件路径与来源.json"):
        p=CATALOG.parent/text
        if p.is_file():
            add(p)
    for text in ("中文模型名称与路径映射.csv","动画清单.csv","最终交付索引.json","交付摘要.md"):
        add(output/text,text)
    for text in ("docs/acceptance/P12-V3展陈资料来源.md","docs/external-blockers.md","deploy/README.md"):
        path=ROOT/text
        if path.is_file() and not any(a==text for a,_ in entries):
            add(path)
    archive(output/"SmartEdu-Final-Delivery-Review.zip",entries)
    with ZipFile(output/"SmartEdu-Final-Delivery-Review.zip") as z:
        assert len([x for x in z.namelist() if x.startswith("场景效果图/")]) == sum(
            len(row["final"]["previews"]) for row in catalog["scenes"]
        )


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--phase",choices=("prepare","complete"),default="complete")
    option=ap.parse_args()
    output=option.output.resolve()
    if not output.is_relative_to((ROOT/"delivery/正式交付").resolve()):
        raise ValueError("Final delivery must remain on the project D drive")
    output.mkdir(parents=True,exist_ok=True)
    catalog=read(CATALOG)
    mapping=[]
    packages=[]
    components=[]
    clips=[]
    for row in catalog["scenes"]:
        rows,package=portable_scene(row,output,option.phase=="complete")
        mapping.extend(rows)
        if package:
            packages.append(package)
            rows, component_package = package_components(row, output)
            mapping.extend(rows)
            components.append(component_package)
        for clip in read(ROOT/row["final"]["folder"]/"reports/animation-manifest.json")["clips"]:
            clips.append({"scene":row["scene_id"],**{k:clip[k] for k in
                ("id","title","asset_id","start_frame","end_frame","duration_seconds","loop","shared","hotspot_id","teaching")}})
    if option.phase=="prepare":
        return
    human_mapping, human_package = package_digital_human(output)
    mapping.extend(human_mapping)
    videos=sorted((WORK/"video").glob("*.webm"))
    if len(videos)!=10:
        raise ValueError("Review requires ten recorded videos")
    video_archive=output/"SmartEdu-Final-Action-Previews.zip"
    archive(video_archive,[(p.name,p) for p in videos],limit=100_000_000)
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    write_json(output/"最终交付索引.json",
               {"status":"技术候选，待负责人验收","git_commit":commit,"models":packages,"components":components,
                "digital_human":human_package,
                "maya_launcher":"打开全部三维模型.bat",
                "video":{"file":video_archive.name,"sha256":digest(video_archive),
                         "size":video_archive.stat().st_size,
                         "contents":[{"file":p.name,"sha256":digest(p),"bytes":p.stat().st_size} for p in videos]}})
    csv_file(output/"中文模型名称与路径映射.csv",mapping)
    csv_file(output/"动画清单.csv",clips)
    report=ROOT/"docs/acceptance/P12-最终交付审阅.md"
    real_copy(report,output/"交付摘要.md")
    gather(output,catalog)


if __name__=="__main__":
    main()
