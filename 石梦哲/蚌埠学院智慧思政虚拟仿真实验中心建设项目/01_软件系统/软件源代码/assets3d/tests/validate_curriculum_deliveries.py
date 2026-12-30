"""Validate the nine generated curriculum scene candidate bundles."""

from pathlib import Path
import json
import struct

ROOT = Path(__file__).resolve().parents[2] / "delivery" / "3d"
EXPECTED = {
    "SE-SCENE-002": "memorial",
    "SE-SCENE-003": "spirit",
    "SE-SCENE-004": "atrium",
    "SE-SCENE-005": "lab",
    "SE-SCENE-006": "courtyard",
    "SE-SCENE-007": "court",
    "SE-SCENE-008": "classroom",
    "SE-SCENE-009": "village",
    "SE-SCENE-010": "street",
}


def png_dimensions(path):
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not PNG")
    return struct.unpack(">II", raw[16:24])


results = []
for scene_id, shape in EXPECTED.items():
    scene = ROOT / scene_id
    manifest = json.loads(
        (scene / "reports" / "asset-manifest.json").read_text(encoding="utf-8")
    )
    validation = json.loads(
        (scene / "reports" / "fbx-reimport-validation.json").read_text(encoding="utf-8")
    )
    previews = sorted((scene / "viewport-previews").glob("*.png"))
    exports = manifest["exports"]
    checks = {
        "id": manifest["scene_id"] == scene_id,
        "shape": manifest["shape"] == shape,
        "exports": len(exports) == 5,
        "full_fbx": (scene / "fbx" / f"{scene_id}-Full.fbx").stat().st_size > 100,
        "full_glb": (scene / "glb" / f"{scene_id}-Full.glb").read_bytes()[:4] == b"glTF",
        "fbx_reimport": validation["passed"] == validation["total"] == 5,
        "hotspots": len(manifest["hotspots"]) >= 5,
        "collisions": len(manifest["collision_proxies"]) >= 5,
        "previews": len(previews) == 4
        and all(path.stat().st_size > 10_000 for path in previews)
        and all(png_dimensions(path) == (1600, 900) for path in previews),
    }
    results.append({"scene": scene_id, "checks": checks, "passed": all(checks.values())})

failures = [item for item in results if not item["passed"]]
print(
    json.dumps(
        {
            "status": "passed" if not failures else "failed",
            "scenes": len(results),
            "passed_scenes": len(results) - len(failures),
            "failures": failures,
            "results": results,
        },
        ensure_ascii=False,
        indent=2,
    )
)
raise SystemExit(1 if failures else 0)
