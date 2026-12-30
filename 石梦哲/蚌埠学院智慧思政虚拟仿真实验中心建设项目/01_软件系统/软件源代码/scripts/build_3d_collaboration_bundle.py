"""Build a small, allowlisted 3D collaboration source archive."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "collaboration" / "SmartEdu-XR-3D-Collaboration.zip"
ARCHIVE_ROOT = "SmartEdu-XR-3D-Collaboration"
PREVIEW_SCRIPT = ROOT / "scripts" / "compact_collaboration_previews.ps1"
PREVIEW_FILES = (
    (
        "assets3d/maya/renders/hall_visitor_eye.png",
        "assets3d/maya/renders/hall_visitor_eye-preview.jpg",
        "hall_visitor_eye.jpg",
    ),
    (
        "assets3d/maya/renders/hall_gallery_wide.png",
        "assets3d/maya/renders/hall_gallery_wide-preview.jpg",
        "hall_gallery_wide.jpg",
    ),
    (
        "docs/evidence/P06/threejs-glb-loaded.png",
        "docs/evidence/P06/threejs-glb-loaded-preview.jpg",
        "threejs-glb-loaded.jpg",
    ),
)

SOURCE_FILES = (
    "AGENTS.md",
    "collaboration/README.md",
    "requirements.txt",
    "docs/product-v1/requirements-matrix.md",
    "docs/product-v1/tasks-p07-p13.md",
    "docs/3d-asset-pipeline.md",
    "docs/client-api.md",
    "docs/windows-client.md",
    "docs/evidence/P06/client-verification.json",
    "assets3d/README.md",
    "assets3d/maya/README.md",
    "assets3d/maya/scenes/original_ideological_education_hall.ma",
    "assets3d/maya/scripts/build_ideological_hall.py",
    "assets3d/maya/scripts/render_viewport_previews.py",
    "assets3d/maya/scripts/render_viewport_previews.mel",
    "assets3d/maya/scripts/run_render_previews_with_log.py",
    "assets3d/maya/scripts/userSetup.py",
    "assets3d/manifests/original_ideological_education_hall.manifest.json",
    "assets3d/manifests/asset-bundle-verification.json",
    "assets3d/preview/index.html",
    "assets3d/preview/viewer.js",
    "assets3d/preview/style.css",
    "assets3d/preview/favicon.svg",
    "assets3d/preview/package.json",
    "assets3d/preview/package-lock.json",
    "apps/api/urls.py",
    "apps/api/views.py",
    "apps/api/serializers.py",
    "apps/api/models.py",
    "apps/api/authentication.py",
    "apps/resources/models.py",
    "apps/resources/validation.py",
    "apps/courses/models.py",
    "apps/courses/permissions.py",
    "client/SmartEdu.Desktop/App.xaml",
    "client/SmartEdu.Desktop/App.xaml.cs",
    "client/SmartEdu.Desktop/LoginWindow.xaml",
    "client/SmartEdu.Desktop/LoginWindow.xaml.cs",
    "client/SmartEdu.Desktop/MainWindow.xaml",
    "client/SmartEdu.Desktop/MainWindow.xaml.cs",
    "client/SmartEdu.Desktop/Models/ApiModels.cs",
    "client/SmartEdu.Desktop/Services/ApiClient.cs",
    "client/SmartEdu.Desktop/Services/LocalStateStore.cs",
    "client/SmartEdu.Desktop/SmartEdu.Desktop.csproj",
    "scripts/build_3d_collaboration_bundle.py",
    "scripts/compact_collaboration_previews.ps1",
)

FORBIDDEN_PARTS = {
    ".git",
    ".venv",
    ".runtime",
    "node_modules",
    "bin",
    "obj",
    "backups",
    "work",
}
FORBIDDEN_SUFFIXES = {
    ".sqlite3",
    ".sqlite3-journal",
    ".db",
    ".pem",
    ".key",
    ".token",
    ".part",
}


def run_text(*command: str) -> str:
    try:
        return subprocess.run(
            command,
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def validate_source(relative: str) -> Path:
    path = (ROOT / relative).resolve()
    if ROOT not in path.parents:
        raise RuntimeError(f"Source escapes project root: {relative}")
    if not path.is_file():
        raise FileNotFoundError(path)
    if FORBIDDEN_PARTS.intersection(path.relative_to(ROOT).parts):
        raise RuntimeError(f"Forbidden path selected: {relative}")
    if path.suffix.lower() in FORBIDDEN_SUFFIXES:
        raise RuntimeError(f"Forbidden file type selected: {relative}")
    return path


def snapshot_markdown() -> str:
    branch = run_text("git", "rev-parse", "--abbrev-ref", "HEAD")
    commit = run_text("git", "rev-parse", "HEAD")
    status = run_text("git", "status", "--short")
    return f"""# SmartEdu XR 三维协同源码快照

