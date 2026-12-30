"""Editable architectural work and teaching objects for the 001 master."""

from math import cos, pi, sin
from pathlib import Path

import maya.cmds as c
import maya.api.OpenMaya as om

from advanced_motion_geometry import bounds, short
from build_final_report_helpers import aim_camera

STONE = ("Stone", (.58, .51, .40), 0)
OAK = ("Oak", (.28, .155, .086), 0)
BRASS = ("Brass", (.50, .33, .15), .76)
IVORY = ("Ivory", (.76, .71, .61), 0)
RED = ("Red", (.31, .058, .071), 0)
INK = ("Black", (.055, .06, .066), 0)
PAPER = ("Paper", (.76, .67, .50), 0)
GLASS = ("Glass001", (.70, .85, .86), 0)
GLOW = ("Light", (.88, .76, .52), 0, .46)

GALLERIES = (
    ("entry", "入口序厅", (0, 15.8), (0, 2.4, 24.2), (0, 3.1, 17.9)),
    ("theme", "中央主题展厅", (0, -22), (2.8, 2.5, -19.8), (0, 1.5, -25.9)),
    ("founding", "建党历史展厅", (6.3, 4.1), (5.15, 2.3, 9.15), (9.0, 1.4, 4.6)),
    ("revolution", "革命历程展厅", (-6.2, 4.1), (-5.15, 2.2, 9.15), (-9.0, 1.4, 4.6)),
    ("construction", "建设历程展厅", (-6.2, -12.5), (-5.1, 2.35, -6.8), (-7.8, 1.35, -13.4)),
    ("new-era", "新时代成就展厅", (7, -21.7), (4.0, 2.25, -20.4), (10.2, 1.5, -27.0)),
    ("theatre", "沉浸式教学厅", (6.2, -32.5), (4.9, 2.3, -29.7), (6.7, 2.5, -40.0)),
    ("study", "专题学习区", (-4.25, -32.1), (-3.2, 2.3, -31.3), (-7.3, 1.45, -37.2)),
    ("interactive", "互动体验区", (6.2, -12.5), (6.7, 2.3, -10.5), (6.7, 1.52, -16.6)),
)

# Captions describe the teaching model's structure without attributing it to a real artifact.
COLLECTION = (
    ("thread-book", "线装书装帧", "book", "founding", (9.8, 1.06, 7.8), "观察穿线孔、书衣与书芯。"),
    ("inkstone", "砚台与墨条", "ink", "founding", (10.4, 1.06, 6.6), "观察蓄墨区与研磨区的位置。"),
    ("file-envelope", "棉绳档案袋", "folder", "founding", (10.1, 1.06, 5.4), "观察封口、绳扣与档案编号位置。"),
    ("folded-letter", "折叠书信", "letter", "founding", (10.0, 1.06, 4.2), "观察折线和纸层，模型没有真实信件内容。"),
    ("typeset-sheet", "铅印版式报张", "paper", "founding", (9.9, 1.06, 3.0), "辨认标题区、栏与版心。"),
    ("seal", "印章与印盒", "seal", "founding", (10.1, 1.06, 1.8), "比较印面和握持结构。"),
    ("lantern", "罩式煤油灯", "lamp", "revolution", (-9.9, 1.06, 7.8), "辨认储油座、灯芯罩和提梁。"),
    ("field-phone", "有线通信话机", "phone", "revolution", (-10.0, 1.06, 6.6), "识别听筒、线缆及控制面板。"),
    ("telegraph", "电报码发报器", "telegraph", "revolution", (-10.0, 1.06, 5.4), "观察触点和手动按键结构。"),
    ("field-case", "便携资料箱", "case", "revolution", (-10.0, 1.06, 4.2), "检查箱体护角、提手和搭扣。"),
    ("compass", "圆盘指北针", "compass", "revolution", (-10.0, 1.06, 3), "辨认指针、刻度与瞄准线。"),
    ("roller-press", "手摇滚筒印刷机", "press", "revolution", (-10.0, 1.06, 1.8), "观察进纸台、滚筒、压印路径和手轮。"),
    ("wood-plane", "木工刨", "plane", "construction", (-10.0, 1.06, -6.4), "观察刃口、排屑口与推柄。"),
    ("cloth-shuttle", "织布梭与线轴", "shuttle", "construction", (-10.0, 1.06, -7.6), "观察线轴与梭尖的形状差异。"),
    ("irrigation", "手动提水泵", "pump", "construction", (-10.0, 1.06, -8.8), "辨别泵筒、出水弯管和手动杠杆。"),
    ("railcar", "轨道货运车辆", "rail", "construction", (-10.0, 1.06, -10), "检查轮缘、轴距与双轨的位置关系。"),
    ("gantry", "门式起重机", "crane", "construction", (-10.0, 1.06, -11.2), "观察横梁、小车和吊具的运动方向。"),
    ("farm-ridge", "田垄与渠系", "terrain", "construction", (-10.0, 1.06, -12.4), "比较田垄方向与渠系连通。"),
    ("bridge", "桥梁结构模型", "bridge", "new-era", (9.8, 1.06, -20.6), "比较桥面、支承和桥下净空。"),
    ("urban-block", "公共交通街区", "city", "new-era", (9.8, 1.06, -21.8), "观察站点和步行网络。"),
    ("wind-power", "风力发电机组", "wind", "new-era", (9.8, 1.06, -23), "观察塔筒、机舱和转子轴线。"),
    ("solar-array", "光伏支架", "solar", "new-era", (9.8, 1.06, -24.2), "观察板面倾角与安装支架。"),
    ("water-gauge", "水位观测尺", "gauge", "new-era", (9.8, 1.06, -25.4), "按水面高度读刻度，模型未标真实水域。"),
    ("meeting-room", "会议空间缩比示意", "meeting", "study", (-9.5, 1.06, -34.1), "比较桌椅间距和相对位置。"),
    ("timber-hall", "砖木建筑开间", "hall", "study", (-9.5, 1.06, -35.4), "辨认台基、柱间与出檐。"),
    ("city-section", "街区剖面模型", "house", "study", (-9.5, 1.06, -36.7), "比较临街立面、楼板与内部空间。"),
    ("map", "河谷分层沙盘", "map", "study", (-9.5, 1.06, -38), "对照立体层级和河谷落差。"),
    ("hand-radio", "手提收音机", "radio", "interactive", (10,1.06,-6.4), "比较调谐窗、音量旋钮与扬声器的位置。"),
    ("type-tray", "活字排版盘", "type", "interactive", (10,1.06,-7.6), "观察字粒在边框内的排布方式。"),
    ("projector", "胶片放映机", "projector", "interactive", (10,1.06,-8.8), "观察供片、片门与放映镜头。"),
    ("stopwatch", "机械计秒仪", "timer", "interactive", (10,1.06,-10), "识别指针、刻度与上方按键。"),
    ("weather-box", "百叶观测箱", "weather", "interactive", (10,1.06,-11.2), "观察百叶进风和遮蔽直射光的布局。"),
    ("ballot-box", "投票箱结构", "ballot", "interactive", (10,1.06,-12.4), "比较投入口和有锁箱门的结构。"),
    ("globe", "地球仪支架", "globe", "new-era", (-9.8,1.06,-20.4), "辨认转轴与经纬结构。"),
    ("sluice", "平板闸门模型", "sluice", "new-era", (-9.8,1.06,-21.6), "比较螺杆、闸板和滑槽。"),
    ("tunnel", "拱形隧道断面", "tunnel", "new-era", (-9.8,1.06,-22.8), "观察拱形衬砌与轨道断面。"),
    ("ladder-signal", "铁路信号立柱", "signal", "new-era", (-9.8,1.06,-24), "观察信号灯组和检修梯。"),
    ("weighing-scale", "杆秤与砝码", "scale", "new-era", (-9.8,1.06,-25.2), "在平衡结构中区分支点、刻度与砝码。"),
    ("street-clock", "公共场所壁钟", "clock", "new-era", (-9.8,1.06,-26.4), "比较表盘与指针轴的位置。"),
    ("school-desk", "可掀式课桌", "desk", "new-era", (-9.8,1.06,-27.6), "观察储物腔、翻板和铰链。"),
)


