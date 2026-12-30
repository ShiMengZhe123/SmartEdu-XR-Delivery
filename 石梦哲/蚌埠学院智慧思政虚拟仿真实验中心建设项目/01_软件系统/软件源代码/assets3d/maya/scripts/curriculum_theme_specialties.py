"""Specialty models and layouts for the science, culture, law and practice venues."""

import math

import maya.cmds as c

from curriculum_theme_exhibits import (
    archive_case, book, cart_wheel, chair, computer, field_tree, house, roof,
    screen, table, traffic_city, vase,
)


def panel_array(g, n, x, y, z, w, d, tilted=False):
    g.box("ArrayFrame", (x, y, z), (w, .095, d), "steel", n, .018)
    for ix in range(8):
        for iz in range(3):
            g.box("PhotovoltaicCell", (x + (ix-3.5) * w / 8, y + .052, z + (iz-1) * d / 3),
                  (w / 8 - .024, .012, d / 3 - .022), "blue", n, .003)
    for side in (-1, 1):
        g.box("BusBar", (x, y + .065, z + side * d * .19), (w*.94, .014, .016), "white", n)
        if tilted:
            g.beam("SolarRack", (x + side * w * .35, .055, z - d * .15),
                   (x + side * w * .35, y - .08, z + d*.33), .046, "steel", n)


def rail_nose(g, n, x, y, z):
    stations = [(0,.18,.12,.42),(.35,.60,.29,.43),(.85,.94,.47,.44),
                (1.45,1.10,.60,.45),(2.05,1.14,.62,.44),(3.8,1.14,.62,.44)]
    sections = ((1,0),(.81,.78),(.35,1),(-.35,1),(-.81,.78),(-1,0),
                (-.81,-.74),(-.35,-.83),(.35,-.83),(.81,-.74))
    points = [(x + dist, y + high + sh * b, z + w * a) for dist,w,b,high in stations for a,sh in sections]
    stride = len(sections)
    faces = [tuple(reversed(range(stride))), tuple(range(len(points)-stride,len(points)))]
    faces.extend((r*stride+j,r*stride+(j+1)%stride,(r+1)*stride+(j+1)%stride,(r+1)*stride+j)
                 for r in range(len(stations)-1) for j in range(stride))
    base = g.mesh("AerodynamicNose", points, [tuple(reversed(face)) for face in faces], "white", n)
    c.polySoftEdge(base, angle=42, constructionHistory=False)
    for side in (-1, 1):
        g.mesh("CockpitWindow", [(x+u,y+v,z+side*w) for u,v,w in
               [(1.01,.88,.55),(1.40,1.02,.62),(1.90,1.061,.49),(1.65,.98,.74)]],
               [(0,1,2),(0,2,3)], "black", n)
        g.box("HeadLamp", (x+.26,y+.50,z+side*.35), (.19,.09,.07), "light", n, .024)
    g.box("CoachBody", (x+5.57,y+.53,z), (3.37,1.11,2.24), "white", n, .09)
    for i in range(8):
        for side in (-1,1):
            g.box("PassengerWindow", (x+4.03+i*.416,y+.71,z+side*1.123), (.31,.23,.041),
                  "blue", n, .03)
    for shift in (2.4, 3.32, 4.64, 6.69):
        g.beam("RailAxle", (x+shift,y-.04,z-.81), (x+shift,y-.04,z+.81), .085, "steel", n)
        for side in (-1,1):
            g.tube("RailWheel", (x+shift,y-.04,z+side*.75), .214,.11,"black",n,(90,0,0))
    for side in (-1,1):
        g.box("Track", (x+3.6, y-.29, z+side*.77), (8.0,.11,.07), "steel", n)
    for i in range(19):
        g.box("RailSleeper", (x-.18+i*.419,y-.37,z), (.12,.07,1.79),"wood",n)


def robot(g, n, x, z):
    g.box("RobotPlinth",(x,.16,z),(1.35,.32,1.35),"steel",n,.057)
    g.lathe("Turntable",(x,.32,z),[(0,.44),(.06,.45),(.14,.37),(.28,.30),(.31,.12)],"blue",n)
    points = [(x,.66,z),(x+.03,1.57,z),(x+.62,2.35,z+.02),(x+1.22,2.28,z+.03),(x+1.38,1.80,z+.10)]
    for i, pos in enumerate(points[:-1]):
        g.tube("JointHousing",pos,.237 if i<2 else .157,.29,"orange",n,(90,0,0))
        g.tube("ServoCap",(pos[0],pos[1],pos[2]+.15),.105,.055,"black",n,(90,0,0))
        end = points[i+1]
        for side in (-1,1):
            g.beam("ArmLink", (pos[0],pos[1],pos[2]+side*.10),
                   (end[0],end[1],end[2]+side*.09), .091 if i<2 else .058, "orange", n)
        g.beam("CableGuide", (pos[0],pos[1],pos[2]-.16), (end[0],end[1],end[2]-.13), .026, "black", n)
    for side in (-1,1):
        g.beam("GripperJaw", (x+1.38+side*.08,1.82,z+.1),(x+1.38+side*.17,1.57,z+.1),.039,"steel",n)


