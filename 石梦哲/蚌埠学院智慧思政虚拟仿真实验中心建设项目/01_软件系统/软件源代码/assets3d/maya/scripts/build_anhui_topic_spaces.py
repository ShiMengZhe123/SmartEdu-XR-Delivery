"""Build only the six independent Anhui teaching spaces with Maya 2025."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")
import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "apps" / "xr"))
from anhui_spaces import SPACE_TITLES, SPACES, collider

CONVERTER = ROOT / "assets3d/tools/fbx2gltf/node_modules/fbx2gltf/bin/Windows_NT/FBX2glTF.exe"
PROJECT_PYTHON = ROOT / ".venv/Scripts/python.exe"
PALETTES = {
    "technology": ("#2a4057", "#e6edee", "#00557b", "#42dbe5", "#576e81"),
    "xiaogang": ("#af8f62", "#f4e5c3", "#663e27", "#9a522d", "#819452"),
    "dabie": ("#55564c", "#dbd3bd", "#3b4b36", "#74503d", "#a18b63"),
    "rural": ("#777b43", "#e3e6c6", "#406c45", "#439fb3", "#b8a774"),
    "liuchixiang": ("#777a80", "#eee7d9", "#414750", "#8e5645", "#967e60"),
    "jianghuai": ("#466b66", "#ded4b9", "#2c5c63", "#3d9ba1", "#a37350"),
}


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def label_runs(text, font):
    """Rasterize only the labels with the installed project Pillow runtime."""
    script = """
import json, sys
from PIL import Image, ImageDraw, ImageFont
font=ImageFont.truetype(sys.argv[1], 26, index=0)
text=sys.argv[2]
x1,y1,x2,y2=font.getbbox(text)
width,height=x2-x1,y2-y1
image=Image.new("L",(width,height))
ImageDraw.Draw(image).text((-x1,-y1), text, font=font, fill=255)
runs=[]
for y in range(height):
    start=None
    for x in range(width+1):
        visible=x<width and image.getpixel((x,y))>=112
        if visible and start is None:
            start=x
        if not visible and start is not None:
            runs.append((start,x,y))
            start=None
