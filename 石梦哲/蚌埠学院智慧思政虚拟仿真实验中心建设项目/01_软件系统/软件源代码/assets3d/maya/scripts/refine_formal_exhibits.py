"""Add exhibit details to the current Maya masters in their existing coordinates."""

from collections import defaultdict

import maya.cmds as c

from advanced_motion_geometry import Exhibit


WOOD = ("RefinementWalnut", (.29, .15, .084))
OAK = ("RefinementOak", (.50, .30, .149))
BRASS = ("RefinementBrass", (.56, .34, .12), .64)
STEEL = ("RefinementSteel", (.24, .29, .32), .65)
IRON = ("RefinementIron", (.071, .083, .087), .25)
PAPER = ("RefinementPaper", (.76, .68, .51))
CLOTH = ("RefinementCloth", (.32, .13, .102))
PORCELAIN = ("RefinementPorcelain", (.78, .74, .65), .10)
BLUE = ("RefinementBlue", (.08, .22, .26))
SCREEN = ("RefinementScreen", (.17, .28, .23), .05, .17)

SCOPES = {
    "001": ("PH_Exhibit_telegraph", "TelegraphTerminals", "电报码发报器接线端子"),
    "002": ("Documents", "ArchiveFurniture", "文献档案柜及阅读设施"),
    "003": ("SpiralLantern", "SpiralMountings", "精神谱系装置固定构件"),
    "004": ("PeriodHome", "PeriodRadioFittings", "年代收音机调谐及接线结构"),
    "005": ("ResearchBench", "InstrumentWorkholding", "科研工作台精密夹具"),
    "006": ("JoineryWorkshop", "JoineryHandTools", "榫卯木作工量具"),
    "007": ("ClerkBench", "CourtEvidenceTray", "书记员席证据托盘"),
    "008": ("LH_classroom_control", "ConsoleCableFittings", "教师控制台走线装置"),
    "009": ("Greenhouse", "GreenhouseDripFittings", "智慧温室滴灌组件"),
    "010": ("Archaeology", "ExcavationInstruments", "考古取样及定标工具"),
}


class Detail:
    def __init__(self, code, label):
        self.exhibit = Exhibit(code)
        self.root = c.group(empty=True, name=f"REFINE_{code}_{label}")
        self.sections = defaultdict(lambda: defaultdict(list))

    def add(self, section, part, center, dimensions, material, rotate=None):
        node = self.exhibit.solid(part, self.root, center, dimensions, material)
        if rotate:
            c.xform(node, ws=True, rotation=rotate)
        self.sections[section][material[0]].append(node)

    def round(self, section, part, center, radius, length, material, axis=(0, 1, 0), sides=16):
        node = c.polyCylinder(name=f"REFINE_{part}", radius=radius, height=length, axis=axis,
                              subdivisionsX=sides, subdivisionsCaps=1, constructionHistory=False)[0]
        c.xform(node, ws=True, translation=center)
        c.sets(c.listRelatives(node, shapes=True, fullPath=True), edit=True,
               forceElement=self.exhibit.material(*material))
        self.sections[section][material[0]].append(c.parent(node, self.root)[0])

    def finish(self):
        for section, materials in self.sections.items():
            group = c.group(empty=True, parent=self.root, name=f"{self.root}_{section}")
            for material, pieces in materials.items():
                name = f"{group}_{material}"
                if len(pieces) > 1:
                    mesh = c.polyUnite(pieces, name=name, mergeUVSets=1, constructionHistory=False)[0]
                    c.parent(mesh, group)
                else:
                    c.rename(c.parent(pieces[0], group)[0], name)
        return self.root


def telegraph(f):
    for x in (-10.146, -9.854):
        f.round("Terminals", "Washer", (x, 1.126, 5.4), .039, .009, BRASS)
        f.round("Terminals", "BindingCollar", (x, 1.186, 5.4), .024, .010, WOOD, sides=8)
        f.round("Terminals", "BindingScrew", (x, 1.206, 5.4), .013, .014, BRASS, sides=8)
        f.add("Terminals", "ScrewSlot", (x, 1.214, 5.4), (.020, .002, .004), IRON)
    for x in (-10.217, -9.783):
        f.round("BaseAnchors", "Screw", (x, 1.129, 5.30), .015, .008, BRASS)
        f.round("BaseAnchors", "Screw", (x, 1.129, 5.50), .015, .008, BRASS)


