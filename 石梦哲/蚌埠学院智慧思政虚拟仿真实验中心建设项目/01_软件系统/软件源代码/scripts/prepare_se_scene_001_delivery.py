"""Assemble SE-SCENE-001 delivery folders from the editable asset workspace."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCENE_ID = "SE-SCENE-001"
SOURCE = ROOT / "assets3d"
DELIVERY = ROOT / "delivery" / "3d" / SCENE_ID
SOURCE_TENDER = Path(
    r"C:\Users\lenovo\xwechat_files\wxid_3ywztrkhrzyg12_b669"
    r"\msg\file\2026-12\91  蚌埠学院智慧思政虚拟仿真实验中心建设项目.docx"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def git_snapshot() -> tuple[str, str]:
    head = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    if not head.startswith("ref: "):
        return "detached", head
    ref = head.removeprefix("ref: ")
    ref_file = ROOT / ".git" / ref
    if ref_file.exists():
        return ref.removeprefix("refs/heads/"), ref_file.read_text(
            encoding="utf-8"
        ).strip()
    packed = ROOT / ".git" / "packed-refs"
    if packed.exists():
        for line in packed.read_text(encoding="utf-8").splitlines():
            if line.endswith(f" {ref}"):
                return ref.removeprefix("refs/heads/"), line.split()[0]
    return ref.removeprefix("refs/heads/"), "unavailable"


def copy_file(source: Path, target_dir: Path, *, name: str | None = None) -> Path:
    if not source.is_file():
        raise FileNotFoundError(source)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (name or source.name)
    if target.exists():
        target.chmod(0o666)
    shutil.copyfile(source, target)
    return target


def main() -> None:
    folders = {
        "tender": DELIVERY / "01-tender-documents",
        "effects": DELIVERY / "02-effect-images",
        "maya_renders": DELIVERY / "02-effect-images" / "maya-renders",
        "concept": DELIVERY / "02-effect-images" / "chatgpt-concept",
        "model": DELIVERY / "03-model-source",
        "fbx": DELIVERY / "04-fbx",
        "glb": DELIVERY / "05-GLB",
        "textures": DELIVERY / "06-textures-materials" / "textures",
        "materials": DELIVERY / "06-textures-materials" / "materials",
        "source": DELIVERY / "07-source-code",
        "three_preview": DELIVERY / "07-source-code" / "threejs-preview",
        "api_source": DELIVERY / "07-source-code" / "integration-api",
        "client_source": DELIVERY / "07-source-code" / "windows-client",
        "acceptance": DELIVERY / "08-acceptance",
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)

    (DELIVERY / "README.md").write_text(
        "# SE-SCENE-001 党史教育展馆\n\n"
        "状态：候选艺术样板，等待 ChatGPT 艺术审核及项目负责人确认。\n\n"
        "- 制作工具：Autodesk Maya 2025\n"
        "- 单位：米；Y 轴向上\n"
        "- 当前不计入正式十套 P12 场景\n\n"
        "目录包含招标资料、Maya 实际效果图、可编辑模型、分块 FBX、GLB、"
        "贴图材质、源代码及验收报告。\n",
        encoding="utf-8",
    )

    copied: list[Path] = []
    if SOURCE_TENDER.exists():
        copied.append(
            copy_file(
                SOURCE_TENDER,
                folders["tender"],
                name="蚌埠学院智慧思政虚拟仿真实验中心建设项目.docx",
            )
        )
    copied.append(
        copy_file(
            ROOT / "docs" / "source" / "原始采购需求.extracted.txt",
            folders["tender"],
        )
    )

    (folders["concept"] / "README.md").write_text(
        "# ChatGPT 概念设计\n\n"
        "当前尚未收到 ChatGPT 正式概念设计图或新建模脚本。收到后将先进入\n"
        "`collaboration/incoming/`，完成兼容性、安全和许可证审核后再替换或增补本目录。\n",
        encoding="utf-8",
    )

    for path in sorted((SOURCE / "maya" / "renders" / SCENE_ID).glob("*.png")):
        copied.append(copy_file(path, folders["maya_renders"]))

    copied.append(
        copy_file(
            SOURCE / "maya" / "scenes" / f"{SCENE_ID}.ma",
            folders["model"],
        )
    )
    for path in sorted((SOURCE / "exports" / "fbx" / SCENE_ID).glob("*.fbx")):
        copied.append(copy_file(path, folders["fbx"]))
    copied.append(
        copy_file(
            SOURCE / "exports" / "glb" / SCENE_ID / f"{SCENE_ID}-Full.glb",
            folders["glb"],
        )
    )

    for path in sorted((SOURCE / "maya" / "textures" / SCENE_ID).glob("*.png")):
        copied.append(copy_file(path, folders["textures"]))
    copied.append(
        copy_file(
            SOURCE / "maya" / "materials" / SCENE_ID / "materials.json",
            folders["materials"],
        )
    )
    remap_script = ROOT / "scripts" / "remap_se_scene_001_delivery.py"
    subprocess.run(
        [
            r"E:\Maya2025\bin\mayapy.exe",
            str(remap_script),
            "--scene",
            str(folders["model"] / f"{SCENE_ID}.ma"),
            "--textures",
            str(folders["textures"]),
        ],
        cwd=ROOT,
        check=True,
    )

    for name in (
        "build_se_scene_001.py",
        "render_se_scene_001.py",
    ):
        copied.append(
            copy_file(SOURCE / "maya" / "scripts" / name, folders["source"])
        )
    copied.append(
        copy_file(
            SOURCE / "maya" / "textures" / SCENE_ID / "generate_textures.ps1",
            folders["source"],
        )
    )
    for name in (
        "validate_se_scene_001_exports.py",
        "verify_se_scene_001_asset.py",
    ):
        copied.append(copy_file(SOURCE / "tests" / name, folders["source"]))
    copied.append(copy_file(remap_script, folders["source"]))
    copied.append(
        copy_file(
            ROOT / "scripts" / "prepare_se_scene_001_delivery.py",
            folders["source"],
        )
    )
    copied.append(
        copy_file(
            ROOT / "scripts" / "verify_se_scene_001_delivery.py",
            folders["source"],
        )
    )
    for name in (
        "index.html",
        "viewer.js",
        "style.css",
        "favicon.svg",
        "package.json",
        "package-lock.json",
    ):
        copied.append(
            copy_file(SOURCE / "preview" / name, folders["three_preview"])
        )
    for name in (
        "urls.py",
        "views.py",
        "serializers.py",
        "models.py",
        "authentication.py",
    ):
        copied.append(
            copy_file(ROOT / "apps" / "api" / name, folders["api_source"])
        )
    copied.append(
        copy_file(
            ROOT / "apps" / "resources" / "models.py",
            folders["api_source"],
            name="resources_models.py",
        )
    )
    copied.append(
        copy_file(
            ROOT / "apps" / "courses" / "models.py",
            folders["api_source"],
            name="courses_models.py",
        )
    )
    copied.append(
        copy_file(
            ROOT / "apps" / "courses" / "permissions.py",
            folders["api_source"],
            name="course_permissions.py",
        )
    )
    for relative in (
        "MainWindow.xaml",
        "MainWindow.xaml.cs",
        "Models/ApiModels.cs",
        "Services/ApiClient.cs",
        "Services/LocalStateStore.cs",
    ):
        source = ROOT / "client" / "SmartEdu.Desktop" / relative
        copied.append(
            copy_file(
                source,
                folders["client_source"] / source.parent.name,
                name=source.name,
            )
        )

    (folders["model"] / "TEXTURE_LINKING.md").write_text(
        "# 贴图路径说明\n\n"
        "交付版 `.ma` 中的贴图路径已重映射到本交付目录的 "
        "`06-textures-materials/textures/`。若移动整个交付目录，请使用 "
        "`07-source-code/remap_se_scene_001_delivery.py` 重新映射并保存场景。\n",
        encoding="utf-8",
    )

    for name in (
        f"{SCENE_ID}.manifest.json",
        f"{SCENE_ID}-renders.json",
        f"{SCENE_ID}-reimport-validation.json",
        f"{SCENE_ID}-asset-verification.json",
        f"{SCENE_ID}-render.log",
    ):
        copied.append(
            copy_file(SOURCE / "manifests" / name, folders["acceptance"])
        )
    copied.append(
        copy_file(
            ROOT / "docs" / "acceptance" / f"{SCENE_ID}.md",
            folders["acceptance"],
        )
    )

    manifest_records = [
        {
            "path": str(path.relative_to(DELIVERY)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        for path in sorted(set(copied))
    ]
    source_branch, source_commit = git_snapshot()
    manifest = {
        "sceneId": SCENE_ID,
        "status": "candidate-awaiting-art-and-owner-review",
        "formalScenarioCount": 0,
        "sourceBranch": source_branch,
        "sourceCommit": source_commit,
        "generatedAt": datetime.now().astimezone().isoformat(),
        "notes": [
            "Current scene is an original Codex baseline.",
            "ChatGPT formal concept design is not supplied yet.",
            "No FBX, GLB, render or validation result is simulated.",
        ],
        "files": manifest_records,
    }
    (DELIVERY / "DELIVERY_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(DELIVERY)
    print(f"files={len(manifest_records)}")
    print(f"bytes={sum(item['bytes'] for item in manifest_records)}")


if __name__ == "__main__":
    main()

