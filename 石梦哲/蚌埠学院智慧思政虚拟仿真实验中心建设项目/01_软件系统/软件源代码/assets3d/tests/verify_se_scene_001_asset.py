"""Verify SE-SCENE-001 source, exports, renders, re-import and GLB."""

from __future__ import annotations

import hashlib
import json
import struct
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ASSET_ROOT = ROOT / "assets3d"
SCENE_ID = "SE-SCENE-001"
SCENE = ASSET_ROOT / "maya" / "scenes" / f"{SCENE_ID}.ma"
FBX_DIR = ASSET_ROOT / "exports" / "fbx" / SCENE_ID
GLB = ASSET_ROOT / "exports" / "glb" / SCENE_ID / f"{SCENE_ID}-Full.glb"
RENDER_DIR = ASSET_ROOT / "maya" / "renders" / SCENE_ID
MANIFEST = ASSET_ROOT / "manifests" / f"{SCENE_ID}.manifest.json"
REIMPORT = ASSET_ROOT / "manifests" / f"{SCENE_ID}-reimport-validation.json"
RENDER_MANIFEST = ASSET_ROOT / "manifests" / f"{SCENE_ID}-renders.json"
OUTPUT = ASSET_ROOT / "manifests" / f"{SCENE_ID}-asset-verification.json"
REQUIRED_RENDERS = (
    "01-entrance.png",
    "02-interior-wide.png",
    "03-key-exhibit.png",
    "04-top-structure.png",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def read_glb(path: Path) -> tuple[dict, int]:
    raw = path.read_bytes()
    magic, version, total_length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or total_length != len(raw):
        raise AssertionError("Invalid GLB header")
    chunk_length, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:
        raise AssertionError("GLB does not begin with a JSON chunk")
    payload = raw[20 : 20 + chunk_length].rstrip(b"\x00 ")
    return json.loads(payload.decode("utf-8")), len(raw)


def main() -> None:
    required = [SCENE, GLB, REIMPORT, RENDER_MANIFEST, MANIFEST]
    required.extend(RENDER_DIR / name for name in REQUIRED_RENDERS)
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise AssertionError(f"Missing SE-SCENE-001 files: {missing}")

    reimport = json.loads(REIMPORT.read_text(encoding="utf-8"))
    if reimport.get("status") != "passed":
        raise AssertionError("FBX re-import validation did not pass")
    render_manifest = json.loads(RENDER_MANIFEST.read_text(encoding="utf-8"))
    render_success = all(view.get("success") for view in render_manifest.get("views", []))
    if not render_success or len(render_manifest.get("views", [])) != 4:
        raise AssertionError("Four successful Maya viewport renders are required")

    gltf, glb_bytes = read_glb(GLB)
    node_names = {str(node.get("name", "")) for node in gltf.get("nodes", [])}
    hotspots = sorted(name for name in node_names if name.startswith("HOTSPOT_"))
    if len(gltf.get("meshes", [])) < 300:
        raise AssertionError("GLB mesh count is unexpectedly low")
    if len(gltf.get("materials", [])) < 20:
        raise AssertionError("GLB material count is unexpectedly low")
    if len(hotspots) < 14:
        raise AssertionError(f"Expected at least 14 hotspots, found {len(hotspots)}")

    fbx_files = sorted(FBX_DIR.glob("*.fbx"))
    report = {
        "sceneId": SCENE_ID,
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "status": "passed",
        "source": {
            "path": str(SCENE.relative_to(ROOT)).replace("\\", "/"),
            "bytes": SCENE.stat().st_size,
            "sha256": sha256_file(SCENE),
        },
        "fbx": [
            {
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in fbx_files
        ],
        "reimportValidation": {
            "status": reimport["status"],
            "checkedAt": reimport["checkedAt"],
            "fileCount": len(reimport["files"]),
        },
        "renders": [
            {
                "path": str((RENDER_DIR / name).relative_to(ROOT)).replace("\\", "/"),
                "bytes": (RENDER_DIR / name).stat().st_size,
                "sha256": sha256_file(RENDER_DIR / name),
            }
            for name in REQUIRED_RENDERS
        ],
        "glb": {
            "path": str(GLB.relative_to(ROOT)).replace("\\", "/"),
            "bytes": glb_bytes,
            "sha256": sha256_file(GLB),
            "nodes": len(gltf.get("nodes", [])),
            "meshes": len(gltf.get("meshes", [])),
            "materials": len(gltf.get("materials", [])),
            "textures": len(gltf.get("textures", [])),
            "images": len(gltf.get("images", [])),
            "hotspots": hotspots,
        },
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["renders"] = report["renders"]
    manifest["reimportValidation"] = report["reimportValidation"]
    manifest["glb"] = report["glb"]
    manifest["verification"] = {
        "status": "passed",
        "report": str(OUTPUT.relative_to(ROOT)).replace("\\", "/"),
        "checkedAt": report["checkedAt"],
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

