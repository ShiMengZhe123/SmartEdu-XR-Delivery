"""Reusable Maya fixtures and motion binding for the advanced teaching scenes."""

from fnmatch import fnmatchcase
import math

import maya.cmds as c


def short(node):
    return node.rsplit("|", 1)[-1]


def bounds(nodes):
    box = c.exactWorldBoundingBox(nodes)
    return [(box[i] + box[i + 3]) * .5 for i in range(3)], [box[i + 3] - box[i] for i in range(3)]


def move_recipe(offset, pattern=(0, 1, 1)):
    return [tuple(value * scale for value in offset) for scale in pattern]


class Exhibit:
    def __init__(self, code):
        self.code = code
        self.geometry = c.ls("GRP_EXHIBITION", long=True, type="transform")[0]
        self.parts = {}
        self.moving = {}
        self.baselines = {}
        self.shaders = {}
        self.clips = {}
        self.active = None
        self.index = 0

    def lookup(self, name):
        found = c.ls(name, long=True, type="transform") or c.ls(name, long=True, type="joint") or []
        if len(found) != 1:
            raise ValueError(f"Expected a single {name}, received {found}")
        return found[0]

    def find(self, scope, patterns):
        roots = c.ls(scope, long=True, type="transform") or []
        nodes = [node for root in roots
                 for node in (c.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or [])
                 if c.listRelatives(node, shapes=True, noIntermediate=True, type="mesh")]
        if isinstance(patterns, str):
            patterns = patterns.split(",")
        result = sorted(node for node in nodes if any(fnmatchcase(short(node), p) for p in patterns))
        if not result:
            raise ValueError(f"Missing {scope}: {patterns}")
        return result

    def material(self, key, rgb, metallic=0., glow=0.):
        if key in self.shaders:
            return self.shaders[key]
        shader = c.shadingNode("phong", asShader=True, name=f"ADV_M_{key}")
        c.setAttr(shader + ".color", *rgb, type="double3")
        c.setAttr(shader + ".specularColor", *([.10 + .6 * metallic] * 3), type="double3")
        c.setAttr(shader + ".cosinePower", 18 + 60 * metallic)
        if glow:
            c.setAttr(shader + ".incandescence", *(value * glow for value in rgb), type="double3")
        sg = c.sets(renderable=True, noSurfaceShader=True, empty=True, name=shader + "SG")
        c.connectAttr(shader + ".outColor", sg + ".surfaceShader", force=True)
        self.shaders[key] = sg
        return sg

    def solid(self, name, parent, pos, dimensions, mat, form="box"):
        self.index += 1
        name = f"ADV_{name}_{self.index:03d}"
        if form == "sphere":
            node = c.polySphere(name=name, radius=1, subdivisionsX=12, subdivisionsY=8,
                                constructionHistory=False)[0]
            c.xform(node, scale=[v * .5 for v in dimensions])
        else:
            node = c.polyCube(name=name, width=dimensions[0], height=dimensions[1], depth=dimensions[2],
                             constructionHistory=False)[0]
            if min(dimensions) >= .045:
                c.polyBevel3(node + ".e[*]", offset=min(.018, min(dimensions)*.13),
                             segments=2, autoFit=True, constructionHistory=False)
        c.xform(node, worldSpace=True, translation=pos)
        sg = self.material(*mat)
        c.sets(c.listRelatives(node, shapes=True, fullPath=True),
               edit=True, forceElement=sg)
        return c.parent(node, parent)[0]

    def group(self, key, parent, nodes=(), pivot=None):
        if key not in self.parts:
            group = c.group(empty=True, name=f"ADV_{key}", parent=parent)
            if pivot is not None:
                c.xform(group, worldSpace=True, translation=pivot)
            for node in nodes:
                c.parent(node, group, absolute=True)
            self.parts[key] = short(group)
        return self.lookup(self.parts[key])

    def hinge(self, key, scope, nodes, pivot=None):
        if key in self.parts:
            return self.lookup(self.parts[key])
        return self.group(key, self.lookup(scope), nodes, pivot or bounds(nodes)[0])

    def begin(self, clip_id, start, end):
        c.currentTime(1)
        self.active = {"start": start, "end": end, "tracks": {}}
        self.clips[clip_id] = self.active

    def track(self, node, attribute, offsets, fractions=None, base=None):
        node = self.lookup(short(node))
        active = self.active
        start, end = active["start"], active["end"]
        names = {("translate", 3): ("translateX", "translateY", "translateZ"),
                 ("rotate", 3): ("rotateX", "rotateY", "rotateZ"),
                 ("scale", 3): ("scaleX", "scaleY", "scaleZ")}
        if isinstance(offsets[0], (list, tuple)):
            for axis, name in enumerate(names[(attribute, len(offsets[0]))]):
                self.track(node, name, [p[axis] for p in offsets], fractions,
                           None if base is None else base[axis])
            return
        if not any(abs(v) > 1e-8 for v in offsets):
            return
        name = short(node)
        plug = node + "." + attribute
        if (name, attribute) not in self.baselines:
            self.baselines[(name, attribute)] = c.getAttr(plug, time=1) if base is None else base
        rest = self.baselines[(name, attribute)]
        steps = fractions or [i / (len(offsets) - 1) for i in range(len(offsets))]
        c.setKeyframe(plug, time=1, value=rest)
        if start > 2:
            c.setKeyframe(plug, time=start - 1, value=rest)
        for time, value in zip(steps, offsets):
            c.setKeyframe(plug, time=start + round(time * (end - start)), value=rest + value,
                          inTangentType="linear", outTangentType="linear")
        c.setKeyframe(plug, time=end + 1, value=rest,
                      inTangentType="linear", outTangentType="linear")
        active["tracks"].setdefault(name, set()).add(
            {"translate": "translation", "rotate": "rotation", "scale": "scale"}[attribute[:-1]]
        )

    def shift(self, node, delta, pattern=(0, 1, 1)):
        self.track(node, "translate", move_recipe(delta, pattern))

    def reveal(self, nodes, axis="scaleX", rising=True):
        for i, node in enumerate(nodes):
            hold = 0.50 * i / max(len(nodes), 1)
            rest = c.getAttr(node + "." + axis, time=1)
            steps = (0, max(.035, hold), min(.91, hold + .20), 1)
            values = [-rest * .96, -rest * .96, 0, 0] if rising else [0, 0, -rest * .92, -rest * .92]
            self.track(node, axis, values, steps)

    def wheel_sets(self, scope):
        tires = self.find(scope, "Tire_*")
        centers = [bounds([node])[0] for node in tires]
        buckets = [[] for _ in tires]
        for node in self.find(scope, "Tire_*,Hub_*,Spoke_*,Tread_*"):
            pivot = bounds([node])[0]
            bucket = min(range(len(tires)), key=lambda index: math.dist(centers[index], pivot))
            buckets[bucket].append(node)
        return [self.hinge(f"{scope}_Wheel{index}", scope, team, centers[index])
                for index, team in enumerate(buckets)]

    def focus(self, scope):
        node = self.lookup(scope)
        center, size = bounds([node])
        extent = max(size[0], size[2], size[1], 1)
        return {"target": [round(v, 3) for v in center],
                "position": [round(center[0] + extent * .30, 3),
                             round(center[1] + max(.50, extent * .18), 3),
                             round(center[2] + extent * .98 + .8, 3)]}


