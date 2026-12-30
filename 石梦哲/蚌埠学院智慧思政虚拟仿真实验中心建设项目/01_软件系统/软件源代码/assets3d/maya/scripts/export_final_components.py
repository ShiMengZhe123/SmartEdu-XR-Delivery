"""Re-export the editor's V3 component IDs from the final Maya masters."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path
import tempfile

import maya.standalone

from build_final_polish import BASE, CONVERTER, c, digest, option, process_materials, read, reopen_fbx, write
from advanced_glb_animation import inspect
from build_local_history_010 import polish_glass
from stabilize_party_history import fix_glass


def scope_for(code, key):
    groups = {
        "Architecture": "GRP_ARCHITECTURE",
        "Exhibition": "GRP_EXHIBITION",
        "Central": "GRP_ThemeExhibits",
        "TeachingBoards": "GRP_TeachingBoards",
        "floor": "GRP_FLOOR",
        "walls": "GRP_WALLS",
        "ceiling": "GRP_CEILING",
        "foyer-feature": "GRP_FOYER",
    }
    if key in groups:
        return groups[key]
    if code != "001":
        return key
    if key.startswith("zone-"):
        return "GRP_" + key.upper().replace("-", "_")
    asset = key.upper() if key.startswith(("board_", "V3_")) or key in {"open-book", "digital-console"} else key
    return "ASSET_" + asset.replace("-", "_")


def export_static(scope, origin, destination):
    roots = c.ls(scope, long=True, type="transform") or c.ls(f"GRP_{scope}", long=True, type="transform")
    if len(roots) != 1:
        raise ValueError(f"{destination.name}: expected one {scope}, found {roots}")
    group = c.group(empty=True, name="EXPORT_TEMP")
    duplicate = c.duplicate(roots[0], returnRootsOnly=True, fullPath=True)[0]
    copy = c.parent(duplicate, group)[0]
    c.rename(copy, roots[0].rsplit("|", 1)[-1])
    c.xform(group, worldSpace=True, translation=[-value for value in origin])
    c.select(group, replace=True)
    option("FBXResetExport")
    option("FBXExportGenerateLog -v false")
    option("FBXExportSmoothingGroups -v true")
    option("FBXExportEmbeddedTextures -v true")
    option("FBXExportCameras -v false")
    option("FBXExportLights -v false")
    option("FBXExportInputConnections -v false")
    option("FBXProperty Export|IncludeGrp|Animation -v false")
    option(f'FBXExport -f "{destination.as_posix()}" -s')
    c.delete(group)


def build_components(row, scratch, destination=None):
    scene_id = row["scene_id"]
    final = BASE.parent.parent / row["final"]["folder"]
    previous = BASE.parent.parent / row["folder"]
    source_info = read(final / "reports/animation-manifest.json")["model"]
    source = final / source_info["file"]
    if digest(source) != source_info["sha256"]:
        raise ValueError(f"Unexpected Maya source digest for {scene_id}")
    destination = destination or final / "components"
    if destination.exists():
        raise FileExistsError(destination)

    with tempfile.TemporaryDirectory(prefix=f"{scene_id}-", dir=scratch) as base:
        stage = Path(base) / "components"
        stage.mkdir()
        c.file(str(source), open=True, force=True, prompt=False)
        c.currentTime(1, update=True)
        items = [item for item in read(previous / "reports/asset-manifest.json")["exports"] if item["key"] != "Full"]
        paths = {}
        for item in items:
            key = item["key"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
                raise ValueError(f"Unexpected component ID {key}")
            fbx = paths[key] = stage / f"{scene_id}-Final-{key}.fbx"
            export_static(scope_for(scene_id[-3:], key), item["origin"], fbx)
        report = []
        for item in items:
            key = item["key"]
            fbx = paths[key]
            raw = Path(base) / "raw.glb"
            subprocess.run(
                [str(CONVERTER), "--binary", "--pbr-metallic-roughness", "--compute-normals",
                 "missing", "--input", str(fbx), "--output", str(raw.with_suffix(""))],
                check=True, capture_output=True,
            )
            glb = fbx.with_suffix(".glb")
            material = process_materials(raw, glb)
            if scene_id.endswith("-001") and (final / "reports/visual-stability.json").is_file():
                fix_glass(glb)
            gallery_report = {"SE-SCENE-009": "rural-village-gallery.json",
                              "SE-SCENE-010": "local-history-gallery.json"}.get(scene_id)
            if gallery_report and (final / "reports" / gallery_report).is_file():
                polish_glass(glb)
            validation = inspect(glb)
            if not validation["meshes"] or validation["animations"]:
                raise ValueError(f"Unexpected geometry or animation in {glb}")
            reimport = reopen_fbx(fbx, [])
            media = fbx.with_suffix(".fbm")
            if media.is_dir():
                shutil.rmtree(media)
            report.append({
                "key": key, "origin": item["origin"], "fbx": f"components/{fbx.name}",
                "glb": f"components/{glb.name}", "sha256": digest(fbx), "bytes": fbx.stat().st_size,
                "glb_sha256": digest(glb), "glb_bytes": glb.stat().st_size,
                "reimport_meshes": reimport["mesh_count"], "reimport_uv_meshes": reimport["uv_count"],
                "glb_meshes": validation["meshes"], "material_corrections": len(material["changes"]),
                "historical_fbx": (Path(row["folder"]) / item["fbx"]).as_posix(),
            })
            raw.unlink()
            print(f"{scene_id} {key}: validated", flush=True)
        write(stage / "manifest.json", {"source": source_info, "exports": report})
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("code")
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--destination", type=Path,
                        help="Write to an empty runtime directory before in-place publication.")
    args = parser.parse_args()
    stage = args.scratch.resolve()
    if not stage.is_relative_to(BASE.parent.parent / ".runtime"):
        raise ValueError("Scratch directory must be under the project runtime directory")
    stage.mkdir(parents=True, exist_ok=True)
    destination = args.destination.resolve() if args.destination else None
    if destination and not destination.is_relative_to(BASE.parent.parent / ".runtime"):
        raise ValueError("Explicit destination must be under the project runtime directory")
    row = next(row for row in read(BASE / "catalog.json")["scenes"] if row["scene_id"][-3:] == args.code)
    maya.standalone.initialize()
    try:
        c.loadPlugin("fbxmaya", quiet=True)
        build_components(row, stage, destination)
    finally:
        maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
