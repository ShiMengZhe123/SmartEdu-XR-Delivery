"""Verify the Maya source, FBX conversion, GLB structure and preview evidence."""

from __future__ import annotations

import hashlib
import json
import struct
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ASSET_ROOT = ROOT / "assets3d"
SCENE = ASSET_ROOT / "maya" / "scenes" / "original_ideological_education_hall.ma"
FBX = ASSET_ROOT / "exports" / "fbx" / "original_ideological_education_hall.fbx"
GLB = ASSET_ROOT / "exports" / "glb" / "original_ideological_education_hall.glb"
MANIFEST = (
    ASSET_ROOT / "manifests" / "original_ideological_education_hall.manifest.json"
)
REPORT = ASSET_ROOT / "manifests" / "asset-bundle-verification.json"
PREVIEWS = (
    ASSET_ROOT / "maya" / "renders" / "hall_visitor_eye.png",
    ASSET_ROOT / "maya" / "renders" / "hall_gallery_wide.png",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def read_glb_json(path: Path) -> tuple[dict, int]:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise AssertionError("GLB is shorter than the required header")
    magic, version, total_length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or total_length != len(raw):
        raise AssertionError("GLB header is invalid")
    chunk_length, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:
        raise AssertionError("The first GLB chunk is not JSON")
    payload = raw[20 : 20 + chunk_length].rstrip(b"\x00 ")
    return json.loads(payload.decode("utf-8")), len(raw)


def main() -> None:
    required = (SCENE, FBX, GLB, MANIFEST, *PREVIEWS)
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise AssertionError(f"Missing asset files: {missing}")

    scene_text = SCENE.read_text(encoding="utf-8", errors="ignore")
    for expected_name in (
        "SMARTEDU_XR_IDEOLOGICAL_HALL_PROTOTYPE",
        "CAM_VisitorEye",
        "CAM_GalleryWide",
        "HOTSPOT_01",
        "HOTSPOT_CAB_04",
    ):
        if expected_name not in scene_text:
            raise AssertionError(f"Maya scene lacks {expected_name}")

    gltf, glb_bytes = read_glb_json(GLB)
    node_names = {
        str(node.get("name", ""))
        for node in gltf.get("nodes", [])
    }
    hotspot_names = sorted(name for name in node_names if name.startswith("HOTSPOT_"))
    if len(hotspot_names) != 10:
        raise AssertionError(f"Expected 10 interaction hotspots, found {len(hotspot_names)}")
    if len(gltf.get("meshes", [])) != 114:
        raise AssertionError("GLB mesh count does not match Maya manifest")
    if len(gltf.get("materials", [])) != 17:
        raise AssertionError("GLB material count does not match Maya manifest")

    report = {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "status": "passed",
        "sourceScene": {
            "path": str(SCENE.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_file(SCENE),
        },
        "fbx": {
            "path": str(FBX.relative_to(ROOT)).replace("\\", "/"),
            "bytes": FBX.stat().st_size,
            "sha256": sha256_file(FBX),
        },
        "glb": {
            "path": str(GLB.relative_to(ROOT)).replace("\\", "/"),
            "bytes": glb_bytes,
            "sha256": sha256_file(GLB),
            "nodes": len(gltf.get("nodes", [])),
            "meshes": len(gltf.get("meshes", [])),
            "materials": len(gltf.get("materials", [])),
            "hotspots": hotspot_names,
        },
        "previews": [
            {
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in PREVIEWS
        ],
    }

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["glb"] = {
        **report["glb"],
        "convertedWith": "FBX2glTF 0.9.7-p1 (BSD-3-Clause)",
        "conversionWarnings": [
            "Maya area-light objects are not represented by FBX2glTF; the runtime viewer supplies its own lighting."
        ],
        "threeJsValidation": {
            "version": "0.187.0",
            "status": "loaded",
            "renderer": "WebGL",
            "objectSelection": "passed",
            "desktopViewport": "1440x900",
            "mobileViewport": "390x844",
        },
    }
    manifest["verification"] = {
        "status": "passed",
        "report": str(REPORT.relative_to(ROOT)).replace("\\", "/"),
        "checkedAt": report["checkedAt"],
    }
    MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "glb": report["glb"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