def archive(f):
    for z in (6.39, 8.11):
        f.add("CabinetFrame", "Side", (12.44, .98, z), (.57, 1.79, .055), WOOD)
    f.add("CabinetFrame", "Back", (12.70, .99, 7.25), (.033, 1.76, 1.70), OAK)
    for y in (.115, .76, 1.12, 1.53, 1.88):
        f.add("CabinetFrame", "Shelf", (12.43, y, 7.25), (.58, .055, 1.775), WOOD)
        f.add("CabinetFrame", "ShelfNosings", (12.128, y + .002, 7.25), (.028, .030, 1.70), OAK)
    for y in (.31, .57):
        for z in (6.68, 7.24, 7.80):
            f.add("Drawers", "Drawer", (12.20, y, z), (.24, .21, .515), WOOD)
            f.add("Drawers", "BeadedFront", (12.065, y, z), (.031, .193, .485), OAK)
            for s in (-1, 1):
                f.round("Hardware", "PullMount", (12.036, y, z + s * .091), .025, .031, BRASS, (1, 0, 0))
            f.round("Hardware", "PullBar", (12.014, y, z), .012, .203, BRASS, (0, 0, 1))
            f.add("IndexHolders", "LabelFrame", (12.046, y + .060, z), (.010, .045, .122), BRASS)
            f.add("IndexHolders", "IndexPaper", (12.039, y + .060, z), (.004, .030, .104), PAPER)
    for y in (.788, 1.148):
        for i in range(8):
            z = 6.54 + i * .20
            height = .232 + .025 * (i % 3)
            f.add("ArchiveFolders", "Folio", (12.38, y + height / 2, z),
                  (.308, height, .135), CLOTH if i % 3 else BLUE)
            f.add("ArchiveFolders", "SpineLabel", (12.223, y + .064, z), (.006, .064, .090), PAPER)
    f.add("Casing", "WallPilaster", (12.785, .61, 8.19), (.072, 1.22, .11), WOOD)
    f.add("Casing", "WallPilaster", (12.785, .61, 6.31), (.072, 1.22, .11), WOOD)
    f.add("Casing", "LightChannel", (12.66, 1.25, 7.25), (.31, .058, 1.50), IRON)
    f.add("Casing", "Diffuser", (12.64, 1.219, 7.25), (.17, .012, 1.39),
          ("RefinementWarmDiffuser", (.86, .71, .47), 0, .44))

    f.add("ReadingDesk", "Worktop", (10.87, .754, 7.40), (.73, .074, 1.57), OAK)
    for x in (10.57, 11.17):
        for z in (6.69, 8.11):
            f.add("ReadingDesk", "Leg", (x, .36, z), (.075, .72, .075), WOOD)
    for z in (6.69, 8.11):
        f.add("ReadingDesk", "Stretcher", (10.87, .22, z), (.60, .045, .044), WOOD)
    f.add("ReadingDesk", "DocumentRest", (10.82, .833, 7.16), (.37, .085, .76), WOOD, (0, 0, 12))
    for z in (7.00, 7.31):
        f.add("OpenFolio", "PageBlock", (10.82, .877, z), (.31, .024, .302), PAPER, (0, 0, 12))
        f.add("OpenFolio", "PaperLip", (10.668, .852, z), (.024, .011, .290), CLOTH)
    f.add("Terminal", "Stand", (11.04, .851, 7.91), (.125, .137, .125), IRON)
    f.add("Terminal", "Case", (11.04, 1.040, 7.91), (.048, .31, .425), IRON, (0, 0, -18))
    f.add("Terminal", "Display", (11.014, 1.049, 7.91), (.007, .270, .370), SCREEN, (0, 0, -18))
    f.add("Stool", "Seat", (10.05, .451, 7.31), (.41, .052, .44), OAK)
    for x in (9.90, 10.20):
        for z in (7.15, 7.47):
            f.add("Stool", "Leg", (x, .215, z), (.044, .43, .044), WOOD)
    f.add("Stool", "Back", (9.873, .682, 7.31), (.053, .401, .385), WOOD)

    f.add("DocumentCase", "FolioRest", (8.05, 1.072, 5.386), (1.19, .059, .225), WOOD, (12, 0, 0))
    f.add("DocumentCase", "FolioBoard", (8.05, 1.112, 5.384), (1.125, .018, .182), CLOTH, (12, 0, 0))
    for x in (7.787, 8.313):
        f.add("DocumentCase", "PaperStack", (x, 1.128, 5.383), (.492, .024, .163), PAPER, (12, 0, 0))


