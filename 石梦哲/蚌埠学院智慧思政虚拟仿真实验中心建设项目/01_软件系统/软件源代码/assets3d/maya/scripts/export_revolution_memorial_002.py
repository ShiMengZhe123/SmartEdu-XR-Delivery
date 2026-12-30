"""Export the 002 static additions from its formal Maya original."""

import argparse
from pathlib import Path

import maya.api.OpenMaya as om

from advanced_glb_animation import inspect, read_glb, write_glb
from build_final_polish import BASE, c, digest, export_fbx, process_materials, read, reopen_fbx, write
from build_local_history_010 import polish_glass
from export_final_components import export_static
from export_formal_exhibit_refinements import append_details, convert, describe
from refine_revolution_memorial_002 import FIGURE_NAME, SCOPES, add_zone, restore_relief_figures


FOLDER = BASE / "final/SE-SCENE-002"
ANIMATION = "reports/animation-manifest.json"
COMPONENTS = "components/manifest.json"


def transform(node):
    if "matrix" in node:
        return om.MMatrix(node["matrix"])
    trs = om.MTransformationMatrix()
    trs.setScale(node.get("scale", [1, 1, 1]), om.MSpace.kTransform)
    trs.setRotation(om.MQuaternion(*node.get("rotation", [0, 0, 0, 1])))
    trs.setTranslation(om.MVector(*node.get("translation", [0, 0, 0])), om.MSpace.kTransform)
    return trs.asMatrix()


def set_display_glass(document):
    for material in document.get("materials", []):
        if material.get("name", "").startswith("ADV_M_MemorialDisplayGlass002"):
            material.update(alphaMode="BLEND",doubleSided=False)
            material["pbrMetallicRoughness"].update(baseColorFactor=[.86,.90,.86,.18],
                                                  metallicFactor=0,roughnessFactor=.23)


def assemble(before, supplement, target, roots, scratch):
    original, original_bytes = read_glb(before)
    append_details(before, supplement, scratch)
    document, body = read_glb(scratch)
    nodes = document["nodes"]
    boundary = len(original["nodes"])
    old_index = {n.get("name"): i for i,n in enumerate(nodes[:boundary])}
    old_parents = {child: i for i,n in enumerate(nodes[:boundary]) for child in n.get("children", [])}
    parent_index = {child: i for i,n in enumerate(nodes) for child in n.get("children", [])}
    scene = document["scenes"][document.get("scene", 0)]

    def old_world(index):
        local = transform(nodes[index])
        if index in old_parents:
            local *= old_world(old_parents[index])
        return local

    for model_name, owner in roots.items():
        index = next(i for i,n in enumerate(nodes[boundary:],boundary) if n.get("name") == model_name)
        ancestor = parent_index[index]
        exporter_transform = om.MMatrix()
        while ancestor >= boundary:
            exporter_transform *= transform(nodes[ancestor])
            ancestor = parent_index.get(ancestor, -1)
        if index in parent_index:
            nodes[parent_index[index]]["children"].remove(index)
        owner_index = old_index[owner]
        wrapper = {"name":model_name+"_Placement","children":[index],
                   "matrix":list(exporter_transform*old_world(owner_index).inverse())}
        nodes[owner_index].setdefault("children", []).append(len(nodes))
        nodes.append(wrapper)

    scene["nodes"] = [index for index in scene["nodes"] if index < boundary]
    for node in nodes[:boundary]:
        if FIGURE_NAME.fullmatch(node.get("name", "")):
            node["scale"] = [100,100,100]
            node["translation"] = [0,0,.105]
    set_display_glass(document)
    if document.get("animations") != original.get("animations") or body[:len(original_bytes)] != original_bytes:
        raise ValueError("Existing animation or mesh data changed")
    write_glb(target, document, body)


