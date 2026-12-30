"""Build SE-SCENE-001, an original party-history education hall candidate.

Run with Maya 2025's mayapy. This script creates editable Maya geometry,
materials, cameras, lights, interaction metadata and staged FBX exports.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.cmds as cmds  # noqa: E402


ROOT = Path(__file__).resolve().parents[3]
SCENE_ID = "SE-SCENE-001"
SCENE_NAME = "se_scene_001_party_history_museum"
SCENE_DIR = ROOT / "assets3d" / "maya" / "scenes"
SCRIPT_DIR = ROOT / "assets3d" / "maya" / "scripts"
MATERIAL_DIR = ROOT / "assets3d" / "maya" / "materials" / SCENE_ID
TEXTURE_DIR = ROOT / "assets3d" / "maya" / "textures" / SCENE_ID
RENDER_DIR = ROOT / "assets3d" / "maya" / "renders" / SCENE_ID
FBX_DIR = ROOT / "assets3d" / "exports" / "fbx" / SCENE_ID
GLB_DIR = ROOT / "assets3d" / "exports" / "glb" / SCENE_ID
MANIFEST_DIR = ROOT / "assets3d" / "manifests"
SCENE_PATH = SCENE_DIR / f"{SCENE_ID}.ma"


def ensure_directories() -> None:
    for path in (
        SCENE_DIR,
        MATERIAL_DIR,
        TEXTURE_DIR,
        RENDER_DIR,
        FBX_DIR,
        GLB_DIR,
        MANIFEST_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)

    texture_script = (
        ROOT
        / "assets3d"
        / "maya"
        / "textures"
        / SCENE_ID
        / "generate_textures.ps1"
    )
    if texture_script.exists():
        subprocess.run(
            [
                shutil.which("powershell") or "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(texture_script),
                "-OutputDirectory",
                str(TEXTURE_DIR),
            ],
            cwd=ROOT,
            check=True,
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def git_value(*args: str) -> str:
    git_binary = shutil.which("git") or r"E:\Git\cmd\git.exe"
    try:
        return subprocess.run(
            [git_binary, *args],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def reset_scene() -> None:
    cmds.file(new=True, force=True)
    cmds.currentUnit(linear="m", angle="degree", time="film")
    cmds.setAttr("defaultResolution.width", 1440)
    cmds.setAttr("defaultResolution.height", 900)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1.6)
    cmds.setAttr("defaultResolution.pixelAspect", 1.0)


def make_material(
    name: str,
    color: tuple[float, float, float],
    *,
    specular: float = 0.35,
    cosine_power: float = 32,
    transparency: float = 0.0,
    emission: tuple[float, float, float] | None = None,
) -> str:
    material = cmds.shadingNode("phong", asShader=True, name=name)
    cmds.setAttr(f"{material}.color", *color, type="double3")
    cmds.setAttr(
        f"{material}.specularColor",
        specular,
        specular,
        specular,
        type="double3",
    )
    cmds.setAttr(f"{material}.cosinePower", cosine_power)
    if transparency:
        cmds.setAttr(
            f"{material}.transparency",
            transparency,
            transparency,
            transparency,
            type="double3",
        )
    if emission:
        cmds.setAttr(f"{material}.incandescence", *emission, type="double3")
    shading_group = cmds.sets(
        renderable=True,
        noSurfaceShader=True,
        empty=True,
        name=f"{name}SG",
    )
    cmds.connectAttr(f"{material}.outColor", f"{shading_group}.surfaceShader", force=True)
    return shading_group


def assign_material(node: str, shading_group: str) -> None:
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    if shapes:
        cmds.sets(shapes, edit=True, forceElement=shading_group)


def make_texture_material(name: str, texture_path: Path) -> str:
    material = cmds.shadingNode("phong", asShader=True, name=name)
    cmds.setAttr(f"{material}.specularColor", 0.12, 0.12, 0.12, type="double3")
    cmds.setAttr(f"{material}.cosinePower", 18)
    texture = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=f"{name}_file")
    place = cmds.shadingNode("place2dTexture", asUtility=True, name=f"{name}_place")
    cmds.setAttr(f"{texture}.fileTextureName", str(texture_path), type="string")
    cmds.setAttr(f"{texture}.filterType", 2)
    for source, target in (
        ("outUV", "uvCoord"),
        ("outUvFilterSize", "uvFilterSize"),
        ("vertexCameraOne", "vertexCameraOne"),
    ):
        cmds.connectAttr(f"{place}.{source}", f"{texture}.{target}", force=True)
    cmds.connectAttr(f"{texture}.outColor", f"{material}.color", force=True)
    shading_group = cmds.sets(
        renderable=True,
        noSurfaceShader=True,
        empty=True,
        name=f"{name}SG",
    )
    cmds.connectAttr(f"{material}.outColor", f"{shading_group}.surfaceShader", force=True)
    return shading_group


def bevel(node: str, amount: float = 0.018, segments: int = 2) -> None:
    shapes = cmds.listRelatives(node, shapes=True) or []
    if not shapes:
        return
    try:
        cmds.polyBevel3(
            shapes[0],
            offset=amount,
            segments=segments,
            smoothingAngle=32,
            autoFit=True,
            name=f"{node}_bevel",
        )
    except RuntimeError:
        pass


def group(name: str, parent: str) -> str:
    node = cmds.group(empty=True, name=name)
    cmds.parent(node, parent)
    return node


def cube(
    name: str,
    size: tuple[float, float, float],
    position: tuple[float, float, float],
    material: str,
    parent: str,
    *,
    rotation: tuple[float, float, float] | None = None,
    bevel_amount: float = 0.0,
) -> str:
    node = cmds.polyCube(name=name, width=size[0], height=size[1], depth=size[2])[0]
    cmds.xform(node, translation=position, worldSpace=True)
    if rotation:
        cmds.xform(node, rotation=rotation, worldSpace=True)
    if bevel_amount:
        bevel(node, bevel_amount)
    assign_material(node, material)
    cmds.parent(node, parent)
    return node


def cylinder(
    name: str,
    radius: float,
    height: float,
    position: tuple[float, float, float],
    material: str,
    parent: str,
    *,
    sides: int = 48,
) -> str:
    node = cmds.polyCylinder(
        name=name,
        radius=radius,
        height=height,
        subdivisionsX=sides,
        subdivisionsY=1,
        subdivisionsZ=1,
    )[0]
    cmds.xform(node, translation=position, worldSpace=True)
    assign_material(node, material)
    cmds.parent(node, parent)
    return node


def texture_plane(
    name: str,
    width: float,
    height: float,
    position: tuple[float, float, float],
    material: str,
    parent: str,
    *,
    rotation: tuple[float, float, float] = (0, 0, 0),
) -> str:
    node = cmds.polyPlane(
        name=name,
        width=width,
        height=height,
        subdivisionsX=1,
        subdivisionsY=1,
        axis=(0, 0, 1),
    )[0]
    cmds.xform(node, translation=position, rotation=rotation, worldSpace=True)
    assign_material(node, material)
    cmds.parent(node, parent)
    return node


def torus(
    name: str,
    radius: float,
    section_radius: float,
    position: tuple[float, float, float],
    material: str,
    parent: str,
    *,
    rotation: tuple[float, float, float] = (0, 0, 0),
    scale: tuple[float, float, float] = (1, 1, 1),
) -> str:
    node = cmds.polyTorus(
        name=name,
        radius=radius,
        sectionRadius=section_radius,
        subdivisionsX=64,
        subdivisionsY=16,
    )[0]
    cmds.xform(
        node,
        translation=position,
        rotation=rotation,
        scale=scale,
        worldSpace=True,
    )
    assign_material(node, material)
    cmds.parent(node, parent)
    return node


def aim_camera(transform: str, target: tuple[float, float, float]) -> None:
    target_node = cmds.spaceLocator(name=f"{transform}_AIM", position=target)[0]
    constraint = cmds.aimConstraint(
        target_node,
        transform,
        aimVector=(0, 0, -1),
        upVector=(0, 1, 0),
        worldUpType="vector",
        worldUpVector=(0, 1, 0),
    )[0]
    cmds.delete(constraint, target_node)


def create_camera(
    name: str,
    position: tuple[float, float, float],
    target: tuple[float, float, float],
    focal_length: float,
    parent: str,
) -> str:
    transform = cmds.camera(name=f"{name}_TMP", focalLength=focal_length)[0]
    transform = cmds.rename(transform, name)
    shape = cmds.listRelatives(transform, shapes=True)[0]
    cmds.rename(shape, f"{name}Shape")
    cmds.xform(transform, translation=position, worldSpace=True)
    aim_camera(transform, target)
    cmds.setAttr(f"{name}Shape.nearClipPlane", 0.05)
    cmds.setAttr(f"{name}Shape.farClipPlane", 200)
    cmds.parent(transform, parent)
    return transform


def add_hotspot(
    hotspot_id: str,
    title: str,
    position: tuple[float, float, float],
    hotspot_type: str,
    parent: str,
) -> str:
    node = cmds.spaceLocator(name=f"HOTSPOT_{hotspot_id}", position=position)[0]
    for attr_name, value in (
        ("hotspotId", hotspot_id),
        ("displayTitle", title),
        ("interactionType", hotspot_type),
        ("assetScene", SCENE_ID),
    ):
        cmds.addAttr(node, longName=attr_name, dataType="string")
        cmds.setAttr(f"{node}.{attr_name}", value, type="string")
    cmds.parent(node, parent)
    return node


def add_collision(
    name: str,
    size: tuple[float, float, float],
    position: tuple[float, float, float],
    parent: str,
) -> str:
    node = cmds.polyCube(name=f"COL_{name}", width=size[0], height=size[1], depth=size[2])[0]
    cmds.xform(node, translation=position, worldSpace=True)
    cmds.setAttr(f"{node}.visibility", False)
    cmds.addAttr(node, longName="collisionProxy", attributeType="bool")
    cmds.setAttr(f"{node}.collisionProxy", True)
    cmds.parent(node, parent)
    return node


def create_fluted_column(
    name: str,
    position: tuple[float, float, float],
    materials: dict[str, str],
    parent: str,
) -> str:
    root = group(f"ASSET_COLUMN_{name}", parent)
    x, _, z = position
    cube(f"COL_{name}_BaseA", (1.2, 0.18, 1.2), (x, 0.09, z), materials["stone"], root, bevel_amount=0.025)
    cube(f"COL_{name}_BaseB", (0.96, 0.22, 0.96), (x, 0.29, z), materials["stone"], root, bevel_amount=0.02)
    cylinder(f"COL_{name}_Shaft", 0.36, 4.9, (x, 2.86, z), materials["warm_white"], root, sides=64)
    for index in range(10):
        angle = math.radians(index * 36)
        fx = x + math.cos(angle) * 0.37
        fz = z + math.sin(angle) * 0.37
        cube(
            f"COL_{name}_Flute_{index + 1:02d}",
            (0.045, 4.35, 0.075),
            (fx, 2.82, fz),
            materials["stone"],
            root,
            rotation=(0, -math.degrees(angle), 0),
            bevel_amount=0.008,
        )
    cube(f"COL_{name}_CapitalA", (0.98, 0.16, 0.98), (x, 5.42, z), materials["brass"], root, bevel_amount=0.018)
    cube(f"COL_{name}_CapitalB", (0.76, 0.22, 0.76), (x, 5.61, z), materials["stone"], root, bevel_amount=0.018)
    return root


def create_panel(
    asset_name: str,
    title: str,
    position: tuple[float, float, float],
    size: tuple[float, float],
    rotation_y: float,
    materials: dict[str, str],
    parent: str,
) -> str:
    root = group(asset_name, parent)
    x, y, z = position
    width, height = size
    cube(
        f"{asset_name}_Frame",
        (width + 0.22, height + 0.22, 0.14),
        (x, y, z),
        materials["dark_bronze"],
        root,
        rotation=(0, rotation_y, 0),
        bevel_amount=0.025,
    )
    cube(
        f"{asset_name}_Screen",
        (width, height, 0.155),
        (x, y, z),
        materials["screen_blue"],
        root,
        rotation=(0, rotation_y, 0),
        bevel_amount=0.008,
    )
    cube(
        f"{asset_name}_CaptionBar",
        (width * 0.82, 0.16, 0.18),
        (x, y - height * 0.5 - 0.1, z),
        materials["brass"],
        root,
        rotation=(0, rotation_y, 0),
        bevel_amount=0.006,
    )
    add_hotspot(
        asset_name.replace("ASSET_", ""),
        title,
        position,
        "display_panel",
        root,
    )
    return root


def create_cabinet(
    asset_name: str,
    position: tuple[float, float, float],
    materials: dict[str, str],
    parent: str,
    index: int,
) -> str:
    root = group(asset_name, parent)
    x, _, z = position
    cube(f"{asset_name}_Plinth", (1.58, 0.2, 1.12), (x, 0.1, z), materials["stone"], root, bevel_amount=0.02)
    cube(f"{asset_name}_Body", (1.36, 0.86, 0.9), (x, 0.63, z), materials["walnut"], root, bevel_amount=0.025)
    cube(f"{asset_name}_Top", (1.5, 0.1, 1.02), (x, 1.1, z), materials["brass"], root, bevel_amount=0.01)
    cube(f"{asset_name}_GlassFront", (1.2, 1.15, 0.06), (x, 1.67, z + 0.42), materials["glass"], root, bevel_amount=0.01)
    cube(f"{asset_name}_GlassLeft", (0.06, 1.15, 0.76), (x - 0.61, 1.67, z), materials["glass"], root, bevel_amount=0.01)
    cube(f"{asset_name}_GlassRight", (0.06, 1.15, 0.76), (x + 0.61, 1.67, z), materials["glass"], root, bevel_amount=0.01)
    cube(f"{asset_name}_Canopy", (1.46, 0.08, 0.96), (x, 2.27, z), materials["dark_bronze"], root, bevel_amount=0.01)
    for post_index, (px, pz) in enumerate(
        ((x - 0.61, z - 0.4), (x + 0.61, z - 0.4), (x - 0.61, z + 0.4), (x + 0.61, z + 0.4)),
        start=1,
    ):
        cube(
            f"{asset_name}_Mullion_{post_index:02d}",
            (0.045, 1.18, 0.045),
            (px, 1.67, pz),
            materials["brass"],
            root,
            bevel_amount=0.005,
        )
    artifact = cmds.polySphere(
        name=f"{asset_name}_Artifact",
        radius=0.25,
        subdivisionsX=40,
        subdivisionsY=24,
    )[0]
    cmds.xform(artifact, translation=(x, 1.5, z), scale=(0.8, 1.35, 0.8), worldSpace=True)
    assign_material(artifact, materials["crimson"])
    cmds.parent(artifact, root)
    add_hotspot(
        f"CAB_{index:02d}",
        f"展柜藏品 {index:02d}",
        (x, 1.5, z),
        "selectable_artifact",
        root,
    )
    return root


def create_bench(
    asset_name: str,
    position: tuple[float, float, float],
    materials: dict[str, str],
    parent: str,
) -> str:
    root = group(asset_name, parent)
    x, _, z = position
    cube(f"{asset_name}_Seat", (2.3, 0.14, 0.58), (x, 0.55, z), materials["upholstery"], root, bevel_amount=0.045)
    cube(f"{asset_name}_Frame", (2.4, 0.1, 0.5), (x, 0.45, z), materials["brass"], root, bevel_amount=0.02)
    for index, dx in enumerate((-0.86, 0.86), start=1):
        cube(
            f"{asset_name}_Leg_{index:02d}",
            (0.1, 0.44, 0.42),
            (x + dx, 0.22, z),
            materials["dark_bronze"],
            root,
            bevel_amount=0.01,
        )
    add_collision(f"{asset_name}_Collision", (2.5, 0.8, 0.7), (x, 0.4, z), root)
    return root


def create_sculpture(materials: dict[str, str], parent: str) -> str:
    root = group("ASSET_SCULPTURE_001", parent)
    cylinder("SCULPTURE_PedestalLower", 1.28, 0.18, (0, 0.09, -0.15), materials["stone"], root, sides=96)
    cylinder("SCULPTURE_PedestalMiddle", 1.02, 0.2, (0, 0.28, -0.15), materials["crimson"], root, sides=96)
    cylinder("SCULPTURE_PedestalTop", 0.76, 0.58, (0, 0.67, -0.15), materials["brass"], root, sides=96)
    for index, (rotation, scale) in enumerate(
        (
            ((10, 0, 0), (1.0, 1.0, 0.55)),
            ((62, 18, 22), (0.86, 0.86, 0.52)),
            ((118, -22, -14), (0.72, 0.72, 0.48)),
        ),
        start=1,
    ):
        torus(
            f"SCULPTURE_OriginLoop_{index:02d}",
            1.45,
            0.12,
            (0, 2.24, -0.15),
            materials["crimson"],
            root,
            rotation=rotation,
            scale=scale,
        )
    torus(
        "SCULPTURE_GoldOrbit",
        1.68,
        0.045,
        (0, 2.18, -0.15),
        materials["brass"],
        root,
        rotation=(86, 8, 0),
        scale=(1.15, 1.0, 0.86),
    )
    add_hotspot("CENTER_01", "初心之光主题展区", (0, 2.1, -0.15), "central_exhibit", root)
    return root


def create_text_plaque(
    text: str,
    position: tuple[float, float, float],
    target_width: float,
    material: str,
    parent: str,
) -> str | None:
    try:
        created = cmds.textCurves(
            font="Microsoft YaHei",
            text=text,
            center=True,
        )
        root_name = created[0]
        curves = cmds.listRelatives(root_name, allDescendents=True, type="nurbsCurve") or []
        transforms = [
            cmds.listRelatives(curve, parent=True)[0]
            for curve in curves
            if cmds.listRelatives(curve, parent=True)
        ]
        if not transforms:
            return None
        cmds.select(transforms, replace=True)
        cmds.polyExtrude(depth=0.035, offset=0.004, divisions=1)
        extruded = cmds.ls(selection=True, long=False) or []
        bounds = cmds.exactWorldBoundingBox(root_name)
        width = max(bounds[3] - bounds[0], 0.001)
        scale = target_width / width
        cmds.xform(root_name, scale=(scale, scale, 1), worldSpace=True)
        cmds.xform(root_name, translation=position, rotation=(90, 0, 0), worldSpace=True)
        for node in extruded:
            assign_material(node, material)
        cmds.parent(root_name, parent, relative=True)
        return root_name
    except Exception:
        return None


def build_room(groups: dict[str, str], materials: dict[str, str]) -> None:
    shell = groups["shell"]
    floor = groups["floor"]
    ceiling = groups["ceiling"]
    entry = groups["entry"]
    columns = groups["columns"]
    timeline = groups["timeline"]

    cube("ARCH_FloorSlab", (23.0, 0.18, 14.0), (0, -0.09, 0), materials["stone_floor"], floor, bevel_amount=0.02)
    cube("ARCH_FloorBorderNorth", (23.0, 0.028, 0.48), (0, 0.012, -6.76), materials["red_inlay"], floor)
    cube("ARCH_FloorBorderSouth", (23.0, 0.028, 0.48), (0, 0.012, 6.76), materials["red_inlay"], floor)
    cube("ARCH_FloorBorderWest", (0.48, 0.028, 13.04), (-11.26, 0.012, 0), materials["red_inlay"], floor)
    cube("ARCH_FloorBorderEast", (0.48, 0.028, 13.04), (11.26, 0.012, 0), materials["red_inlay"], floor)
    cube("ARCH_AxisRoute", (4.6, 0.028, 11.9), (0, 0.022, 0.25), materials["route"], floor)
    for index, x in enumerate((-9.4, -5.6, -1.8, 1.8, 5.6, 9.4), start=1):
        cube(f"FLOOR_SeamX_{index:02d}", (0.018, 0.008, 13.6), (x, 0.01, 0), materials["seam"], floor)
    for index, z in enumerate((-6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0), start=1):
        cube(f"FLOOR_SeamZ_{index:02d}", (22.6, 0.008, 0.018), (0, 0.01, z), materials["seam"], floor)
    cylinder("FLOOR_MedallionRim", 2.75, 0.025, (0, 0.025, -0.2), materials["brass"], floor, sides=96)
    torus("FLOOR_MedallionInner", 1.82, 0.035, (0, 0.04, -0.2), materials["red_inlay"], floor, rotation=(0, 0, 0))

    cube("ARCH_LeftWallLower", (0.26, 2.2, 14.0), (-11.37, 1.1, 0), materials["stone_wall"], shell, bevel_amount=0.015)
    cube("ARCH_LeftWallUpper", (0.2, 4.2, 14.0), (-11.4, 4.3, 0), materials["museum_red"], shell, bevel_amount=0.015)
    cube("ARCH_RightWallLower", (0.26, 2.2, 14.0), (11.37, 1.1, 0), materials["stone_wall"], shell, bevel_amount=0.015)
    cube("ARCH_RightWallUpper", (0.2, 4.2, 14.0), (11.4, 4.3, 0), materials["museum_red"], shell, bevel_amount=0.015)
    cube("ARCH_BackWall", (23.0, 6.4, 0.28), (0, 3.2, -6.86), materials["museum_red"], shell, bevel_amount=0.015)

    cube("ENTRY_FrontLeftWall", (8.45, 6.4, 0.3), (-7.28, 3.2, 6.86), materials["stone_wall"], shell, bevel_amount=0.015)
    cube("ENTRY_FrontRightWall", (8.45, 6.4, 0.3), (7.28, 3.2, 6.86), materials["stone_wall"], shell, bevel_amount=0.015)
    cube("ENTRY_FrontLintel", (8.9, 1.6, 0.34), (0, 5.6, 6.86), materials["museum_red"], shell, bevel_amount=0.02)
    cube("ENTRY_OuterLeftPier", (0.55, 4.6, 0.7), (-2.92, 2.3, 7.13), materials["dark_bronze"], entry, bevel_amount=0.03)
    cube("ENTRY_OuterRightPier", (0.55, 4.6, 0.7), (2.92, 2.3, 7.13), materials["dark_bronze"], entry, bevel_amount=0.03)
    cube("ENTRY_Header", (6.4, 0.42, 0.72), (0, 4.75, 7.13), materials["dark_bronze"], entry, bevel_amount=0.03)
    cube("ENTRY_GoldLine", (5.25, 0.06, 0.76), (0, 4.5, 7.15), materials["brass"], entry)
    for index, z in enumerate((7.45, 7.82, 8.19), start=1):
        cube(f"ENTRY_Step_{index:02d}", (6.2, 0.12, 0.38), (0, 0.06 + (3-index)*0.12, z), materials["stone_light"], entry, bevel_amount=0.015)
    cube("ENTRY_DoorLeftRedGlass", (1.36, 3.35, 0.08), (-1.52, 2.16, 7.06), materials["glass_red"], entry, bevel_amount=0.01)
    cube("ENTRY_DoorRightRedGlass", (1.36, 3.35, 0.08), (1.52, 2.16, 7.06), materials["glass_red"], entry, bevel_amount=0.01)
    for x in (-2.55, -0.72, 0.72, 2.55):
        cube(f"ENTRY_Mullion_{x:+.2f}".replace(".", "_"), (0.07, 4.1, 0.12), (x, 2.15, 7.03), materials["brass"], entry)

    for index, z in enumerate((-5.0, -2.4, 2.4, 5.0), start=1):
        create_fluted_column(f"{index:02d}L", (-8.5, 0, z), materials, columns)
        create_fluted_column(f"{index:02d}R", (8.5, 0, z), materials, columns)

    cube("CEIL_Base", (23.0, 0.18, 14.0), (0, 6.48, 0), materials["ceiling"], ceiling, bevel_amount=0.015)
    cube("CEIL_CentralSpine", (21.3, 0.2, 0.42), (0, 6.23, 0), materials["dark_bronze"], ceiling, bevel_amount=0.012)
    for index, z in enumerate((-5.2, -2.6, 0, 2.6, 5.2), start=1):
        cube(f"CEIL_CrossBeam_{index:02d}", (21.0, 0.2, 0.18), (0, 6.22, z), materials["dark_bronze"], ceiling, bevel_amount=0.01)
    for index, x in enumerate((-8.2, -5.4, -2.7, 2.7, 5.4, 8.2), start=1):
        cube(f"CEIL_LongBeam_{index:02d}", (0.18, 0.2, 12.5), (x, 6.22, 0), materials["dark_bronze"], ceiling, bevel_amount=0.01)
    torus("CEIL_OvalCoffer", 3.25, 0.12, (0, 6.08, -0.2), materials["brass"], ceiling, rotation=(0, 0, 0), scale=(1.0, 1.0, 0.55))

    # Layered hero wall and original sunburst, without protected emblems or third-party art.
    cube("HERO_WallBackdrop", (11.8, 3.75, 0.17), (0, 3.55, -6.64), materials["deep_red"], timeline, bevel_amount=0.025)
    cube("HERO_GoldFrameTop", (10.6, 0.09, 0.2), (0, 5.45, -6.51), materials["brass"], timeline)
    cube("HERO_GoldFrameBottom", (10.6, 0.09, 0.2), (0, 1.64, -6.51), materials["brass"], timeline)
    cube("HERO_GoldFrameLeft", (0.09, 3.9, 0.2), (-5.34, 3.55, -6.51), materials["brass"], timeline)
    cube("HERO_GoldFrameRight", (0.09, 3.9, 0.2), (5.34, 3.55, -6.51), materials["brass"], timeline)
    for index in range(25):
        angle = math.radians(-80 + index * 6.6667)
        length = 1.1 if index % 2 == 0 else 0.76
        x = math.sin(angle) * length
        y = 3.55 + math.cos(angle) * length
        cube(
            f"HERO_SunRay_{index + 1:02d}",
            (0.055, length, 0.07),
            (x, y, -6.46),
            materials["brass"],
            timeline,
            rotation=(0, 0, -math.degrees(angle)),
            bevel_amount=0.004,
        )
    create_text_plaque("党史教育展馆", (0, 4.35, -6.42), 5.3, materials["brass"], timeline)
    create_text_plaque("初心 使命 征程", (0, 2.18, -6.42), 3.9, materials["warm_white"], timeline)
    texture_plane(
        "HERO_InscriptionTexture",
        7.3,
        2.28,
        (0, 3.78, -6.42),
        materials["hero_inscription"],
        timeline,
    )
    add_hotspot("HERO_01", "党史教育主题序厅", (0, 3.55, -6.3), "hero_exhibit", timeline)

    # Side-wall interpretive panels and plinths.
    panel_specs = (
        ("ASSET_DISPLAY_PANEL_001", "星火初燃", (-11.15, 3.45, -3.9), (2.45, 1.45), 90),
        ("ASSET_DISPLAY_PANEL_002", "伟大转折", (-11.15, 3.45, -0.6), (2.45, 1.45), 90),
        ("ASSET_DISPLAY_PANEL_003", "复兴征程", (11.15, 3.45, 1.35), (2.45, 1.45), -90),
        ("ASSET_DISPLAY_PANEL_004", "时代答卷", (11.15, 3.45, 4.55), (2.45, 1.45), -90),
    )
    for asset_name, title, position, size, rotation_y in panel_specs:
        panel = create_panel(asset_name, title, position, size, rotation_y, materials, timeline)
        texture_name = asset_name[-3:] + ".png"
        x, y, z = position
        if rotation_y > 0:
            texture_position = (x + 0.091, y, z)
            texture_rotation = (0, 90, 0)
        else:
            texture_position = (x - 0.091, y, z)
            texture_rotation = (0, -90, 0)
        texture_plane(
            f"{asset_name}_TitleTexture",
            size[0] * 0.86,
            size[1] * 0.46,
            texture_position,
            materials[f"panel_{asset_name[-3:]}"],
            panel,
            rotation=texture_rotation,
        )

    # Narrow brass ribs give the red walls a crafted rhythm and readable scale.
    for side, x in (("L", -11.24), ("R", 11.24)):
        for index, z in enumerate((-6.1, -4.8, -3.5, -2.2, -0.9, 0.4, 1.7, 3.0, 4.3, 5.6), start=1):
            cube(f"TRIM_{side}_WallRib_{index:02d}", (0.045, 4.0, 0.045), (x, 4.3, z), materials["brass"], shell)


def build_exhibits(groups: dict[str, str], materials: dict[str, str]) -> None:
    exhibition = groups["exhibition_a"]
    furniture = groups["furniture"]
    create_sculpture(materials, exhibition)
    create_cabinet("ASSET_CABINET_001", (-7.4, 0, -4.9), materials, exhibition, 1)
    create_cabinet("ASSET_CABINET_002", (7.4, 0, -4.9), materials, exhibition, 2)
    create_cabinet("ASSET_CABINET_003", (-7.4, 0, 4.75), materials, exhibition, 3)
    create_cabinet("ASSET_CABINET_004", (7.4, 0, 4.75), materials, exhibition, 4)
    create_bench("ASSET_BENCH_001", (-4.7, 0, 2.9), materials, furniture)
    create_bench("ASSET_BENCH_002", (4.7, 0, 2.9), materials, furniture)
    create_bench("ASSET_BENCH_003", (-4.7, 0, -3.35), materials, furniture)
    create_bench("ASSET_BENCH_004", (4.7, 0, -3.35), materials, furniture)

    # Free-standing low display plinths and original abstractions extend the route.
    plinth_specs = ((-4.4, -5.55), (4.4, -5.55), (-4.1, 5.4), (4.1, 5.4))
    for index, (x, z) in enumerate(plinth_specs, start=1):
        cylinder(f"PLINTH_{index:02d}", 0.52, 0.72, (x, 0.36, z), materials["stone"], exhibition, sides=64)
        torus(
            f"PLINTH_{index:02d}_Object",
            0.32,
            0.075,
            (x, 1.02, z),
            materials["crimson"] if index % 2 else materials["brass"],
            exhibition,
            rotation=(90, index * 18, 0),
        )
        add_hotspot(f"PLINTH_{index:02d}", f"专题展品 {index:02d}", (x, 1.02, z), "selectable_object", exhibition)

    # Soft planters near the entrance.
    for index, x in enumerate((-3.25, 3.25), start=1):
        cylinder(f"PLANTER_{index:02d}", 0.48, 0.62, (x, 0.31, 5.75), materials["stone"], furniture, sides=48)
        cylinder(f"PLANTER_{index:02d}_Soil", 0.4, 0.035, (x, 0.635, 5.75), materials["soil"], furniture, sides=48)
        for leaf in range(7):
            angle = math.radians(leaf * 51.43)
            cube(
                f"PLANTER_{index:02d}_Leaf_{leaf + 1:02d}",
                (0.1, 0.75, 0.04),
                (x + math.cos(angle) * 0.2, 1.1, 5.75 + math.sin(angle) * 0.2),
                materials["plant"],
                furniture,
                rotation=(0, -math.degrees(angle), 12 if leaf % 2 else -12),
                bevel_amount=0.01,
            )


def build_lighting(groups: dict[str, str]) -> None:
    lighting = groups["lighting"]
    for index, x in enumerate((-8.2, -4.1, 0, 4.1, 8.2), start=1):
        for z_index, z in enumerate((-5.2, -2.6, 0, 2.6, 5.2), start=1):
            transform = cmds.createNode(
                "transform",
                name=f"LGT_Ceiling_{index:02d}_{z_index:02d}",
            )
            shape = cmds.createNode(
                "areaLight",
                name=f"{transform}_SHAPE",
                parent=transform,
            )
            cmds.setAttr(f"{shape}.intensity", 380 if (x == 0 or z == 0) else 220)
            cmds.setAttr(f"{shape}.color", 1.0, 0.9, 0.75, type="double3")
            cmds.xform(transform, translation=(x, 6.02, z), worldSpace=True)
            cmds.parent(transform, lighting)

    for index, x in enumerate((-3.4, 3.4), start=1):
        transform = cmds.createNode(
            "transform",
            name=f"LGT_SculptureSpot_{index:02d}",
        )
        spot_shape = cmds.createNode(
            "spotLight",
            name=f"LGT_SculptureSpot_{index:02d}_SHAPE",
            parent=transform,
        )
        cmds.setAttr(f"{spot_shape}.intensity", 900)
        cmds.setAttr(f"{spot_shape}.coneAngle", 32)
        cmds.setAttr(f"{spot_shape}.penumbraAngle", 8)
        cmds.setAttr(f"{spot_shape}.color", 1.0, 0.72, 0.46, type="double3")
        cmds.xform(transform, translation=(x, 5.55, 1.8), worldSpace=True)
        aim_camera(transform, (0, 2.1, -0.2))
        cmds.parent(transform, lighting)


def export_fbx(path: Path, node: str) -> str:
    cmds.loadPlugin("fbxmaya", quiet=True)
    cmds.select(node, hierarchy=True)
    cmds.FBXResetExport()
    cmds.FBXExportSmoothMesh("-v", True)
    cmds.FBXExportTangents("-v", True)
    cmds.FBXExportUpAxis("y")
    cmds.FBXExport("-file", str(path), "-s")
    return str(path)


def main() -> None:
    ensure_directories()
    reset_scene()
    cmds.file(rename=str(SCENE_PATH))

    root = cmds.group(empty=True, name=f"{SCENE_ID}_ROOT")
    architecture = group("GRP_ARCHITECTURE", root)
    groups = {
        "architecture": architecture,
        "shell": group("GRP_ARCHITECTURE_SHELL", architecture),
        "columns": group("GRP_COLUMNS", architecture),
        "floor": group("GRP_FLOOR", architecture),
        "ceiling": group("GRP_CEILING", architecture),
        "entry": group("GRP_ENTRY", architecture),
        "timeline": group("GRP_TIMELINE_EXHIBITS", root),
        "exhibition_a": group("GRP_EXHIBITION_A", root),
        "furniture": group("GRP_FURNITURE", root),
        "lighting": group("GRP_LIGHTING", root),
        "cameras": group("GRP_CAMERAS", root),
        "hotspots": group("GRP_INTERACTION_METADATA", root),
        "collisions": group("GRP_COLLISION_PROXIES", root),
    }

    materials = {
        "stone_floor": make_material("MAT_StoneFloor", (0.60, 0.58, 0.52), specular=0.24, cosine_power=48),
        "stone": make_material("MAT_ArchitecturalStone", (0.68, 0.65, 0.57), specular=0.18, cosine_power=36),
        "stone_wall": make_material("MAT_WallLimestone", (0.72, 0.69, 0.60), specular=0.16, cosine_power=28),
        "stone_light": make_material("MAT_LightStone", (0.78, 0.75, 0.66), specular=0.22, cosine_power=42),
        "warm_white": make_material("MAT_WarmWhite", (0.82, 0.79, 0.69), specular=0.24, cosine_power=30),
        "museum_red": make_material("MAT_MuseumRed", (0.095, 0.018, 0.022), specular=0.18, cosine_power=20),
        "deep_red": make_material("MAT_DeepRed", (0.055, 0.010, 0.015), specular=0.2, cosine_power=16),
        "crimson": make_material("MAT_CrimsonSculpture", (0.28, 0.022, 0.018), specular=0.32, cosine_power=42),
        "red_inlay": make_material("MAT_RedInlay", (0.16, 0.018, 0.016), specular=0.2, cosine_power=28),
        "route": make_material("MAT_VisitRoute", (0.018, 0.06, 0.105), specular=0.26, cosine_power=24),
        "brass": make_material("MAT_BrushedBrass", (0.53, 0.37, 0.14), specular=0.8, cosine_power=70),
        "dark_bronze": make_material("MAT_DarkBronze", (0.055, 0.065, 0.065), specular=0.55, cosine_power=44),
        "walnut": make_material("MAT_Walnut", (0.16, 0.075, 0.035), specular=0.18, cosine_power=18),
        "upholstery": make_material("MAT_Upholstery", (0.23, 0.055, 0.035), specular=0.12, cosine_power=12),
        "screen_blue": make_material("MAT_DisplayBlueBlack", (0.01, 0.06, 0.11), specular=0.6, cosine_power=64, emission=(0.01, 0.035, 0.06)),
        "glass": make_material("MAT_Glass", (0.54, 0.72, 0.76), specular=0.9, cosine_power=80, transparency=0.62),
        "glass_red": make_material("MAT_RedGlass", (0.34, 0.06, 0.04), specular=0.8, cosine_power=72, transparency=0.56),
        "seam": make_material("MAT_FloorSeam", (0.18, 0.17, 0.15), specular=0.1, cosine_power=10),
        "soil": make_material("MAT_Soil", (0.055, 0.035, 0.02), specular=0.05, cosine_power=8),
        "plant": make_material("MAT_Plant", (0.08, 0.18, 0.07), specular=0.12, cosine_power=20),
        "ceiling": make_material("MAT_Ceiling", (0.32, 0.30, 0.26), specular=0.12, cosine_power=18),
        "hero_inscription": make_texture_material(
            "MAT_HeroInscription",
            TEXTURE_DIR / "hero_inscription.png",
        ),
        "panel_001": make_texture_material("MAT_PanelTitle001", TEXTURE_DIR / "panel_01.png"),
        "panel_002": make_texture_material("MAT_PanelTitle002", TEXTURE_DIR / "panel_02.png"),
        "panel_003": make_texture_material("MAT_PanelTitle003", TEXTURE_DIR / "panel_03.png"),
        "panel_004": make_texture_material("MAT_PanelTitle004", TEXTURE_DIR / "panel_04.png"),
    }

    build_room(groups, materials)
    build_exhibits(groups, materials)
    build_lighting(groups)

    create_camera("CAM_Entrance", (0, 3.15, 17.5), (0, 2.6, 4.0), 30, groups["cameras"])
    create_camera("CAM_InteriorWide", (0, 2.75, 6.05), (0, 1.9, -2.7), 18, groups["cameras"])
    create_camera("CAM_KeyExhibit", (7.0, 2.6, 6.1), (0, 2.0, 0.0), 24, groups["cameras"])
    top_transform = cmds.camera(
        name="CAM_TopStructure_TMP",
        orthographic=True,
    )[0]
    top_transform = cmds.rename(top_transform, "CAM_TopStructure")
    top_shape = cmds.listRelatives(top_transform, shapes=True)[0]
    top_shape = cmds.rename(top_shape, "CAM_TopStructureShape")
    cmds.setAttr(f"{top_shape}.orthographic", True)
    cmds.setAttr(f"{top_shape}.orthographicWidth", 26.0)
    cmds.xform(top_transform, translation=(0, 15.0, -0.2), rotation=(-90, 0, 0), worldSpace=True)
    cmds.parent(top_transform, groups["cameras"])

    add_collision("HallFloor", (23.0, 0.2, 14.0), (0, 0, 0), groups["collisions"])
    add_collision("BackWall", (23.0, 6.4, 0.3), (0, 3.2, -6.86), groups["collisions"])
    add_collision("LeftWall", (0.3, 6.4, 14.0), (-11.37, 3.2, 0), groups["collisions"])
    add_collision("RightWall", (0.3, 6.4, 14.0), (11.37, 3.2, 0), groups["collisions"])

    transforms = cmds.ls(type="transform", long=False) or []
    mesh_shapes = cmds.ls(type="mesh", long=False) or []
    uv_meshes = [shape for shape in mesh_shapes if (cmds.polyEvaluate(shape, uvcoord=True) or 0) > 0]
    hotspot_count = len(cmds.ls(f"HOTSPOT_*", type="transform") or [])
    hierarchy_nodes = []
    for node in cmds.listRelatives(
        root,
        allDescendents=True,
        type="transform",
        fullPath=True,
    ) or []:
        parent = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
        hierarchy_nodes.append(
            {
                "name": node.split("|")[-1],
                "path": node,
                "parent": parent.split("|")[-1] if parent else None,
                "type": "transform",
            }
        )
    hierarchy_path = MANIFEST_DIR / f"{SCENE_ID}-scene-tree.json"
    hierarchy_path.write_text(
        json.dumps(
            {
                "sceneId": SCENE_ID,
                "upAxis": "Y",
                "units": "meters",
                "nodes": hierarchy_nodes,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    cmds.select(clear=True)
    cmds.file(save=True, type="mayaAscii")

    exports = {
        "full": (FBX_DIR / f"{SCENE_ID}-Full.fbx", root),
        "architecture": (FBX_DIR / f"{SCENE_ID}-Architecture.fbx", groups["architecture"]),
        "exhibition_a": (FBX_DIR / f"{SCENE_ID}-Exhibition-A.fbx", groups["exhibition_a"]),
        "cabinet": (FBX_DIR / "SE-ASSET-Cabinet-001.fbx", "ASSET_CABINET_001"),
        "display_panel": (FBX_DIR / "SE-ASSET-DisplayPanel-001.fbx", "ASSET_DISPLAY_PANEL_001"),
        "bench": (FBX_DIR / "SE-ASSET-Bench-001.fbx", "ASSET_BENCH_001"),
        "sculpture": (FBX_DIR / "SE-ASSET-Sculpture-001.fbx", "ASSET_SCULPTURE_001"),
    }
    export_records = []
    for key, (path, node) in exports.items():
        exported_node = node if cmds.objExists(node) else f"GRP_{node}"
        export_fbx(path, exported_node)
        export_records.append(
            {
                "key": key,
                "node": exported_node,
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )

    texture_mapping = {
        "hero_inscription": "hero_inscription.png",
        "panel_001": "panel_01.png",
        "panel_002": "panel_02.png",
        "panel_003": "panel_03.png",
        "panel_004": "panel_04.png",
    }
    material_records = []
    for key, shading_group in materials.items():
        material_name = (
            cmds.listConnections(f"{shading_group}.surfaceShader") or [key]
        )[0]
        texture_file = texture_mapping.get(key)
        material_records.append(
            {
                "name": material_name,
                "type": "phong",
                "source": "original SmartEdu XR procedural material",
                "textureFiles": (
                    [
                        str(
                            (
                                TEXTURE_DIR / texture_file
                            ).relative_to(ROOT)
                        ).replace("\\", "/")
                    ]
                    if texture_file
                    else []
                ),
            }
        )
    texture_records = [
        {
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "license": "Original SmartEdu XR generated texture",
        }
        for path in sorted(TEXTURE_DIR.glob("*.png"))
    ]
    material_manifest = {
        "sceneId": SCENE_ID,
        "materials": material_records,
        "textureAssets": texture_records,
        "notes": "No external textures or third-party material libraries are used.",
    }
    (MATERIAL_DIR / "materials.json").write_text(
        json.dumps(material_manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    cmds.file(save=True, type="mayaAscii")
    manifest = {
        "schemaVersion": 2,
        "sceneId": SCENE_ID,
        "title": "党史教育展馆",
        "status": "candidate-awaiting-art-and-owner-review",
        "formalScenarioCount": 0,
        "candidateScenarioCount": 1,
        "artDirectionSource": "Codex original baseline; ChatGPT concept review pending",
        "procurementReference": "采购需求第1项 思政教育教学中心平台；第11项融媒体门户保留",
        "sourceCommit": os.getenv("SMARTEDU_GIT_COMMIT") or git_value("rev-parse", "HEAD"),
        "productionTool": {
            "name": "Autodesk Maya",
            "version": "2025",
            "mayaPython": "3.11.4",
        },
        "units": "meters",
        "upAxis": "Y",
        "scene": {
            "path": str(SCENE_PATH.relative_to(ROOT)).replace("\\", "/"),
            "bytes": SCENE_PATH.stat().st_size,
            "sha256": sha256_file(SCENE_PATH),
        },
        "statistics": {
            "transformCount": len(transforms),
            "meshCount": len(mesh_shapes),
            "uvMeshCount": len(uv_meshes),
            "materialCount": len(materials),
            "textureCount": len(texture_records),
            "cameraCount": 4,
            "hotspotCount": hotspot_count,
        },
        "fbxExports": export_records,
        "materials": str((MATERIAL_DIR / "materials.json").relative_to(ROOT)).replace("\\", "/"),
        "textures": texture_records,
        "sceneHierarchy": str(hierarchy_path.relative_to(ROOT)).replace("\\", "/"),
        "renderCameras": [
            "CAM_Entrance",
            "CAM_InteriorWide",
            "CAM_KeyExhibit",
            "CAM_TopStructure",
        ],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path = MANIFEST_DIR / f"{SCENE_ID}.manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    finally:
        maya.standalone.uninitialize()

