"""Maya GUI helpers without starting a standalone session."""
import json
from math import degrees

import maya.api.OpenMaya as om
import maya.cmds as c


def aim_camera(node, position, target):
    c.xform(node,translation=position,worldSpace=True)
    forward=(om.MVector(target)-om.MVector(position)).normal()
    right=(forward ^ om.MVector(0,1,0)).normal()
    up=right ^ forward
    matrix=om.MMatrix([[*p,0] for p in (right,up,-forward)]+[[0,0,0,1]])
    rotation=om.MTransformationMatrix(matrix).rotation()
    c.xform(node,rotation=[degrees(v) for v in rotation],worldSpace=True)


def save_json(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