def spiral(f):
    for x, z in ((1.35, -1.4), (1.29, -1.0), (1.115, -.64), (.842, -.343), (.494, -.146),
                 (.102, -.053), (-.300, -.083), (-.671, -.223)):
        f.add("Anchors", "RecessedShoe", (x, .234, z), (.172, .048, .177), IRON)
        for dx in (-.064, .064):
            f.round("Anchors", "HexBolt", (x + dx, .264, z + .054), .013, .012, BRASS, sides=6)


def radio(f):
    f.add("TuningScale", "ScaleSocket", (-6.24, 1.101, -4.661), (.38, .064, .024), IRON)
    f.add("TuningScale", "IvoryScale", (-6.24, 1.1, -4.647), (.34, .044, .007), PAPER)
    for i in range(11):
        f.add("TuningScale", "Graduation", (-6.394 + i * .029, 1.104, -4.641),
              (.0025, .021 if i % 5 == 0 else .011, .003), WOOD)
    f.add("TuningScale", "Pointer", (-6.22, 1.10, -4.638), (.006, .037, .003), CLOTH)
    for x in (-6.47, -6.03):
        f.add("RadioMounts", "RubberFoot", (x, .797, -4.77), (.12, .026, .15), IRON)
        f.round("RadioMounts", "CoaxJack", (x, .895, -4.941), .025, .027, BRASS, (0, 0, 1))


def instrument(f):
    f.add("Jig", "GroundBase", (-.557, .911, -8.20), (.71, .062, .47), STEEL)
    for z in (-8.37, -8.03):
        f.add("Jig", "SlideRail", (-.56, .960, z), (.60, .041, .044), IRON)
    for x in (-.76, -.40):
        f.add("Vise", "Jaw", (x, 1.045, -8.20), (.092, .14, .35), STEEL)
        f.add("Vise", "SoftJaw", (x + (.051 if x < -.5 else -.051), 1.075, -8.20), (.012, .068, .30), BRASS)
    f.round("Vise", "Spindle", (-.333, .993, -8.20), .028, .19, STEEL, (1, 0, 0))
    f.round("Vise", "THandle", (-.236, .993, -8.20), .014, .25, IRON, (0, 0, 1))
    for z in (-8.323, -8.077):
        f.round("Vise", "HandleCap", (-.236, .993, z), .026, .017, BRASS, (0, 0, 1))


def joinery(f):
    f.add("MarkingGauge", "GaugeFence", (-8.43, .893, 1.28), (.12, .084, .45), WOOD)
    f.add("MarkingGauge", "GaugeBeam", (-8.38, .923, 1.28), (.62, .036, .058), OAK)
    f.round("MarkingGauge", "ThumbScrew", (-8.43, .959, 1.28), .033, .039, BRASS)
    f.round("MarkingGauge", "Scriber", (-8.095, .938, 1.28), .008, .052, STEEL)
    f.add("TrySquare", "Handle", (-8.49, .880, 1.59), (.44, .057, .066), WOOD)
    f.add("TrySquare", "Blade", (-8.275, .878, 1.43), (.047, .022, .33), STEEL)
    for index in range(10):
        f.add("TrySquare", "Scale", (-8.284, .891, 1.293 + index * .026), (.020, .002, .003), IRON)


def court(f):
    f.add("EvidenceTray", "Backing", (-4.917, .863, -4.81), (.60, .047, .51), WOOD)
    for x in (-5.206, -4.628):
        f.add("EvidenceTray", "LippedSide", (x, .912, -4.811), (.031, .071, .517), OAK)
    f.add("EvidenceTray", "RearStop", (-4.917, .912, -5.061), (.55, .071, .035), OAK)
    for x in (-5.062, -4.768):
        f.add("EvidenceFiles", "Folder", (x, .899, -4.829), (.237, .022, .361), CLOTH)
        f.add("EvidenceFiles", "ObservationSheet", (x, .914, -4.812), (.204, .009, .290), PAPER)
        f.add("EvidenceFiles", "Clip", (x, .925, -4.945), (.072, .016, .033), STEEL)
    f.add("EvidenceTray", "Pull", (-4.915, .882, -4.545), (.143, .033, .032), BRASS)