- Generated: {datetime.now(timezone.utc).isoformat()}
- Branch: `{branch}`
- Commit: `{commit}`
- Worktree at packaging time: {'clean' if not status else 'contains changes being exported'}
- Python used for package script: {sys.version.split()[0]}
- Django: 5.2.19
- .NET client target: `net8.0-windows`
- Node.js: {run_text("node", "--version")}
- Three.js: 0.187.0
- Maya: 2025
- Maya Python: 3.11.4

## Included source groups

- collaboration rules;
- P07-P13 task scope and procurement traceability;
- current Maya scripts, editable scene and actual preview renders;
- Three.js source and pinned package metadata;
- protected resource API, serializers and data models;
- WPF source and resource-download/state-management interfaces;
- asset manifest, hotspots and verification output.

## Excluded

- `.venv`, `.runtime`, `node_modules`, build outputs and Git internals;
- SQLite databases, local client state and media uploads;
- `.env`, passwords, secrets, tokens, keys and private school/student data;
- FBX/GLB runtime binaries, which remain in the main repository under Git LFS.

## Notes

The Maya materials, lighting and FBX export routines are currently consolidated
in `build_ideological_hall.py`; it is included in full rather than duplicated in
separate scripts.

The current hall is a technical prototype. It is not one of the ten formal P12
scenes and does not prove VR-device delivery.

The archive uses 960x600 JPEG copies for collaboration previews to keep the
download small. Full-resolution PNG evidence remains in the main repository.
"""


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    sources = [(relative, validate_source(relative)) for relative in SOURCE_FILES]
    with tempfile.TemporaryDirectory(
        prefix="smartedu-preview-",
    ) as preview_temp:
        preview_dir = Path(preview_temp)
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(PREVIEW_SCRIPT),
                "-OutputDirectory",
                str(preview_dir),
            ],
            cwd=ROOT,
            check=True,
        )
        preview_sources = [
            (archive_path, preview_dir / filename, source_path)
            for source_path, archive_path, filename in PREVIEW_FILES
        ]
        manifest_lines = [
            f"{sha256_file(path)}  {relative}"
            for relative, path in sources
        ] + [
            f"{sha256_file(path)}  {archive_path}"
            for archive_path, path, _ in preview_sources
        ]
        preview_notice = (
            "# Collaboration preview images\n\n"
            "The source repository retains full-resolution PNG evidence. "
            "This archive contains reduced 960x600 JPEG copies for compact transfer.\n\n"
            + "\n".join(
                f"- `{archive_path}` is derived from `{source_path}`."
                for source_path, archive_path, _ in PREVIEW_FILES
            )
            + "\n"
        )
        readme = snapshot_markdown()
        manifest = (
            "# SHA-256 manifest\n\n"
            "Paths are relative to the archive root.\n\n"
            + "\n".join(manifest_lines)
            + "\n"
        )

        with tempfile.NamedTemporaryFile(
            prefix="smartedu-3d-",
            suffix=".zip",
            dir=OUTPUT.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)

        try:
            with zipfile.ZipFile(
                temporary_path,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            ) as archive:
                for relative, path in sources:
                    archive.write(path, f"{ARCHIVE_ROOT}/{relative}")
                for archive_path, path, _ in preview_sources:
                    archive.write(path, f"{ARCHIVE_ROOT}/{archive_path}")
                archive.writestr(
                    f"{ARCHIVE_ROOT}/COLLABORATION_PREVIEWS.md",
                    preview_notice,
                )
                archive.writestr(f"{ARCHIVE_ROOT}/SOURCE_SNAPSHOT.md", readme)
                archive.writestr(f"{ARCHIVE_ROOT}/MANIFEST.sha256", manifest)
            os.replace(temporary_path, OUTPUT)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    print(f"{OUTPUT}")
    print(f"bytes={OUTPUT.stat().st_size}")
    print(f"sha256={sha256_file(OUTPUT)}")


if __name__ == "__main__":
    main()

