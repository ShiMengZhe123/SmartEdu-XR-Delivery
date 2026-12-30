"""Write named glTF clips from sampled Maya local transforms.

The installed FBX2glTF converter preserves meshes and materials but can omit
object curves that Maya's FBX importer reads. This writes the sampled Maya
channels onto the exported nodes, with a rest-transform cross-check.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import struct


def read_glb(path):
    raw = Path(path).read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw)
    if magic != b"glTF" or version != 2 or length != len(raw):
        raise ValueError(f"Invalid GLB {path}")
    json_length, code = struct.unpack_from("<I4s", raw, 12)
    if code != b"JSON":
        raise ValueError("Missing GLB JSON")
    start = json_length + 20
    bin_length, bin_code = struct.unpack_from("<I4s", raw, start)
    if bin_code != b"BIN\0" or 8 + start + bin_length != length:
        raise ValueError("Invalid GLB BIN")
    return json.loads(raw[20:start]), bytearray(raw[start+8:])


def write_glb(path, document, binary):
    content = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    content += b" " * (-len(content) % 4)
    binary += b"\0" * (-len(binary) % 4)
    size = 28 + len(content) + len(binary)
    with Path(path).open("wb") as out:
        out.write(struct.pack("<4sIII4s", b"glTF", 2, size, len(content), b"JSON"))
        out.write(content)
        out.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        out.write(binary)


def floats(document, binary, values):
    flat = [v for row in values for v in row]
    components = len(values[0])
    view = len(document["bufferViews"])
    data = struct.pack(f"<{len(flat)}f", *flat)
    binary.extend(b"\0" * (-len(binary) % 4))
    document["bufferViews"].append({"buffer":0,"byteOffset":len(binary),"byteLength":len(data)})
    binary.extend(data)
    index = len(document["accessors"])
    document["accessors"].append({
        "componentType":5126,"bufferView":view,"count":len(values),
        "type":{1:"SCALAR",3:"VEC3",4:"VEC4"}[components],
        "min":list(map(min,zip(*values))),"max":list(map(max,zip(*values))),
    })
    return index


def node_index(document, name):
    candidates = [i for i,n in enumerate(document["nodes"]) if n.get("name") == name]
    if len(candidates) == 1:
        return candidates[0]
    aliases = [name.replace(":", "_"), name.replace(":", ""), name.rsplit(":",1)[-1]]
    for alias in aliases:
        candidates = [i for i,n in enumerate(document["nodes"]) if n.get("name") == alias]
        if len(candidates) == 1:
            return candidates[0]
    raise ValueError(f"Missing unique animated GLB node {name}")


def rest_error(path, left, right):
    if path == "rotation":
        return min(math.dist(left,right), math.dist(left,[-v for v in right]))
    return math.dist(left, right)


def install_clips(path, sampled, rest):
    document, binary = read_glb(path)
    defaults = {"translation":[0,0,0],"rotation":[0,0,0,1],"scale":[1,1,1]}
    document["animations"] = []
    evidence = {}
    mapped = {}
    for clip_id, payload in sampled.items():
        action = {"name":clip_id,"samplers":[],"channels":[]}
        time = floats(document,binary,[(t,) for t in payload["times"]])
        for name, channels in payload["samples"].items():
            index = mapped.get(name)
            if index is None:
                index = mapped[name] = node_index(document,name)
            node = document["nodes"][index]
            for field, samples in channels.items():
                if max(rest_error(field,samples[0],state) for state in samples) < 1e-6:
                    continue
                before = node.get(field, defaults[field])
                if rest_error(field,before,rest[name][field]) > .04:
                    raise ValueError(f"Unit or pivot mismatch {name}.{field}: Maya {rest[name][field]}, GLB {before}")
                if field == "rotation":
                    for i in range(1,len(samples)):
                        if sum(a*b for a,b in zip(samples[i],samples[i-1])) < 0:
                            samples[i] = [-v for v in samples[i]]
                result = floats(document,binary,samples)
                action["channels"].append({"sampler":len(action["samplers"]),"target":{"node":index,"path":field}})
                action["samplers"].append({"input":time,"interpolation":"LINEAR","output":result})
        if not action["channels"]:
            raise ValueError(f"No varying sampled transform for {clip_id}")
        evidence[clip_id] = {"channels":len(action["channels"]),"duration_seconds":payload["times"][-1],
                             "sample_count":len(payload["times"])}
        document["animations"].append(action)
    document["buffers"][0]["byteLength"] = len(binary)
    document["asset"]["generator"] += " / SmartEdu Maya TRS"
    write_glb(path,document,binary)
    return evidence


def inspect(path):
    document,binary = read_glb(path)
    animations={}
    for animation in document.get("animations",[]):
        durations = []
        for channel in animation["channels"]:
            if channel["target"]["node"] >= len(document["nodes"]):
                raise ValueError("Out-of-range animation node")
            sampler = animation["samplers"][channel["sampler"]]
            src = document["accessors"][sampler["input"]]
            dest = document["accessors"][sampler["output"]]
            if src["count"] != dest["count"] or src["count"] < 2:
                raise ValueError(f"Invalid key count: {animation['name']}")
            durations.append(src["max"][0])
        animations[animation["name"]]={"channels":len(animation["channels"]),"duration_seconds":max(durations)}
    return {"animations":animations,"nodes":len(document["nodes"]),"meshes":len(document["meshes"]),
            "materials":len(document.get("materials",[])),"images":len(document.get("images",[])),
            "pbr_materials":sum("pbrMetallicRoughness" in m for m in document.get("materials",[])),
            "bytes":Path(path).stat().st_size}
