"""Derive compact teaching GLBs from the official Maya-exported scene files."""

import argparse
from copy import deepcopy
from hashlib import file_digest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "assets3d/maya/scripts"))

from advanced_glb_animation import read_glb, write_glb
from apps.xr.teaching_models import MODELS


def sha256(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def remap_keys(record, fields, index):
    for field in fields:
        if field in record:
            record[field] = index(record[field])


def derive(document, binary, specification):
    if document.get("extensionsUsed") or len(document["buffers"]) != 1:
        raise ValueError("Unsupported source GLB extensions or buffers")
    nodes = document["nodes"]
    parents = {child: index for index, node in enumerate(nodes) for child in node.get("children", ())}
    selected = set()
    roots = []
    for name in specification.roots:
        matches = [index for index, node in enumerate(nodes) if node.get("name") == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one exhibit root: {name}")
        roots.append(matches[0])
        stack = matches.copy()
        while stack:
            index = stack.pop()
            selected.add(index)
            stack.extend(nodes[index].get("children", ()))

    retained = set(selected)
    dependencies = list(roots)
    for index in selected:
        if "skin" not in nodes[index]:
            continue
        skin = document["skins"][nodes[index]["skin"]]
        dependencies.extend(skin["joints"])
        if "skeleton" in skin:
            dependencies.append(skin["skeleton"])
    for index in dependencies:
        retained.add(index)
        while index in parents:
            index = parents[index]
            retained.add(index)

    output = {"asset": document["asset"], "scene": 0, "nodes": [], "scenes": []}
    remap = {}
    packed_binary = bytearray()

    def transfer(table, index):
        mapping = remap.setdefault(table, {})
        if index in mapping:
            return mapping[index]
        records = output.setdefault(table, [])
        data = deepcopy(document[table][index])
        mapping[index] = len(records)
        records.append(data)
        if table == "bufferViews":
            offset, size = data.get("byteOffset", 0), data["byteLength"]
            packed_binary.extend(b"\0" * (-len(packed_binary) % 4))
            data["byteOffset"] = len(packed_binary)
            packed_binary.extend(binary[offset:offset + size])
        elif table == "accessors":
            view = lambda value: transfer("bufferViews", value)
            remap_keys(data, ("bufferView",), view)
            for section in data.get("sparse", {}).values():
                if isinstance(section, dict):
                    remap_keys(section, ("bufferView",), view)
        elif table == "meshes":
            for primitive in data["primitives"]:
                accessor = lambda value: transfer("accessors", value)
                remap_keys(primitive, ("indices",), accessor)
                remap_keys(primitive["attributes"], primitive["attributes"].keys(), accessor)
                for target in primitive.get("targets", ()):
                    remap_keys(target, target.keys(), accessor)
                remap_keys(primitive, ("material",), lambda value: transfer("materials", value))
        elif table == "skins":
            data["joints"] = [node_map[joint] for joint in data["joints"]]
            remap_keys(data, ("skeleton",), node_map.__getitem__)
            remap_keys(data, ("inverseBindMatrices",), lambda value: transfer("accessors", value))
        elif table == "materials":
            texture = lambda value: transfer("textures", value)
            for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
                remap_keys(data.get(key, {}), ("index",), texture)
            pbr = data.get("pbrMetallicRoughness", {})
            for key in ("baseColorTexture", "metallicRoughnessTexture"):
                remap_keys(pbr.get(key, {}), ("index",), texture)
        elif table == "textures":
            remap_keys(data, ("sampler",), lambda value: transfer("samplers", value))
            remap_keys(data, ("source",), lambda value: transfer("images", value))
        elif table == "images":
            if "uri" in data:
                raise ValueError("Teaching model texture must be embedded")
            remap_keys(data, ("bufferView",), lambda value: transfer("bufferViews", value))
        return mapping[index]

    node_map = {index: new_index for new_index, index in enumerate(sorted(retained))}
    output["scenes"].append({"nodes": [node_map[index] for index in node_map if index not in parents]})
    for index in node_map:
        node = deepcopy(nodes[index])
        node.pop("camera", None)
        node.pop("children", None)
        children = [node_map[child] for child in nodes[index].get("children", ()) if child in node_map]
        if children:
            node["children"] = children
        if index in selected:
            remap_keys(node, ("mesh",), lambda value: transfer("meshes", value))
            remap_keys(node, ("skin",), lambda value: transfer("skins", value))
        else:
            node.pop("mesh", None)
            node.pop("skin", None)
        output["nodes"].append(node)

    for name in specification.clips:
        original = next(clip for clip in document["animations"] if clip["name"] == name)
        clip = {"name": name, "channels": [], "samplers": []}
        for channel in original["channels"]:
            target = channel["target"]
            if target["node"] not in selected:
                raise ValueError(f"{name} references a node outside the exhibit")
            sampler = deepcopy(original["samplers"][channel["sampler"]])
            remap_keys(sampler, ("input", "output"), lambda value: transfer("accessors", value))
            clip["channels"].append({
                "sampler": len(clip["samplers"]),
                "target": target | {"node": node_map[target["node"]]},
            })
            clip["samplers"].append(sampler)
        output.setdefault("animations", []).append(clip)
    for name, _ in specification.observations:
        if sum(node.get("name") == name for node in output["nodes"]) != 1:
            raise ValueError(f"Observation target missing or ambiguous: {name}")
    if not output.get("meshes"):
        raise ValueError("Teaching model has no meshes")
    output["buffers"] = [{"byteLength": len(packed_binary)}]
    return output, packed_binary


def build(keys, output):
    output.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((ROOT / "delivery/3d/catalog.json").read_text(encoding="utf-8"))
    venues = {row["scene_id"][-3:]: row for row in catalog["scenes"]}
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {
        "format": 1,
        "license_status": "项目内教学技术包。素材权属及正式分发范围待校方核验。",
        "exhibits": {},
    }
    for key in keys:
        specification = MODELS[key]
        folder = ROOT / venues[specification.scene]["final"]["folder"]
        venue = json.loads((folder / "reports/animation-manifest.json").read_text(encoding="utf-8"))
        source = folder / venue["runtime_glb"]
        document, binary = derive(*read_glb(source), specification)
        model = output / f"{key}.glb"
        write_glb(model, document, binary)
        manifest["exhibits"][key] = {
            "file": model.name,
            "bytes": model.stat().st_size,
            "sha256": sha256(model),
            "source_glb": source.relative_to(ROOT).as_posix(),
            "source_sha256": sha256(source),
            "source_maya": (folder / venue["model"]["file"]).relative_to(ROOT).as_posix(),
            "roots": list(specification.roots),
            "meshes": len(document["meshes"]),
            "animations": list(specification.clips),
        }
        print(f"{key}: {model.stat().st_size} bytes, {len(document['meshes'])} meshes")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("keys", nargs="*")
    parser.add_argument("--output", type=Path, default=ROOT / "delivery/3d/teaching/models")
    args = parser.parse_args()
    build(args.keys or MODELS, args.output)
