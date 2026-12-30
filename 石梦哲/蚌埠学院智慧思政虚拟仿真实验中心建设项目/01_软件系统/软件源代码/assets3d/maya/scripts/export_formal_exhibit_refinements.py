"""Stage targeted Maya refinements and preserve the original runtime animation data."""

import argparse
from copy import deepcopy
from pathlib import Path
import re
import subprocess

from build_final_polish import BASE, CONVERTER, c, digest, export_fbx, read, reopen_fbx, write
from advanced_glb_animation import inspect, read_glb, write_glb
from export_final_components import export_static, scope_for
from refine_formal_exhibits import SCOPES, add_details


ARCHIVE_COLLIDERS = (
    {"name": "COL_REFINE_002_ArchiveCabinet", "position": [12.43, .594, 7.25], "size": [.67, 1.188, 1.78], "rotation": 0},
    {"name": "COL_REFINE_002_ReadingDesk", "position": [10.87, .60, 7.40], "size": [.73, 1.2, 1.57], "rotation": 0},
    {"name": "COL_REFINE_002_ReadingStool", "position": [10.05, .442, 7.31], "size": [.41, .884, .44], "rotation": 0},
)


def describe(path, stage):
    return {"file": path.relative_to(stage).as_posix(), "sha256": digest(path), "bytes": path.stat().st_size}


def convert(fbx, glb):
    subprocess.run([str(CONVERTER), "--binary", "--pbr-metallic-roughness", "--compute-normals", "missing",
                    "--input", str(fbx), "--output", str(glb.with_suffix(""))], check=True, capture_output=True)


def append_details(original, supplement, destination):
    doc, data = read_glb(original)
    added, geometry = read_glb(supplement)
    if any(added.get(key) for key in ("textures", "images", "skins", "animations", "extensionsRequired")):
        raise ValueError("Only static untextured supplemental geometry is supported")
    keys = ("bufferViews", "accessors", "materials", "meshes", "nodes")
    offsets = {key: len(doc.setdefault(key, [])) for key in keys}
    data.extend(b"\0" * (-len(data) % 4))
    for view in added["bufferViews"]:
        view["byteOffset"] = view.get("byteOffset", 0) + len(data)
    for accessor in added["accessors"]:
        accessor["bufferView"] += offsets["bufferViews"]
    for mesh in added["meshes"]:
        for item in mesh["primitives"]:
            for name, index in item["attributes"].items():
                item["attributes"][name] = index + offsets["accessors"]
            if "indices" in item:
                item["indices"] += offsets["accessors"]
            if "material" in item:
                item["material"] += offsets["materials"]
    for node in added["nodes"]:
        if "mesh" in node:
            node["mesh"] += offsets["meshes"]
        if "children" in node:
            node["children"] = [index + offsets["nodes"] for index in node["children"]]
    for material in added["materials"]:
        name = material.get("name", "")
        props = material.setdefault("pbrMetallicRoughness", {})
        props["metallicFactor"] = .53 if name.endswith(("Brass", "Steel")) else .03
        props["roughnessFactor"] = .37 if name.endswith(("Brass", "Steel")) else .68
    for key in keys:
        doc[key].extend(added[key])
    scene = doc["scenes"][doc.get("scene", 0)]
    scene["nodes"].extend(index + offsets["nodes"] for index in added["scenes"][0]["nodes"])
    data.extend(geometry)
    doc["buffers"][0]["byteLength"] = len(data)
    write_glb(destination, doc, data)