def innovation(g):
    x,z=-6.7,-4.1
    n=g.feature("Spacecraft","火箭与空间站结构教学模型",(x,2.15,z),(4.5,4.55,3.5),
                "辨别整流罩、级间接口、喷管、实验舱对接口和太阳翼。形制为教学示意。")
    g.tube("LaunchPad",(x,.15,z),1.33,.30,"tile",n)
    g.lathe("RocketStack",(x,.62,z),[(0,.39),(.12,.46),(.32,.43),(.46,.54),(1.30,.54),
            (1.36,.567),(1.42,.54),(2.24,.54),(2.36,.396),(2.58,.396),(2.62,.43),(2.80,.43),
            (3.10,.37),(3.40,.23),(3.61,.075),(3.65,.01)],"white",n,48)
    for hy,r in ((.96,.46),(2.00,.552),(3.07,.406)):
        g.tube("StageMark",(x,hy,z),r,.075,"blue",n)
    for k in range(4):
        a=k*math.pi/2
        dx,dz=math.cos(a),math.sin(a)
        g.lathe("Nozzle",(x+dx*.19,.33,z+dz*.19),[(0,.147),(.032,.147),(.17,.069),(.30,.086)],"steel",n)
        g.mesh("Fin",[(x+s*dx+t*dz,y,z+s*dz-t*dx) for t in (-.024,.024)
                      for s,y in [(0.45,.66),(.83,.71),(.53,1.39)]],
               [(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(2,5,3,0)],"blue",n)
    satx,satz=-5.2,3.3
    sat=g.feature("OrbitalStation","空间站舱段与卫星太阳翼",(satx,1.50,satz),(6.0,2.5,3.7),
                  "沿舱体查看舷窗、对接口和扶手，分析太阳翼、天线和支撑的接口。")
    g.box("MountPlinth",(satx,.09,satz),(4.65,.18,2.6),"tile",sat,.034)
    for s in (-1,1):
        g.tube("Pedestal",(satx+s*.58,.55,satz),.11,.9,"steel",sat)
        g.tube("LabModule",(satx+s*.74,1.55,satz),.39,1.23,"white",sat,(0,0,90))
        g.tube("DockingRing",(satx+s*1.40,1.55,satz),.28,.19,"steel",sat,(0,0,90))
        g.tube("Window",(satx+s*.82,1.58,satz+.402),.117,.036,"blue",sat,(90,0,0))
        g.beam("Handrail",(satx+s*.36,1.80,satz+.30),(satx+s*1.27,1.80,satz+.30),.028,"steel",sat)
        panel_array(g,sat,satx+s*1.55,1.41,satz-.83,2.05,.67)
    g.tube("CoreModule",(satx,1.52,satz+.40),.42,1.65,"white",sat,(90,0,0))
    g.tube("FrontDock",(satx,1.52,satz+1.37),.26,.21,"steel",sat,(90,0,0))
    g.oval("Dish",(satx,2.15,satz+.34),(.33,.088,.33),"steel",sat)
    g.beam("DishFeed",(satx,2.16,satz+.34),(satx,2.49,satz+.34),.038,"steel",sat)
    x,z=g.w/2-3.9,-g.d*.25
    work=g.feature("RobotCell","工业机械臂与辊道输送线",(x,1.4,z),(4.4,2.8,3.9),
                   "对照关节、连杆、夹爪、辊道和到位传感支架。")
    robot(g,work,x-.66,z-.42)
    table(g,work,x,.80,z+1.05,3.67,.84,"steel")
    for i in range(19):
        g.tube("ConveyorRoller",(x-1.67+.185*i,.88,z+1.07),.044,.75,"steel",work,(90,0,0))
    for s in (-1,1):
        g.box("LightCurtain",(x+s*1.25,1.37,z+1.57),(.074,.98,.074),"orange",work,.009)
        g.box("BeltRail",(x,.91,z+1.05+s*.44),(3.65,.09,.056),"black",work)
    g.box("ProductCarrier",(x+.63,.99,z+1.05),(.50,.11,.55),"blue",work,.02)
    rail=g.feature("RailVehicle","高铁车头与车厢结构",(2.75,1.35,5.8),(8.7,1.9,2.65),
                   "观察流线车头、车窗、轮轴、轨排与客运车厢。")
    rail_nose(g,rail,-1.15,.46,5.8)
    clean=g.feature("RenewableEnergy","风电及光伏场站",(8.1,1.8,1.0),(4.2,3.8,2.9),
                    "沿塔架、机舱、轮毂和叶片追踪能量转换，比较阵列遮挡。")
    x,z=7.45,.78
    g.lathe("TaperedTower",(x,0,z),[(0,.29),(.13,.29),(.16,.21),(2.80,.11),(2.86,.09)],"white",clean)
    g.oval("Nacelle",(x,2.91,z),(.20,.18,.38),"white",clean)
    g.oval("RotorHub",(x,2.91,z+.40),(.165,.165,.18),"blue",clean)
    for i in range(3):
        a=i*math.pi*2/3
        def pt(r,s,depth):
            return x+r*math.sin(a)+s*math.cos(a),2.91+r*math.cos(a)-s*math.sin(a),z+depth
        g.mesh("TwistBlade",[pt(t,s,depth) for depth in (.35,.405) for t,s in
                             [(.13,-.042),(.32,-.11),(.95,-.06),(1.15,0),(.71,.051),(.15,.044)]],
               [(0,1,2,3,4,5),(11,10,9,8,7,6)]+[(j,j+6,(j+1)%6+6,(j+1)%6) for j in range(6)],
               "white",clean)
    panel_array(g,clean,9.10,.61,1.5,2.20,1.24,True)
    lab=g.feature("ResearchBench","科研工作台",(-1.7,1.3,-8.1),(3.35,1.45,1.30),
                  "结合实验记录单，练习测量、记录和复核实验过程。")
    table(g,lab,-1.7,.88,-8.1,3.2,1.3,"white")
    computer(g,lab,-1.35,.88,-8.07)
    for dx in (-1.3,-.95,-.63):
        g.lathe("LabVessel",(-1.7+dx,.88,-8.00),[(0,.086),(.03,.10),(.19,.058),(.31,.024),(.336,.033),(.35,.033),(.35,.022),(.29,.022)],"glass",lab)
    return -6.6,2.08,-4.1


def culture(g):
    gate=g.feature("TimberGateway","中式门楼与庭院回廊",(0,2.05,3.1),None,
                   "辨别台基、柱网、梁架、瓦垄和回廊，记录受力路径。")
    for side in (-1,1):
        for z in (-2.8,.1,3.1):
            x=side*2.48
            g.tube("ColumnBase",(x,.118,z),.33,.235,"stone",gate)
            g.tube("TimberColumn",(x,1.52,z),.155,2.9,"wood",gate)
            g.collision("PavilionPost",(x,1.6,z),(.38,3.2,.38))
            for i in range(4):
                g.box("BracketArm",(x,2.69+.115*i,z),(.27+i*.15,.095,.28),["red","wood"][i%2],gate,.012)
        g.box("SideBeam",(side*2.48,2.99,.18),(.25,.26,6.20),"wood",gate,.022)
        for count in range(13):
            z=-2.7+count*.46
            g.box("LatticeSlat",(side*2.67,1.7,z),(.072,1.88,.065),"wood",gate,.007)
        for hy in (.74,1.05,2.05,2.65):
            g.box("LatticeRail",(side*2.67,hy,.06),(.08,.079,5.78),"wood",gate,.009)
        g.box("CoveredWalk",(side*2.62,.055,.23),(1.04,.11,6.11),"wood",gate,.018)
    for zz in (-2.8,.1,3.1):
        g.box("MainBeam",(0,3.02,zz),(5.35,.23,.32),"wood",gate,.022)
        roof(g,gate,0,3.215,zz,5.84,2.85)
    g.frame("PavilionSign",0,2.58,3.26,2.33,.60,"hero",gate)
    x,z=g.w/2-3.9,-g.d*.25
    case=g.case("PorcelainVessels",x,z,3.28,.91,"青花瓷及陶瓷结构","观察口沿、瓶颈、瓶腹、圈足、内壁和连续青花纹样。展件均为教学示意。")
    for i, mat in enumerate(("porcelain","white","porcelain","clay")):
        vase(g,case,x+(i-1.5)*.69,1.004,z,mat,(.78,.62,.86,.76)[i])
    vessel=g.case("BronzeWare",-7.3,-5.8,2.75,.93,"青铜礼器教学示意","辨认器耳、足、口沿和腹部，不对应具体馆藏器物。")
    g.lathe("BronzeBowl",(-7.3,1.11,-5.8),[(0,.08),(.06,.15),(.16,.24),(.24,.27),(.35,.30),(.36,.31),
            (.38,.307),(.38,.271),(.34,.265),(.18,.236),(.07,.13)],"bronze",vessel)
    for i in range(3):
        a=i*math.pi*2/3
        x,z=-7.3+math.cos(a)*.17,-5.8+math.sin(a)*.17
        g.beam("TripodLeg",(x,1.01,z),(x,1.27,z),.049,"bronze",vessel)
    for side in (-1,1):
        for t in (-1,1):
            g.box("LoopUpright",(-7.3+side*.21,1.50,-5.8+t*.13),(.045,.19,.039),"bronze",vessel,.006)
        g.box("LoopCrossbar",(-7.3+side*.21,1.585,-5.8),(.047,.041,.30),"bronze",vessel,.012)
    x,z=7.45,3.3
    tools=g.feature("LiteratiStudio","竹简、书卷和文房体验",(x,1.27,z),(3.45,1.5,2.0),
                    "观察竹简编连、线装书盖和笔砚，按取墨、执笔、收存整理使用流程。")
    table(g,tools,x,.88,z,3.3,1.23)
    for i in range(19):
        g.box("BambooSlip",(x-.81+i*.045,.905,z),(.037,.034,.39),"wood",tools,.003)
    for t in (-1,1):
        g.beam("BambooTie",(x-.87,.927,z+t*.136),(x+.05,.927,z+t*.136),.008,"black",tools)
    book(g,tools,x+.4,.88,z,.43,"blue")
    for s in (-1,1):
        g.tube("ScrollRod",(x+.62+s*.39,.922,z+.31),.044,.37,"wood",tools,(90,0,0))
    g.box("ScrollPaper",(x+.62,.891,z+.31),(.80,.017,.33),"paper",tools)
    g.box("CarvedInkstone",(x+1.17,.931,z-.23),(.31,.10,.22),"tile",tools,.027)
    for i in range(4):
        xx=x+.97+i*.116
        g.beam("BrushHandle",(xx,.92,z-.13),(xx,.98,z+.20),.016,"wood",tools)
        g.oval("BrushBristle",(xx,.982,z+.23),(.024,.022,.053),"ink",tools)
    g.box("BrushRest",(x+1.13,.92,z+.08),(.59,.08,.075),"clay",tools,.012)
    chair(g,tools,x-.9,z+.98,"wood")
    frame=g.feature("JoineryWorkshop","榫卯与斗拱体验",(-7.2,1.43,1.6),(3.65,2.6,1.65),
                    "辨认榫头、卯口、斗和拱，按从承柱到支撑檐口的次序阅读结构。")
    table(g,frame,-7.2,.85,1.6,3.55,1.55)
    for i in range(5):
        level=.96+i*.193
        g.box("BracketSeat",(-7.22,level,1.6),(.30+i*.225,.16,.33),"wood",frame,.017)
        g.box("PerpendicularArm",(-7.22,level+.072,1.6),(.27,.10,.39+i*.14),"red",frame,.018)
    for k in range(3):
        g.box("MortiseCheek",(-8.5+k*.10,.91,1.95),(.067,.12,.41),"wood",frame,.008)
    g.box("TenonShoulder",(-6.17,.94,1.91),(.42,.18,.24),"wood",frame,.01)
    g.box("TenonTongue",(-6.48,.94,1.91),(.22,.091,.145),"wood",frame,.006)
    return 0,1.96,3.1


def law(g):
    x,z=0,-6.2
    n=g.feature("Courtroom","模拟法庭审判席与书记员席",(x,1.56,z),(7.0,1.65,3.4),
                "按民事课堂演练的角色分工观察审判席、书记员席和独立当事人席。")
    g.box("CourtDais",(0,.125,z),(7.1,.25,3.34),"wood",n,.04)
    for i in range(2):
        g.box("CourtStep",(0,.05+i*.065,z+1.93-i*.22),(3.76,.10+i*.13,.36),"wood",n,.028)
    g.box("BenchMonolith",(0,.88,z-.32),(6.1,1.05,.79),"wood",n,.045)
    g.box("BenchTop",(0,1.45,z-.32),(6.24,.09,.89),"wood",n,.027)
    for i in range(5):
        g.box("BenchInset",((i-2)*1.14,.98,z+.08),(1.0,.53,.042),"blue",n,.018)
    for i in range(3):
        chair(g,n,(i-1)*1.37,z-1.15,"blue")
        book(g,n,(i-1)*1.37,1.498,z-.15,.27,"blue")
        g.beam("MicrophoneStem",((i-1)*1.37+.21,1.49,z-.45),((i-1)*1.37+.21,1.65,z-.29),.010,"black",n)
        g.oval("MicrophoneHead",((i-1)*1.37+.21,1.65,z-.27),(.029,.022,.040),"black",n)
    g.frame("CourtBackdrop",0,2.77,z-1.78,5.6,1.68,"hero",n)
    for side in (-1,1):
        nx,nz=side*3.72,-1.64
        party=g.feature("PartyBenchL" if side<0 else "PartyBenchR","原告席" if side<0 else "被告席",
                        (nx,1.20,nz),(2.66,1.08,1.51),"根据虚构案例完成陈述、证据展示和对核心争点的回应。")
        table(g,party,nx,.89,nz,2.53,.80)
        g.box("PartyFront",(nx,.50,nz-.404),(2.4,.56,.045),"blue",party,.014)
        for i in (-1,1):
            chair(g,party,nx+i*.53,nz+.65,"blue")
            book(g,party,nx+i*.59,.89,nz,.28,"wood")
    nx,nz=-4.45,-4.8
    clerk=g.feature("ClerkBench","书记员记录区",(nx,1.20,nz),(2.1,1.35,1.48),
                    "练习记录虚构案件的人员到场、争点、证据展示和课堂要点。")
    table(g,clerk,nx,.84,nz,1.73,.85)
    computer(g,clerk,nx+.33,.84,nz)
    chair(g,clerk,nx,nz+.61,"blue")
    observer=g.group("PublicGallery",g.themes)
    for row in range(3):
        for side in (-1,1):
            for i in range(4):
                xx=side*(1.19+.78*i)
                zz=2.08+row*1.26
                chair(g,observer,xx,zz,"blue")
                g.collision("GallerySeat",(xx,.43,zz),(.53,.86,.54))
    g.b.remember("PublicGallery",observer,(0,0,3.2),"zone")
    n=g.feature("JusticeScales","法治主题天平艺术装置",(7.3,1.96,4.1),(2.55,2.65,1.28),
                "用天平说明课堂讨论为什么要求听取双方意见，并明确其作为艺术符号的边界。")
    g.lathe("ScaleStand",(7.3,0,4.1),[(0,.42),(.1,.47),(.15,.39),(.26,.25),(.38,.16),(1.92,.10),
            (2.15,.13),(2.23,.04)],"brass",n)
    g.beam("PivotArm",(6.29,1.91,4.1),(8.31,1.91,4.1),.049,"brass",n)
    for side in (-1,1):
        xx=7.3+side*.85
        g.lathe("ScalePan",(xx,1.28,4.1),[(0,.06),(.015,.20),(.06,.28),(.087,.30),(.09,.27),(.035,.18)],"brass",n)
        for i in range(3):
            a=i*math.pi*2/3
            g.beam("Suspension",(xx,1.89,4.1),(xx+.266*math.cos(a),1.36,4.1+.266*math.sin(a)),.008,"steel",n)
    x,z=g.w/2-3.9,-g.d*.25
    archive_case(g,x,z)
    return 0,1.55,-6.20


def classroom(g):
    n=g.feature("TeachingPodium","教师讲台、教学大屏与白板",(0,1.60,-6.65),None,
                "教师可在课程入口组织主题讲授，在多人空间创建研讨房间。")
    g.box("TeachingPlatform",(0,.082,-7.6),(12.4,.164,3.55),"wood",n,.03)
    lectern_x=-3.62
    g.box("TeacherLectern",(lectern_x,.65,-7.4),(1.62,1.15,.69),"white",n,.043)
    g.box("LecternFascia",(lectern_x,.71,-7.05),(1.39,.69,.046),"blue",n,.025)
    g.box("LecternDeck",(lectern_x,1.24,-7.4),(1.74,.10,.78),"steel",n,.025)
    computer(g,n,lectern_x,1.29,-7.4)
    g.frame("TeachingDisplay",0,2.52,-9.03,5.5,2.68,"digital",n)
    g.box("InteractiveWhiteboard",(5.02,2.19,-8.98),(3.38,1.82,.17),"steel",n,.026)
    g.face("WhiteboardSurface",(5.02,2.19,-8.887),3.20,1.61,"white",n)
    g.box("WhiteboardMarkerTray",(5.02,1.31,-8.84),(3.12,.061,.18),"black",n,.008)
    for i in range(4):
        g.tube("Marker",(4.75+i*.177,1.36,-8.78),.013,.129,["red","blue","black","green"][i],n,(0,0,90))
    for side in (-1,1):
        xx=side*6.9
        g.box("AudioSpeaker",(xx,2.6,-8.9),(.39,.91,.32),"black",n,.037)
        for k in range(8):
            g.box("AudioGrille",(xx,2.27+k*.081,-8.728),(.28,.022,.012),"steel",n)
        g.box("TeacherStorage",(xx,.48,-8.74),(.75,.96,.54),"white",n,.019)
        g.box("RackHandle",(xx,.74,-8.454),(.32,.042,.047),"steel",n,.007)
        g.collision("TeacherStorage",(xx,.48,-8.74),(.75,.96,.54))
    g.collision("TeacherLectern",(lectern_x,.70,-7.4),(1.75,1.4,.78))
    seats=g.group("GRP_StudentSeats",g.themes)
    xs=(-6.4,-4.9,-3.4,-1.9,1.9,3.4,4.9,6.4)
    for row in range(4):
        z=-4.38+row*2.27
        for col,x in enumerate(xs):
            station=g.group(f"StudentSeat_{row+1:02d}_{col+1:02d}",seats)
            table(g,station,x,.77,z,1.16,.66,"white",False)
            chair(g,station,x,z+.65,"blue")
            if row in (0,2):
                screen(g,station,x,.995,z-.14,.46)
                g.box("StudentKeyboard",(x,.794,z+.15),(.32,.021,.10),"black",station,.007)
                g.oval("StudentMouse",(x+.25,.794,z+.125),(.032,.021,.044),"black",station)
            else:
                book(g,station,x+.16,.77,z,.30,"blue")
            g.collision("StudentDesk",(x,.39,z),(1.16,.78,.66))
            g.collision("StudentSeat",(x,.43,z+.65),(.53,.86,.54))
    g.b.remember("StudentSeats",seats,(0,0,0),"zone")
    n=g.feature("DiscussionHub","多人小组研讨区",(9.75,1.24,4.22),(3.05,1.53,3.2),
                "在场景下方选择创建或加入多人房间，分组讨论并整理课堂记录。")
    table(g,n,9.75,.77,4.22,2.73,1.61,"wood")
    for side in (-1,1):
        for xx in (9.02,10.43):
            chair(g,n,xx,4.22+side*1.22,"blue",side)
    computer(g,n,9.75,.77,4.19)
    for xx in (8.91,10.57):
        book(g,n,xx,.77,4.02,.33,"red")
    return 0,1.67,-5.9


def bridge(g,n,x,z,width=5.3):
    g.box("BridgeDeck",(x,.38,z),(width,.22,1.47),"wood",n,.021)
    for s in (-1,1):
        g.box("BridgeAbutment",(x+s*width*.40,.17,z),(.43,.34,1.49),"stone",n,.027)
        for i in range(7):
            xx=x-width*.47+i*width*.94/6
            g.box("BridgePost",(xx,.65,z+s*.68),(.076,.42,.078),"wood",n,.008)
        g.box("BridgeHandrail",(x,.855,z+s*.68),(width,.06,.074),"wood",n,.009)
        g.box("BridgeLowerRail",(x,.69,z+s*.68),(width,.06,.042),"brass",n,.006)


def rural(g):
    nx,nz=-7.7,-6.0
    n=g.feature("VillageCourt","乡村民居、院落与村级服务点",(nx,1.60,nz),None,
                "查看屋面排水、院门、村道和公共服务布点。民居为教学示意。")
    for x in (-10.30,-5.50):
        house(g,n,x,nz,3.8,3.25,2.72)
        g.collision("VillageHome",(x,1.47,nz),(3.93,2.94,3.32))
    g.frame("VillageService", -5.50,2.38,nz+1.75,2.56,.67,"digital",n)
    for xx in (-12.0,-3.78):
        for i in range(7):
            g.box("CourtFence",(xx,.44,nz+2.14+.32*i),(.12,.88,.28),"brick",n,.012)
        g.collision("CourtFence",(xx,.44,nz+3.1),(.14,.88,2.3))
    g.box("YardPaving",(nx,.025,nz+3.1),(8.2,.05,2.65),"stone",n,.013)
    x,z=g.w/2-3.9,-g.d*.25
    n=g.feature("Greenhouse","农业温室与作物种植",(x,1.62,z),(4.58,2.69,5.15),
                "描述采光围护、通风、作物床与水路如何配合维持种植环境。")
    for i in range(7):
        zz=z-2.42+.79*i
        pts=[(x+2.1*math.cos(j*math.pi/12),.47+2.11*math.sin(j*math.pi/12),zz) for j in range(13)]
        for a,b in zip(pts,pts[1:]):
            g.beam("GreenhouseRib",a,b,.026,"steel",n)
    for k in range(13):
        a=k*math.pi/12
        xx,yy=x+2.1*math.cos(a),.47+2.11*math.sin(a)
        g.beam("GreenhousePurlin",(xx,yy,z-2.42),(xx,yy,z+2.32),.02,"steel",n)
    for j in range(12):
        if j in (3,4,5,6,7,8):
            continue
        a,b=j*math.pi/12,(j+1)*math.pi/12
        g.mesh("GreenhouseGlazing",[(x+2.108*math.cos(t),.47+2.11*math.sin(t),z+dz)
                                   for t in (a,b) for dz in (-2.42,2.32)],[(0,1,3,2)],"glass",n)
    for side in (-1,1):
        xx=x+side*1.14
        g.box("PlantingBed",(xx,.28,z),(.95,.55,4.35),"soil",n,.038)
        for k in range(12):
            zz=z-1.97+k*.35
            g.tube("PlantStalk",(xx,.69,zz),.026,.29,"green",n)
            g.oval("PlantLeaf",(xx-.12,.76,zz),(.154,.065,.099),"leaf",n)
            g.oval("PlantLeaf",(xx+.12,.81,zz),(.155,.068,.10),"green",n)
    f=g.feature("CropField","农田、果树与灌溉设施",(-7.1,1.32,4.22),(7.8,1.35,4.9),
                "从主管、分支和出水点绘制灌溉路线；观察果树和作物通行间距。")
    g.box("FieldBorder",(-7.10,.10,4.22),(7.8,.20,4.87),"soil",f,.024)
    for i in range(6):
        xx=-9.73+.76*i
        g.box("BeddedRow",(xx,.225,4.2),(.36,.17,4.64),"clay",f,.025)
        for j in range(10):
            zz=2.18+j*.452
            g.oval("Crop",(xx,.40,zz),(.145,.12,.173),"green",f)
            g.oval("LeafPair",(xx-.087,.43,zz),(.104,.067,.074),"leaf",f)
        g.beam("DripBranch",(xx+.22,.24,1.91),(xx+.22,.24,6.52),.027,"black",f)
    g.beam("IrrigationMain",(-10.77,.32,1.9),(-3.52,.32,1.9),.067,"blue",f)
    for xx in (-4.83,-3.96):
        for zz in (4.20,5.62):
            field_tree(g,f,xx,zz,1.25)
    cx,cz=4.2,4.45
    n=g.feature("RiverAndPlan","河道、道路与乡村规划沙盘",(cx,1.34,cz),(6.02,1.72,4.45),
                "沿水路与桥梁检查跨河交通和服务设施的可达性。")
    table(g,n,cx,.86,cz,6.0,4.36,"wood")
    g.box("PlanningTerrain",(cx,.93,cz),(5.9,.14,4.23),"green",n,.033)
    g.box("Watercourse",(cx,1.004,cz),(1.55,.026,4.2),"river",n, .012, -12)
    for i in range(13):
        g.box("WaterRiffle",(cx+.04*(i-6),1.023,cz+(i-6)*.29),(.68,.009,.025),"white",n,.004,-12)
    crossing=g.group("PlanBridge",n)
    bridge(g,crossing,cx,cz,3.04)
    c.move(0,1.0,0,crossing,relative=True,worldSpace=True)
    for side in (-1,1):
        g.box("PlanRoad",(cx+side*2.08,1.015,cz),(1.71,.022,.73),"tile",n)
        for i in range(3):
            xx=cx+side*(1.17+i*.55)
            g.box("FarmModel",(xx,1.20,cz-1.02),(.35,.39,.41),"white",n,.013)
            g.box("FarmRoof",(xx,1.42,cz-1.02),(.43,.108,.48),"clay",n,.013)
    tractor=g.feature("Tractor","农业机械与乡村道路",(2.3,1.26,-3.9),(3.52,1.92,1.96),
                      "辨别驱动轮、操作座与牵引部位，比较农机和普通道路通行需求。")
    for side in (-1,1):
        for dx,r in ((-.79,.53),(.82,.34)):
            cart_wheel(g,tractor,2.3+dx,r,-3.9+side*.62,r,"black",9)
            for j in range(15):
                a=j*math.pi*2/15
                g.box("Tread",(2.3+dx+r*math.cos(a),r+r*math.sin(a),-3.9+side*.62),
                      (.08,.079,.15),"black",tractor,.008)
    g.box("AxleChassis",(2.3,.48,-3.9),(2.65,.22,.91),"steel",tractor,.025)
    g.box("EngineHood",(2.95,.91,-3.9),(1.21,.62,.85),"orange",tractor,.06)
    for j in range(8):
        g.box("RadiatorFin",(3.552,.70+j*.06,-3.90),(.043,.023,.64),"black",tractor)
    g.tube("Exhaust",(2.83,1.30,-4.14),.044,.70,"black",tractor)
    g.box("OperatorSeat",(1.70,1.05,-3.90),(.43,.128,.41),"black",tractor,.039)
    g.beam("RollBar",(1.4,.46,-4.37),(1.4,1.82,-4.37),.042,"steel",tractor)
    g.beam("RollBar",(1.4,1.82,-4.37),(1.4,1.82,-3.43),.042,"steel",tractor)
    g.beam("RollBar",(1.4,1.82,-3.43),(1.4,.46,-3.43),.042,"steel",tractor)
    farm=g.case("Produce",10.8,6.5,2.48,.95,"地方农产品与产业展示",
                "按生产、分级、储藏和运输排列示意展品，讨论质量追溯节点。")
    for i in range(3):
        xx=10.0+i*.73
        g.box("Crate",(xx,1.07,6.5),(.55,.12,.44),"wood",farm,.01)
        for j in range(6):
            g.oval("Fruit",(xx+(j%3-1)*.14,1.19,6.39+(j//3)*.17),(.061,.066,.071),["orange","leaf"][i%2],farm)
    return -7.8,1.59,-5.9


def local_history(g):
    x,z=g.w/2-3.9,-g.d*.25
    n=g.case("Archaeology",x,z,3.45,1.0,"淮河流域考古教学示意",
             "陶器、石器和骨器均为原创教学示意。结合馆藏公布资料观察器形。")
    vase(g,n,x-1.08,1.006,z,"clay",.79)
    g.lathe("EarthenBowl",(x-.45,1.007,z),[(0,.055),(.028,.071),(.10,.132),(.15,.21),(.167,.216),
            (.174,.215),(.173,.19),(.09,.124),(.02,.03)],"clay",n)
    for i in range(15):
        angle=i*math.pi*2/15
        xx,zz=x-1.08+.149*math.sin(angle),z+.149*math.cos(angle)
        g.box("IncisedGeometricBand",(xx,1.199,zz),(.025,.008,.011),"bronze",n,0,i*24)
    for j in range(2):
        xx=x+.17+j*.29
        coords=[(-.12,.12),(-.08,-.13),(.046,-.15),(.11,.09),(.049,.15)]
        g.mesh("GroundStoneTool",[(xx+dx,y,z+dz) for y in (1.006,1.087) for dx,dz in coords],
               [(4,3,2,1,0),(5,6,7,8,9)]+[(k,(k+1)%5,(k+1)%5+5,k+5) for k in range(5)],"tile",n)
    for i in range(3):
        xx=x+.82+i*.21
        g.beam("BoneHandle",(xx,1.03,z-.16),(xx,1.077,z+.11),.035,"white",n)
        g.oval("CarvedBoneTip",(xx,1.081,z+.127),(.031,.026,.09),"paper",n)
    fore=g.feature("HuaiHistoryWall","淮河地域与历史时间轴",(-7.5,1.62,-8.0),(6.3,2.82,.52),
                  "按考古、近现代交通与城市建设梳理公开材料。地图采用概括的教学示意符号。")
    g.frame("HuaiMap",-8.9,1.7,-8.03,2.92,1.65,"map",fore)
    g.frame("HuaiTimeline",-5.82,1.7,-8.03,2.92,1.65,"timeline",fore)
    n=g.feature("HuaiTimberHouse","传统建筑、家具及农耕工具",(-8.5,1.37,1.1),(5.4,3.6,3.8),
                "教学示意。沿屋檐到梁柱观察木构，查看犁具、长凳、木桌与传统运输工具。")
    house(g,n,-8.5,1.1,5.05,3.45,2.75)
    table(g,n,-8.7,.74,1.55,1.62,.81)
    chair(g,n,-9.39,2.16,"wood")
    book(g,n,-8.55,.74,1.57,.32,"red")
    g.beam("PlowBeam",(-7.92,.23,3.21),(-6.46,.48,3.18),.06,"wood",n)
    g.beam("PlowHandhold",(-7.79,.275,3.20),(-8.22,1.10,3.19),.044,"wood",n)
    g.mesh("Plowshare",[(-7.96,.155,3.19),(-7.47,.12,3.37),(-7.13,.075,3.19),(-7.52,.12,3.05),
                        (-7.63,.27,3.19)],[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)],"steel",n)
    n=g.feature("HuaiNavigation","淮河舟船与过河桥梁",(0,1.16,3.22),(7.7,1.52,3.55),
                "比较船舷、横肋、桨与桥面支撑。舟船和桥梁未复刻特定文物或桥址。")
    g.box("WaterBase",(0,.13,3.22),(7.55,.26,3.56),"river",n,.037)
    for i in range(17):
        zz=1.68+i*.18
        g.box("WaterRipple",(-.38*math.sin(i),.264,zz),(4.4-abs(i-8)*.25,.009,.017),"white",n)
    crossing=g.group("ArchBridge",n)
    bridge(g,crossing,.72,2.12,5.43)
    c.move(0,.26,0,crossing,relative=True,worldSpace=True)
    bx,bz=-.75,3.95
    stations=[(-1.60,.026,.56),(-1.31,.29,.36),(-.72,.50,.275),(0,.565,.27),(.79,.48,.28),(1.36,.25,.39),(1.6,.019,.56)]
    coords=[(bx+dist,yy,bz+off*w) for dist,w,hh in stations for yy,off in [(hh,-.48),(.61,-1),(.61,1),(hh,.48)]]
    faces=[(0,1,2,3),(27,26,25,24)]
    faces.extend((r*4+j,(r+1)*4+j,(r+1)*4+j+1,r*4+j+1) for r in range(6) for j in (0,2))
    faces.extend((r*4,r*4+3,(r+1)*4+3,(r+1)*4) for r in range(6))
    g.mesh("PlankedBoatHull",coords,faces,"wood",n)
    for i in range(9):
        xx=bx+(i-4)*.251
        width=.94-.088*abs(i-4)
        g.box("BoatRib",(xx,.43,bz),(.045,.14,width),"wood",n,.006)
    for xx in (-1.26,-.27):
        g.box("BoatThwart",(xx,.565,bz),(.23,.071,.921),"wood",n,.013)
    for s in (-1,1):
        for i in range(len(stations)-1):
            a,w,_=stations[i]
            b,v,_=stations[i+1]
            g.beam("Gunwale",(bx+a,.614,bz+s*w),(bx+b,.614,bz+s*v),.024,"wood",n)
        g.beam("OarShaft",(-1.8,.71,bz+s*.27),(-1.07,.64,bz+s*.69),.023,"wood",n)
        g.oval("OarBlade",(-.995,.622,bz+s*.758),(.15,.029,.077),"wood",n)
    n=g.feature("BengbuTransport","地方交通及城市发展沙盘",(8.0,1.34,4.6),(5.65,2.1,4.22),
                "沿淮河与城市交通网络比较道路、铁路和公共设施的位置关系，比例和路线为示意。")
    table(g,n,8,.88,4.6,5.62,4.12,"wall")
    traffic_city(g,n,8,.88,4.6,5.54,4.04)
    g.box("HuaiRiver",(8,.994,5.85),(5.45,.037,.57),"river",n, .012)
    for i in range(8):
        g.box("Riverbank",(5.64+i*.652,1.022,6.15),(.43,.041,.046),"stone",n,.006)
    return 0,1.27,3.40


SPECIALTIES = {"005": innovation, "006": culture, "007": law, "008": classroom,
               "009": rural, "010": local_history}
