"""Original teaching models and distinct circulation for curriculum scenes."""

import math

import maya.cmds as c


def table(g, node, x, y, z, w, d, material="wood", apron=True):
    g.box("TableTop", (x, y - .055, z), (w, .11, d), material, node, .022)
    if apron:
        for s in (-1, 1):
            g.box("TableSkirt", (x, y - .16, z + s * (d / 2 - .06)),
                  (w - .12, .13, .06), material, node, .008)
    for s in (-1, 1):
        for t in (-1, 1):
            g.box("TableLeg", (x + s * (w / 2 - .12), (y - .10) / 2, z + t * (d / 2 - .12)),
                  (.085, y - .10, .085), material, node, .008)


def chair(g, node, x, z, material="wood", facing=1):
    for s in (-1, 1):
        for t in (-1, 1):
            g.box("ChairLeg", (x + .215 * s, .225, z + .19 * t), (.04, .45, .04), "steel", node, .006)
        g.box("BackPost", (x + .22 * s, .66, z + .215 * facing), (.038, .43, .04), "steel", node, .006)
    g.box("Seat", (x, .47, z), (.49, .067, .46), material, node, .023)
    g.box("Backrest", (x, .79, z + .226 * facing), (.47, .25, .06), material, node, .025)


def book(g, node, x, y, z, w=.32, cover="red", yaw=0):
    for h, mat, s in ((.008, cover, 1), (.036, "paper", .96), (.063, cover, 1)):
        g.box("BoundVolume", (x, y + h, z), (w * s, .018 if mat == cover else .045, w * .73),
              mat, node, .005, yaw)
    for offset in (-.014, 0, .014):
        g.box("FolioLines", (x, y + .037 + offset, z + w * .365),
              (w * .91, .002, .002), "brass", node)


def screen(g, node, x, y, z, w=.65, mat="digital"):
    g.box("MonitorHousing", (x, y, z), (w, w * .58, .075), "black", node, .018)
    g.face("MonitorImage", (x, y, z + .04), w * .91, w * .49, mat, node)
    g.box("MonitorNeck", (x, y - w * .34, z), (.07, w * .15, .054), "steel", node, .008)
    g.box("MonitorFoot", (x, y - w * .43, z + .045), (w * .49, .024, .18), "black", node, .007)


def computer(g, node, x, y, z):
    screen(g, node, x, y + .28, z - .18)
    g.box("Keyboard", (x, y + .02, z + .19), (.43, .04, .15), "black", node, .01)
    for i in range(11):
        g.box("Keys", (x - .194 + i * .035, y + .042, z + .19), (.027, .008, .119), "steel", node, .002)
    g.oval("Mouse", (x + .32, y + .024, z + .19), (.035, .029, .054), "black", node)


def roof(g, node, x, y, z, w, d, material="tile"):
    ridged = g.mesh("RoofMass", [
        (x + s * w / 2, y + ey, z + ez * d / 2)
        for s in (-1, 1) for ey, ez in [(0, -1), (.45, 0), (0, 1), (-.10, 1), (-.10, -1)]
    ], [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9), (0, 1, 6, 5), (1, 2, 7, 6),
        (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9)], material, node)
    for ix in range(max(8, int(w / .24))):
        xx = x - w * .46 + w * .92 * ix / (max(8, int(w / .24)) - 1)
        for s in (-1, 1):
            g.beam("TileRoll", (xx, y + .49, z), (xx, y + .025, z + s * d / 2), .037, material, node)
    g.beam("Ridge", (x - w / 2, y + .5, z), (x + w / 2, y + .5, z), .067, "wood", node)
    return ridged


def house(g, node, x, z, w, d, h, material="brick"):
    g.box("Plinth", (x, .10, z), (w + .34, .20, d + .52), "stone", node, .035)
    g.box("BackWall", (x, h / 2 + .15, z - d / 2), (w, h, .23), material, node)
    for s in (-1, 1):
        g.box("SideWall", (x + s * (w / 2 - .11), h / 2 + .15, z), (.23, h, d), material, node)
        front = x + s * w * .32
        g.box("FrontWing", (front, h / 2 + .15, z + d / 2), (w * .35, h, .19), material, node)
        g.box("WindowRecess", (front, h * .62, z + d / 2 + .105), (w * .205, h * .39, .05), "black", node)
        for i in range(5):
            g.box("Lattice", (front + (i - 2) * w * .039, h * .62, z + d / 2 + .14),
                  (.041, h * .39, .055), "wood", node)
        for i in range(3):
            g.box("WindowRail", (front, h * (.48 + i * .14), z + d / 2 + .16),
                  (w * .21, .045, .035), "wood", node)
        g.box("DoorJamb", (x + s * w * .145, (h - .2) / 2 + .15, z + d / 2 + .07),
              (.11, h - .2, .16), "wood", node, .01)
    g.box("FrontBeam", (x, h + .1, z + d / 2), (w, .22, .27), "wood", node, .02)
    roof(g, node, x, h + .28, z, w + .43, d + .62)