def stage_scene(code, stage):
    folder = BASE / "final" / f"SE-SCENE-{code}"
    manifest_path = "reports/animation-manifest.json"
    components_path = "components/manifest.json"
    manifest = read(folder / manifest_path)
    components = read(folder / components_path)
    source = folder / manifest["model"]["file"]
    if digest(source) != manifest["model"]["sha256"]:
        raise ValueError(f"Master digest mismatch: {source}")
    stage.mkdir(parents=True, exist_ok=False)

    def target(relative):
        path = stage / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    c.file(source.as_posix(), open=True, force=True, prompt=False)
    c.currentTime(1, update=True)
    c.loadPlugin("fbxmaya", quiet=True)
    assembly, scope, title = add_details(code)
    part_count = len(c.listRelatives(assembly, allDescendents=True, type="mesh"))
    assembly_bounds = c.exactWorldBoundingBox(assembly)
    supplement_fbx = target("scratch/details.fbx")
    supplement = target("scratch/details.glb")
    export_fbx(supplement_fbx, [assembly], {}, animation=False)
    convert(supplement_fbx, supplement)
    path = c.ls(scope, long=True, type="transform")[0]
    c.parent(assembly, path, absolute=True)
    if code == "002":
        gallery_rel = "reports/teaching-wing-gallery.json"
        gallery = read(folder / gallery_rel)
        for row in ARCHIVE_COLLIDERS:
            node = c.polyCube(name=row["name"], width=row["size"][0], height=row["size"][1],
                              depth=row["size"][2], constructionHistory=False)[0]
            c.xform(node, ws=True, translation=row["position"])
            collision_root = c.ls("GRP_COLLISIONS", "GRP_COLLISION", type="transform")
            if collision_root:
                c.parent(node, collision_root[0])
            c.setAttr(node + ".visibility", False)
        gallery["collision_proxies"].extend(deepcopy(ARCHIVE_COLLIDERS))
        manifest["colliders"] = gallery["collision_proxies"]
        write(target(gallery_rel), gallery)

    c.select(clear=True)
    master = target(manifest["model"]["file"])
    c.file(rename=master.as_posix())
    c.file(save=True, type="mayaAscii")
    manifest["model"] = components["source"] = describe(master, stage)
    clips = {clip["id"]: {"start": clip["start_frame"], "end": clip["end_frame"]} for clip in manifest["clips"]}
    geometry = c.ls("GRP_ARCHITECTURE", "GRP_EXHIBITION", "GRP_FURNITURE", long=True, type="transform")
    checks = []

    def scope_path(key):
        name = scope_for(code, key)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9:]*", name):
            return None
        return (c.ls(name, long=True, type="transform") or c.ls("GRP_" + name, long=True, type="transform") or [None])[0]

    def changed(root):
        return root and (path == root or path.startswith(root + "|"))

    for row in manifest["split_fbx"] + manifest.get("independent_fbx", []):
        root = scope_path(row["key"])
        if row["key"] != "Full" and not changed(root):
            continue
        output = target(row["file"])
        # FBX export on Windows requires an ASCII staging filename.
        temporary = target(f"scratch/split-{len(checks):02d}.fbx")
        takes = row.get("takes", [])
        export_fbx(temporary, geometry if row["key"] == "Full" else [root],
                   {name: clips[name] for name in takes}, animation=bool(takes))
        output.write_bytes(temporary.read_bytes())
        row.update(describe(output, stage))
        checks.append((row["file"], temporary, takes, None))

    for row in components["exports"]:
        root = scope_path(row["key"])
        if not changed(root):
            continue
        output = target(row["fbx"])
        export_static(root, row["origin"], output)
        glb = target(row["glb"])
        local_detail_fbx = target("scratch/detail-" + output.name)
        scope_detail = c.ls(assembly, long=True, type="transform")[0]
        export_static(scope_detail, row["origin"], local_detail_fbx)
        local_detail_glb = local_detail_fbx.with_suffix(".glb")
        convert(local_detail_fbx, local_detail_glb)
        append_details(folder / row["glb"], local_detail_glb, glb)
        row.update(sha256=digest(output), bytes=output.stat().st_size, glb_sha256=digest(glb),
                   glb_bytes=glb.stat().st_size, glb_meshes=inspect(glb)["meshes"])
        checks.append((row["fbx"], output, [], row))

    desktop = target(manifest["runtime_glb"])
    mobile = target(manifest["mobile"]["file"])
    for output in (desktop, mobile):
        prior = folder / output.relative_to(stage)
        append_details(prior, supplement, output)
        actual = inspect(output)
        previous = inspect(prior)
        if actual["animations"] != previous["animations"] or actual["meshes"] <= previous["meshes"]:
            raise ValueError(f"Unexpected GLB difference: {output}")
    manifest["runtime_sha256"] = digest(desktop)
    manifest["glb_validation"] = inspect(desktop)
    manifest["mobile"].update(describe(mobile, stage))
    results = {}
    for name, fbx, takes, component in checks:
        actual = results[name] = reopen_fbx(fbx, takes)
        if component:
            component.update(reimport_meshes=actual["mesh_count"], reimport_uv_meshes=actual["uv_count"])
    manifest["fbx_reimport"] = results[manifest["full_fbx"]]
    report_rel = "reports/fbx-verification.json"
    if (folder / report_rel).is_file():
        report = read(folder / report_rel)
        rows = report.get("results", [])
        if isinstance(rows, list):
            for row in rows:
                if row.get("file") in results:
                    row.update(results[row["file"]])
            write(target(report_rel), report)
    write(target(manifest_path), manifest)
    write(target(components_path), components)
    c.file(master.as_posix(), open=True, force=True, prompt=False)
    if not c.objExists(assembly):
        raise ValueError(f"Saved master lost {assembly}")
    write(target("scratch/verification.json"), {"scene": code, "exhibit": title, "part_meshes": part_count,
          "bounds_m": assembly_bounds, "named_takes": len(clips), "assets": results, "maya": c.about(version=True)})
    print(f"{code}: Maya saved and reopened, {part_count} detail meshes, {len(results)} validated FBX files", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", type=Path)
    parser.add_argument("scenes", nargs="+", choices=tuple(SCOPES))
    args = parser.parse_args()
    destination = args.stage.resolve()
    if destination.drive != "D:" or destination.is_relative_to(BASE.parents[1]):
        raise ValueError("Use an independent staging location on drive D")
    for code in args.scenes:
        stage_scene(code, destination / code)
