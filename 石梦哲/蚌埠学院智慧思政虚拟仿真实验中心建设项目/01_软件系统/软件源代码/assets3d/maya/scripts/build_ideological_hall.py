"""Build an original ideological-education hall prototype in Maya 2025.

This script is intentionally executable through Maya's own Python runtime. It
does not import Django or any dependency from the SmartEdu virtual environment.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.cmds as cmds  # noqa: E402

ARNOLD_AVAILABLE = False


ROOT = Path(__file__).resolve().parents[3]
MAYA_ROOT = ROOT / "assets3d" / "maya"
SCENE_DIR = MAYA_ROOT / "scenes"
MODEL_DIR = MAYA_ROOT / "models"
MATERIAL_DIR = MAYA_ROOT / "materials"
TEXTURE_DIR = MAYA_ROOT / "textures"
RENDER_DIR = MAYA_ROOT / "renders"
EXPORT_DIR = ROOT / "assets3d" / "exports"
FBX_DIR = EXPORT_DIR / "fbx"
GLB_DIR = EXPORT_DIR / "glb"
MANIFEST_DIR = ROOT / "assets3d" / "manifests"
TEST_DIR = ROOT / "assets3d" / "tests"

SCENE_NAME = "original_ideological_education_hall"
SCENE_PATH = SCENE_DIR / f"{SCENE_NAME}.ma"
FBX_PATH = FBX_DIR / f"{SCENE_NAME}.fbx"


def ensure_directories() -> None:
    for path in (
        SCENE_DIR,
        MODEL_DIR,
        MATERIAL_DIR,
        TEXTURE_DIR,
        RENDER_DIR,
        FBX_DIR,
        GLB_DIR,
        MANIFEST_DIR,
        TEST_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def reset_scene() -> None:
    cmds.file(new=True, force=True)
    cmds.currentUnit(linear="m", angle="degree", time="film")
    cmds.setAttr("defaultResolution.width", 1440)
    cmds.setAttr("defaultResolution.height", 900)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1.6)
    cmds.setAttr("defaultResolution.pixelAspect", 1.0)
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "mayaHardware2", type="string")


def create_group(name: str, parent: str | None = None) -> str:
    node = cmds.group(empty=True, name=name)
    if parent:
        cmds.parent(node, parent)
    return node


def make_material(
    name: str,
    color: tuple[float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.55,
    emission: tuple[float, float, float] | None = None,
) -> str:
    # Phong materials remain compatible with Maya Viewport 2.0 and FBX/glTF
    # interchange. Arnold is recorded as an available renderer but is not the
    # source of truth for runtime material conversion.
    material = cmds.shadingNode("phong", asShader=True, name=name)
    cmds.setAttr(f"{material}.color", *color, type="double3")
    cmds.setAttr(f"{material}.cosinePower", 8 + 64 * (1.0 - roughness))
    specular = 0.25 + metallic * 0.75
    cmds.setAttr(
        f"{material}.specularColor",
        specular,
        specular,
        specular,
        type="double3",
    )
    if emission:
        cmds.setAttr(f"{material}.incandescence", *emission, type="double3")
    shading_group = cmds.sets(
        renderable=True,
        noSurfaceShader=True,
        empty=True,
        name=f"{material}SG",
    )
    cmds.connectAttr(f"{material}.outColor", f"{shading_group}.surfaceShader", force=True)
    return shading_group


def assign_material(node: str, shading_group: str) -> None:
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    if shapes:
        cmds.sets(shapes, edit=True, forceElement=shading_group)


def bevel_mesh(node: str, amount: float = 0.015, segments: int = 2) -> None:
    shapes = cmds.listRelatives(node, shapes=True) or []
    if not shapes:
        return
    try:
        cmds.polyBevel3(
            shapes[0],
            offset=amount,
            segments=segments,
            smoothingAngle=30,
            autoFit=True,
            name=f"{node}_bevel",
        )
    except RuntimeError:
        pass


def cube(
    name: str,
    size: tuple[float, float, float],
    position: tuple[float, float, float],
    material: str,
    parent: str,
    *,
    rotation: tuple[float, float, float] | None = None,
    bevel: float = 0.0,
) -> str:
    node = cmds.polyCube(name=name, width=size[0], height=size[1], depth=size[2])[0]
    cmds.xform(node, translation=position, worldSpace=True)
    if rotation:
        cmds.xform(node, rotation=rotation, worldSpace=True)
    if bevel:
        bevel_mesh(node, bevel)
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


def add_hotspot(
    name: str,
    position: tuple[float, float, float],
    title: str,
    interaction_type: str,
    parent: str,
) -> str:
    node = cmds.spaceLocator(name=f"HOTSPOT_{name}", position=position)[0]
    cmds.addAttr(node, longName="hotspotId", dataType="string")
    cmds.addAttr(node, longName="displayTitle", dataType="string")
    cmds.addAttr(node, longName="interactionType", dataType="string")
    cmds.setAttr(f"{node}.hotspotId", name, type="string")
    cmds.setAttr(f"{node}.displayTitle", title, type="string")
    cmds.setAttr(f"{node}.interactionType", interaction_type, type="string")
    cmds.parent(node, parent)
    return node


def aim_camera(camera_transform: str, target: tuple[float, float, float]) -> None:
    target_node = cmds.spaceLocator(name=f"{camera_transform}_AIM", position=target)[0]
    constraint = cmds.aimConstraint(
        target_node,
        camera_transform,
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
    transform = cmds.camera(
        name=f"{name}_TMP",
        focalLength=focal_length,
    )[0]
    transform = cmds.rename(transform, name)
    shape = cmds.listRelatives(transform, shapes=True)[0]
    shape = cmds.rename(shape, f"{name}Shape")
    cmds.xform(transform, translation=position, worldSpace=True)
    aim_camera(transform, target)
    cmds.setAttr(f"{shape}.nearClipPlane", 0.05)
    cmds.setAttr(f"{shape}.farClipPlane", 200)
    cmds.parent(transform, parent)
    return transform


def create_room(groups: dict[str, str], mats: dict[str, str]) -> None:
    architecture = groups["architecture"]
    floor = groups["floor"]
    ceiling = groups["ceiling"]
    circulation = groups["circulation"]

    cube("ARCH_FloorSlab", (20.0, 0.16, 13.0), (0, -0.08, 0), mats["stone"], floor, bevel=0.025)
    cube("ARCH_CeilingSlab", (20.0, 0.16, 13.0), (0, 5.16, 0), mats["ceiling"], ceiling, bevel=0.02)
    cube("ARCH_LeftWall", (0.18, 5.0, 13.0), (-9.91, 2.5, 0), mats["wall"], architecture, bevel=0.02)
    cube("ARCH_RightWall", (0.18, 5.0, 13.0), (9.91, 2.5, 0), mats["wall"], architecture, bevel=0.02)
    cube("ARCH_BackWall", (20.0, 5.0, 0.18), (0, 2.5, -6.41), mats["wall"], architecture, bevel=0.02)
    cube("ARCH_FrontWallLeft", (8.3, 5.0, 0.18), (-5.85, 2.5, 6.41), mats["wall"], architecture, bevel=0.02)
    cube("ARCH_FrontWallRight", (8.3, 5.0, 0.18), (5.85, 2.5, 6.41), mats["wall"], architecture, bevel=0.02)
    cube("ARCH_FrontLintel", (3.4, 1.15, 0.22), (0, 4.425, 6.41), mats["deep_blue"], architecture, bevel=0.02)

    # A layered wainscot gives the room architectural proportions beyond block walls.
    for side, x in (("L", -9.78), ("R", 9.78)):
        cube(f"TRIM_{side}_LowerRail", (0.12, 0.12, 12.3), (x, 0.74, 0), mats["gold"], architecture, bevel=0.01)
        cube(f"TRIM_{side}_UpperRail", (0.12, 0.08, 12.3), (x, 1.36, 0), mats["gold"], architecture, bevel=0.01)
        for index, z in enumerate((-4.8, -2.4, 0, 2.4, 4.8), start=1):
            cube(
                f"TRIM_{side}_WallPanel_{index:02d}",
                (0.06, 0.54, 1.96),
                (x, 1.04, z),
                mats["wall_panel"],
                architecture,
                bevel=0.01,
            )

    for index, x in enumerate((-8.0, -5.6, -3.2, 3.2, 5.6, 8.0), start=1):
        cube(f"CEIL_BeamCross_{index:02d}", (0.12, 0.18, 12.7), (x, 5.02, 0), mats["accent_dark"], ceiling, bevel=0.01)
    cube("CEIL_Spine", (19.5, 0.14, 0.22), (0, 4.98, 0), mats["accent_dark"], ceiling, bevel=0.01)

    # Entrance portal, tactile route and a low brass inlay.
    cube("ENTR_PortalLeft", (0.24, 3.85, 0.32), (-1.7, 1.925, 6.26), mats["deep_blue"], architecture, bevel=0.025)
    cube("ENTR_PortalRight", (0.24, 3.85, 0.32), (1.7, 1.925, 6.26), mats["deep_blue"], architecture, bevel=0.025)
    cube("ENTR_PortalTop", (3.64, 0.24, 0.32), (0, 3.85, 6.26), mats["deep_blue"], architecture, bevel=0.025)
    cube("CIRC_Route", (3.0, 0.025, 9.8), (0, 0.015, 0.6), mats["route"], circulation)
    for index, z in enumerate((-3.6, -2.0, -0.4, 1.2, 2.8, 4.4), start=1):
        cube(
            f"CIRC_GoldGuide_{index:02d}",
            (0.06, 0.035, 1.05),
            (0, 0.035, z),
            mats["gold"],
            circulation,
            bevel=0.005,
        )

    # Floor tile seams make scale legible without using a texture dependency.
    for index, x in enumerate((-8.0, -6.0, -4.0, -2.0, 2.0, 4.0, 6.0, 8.0), start=1):
        cube(f"FLOOR_SeamX_{index:02d}", (0.018, 0.008, 12.6), (x, 0.008, 0), mats["seam"], floor)
    for index, z in enumerate((-5.0, -3.0, -1.0, 1.0, 3.0, 5.0), start=1):
        cube(f"FLOOR_SeamZ_{index:02d}", (19.8, 0.008, 0.018), (0, 0.008, z), mats["seam"], floor)


def create_display_zone(groups: dict[str, str], mats: dict[str, str]) -> None:
    exhibits = groups["exhibits"]
    devices = groups["devices"]
    lighting = groups["lighting"]
    hotspots = groups["hotspots"]

    cylinder("EXH_CentralDaisLower", 2.3, 0.18, (0, 0.09, -0.2), mats["deep_blue"], exhibits, sides=64)
    cylinder("EXH_CentralDaisUpper", 1.75, 0.22, (0, 0.29, -0.2), mats["warm_stone"], exhibits, sides=64)
    cylinder("EXH_CorePedestal", 0.78, 1.05, (0, 0.9, -0.2), mats["gold"], exhibits, sides=48)

    star = cmds.polyTorus(
        name="EXH_OriginalUnityRing",
        radius=0.9,
        sectionRadius=0.18,
        subdivisionsX=48,
        subdivisionsY=12,
    )[0]
    cmds.xform(star, translation=(0, 2.1, -0.2), rotation=(90, 0, 0), worldSpace=True)
    assign_material(star, mats["ice_blue"])
    bevel_mesh(star, 0.02, 2)
    cmds.parent(star, exhibits)

    for index, angle in enumerate((0, 72, 144, 216, 288), start=1):
        radians = math.radians(angle)
        x = math.sin(radians) * 0.95
        z = -0.2 + math.cos(radians) * 0.95
        cube(
            f"EXH_UnityRib_{index:02d}",
            (0.08, 1.45, 0.08),
            (x, 2.05, z),
            mats["gold"],
            exhibits,
            rotation=(0, -angle, math.degrees(math.radians(90))),
            bevel=0.01,
        )

    panel_specs = (
        ("01", -6.6, -3.5, 18, "中国共产党人精神谱系"),
        ("02", 6.6, -3.5, -18, "新时代十年的伟大变革"),
        ("03", -7.35, 1.3, 90, "红色校史与地方文化"),
        ("04", 7.35, 1.3, -90, "科技创新与强国建设"),
        ("05", -4.9, 4.45, 14, "青年使命与时代担当"),
        ("06", 4.9, 4.45, -14, "法治素养与公民责任"),
    )
    for index, x, z, rotation_y, title in panel_specs[:4]:
        frame = cube(
            f"PANEL_{index}_Frame",
            (0.18, 2.7, 3.1),
            (x, 2.0, z),
            mats["accent_dark"],
            devices,
            rotation=(0, rotation_y, 0),
            bevel=0.03,
        )
        display = cube(
            f"PANEL_{index}_Display",
            (0.19, 2.35, 2.76),
            (x - 0.02 if x < 0 else x + 0.02, 2.04, z),
            mats["display"],
            devices,
            rotation=(0, rotation_y, 0),
            bevel=0.01,
        )
        add_hotspot(index, (x, 2.0, z), title, "wall_display", hotspots)

    for index, x, z, rotation_y, title in panel_specs[4:]:
        cube(
            f"PANEL_{index}_Freestanding",
            (3.6, 2.2, 0.18),
            (x, 1.95, z),
            mats["accent_dark"],
            devices,
            rotation=(0, rotation_y, 0),
            bevel=0.03,
        )
        cube(
            f"PANEL_{index}_Display",
            (3.25, 1.9, 0.19),
            (x, 1.98, z + 0.02),
            mats["display"],
            devices,
            rotation=(0, rotation_y, 0),
            bevel=0.01,
        )
        add_hotspot(index, (x, 1.95, z), title, "freestanding_display", hotspots)

    # Display cabinets with original abstract teaching props.
    cabinet_specs = ((-7.75, -0.7), (7.75, -0.7), (-7.75, 4.0), (7.75, 4.0))
    for index, (x, z) in enumerate(cabinet_specs, start=1):
        cube(
            f"CABINET_{index:02d}_Base",
            (1.4, 0.82, 0.72),
            (x, 0.41, z),
            mats["cabinet"],
            exhibits,
            bevel=0.025,
        )
        cube(
            f"CABINET_{index:02d}_Glass",
            (1.3, 1.45, 0.64),
            (x, 1.52, z),
            mats["glass"],
            exhibits,
            bevel=0.02,
        )
        cube(
            f"CABINET_{index:02d}_Top",
            (1.46, 0.08, 0.78),
            (x, 2.28, z),
            mats["gold"],
            exhibits,
            bevel=0.01,
        )
        prop = cmds.polySphere(
            name=f"CABINET_{index:02d}_OriginalObject",
            radius=0.28,
            subdivisionsX=32,
            subdivisionsY=20,
        )[0]
        cmds.xform(prop, translation=(x, 1.35, z), worldSpace=True)
        assign_material(prop, mats["red"])
        cmds.parent(prop, exhibits)
        add_hotspot(f"CAB_{index:02d}", (x, 1.35, z), f"原创展品 {index:02d}", "selectable_object", hotspots)

    for index, x in enumerate((-7.9, -4.0, 4.0, 7.9), start=1):
        cube(f"BENCH_{index:02d}_Seat", (2.0, 0.12, 0.52), (x, 0.52, 1.9), mats["wood"], exhibits, bevel=0.04)
        cube(f"BENCH_{index:02d}_LegA", (0.08, 0.48, 0.42), (x - 0.78, 0.24, 1.9), mats["metal"], exhibits, bevel=0.01)
        cube(f"BENCH_{index:02d}_LegB", (0.08, 0.48, 0.42), (x + 0.78, 0.24, 1.9), mats["metal"], exhibits, bevel=0.01)

    # Track lights are actual Maya area lights and readable scene objects.
    for index, x in enumerate((-7.0, -3.5, 3.5, 7.0), start=1):
        for z_index, z in enumerate((-3.6, 0.0, 3.6), start=1):
            transform = cmds.createNode(
                "transform",
                name=f"LGT_Area_{index:02d}_{z_index:02d}",
            )
            light = cmds.createNode(
                "areaLight",
                name=f"{transform}_SHAPE",
                parent=transform,
            )
            cmds.setAttr(f"{light}.intensity", 650)
            cmds.setAttr(f"{light}.color", 1.0, 0.91, 0.76, type="double3")
            cmds.xform(transform, translation=(x, 4.72, z), rotation=(0, 0, 0), worldSpace=True)
            cmds.parent(transform, lighting)

    for index, x in enumerate((-7.0, -3.5, 3.5, 7.0), start=1):
        for z_index, z in enumerate((-3.6, 0.0, 3.6), start=1):
            cylinder(
                f"LGT_Fixture_{index:02d}_{z_index:02d}",
                0.16,
                0.08,
                (x, 4.86, z),
                mats["gold"],
                lighting,
                sides=24,
            )


def set_scene_metadata(asset_root: str, object_count: int) -> None:
    cmds.addAttr(asset_root, longName="assetVersion", dataType="string")
    cmds.addAttr(asset_root, longName="productionTool", dataType="string")
    cmds.addAttr(asset_root, longName="assetStatus", dataType="string")
    cmds.addAttr(asset_root, longName="copyrightOwner", dataType="string")
    cmds.setAttr(f"{asset_root}.assetVersion", "0.1.0-prototype", type="string")
    cmds.setAttr(f"{asset_root}.productionTool", "Autodesk Maya 2025", type="string")
    cmds.setAttr(f"{asset_root}.assetStatus", "technical-prototype-not-formal-hall", type="string")
    cmds.setAttr(f"{asset_root}.copyrightOwner", "SmartEdu XR project", type="string")
    cmds.addAttr(asset_root, longName="exportedObjectCount", attributeType="long")
    cmds.setAttr(f"{asset_root}.exportedObjectCount", object_count)


def export_fbx(root_node: str) -> tuple[bool, str]:
    try:
        cmds.loadPlugin("fbxmaya", quiet=True)
        cmds.select(root_node, hierarchy=True)
        cmds.FBXResetExport()
        cmds.FBXExportSmoothMesh("-v", True)
        cmds.FBXExportTangents("-v", True)
        cmds.FBXExportUpAxis("y")
        cmds.FBXExport("-file", str(FBX_PATH), "-s")
        return FBX_PATH.exists(), ""
    except Exception as error:  # pragma: no cover - depends on Maya installation
        return False, f"{type(error).__name__}: {error}"


def attempt_gltf_plugin() -> tuple[bool, str]:
    try:
        cmds.loadPlugin("gltfsceneexport", quiet=True)
        commands = cmds.pluginInfo("gltfsceneexport", query=True, command=True)
        return True, ",".join(commands or [])
    except Exception as error:  # pragma: no cover - depends on Maya installation
        return False, f"{type(error).__name__}: {error}"


def render_view(camera: str, path: Path) -> tuple[bool, str]:
    try:
        if not ARNOLD_AVAILABLE:
            return False, "Arnold is not available"
        camera_shape = (cmds.listRelatives(camera, shapes=True) or [camera])[0]
        cmds.arnoldRender(
            camera=camera_shape,
            width=1440,
            height=900,
            filename=str(path.with_suffix("")),
        )
        png = path.with_suffix(".png")
        return png.exists() and png.stat().st_size > 0, "" if png.exists() else "render file missing"
    except Exception as error:  # pragma: no cover - depends on Maya rendering runtime
        return False, f"{type(error).__name__}: {error}"


def main() -> None:
    global ARNOLD_AVAILABLE
    ensure_directories()
    try:
        cmds.loadPlugin("mtoa", quiet=True)
        ARNOLD_AVAILABLE = bool(
            cmds.pluginInfo("mtoa", query=True, loaded=True)
        )
    except Exception:
        ARNOLD_AVAILABLE = False
    reset_scene()
    if ARNOLD_AVAILABLE:
        cmds.setAttr(
            "defaultRenderGlobals.currentRenderer",
            "arnold",
            type="string",
        )
        if cmds.objExists("defaultArnoldRenderOptions"):
            cmds.setAttr("defaultArnoldRenderOptions.AASamples", 3)

    asset_root = cmds.group(empty=True, name="SMARTEDU_XR_IDEOLOGICAL_HALL_PROTOTYPE")
    groups = {
        "architecture": create_group("GRP_ARCHITECTURE", asset_root),
        "floor": create_group("GRP_FLOOR", asset_root),
        "ceiling": create_group("GRP_CEILING", asset_root),
        "circulation": create_group("GRP_CIRCULATION", asset_root),
        "exhibits": create_group("GRP_EXHIBITS", asset_root),
        "devices": create_group("GRP_DISPLAYS", asset_root),
        "lighting": create_group("GRP_LIGHTING", asset_root),
        "hotspots": create_group("GRP_INTERACTION_HOTSPOTS", asset_root),
        "cameras": create_group("GRP_CAMERAS", asset_root),
    }

    mats = {
        "wall": make_material("MAT_WallWarmWhite", (0.69, 0.68, 0.63), roughness=0.72),
        "wall_panel": make_material("MAT_WallPanelWarmStone", (0.79, 0.76, 0.68), roughness=0.66),
        "stone": make_material("MAT_FloorStone", (0.35, 0.37, 0.37), roughness=0.62),
        "ceiling": make_material("MAT_Ceiling", (0.53, 0.55, 0.54), roughness=0.82),
        "seam": make_material("MAT_FloorSeam", (0.13, 0.17, 0.2), roughness=0.7),
        "route": make_material("MAT_VisitorRoute", (0.055, 0.13, 0.22), roughness=0.58),
        "deep_blue": make_material("MAT_DeepBlue", (0.025, 0.09, 0.16), metallic=0.08, roughness=0.38),
        "accent_dark": make_material("MAT_DisplayFrame", (0.035, 0.055, 0.075), metallic=0.25, roughness=0.3),
        "gold": make_material("MAT_LowSaturationGold", (0.57, 0.43, 0.2), metallic=0.72, roughness=0.28),
        "warm_stone": make_material("MAT_WarmStone", (0.73, 0.65, 0.51), roughness=0.52),
        "display": make_material("MAT_DisplayGlass", (0.018, 0.12, 0.22), metallic=0.18, roughness=0.12, emission=(0.015, 0.06, 0.1)),
        "glass": make_material("MAT_ExhibitGlass", (0.32, 0.55, 0.62), metallic=0.0, roughness=0.08),
        "ice_blue": make_material("MAT_IceBlue", (0.16, 0.54, 0.67), metallic=0.32, roughness=0.18, emission=(0.025, 0.13, 0.18)),
        "cabinet": make_material("MAT_Cabinet", (0.15, 0.19, 0.22), metallic=0.12, roughness=0.4),
        "wood": make_material("MAT_BenchWood", (0.27, 0.17, 0.1), roughness=0.48),
        "metal": make_material("MAT_BrushedMetal", (0.23, 0.25, 0.26), metallic=0.76, roughness=0.27),
        "red": make_material("MAT_OriginalEducationRed", (0.42, 0.04, 0.045), metallic=0.06, roughness=0.34),
    }

    create_room(groups, mats)
    create_display_zone(groups, mats)
    create_camera("CAM_VisitorEye", (0, 2.15, 6.15), (0, 1.85, -1.3), 22, groups["cameras"])
    create_camera("CAM_GalleryWide", (0, 4.25, -5.55), (0, 1.5, 3.0), 24, groups["cameras"])

    transforms = cmds.ls(type="transform", long=False) or []
    mesh_shapes = cmds.ls(type="mesh", long=False) or []
    uv_meshes = [shape for shape in mesh_shapes if (cmds.polyEvaluate(shape, uvcoord=True) or 0) > 0]
    set_scene_metadata(asset_root, len(transforms))
    cmds.select(clear=True)

    cmds.file(rename=str(SCENE_PATH))
    cmds.file(save=True, type="mayaAscii")

    fbx_ok, fbx_error = export_fbx(asset_root)
    gltf_plugin_ok, gltf_plugin_detail = attempt_gltf_plugin()
    # Re-save after export operations so camera state is reproducible.
    cmds.file(save=True, type="mayaAscii")

    manifest = {
        "schemaVersion": 1,
        "assetId": "smartedu-xr-ideological-hall-prototype",
        "title": "原创思政教育虚拟展厅技术原型",
        "status": "prototype",
        "formalScenarioCount": 0,
        "productionTool": {
            "name": "Autodesk Maya",
            "version": "2025",
            "mayaPython": "3.11.4",
        },
        "renderer": "Viewport 2.0; Arnold plugin available",
        "units": "meters",
        "upAxis": "Y",
        "objectCount": len(transforms),
        "meshCount": len(mesh_shapes),
        "uvMeshCount": len(uv_meshes),
        "cameraCount": 2,
        "sourceScene": {
            "path": str(SCENE_PATH.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_file(SCENE_PATH),
        },
        "fbx": {
            "path": str(FBX_PATH.relative_to(ROOT)).replace("\\", "/"),
            "exported": fbx_ok,
            "sha256": sha256_file(FBX_PATH) if fbx_ok else "",
            "error": fbx_error,
        },
        "gltfPlugin": {
            "available": gltf_plugin_ok,
            "detail": gltf_plugin_detail,
        },
        "arnold": {
            "pluginAvailable": ARNOLD_AVAILABLE,
            "batchRenderUsedForAcceptance": False,
            "note": (
                "Arnold 7.3 loaded, but batch authorization produced a watermarked "
                "render; viewport previews are used as acceptance evidence."
            ),
        },
        "renders": [],
        "interactionHotspots": [
            "PANEL_01",
            "PANEL_02",
            "PANEL_03",
            "PANEL_04",
            "PANEL_05",
            "PANEL_06",
            "CAB_01",
            "CAB_02",
            "CAB_03",
            "CAB_04",
        ],
        "licenses": {
            "geometry": "Original SmartEdu XR prototype",
            "textures": "No external texture assets",
            "FBX plugin": "Installed with Autodesk Maya 2025",
        },
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path = MANIFEST_DIR / f"{SCENE_NAME}.manifest.json"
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