def vase(g, node, x, y, z, material, scale=1):
    profile = [(0,.01),(0,.114),(.018,.117),(.026,.097),(.07,.123),(.16,.18),(.25,.196),
               (.34,.179),(.42,.13),(.48,.082),(.54,.063),(.60,.07),(.634,.088),(.661,.09),
               (.674,.077),(.667,.059),(.621,.048),(.553,.049),(.50,.061),(.44,.083),
               (.38,.115),(.27,.16),(.16,.149),(.07,.079),(.039,.010)]
    return g.lathe("VesselProfile", (x, y, z), [(a * scale, r * scale) for a, r in profile], material, node, 40)


def cart_wheel(g, node, x, y, z, radius, material="black", spokes=10):
    tire = c.polyTorus(name=g.unique("Tire"), radius=radius * .87, sectionRadius=radius * .13,
                       subdivisionsX=24, subdivisionsY=8, constructionHistory=False)[0]
    c.xform(tire, worldSpace=True, translation=(x, y, z), rotation=(90, 0, 0))
    g.b.assign(tire, material)
    c.parent(tire, node)
    g.tube("Hub", (x, y, z), radius * .16, radius * .40, "steel", node, (90, 0, 0))
    for i in range(spokes):
        a = i * 2 * math.pi / spokes
        g.beam("Spoke", (x, y, z), (x + radius * .8 * math.cos(a), y + radius * .8 * math.sin(a), z),
               radius * .016, "steel", node)


def field_tree(g, node, x, z, h=1.65):
    g.tube("Trunk", (x, h * .31, z), h * .042, h * .61, "wood", node)
    for i in range(5):
        a = i * 2 * math.pi / 5
        dx, dz = math.cos(a) * h * .20, math.sin(a) * h * .20
        g.beam("Branch", (x, h * .43, z), (x + dx, h * .73, z + dz), .027, "wood", node)
        g.oval("Canopy", (x + dx, h * .77, z + dz), (.31*h, .27*h, .28*h), "green", node)
        g.oval("Fruit", (x + dx, h * .58, z + dz), (.06*h, .055*h, .06*h), "orange", node)


def archive_case(g, x, z):
    label = "档案展柜" if g.code == "002" else "法律文献展柜"
    n = g.case("Documents", x, z, 2.55, .82, label, "查看封面、书脊和卷宗，用目录记录出处和版本。")
    for i in range(5):
        book(g, n, x - .87 + i * .43, 1.01, z - .02, .31, ["red", "blue", "wood"][i % 3], (i - 2) * 5)
    return n