BRASS = ("Brass", (.29, .18, .077), .74)
BROWN = ("Oak", (.177, .082, .034), .04)
BLACK = ("Black", (.04, .051, .06), .12)
IVORY = ("Ivory", (.61, .56, .42), .06)
TEAL = ("Teal", (.032, .32, .30), .28, .65)
GOLD = ("Guide", (.75, .35, .07), .18, .68)
BLUE = ("Water", (.029, .27, .48), .15, .72)


def refine_exhibit_architecture(e, source):
    architecture = e.lookup("GRP_ARCHITECTURE")
    housing = c.group(empty=True, name="ADV_EntranceFinishes", parent=architecture)
    d = max(item["position"][2] for item in source["cameras"] if item["name"] == "CAM_Entrance") + 1.4
    if e.code == "001":
        d = 17.66
    # Shallow trim, bollards and floor strips stay outside the clear entrance path.
    for x in (-2.18, 2.18):
        e.solid("EntryThreshold", housing, (x, .03, d - .78), (.23, .06, 1.22), BRASS)
        e.solid("EntryPlinth", housing, (x, .12, d - .11), (.43, .24, .44), BLACK)
        e.solid("EntryStanchion", housing, (x, .54, d - .11), (.13, .92, .13), BLACK)
        e.solid("EntryBollardLight", housing, (x, .97, d - .11), (.16, .10, .16), GOLD)
    c.setAttr("hardwareRenderingGlobals.maxHardwareLights", 16) if c.objExists("hardwareRenderingGlobals.maxHardwareLights") else None
    c.setAttr("hardwareRenderingGlobals.multiSampleEnable", True)
    c.setAttr("hardwareRenderingGlobals.multiSampleCount", 4)


def guided_nodes(e, scope, key, positions, mat=GOLD):
    parent = e.group(key, e.lookup(scope))
    previous = c.listRelatives(parent, children=True, type="transform", fullPath=True) or []
    if previous:
        return sorted(previous)
    return [e.solid("GuideSegment", parent, p, (.20, .032, .16), mat) for p in positions]


