"""Validate every GLB in a generated scene set and cross-check its manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


def parse_glb(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("File is shorter than a GLB header and JSON chunk.")
    magic, version, declared_length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("Invalid GLB magic.")
    if version != 2:
        raise ValueError(f"Unsupported GLB version: {version}")
    if declared_length != len(data):
        raise ValueError(f"Declared length {declared_length} != file bytes {len(data)}")
    chunk_length, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != 0x4E4F534A:
        raise ValueError("First chunk is not JSON.")
    chunk_end = 20 + chunk_length
    if chunk_end > len(data):
        raise ValueError("JSON chunk exceeds file length.")
    document = json.loads(data[20:chunk_end].rstrip(b"\x00 \t\r\n").decode("utf-8"))
    if document.get("asset", {}).get("version") != "2.0":
        raise ValueError("GLB does not declare glTF asset version 2.0.")
    if not document.get("scenes") or not document.get("nodes"):
        raise ValueError("GLB has no scene or node graph.")
    if not document.get("meshes"):
        raise ValueError("GLB has no meshes.")
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "scenes": len(document["scenes"]),
        "nodes": len(document["nodes"]),
        "meshes": len(document["meshes"]),
        "materials": len(document.get("materials", [])),
        "textures": len(document.get("textures", [])),
        "images": len(document.get("images", [])),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    manifest = json.loads(
        (output / "reports" / "asset-manifest.json").read_text(encoding="utf-8")
    )
    expected = {
        Path(record["glb"]).name: record.get("glb_sha256")
        for record in manifest["exports"]
        if record.get("glb")
    }
    results = []
    for path in sorted((output / "glb").glob("*.glb")):
        result = {"path": str(path.relative_to(output)), "pass": False}
        try:
            details = parse_glb(path)
            digest = expected.get(path.name)
            if not digest:
                raise ValueError("GLB is missing from the asset manifest.")
            if digest != details["sha256"]:
                raise ValueError("Manifest SHA256 does not match the GLB file.")
            result.update({"pass": True, **details})
        except Exception as error:
            result["error"] = repr(error)
        results.append(result)
    report = {
        "scene_id": manifest["scene_id"],
        "version": manifest.get("version"),
        "passed": sum(item["pass"] for item in results),
        "total": len(results),
        "expected": len(expected),
        "results": results,
    }
    report_path = output / "reports" / "glb-validation.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"GLB validation: {report['passed']}/{report['total']} passed")
    return 0 if report["passed"] == report["total"] == report["expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
