"""Detailed architectural, display and exhibit assembly for Maya curriculum scenes."""

import json
import math

import maya.api.OpenMaya as om
import maya.cmds as c

from curriculum_theme_exhibits import build_theme


class Gallery:
    def __init__(self, builder):
        self.b = builder
        self.w, self.h, self.d = builder.profile["size"]
        self.room = builder.architecture
        self.display = builder.exhibition
        self.furniture = builder.furniture
        self.code = builder.args.scene[-3:]
        self.palette = builder.profile["accent"]
        self.serial = 0
        self.boards = json.loads(
            (builder.out / "textures" / "content.json").read_text(encoding="utf-8")
        )["boards"]

    def unique(self, name):
        self.serial += 1
        return f"{name}_{self.serial:04d}"

    def group(self, name, parent=None):
        return self.b.group(name, parent or self.display)

    def box(self, name, pos, size, material, parent, bevel=0, yaw=0):
        return self.b.cube(self.unique(name), size, pos, material, parent, bevel, yaw)

    def tube(self, name, pos, radius, height, material, parent, rotation=(0, 0, 0)):
        node = self.b.cylinder(self.unique(name), radius, height, pos, material, parent)
        c.xform(node, worldSpace=True, rotation=rotation)
        return node

    def beam(self, name, start, end, radius, material, parent):
        delta = om.MVector(end) - om.MVector(start)
        position = [(a + b) / 2 for a, b in zip(start, end)]
        node = self.tube(name, position, radius, delta.length(), material, parent)
        angle = om.MVector(0, 1, 0).rotateTo(delta.normal()).asEulerRotation()
        c.xform(node, worldSpace=True, rotation=[math.degrees(v) for v in angle])
        return node

    def oval(self, name, pos, dimensions, material, parent):
        node = c.polySphere(name=self.unique(name), radius=1, subdivisionsX=16, subdivisionsY=10,
                            constructionHistory=False)[0]
        c.xform(node, worldSpace=True, translation=pos, scale=dimensions)
        self.b.assign(node, material)
        node = c.parent(node, parent)[0]
        return c.ls(node, long=True)[0]

    def mesh(self, name, points, faces, material, parent, uvs=None):
        fn = om.MFnMesh()
        fn.create([om.MPoint(x * 100, y * 100, z * 100) for x, y, z in points],
                  [len(face) for face in faces], [i for face in faces for i in face])
        node = c.listRelatives(fn.fullPathName(), parent=True, fullPath=True)[0]
        node = c.rename(node, self.unique(name))
        node = c.parent(node, parent)[0]
        if uvs is None:
            c.polyAutoProjection(node, constructionHistory=False)
        else:
            coordinates = [uv for face in uvs for uv in face]
            fn.setUVs([p[0] for p in coordinates], [p[1] for p in coordinates])
            fn.assignUVs([len(f) for f in faces], list(range(len(coordinates))))
        self.b.assign(node, material)
        return node

    def lathe(self, name, pos, profile, material, parent, segments=32):
        x, y, z = pos
        points = [
            (x + r * math.cos(2 * math.pi * j / segments), y + level,
             z + r * math.sin(2 * math.pi * j / segments))
            for level, r in profile for j in range(segments)
        ]
        faces, uvs = [], []
        height = max(level for level, _ in profile)
        count = len(profile)
        for i in range(count - 1):
            for j in range(segments):
                a, b = i * segments + j, i * segments + (j + 1) % segments
                faces.append((a, a + segments, b + segments, b))
                v0, v1 = profile[i][0] / height, profile[i + 1][0] / height
                u0, u1 = j / segments, (j + 1) / segments
                uvs.append(((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
        node = self.mesh(name, points, faces, material, parent, uvs)
        c.polySoftEdge(node, angle=45, constructionHistory=False)
        return node

    def face(self, name, pos, w, h, material, parent, yaw=0):
        node = c.polyPlane(name=self.unique(name), width=w, height=h, axis=(0, 0, 1),
                           subdivisionsX=1, subdivisionsY=1, constructionHistory=False)[0]
        c.xform(node, worldSpace=True, translation=pos, rotation=(0, yaw, 0))
        self.b.assign(node, material)
        node = c.parent(node, parent)[0]
        return c.ls(node, long=True)[0]

    def collision(self, name, pos, size, yaw=0):
        self.b.collision(f"{name}_{len(self.b.colliders):03d}", size, pos, yaw)

    def feature(self, name, label, pos, size, body):
        node = self.group(name, self.themes)
        x, _, z = pos
        self.b.remember(name, node, (x, 0, z), "exhibit")
        if size:
            w, h, d = size
            self.collision(name, (x, h / 2, z), size)
        self.b.hotspot(f"{self.code}-{name}", label, (x, pos[1], z + (size[2] / 2 + .35 if size else .6)), body)
        return node

    def wall(self, name, x, z, w, d, yaw=0, material="wall"):
        self.box(name, (x, self.h / 2, z), (w, self.h, d), material, self.room, .04, yaw)
        self.collision(name, (x, self.h / 2, z), (w, self.h, d), yaw)
        for elevation in (.13, self.h - .25):
            self.box(name + "Trim", (x, elevation, z), (w, .16, d + .13),
                     "wood", self.room, .014, yaw)

    def frame(self, name, x, y, z, w, h, tex, parent, yaw=0):
        a = math.radians(yaw)
        def at(dx, dy, dz):
            return x + dx * math.cos(a) + dz * math.sin(a), y + dy, z - dx * math.sin(a) + dz * math.cos(a)
        self.box(name + "Back", at(0, 0, 0), (w + .15, h + .13, .13), "wood", parent, .02, yaw)
        self.face(name + "Face", at(0, 0, .073), w, h, tex, parent, yaw)
        for s in (-1, 1):
            self.box(name + "End", at(s * (w / 2 + .03), 0, .069), (.054, h + .13, .07), "brass", parent, .006, yaw)
            self.box(name + "Rail", at(0, s * (h / 2 + .033), .069), (w + .07, .055, .07), "brass", parent, .006, yaw)
        self.box(name + "Wash", at(0, h / 2 + .12, .13), (w * .8, .032, .13), "light", parent, .006, yaw)

    def case(self, name, x, z, w, d, label, body):
        node = self.feature(name, label, (x, 1.4, z), (w, 1.68, d), body)
        for height, size, mat in (
                (.07, (w, .14, d), "black"), (.52, (w - .14, .78, d - .12), "wall"),
                (.91, (w, .045, d), "brass"), (.97, (w - .07, .07, d - .06), "wood"),
                (1.62, (w, .04, d), "glass")):
            self.box(name + "Body", (x, height, z), size, mat, node, .012)
        for side in (-1, 1):
            self.box(name + "LongGlass", (x, 1.305, z + side * (d / 2 - .02)), (w - .05, .63, .018), "glass", node)
            self.box(name + "EndGlass", (x + side * (w / 2 - .02), 1.305, z), (.018, .63, d - .05), "glass", node)
            self.box(name + "Rail", (x, 1.64, z + side * (d / 2 - .02)), (w, .027, .03), "brass", node)
            for end in (-1, 1):
                self.box(name + "Post", (x + side * (w / 2 - .02), 1.31, z + end * (d / 2 - .02)),
                         (.032, .64, .032), "brass", node)
        self.box(name + "Label", (x, 1.035, z + d * .33), (w * .54, .014, .17), "paper", node, .003)
        return node

    def light(self, name, pos, target, strength, cone, color):
        shape = c.spotLight(name=self.unique(name), intensity=strength, coneAngle=cone)
        node = c.listRelatives(shape, parent=True)[0]
        c.xform(node, worldSpace=True, translation=pos)
        c.setAttr(shape + ".color", *color, type="double3")
        c.setAttr(shape + ".penumbraAngle", 12)
        self.b.aim(node, target)
        c.parent(node, self.b.lights)

    def build_architecture(self):
        w, h, d = self.w, self.h, self.d
        b = self.b
        shell = self.group("GRP_Terrazzo", self.room)
        self.box("Slab", (0, -.15, 0), (w + .6, .25, d + .7), "black", shell)
        for ix in range(int(w / 2)):
            for iz in range(int(d / 2)):
                x, z = -w / 2 + 1 + 2 * ix, -d / 2 + 1 + 2 * iz
                self.box("Paving", (x, -.048, z), (1.989, .096, 1.989), "floor", shell)
        self.wall("WestWall", -w / 2, 0, .32, d)
        self.wall("EastWall", w / 2, 0, .32, d)
        self.wall("NorthWall", 0, -d / 2, w, .32)
        for side in (-1, 1):
            span = w / 2 - 2.25
            self.wall("SouthWing", side * (w / 4 + 1.125), d / 2, span, .38)
            self.box("EntranceJamb", (side * 2.25, 1.93, d / 2), (.30, 3.86, .8),
                     "wood", self.room, .035)
            self.box("EntranceMetal", (side * 2.07, 1.93, d / 2 + .36), (.06, 3.86, .06),
                     "brass", self.room, .008)
            for z in (-d / 2 + 1.5, d / 2 - 2.3):
                for ix in range(12):
                    self.box("ScreenSlat", (side * (2.98 + ix * .115), 1.56, z),
                             (.052, 3.12, .09), self.palette, self.room, .006)
            for i in range(3):
                z = -d / 2 + (i + 1) * d / 4
                x = side * (w / 2 - .31)
                self.box("StructuralPier", (x, h / 2, z), (.32, h, .39), "wall", self.room, .02)
        self.box("EntranceLintel", (0, 4.05, d / 2), (4.68, .52, .76), "wood", self.room, .04)
        self.box("Threshold", (0, -.012, d / 2), (4.55, .024, 1.45), "brass", shell, .004)
        ceiling = self.group("GRP_CEILING", self.room)
        for side in (-1, 1):
            span = w / 2 - (3.4 if self.code in {"006", "009"} else .08)
            cx = side * (w / 2 - span / 2)
            self.box("RoofWing", (cx, h, 0), (span, .20, d + .45), "ceiling", ceiling)
            for i in range(9):
                x = cx + (i - 4) * span / 9
                self.box("CeilingFin", (x, h - .21, 0), (.09, .20, d - .6), "ceiling", ceiling, .012)
                if i % 2 == 0:
                    for z in (-d / 3, 0, d / 3):
                        self.box("LightHousing", (x, h - .30, z), (.28, .10, 2.25), "black", ceiling, .02)
                        self.box("LightDiffuser", (x, h - .36, z), (.22, .025, 2.15), "light", ceiling, .007)
                        self.light("CeilingSpot", (x, h - .43, z), (x * .8, .3, z - .25),
                                   .79, 110, (1, .93, .84))
        for side in (-1, 1):
            for i in range(9):
                z = -d / 2 + 2 + i * (d - 4) / 8
                self.box("FloorWayfinding", (side * 1.42, .005, z), (.052, .01, 1.45), "brass", shell)
        for x in (-w / 2 + .8, w / 2 - .8):
            for z in (-d / 3, 0, d / 3):
                self.light("BoardWash", (x * .76, h - .65, z), (x, 1.85, z), 1.25, 70, (1, .9, .79))
        shape = c.ambientLight(name="RoomFill", intensity=.48)
        c.parent(c.listRelatives(shape, parent=True)[0], b.lights)

    def build_boards(self):
        board_group = self.group("GRP_TeachingBoards")
        b = self.b
        n = len(self.boards) // 2
        for i, data in enumerate(self.boards):
            side = -1 if i < n else 1
            if self.code == "008":
                x = side * (self.w / 2 - .25)
                z = -4.5 + (i % n) * 4.5
            else:
                x = side * (self.w / 2 - .26)
                z = -self.d / 2 + 1.6 + (i % n) * (self.d - 3.2) / (n - 1)
            name = f"Board_{i + 1:02d}"
            tex = name.lower()
            b.make_material(tex, (1, 1, 1), .03, 10, tex + ".png")
            panel = self.group(name, board_group)
            self.frame(name, x, 2.02, z, min(2.55, (self.d - 3.2) / max(n - 1, 1) - .23),
                       1.28, tex, panel, -side * 90)
            content = data["body"]
            if data.get("source"):
                content += " 资料来源：" + data["source"]["title"]
            b.hotspot(data["hotspot_id"], data["title"], (x - side * .68, 1.65, z), content)
        b.remember("TeachingBoards", board_group, (0, 0, 0), "zone")
        self.frame("Title", 0, 3.1, -self.d / 2 + .25, 6.8, 3.15, "hero", self.display)

    def digital(self):
        x, z = -self.w / 2 + 4.7, self.d / 2 - 5.2
        body = "阅读主题展板并在课程中记录问题。" if self.code != "008" else "在学习入口打开课程智能体、数字人预览或多人教学房间。"
        node = self.feature("DigitalStation", "数字人讲解区" if self.code == "008" else "数字互动区",
                            (x, 1.5, z), (3.2, 2.7, .94), body)
        for side in (-1, 1):
            self.box("DigitalPillar", (x + side * 1.46, 1.35, z), (.17, 2.7, .4), "wood", node, .03)
            self.box("DigitalLight", (x + side * 1.46, 1.4, z + .22), (.043, 2.08, .05), "light", node, .006)
        self.frame("DigitalWall", x, 1.8, z, 2.65, 1.48, "digital", node)
        self.box("Pedestal", (x, .11, z + .81), (1.32, .22, .62), "black", node, .05)
        self.box("ConsoleLeg", (x, .58, z + .81), (.46, .80, .31), "wood", node, .035)
        self.box("Console", (x, 1.02, z + .81), (1.32, .16, .62), "black", node, .04)
        console = self.face("ConsoleDisplay", (x, 1.105, z + .81), 1.1, .49, "digital", node)
        c.xform(console, worldSpace=True, rotation=(-90, 0, 0))
        self.collision("DigitalConsole", (x, .54, z + .81), (1.32, 1.08, .62))
        return x, z

    def build(self):
        b = self.b
        wall_colors = {
            "002": (.25, .28, .27), "003": (.31, .21, .23), "004": (.53, .48, .40),
            "005": (.62, .70, .76), "006": (.63, .56, .46), "007": (.48, .56, .68),
            "008": (.56, .65, .70), "009": (.55, .53, .38), "010": (.45, .36, .29),
        }
        for key, color in {
            "wall": wall_colors[self.code], "steel": (.47, .51, .56), "blue": (.045, .19, .37),
            "orange": (.85, .29, .045), "white": (.88, .89, .85), "soil": (.19, .11, .055),
            "green": (.20, .38, .10), "leaf": (.39, .55, .13), "river": (.09, .37, .47),
            "clay": (.52, .22, .11), "bronze": (.18, .33, .24), "tile": (.17, .19, .23),
        }.items():
            b.make_material(key, color, .24)
        for key, tex in (("hero", "hero_title.png"), ("digital", "interactive_screen.png"),
                         ("porcelain", "porcelain.png"), ("brick", "brick.png"),
                         ("map", "map.png"), ("timeline", "timeline.png")):
            b.make_material(key, (1, 1, 1), .08, 20, tex)
        self.themes = self.group("GRP_ThemeExhibits")
        self.build_architecture()
        self.build_boards()
        feature = build_theme(self)
        dx, dz = self.digital()
        entry = (-2.1, 1.78, self.d / 2 - 1.2)
        fx, fy, fz = feature
        key_x = self.w / 2 - 3.9
        camera_specs = [
            ("CAM_Entrance", entry, (0, 1.7, -3), 22),
            ("CAM_InteriorWide", (self.w * .31, 2.75, self.d * .33), (0, 1.6, -2), 21),
            ("CAM_KeyExhibit", (key_x - 3.1, 2.08, -self.d * .25 + 4), (key_x, 1.45, -self.d * .25), 27),
            ("CAM_FeatureExhibit", (fx + 3.2, fy + .7, fz + 5.1), feature, 28),
            ("CAM_Digital", (dx + 2.7, 2.05, dz + 3.8), (dx, 1.5, dz), 25),
            ("CAM_TopStructure", (self.w * 1.25, 37, self.d * 1.38), (0, -.1, 0), 34),
        ]
        return self.themes, camera_specs