def artwork_details(e):
    if e.code in {"002", "006"}:
        scope = "BrickLane" if e.code == "002" else "TimberGateway"
        root = e.lookup(scope)
        center, size = bounds(e.find(scope, "DoorJamb_*" if e.code == "002" else "LatticeSlat_*"))
        if e.code == "002":
            center[0] -= size[0] * .32
        center[1] = max(1.08, center[1])
        width = .85 if e.code == "002" else .72
        height = min(1.72, size[1])
        edge = [center[0] - width / 2, center[1], center[2]]
        door = e.group("PortalLeaf", root, pivot=edge)
        for s in (-1, 1):
            e.solid("PortalStile", door, (center[0] + width*.47*s, center[1], center[2]), (.061,height,.075), BROWN)
        for i in range(5):
            y = center[1] - height*.46 + i*height*.23
            e.solid("PortalRail", door, (center[0], y, center[2]), (width,.06,.075), BROWN)
        if e.code == "002":
            e.solid("PortalInfill", door, center, (width*.91,height*.90,.041), BROWN)
        else:
            for i in range(5):
                e.solid("WindowLattice", door, (center[0] + (i-2)*width/6, center[1], center[2]),
                        (.032,height*.93,.052), BROWN)
        e.solid("PortalHandle", door, (center[0]+width*.35, center[1]-.20,center[2]+.07), (.046,.18,.07), BRASS)
        for s in (-1, 1):
            e.solid("PortalHingePin", door, (edge[0], center[1]+s*height*.32,center[2]+.025), (.045,.12,.045), BRASS)

    if e.code == "009":
        root = e.lookup("Greenhouse")
        center, size = bounds(e.find("Greenhouse", "GreenhousePurlin_*"))
        gx,gy,gz = center
        solar = e.group("RuralSolar", root, pivot=(gx+.75,.78,gz-2.8))
        e.solid("SolarBacking", solar, (gx+.75,.78,gz-2.8), (1.29,.077,.78), BLACK)
        navy = ("MiniSolar", (.034,.081,.16), .27)
        for i in range(5):
            for j in range(3):
                e.solid("SolarCell", solar, (gx+.75+(i-2)*.246,.828,gz-2.8+(j-1)*.24), (.22,.019,.214), navy)
        e.solid("SolarPost", root, (gx+.75,.39,gz-2.8),(.07,.78,.08),BLACK)
        vent = e.group("GlazedVent", root, pivot=(gx,gy+size[1]*.42,gz+size[2]*.42))
        for offset in (-.28,.28):
            e.solid("VentSide", vent,(gx+offset,gy+size[1]*.43,gz+size[2]*.34),(.045,.05,.48), BLACK)
        for depth in (.27,.42):
            e.solid("VentRail",vent,(gx,gy+size[1]*.43,gz+size[2]*depth),(.60,.043,.057),BLACK)
        e.solid("VentSash",vent,(gx,gy+size[1]*.42,gz+size[2]*.34),(.51,.028,.40), TEAL)

    if e.code == "010":
        root = e.lookup("Archaeology")
        center, _ = bounds(e.find("Archaeology", "ArchaeologyBody_*"))
        x, _, z = center
        x -= 1.9
        label = e.group("Stratigraphy", root, pivot=(x,.98,z))
        for i, rgb in enumerate(((.19,.086,.053),(.36,.179,.085),(.56,.30,.137))):
            e.solid("SoilLayer", label, (x,.69+i*.136,z), (.68,.132,.61),
                    (f"Soil{i}",rgb,0.))
        e.solid("ProbeDatum", label, (x,.92,z+.33), (.72,.07,.068), IVORY)


def avatar_for_scene(e, master, scope, key, position):
    imported = c.file(str(master), i=True, type="mayaAscii", namespace=key,
                      mergeNamespacesOnClash=False, returnNewNodes=True)
    root = e.group(key, e.lookup(scope), pivot=(0,0,0))
    rig_name = key + ":SE_DH_RIG"
    mesh_name = key + ":SE_DH_MESH"
    roots = [e.lookup(rig_name), e.lookup(mesh_name)]
    extra = [n for n in imported if c.objExists(n) and c.nodeType(n) == "transform"
             and (short(n).startswith(key + ":DH_CAM_") or short(n).startswith(key + ":DH_Light_")
                  or short(n) == key + ":DH_STUDIO_FLOOR")]
    if extra:
        c.delete(extra)
    for path in roots:
        joints = c.listRelatives(path, allDescendents=True, fullPath=True, type="joint") or []
        for joint in joints:
            c.cutKey(joint, clear=True)
            c.setAttr(joint + ".rotate", 0, 0, 0, type="double3")
        c.parent(path, root, absolute=True)
    c.xform(root, worldSpace=True, translation=position)
    c.xform(root, worldSpace=True, rotation=(0,180,0))
    return root
