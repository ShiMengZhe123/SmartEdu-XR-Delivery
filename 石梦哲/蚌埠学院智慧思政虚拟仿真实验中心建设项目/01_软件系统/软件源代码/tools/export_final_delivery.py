"""Build the final source and Chinese model delivery ZIPs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTGOING = ROOT / "collaboration" / "outgoing"
CN_DELIVERY = ROOT / "delivery" / "\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8"
CN_MODELS = CN_DELIVERY / "\u4e09\u7ef4\u6a21\u578b"
EXCLUDED_PARTS = {
    "__pycache__",
    ".git",
    ".runtime",
    ".venv",
    "node_modules",
    "bin",
    "obj",
    "staticfiles",
}
EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".sqlite3",
    ".log",
    ".zip",
    ".pem",
    ".key",
}


def sha256(path: Path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def allowed(path: Path):
    if any(part in EXCLUDED_PARTS for part in path.parts):
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    return True


def copy_tree(source: Path, target: Path, predicate=None):
    if not source.exists():
        return
    for item in source.rglob("*"):
        if not item.is_file():
            continue
        relative = item.relative_to(source)
        if not allowed(Path(relative)):
            continue
        if predicate and not predicate(item):
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination)


def copy_files(source_root: Path, target: Path, paths):
    for relative in paths:
        source = source_root / relative
        if not source.exists():
            continue
        if source.is_dir():
            copy_tree(source, target / relative)
        elif allowed(source):
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)


def source_stage(stage: Path):
    copy_files(
        ROOT,
        stage,
        [
            "AGENTS.md",
            "README.md",
            "requirements.txt",
            "requirements-production.txt",
            "requirements-docs.txt",
            "apps",
            "config",
            "templates",
            "static",
            "integrations",
            "tools",
            "tests",
            "assets3d/maya/scripts",
            "assets3d/tests",
            "assets3d/manifests",
            "assets3d/preview",
            "deploy",
            "docs",
            "artifacts/xr",
            "client",
            "delivery/3d/catalog.json",
            "delivery/ownership",
            "delivery/\u6b63\u5f0f\u4ea4\u4ed8/SmartEdu-XR-V1.0/README.md",
            "delivery/\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8/\u6a21\u578b\u540d\u79f0\u4e0e\u8def\u5f84\u5bf9\u7167\u8868.csv",
            "delivery/\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8/\u6a21\u578b\u8d44\u4ea7\u6e05\u5355.json",
            "delivery/\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8/\u4e2d\u6587\u6a21\u578b\u9a8c\u8bc1\u62a5\u544a.json",
            "delivery/\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8/\u7d20\u6750\u5e93\u663e\u793a\u540d\u79f0\u8868.csv",
            "collaboration/NEXT-CHATGPT-TASK.md",
            "collaboration/reviews/COLLAB-20261202-003-release-integration.md",
            "collaboration/integrated/COLLAB-20261202-003-release-integration.md",
            "collaboration/reviews/COLLAB-20261202-004-chinese-delivery-tool.md",
            "collaboration/integrated/COLLAB-20261202-004-chinese-delivery.md",
        ],
    )
    (stage / "BUNDLE.md").write_text(
        "# SmartEdu XR source bundle\n\n"
        "Contains source, tests, deployment templates, Chinese delivery tooling, "
        "manual sources and actual screenshots. Model binaries are in separate "
        "Chinese model ZIPs.\n",
        encoding="utf-8",
    )


def model_stage(stage: Path, scene_dirs):
    for folder in scene_dirs:
        source = CN_MODELS / folder
        copy_tree(source, stage / "\u4e09\u7ef4\u6a21\u578b" / folder)
    for name in (
        "\u6a21\u578b\u540d\u79f0\u4e0e\u8def\u5f84\u5bf9\u7167\u8868.csv",
        "\u6a21\u578b\u8d44\u4ea7\u6e05\u5355.json",
        "\u4e2d\u6587\u6a21\u578b\u9a8c\u8bc1\u62a5\u544a.json",
        "\u7d20\u6750\u5e93\u663e\u793a\u540d\u79f0\u8868.csv",
        "README.md",
    ):
        source = CN_DELIVERY / name
        if source.is_file():
            shutil.copy2(source, stage / name)
    copy_tree(
        ROOT / "assets3d" / "maya" / "scripts",
        stage / "Maya\u811a\u672c",
    )
    copy_tree(
        ROOT / "assets3d" / "tests",
        stage / "Maya\u9a8c\u8bc1\u811a\u672c",
    )


def build(kind: str, output: Path):
    commit = os.popen(f'git -C "{ROOT}" rev-parse --short HEAD').read().strip()
    output = output.resolve()
    if output.exists():
        output.unlink()
    with tempfile.TemporaryDirectory(prefix="smartedu-final-") as temporary:
        stage = Path(temporary) / f"SmartEdu-XR-{kind}-{commit}"
        stage.mkdir(parents=True)
        if kind == "source":
            source_stage(stage)
        elif kind == "models-001":
            model_stage(stage, {"001_\u515a\u53f2\u6559\u80b2\u5c55\u9986"})
        elif kind == "models-002-005":
            model_stage(
                stage,
                {
                    "002_\u9769\u547d\u5386\u53f2\u7eaa\u5ff5\u9986",
                    "003_\u4e2d\u56fd\u7cbe\u795e\u8c31\u7cfb\u9986",
                    "004_\u6539\u9769\u5f00\u653e\u6210\u5c31\u9986",
                    "005_\u79d1\u6280\u521b\u65b0\u5b9e\u8df5\u9986",
                },
            )
        elif kind == "models-B":
            model_stage(
                stage,
                {
                    "006_\u4e2d\u534e\u6587\u5316\u4f20\u627f\u9986",
                    "007_\u6cd5\u6cbb\u6559\u80b2\u5c55\u9986",
                    "008_\u6c89\u6d78\u5f0f\u601d\u653f\u8bfe\u5802",
                    "009_\u4e61\u6751\u632f\u5174\u5b9e\u8df5\u9986",
                    "010_\u5730\u65b9\u5386\u53f2\u6587\u5316\u9986",
                    "011_\u601d\u653f\u8bfe\u5802\u6570\u5b57\u4eba",
                },
            )
        else:
            raise ValueError(kind)

        records = []
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                records.append(
                    {
                        "path": path.relative_to(stage).as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": sha256(path),
                    }
                )
        manifest = {
            "bundle": kind,
            "commit": commit,
            "files": records,
            "missing": [],
            "exclusions": [
                ".venv",
                ".runtime",
                ".git",
                "node_modules",
                "bin",
                "obj",
                "*.sqlite3",
                "*.pem",
                "*.key",
                "*.log",
            ],
        }
        (stage / "COLLAB-MANIFEST.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(stage.parent).as_posix())
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        forbidden = [
            name
            for name in names
            if any(part in name for part in (".venv", "node_modules", "/.git/"))
            or name.endswith((".sqlite3", ".pem", ".key", ".env"))
        ]
        if forbidden:
            raise RuntimeError(f"forbidden archive entries: {forbidden}")
        for info in archive.infolist():
            if info.filename.endswith((".ma", ".fbx", ".glb")) and info.file_size < 1024:
                raise RuntimeError(f"model pointer or empty model: {info.filename}")
    result = {
        "bundle": kind,
        "path": str(output),
        "bytes": output.stat().st_size,
        "MiB": round(output.stat().st_size / 1024 / 1024, 2),
        "files": len(names),
        "sha256": sha256(output),
        "commit": commit,
    }
    if result["MiB"] >= 100:
        raise RuntimeError(f"bundle exceeds 100 MiB: {result}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["source", "models-001", "models-002-005", "models-B"])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    commit = os.popen(f'git -C "{ROOT}" rev-parse --short HEAD').read().strip()
    default_names = {
        "source": f"SmartEdu-XR-source-{commit}.zip",
        "models-001": f"SmartEdu-XR-models-001-{commit}.zip",
        "models-002-005": f"SmartEdu-XR-models-002-005-{commit}.zip",
        "models-B": f"SmartEdu-XR-models-B-{commit}.zip",
    }
    build(args.kind, args.output or OUTGOING / default_names[args.kind])
