"""Verify the assembled SE-SCENE-001 delivery without touching source assets."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCENE_ID = "SE-SCENE-001"
DELIVERY = ROOT / "delivery" / "3d" / SCENE_ID
MANIFEST = DELIVERY / "DELIVERY_MANIFEST.json"
OUTPUT = DELIVERY / "08-acceptance" / "DELIVERY-VERIFICATION.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    required = [
        DELIVERY / "01-tender-documents",
        DELIVERY / "02-effect-images" / "maya-renders" / "01-entrance.png",
        DELIVERY / "02-effect-images" / "maya-renders" / "02-interior-wide.png",
        DELIVERY / "02-effect-images" / "maya-renders" / "03-key-exhibit.png",
        DELIVERY / "02-effect-images" / "maya-renders" / "04-top-structure.png",
        DELIVERY / "03-model-source" / f"{SCENE_ID}.ma",
        DELIVERY / "05-GLB" / f"{SCENE_ID}-Full.glb",
        DELIVERY / "06-textures-materials" / "materials" / "materials.json",
        DELIVERY / "07-source-code",
        DELIVERY / "08-acceptance",
        MANIFEST,
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise AssertionError(f"Delivery is incomplete: {missing}")

    fbx_files = sorted((DELIVERY / "04-fbx").glob("*.fbx"))
    if len(fbx_files) != 7:
        raise AssertionError(f"Expected 7 FBX files, found {len(fbx_files)}")
    textures = sorted(
        (DELIVERY / "06-textures-materials" / "textures").glob("*.png")
    )
    if len(textures) != 5:
        raise AssertionError(f"Expected 5 texture files, found {len(textures)}")

    scene_text = (DELIVERY / "03-model-source" / f"{SCENE_ID}.ma").read_text(
        encoding="utf-8",
        errors="ignore",
    )
    delivery_texture_path = (
        DELIVERY / "06-textures-materials" / "textures"
    ).as_posix()
    if delivery_texture_path not in scene_text:
        raise AssertionError("Delivered Maya scene does not reference packaged textures")
    if "assets3d/maya/textures/SE-SCENE-001" in scene_text:
        raise AssertionError("Delivered Maya scene still references source texture paths")
    runtime_captures = sorted(
        (DELIVERY / "02-effect-images" / "maya-renders").glob("*threejs*.png")
    )
    if not runtime_captures:
        raise AssertionError("Missing Three.js runtime capture")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures = []
    for item in manifest["files"]:
        path = DELIVERY / item["path"]
        if not path.exists():
            failures.append(f"missing: {item['path']}")
            continue
        if path.stat().st_size != item["bytes"]:
            failures.append(f"size mismatch: {item['path']}")
        if sha256_file(path) != item["sha256"]:
            failures.append(f"hash mismatch: {item['path']}")
    if failures:
        raise AssertionError("; ".join(failures))

    report = {
        "sceneId": SCENE_ID,
        "checkedAt": datetime.now().astimezone().isoformat(),
        "status": "passed",
        "tenderDocuments": len(list((DELIVERY / "01-tender-documents").iterdir())),
        "mayaRenders": 4,
        "threeJsRuntimeCaptures": len(runtime_captures),
        "fbxCount": len(fbx_files),
        "textureCount": len(textures),
        "glbBytes": (DELIVERY / "05-GLB" / f"{SCENE_ID}-Full.glb").stat().st_size,
        "sourceTextureReferenceRewritten": True,
        "manifestFilesVerified": len(manifest["files"]),
        "formalScenarioCount": manifest["formalScenarioCount"],
        "acceptanceStatus": manifest["status"],
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