def revolution(g):
    d = g.d
    x, z = 4.9, -3.6
    hall = g.feature("MeetingRoom", "历史会议室教学示意", (x, 1.3, z),
                     (5.2, 1.05, 3.6), "查看年代桌椅与会议布置示意，结合教学档案讨论材料之间的关系。")
    table(g, hall, x, .9, z, 4.4, 1.42)
    for a in range(5):
        for s in (-1, 1):
            chair(g, hall, x - 1.79 + a * .91, z + s * 1.12, "wood", s)
        book(g, hall, x + a * .55 - 1.1, .905, z, .27)
    g.frame("MeetingMap", x, 2.21, z - 2.35, 4.8, 2.32, "map", hall)
    street = g.feature("BrickLane", "历史街巷教学示意", (-5.0, 1.42, -6.1),
                       (6.8, 2.9, 2.5), "比较青砖、旧木门窗和街道构造；立面未对应任何特定旧址。")
    for i in range(2):
        house(g, street, -7.0 + i * 3.7, -6.2, 3.35, 2.05, 2.65)
    for a in range(11):
        g.box("LaneSlab", (-8.45 + a * .69, .02, -4.65), (.67, .04, .81), "stone", street, .009)
    archive_case(g, 8.1, 5.1)
    x, z = g.w / 2 - 3.9, -d * .25
    case = g.case("CommunicationAndLight", x, z, 3.15, .92, "油灯、木箱电台与印刷设备",
                  "结构示意展品：观察灯座、灯罩、旋钮、印压装置与支架。")
    for dx in (-1.12, -.72):
        g.lathe("Lamp", (x + dx, 1.01, z), [(0,.10),(.04,.13),(.1,.10),(.15,.06),(.19,.04)], "brass", case)
        g.lathe("Chimney", (x + dx, 1.18, z), [(0,.07),(.08,.073),(.17,.054),(.31,.03),(.34,.035)], "glass", case)
    g.box("Radio", (x - .15, 1.20, z), (.6, .38, .47), "wood", case, .035)
    for j in range(6):
        g.box("SpeakerGrille", (x - .39 + j * .028, 1.23, z + .24), (.014, .20, .02), "black", case)
    for j in range(3):
        g.tube("RadioDial", (x + .08, 1.10 + j * .09, z + .255), .029, .025, "brass", case, (90, 0, 0))
    for s in (-1, 1):
        g.box("PressUpright", (x + 1.02 + s * .23, 1.27, z), (.057, .50, .34), "steel", case, .009)
    g.box("PressBed", (x + 1.02, 1.10, z), (.57, .15, .47), "steel", case)
    g.box("PressPlate", (x + 1.02, 1.30, z), (.46, .065, .39), "black", case)
    g.beam("PressLever", (x + .87, 1.41, z), (x + 1.26, 1.54, z + .19), .026, "wood", case)
    relief = g.feature("MemorialRelief", "纪念浮雕", (0, 1.9, 5.6), (4.8, 3.38, .7),
                       "阅读浮雕中的群像构图，辨别纪念艺术与档案证据。")
    g.box("ReliefBack", (0, 1.66, 5.6), (4.8, 3.32, .30), "brick", relief, .05)
    for i in range(9):
        rx = (i - 4) * .46
        h = 1.2 + .50 * math.sin((i + 1) * math.pi / 10)
        g.oval("ReliefHead", (rx, .8 + h, 5.79), (.145, .166, .072), "bronze", relief)
        g.oval("ReliefBody", (rx, .46 + h, 5.78), (.20, .30, .06), "bronze", relief)
        g.beam("ReliefShoulder", (rx - .11, .57 + h, 5.8), (rx + .21, .31 + h, 5.82), .065, "bronze", relief)
    g.face("ReliefPediment", (0, 3.1, 5.77), 4.2, .70, "hero", relief)
    return 0, 1.8, 5.7


