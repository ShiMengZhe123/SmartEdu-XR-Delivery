"""Build the remaining SmartEdu teaching-scene candidates in Maya 2025.

This is a reusable production pipeline, not a collection of title/colour swaps:
each scene profile selects a different room system, central object, circulation
and exhibit programme.  The output remains a candidate until art and owner
acceptance are recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

import maya.api.OpenMaya as om
import maya.cmds as c
import maya.mel as mel


PROFILES = {
    "SE-SCENE-002": {
        "title": "革命历史纪念馆",
        "slug": "revolution-history",
        "shape": "memorial",
        "size": (26, 5.8, 34),
        "stone": "stone",
        "accent": "red",
        "sign": "sign_history",
        "central": "纪念碑",
        "zones": ["序厅", "历史进程", "革命文物", "英烈纪念", "学习研讨"],
    },
    "SE-SCENE-003": {
        "title": "中国精神谱系馆",
        "slug": "spirit-genealogy",
        "shape": "spirit",
        "size": (28, 6.2, 30),
        "stone": "stone",
        "accent": "red",
        "sign": "sign_special",
        "central": "精神谱系环廊",
        "zones": ["序厅", "精神之源", "精神谱系", "时代新篇", "互动研讨"],
    },
    "SE-SCENE-004": {
        "title": "改革开放成就馆",
        "slug": "reform-achievements",
        "shape": "atrium",
        "size": (30, 6.0, 30),
        "stone": "stone",
        "accent": "brass",
        "sign": "sign_achievement",
        "central": "城市发展阶梯",
        "zones": ["序厅", "改革起点", "开放窗口", "发展成就", "未来展望"],
    },
    "SE-SCENE-005": {
        "title": "科技创新实践馆",
        "slug": "science-innovation",
        "shape": "lab",
        "size": (30, 5.4, 28),
        "stone": "stone",
        "accent": "light",
        "sign": "sign_digital",
        "central": "实验中枢",
        "zones": ["序厅", "基础科学", "数字实验", "创新成果", "实践课堂"],
    },
    "SE-SCENE-006": {
        "title": "中华文化传承馆",
        "slug": "culture-inheritance",
        "shape": "courtyard",
        "size": (30, 5.2, 30),
        "stone": "stone",
        "accent": "wood",
        "sign": "sign_entry",
        "central": "卷轴庭院",
        "zones": ["序厅", "典籍长廊", "礼乐文明", "非遗工坊", "交流讲堂"],
    },
    "SE-SCENE-007": {
        "title": "法治教育展馆",
        "slug": "rule-of-law",
        "shape": "court",
        "size": (28, 6.0, 30),
        "stone": "stone",
        "accent": "brass",
        "sign": "sign_special",
        "central": "公正天平",
        "zones": ["序厅", "宪法基石", "法治进程", "案例研习", "模拟法庭"],
    },
    "SE-SCENE-008": {
        "title": "沉浸式思政课堂",
        "slug": "immersive-classroom",
        "shape": "classroom",
        "size": (28, 5.0, 24),
        "stone": "stone",
        "accent": "red",
        "sign": "sign_special",
        "central": "沉浸式讲台",
        "zones": ["导入区", "主题讲授", "分组研讨", "成果展示", "学习回顾"],
    },
    "SE-SCENE-009": {
        "title": "乡村振兴实践馆",
        "slug": "rural-revitalization",
        "shape": "village",
        "size": (32, 5.0, 24),
        "stone": "stone",
        "accent": "wood",
        "sign": "sign_achievement",
        "central": "乡村实践沙盘",
        "zones": ["序厅", "产业振兴", "人才振兴", "文化生态", "实践成果"],
    },
    "SE-SCENE-010": {
        "title": "地方历史文化馆",
        "slug": "local-history",
        "shape": "street",
        "size": (30, 5.0, 30),
        "stone": "stone",
        "accent": "wood",
        "sign": "sign_history",
        "central": "地方记忆街巷",
        "zones": ["序厅", "古城记忆", "地方人物", "非遗民俗", "当代叙事"],
    },
}


parser = argparse.ArgumentParser()
parser.add_argument("--scene", required=True, choices=sorted(PROFILES))
parser.add_argument("--output", required=True)
parser.add_argument("--texture-source", required=True)
parser.add_argument("--converter", required=True)
parser.add_argument("--refined", action="store_true")
args = parser.parse_args()

profile = PROFILES[args.scene]
out = Path(args.output).resolve()
texture_source = Path(args.texture_source).resolve()
if out.exists() and any(out.iterdir()):
    raise SystemExit(f"Refusing to overwrite non-empty output: {out}")
for folder in ("model-source", "fbx", "glb", "reports", "viewport-previews"):
    (out / folder).mkdir(parents=True, exist_ok=True)
shutil.copytree(texture_source, out / "textures")

c.file(new=True, force=True)
c.currentUnit(linear="m", angle="degree")
c.upAxis(axis="y")
c.setAttr("defaultResolution.width", 1920)
c.setAttr("defaultResolution.height", 1080)
c.loadPlugin("fbxmaya", quiet=True)

root = c.group(empty=True, name="SMARTEDU_ROOT")
architecture = c.group(empty=True, name="GRP_ARCHITECTURE", parent=root)
exhibition = c.group(empty=True, name="GRP_EXHIBITION", parent=root)
furniture = c.group(empty=True, name="GRP_FURNITURE", parent=root)
metadata = c.group(empty=True, name="GRP_METADATA", parent=root)
lights = c.group(empty=True, name="GRP_LIGHTS", parent=root)
cameras = c.group(empty=True, name="GRP_CAMERAS", parent=root)

materials = {}
hotspots = []
colliders = []
exports_nodes = []


def group(name, parent=root):
    return c.group(empty=True, name=name.replace("-", "_"), parent=parent)


def make_material(key, color, spec=0.12, gloss=20, texture=None, emission=None, transparency=0):
    node = c.shadingNode("phong", asShader=True, name=f"MAT_{key}_{args.scene[-3:]}")
    c.setAttr(node + ".color", *color, type="double3")
    c.setAttr(node + ".specularColor", spec, spec, spec, type="double3")
    c.setAttr(node + ".cosinePower", gloss)
    if emission:
        c.setAttr(node + ".incandescence", *emission, type="double3")
    if transparency:
        c.setAttr(node + ".transparency", *[transparency] * 3, type="double3")
    if texture:
        texture_node = c.shadingNode("file", asTexture=True, name=f"TEX_{key}_{args.scene[-3:]}")
        place = c.shadingNode("place2dTexture", asUtility=True, name=f"UV_{key}_{args.scene[-3:]}")
        c.setAttr(texture_node + ".fileTextureName", str(out / "textures" / texture), type="string")
        c.connectAttr(place + ".outUV", texture_node + ".uvCoord", force=True)
        c.connectAttr(place + ".outUvFilterSize", texture_node + ".uvFilterSize", force=True)
        c.connectAttr(texture_node + ".outColor", node + ".color", force=True)
    sg = c.sets(renderable=True, noSurfaceShader=True, empty=True, name=node + "SG")
    c.connectAttr(node + ".outColor", sg + ".surfaceShader", force=True)
    materials[key] = sg


make_material("stone", (0.5, 0.5, 0.5), 0.12, 18, "limestone.png")
make_material("floor", (0.5, 0.5, 0.5), 0.2, 32, "floor.png")
make_material("wood", (0.5, 0.5, 0.5), 0.12, 24, "walnut.png")
make_material("red", (0.5, 0.5, 0.5), 0.1, 16, "burgundy.png")
make_material("brass", (0.5, 0.5, 0.5), 0.5, 65, "brass.png")
make_material("paper", (0.84, 0.79, 0.69), 0.03, 10)
make_material("ink", (0.12, 0.1, 0.08), 0.08, 10)
make_material("black", (0.035, 0.045, 0.05), 0.22, 35)
make_material("glass", (0.68, 0.82, 0.88), 0.6, 90, transparency=0.86)
make_material("ceiling", (0.78, 0.75, 0.68), 0.03, 12, emission=(0.05, 0.045, 0.035))
make_material("light", (0.96, 0.86, 0.62), 0.08, 12, emission=(0.6, 0.44, 0.2))
make_material("screen", (0.06, 0.15, 0.2), 0.5, 70, emission=(0.04, 0.18, 0.25))
for sign_name in ("entry", "history", "achievement", "special", "digital"):
    make_material(
        "sign_" + sign_name,
        (0.82, 0.78, 0.67),
        0.04,
        12,
        "sign_" + sign_name + ".png",
    )


def assign(node, key):
    shapes = c.listRelatives(node, shapes=True, fullPath=True) or []
    if shapes:
        c.sets(shapes, edit=True, forceElement=materials[key])


def cube(name, size, pos, material, parent, bevel=0, rotation=0):
    node = c.polyCube(
        name=name.replace("-", "_"),
        width=size[0],
        height=size[1],
        depth=size[2],
        constructionHistory=False,
    )[0]
    if bevel:
        c.polyBevel3(node + ".e[*]", offset=bevel, segments=2, autoFit=True, constructionHistory=False)
    c.xform(node, translation=pos, rotation=(0, rotation, 0), worldSpace=True)
    assign(node, material)
    node = c.parent(node, parent)[0]
    return c.ls(node, long=True)[0]


def cylinder(name, radius, height, pos, material, parent, rotation=0):
    node = c.polyCylinder(
        name=name.replace("-", "_"),
        radius=radius,
        height=height,
        subdivisionsX=24,
        constructionHistory=False,
    )[0]
    c.xform(node, translation=pos, rotation=(0, rotation, 0), worldSpace=True)
    assign(node, material)
    node = c.parent(node, parent)[0]
    return c.ls(node, long=True)[0]


def panel(name, width, height, pos, material, parent, rotation=0, vertical=False):
    node = c.polyPlane(
        name=name.replace("-", "_"),
        width=width,
        height=height,
        axis=(0, 1, 0) if not vertical else (1, 0, 0),
        constructionHistory=False,
    )[0]
    c.xform(node, translation=pos, rotation=(0, rotation, 0), worldSpace=True)
    assign(node, material)
    node = c.parent(node, parent)[0]
    return c.ls(node, long=True)[0]


def collision(name, size, pos, rotation=0):
    colliders.append({"name": "COL_" + name, "size": list(size), "position": list(pos), "rotation": rotation})
    marker = c.spaceLocator(name="COL_" + name)[0]
    c.xform(marker, worldSpace=True, translation=pos, rotation=(0, rotation, 0))
    c.parent(marker, metadata)
    c.setAttr(marker + ".visibility", False)


def hotspot(name, label, pos, content):
    marker = c.spaceLocator(name="HOTSPOT_" + name.replace("-", "_"))[0]
    c.xform(marker, worldSpace=True, translation=pos)
    c.parent(marker, metadata)
    for key, value in (("hotspotId", name), ("displayTitle", label)):
        c.addAttr(marker, longName=key, dataType="string")
        c.setAttr(marker + "." + key, value, type="string")
    hotspots.append(
        {
            "id": name,
            "label": label,
            "position": list(pos),
            "content": content,
            "target_url": "",
        }
    )


def remember(key, node, origin, kind="asset"):
    exports_nodes.append({"key": key, "node": node, "origin": list(origin), "kind": kind})


def room_shell(width, depth, height, shape):
    floor_group = group("GRP_FLOOR", architecture)
    for i in range(max(4, int(width // 2))):
        for j in range(max(4, int(depth // 2))):
            cube(
                f"FLOOR_TILE_{i:02d}_{j:02d}",
                (1.96, 0.12, 1.96),
                (-width / 2 + 1 + i * 2, -0.06, -depth / 2 + 1 + j * 2),
                "floor",
                floor_group,
            )
    walls = group("GRP_WALLS", architecture)
    half_w = width / 2
    half_d = depth / 2
    wall_specs = []
    if shape in {"memorial", "lab", "classroom", "village", "street"}:
        wall_specs = [
            ("West", (-half_w + 0.15, 0), (0.3, height, depth), 0),
            ("East", (half_w - 0.15, 0), (0.3, height, depth), 0),
            ("North", (0, -half_d + 0.15), (width, height, 0.3), 0),
            ("South", (0, half_d - 0.15), (width, height, 0.3), 0),
        ]
    elif shape in {"atrium", "courtyard", "court"}:
        wall_specs = [
            ("West", (-half_w + 0.2, 0), (0.4, height, depth), 0),
            ("East", (half_w - 0.2, 0), (0.4, height, depth), 0),
            ("North", (0, -half_d + 0.2), (width, height, 0.4), 0),
            ("SouthLeft", (-width * 0.3, half_d - 0.2), (width * 0.4, height, 0.4), 0),
            ("SouthRight", (width * 0.3, half_d - 0.2), (width * 0.4, height, 0.4), 0),
        ]
    else:
        radius = min(width, depth) * 0.46
        for index in range(8):
            angle = math.radians(index * 45)
            x = math.sin(angle) * radius
            z = math.cos(angle) * radius
            wall_specs.append((f"Oct{index}", (x, z), (radius * 0.72, height, 0.28), math.degrees(angle)))
    for name, (x, z), size, rotation in wall_specs:
        cube("WALL_" + name, size, (x, height / 2, z), "stone", walls, rotation=rotation)
        collision("WALL_" + name, size, (x, height / 2, z), rotation)
    ceiling_group = group("GRP_CEILING", architecture)
    cube("CEILING", (width, 0.16, depth), (0, height - 0.08, 0), "ceiling", ceiling_group)
    collision("CEILING", (width, 0.16, depth), (0, height - 0.08, 0))
    return floor_group, walls


room_width, room_height, room_depth = profile["size"]



def zone_panel(name, x, z, rotation, sign, caption):
    zone = group("GRP_ZONE_" + name.upper(), exhibition)
    cube(f"{name}_Backing", (3.2, 2.8, 0.12), (x, 1.75, z), "wood", zone, 0.02, rotation)
    cube(f"{name}_Inset", (3.05, 2.62, 0.04), (x, 1.75, z), "stone", zone, 0.01, rotation)
    panel(f"{name}_Sign", 2.8, 1.2, (x, 2.25, z + 0.09), sign, zone, rotation)
    for index in range(5):
        cube(
            f"{name}_Card{index}",
            (0.46, 0.42, 0.035),
            (x - 1.02 + index * 0.5, 1.08, z + 0.1),
            "paper",
            zone,
            0.005,
            rotation,
        )
    cube(f"{name}_Header", (3.2, 0.06, 0.15), (x, 3.18, z + 0.08), "light", zone, 0.01, rotation)
    return zone


def cabinet(name, x, z, rotation=0):
    unit = group("GRP_" + name.upper(), furniture)
    cube(name + "_Body", (1.8, 0.85, 0.72), (x, 0.46, z), "wood", unit, 0.02, rotation)
    cube(name + "_Top", (1.86, 0.06, 0.78), (x, 0.92, z), "brass", unit, 0.01, rotation)
    cube(name + "_Glass", (1.7, 0.38, 0.035), (x, 1.2, z + 0.38), "glass", unit, 0.005, rotation)
    for index in range(3):
        cube(
            name + f"_Document{index}",
            (0.34, 0.025, 0.42),
            (x - 0.55 + index * 0.55, 1.0, z),
            "paper",
            unit,
            0.004,
            rotation,
        )
    collision(name, (1.86, 1.25, 0.8), (x, 0.63, z), rotation)
    remember(name, unit, (x, 0, z))
    return unit


def bench(name, x, z, rotation=0):
    unit = group("GRP_" + name.upper(), furniture)
    for side in (-1, 1):
        cube(name + "_Leg" + str(side), (0.12, 0.38, 0.45), (x + side * 0.68, 0.19, z), "black", unit, 0.01, rotation)
    cube(name + "_Seat", (1.75, 0.12, 0.55), (x, 0.44, z), "wood", unit, 0.03, rotation)
    cube(name + "_Pad", (1.65, 0.05, 0.48), (x, 0.52, z), profile["accent"], unit, 0.02, rotation)
    collision(name, (1.75, 0.56, 0.55), (x, 0.28, z), rotation)
    remember(name, unit, (x, 0, z))
    return unit


def add_zones():
    positions = [
        (-profile["size"][0] / 2 + 0.55, -5, 90),
        (-profile["size"][0] / 2 + 0.55, 4, 90),
        (profile["size"][0] / 2 - 0.55, -5, -90),
        (profile["size"][0] / 2 - 0.55, 4, -90),
    ]
    for index, (x, z, rotation) in enumerate(positions):
        zone_panel(f"ZONE_{index + 1}", x, z, rotation, profile["sign"], profile["zones"][index + 1])
    cabinet("CABINET_A", -profile["size"][0] / 2 + 2.5, -9, 90)
    cabinet("CABINET_B", profile["size"][0] / 2 - 2.5, 8, -90)
    bench("BENCH_A", -4, -9)
    bench("BENCH_B", 4, 8)


def central_feature(shape):
    central = group("GRP_CENTRAL_FEATURE", exhibition)
    if shape == "memorial":
        cube("MEMORIAL_PLINTH", (4.2, 0.35, 4.2), (0, 0.18, 1), "stone", central, 0.08)
        cube("MEMORIAL_OBELISK", (1.1, 4.3, 1.1), (0, 2.3, 1), "red", central, 0.04)
        cube("MEMORIAL_CAP", (1.35, 0.18, 1.35), (0, 4.55, 1), "brass", central, 0.02)
        for index in range(4):
            angle = math.radians(index * 90)
            x, z = math.sin(angle) * 3.0, 1 + math.cos(angle) * 3.0
            cube(f"MEMORIAL_MARKER_{index}", (0.18, 1.45, 0.18), (x, 0.73, z), "brass", central)
        collision("CENTRAL_MEMORIAL", (4.2, 0.5, 4.2), (0, 0.25, 1))
        hotspot("central-memorial", "纪念碑 · 主题学习", (0, 2.2, 3.3), "围绕革命历史主题组织学习讨论。")
    elif shape == "spirit":
        cylinder("SPIRIT_CORE", 0.9, 4.7, (0, 2.45, 1), "red", central)
        for index in range(6):
            angle = math.radians(index * 60)
            x, z = math.sin(angle) * 4.0, 1 + math.cos(angle) * 4.0
            cube(f"SPIRIT_PYLON_{index}", (0.55, 4.5, 0.55), (x, 2.25, z), "stone", central, 0.04)
            cube(f"SPIRIT_LIGHT_{index}", (0.12, 3.9, 0.12), (x, 2.25, z + 0.3), "light", central)
        collision("CENTRAL_SPIRIT", (5.5, 0.5, 5.5), (0, 0.25, 1))
        hotspot("spirit-ring", "精神谱系环廊", (0, 2.0, 5.4), "选择精神谱系主题进入分段学习。")
    elif shape == "atrium":
        for index in range(5):
            w = 7 - index * 1.1
            cube(f"REFORM_STEP_{index}", (w, 0.42, w), (0, 0.21 + index * 0.42, 1), "stone", central, 0.05)
        for index in range(4):
            x = -3.2 + index * 2.1
            cube(f"REFORM_TREE_{index}", (0.16, 2.1 + index * 0.35, 0.16), (x, 2.25, 1), "brass", central)
            cylinder(f"REFORM_CROWN_{index}", 0.52, 0.16, (x, 3.35 + index * 0.35, 1), "light", central)
        collision("CENTRAL_ATRIUM", (6.8, 2.2, 6.8), (0, 1.1, 1))
        hotspot("atrium-steps", "发展阶梯", (0, 2.0, 5.0), "观察改革开放阶段成果，进入对应展区。")
    elif shape == "lab":
        cube("LAB_HUB", (6.2, 0.24, 4.2), (0, 0.12, 1), "black", central, 0.06)
        for index in range(4):
            angle = math.radians(index * 90 + 45)
            x, z = math.sin(angle) * 2.4, 1 + math.cos(angle) * 2.4
            cylinder(f"LAB_ROTOR_{index}", 0.8, 2.8, (x, 1.4, z), "brass", central)
        for index in range(3):
            cube(f"LAB_SCREEN_{index}", (1.0, 0.52, 0.04), (0, 1.2, 3.1), "screen", central)
        collision("CENTRAL_LAB", (6.2, 0.3, 4.2), (0, 0.15, 1))
        hotspot("lab-hub", "实验中枢", (0, 1.8, 4.4), "进入实验任务并记录操作过程。")
    elif shape == "courtyard":
        cube("COURTYARD_BASE", (8.2, 0.12, 8.2), (0, 0.06, 1), "wood", central, 0.04)
        for index in range(4):
            angle = math.radians(index * 90)
            x, z = math.sin(angle) * 3.5, 1 + math.cos(angle) * 3.5
            cube(f"COURTYARD_COLUMN_{index}", (0.35, 3.8, 0.35), (x, 1.9, z), "wood", central, 0.03)
        panel("CALLIGRAPHY_SCROLL", 4.6, 2.2, (0, 2.25, 3.7), profile["sign"], central)
        collision("CENTRAL_COURTYARD", (8.2, 0.2, 8.2), (0, 0.1, 1))
        hotspot("culture-scroll", "卷轴庭院", (0, 1.7, 5.6), "阅读典籍、礼乐与非遗文化内容。")
    elif shape == "court":
        cube("COURT_DESK", (6.5, 0.55, 2.1), (0, 0.28, 2), "wood", central, 0.06)
        for index in range(4):
            angle = math.radians(index * 90 + 45)
            x, z = math.sin(angle) * 3.4, 1 + math.cos(angle) * 3.4
            cylinder(f"COURT_COLUMN_{index}", 0.28, 4.5, (x, 2.25, z), "stone", central)
        cube("COURT_SCALES", (1.6, 0.12, 0.12), (0, 2.0, 1.4), "brass", central)
        collision("CENTRAL_COURT", (6.5, 0.6, 2.1), (0, 0.3, 2))
        hotspot("court-bench", "模拟法庭", (0, 1.4, 4.5), "进入案例研习与模拟法庭学习。")
    elif shape == "classroom":
        for row in range(4):
            for col in range(3):
                x = -4.6 + col * 4.6
                z = -2.8 + row * 2.3
                cube(f"CLASS_DESK_{row}_{col}", (2.4, 0.1, 0.72), (x, 0.76, z), "wood", central, 0.03)
                cube(f"CLASS_SEAT_{row}_{col}", (0.9, 0.08, 0.55), (x, 0.5, z + 1.0), profile["accent"], central, 0.02)
        panel("CLASS_SCREEN", 8.4, 3.1, (0, 2.5, -6.4), "screen", central)
        cube("CLASS_LECTERN", (2.8, 1.15, 1.0), (0, 0.58, -4.8), "wood", central, 0.05)
        collision("CENTRAL_CLASSROOM", (12.5, 0.9, 8.5), (0, 0.45, 1))
        hotspot("class-screen", "沉浸式讲台", (0, 2.1, -4.7), "选择课程主题进入沉浸式课堂。")
    elif shape == "village":
        cube("RURAL_FIELD", (10.0, 0.18, 6.5), (0, 0.09, 1), "wood", central, 0.03)
        for index in range(5):
            x = -4 + index * 2
            cube(f"RURAL_PATH_{index}", (0.8, 0.05, 5.2), (x, 0.24, 1), "stone", central)
            cylinder(f"RURAL_TREE_{index}", 0.18, 1.2, (x + 0.5, 0.8, -1.4), "wood", central)
        cube("RURAL_PAVILION", (4.2, 0.2, 3.0), (0, 2.2, 1), "red", central, 0.05)
        collision("CENTRAL_RURAL", (10, 0.3, 6.5), (0, 0.15, 1))
        hotspot("rural-field", "乡村实践沙盘", (0, 1.8, 5.1), "进入产业、人才、文化与生态实践任务。")
    else:
        cube("STREET_STONE", (10.5, 0.12, 5.2), (0, 0.06, 1), "stone", central, 0.02)
        for index in range(4):
            x = -4 + index * 2.7
            cube(f"STREET_HOUSE_{index}", (2.1, 2.8, 2.5), (x, 1.4, -0.7), "wood", central, 0.03)
            cube(f"STREET_ROOF_{index}", (2.5, 0.18, 2.9), (x, 2.88, -0.7), "red", central, 0.01)
        panel("LOCAL_MEMORY", 7.4, 2.4, (0, 1.7, 4.2), profile["sign"], central)
        collision("CENTRAL_STREET", (10.5, 0.2, 5.2), (0, 0.1, 1))
        hotspot("local-street", "地方记忆街巷", (0, 1.7, 5.6), "进入地方历史人物、非遗与当代表达展区。")
    remember("central-feature", central, (0, 0, 1), "zone")
    return central


def aim(node, target):
    position = om.MVector(c.xform(node, query=True, worldSpace=True, translation=True))
    forward = om.MVector(target) - position
    forward.normalize()
    right = forward ^ om.MVector(0, 1, 0)
    if right.length() < 1e-6:
        right = om.MVector(1, 0, 0)
    right.normalize()
    up = right ^ forward
    up.normalize()
    matrix = om.MMatrix(
        [
            [right.x, right.y, right.z, 0],
            [up.x, up.y, up.z, 0],
            [-forward.x, -forward.y, -forward.z, 0],
            [0, 0, 0, 1],
        ]
    )
    rotation = om.MTransformationMatrix(matrix).rotation(asQuaternion=False)
    c.xform(node, worldSpace=True, rotation=tuple(math.degrees(value) for value in rotation))


height = profile["size"][1]
if args.refined:
    from refine_curriculum_gallery import Gallery

    gallery = Gallery(sys.modules[__name__])
    central, camera_specs = gallery.build()
else:
    floor, walls = room_shell(room_width, room_depth, room_height, profile["shape"])
    add_zones()
    central = central_feature(profile["shape"])
    for index, x in enumerate((-8, -4, 0, 4, 8)):
        shape = c.spotLight(name=f"LGT_{index}", intensity=0.95, coneAngle=100, dropOff=0)
        node = c.listRelatives(shape, parent=True)[0]
        c.xform(node, translation=(x, height - 0.3, 4 if index % 2 else -8), worldSpace=True)
        c.setAttr(shape + ".color", 1, 0.86, 0.69, type="double3")
        c.setAttr(shape + ".penumbraAngle", 12)
        aim(node, (x, 0, 0))
        c.parent(node, lights)

    camera_specs = [
        ("CAM_Entrance", (0, 1.72, profile["size"][2] * 0.35), (0, 2.2, 0), 20),
        ("CAM_InteriorWide", (-profile["size"][0] * 0.24, 1.85, profile["size"][2] * 0.24), (0, 2.0, 0), 22),
        ("CAM_KeyExhibit", (profile["size"][0] * 0.15, 1.8, profile["size"][2] * 0.12), (0, 1.7, 0), 24),
        ("CAM_TopStructure", (0, 48, 0.01), (0, 0, 0), 35),
    ]

camera_records = []
for name, pos, target, focal in camera_specs:
    node, _shape = c.camera(name=name, focalLength=focal)
    node = c.rename(node, name)
    shape = c.listRelatives(node, shapes=True, type="camera")[0]
    shape = c.rename(shape, name + "Shape")
    c.xform(node, translation=pos, worldSpace=True)
    aim(node, target)
    c.setAttr(shape + ".nearClipPlane", 0.03)
    c.setAttr(shape + ".farClipPlane", 180)
    c.parent(node, cameras)
    camera_records.append({"name": node, "position": pos, "target": target, "focal_length": focal})

if not args.refined:
    hotspot("overview", profile["central"], (0, 1.7, 4.8), f"{profile['title']}主题导览。")
    hotspot("zone-one", profile["zones"][1], (-7, 1.4, 0), "进入第一个主题展区。")
    hotspot("zone-two", profile["zones"][2], (7, 1.4, 0), "进入第二个主题展区。")
    hotspot("zone-three", profile["zones"][3], (-7, 1.4, 7), "进入第三个主题展区。")
    hotspot("zone-four", profile["zones"][4], (7, 1.4, 7), "进入第四个主题展区。")

c.select(clear=True)
scene_path = out / "model-source" / f"{args.scene}.ma"
c.file(rename=str(scene_path))
c.file(save=True, type="mayaAscii")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(key, nodes, origin=(0, 0, 0)):
    temp = c.group(empty=True, name="EXPORT_TEMP")
    for node in nodes:
        duplicate = c.duplicate(node, returnRootsOnly=True)[0]
        c.parent(duplicate, temp)
    c.xform(temp, translation=tuple(-value for value in origin), worldSpace=True)
    c.select(temp, replace=True)
    destination = out / "fbx" / f"{args.scene}-{key}.fbx"
    mel.eval("FBXResetExport;")
    mel.eval("FBXExportSmoothingGroups -v true;")
    mel.eval("FBXExportEmbeddedTextures -v true;")
    mel.eval("FBXExportCameras -v false;")
    mel.eval("FBXExportLights -v false;")
    mel.eval("FBXExportInputConnections -v false;")
    mel.eval(f'FBXExport -f "{destination.as_posix()}" -s;')
    c.delete(temp)
    if not destination.exists() or destination.stat().st_size < 100:
        raise RuntimeError(f"Missing export {key}")
    record = {
        "key": key,
        "fbx": str(destination.relative_to(out)),
        "bytes": destination.stat().st_size,
        "sha256": digest(destination),
        "origin": list(origin),
    }
    glb_base = out / "glb" / f"{args.scene}-{key}"
    subprocess.run(
        [
            args.converter,
            "--binary",
            "--pbr-metallic-roughness",
            "--compute-normals",
            "missing",
            "--input",
            str(destination),
            "--output",
            str(glb_base),
        ],
        check=True,
    )
    glb = glb_base.with_suffix(".glb")
    if glb.read_bytes()[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB {key}")
    record["glb"] = str(glb.relative_to(out))
    record["glb_sha256"] = digest(glb)
    record["glb_bytes"] = glb.stat().st_size
    return record


export_records = [
    export("Full", [architecture, exhibition, furniture]),
    export("Architecture", [architecture]),
    export("Exhibition", [exhibition]),
    export("Central", [central]),
]

if not args.refined:
    export_records.insert(3, export("Furniture", [furniture]))
if args.refined:
    for item in exports_nodes:
        export_records.append(export(item["key"], [item["node"]], item["origin"]))

manifest = {
    "scene_id": args.scene,
    "title": profile["title"],
    "version": "V3" if args.refined else "candidate-v1",
    "room_size_m": list(profile["size"]),
    "status": "production-candidate-unreviewed",
    "shape": profile["shape"],
    "units": "m",
    "up_axis": "Y",
    "source": str(scene_path.relative_to(out)),
    "source_sha256": digest(scene_path),
    "exports": export_records,
    "hotspots": hotspots,
    "cameras": camera_records,
    "collision_proxies": colliders,
    "mesh_count": len(c.ls(type="mesh")),
    "license_note": "Original procedural geometry and approved project-local textures; sign/font licenses require final release review.",
}
(out / "reports" / "asset-manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
(out / "reports" / "scene-binding-template.json").write_text(
    json.dumps(
        {
            "schema": 1,
            "asset_key": "Full",
            "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]},
            "hotspots": hotspots,
            "environment": {
                "camera": {key: camera_records[0][key] for key in ("position", "target")},
                "collision_proxies": colliders,
            },
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print(f"{args.scene} candidate generated: {out}")
maya.standalone.uninitialize()
