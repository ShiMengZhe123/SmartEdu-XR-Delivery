"""Export Chinese art-review assets and reproducible, checked archives."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "delivery/3d"
CHINESE = ROOT / "delivery/中文资产交付/交付V3"
BETWEEN = re.compile(rb'(setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+)"([^"]+)"')
STABLE = (
    "build_curriculum_scenes.py", "curriculum_content.py", "curriculum_theme_exhibits.py",
    "curriculum_theme_specialties.py", "generate_curriculum_v3_textures.py",
    "refine_curriculum_gallery.py", "validate_curriculum_scene_fbx.py", "validate_glb_set.py",
    "render_refined_curriculum_gui.py", "maya_review_center.py", "launch_maya_review_center.mel",
)
WORKSPACE = 'workspace -fr "scene" "scenes";\nworkspace -fr "sourceImages" "sourceimages";\n'
OPEN = r'''@echo off
setlocal
if not defined SMARTEDU_MAYA_EXE set "SMARTEDU_MAYA_EXE=E:\Maya2025\bin\maya.exe"
if not exist "%SMARTEDU_MAYA_EXE%" (
  echo Maya 2025 unavailable. Configure SMARTEDU_MAYA_EXE.
  pause
  exit /b 1
)
for /r "%~dp0." %%F in (*.ma) do start "" "%SMARTEDU_MAYA_EXE%" -proj "%~dp0." -file "%%~fF"
'''


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def entries():
    for record in read(DELIVERY / "catalog.json")["scenes"]:
        folder = ROOT / record["folder"]
        manifest = read(folder / "reports/asset-manifest.json")
        yield record, folder, manifest
    folder = DELIVERY / "SE-DIGITAL-HUMAN-001"
    m = read(folder / "reports/digital-human-manifest.json")
    record = {"scene_id": m["id"], "title": "AI数字人", "asset_display_names": {"Full": "思政课堂原创数字人"},
              "previews": [(folder / item["path"]).relative_to(ROOT).as_posix() for item in m["renders"]]}
    manifest = {"source": m["sourcePath"], "source_sha256": m["sourceSha256"], "exports": [
        {"key": "Full", "fbx": m["fbxPath"], "sha256": m["fbxSha256"],
         "glb": m["modelPath"], "glb_sha256": m["glbSha256"]}
    ]}
    yield record, folder, manifest


def real_copy(source, target, sha=""):
    if sha and digest(source) != sha:
        raise ValueError(f"Source digest mismatch: {source}")
    with source.open("rb") as f:
        if f.read(100).startswith(b"version https://git-lfs.github.com/spec/v1"):
            raise ValueError(f"LFS pointer encountered: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return digest(target)


def maya_copy(source, target, textures):
    target.parent.mkdir(parents=True, exist_ok=True)

    def replace(match):
        previous = match[2].decode("utf-8")
        filename = Path(previous.replace("\\", "/")).name
        if not (textures / filename).is_file():
            raise FileNotFoundError(filename)
        return match[1] + b'"' + ("sourceimages/" + filename).encode("ascii") + b'"'

    target.write_bytes(BETWEEN.sub(replace, source.read_bytes()))
    return digest(target)


def stage_scene(record, folder, manifest, index):
    title = record["title"]
    stage = CHINESE / f"{index:03d}_{title}"
    stage.mkdir(parents=True, exist_ok=True)
    textures = stage / "贴图及材质"
    if (folder / "textures").is_dir():
        shutil.copytree(folder / "textures", textures, ignore=shutil.ignore_patterns("*.fbm"), dirs_exist_ok=True)
    else:
        textures.mkdir(exist_ok=True)
    sourceimages = stage / "sourceimages"
    sourceimages.mkdir(exist_ok=True)
    for texture in textures.glob("*.png"):
        if texture.is_file():
            shutil.copy2(texture, sourceimages / texture.name)
    src = folder / manifest["source"]
    ma = stage / "模型原件" / f"{title}.ma"
    if digest(src) != manifest["source_sha256"]:
        raise ValueError(f"Maya source digest mismatch: {src}")
    sha = maya_copy(src, ma, textures)
    rows = [{"内部编号": record["scene_id"], "类型": "Maya", "中文名称": title, "原始路径": src.relative_to(ROOT).as_posix(),
             "中文路径": ma.relative_to(CHINESE).as_posix(), "SHA256": sha}]
    for asset in manifest["exports"]:
        key = asset["key"]
        label = title + "－" + record["asset_display_names"][key]
        for fmt, sub, hash_key in (("fbx", "FBX三维模型", "sha256"), ("glb", "GLB运行模型", "glb_sha256")):
            source = folder / asset[fmt]
            target = stage / sub / f"{label}.{fmt}"
            sha = real_copy(source, target, asset[hash_key])
            rows.append({"内部编号": record["scene_id"] + "/" + key, "类型": fmt.upper(), "中文名称": label,
                         "原始路径": source.relative_to(ROOT).as_posix(), "中文路径": target.relative_to(CHINESE).as_posix(),
                         "SHA256": sha})
    for path in record["previews"]:
        source = ROOT / path
        filename = "数字人正视效果图.png" if index == 11 else source.name
        real_copy(source, stage / "效果图" / filename)
    for source in (folder / "reports").iterdir():
        if source.is_file() and source.suffix in (".json", ".md"):
            real_copy(source, stage / "验收记录" / source.name)
    for name in STABLE:
        real_copy(ROOT / "assets3d/maya/scripts" / name, stage / "源代码" / name)
    if index == 1:
        for name in ("build_se_scene_001_v3.py", "render_se_scene_001_v3_viewport.py"):
            real_copy(ROOT / "assets3d/maya/scripts" / name, stage / "源代码" / name)
    elif index == 11:
        for name in ("build_digital_human.py", "render_digital_human_viewport.py"):
            real_copy(ROOT / "assets3d/maya/scripts" / name, stage / "源代码" / name)
    (stage / "workspace.mel").write_text(WORKSPACE, encoding="utf-8")
    (stage / "打开Maya模型.bat").write_text(OPEN, encoding="ascii")
    (stage / "打开说明.md").write_text(
        "# 在 Maya 中打开模型\n\n解压完整目录，然后双击 `打开Maya模型.bat`。"
        "也可在 Maya 中将解压目录设为项目，再打开「模型原件」中的文件。"
        "「验收记录」保留原始导出名称。中文文件与原始路径的对照见整套交付清单。\n", encoding="utf-8")
    write_json(stage / "中文模型清单.json", rows)
    return stage, rows


def archive(destination, files, limit=None):
    temporary = destination.with_name(destination.name + ".part")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=4) as package:
        for name, file in sorted(files):
            package.write(file, name)
    with ZipFile(temporary) as package:
        if package.testzip() or len(package.namelist()) != len(set(package.namelist())):
            raise ValueError(f"Invalid Zip archive: {destination}")
    if limit and temporary.stat().st_size >= limit:
        raise ValueError(f"Archive too large: {temporary}")
    temporary.replace(destination)


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def gather_review(output):
    source_paths = [
        "README.md", "打开全部三维模型.bat", "一键启动教学平台.bat", "templates/xr/scene_player.html",
        "apps/xr/views.py", "apps/portal/views.py", "templates/portal/home.html", "tools/seed_browser_demo.py", "tools/build_scene_catalog.py",
        "tools/scene_asset_labels.py", "tools/showcase_scene_assets.py", "tools/export_art_review.py", "tools/validate_chinese_v3_maya.py",
        "tools/export_chatgpt_collaboration.ps1", "delivery/3d/catalog.json",
        "docs/用户手册/用户手册.md", "docs/product-v1/requirements-matrix.md",
        "docs/product-v1/tasks-p00-p15.md", "docs/acceptance/P12-V3交付验收.md",
        "docs/acceptance/P12-V3展陈资料来源.md", "deploy/README.md", "docs/external-blockers.md",
    ]
    files = [(name, ROOT / name) for name in source_paths if (ROOT / name).is_file()]
    dependency_sources = [
        *STABLE, "build_se_scene_001_v3.py", "render_se_scene_001_v3_viewport.py",
        "validate_curriculum_scene_fbx.py", "build_digital_human.py",
    ]
    for name in sorted(set(dependency_sources)):
        files.append(("assets3d/maya/scripts/" + name, ROOT / "assets3d/maya/scripts" / name))
    for folder in ("assets3d/maya/textures/curriculum-v3-content", "docs/招标文件", "docs/evidence/CurriculumV3"):
        for file in (ROOT / folder).rglob("*"):
            if file.is_file():
                files.append((file.relative_to(ROOT).as_posix(), file))
    for sequence, (record, folder, _) in enumerate(entries(), 1):
        base = f"场景与数字人/{sequence:03d}_{record['title']}"
        for path in record["previews"]:
            p = ROOT / path
            files.append((f"{base}/效果图/{p.name}", p))
        for p in (folder / "reports").glob("*"):
            if p.is_file() and p.suffix in (".json", ".md"):
                files.append((f"{base}/验收记录/{p.name}", p))
        p = folder / "textures/content.json"
        if p.is_file():
            files.append((f"{base}/中文展陈内容.json", p))
    manual = ROOT / "docs/用户手册/用户手册.md"
    existing = {name for name, _ in files}
    for referenced in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", manual.read_text(encoding="utf-8")):
        image = (manual.parent / referenced).resolve()
        if image.is_relative_to(ROOT) and image.is_file():
            name = image.relative_to(ROOT).as_posix()
            if name not in existing:
                files.append((name, image))
                existing.add(name)
    for file in sorted(output.glob("*.csv")):
        files.append((file.name, file))
    for name in ("模型包索引.json", "交付说明.md"):
        files.append((name, output / name))
    return files


def stage_models(output):
    model_archives, all_rows = [], []
    for i, (record, folder, manifest) in enumerate(entries(), 1):
        stage, rows = stage_scene(record, folder, manifest, i)
        all_rows.extend(rows)
        filename = f"SmartEdu-{stage.name}.zip"
        destination = output / filename
        archive(destination, [(f.relative_to(stage).as_posix(), f) for f in stage.rglob("*") if f.is_file() and not any(part.endswith(".fbm") for part in f.relative_to(stage).parts)], 100_000_000)
        model_archives.append({"id": record["scene_id"], "title": record["title"], "file": filename,
                               "bytes": destination.stat().st_size, "sha256": digest(destination)})
    with (output / "中文模型名称及路径对照表.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    write_json(output / "模型包索引.json", {"commit": revision(), "packages": model_archives})
    (output / "交付说明.md").write_text(
        "# SmartEdu XR 三维交付\n\n"
        "打开 SmartEdu-Final-Art-Review.zip 查看效果图、展陈内容、验收记录和变更源码。"
        "每个场景模型包包含 Maya 原件、完整与分块 FBX/GLB、贴图、六视角效果图和建模代码。"
        "解压对应场景包后运行「打开Maya模型.bat」。素材正式艺术验收由项目负责人完成。\n",
        encoding="utf-8",
    )


def collaboration(output, review_archive, commit):
    with ZipFile(review_archive) as review:
        files = review.namelist()
    if not files:
        raise ValueError("Missing review evidence")
    stage = ROOT / ".runtime/final-art/collaboration"
    stage.mkdir(parents=True, exist_ok=True)
    checked = [(review_archive.name, review_archive)]
    model_catalog_key = {
        "SmartEdu-Advanced-3D-Review.zip": "advanced",
        "SmartEdu-Final-Delivery-Review.zip": "final",
        "SmartEdu-001-Technical-Review.zip": "final",
        "SmartEdu-010-Technical-Review.zip": "final",
        "SmartEdu-009-Technical-Review.zip": "final",
        "SmartEdu-008-Technical-Review.zip": "final",
        "SmartEdu-002-004-Technical-Review.zip": "final",
        "SmartEdu-005-007-Technical-Review.zip": "final",
        "SmartEdu-Maintenance-Review.zip": "final",
        "SmartEdu-AI-Review.zip": "final",
    }.get(review_archive.name)
    if model_catalog_key:
        for record in read(DELIVERY / "catalog.json")["scenes"]:
            folder = ROOT / record[model_catalog_key]["folder"]
            model = read(folder / "reports/animation-manifest.json")["model"]
            source = folder / model["file"]
            if digest(source) != model["sha256"]:
                raise ValueError(f"Invalid review source {source}")
            checked.append((f"Maya/{record['scene_id']}/{source.name}", source))
    else:
        for record, folder, manifest in entries():
            source = folder / manifest["source"]
            if digest(source) != manifest["source_sha256"]:
                raise ValueError(f"Invalid review source {source}")
            checked.append((f"Maya/{record['scene_id']}/{source.name}", source))
    next_task = stage / "NEXT-CHATGPT-TASK.md"
    if model_catalog_key == "final":
        next_task.write_text(
            "# 负责人审阅\n\n核对最终审阅包的验收证据和未完成事项。"
            "新美术迭代需由项目负责人发起。\n", encoding="utf-8",
        )
    else:
        next_task.write_text(
            "# 下一步\n\n依据真实 Maya 预览与实测报告进行逐馆美术复核。"
            "优先检查展陈密度、展板可读性、机械夹持与真实教学媒体准备。\n",
            encoding="utf-8",
        )
    checked.append((next_task.name, next_task))
    index = stage / "COLLAB-MANIFEST.json"
    write_json(index, {"commit": commit, "art_acceptance": "pending",
                       "files": [{"path": name, "bytes": f.stat().st_size, "sha256": digest(f)} for name, f in checked]})
    checked.append((index.name, index))
    archive(output, checked)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review-archive", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--stage-only", action="store_true")
    parser.add_argument("--review-only", action="store_true")
    a = parser.parse_args()
    if a.review_archive:
        collaboration(a.output, a.review_archive, a.commit or revision())
        return
    a.output.mkdir(parents=True, exist_ok=True)
    if not a.review_only:
        stage_models(a.output)
    if not a.stage_only:
        archive(a.output / "SmartEdu-Final-Art-Review.zip", gather_review(a.output))


if __name__ == "__main__":
    main()