def spirit(g):
    topics = ("伟大建党精神", "井冈山与长征精神", "延安与西柏坡精神",
              "雷锋与两弹一星精神", "新时代精神", "人物故事研习")
    for i, topic in enumerate(topics):
        side = -1 if i % 2 == 0 else 1
        x, z = side * 7.7, -8.5 + (i // 2) * 5.1
        n = g.feature(f"SpiritAlcove{i + 1}", topic, (x, 1.75, z), (3.65, 2.8, 1.2),
                      g.boards[12 + i]["body"])
        mat = ("red", "bronze", "blue")[i // 2]
        g.box("AlcoveStone", (x, .10, z), (3.6, .20, 1.18), "wall", n, .035)
        g.box("AlcoveBack", (x, 1.43, z - .48), (3.5, 2.76, .12), mat, n, .04)
        g.frame("TopicBoard", x, 1.71, z - .38, 2.75, 1.37, f"board_{i+13:02d}", n)
        for s in (-1, 1):
            for k in range(6):
                g.box("AlcoveFin", (x + s * (1.42 + k * .056), 1.53, z - .04),
                      (.032, 2.63, .54 - k * .055), "brass", n, .004)
    sculpture = g.feature("SpiralLantern", "精神谱系光廊", (0, 2.0, -1.4), (3.9, 4.2, 3.9),
                          "通过连续灯片观察六个专题的关系，选择专题形成一条阅读路线。")
    g.tube("StonePlinth", (0, .11, -1.4), 1.91, .22, "wall", sculpture)
    for i in range(21):
        a = i * math.pi * 2 / 21
        x, z = math.cos(a) * 1.35, -1.4 + math.sin(a) * 1.35
        hh = 2.0 + .77 * math.sin(a)
        g.box("SpiralLeaf", (x, hh / 2 + .19, z), (.17, hh, .45), "red", sculpture, .02, 45 - math.degrees(a))
        g.beam("SpiralLight", (x, .26, z), (x, hh + .17, z), .031, "light", sculpture)
    for iz in range(6):
        z = -10.6 + iz * 4.2
        for s in (-1, 1):
            g.box("ArcadePier", (s * 3.1, 1.9, z), (.125, 3.8, .22), "wood", g.room, .01)
            g.collision("ArcadePier", (s * 3.1, 1.9, z), (.125, 3.8, .22))
        g.box("ArcadeCanopy", (0, 3.79, z), (6.31, .15, .22), "wood", g.room, .015)
        g.box("ArcadeLight", (0, 3.69, z), (5.8, .04, .065), "light", g.room)
    return 0, 1.8, -1.4


def traffic_city(g, n, x, y, z, w, d):
    g.box("CityGround", (x, y + .04, z), (w, .08, d), "floor", n, .03)
    g.box("MainRoad", (x, y + .089, z + d * .12), (w * .96, .022, d * .18), "tile", n)
    for i in range(9):
        g.box("LaneDash", (x + w * (i - 4) * .105, y + .102, z + d * .12), (w * .047, .012, .034), "white", n)
    for j in range(2):
        zz = z - d * (.29 + .067 * j)
        g.box("Rail", (x, y + .12, zz), (w * .95, .035, .019), "steel", n)
    for j in range(19):
        g.box("Sleeper", (x + w * (j - 9) * .048, y + .097, z - d * .325), (.047, .018, d * .135), "wood", n)
    for i, height in enumerate((.55, .88, .49, .77, 1.08, .63, .86)):
        xx = x + w * (i - 3) * .126
        zz = z - .10 * d + (i % 2) * .047
        g.box("TowerMass", (xx, y + .08 + height / 2, zz), (w * .083, height, d * .14), ["white", "blue", "steel"][i % 3], n, .02)
        for k in range(int(height / .07)):
            g.box("TowerFloor", (xx, y + .14 + k * .064, zz + d * .071), (w * .075, .020, .019), "river", n)
        g.box("Penthouse", (xx, y + .10 + height, zz), (w * .054, .09, d * .075), "light", n, .009)
    for i in range(4):
        g.box("ModernTraffic", (x + w * (i - 1.5) * .21, y + .16, z + d * .138), (.23, .11, .11), ["white", "orange"][i % 2], n, .025)


def reform(g):
    x, z = -6.2, -4.8
    n = g.feature("PeriodHome", "年代家庭生活复原示意", (x, 1.42, z), (6.7, 1.55, 3.25),
                  "找出收音机、电视、座机、缝纫机和年代家具，比较其在家庭生活中的用途。")
    g.box("ParlorFloor", (x, .045, z), (6.7, .09, 3.25), "wood", n, .021)
    g.frame("ParlorTimeline", x, 2.2, z - 1.7, 5.9, 2.3, "timeline", n)
    table(g, n, x, .79, z, 3.4, .82)
    for s in (-1, 1):
        chair(g, n, x + 2.3 * s, z, "red")
    g.box("TVHousing", (x - .95, 1.12, z), (1.04, .65, .56), "wood", n, .079)
    g.box("CRTBezel", (x - 1.06, 1.14, z + .281), (.72, .50, .075), "black", n, .043)
    g.oval("CRTGlass", (x - 1.06, 1.14, z + .312), (.31, .195, .037), "steel", n)
    for j in range(7):
        g.box("TVGrille", (x - .60, .95 + j * .026, z + .292), (.128, .012, .012), "black", n)
    for j in range(2):
        g.tube("TVTuner", (x - .61, 1.27 + j * .10, z + .315), .035, .035, "steel", n, (90, 0, 0))
    g.box("RadioCabinet", (x - .06, .98, z), (.60, .38, .26), "wood", n, .021)
    for i in range(16):
        g.box("RadioGrille", (x - .31 + i * .028, .95, z + .136), (.015, .142, .014), "brass", n)
    g.beam("RadioAntenna", (x + .13, 1.14, z), (x + .33, 1.51, z), .012, "steel", n)
    g.box("PhoneBase", (x + .65, .87, z + .12), (.52, .16, .40), "red", n, .035)
    g.tube("RotaryDial", (x + .65, .962, z + .14), .133, .022, "steel", n)
    for i in range(10):
        a = i * math.pi / 5
        g.tube("DialSocket", (x + .65 + .103 * math.cos(a), .976, z + .14 + .103 * math.sin(a)), .018, .009, "black", n)
    for s in (-1, 1):
        g.oval("HandsetReceiver", (x + .65 + s * .18, .987, z - .05), (.085, .057, .078), "red", n)
    g.beam("HandsetGrip", (x + .45, 1.00, z - .05), (x + .85, 1.00, z - .05), .046, "red", n)
    n = g.feature("TreadleSewing", "脚踏缝纫机", (-6.0, 1.27, 1.5), (2.35, 1.55, 1),
                  "观察机头、飞轮、传动带与脚踏，描述踩踏如何带动针杆。")
    table(g, n, -6, .80, 1.5, 1.95, .77)
    g.box("SewingBase", (-6, .835, 1.5), (1.1, .08, .34), "black", n, .04)
    g.oval("SewingArm", (-6.02, 1.24, 1.5), (.48, .117, .128), "black", n)
    g.oval("SewingColumn", (-5.62, 1.066, 1.5), (.14, .25, .13), "black", n)
    cart_wheel(g, n, -5.51, 1.16, 1.62, .216, "black", 7)
    g.beam("DriveBelt", (-5.51, .96, 1.62), (-5.51, .26, 1.62), .021, "black", n)
    g.beam("Needle", (-6.40, 1.22, 1.5), (-6.40, .857, 1.5), .009, "steel", n)
    g.box("Treadle", (-5.98, .15, 1.5), (.6, .06, .40), "black", n, .026)
    n = g.feature("Bicycle", "链传动自行车", (0, .9, 2.9), (2.4, 1.4, .72),
                  "寻找链轮、脚踏、前叉和车架，比较两轮接地点与骑行重心。")
    for xx in (-.72, .72):
        cart_wheel(g, n, xx, .38, 2.9, .38)
    points = [(-.72,.38,2.9),(-.18,.87,2.9),(-.01,.40,2.9),(.54,.83,2.9),(.72,.38,2.9)]
    for a, b in ((0, 1), (0, 2), (1, 2), (1, 3), (2, 3), (3, 4)):
        g.beam("FrameTube", points[a], points[b], .026, "blue", n)
    g.beam("HandleStem", points[3], (.50, 1.12, 2.9), .029, "steel", n)
    g.beam("HandleBar", (.50, 1.13, 2.63), (.50, 1.13, 3.17), .022, "steel", n)
    g.box("Saddle", (-.19, 1.00, 2.9), (.27, .06, .16), "black", n, .025)
    g.tube("ChainRing", (-.01, .4, 3), .112, .033, "black", n, (90, 0, 0))
    for s in (-1, 1):
        g.beam("ChainRun", (-.71, .40 + s * .045, 3), (-.01, .40 + s * .11, 3), .012, "steel", n)
    x, z = g.w / 2 - 3.9, -g.d * .25
    n = g.feature("IndustrialWorkcell", "制造工位示意", (x, 1.45, z), (3.4, 2.1, 2.75),
                  "用材料上料、设备加工、尺寸检测和产出整理生产链条。")
    table(g, n, x, .94, z, 3.2, 2.0, "steel")
    for s in (-1, 1):
        g.box("MachineTower", (x + s * .93, 1.62, z), (.32, 1.35, .72), "steel", n, .038)
    g.box("SafetyHeader", (x, 2.19, z), (2.2, .34, .72), "blue", n, .035)
    g.tube("MachineSpindle", (x, 1.72, z), .145, .58, "steel", n)
    g.box("ToolingTray", (x, 1.04, z), (1.2, .15, .79), "black", n, .026)
    screen(g, n, x + 1.27, 1.37, z + .54, .48)
    n = g.feature("FutureCity", "铁路公路与城市沙盘", (6.8, 1.55, 5.4), (6.3, 2.2, 3.6),
                  "辨别铁路、公路、公共设施和现代建筑，比较城市服务如何覆盖不同街区。")
    table(g, n, 6.8, .88, 5.4, 6.22, 3.47, "wall")
    traffic_city(g, n, 6.8, .88, 5.4, 6.11, 3.37)
    return 6.8, 1.55, 5.4


def build_theme(g):
    builders = {"002": revolution, "003": spirit, "004": reform}
    if g.code not in builders:
        from curriculum_theme_specialties import SPECIALTIES
        builders.update(SPECIALTIES)
    return builders[g.code](g)