print(json.dumps([width,height,runs]))
"""
    return json.loads(subprocess.check_output(
        [str(PROJECT_PYTHON), "-c", script, str(font), text], encoding="utf-8",
    ))


class Space:
    def __init__(self, key):
        self.root = cmds.group(empty=True, name=f"Anhui_{key}_TeachingSpace")
        self.parent = self.root
        names = ("floor", "plaster", "trim", "accent", "furnishing")
        self.palette = {
            name: self.material(name, value) for name, value in zip(names, PALETTES[key])
        }
        self.palette["label"] = self.material("label", "#f5e8c9")
        self.palette["bronze"] = self.material("bronze", "#a58151")
        self.palette["stone"] = self.material("stone", "#86847d")
        self.palette["wood"] = self.material("wood", "#704527")
        self.palette["dark"] = self.material("dark", "#343740")
        self.palette["water"] = self.material("water", "#3f92a5")

    @staticmethod
    def material(name, color):
        shader = cmds.shadingNode("blinn", asShader=True, name=f"MAT_{name}")
        group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"SG_{name}")
        cmds.connectAttr(shader + ".outColor", group + ".surfaceShader", force=True)
        rgb = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        cmds.setAttr(shader + ".color", *rgb, type="double3")
        cmds.setAttr(shader + ".specularColor", .18, .18, .18, type="double3")
        cmds.setAttr(shader + ".eccentricity", .42)
        return group

    def place(self, geom, position, material, rotate=None):
        cmds.sets(geom, edit=True, forceElement=self.palette[material])
        geom = cmds.parent(geom, self.parent)[0]
        cmds.xform(geom, worldSpace=True, translation=[value * 100 for value in position])
        if rotate:
            cmds.rotate(*rotate, geom, worldSpace=True)
        return geom

    def cube(self, name, position, size, material, rotate=None):
        w, h, d = (value * 100 for value in size)
        geom = cmds.polyCube(name=name, width=w, height=h, depth=d, constructionHistory=False)[0]
        return self.place(geom, position, material, rotate)

    def cylinder(self, name, position, radius, height, material, sides=20, rotate=None):
        geom = cmds.polyCylinder(name=name, radius=radius * 100, height=height * 100,
                                 subdivisionsAxis=sides, constructionHistory=False)[0]
        return self.place(geom, position, material, rotate)

    def torus(self, name, position, radius, tube, material, rotate=None):
        geom = cmds.polyTorus(name=name, radius=radius * 100, sectionRadius=tube * 100,
                              subdivisionsAxis=32, subdivisionsHeight=8, constructionHistory=False)[0]
        return self.place(geom, position, material, rotate)

    def group(self, name):
        self.parent = cmds.group(empty=True, name=name, parent=self.root)

    def label(self, name, position, width, height, raster, reverse=False):
        columns, rows, runs = raster
        scale = min(width / columns, height / rows) * 100
        x0, y0, z = (value * 100 for value in position)
        orient = -1 if reverse else 1
        points = om.MPointArray()
        connectivity = []
        for left, right, row in runs:
            u = x0 + orient * (left - columns / 2) * scale
            v = x0 + orient * (right - columns / 2) * scale
            y = y0 + (rows / 2 - row) * scale
            base = len(points)
            for x_local, y_local in ((u, y), (u, y - scale), (v, y - scale), (v, y)):
                points.append(om.MPoint(x_local, y_local, z))
            connectivity.extend(range(base, base + 4))
        node = cmds.createNode("transform", name=name, parent=self.parent)
        selected = om.MSelectionList()
        selected.add(node)
        om.MFnMesh().create(points, [4] * len(runs), connectivity, parent=selected.getDependNode(0))
        cmds.sets(node, edit=True, forceElement=self.palette["label"])

    def title_panel(self, name, z, x, text, width=3.5):
        self.cube(name + "_Frame", (x, 2.24, z), (width+.16, .45, .17), "dark")
        self.label(name + "_Text", (x, 2.24, z+.087), width, .29, label_runs(text, self.font_path))

    def path(self, name, start, end, width, material="accent", y=.027):
        x1, z1 = start
        x2, z2 = end
        length = math.hypot(x2 - x1, z2 - z1)
        yaw = math.degrees(math.atan2(z2 - z1, x2 - x1))
        self.cube(name, ((x1 + x2) / 2, y, (z1 + z2) / 2), (length, .04, width),
                  material, (0, -yaw, 0))

    def table(self, name, x, z, width, depth, color="wood"):
        self.cube(name + "_Top", (x, .87, z), (width, .11, depth), color)
        for corner, (dx, dz) in enumerate((
            (-.41, -.39), (.41, -.39), (.41, .39), (-.41, .39),
        )):
            self.cube(f"{name}_Leg{corner}", (x + width * dx, .41, z + depth * dz),
                      (.15, .82, .15), "trim")

    def document(self, name, x, z, shade="label", angle=0):
        self.cube(name + "_Sheet", (x, .94, z), (.55, .025, .37), shade, (0, angle, 0))
        for row in range(3):
            self.cube(name + f"_Line{row}", (x, .956, z + row * .047 - .065), (.29, .008, .013), "stone",
                      (0, angle, 0))

    def layout(self, key, stations):
        self.group("Arrival_And_Gallery")
        self.cube("Teaching_Floor", (0, -.12, 0), (18, .24, 15), "floor")
        self.cube("North_Exhibition_Wall", (0, 1.75, -7.45), (18, 3.5, .25), "plaster")
        for sign in (-1, 1):
            x = sign * 8.94
            self.cube("Side_Exhibition_Wall", (x, 1.5, 0), (.24, 3, 14.8), "plaster")
            self.cube("Entrance_Pier", (sign * 2.02, 1.55, 7.23), (.28, 3.1, .46), "trim")
            self.cube("Entrance_Wing", (sign * 5.56, 1.2, 7.35), (6.5, 2.4, .19), "plaster")
            self.cube("Baseboard", (sign * 8.78, .14, 0), (.08, .21, 14.6), "trim")
        self.cube("Entrance_Head", (0, 3.17, 7.23), (4.66, .41, .49), "trim")
        sign = label_runs(SPACE_TITLES[key], self.font_path)
        if not sign[2]:
            raise ValueError(f"Missing Chinese entrance sign: {key}")
        self.label("Entrance_Chinese_Title_Outer", (0, 3.17, 7.482), 4.4, .28, sign)
        self.label("Entrance_Chinese_Title_Inner", (0, 3.17, 6.978), 4.4, .28, sign, reverse=True)
        self.cube("Entrance_Threshold", (0, .007, 7.04), (3.75, .012, .25), "furnishing")
        self.cube("North_Gallery_Rail", (0, 2.83, -7.285), (17.65, .22, .11), "trim")
        for index, stop in enumerate(stations, 1):
            x, z = stop.position
            width, depth = stop.size
            self.group(f"Station_{index}")
            self.cube(f"Station_{index}_Inset", (x, .04, z), (width, .07, depth), "furnishing")
            self.cube(f"Station_{index}_Edge", (x, .08, z + depth / 2 - .12),
                      (width - .08, .055, .13), "accent")
            edge = x + math.copysign(width / 2 - .25, -x)
            self.cylinder(f"CaptionStand_{index}", (edge, .48, z), .075, .85, "trim", sides=12)
            self.cube(f"CaptionPlate_{index}", (edge, .89, z), (.42, .075, .32), "label", (13, 0, 0))
            for line in range(index):
                self.cube(f"StationIndex_{index}_{line}", (edge + (line - (index - 1) / 2) * .11, .045, z + .55),
                          (.065, .035, .24), "label")
            if stop.model:
                self.cube(f"Model_Plinth_{index}", (x, .21, z), (width * .78, .28, depth * .76), "trim")
        self.group("Architecture_And_Exhibits")
        self.title_panel("North_Left_Backdrop", -7.1, -5.4, stations[0].title)
        self.title_panel("North_Right_Backdrop", -7.1, 4.8, stations[1].title)
        getattr(self, key)()

    def technology(self):
        for x in (-7.7, -4.4, 4.1, 7.3):
            self.cube("Laboratory_Frame", (x, 1.65, -6.82), (.18, 3.3, .21), "dark")
            self.cube("Laboratory_Light", (x, 2.67, -6.61), (.1, .75, .06), "accent")
        self.cylinder("Tokamak_Isolation_Stand", (-5.9, .25, -3.9), 1.62, .36, "trim", 40)
        self.torus("Vacuum_Vessel_Section", (-5.9, 1.12, -3.9), 1.18, .29, "stone")
        for segment in range(12):
            angle = segment * math.tau / 12
            x, z = -5.9 + 1.18 * math.cos(angle), -3.9 + 1.18 * math.sin(angle)
            self.torus(f"Field_Coil_{segment:02d}", (x, 1.12, z), .44, .06, "bronze",
                       (90, -math.degrees(angle), 0))
            self.cylinder("Cooling_Column", (x, .69, z), .048, .55, "accent", 10)
        self.table("Engineering_Control_Bench", 5.6, 3.2, 2.8, 1.4, "trim")
        for i in range(3):
            self.cube("Measurement_Instrument", (4.8 + .65 * i, 1.09, 3.28), (.42, .3, .27), "dark")
            self.cube("Measurement_Display", (4.8 + .65 * i, 1.1, 3.423), (.29, .15, .018), "accent")
        self.path("Straight_Lab_Aisle", (0, -5.8), (0, 5.7), .1)

    def xiaogang(self):
        for side in (-1, 1):
            for bay in range(3):
                self.cube("Timber_Portal", (side * (3.2 + bay * 1.65), 1.54, -6.55),
                          (.2, 3.08, .23), "wood")
            self.cube("Timber_Eave", (side * 5.1, 2.89, -6.4), (5.32, .21, .64), "wood")
        self.table("Household_Accounts_Table", 3.9, -3.15, 2.7, 1.46)
        for plot in range(5):
            x = -7.62 + plot * .61
            self.cube("Demonstration_Household_Plot", (x, .13, -2.16), (.53, .14, .81), "wood")
            for furrow in range(3):
                self.cube("Teaching_Plot_Furrow", (x + .15 * (furrow - 1), .22, -2.16),
                          (.055, .06, .7), "trim")
        for plot in range(3):
            x = -7.62 + plot * .61
            self.cube("Village_Shared_Path", (x, .105, -5.48), (.54, .06, .33), "label")
        for i in range(3):
            self.document(f"Accounts_{i}", 3.05 + .68 * i, -3.17)
            self.cylinder("Grain_Measure", (2.7 + i * .9, .22, -4.4), .22, .4, "bronze", 16)
        for row in range(5):
            self.cube("Demonstration_Arable_Row", (4.3, .19 + row % 2 * .04, -1.52 - row * .19),
                      (2.6, .16, .11), "trim")
        self.table("Reform_Comparison_Table", 5.3, 3.5, 2.5, 1.32)
        for i in range(3):
            self.document(f"Interview_Card_{i}", 4.5 + i * .76, 3.52)
        self.path("Village_Track_A", (-5, 1.0), (0, 0.1), .12, "trim")
        self.path("Village_Track_B", (0, .1), (3.9, .6), .12, "trim")

    def dabie(self):
        for index in range(13):
            self.cube("Graded_Landscape_Lamella", (-7.8 + index * 1.29, .61 + .26 * math.sin(index * .65), -7.24),
                      (.96, 1.05 + .5 * math.sin(index * .65), .12), "trim")
        for ridge in range(5):
            x = -7.04 + ridge * .65
            peak = .32 + .19 * math.sin((ridge+1) * .85)
            peak_node = cmds.polyCone(name="Ridge_Profile", radius=31, height=peak * 100,
                                       subdivisionsAxis=5, constructionHistory=False)[0]
            self.place(peak_node, (x, .1+peak/2, -2.14), "stone", (0, ridge*14, 0))
        self.path("Ridge_Elevation_Baseline", (-7.51, -2.08), (-4.0, -2.08), .24, "bronze", y=.073)
        for level, size in enumerate((2.45, 1.86, 1.47)):
            self.cube("Memorial_Context_Stair", (4.7, .12 + .19 * level, -4.8),
                      (size, .19, size * .82), "stone")
        self.cube("Memorial_Tower_Study", (4.7, 1.18, -4.8), (.83, 1.48, .75), "stone")
        self.cube("Memorial_Tower_Inset", (4.7, 1.26, -4.407), (.51, 1.18, .035), "bronze")
        self.cube("Memorial_Tower_Crown", (4.7, 1.98, -4.8), (.91, .19, .82), "trim")
        self.table("Archive_Comparison_Desk", 5.4, 2.8, 2.6, 1.55)
        for i in range(3):
            self.document(f"Record_Series_{i}", 4.6 + .63 * i, 2.73)
            self.cube("Archive_Box", (4.65 + .63 * i, .2, 3.3), (.45, .31, .61), "wood")
        self.path("Memorial_Path", (0, 6.3), (-.9, -5.6), .18, "trim")

    def rural(self):
        for bay in range(4):
            z = -4.92 + bay * .91
            for dx in (-1.37, 1.37):
                self.cube("Greenhouse_Column", (4.8 + dx, .98, z), (.09, 1.82, .09), "trim")
                self.cube("Greenhouse_Rafter", (4.8 + dx / 2, 1.95, z), (1.47, .09, .095), "trim",
                          (0, 0, -math.copysign(19, dx)))
        self.cube("Ridge_Pipe", (4.8, 2.16, -3.57), (.085, .085, 3.11), "trim")
        for row in range(3):
            for column in range(6):
                x, z = 3.81 + .95 * row, -4.92 + column * .47
                self.cylinder("Raised_Seedling", (x, .19, z), .118, .12, "wood", 12)
                self.cylinder("Experimental_Plant", (x, .32, z), .075, .18, "trim", 8)
        self.table("Maintenance_Duty_Station", 5.3, 3.5, 2.75, 1.25, "trim")
        self.cylinder("Control_Valve_Model", (5.0, .98, 3.42), .21, .18, "accent", 18)
        self.torus("Control_Wheel", (5.0, 1.13, 3.42), .17, .037, "bronze")
        self.cube("Distribution_Pipe", (5.3, .99, 3.42), (1.8, .085, .085), "water")
        self.path("Farm_Water_A", (-.6, -5.5), (-.6, 5.5), .16, "water")
        for z in (-3.1, .3, 3.65):
            self.path("Farm_Water_Branch", (-.6, z), (1.2, z), .08, "water")

    def liuchixiang(self):
        for side in (-1, 1):
            x = 4.8 + side * 1.06
            self.cube("Huizhou_Courtyard_Wall", (x, 1.06, -3.6), (.28, 1.99, 3.95), "plaster")
            self.cube("Wall_Stone_Base", (x, .26, -3.6), (.34, .28, 4.04), "stone")
            self.cube("Wall_Dark_Tile", (x, 2.08, -3.6), (.42, .14, 4.11), "dark")
            for rib in range(15):
                self.cube("Tile_Rib", (x, 2.165, -5.56 + rib * .28), (.43, .045, .08), "trim")
            for step in range(3):
                self.cube("Horsehead_Parapet", (x, 2.08 + .16 * step, -5 + .22 * step),
                          (.32, .22, .57), "dark")
        for i in range(12):
            self.cube("Common_Way_Stone", (4.8, .109, -5.38 + i * .32), (1.68, .055, .307), "stone")
        self.cylinder("Mediation_Round_Table", (5.4, .77, 3.4), 1.04, .14, "wood", 40)
        self.cylinder("Mediation_Midpost", (5.4, .4, 3.4), .17, .65, "trim")
        for angle in (30, 150, 270):
            a = math.radians(angle)
            x, z = 5.4 + 1.38 * math.cos(a), 3.4 + 1.38 * math.sin(a)
            self.cylinder("Mediation_Seat", (x, .4, z), .28, .63, "stone", 12)
        self.path("Shared_Passage_Marker", (0, -5.5), (0, 5.4), .22, "stone")

    def jianghuai(self):
        for index in range(8):
            x = -7.5 + index * 2.1
            self.cube("Waterfront_Slat", (x, 1.65, -7.21), (.095, 3, .17), "wood")
        route = [(-1.7, -6.8), (0, -4.8), (-.75, -2.85), (1.1, -.51), (-.1, 2.15), (1.4, 5.6)]
        for left, right in zip(route, route[1:]):
            self.path("Huai_Cultural_Route", left, right, .25, "water")
        self.table("Context_Registration", 4.9, -5.35, 2.8, 1.05)
        for i in range(4):
            x = 3.93 + .64 * i
            self.cube("Archaeology_Grid_Tray", (x, .95, -5.35), (.52, .048, .72), "label")
            self.cylinder("Ceramic_Profile_Sample", (x, 1.045, -5.35), .122 + .012 * i, .12, "bronze",
                          sides=8 + i)
            self.torus("Ceramic_Profile_Rim", (x, 1.105, -5.35), .123 + .012 * i, .013, "wood")
        self.table("Heritage_Protection_Desk", 5.6, 3.3, 2.4, 1.27)
        for i in range(3):
            self.document(f"Condition_Report_{i}", 4.84 + .63 * i, 3.28)
        for x in (-8.35, 8.35):
            self.cube("Exhibition_Side_Rail", (x, 1.1, 3.7), (.12, .13, 3.5), "wood")


def build(key, destination, font):
    cmds.file(new=True, force=True)
    cmds.currentUnit(linear="cm", time="film")
    space = Space(key)
    space.font_path = font
    space.layout(key, SPACES[key])
    source = destination / f"{key}.ma"
    fbx = destination / f"{key}.fbx"
    glb = destination / f"{key}.glb"
    cmds.currentTime(1)
    cmds.file(rename=source.as_posix())
    cmds.file(save=True, type="mayaAscii", force=True)
    cmds.select(space.root, replace=True)
    for statement in ("FBXResetExport", "FBXExportGenerateLog -v false",
                      "FBXExportCameras -v false", "FBXExportLights -v false", "FBXExportSmoothingGroups -v true"):
        mel.eval(statement + ";")
    mel.eval(f'FBXExport -f "{fbx.as_posix()}" -s;')
    subprocess.run([str(CONVERTER), "--binary", "--pbr-metallic-roughness",
                    "--compute-normals", "missing", "--input", str(fbx),
                    "--output", str(glb.with_suffix(""))], check=True)
    gltf = glb.read_bytes()
    assert gltf[:4] == b"glTF"
    gltf_json = json.loads(gltf[20:20 + int.from_bytes(gltf[12:16], "little")])
    assert len(gltf_json["meshes"]) > 45 and len(gltf_json["materials"]) > 4
    cmds.file(new=True, force=True)
    cmds.file(fbx.as_posix(), i=True, type="FBX", ignoreVersion=True)
    imported = len(cmds.ls(type="mesh"))
    cmds.file(source.as_posix(), open=True, force=True, ignoreVersion=True)
    edits = len(cmds.ls(type="mesh"))
    stations = set(cmds.ls("Station_*", type="transform"))
    assert imported == edits and edits > 45
    assert {"Station_1", "Station_2", "Station_3"}.issubset(stations)
    return {
        "files": {file.suffix[1:]: {"file": file.name, "sha256": digest(file), "bytes": file.stat().st_size}
                  for file in (source, fbx, glb)},
        "maya_meshes": edits, "fbx_reimport_meshes": imported,
        "glb_meshes": len(gltf_json["meshes"]), "glb_materials": len(gltf_json["materials"]),
        "exhibit_dependencies": [stop.model for stop in SPACES[key] if stop.model],
        "collision_volumes": [collider(stop) for stop in SPACES[key]],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--font", type=Path, default=Path(r"C:\Windows\Fonts\msyh.ttc"))
    options = parser.parse_args()
    destination = options.output.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    cmds.loadPlugin("fbxmaya", quiet=True)
    manifest = {
        "schema": 1, "maya_version": cmds.about(version=True),
        "scope": "六套安徽专题独立教学空间，几何示意，沿用独立展项动画，校方审校及正式权属待确认。",
        "spaces": {key: build(key, destination, options.font.resolve()) for key in SPACES},
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
