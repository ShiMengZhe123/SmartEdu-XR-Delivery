"""Create an original, editable SmartEdu digital-human technical character.

The model is intentionally a stylized teaching avatar, not a claim of a
photoreal or production voice actor. It has separate body parts, a joint
rig, smooth skinning, and keyed idle/walk/talk/lip-flap animation ranges.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel


parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
parser.add_argument("--converter", required=True)
args = parser.parse_args()

out = Path(args.output).resolve()
if out.exists() and any(out.iterdir()):
    raise SystemExit(f"Refusing to overwrite non-empty output: {out}")
for folder in ("model-source", "fbx", "glb", "renders", "reports", "textures"):
    (out / folder).mkdir(parents=True, exist_ok=True)

c.file(new=True, force=True)
c.currentUnit(linear="m", angle="degree")
c.upAxis(axis="y")
c.loadPlugin("fbxmaya", quiet=True)
c.setAttr("defaultResolution.width", 1600)
c.setAttr("defaultResolution.height", 900)


def material(name, color, spec=0.1, gloss=20):
    node = c.shadingNode("phong", asShader=True, name=name)
    c.setAttr(node + ".color", *color, type="double3")
    c.setAttr(node + ".specularColor", spec, spec, spec, type="double3")
    c.setAttr(node + ".cosinePower", gloss)
    sg = c.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + "SG")
    c.connectAttr(node + ".outColor", sg + ".surfaceShader", force=True)
    return sg


skin_shader = material("DH_SKIN", (0.72, 0.47, 0.31), 0.22, 35)
cloth_shader = material("DH_CLOTH", (0.06, 0.18, 0.3), 0.08, 14)
accent_shader = material("DH_ACCENT", (0.66, 0.5, 0.24), 0.35, 55)
hair_shader = material("DH_HAIR", (0.035, 0.045, 0.065), 0.08, 18)
eye_shader = material("DH_EYE", (0.02, 0.025, 0.03), 0.6, 70)
shoe_shader = material("DH_SHOE", (0.025, 0.035, 0.045), 0.15, 28)


def assign(node, shader):
    shapes = c.listRelatives(node, shapes=True, fullPath=True) or []
    if shapes:
        c.sets(shapes, edit=True, forceElement=shader)


rig = c.group(empty=True, name="SE_DH_RIG")
mesh_group = c.group(empty=True, name="SE_DH_MESH")


def joint(name, position, parent=None):
    if parent:
        c.select(parent, replace=True)
    node = c.joint(name=name, position=position)
    return node


root = joint("DH_root", (0, 0, 0))
pelvis = joint("DH_pelvis", (0, 0.88, 0), root)
spine = joint("DH_spine", (0, 1.14, 0), pelvis)
chest = joint("DH_chest", (0, 1.47, 0), spine)
neck = joint("DH_neck", (0, 1.64, 0), chest)
head = joint("DH_head", (0, 1.82, 0), neck)
jaw = joint("DH_jaw", (0, 1.74, 0.13), head)
shoulder_l = joint("DH_shoulder_L", (-0.32, 1.52, 0), chest)
elbow_l = joint("DH_elbow_L", (-0.56, 1.28, 0), shoulder_l)
wrist_l = joint("DH_wrist_L", (-0.72, 1.03, 0), elbow_l)
shoulder_r = joint("DH_shoulder_R", (0.32, 1.52, 0), chest)
elbow_r = joint("DH_elbow_R", (0.56, 1.28, 0), shoulder_r)
wrist_r = joint("DH_wrist_R", (0.72, 1.03, 0), elbow_r)
hip_l = joint("DH_hip_L", (-0.19, 0.88, 0), pelvis)
knee_l = joint("DH_knee_L", (-0.2, 0.5, 0), hip_l)
ankle_l = joint("DH_ankle_L", (-0.2, 0.08, 0), knee_l)
hip_r = joint("DH_hip_R", (0.19, 0.88, 0), pelvis)
knee_r = joint("DH_knee_R", (0.2, 0.5, 0), hip_r)
ankle_r = joint("DH_ankle_R", (0.2, 0.08, 0), knee_r)
c.parent(root, rig)


def mesh_part(name, kind, size, position, shader, parent=mesh_group):
    if kind == "cube":
        node = c.polyCube(
            name=name,
            width=size[0],
            height=size[1],
            depth=size[2],
            constructionHistory=False,
        )[0]
    elif kind == "sphere":
        node = c.polySphere(
            name=name,
            radius=size[0],
            subdivisionsX=20,
            subdivisionsY=12,
            constructionHistory=False,
        )[0]
        c.xform(
            node,
            scale=(1, size[1] / size[0], size[2] / size[0]),
            relative=True,
            objectSpace=True,
        )
    else:
        node = c.polyCylinder(
            name=name,
            radius=size[0],
            height=size[1],
            subdivisionsX=20,
            constructionHistory=False,
        )[0]
    c.xform(node, translation=position, worldSpace=True)
    c.polyAutoProjection(node, constructionHistory=False)
    assign(node, shader)
    c.parent(node, parent)
    return node


meshes = [
    mesh_part("DH_Torso", "cube", (0.52, 0.72, 0.32), (0, 1.28, 0), cloth_shader),
    mesh_part("DH_ChestBadge", "cube", (0.16, 0.16, 0.035), (0, 1.43, -0.18), accent_shader),
    mesh_part("DH_Head", "sphere", (0.22, 0.25, 0.22), (0, 1.82, 0), skin_shader),
    mesh_part("DH_Hair", "sphere", (0.225, 0.12, 0.225), (0, 1.94, -0.01), hair_shader),
    mesh_part("DH_Nose", "sphere", (0.045, 0.05, 0.07), (0, 1.81, -0.21), skin_shader),
    mesh_part("DH_EyeL", "sphere", (0.026, 0.026, 0.018), (-0.075, 1.86, -0.205), eye_shader),
    mesh_part("DH_EyeR", "sphere", (0.026, 0.026, 0.018), (0.075, 1.86, -0.205), eye_shader),
    mesh_part("DH_ArmL", "cylinder", (0.07, 0.66), (-0.47, 1.25, 0), cloth_shader),
    mesh_part("DH_ArmR", "cylinder", (0.07, 0.66), (0.47, 1.25, 0), cloth_shader),
    mesh_part("DH_HandL", "sphere", (0.09, 0.11, 0.06), (-0.74, 1.02, 0), skin_shader),
    mesh_part("DH_HandR", "sphere", (0.09, 0.11, 0.06), (0.74, 1.02, 0), skin_shader),
    mesh_part("DH_LegL", "cylinder", (0.095, 0.82), (-0.2, 0.46, 0), cloth_shader),
    mesh_part("DH_LegR", "cylinder", (0.095, 0.82), (0.2, 0.46, 0), cloth_shader),
    mesh_part("DH_ShoeL", "cube", (0.2, 0.12, 0.34), (-0.2, 0.06, -0.09), shoe_shader),
    mesh_part("DH_ShoeR", "cube", (0.2, 0.12, 0.34), (0.2, 0.06, -0.09), shoe_shader),
]
mouth = mesh_part(
    "DH_Mouth",
    "cube",
    (0.14, 0.055, 0.075),
    (0, 1.745, -0.205),
    hair_shader,
    mesh_group,
)
c.parent(mouth, jaw)

joints = [
    root,
    pelvis,
    spine,
    chest,
    neck,
    head,
    shoulder_l,
    elbow_l,
    wrist_l,
    shoulder_r,
    elbow_r,
    wrist_r,
    hip_l,
    knee_l,
    ankle_l,
    hip_r,
    knee_r,
    ankle_r,
]
skin_clusters = [
    c.skinCluster(
        mesh,
        joints,
        toSelectedBones=True,
        bindMethod=0,
        normalizeWeights=1,
    )[0]
    for mesh in meshes
]


def key(joint_node, attr, values):
    for frame, value in values:
        c.setKeyframe(joint_node + "." + attr, time=frame, value=value)


# Four explicit ranges are kept in one editable timeline and documented in the
# manifest. They are intentionally simple technical clips, not claimed as
# production-quality motion capture.
key(chest, "rotateY", [(1, 0), (20, 2.5), (40, 0)])
key(head, "rotateZ", [(1, 0), (20, -2), (40, 0)])
key(shoulder_l, "rotateX", [(1, 0), (20, 4), (40, 0)])
key(hip_l, "rotateX", [(50, 0), (60, -18), (70, 18), (80, -18), (90, 0)])
key(hip_r, "rotateX", [(50, 0), (60, 18), (70, -18), (80, 18), (90, 0)])
key(knee_l, "rotateX", [(50, 0), (60, 22), (70, -8), (80, 22), (90, 0)])
key(knee_r, "rotateX", [(50, 0), (60, -8), (70, 22), (80, -8), (90, 0)])
key(shoulder_l, "rotateZ", [(100, 0), (110, -10), (120, 10), (130, -10), (140, 0)])
key(shoulder_r, "rotateZ", [(100, 0), (110, 10), (120, -10), (130, 10), (140, 0)])
key(head, "rotateX", [(100, 0), (110, -5), (120, 3), (130, -3), (140, 0)])
key(jaw, "rotateX", [(150, 0), (154, -12), (158, 0), (162, -15), (166, 0)])
key(jaw, "translateY", [(150, 0), (154, -0.018), (158, 0), (162, -0.022), (166, 0)])

# Studio presentation: simple floor, rim/fill lights and one portrait camera.
floor = c.polyPlane(
    name="DH_STUDIO_FLOOR",
    width=12,
    height=12,
    subdivisionsX=1,
    subdivisionsY=1,
    constructionHistory=False,
)[0]
assign(floor, material("DH_FLOOR", (0.12, 0.14, 0.17), 0.05, 18))
c.xform(floor, translation=(0, -0.01, 0), worldSpace=True)
for index, (position, color, intensity) in enumerate(
    [
        ((-3, 3.5, 4), (1, 0.75, 0.5), 2.0),
        ((3, 2.5, 3), (0.35, 0.65, 1), 1.2),
        ((0, 1.4, -4), (0.9, 0.9, 1), 1.0),
    ]
):
    shape = c.spotLight(
        name=f"DH_Light_{index}",
        intensity=intensity,
        coneAngle=90,
        dropOff=0,
    )
    node = c.listRelatives(shape, parent=True)[0]
    c.xform(node, translation=position, worldSpace=True)
    c.setAttr(shape + ".color", *color, type="double3")

camera, _camera_shape = c.camera(name="DH_CAM_Portrait", focalLength=40)
camera = c.rename(camera, "DH_CAM_Portrait")
c.xform(camera, translation=(2.8, 2.2, 4.8), worldSpace=True)


def aim(node, target):
    from maya.api import OpenMaya as om
    import math

    position = om.MVector(c.xform(node, query=True, worldSpace=True, translation=True))
    forward = om.MVector(target) - position
    forward.normalize()
    right = forward ^ om.MVector(0, 1, 0)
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


aim(camera, (0, 1.0, 0))
c.select(clear=True)
source = out / "model-source" / "SE-DIGITAL-HUMAN-001.ma"
c.file(rename=str(source))
c.file(save=True, type="mayaAscii")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


c.select([rig, mesh_group], replace=True)
mel.eval("FBXResetExport;")
mel.eval("FBXExportSmoothingGroups -v true;")
mel.eval("FBXExportEmbeddedTextures -v true;")
mel.eval("FBXExportCameras -v false;")
mel.eval("FBXExportLights -v false;")
mel.eval("FBXExportBakeComplexAnimation -v true;")
fbx = out / "fbx" / "SE-DIGITAL-HUMAN-001-Full.fbx"
mel.eval(f'FBXExport -f "{fbx.as_posix()}" -s;')
if not fbx.exists() or fbx.stat().st_size < 100:
    raise RuntimeError("Digital-human FBX export failed")
glb_base = out / "glb" / "SE-DIGITAL-HUMAN-001-Full"
subprocess.run(
    [
        args.converter,
        "--binary",
        "--pbr-metallic-roughness",
        "--compute-normals",
        "missing",
        "--input",
        str(fbx),
        "--output",
        str(glb_base),
    ],
    check=True,
)
glb = glb_base.with_suffix(".glb")
if glb.read_bytes()[:4] != b"glTF":
    raise RuntimeError("Digital-human GLB export failed")

manifest = {
    "schemaVersion": 1,
    "id": "SE-DIGITAL-HUMAN-001",
    "name": "SmartEdu 思政课堂原创数字人",
    "status": "technical-candidate-unreviewed",
    "modelPath": str(glb.relative_to(out)),
    "sourcePath": str(source.relative_to(out)),
    "fbxPath": str(fbx.relative_to(out)),
    "sourceSha256": digest(source),
    "fbxSha256": digest(fbx),
    "glbSha256": digest(glb),
    "units": "m",
    "upAxis": "Y",
    "forwardAxis": "-Z",
    "jointCount": len(joints),
    "meshCount": len(c.ls(type="mesh")),
    "animations": {
        "idle": {"start": 1, "end": 40, "description": "轻微待机摇摆"},
        "walk": {"start": 50, "end": 90, "description": "基础行走循环"},
        "talk": {"start": 100, "end": 140, "description": "讲解手势与头部动作"},
        "lip_flap": {"start": 150, "end": 166, "description": "下颌基础口型"},
    },
    "license": "项目原创程序化技术角色；商用前需完成美术、肖像与声音授权复核。",
    "renders": [],
}
(out / "reports" / "digital-human-manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"Digital human generated: {out}")
maya.standalone.uninitialize()