def group(name, parent):
    return c.group(empty=True, name=name, parent=parent)


def style(exhibit, node, material):
    sg = exhibit.material(*material)
    if material == GLASS:
        shader = c.listConnections(sg + ".surfaceShader", source=True, destination=False)[0]
        c.setAttr(shader + ".transparency", .76, .82, .84, type="double3")
    c.sets(c.listRelatives(node, shapes=True, fullPath=True), edit=True, forceElement=sg)


def build_object(exhibit, key, kind, parent, position):
    root = group("PH_Exhibit_" + key.replace("-", "_"), parent)

    def part(name, pos, size, mat, angle=0):
        node = exhibit.solid(name, root, pos, size, mat)
        if mat == GLASS:
            style(exhibit, node, GLASS)
        if angle:
            c.rotate(0, 0, angle, node, relative=True)
        return node

    def round_part(name, pos, radius, height, mat, axis=(0, 1, 0), sides=20):
        exhibit.index += 1
        node = c.polyCylinder(name=f"PH_{name}_{exhibit.index}", radius=radius, height=height, axis=axis,
                              subdivisionsX=sides, constructionHistory=False)[0]
        c.xform(node, worldSpace=True, translation=pos)
        style(exhibit, node, mat)
        return c.parent(node, root)[0]

    def rail(name, start, end, radius, mat):
        from maya.api.OpenMaya import MVector
        direction = MVector(end) - MVector(start)
        midpoint = [(a+b)/2 for a, b in zip(start, end)]
        return round_part(name, midpoint, radius, direction.length(), mat, tuple(direction.normal()), 10)

    def base(size=(.74, .055, .42), mat=OAK):
        part("Support", (0, size[1]/2, 0), size, mat)

    if kind in {"book", "folder", "letter", "paper"}:
        if kind == "book":
            for i in range(6):
                part("Gathering", (0, .018+i*.008, 0), (.48, .007, .32), PAPER)
            for y in (.009, .071):
                part("BookCover", (-.006, y, 0), (.50, .012, .34), RED)
            for z in (-.125, -.04, .04, .125):
                rail("Binding", (-.238, .015, z), (-.238, .078, z), .005, IVORY)
        elif kind == "folder":
            part("FolderBody", (0, .04, 0), (.54, .06, .34), PAPER)
            part("FolderFold", (0, .077, -.111), (.53, .017, .109), IVORY)
            for z in (-.08, .034):
                round_part("CordButton", (0, .089, z), .030, .012, RED)
            rail("CottonCord", (0, .096, -.08), (0, .096, .034), .005, OAK)
        elif kind == "letter":
            for i, (w, z) in enumerate(((.33, .04), (.38, -.022), (.26, -.09))):
                part("FoldedPaper", (i*.055-.05, .019+i*.012, z), (w, .010, .22), PAPER, i*5)
                for x in (-.08, -.028, .03):
                    part("WritingRule", (i*.055+x, .025+i*.012, z), (.003, .002, .13), OAK)
        else:
            part("FoldedNewsSheet", (0, .015, 0), (.52, .012, .37), PAPER)
            part("MastheadRule", (0, .025, -.145), (.41, .002, .035), INK)
            for x in (-.14, 0, .14):
                for j in range(7):
                    part("ColumnRule", (x, .024, -.095+j*.031), (.109, .002, .007), INK)
    elif kind in {"ink", "seal", "compass", "gauge"}:
        if kind == "ink":
            base((.55, .05, .30), INK)
            part("InkReservoir", (-.11, .051, -.014), (.23, .034, .15), RED)
            part("InkStick", (.152, .082, .042), (.055, .048, .22), INK)
            rail("BrushHandle", (-.18, .10, .13), (.20, .112, .07), .013, OAK)
        elif kind == "seal":
            base((.49, .09, .28), RED)
            round_part("SealHead", (-.098, .12, 0), .081, .08, BRASS)
            round_part("TurnedGrip", (-.098, .218, 0), .047, .15, OAK)
            round_part("InkPan", (.124, .109, 0), .077, .027, PAPER)
            round_part("PigmentPad", (.124, .123, 0), .060, .012, RED)
        elif kind == "compass":
            round_part("CompassHousing", (0, .047, 0), .198, .066, BRASS)
            round_part("Dial", (0, .085, 0), .169, .014, IVORY)
            for index in range(16):
                theta = index*pi/8
                round_part("DialMark", (.147*cos(theta), .099, .147*sin(theta)), .006, .012, INK, sides=8)
            rail("NorthNeedle", (0,.10,0), (0,.10,-.13), .013, RED)
            rail("SouthNeedle", (0,.10,0), (0,.10,.13), .013, INK)
        else:
            base((.42,.06,.33), STONE)
            part("GaugeBar", (0,.34,0), (.083,.56,.08), IVORY)
            for j in range(9):
                part("GaugeGraduation", (.018,.10+j*.055,.043), (.040,.009,.006), RED if j%2 else INK)
    elif kind in {"lamp", "phone", "telegraph", "case", "press", "plane", "shuttle", "pump"}:
        if kind == "lamp":
            round_part("FuelReservoir", (0,.085,0), .15,.13,BRASS)
            round_part("Burner", (0,.185,0), .074,.08,INK)
            round_part("GlassChimney", (0,.33,0), .088,.25,GLASS)
            round_part("VentCap", (0,.467,0), .098,.055,BRASS)
            for x in (-.123,.123):
                rail("Guard", (x,.14,0), (x*.78,.48,0), .016, INK)
            rail("Handle", (-.10,.512,0), (.10,.512,0), .014, INK)
        elif kind == "phone":
            base((.56,.17,.31))
            part("ReceiverBridge", (0,.225,0), (.43,.047,.07), INK)
            for x in (-.172,.172):
                round_part("ReceiverCup", (x,.225,0), .065,.079,INK)
            for x in (-.075,.005,.085):
                round_part("Connector", (x,.061,.165), .022,.027,BRASS,(0,0,1))
        elif kind == "telegraph":
            base((.52,.065,.32))
            for x in (-.146,.146):
                round_part("Terminal", (x,.103,0), .032,.072,BRASS)
            node = part("KeyLever", (.015,.128,0), (.353,.029,.047), BRASS, -7)
            round_part("InsulatedHandle", (.155,.121,0), .051,.043,INK)
            c.rename(node, "PH_TelegraphLever")
        elif kind == "case":
            part("CaseBody", (0,.153,0), (.47,.30,.27), OAK)
            part("CaseLid", (0,.309,0), (.48,.045,.28), OAK)
            for x in (-.182,.182):
                part("ProtectiveBand", (x,.17,.14), (.04,.30,.013), BRASS)
                part("CaseLatch", (x,.259,.159), (.056,.086,.020), INK)
            rail("CaseHandle", (-.106,.358,0), (.106,.358,0), .016, INK)
        elif kind == "press":
            base((.83,.08,.56), INK)
            for x in (-.34,.34):
                part("PressSide", (x,.243,-.042), (.075,.34,.45), OAK)
            for y in (.206,.336):
                round_part("InkRoller", (0,y,-.029), .063,.61,INK,(1,0,0))
            part("PressBed", (0,.141,.123), (.59,.028,.36), BRASS)
            round_part("PressWheel", (.43,.336,-.029), .137,.031,BRASS,(1,0,0))
            rail("CrankGrip", (.44,.43,.04), (.57,.43,.04), .021, INK)
        elif kind == "plane":
            base((.51,.11,.18))
            part("CuttingIron", (.014,.135,0), (.16,.035,.13), INK, 28)
            round_part("FrontKnob", (-.161,.142,0), .032,.069,OAK)
            part("RearGrip", (.18,.159,0), (.065,.12,.057), OAK, -12)
        elif kind == "shuttle":
            for z in (-.08,.08):
                part("ShuttleCheek", (0,.08,z), (.55,.085,.049), OAK)
            for x in (-.269,.269):
                part("ShuttleTip", (x,.08,0), (.054,.077,.206), BRASS)
            round_part("ThreadBobbin", (0,.086,0), .052,.29,PAPER,(1,0,0))
        else:
            base((.47,.07,.33), STONE)
            round_part("PumpCylinder", (0,.247,0), .086,.37,INK)
            rail("Outlet", (0,.33,0), (.25,.33,0), .041, INK)
            rail("OutletDown", (.25,.33,0), (.25,.263,0), .041, INK)
            rail("PumpLever", (-.32,.48,0), (.11,.40,0), .025, BRASS)
    elif kind in {"rail", "crane", "terrain", "bridge", "city", "wind", "solar", "meeting", "hall", "house", "map"}:
        base((.86,.09,.58), STONE)
        if kind == "rail":
            for z in (-.13,.13):
                rail("RunningRail", (-.39,.11,z), (.39,.11,z), .015, INK)
                for x in (-.236,.236):
                    round_part("FlangedWheel", (x,.16,z), .051,.035,INK,(0,0,1))
            part("WagonPlatform", (0,.226,0), (.63,.063,.35), OAK)
            for z in (-.16,.16):
                part("WagonSide", (0,.31,z), (.63,.13,.036), RED)
        elif kind == "crane":
            for x in (-.30,.30):
                for z in (-.16,.16):
                    part("GantryLeg", (x,.30,z), (.052,.43,.047), BRASS)
                rail("CrossBrace",(x,.14,-.15),(x,.46,.15),.013,INK)
            for z in (-.17,.17):
                part("BridgeBeam",(0,.517,z),(.73,.072,.06), BRASS)
            part("HoistCarriage",(0,.51,0),(.15,.074,.39),INK)
            rail("HoistCable",(0,.48,0),(0,.24,0),.008,INK)
            part("HookLoad",(0,.224,0),(.096,.065,.10),RED)
        elif kind in {"terrain","map"}:
            for j in range(6):
                height=(.038+j*.022) if kind=="map" else (.043 + .005*(j%2))
                part("ContourBench",(j*.105-.30,.089+height/2,-.028),
                     (.094,height,.41-j*.018), OAK if j%2 else IVORY)
            part("WaterChannel",(.30,.098,0),(.052,.02,.51),("Blue",(.11,.28,.35),0))
            part("Footbridge",(.30,.165,.10),(.17,.024,.075),BRASS)
        elif kind == "bridge":
            for x in (-.255,.255):
                part("BridgePier",(x,.201,0),(.10,.223,.23),IVORY)
            part("Deck",(0,.35,0),(.77,.066,.22),OAK)
            for z in (-.108,.108):
                rail("Handrail",(-.365,.42,z),(.365,.42,z),.011,BRASS)
                for x in (-.33,-.16,0,.16,.33):
                    rail("DeckPost",(x,.37,z),(x,.42,z),.009,BRASS)
        elif kind == "city":
            part("TransitStreet",(0,.102,0),(.84,.018,.135),INK)
            part("TransitShelter",(0,.22,.128),(.31,.04,.12),IVORY)
            for x in (-.12,.12):
                rail("ShelterPost",(x,.11,.13),(x,.21,.13),.012,INK)
            for i,(x,z,w,h) in enumerate(((-.26,-.14,.12,.27),(-.07,-.15,.16,.33),(.18,-.157,.24,.22),(.312,.14,.14,.19))):
                part("UrbanBuilding",(x,.09+h/2,z),(w,h,.112), IVORY if i%2 else STONE)
                for j in range(3):
                    part("WindowBand",(x,.125+j*h/4,z+.057),(w*.81,.023,.006),INK)
        elif kind == "wind":
            round_part("Tower",(0,.32,0),.054,.46,IVORY)
            part("Nacelle",(0,.559,0),(.16,.075,.105),OAK)
            round_part("RotorHub",(0,.557,.072),.051,.047,BRASS,(0,0,1))
            for j in range(3):
                part("RotorBlade",(.119*cos(j*2*pi/3),.557+.119*sin(j*2*pi/3),.08),
                     (.217,.032,.022),IVORY,j*120)
        elif kind == "solar":
            for x in (-.27,0,.27):
                rail("PanelBrace",(x,.09,-.16),(x,.37,.15),.022,BRASS)
            for i in range(4):
                node=part("SolarPanel",(i*.178-.267,.35,.06),(.161,.032,.34),("Blue",(.058,.14,.24),0))
                c.rotate(27,0,0,node,relative=True)
        elif kind == "meeting":
            part("MeetingTable",(0,.195,0),(.53,.037,.227),OAK)
            for x in (-.206,.206):
                for z in (-.071,.071):
                    rail("TableLeg",(x,.09,z),(x,.18,z),.014,INK)
            for x in (-.184,0,.184):
                for z in (-.178,.178):
                    part("ChairSeat",(x,.148,z),(.094,.030,.077), RED)
                    part("ChairBack",(x,.193,z+.031*(1 if z>0 else -1)),(.094,.087,.019),OAK)
        else:
            for x in (-.309,0,.309):
                for z in (-.163,.163):
                    round_part("BuildingColumn",(x,.248,z),.023,.317,OAK)
            if kind == "house":
                part("SectionFloor",(0,.293,0),(.665,.024,.342),IVORY)
                part("BackWall",(0,.257,-.17),(.665,.335,.026),STONE)
            for z in (-.094,.094):
                node=part("PitchedRoof",(0,.425,z),(.77,.041,.237),RED)
                c.rotate(24 if z>0 else -24,0,0,node,relative=True)
    elif kind in {"radio","type","projector","timer","weather","ballot","globe","sluice","tunnel","signal","scale","clock","desk"}:
        base((.70,.062,.50))
        if kind == "radio":
            part("RadioShell",(0,.224,0),(.54,.326,.21),IVORY)
            part("TuningGlass",(-.115,.325,.109),(.241,.054,.014),INK)
            for i in range(8):
                part("SpeakerSlat",(-.095,.121+i*.018,.110),(.22,.005,.013),OAK)
            round_part("VolumeDial",(.169,.184,.132),.046,.033,INK,(0,0,1))
            rail("Antenna",(.16,.372,-.06),(.31,.55,-.06),.009,BRASS)
        elif kind == "type":
            part("SettingTray",(0,.078,0),(.56,.042,.35),OAK)
            for z in (-.161,.161):
                part("TrayChase",(0,.13,z),(.54,.058,.018),INK)
            for x in (-.26,.26):
                part("TrayChase",(x,.13,0),(.018,.058,.33),INK)
            for row in range(3):
                for col in range(9-row):
                    part("MovableType",(-.205+col*.048,.13,-.09+row*.085),(.038,.050,.060),BRASS)
        elif kind == "projector":
            part("ProjectorBody",(0,.199,0),(.32,.266,.35),INK)
            for x,y,radius in ((-.11,.455,.098),(.096,.445,.084)):
                round_part("FilmReel",(x,y,.026),radius,.023,BRASS,(0,0,1))
                round_part("ReelHub",(x,y,.044),.031,.025,INK,(0,0,1))
            round_part("ProjectionLens",(.03,.209,.195),.055,.14,BRASS,(0,0,1))
            round_part("LensGlass",(.03,.209,.268),.039,.007,GLASS,(0,0,1))
        elif kind in {"timer","clock"}:
            radius=.15 if kind=="timer" else .235
            dial_y=radius+.085
            round_part("DialCase",(0,dial_y,0),radius,.085,BRASS,(0,0,1),32)
            round_part("DialFace",(0,dial_y,.049),radius*.89,.017,IVORY,(0,0,1),32)
            for j in range(12):
                a=j*pi/6
                round_part("DialIndex",(radius*.75*cos(a),dial_y+radius*.75*sin(a),.060),
                           .006,.008,INK,(0,0,1),8)
            rail("Indicator",(0,dial_y,.071),(radius*.52,dial_y+radius*.46,.071),.009,RED)
            if kind=="timer":
                round_part("StartCrown",(0,2*radius+.114,0),.028,.061,INK)
            else:
                rail("HourIndicator",(0,dial_y,.076),(-radius*.50,dial_y,.076),.012,INK)
        elif kind == "weather":
            for x in (-.19,.19):
                for z in (-.13,.13):
                    part("InstrumentStand",(x,.157,z),(.033,.19,.039),OAK)
            for j in range(7):
                slat=part("VentLouver",(0,.25+j*.033,.13),(.43,.026,.062),IVORY)
                c.rotate(30,0,0,slat,relative=True)
            part("RoofOverhang",(0,.51,0),(.48,.057,.39),IVORY)
        elif kind == "ballot":
            part("Container",(0,.216,0),(.49,.30,.33),OAK)
            for z in (-.118,.118):
                part("SplitCover",(0,.385,z),(.50,.047,.202),IVORY)
            part("LockPlate",(0,.280,.176),(.076,.086,.014),BRASS)
            round_part("DoorLock",(0,.274,.186),.014,.015,INK,(0,0,1))
        elif kind == "globe":
            rail("PolarAxis",(-.115,.12,0),(.10,.57,0),.019,BRASS)
            sphere=exhibit.solid("SphereOfLatitude",root,(0,.34,0),(.36,.36,.36),("Blue",(.11,.26,.32),0),"sphere")
            for y in (.25,.34,.43):
                radius=.182 if y==.34 else .155
                band=c.polyTorus(name="LatitudeBand",radius=radius,sectionRadius=.004,
                                  subdivisionsX=24,subdivisionsY=6,constructionHistory=False)[0]
                c.xform(band,ws=True,t=(0,y,0))
                style(exhibit,band,BRASS)
                c.parent(band,root)
        elif kind == "sluice":
            for x in (-.22,.22):
                part("GuideChannel",(x,.31,0),(.063,.51,.12),STONE)
            part("SlidingGate",(0,.17,0),(.40,.21,.042),INK)
            part("GateHeadstock",(0,.557,0),(.52,.043,.15),BRASS)
            rail("LeadScrew",(0,.27,0),(0,.63,0),.018,BRASS)
            round_part("Handwheel",(0,.624,0),.094,.025,INK)
        elif kind == "tunnel":
            for j in range(9):
                theta=j*pi/8
                part("LiningSegment",(.247*cos(theta),.15+.247*sin(theta),0),(.111,.091,.33),IVORY,j*22.5)
            for x in (-.065,.065):
                rail("TunnelRail",(x,.103,-.22),(x,.103,.22),.012,INK)
        elif kind == "signal":
            rail("SignalMast",(0,.056,0),(0,.60,0),.022,BRASS)
            part("SignalHead",(0,.55,.01),(.15,.223,.083),INK)
            for y,mat in ((.613,RED),(.548,GLOW),(.487,("Green",(.08,.32,.19),0))):
                round_part("SignalLens",(0,y,.062),.031,.021,mat,(0,0,1))
            for j in range(5):
                rail("ServiceRung",(-.09,.14+j*.07,-.036),(-.01,.14+j*.07,-.036),.007,BRASS)
        elif kind == "scale":
            rail("Stand",(0,.059,0),(0,.40,0),.024,BRASS)
            rail("BalanceArm",(-.28,.33,0),(.28,.36,0),.017,INK)
            for x,y in ((-.24,.330),(.23,.36)):
                rail("LoadCord",(x,y,0),(x,.18,0),.008,BRASS)
            round_part("LoadingPan",(-.24,.174,0),.087,.028,BRASS)
            round_part("CalibrationWeight",(.23,.154,0),.034,.074,INK)
        else:
            for x in (-.215,.215):
                part("StructureLeg",(x,.166,0),(.034,.24,.25),OAK)
            part("BookBox",(0,.284,0),(.48,.095,.28),OAK)
            lid=part("HingedLid",(0,.368,-.042),(.51,.029,.31),IVORY)
            c.rotate(23,0,0,lid,relative=True)
            rail("PianoHinge",(-.219,.314,-.143),(.219,.314,-.143),.011,BRASS)
    else:
        raise ValueError(kind)
    c.xform(root, translation=position, worldSpace=True)
    return root


