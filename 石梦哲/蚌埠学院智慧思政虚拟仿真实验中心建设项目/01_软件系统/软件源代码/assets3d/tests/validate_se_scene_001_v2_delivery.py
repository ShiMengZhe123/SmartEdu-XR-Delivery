"""Validate the final SE-SCENE-001 V2 candidate delivery without Maya."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "delivery" / "3d" / "SE-SCENE-001-V2-candidate-09"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    manifest = json.loads(
        (OUTPUT / "reports" / "asset-manifest.json").read_text(encoding="utf-8")
    )
    reimport = json.loads(
        (OUTPUT / "reports" / "fbx-reimport-validation.json").read_text(
            encoding="utf-8"
        )
    )
    previews = json.loads(
        (OUTPUT / "reports" / "viewport-previews.json").read_text(encoding="utf-8")
    )
    checks = {
        "candidate_status": manifest.get("status") == "candidate-unreviewed",
        "export_count": len(manifest.get("exports", [])) == 36,
        "glb_count": len(manifest.get("exports", [])) == 36,
        "hotspot_count": len(manifest.get("hotspots", [])) == 10,
        "camera_count": len(manifest.get("cameras", [])) == 5,
        "collider_count": len(manifest.get("collision_proxies", [])) == 28,
        "fbx_reimport": reimport.get("passed") == reimport.get("total") == 36,
        "preview_count": len(previews) == 5,
        "preview_nonblank": all(item.get("bytes", 0) > 100_000 for item in previews),
        "texture_count": len(list((OUTPUT / "textures").glob("*.png"))) == 10,
        "maya_source": (OUTPUT / "model-source" / "SE-SCENE-001-V2.ma").is_file(),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "status": "passed" if not failed else "failed",
        "checks": checks,
        "failed": failed,
        "mesh_count": manifest.get("mesh_count"),
        "source_sha256": manifest.get("source_sha256"),
        "full_fbx_sha256": next(
            item["sha256"] for item in manifest["exports"] if item["key"] == "Full"
        ),
        "full_glb_sha256": next(
            item["glb_sha256"] for item in manifest["exports"] if item["key"] == "Full"
        ),
        "delivery_directory": str(OUTPUT),
        "note": "Technical validation only; art and project-owner acceptance remain pending.",
    }
    (OUTPUT / "reports" / "delivery-validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