def export(stage):
    stage.mkdir(parents=True, exist_ok=False)

    def output(relative):
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    manifest = read(FOLDER / ANIMATION)
    components = read(FOLDER / COMPONENTS)
    source = FOLDER / manifest["model"]["file"]
    if digest(source) != manifest["model"]["sha256"]:
        raise ValueError("Formal Maya source hash differs from manifest.")
    c.file(source.as_posix(), open=True, force=True, prompt=False)
    c.currentTime(1, update=True)
    c.loadPlugin("fbxmaya", quiet=True)
    restore_relief_figures()
    assemblies = {}
    zones = {}
    for zone, scope, builder in SCOPES:
        name = add_zone(zone, builder)
        owner = c.ls(scope, long=True, type="transform")
        if len(owner) != 1:
            raise ValueError(f"Expected one existing owner {scope}, got {owner}")
        assemblies[name] = owner[0]
        zones[zone] = {"owner":scope,"assembly":name,"bounds_m":c.exactWorldBoundingBox(name),
                       "meshes":len(c.listRelatives(name, ad=True, type="mesh"))}
    supplement = output("scratch/desktop-additions.glb")
    export_fbx(supplement.with_suffix(".fbx"), list(assemblies), {}, animation=False)
    convert(supplement.with_suffix(".fbx"), supplement)
    for name, owner in assemblies.items():
        c.parent(name, owner, absolute=True)
    c.select(clear=True)
    master = output(manifest["model"]["file"])
    c.file(rename=master.as_posix())
    c.file(save=True, type="mayaAscii")
    manifest["model"] = components["source"] = describe(master, stage)
    full_roots = {name:owner.rsplit("|",1)[-1] for name,owner in assemblies.items()}
    for relative in (manifest["runtime_glb"], manifest["mobile"]["file"]):
        destination = output(relative)
        assemble(FOLDER / relative, supplement, destination, full_roots, output("scratch/assembly.glb"))
    desktop = stage / manifest["runtime_glb"]
    manifest["runtime_sha256"] = digest(desktop)
    manifest["glb_validation"] = inspect(desktop)
    manifest["mobile"].update(describe(stage / manifest["mobile"]["file"], stage))

    keys = {"Architecture":"GRP_ARCHITECTURE","Exhibition":"GRP_EXHIBITION","Central":"GRP_ThemeExhibits"}

    def affected(key):
        candidates = c.ls(keys.get(key,key), long=True, type="transform")
        return {name:owner for name,owner in assemblies.items() if
                any(owner == root or owner.startswith(root+"|") for root in candidates)}

    geometry = c.ls("GRP_ARCHITECTURE","GRP_EXHIBITION","GRP_FURNITURE",long=True,type="transform")
    clips = {clip["id"]:{"start":clip["start_frame"],"end":clip["end_frame"]} for clip in manifest["clips"]}
    checks = []
    for row in manifest["split_fbx"] + manifest.get("independent_fbx",[]):
        key = row["key"]
        if key != "Full" and not affected(key):
            continue
        file = output(f"scratch/fbx-{len(checks):02d}.fbx")
        takes = row.get("takes",[])
        scope = geometry if key == "Full" else c.ls(keys.get(key,key),long=True,type="transform")
        export_fbx(file, scope, {name:clips[name] for name in takes}, animation=bool(takes))
        destination = output(row["file"])
        destination.write_bytes(file.read_bytes())
        row.update(describe(destination,stage))
        checks.append((row["file"],file,takes,None))
    for row in components["exports"]:
        key = row["key"]
        if not affected(key):
            continue
        fbx = output(row["fbx"])
        export_static(keys.get(key,key),row["origin"],fbx)
        additions = output(f"scratch/component-{len(checks):02d}.glb")
        convert(fbx,additions)
        glb = output(row["glb"])
        material = process_materials(additions,glb)
        polish_glass(glb)
        if "REFINE_002_Revolution_memorial" in affected(key):
            component_model, component_bytes = read_glb(glb)
            set_display_glass(component_model)
            write_glb(glb,component_model,component_bytes)
        row.update(sha256=digest(fbx),bytes=fbx.stat().st_size,glb_sha256=digest(glb),
                   glb_bytes=glb.stat().st_size,glb_meshes=inspect(glb)["meshes"],
                   material_corrections=len(material["changes"]))
        checks.append((row["fbx"],fbx,[],row))

    results = {}
    for name, file, takes, row in checks:
        result = results[name] = reopen_fbx(file,takes)
        if row is not None:
            row.update(reimport_meshes=result["mesh_count"],reimport_uv_meshes=result["uv_count"])
    manifest["fbx_reimport"] = results[manifest["full_fbx"]]
    report_file = "reports/fbx-verification.json"
    report = read(FOLDER/report_file)
    for record in report.get("results",[]):
        if record["file"] in results:
            record.update(results[record["file"]])
    write(output(report_file),report)
    write(output(ANIMATION),manifest)
    write(output(COMPONENTS),components)
    c.file(master.as_posix(),open=True,force=True,prompt=False)
    for name,owner in assemblies.items():
        if c.listRelatives(name,parent=True,fullPath=True) != [owner]:
            raise ValueError(f"{name} disconnected from {owner}")
    for name in c.ls("FINAL_CarvedFigure_*",type="transform"):
        if c.exactWorldBoundingBox(name)[2] < 5.80:
            raise ValueError(f"Relief figure {name} is still behind the inset stone")
    write(output("reports/static-refinement.json"),{"scene_id":"SE-SCENE-002","maya":c.about(version=True),
          "zones":zones,"clips":list(clips),"reimported_fbx":results})
    print(f"002: {len(zones)} zones, {sum(item['meshes'] for item in zones.values())} static meshes, "
          f"{len(results)} FBX reimported, {len(clips)} named clips",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",type=Path)
    args = parser.parse_args()
    destination = args.stage.resolve()
    if destination.drive != "D:" or destination.is_relative_to(BASE.parents[1]):
        raise ValueError("Stage on drive D outside the formal project.")
    export(destination)