def expand(exhibit, sign_path):
    wall = exhibit.lookup("GRP_WALLS")
    floor = exhibit.lookup("GRP_FLOOR")
    roof = exhibit.lookup("GRP_CEILING")
    furniture = exhibit.lookup("GRP_EXHIBITION")
    lighting = exhibit.lookup("GRP_LIGHTS")
    c.delete([exhibit.lookup(name) for name in ("ARCH_North", "TRIM_North_1", "TRIM_North1")])
    colliders = []
    assets = {}

    def parts(name, scene_group, pieces):
        root = group(name, scene_group)
        for label, pos, size, mat in pieces:
            node = exhibit.solid(label, root, pos, size, mat)
            if mat == GLASS:
                style(exhibit, node, GLASS)
        return root

    def barrier(label, pos, size):
        exhibit.solid(label, wall, pos, size, STONE)
        colliders.append({"name": "COL_" + label, "position": pos, "size": size})

    extension = group("PH_NorthAnnex", floor)
    exhibit.solid("AnnexFloorBacking",extension,(0,-.10,-30),(24,.185,24),IVORY)
    for z in (-22, -30, -38):
        for x in (-8, 0, 8):
            exhibit.solid("AnnexFloorJoint", extension, (x, -.07, z), (7.993,.14,7.993),
                          IVORY if x == 0 else STONE)
    for x in (-11.875, 11.875):
        barrier(f"AnnexSide{str(x).replace('-','W')}".replace(".",""), (x, 2.7, -30), (.25, 5.4, 24))
    barrier("AnnexEnd", (0, 2.7, -41.875), (24, 5.4, .25))
    for x in (-7.9, 7.9):
        barrier("SpliceWest" if x < 0 else "SpliceEast", (x, 2.7, -17.875), (8.2, 5.4, .25))
        exhibit.solid("SplicePortalJamb", wall, (x*.477,1.8,-17.875),(.25,3.6,.47),OAK)
    exhibit.solid("SplicePortalHead", wall, (0,4.50,-17.875),(7.6,1.80,.30),STONE)
    for z in (-22, -30, -38):
        exhibit.solid("AcousticCeiling", roof, (0,5.37,z), (24,.22,7.984),
                      ("CeilingWarm",(.61,.54,.44),0,.24))
        for x in (-8, 0, 8):
            exhibit.solid("ShadowSlot", roof, (x,5.23,z),(6.32,.11,.16),INK)
            exhibit.solid("ConcealedLighting", roof,(x,5.152,z),(6.16,.028,.092),GLOW)
            shape = c.spotLight(name=f"PH_TrackWash_{int(x+8)}_{int(-z)}", intensity=.70, coneAngle=91, dropOff=0)
            node = c.listRelatives(shape,parent=True)[0]
            aim_camera(node,(x,5.07,z+.84),(x,0,z-1.4))
            c.setAttr(shape+".color",1,.93,.81,type="double3")
            c.parent(node, lighting)
    exhibit.solid("FloorThreshold", floor, (0,.008,-17.94),(7.3,.016,.24),OAK)
    exhibit.solid("EntranceApron", floor, (0,-.095,20.33),(9,.19,4.65),STONE)
    for x in (-3.23,3.23):
        exhibit.solid("ApronBollard",wall,(x,.46,20.4),(.13,.92,.13),INK)

    # Keep the teaching background and animated open book, relocating the pair out of the main axis.
    c.move(-5.35,0,0,exhibit.lookup("GRP_FOYER"),relative=True,worldSpace=True)
    for line in c.ls("V3_CorridorGuide","V3_EntryRoute_*",type="transform"):
        c.move(0,-.021,0,line,relative=True,worldSpace=True)
    for name in c.ls("ADV_GuideSegment_*",type="transform"):
        style(exhibit,name,("Oak",(.28,.155,.086),0))
    for node in c.ls("V3_WallWood_*","V3_WallReveal_*","V3_WallInset_*",type="transform"):
        c.setAttr(node+".rotateY",0)

    moved = []
    for key in c.ls("ASSET_BOARD_*",type="transform"):
        center, extent = bounds(key)
        dx = (1 if center[0] < 0 else -1)*max(0,abs(center[0])+extent[0]/2 - 11.68)
        dz = max(-17.60+extent[2]/2-center[2], min(0,17.60-extent[2]/2-center[2]))
        if dx or dz:
            c.move(dx,0,dz,key,relative=True,worldSpace=True)
            moved.append(short(key))
    for key in c.ls("V3_*Pier*","V3_*Return*",type="transform"):
        center, extent = bounds(key)
        if abs(center[0]) > 11.77:
            c.move((11.55 if center[0]>0 else -11.55)-center[0],0,0,key,relative=True,worldSpace=True)
            moved.append(short(key))

    assets["入口系统_党史教育展馆立体门头"] = portal = parts("PH_EntranceSign", wall, [
        ("StoneJamb",(-2.49,2.17,18.20),(.53,4.34,.55),STONE),
        ("StoneJamb",(2.49,2.17,18.20),(.53,4.34,.55),STONE),
        ("SignLintel",(0,4.48,18.18),(5.49,1.28,.52),STONE),
        ("BeadedSurround",(0,4.40,18.476),(4.80,.92,.125),BRASS),
        ("SignBacking",(0,4.40,18.565),(4.65,.78,.058),RED),
        ("BacklitReveal",(0,3.985,18.555),(4.65,.026,.028),GLOW),
    ])
    plane = c.polyPlane(name="PH_ChineseSignFace", width=4.56, height=.72, axis=(0,0,1), constructionHistory=False)[0]
    c.xform(plane,translation=(0,4.40,18.599),worldSpace=True)
    sg = exhibit.material("Board", (1,1,1), 0, .12)
    file_node = c.shadingNode("file",name="PH_EntranceLetteringFile",asTexture=True)
    c.setAttr(file_node+".fileTextureName",sign_path.as_posix(),type="string")
    shader = c.listConnections(sg+".surfaceShader",source=True,destination=False)[0]
    c.connectAttr(file_node+".outColor",shader+".color",force=True)
    c.sets(c.listRelatives(plane,shapes=True,fullPath=True),edit=True,forceElement=sg)
    c.parent(plane,portal)

    doors = assets["入口系统_自动玻璃门"] = group("PH_EntranceDoors", furniture)
    for side, label in ((-1,"Left"),(1,"Right")):
        leaf = parts("PH_Door"+label, doors, [
            ("SafetyGlass",(side*1.47,1.72,17.98),(1.44,3.29,.042),GLASS),
            ("BottomRail",(side*1.47,.11,18.00),(1.46,.20,.09),INK),
            ("HeadRail",(side*1.47,3.355,18.00),(1.46,.12,.088),BRASS),
            ("Handle",(side*1.03,1.24,18.057),(.035,.36,.046),BRASS),
        ])
    exhibit.solid("DoorTrack", doors,(0,3.465,18),(4.08,.118,.16),INK)
    assets["序厅系统_接待服务台"] = parts("PH_Reception", furniture, [
        ("CounterFront",(4.55,.52,14.56),(2.52,1.02,.31),OAK),
        ("CounterFoot",(4.55,.07,14.58),(2.55,.14,.73),INK),
        ("CounterTop",(4.55,1.057,14.44),(2.67,.115,.65),IVORY),
        ("TerminalStand",(5.15,1.19,14.32),(.19,.16,.13),INK),
        ("Terminal",(5.15,1.37,14.29),(.43,.27,.067),INK),
    ])
    colliders.extend([
        {"name":"COL_PH_Reception","position":(4.55,.56,14.52),"size":(2.67,1.15,.79)},
        {"name":"COL_PH_Information","position":(-5.35,2.35,11.8),"size":(4.35,4.7,.28)},
        {"name":"COL_PH_FoyerBook","position":(-5.35,.575,13.5),"size":(3.4,1.15,1.55)},
    ])

    center = assets["中央展厅_主题书卷雕塑"] = parts("PH_CentralBook", furniture, [
        ("StonePlinth",(0,.33,-25.4),(3.76,.66,1.85),STONE),
        ("BronzeEdge",(0,.672,-25.4),(3.66,.032,1.73),BRASS),
        ("SupportingStand",(0,.805,-25.4),(2.82,.242,1.12),OAK),
    ])
    for side in (-1,1):
        for page_index in range(9):
            points = []
            count = 14
            for index in range(count):
                t=index/(count-1)
                x=side*(.045+1.58*t)
                y=1.015+page_index*.038 + .33*t**2-.11*sin(pi*t)
                points.extend([(x,y,-24.72),(x,y,-26.04),(x,y-.026,-26.04),(x,y-.026,-24.72)])
            faces = [[0,3,2,1],list(range((count-1)*4,count*4))]
            for index in range(count-1):
                for edge in range(4):
                    first=index*4+edge
                    second=index*4+(edge+1)%4
                    faces.append([first,second,second+4,first+4])
            if side>0:
                faces=[list(reversed(face)) for face in faces]
            mesh=om.MFnMesh()
            factor=100
            mesh.create([om.MPoint(x*factor,y*factor,z*factor) for x,y,z in points],
                        [len(face) for face in faces],[i for face in faces for i in face])
            page=c.listRelatives(mesh.fullPathName(),parent=True,fullPath=True)[0]
            page=c.rename(page,f"PH_ArtBookPage_{side+1}_{page_index:02d}")
            c.polyAutoProjection(page,constructionHistory=False)
            style(exhibit,page,PAPER if page_index else RED)
            c.parent(page,center)
    relief = assets["中央展厅_主题发展浮雕"] = parts("PH_Relief", furniture, [
        ("ReliefFoundation",(0,.27,-29.09),(5.28,.54,.65),OAK),
        ("ReliefBacking",(0,1.93,-29.12),(5.22,2.85,.23),RED),
    ])
    for i in range(7):
        x = (i-3)*.64
        for j in range(3):
            h = .28+.14*((i+j*2)%5)
            exhibit.solid("ReliefSilhouette",relief,(x,1.10+h/2+j*.46,-28.93+j*.018),
                          (.56-j*.095,h,.06), BRASS if j==2 else IVORY)
    colliders.extend([
        {"name":"COL_PH_ThemeBook","position":(0,.75,-25.4),"size":(3.76,1.5,1.85)},
        {"name":"COL_PH_Relief","position":(0,1.68,-29.10),"size":(5.30,3.36,.70)},
    ])

    theatre = assets["沉浸式教学厅_环幕和讲台"] = parts("PH_Theatre", furniture,[
        ("AVBackdrop",(6.7,2.27,-40.92),(8.73,3.25,.18),INK),
        ("MainScreen",(6.7,2.62,-40.80),(6.30,2.37,.11),("Blue",(.061,.141,.204),0)),
        ("ScreenBorder",(6.7,3.86,-40.73),(6.37,.035,.04),BRASS),
        ("LowStage",(6.7,.17,-39.87),(8.5,.34,1.80),OAK),
        ("Lectern",(4.18,.70,-39.56),(.62,.73,.47),STONE),
    ])
    colliders.append({"name":"COL_PH_Stage","position":(6.7,.46,-39.87),"size":(8.5,.92,1.8)})
    for row in range(3):
        z=-37.95+row*1.24
        for x in (4.05,5.05,6.05,7.9,8.9,9.9):
            exhibit.solid("SeatStem",theatre,(x,.24,z),(.12,.48,.13),INK)
            exhibit.solid("SeatCushion",theatre,(x,.48,z),(.62,.104,.51),RED)
            exhibit.solid("SeatBack",theatre,(x,.71,z+.20),(.61,.41,.095),OAK)
        for x in (5.05,8.9):
            colliders.append({"name":f"COL_PH_Seats_{row}_{x}","position":(x,.49,z),"size":(2.62,.98,.61)})

    study = assets["专题学习区_阅览桌椅"] = group("PH_ReadingFurniture", furniture)
    for z in (-32.55,-36.45):
        exhibit.solid("ReadingDeskTop",study,(-6.40,.79,z),(2.44,.095,.95),OAK)
        for x in (-7.45,-5.35):
            exhibit.solid("ReadingDeskLeg",study,(x,.365,z),(.08,.73,.78),INK)
        for x in (-7,-5.8):
            exhibit.solid("ReadingSeat",study,(x,.49,z+.92),(.53,.13,.50),RED)
            exhibit.solid("SeatSupport",study,(x,.22,z+.92),(.13,.45,.14),INK)
        colliders.append({"name":f"COL_PH_Read_{z}","position":(-6.40,.50,z+.32),"size":(2.46,1.0,1.76)})

    # Different front-access and glass display types share the same 1.06 m exhibit baseline.
    banks = (
        ("Founding",9.97,4.8,7.52,.91,RED), ("Revolution",-10.00,4.80,7.52,1.21,OAK),
        ("Construction",-10.0,-9.4,7.60,1.36,STONE), ("NewEra",9.8,-23.0,6.23,1.31,INK),
        ("Study",-9.5,-36.05,5.55,1.26,OAK),
        ("Interactive",10,-9.4,7.65,1.32,INK), ("Infrastructure",-9.8,-24.0,8.61,1.22,RED),
    )
    for name,x,z,length,width,finish in banks:
        bank = group("PH_Cabinet"+name, furniture)
        for label,pos,size,mat in [
            ("RecessedToeKick",(x,.074,z),(width*.86,.148,length-.12),INK),
            ("CabinetCore",(x,.544,z),(width*.94,.83,length),finish),
            ("DisplayShelf",(x,1.004,z),(width,.111,length+.04),IVORY),
            ("RedBrassPlinth",(x,.942,z),(width+.02,.025,length+.04),BRASS),
        ]:
            exhibit.solid(label,bank,pos,size,mat)
        back=1 if x>0 else -1
        if name in {"Founding","Revolution","Study"}:
            col = exhibit.solid("RearGlass",bank,(x+back*(width*.5-.03),1.40,z),(.024,.68,length),GLASS)
            style(exhibit,col,GLASS)
            for dz in (-length*.48,0,length*.48):
                exhibit.solid("GlazingStile",bank,(x+back*(width*.5-.045),1.42,z+dz),(.045,.73,.048),BRASS)
        for item in COLLECTION:
            if abs(item[4][0]-x)>.65 or abs(item[4][2]-z)>length*.5:
                continue
            exhibit.solid("MuseumLabel",bank,(x-back*(width*.40),1.075,item[4][2]),(.115,.029,.51),INK)
        colliders.append({"name":"COL_PH_"+name,"position":(x,.57,z),"size":(width,1.14,length)})
        assets["展陈系统_"+{"Founding":"低位文献展柜","Revolution":"玻璃器物展柜","Construction":"设备观察展台",
                             "NewEra":"建设模型展台","Study":"专题学习陈列柜","Interactive":"互动设备观察台",
                             "Infrastructure":"基础设施模型展台"}[name]]=bank

    exhibits = []
    for key, title, kind, venue, point, text in COLLECTION:
        node = build_object(exhibit,key,kind,furniture,point)
        assets["教学展品_"+title] = node
        center_pos,_ = bounds(node)
        view = [center_pos[0]+(-1.24 if center_pos[0]>0 else 1.24),center_pos[1]+.42,center_pos[2]+.57]
        exhibits.append({"id":key,"title":title,"zone":venue,"description":text,"node":short(node),
                         "source":"本项目原创结构教学示意，未对应具体文物或史料。",
                         "position":center_pos,"view":view})
    return assets, exhibits, colliders, moved