def console(f):
    for x in (7.36, 8.38, 9.40, 10.42, 11.44):
        f.round("Grommets", "DeskGrommet", (x, .784, -24.83), .043, .011, IRON)
        f.round("Grommets", "BrushInsert", (x, .791, -24.83), .032, .005, STEEL)
        f.round("CableRuns", "Cable", (x, .732, -24.937), .011, .205, IRON, (0, 0, 1))
        f.round("CableRuns", "Drop", (x, .851, -25.039), .011, .245, IRON)
        f.add("CableRuns", "StrainRelief", (x, .927, -25.03), (.040, .032, .026), STEEL)
    for x in (7.05, 11.75):
        f.add("RackMounts", "Handle", (x, .546, -24.283), (.13, .025, .044), STEEL)
        f.round("RackMounts", "Lock", (x, .504, -24.288), .016, .025, BRASS, (0, 0, 1))


def greenhouse(f):
    f.round("Manifold", "WaterLine", (10.53, .602, -6.0), .015, 3.96, IRON, (0, 0, 1))
    for i in range(7):
        z = -7.77 + i * .55
        f.round("Manifold", "Clamp", (10.53, .602, z), .024, .04, STEEL, (0, 0, 1))
        f.round("Manifold", "Stanchion", (10.53, .575, z), .012, .063, IRON)
        f.round("DripDrops", "Lead", (10.62, .602, z), .006, .17, IRON, (1, 0, 0))
        f.round("DripDrops", "Emitter", (10.705, .581, z), .012, .038, BLUE)
    f.round("Valve", "ValveBody", (10.53, .608, -4.005), .047, .11, STEEL, (0, 0, 1))
    f.round("Valve", "ValveStem", (10.53, .665, -4.005), .018, .053, BRASS)
    f.add("Valve", "Lever", (10.53, .695, -4.025), (.029, .019, .145), BLUE)


def archaeology(f):
    f.add("SortingTray", "LinedBase", (11.44, 1.022, -7.66), (.70, .036, .383), WOOD)
    for z in (-7.839, -7.481):
        f.add("SortingTray", "WoodEdge", (11.44, 1.052, z), (.70, .049, .023), OAK)
    for x in (11.103, 11.44, 11.777):
        f.add("SortingTray", "Divider", (x, 1.050, -7.66), (.022, .045, .352), OAK)
    f.add("SortingTray", "UnbleachedLiner", (11.265, 1.045, -7.66), (.275, .009, .302), PAPER)
    f.add("SortingTray", "Tag", (11.60, 1.046, -7.55), (.15, .011, .079), PORCELAIN)
    f.round("SampleTools", "BrushHandle", (11.59, 1.062, -7.71), .016, .16, OAK, (1, 0, 0))
    f.round("SampleTools", "Ferrule", (11.685, 1.062, -7.71), .018, .032, BRASS, (1, 0, 0))
    f.add("SampleTools", "BrushBristles", (11.729, 1.060, -7.71), (.057, .024, .029), CLOTH)
    for i in range(12):
        f.add("DatumScale", "AlternatingInterval", (12.05 + i * .032, 1.024, -7.825),
              (.032, .020, .052), IRON if i % 2 else PAPER)


BUILDERS = dict(zip(SCOPES, (telegraph, archive, spiral, radio, instrument, joinery, court,
                           console, greenhouse, archaeology)))


def add_details(code):
    scope, label, title = SCOPES[code]
    geometry = Detail(code, label)
    if not c.objExists(scope):
        raise ValueError(f"Missing formal exhibit node: {scope}")
    BUILDERS[code](geometry)
    root = geometry.finish()
    if code == "002":
        # Keep the cabinets and casing below the existing teaching boards.
        for section in ("CabinetFrame", "Drawers", "Hardware", "IndexHolders", "ArchiveFolders"):
            c.setAttr(f"{root}_{section}.scaleY", .62)
    return root, scope, title