def place_exhibit_views(exhibits, colliders):
    """Select near-side camera positions using the same clearance as the player."""
    def clear(position):
        x,_,z=position
        for row in colliders:
            cx,cy,cz=row["position"]
            width,height,depth=row["size"]
            if (abs(x-cx)<width/2+.32 and abs(z-cz)<depth/2+.32
                    and .04<cy+height/2 and cy-height/2<1.78):
                return False
        return True

    for item in exhibits:
        x,y,z=item["position"]
        sign=-1 if x>0 else 1
        possible=([x+sign*distance,y+.42,z+offset]
                  for distance in (1.20,1.42,1.67,2.05,2.45)
                  for offset in (.45,0,-.45,.75,-.75))
        item["view"]=next(position for position in possible if clear(position))


def create_cameras():
    results = []
    positions = (
        *((f"CAM_PH_{key.replace('-','_')}", title, eye, goal) for key,title,_,eye,goal in GALLERIES),
        ("CAM_Entrance","主入口",(0,2.5,24.8),(0,3.35,18.1)),
        ("CAM_InteriorWide","入口序厅",(1.15,2.05,16.82),(-2.0,1.63,12.98)),
        ("CAM_KeyExhibit","历史展区",(-6.1,1.95,7.8),(-9.8,1.36,5.5)),
        ("CAM_FeatureExhibit","中央主题书卷",(2.7,2.4,-21.95),(0,1.36,-25.45)),
        ("CAM_Digital","互动体验区",(6.9,1.96,-11.85),(5.5,1.5,-16.0)),
        ("CAM_TopStructure","整体场馆俯视",(42,53,40),(0,0,-12)),
        ("CAM_PH_firstperson","第一人称主通道",(0,1.66,10.1),(0,1.56,-17.5)),
        ("CAM_PH_detail","电报码发报器特写",(-8.96,1.55,6.02),(-9.97,1.16,5.4)),
        ("CAM_PH_avatar","讲解员近景",(1.43,1.51,16.90),(3.43,1.29,16.2)),
    )
    for name,title,eye,target in positions:
        if not c.objExists(name):
            transform, _ = c.camera()
            c.parent(c.rename(transform, name),"GRP_CAMERAS")
        camera = c.listRelatives(name,shapes=True,type="camera")[0]
        focal = 41 if name.endswith("detail") else 32 if name.endswith("avatar") else 25 if name=="CAM_TopStructure" else 23
        c.setAttr(camera+".focalLength",focal)
        c.setAttr(camera+".farClipPlane",210)
        aim_camera(name,eye,target)
        results.append({"name":name,"title":title,"position":eye,"target":target,"focal_length":focal})
    return results
