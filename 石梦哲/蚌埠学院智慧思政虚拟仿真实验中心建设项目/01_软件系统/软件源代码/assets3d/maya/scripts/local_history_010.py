"""Architecture and original teaching exhibits for the existing 010 Maya master."""

import math
from pathlib import Path

import maya.cmds as c
import maya.api.OpenMaya as om

from advanced_motion_geometry import bounds, short
from build_final_report_helpers import aim_camera

STONE=("Stone",(.63,.58,.48),0)
OAK=("Oak",(.23,.136,.080),0)
IVORY=("Ivory",(.79,.75,.65),0)
BRASS=("Brass",(.52,.36,.17),.65)
GREEN=("Green",(.094,.25,.21),0)
INK=("Black",(.040,.064,.069),0)
RIVER=("Blue",(.094,.28,.33),0)
CLAY=("Clay",(.48,.225,.123),0)
PAPER=("Paper",(.77,.67,.48),0)
RED=("Red",(.49,.135,.11),0)
GLOW=("Light",(.92,.82,.63),0,.40)
GLASS=("Glass001",(.74,.86,.89),0)

# Eye coordinates are walkable points; targets face the exhibits rather than the circulation aisle.
ZONES=(
    ("entry","入口序厅",(0,17),(0,2.15,21.3),(0,3.25,15.2)),
    ("river","淮河文化主题厅",(-3.8,7.2),(-4.9,2.48,6.7),(0,1.04,3.1)),
    ("history","地方历史展区",(-5.5,-10.9),(-5.85,2.43,-11.10),(-8.1,1.6,-8)),
    ("archaeology","双墩考古文化展区",(10.7,-4.4),(10.7,2.55,-4.4),(10.9,1.2,-7.6)),
    ("timber","传统建筑展区",(-4.6,.15),(-4.5,2.24,-.65),(-8.45,1.4,1.1)),
    ("farm","农耕文明展区",(-4.4,-20.5),(-4.2,2.5,-20.1),(-10.2,1.22,-21.2)),
    ("boats","舟船桥梁展区",(4.4,-20.5),(4.2,2.5,-20.1),(10.2,1.25,-21.2)),
    ("city","城市发展展区",(4.4,-31.3),(4.3,2.6,-29.5),(10.2,1.28,-32.3)),
    ("folk","非遗民俗展区",(-4.4,-31.3),(-4.3,2.6,-29.5),(-10.2,1.28,-32.3)),
    ("practice","互动实践教学区",(0,-37.8),(.2,2.65,-36.4),(0,1.18,-41.0)),
)


class Gallery:
    def __init__(self, exhibit, textures):
        self.e=exhibit
        self.textures=Path(textures)
        self.arch=exhibit.lookup("GRP_ARCHITECTURE")
        self.show=exhibit.lookup("GRP_EXHIBITION")
        self.roof=exhibit.lookup("GRP_CEILING")
        self.assets=[]
        self.obstacles=[]
        self.node_index=0

    def group(self,key,parent):
        return c.group(empty=True,name=f"LH_{key}",parent=parent)

    def solid(self,parent,name,xyz,size,material):
        item=self.e.solid(name,parent,xyz,size,material)
        if material==GLASS:
            shader=c.listConnections(self.e.material(*GLASS)+".surfaceShader",source=True,destination=False)[0]
            c.setAttr(shader+".transparency",.84,.86,.88,type="double3")
        return item

    def shade(self,node,material):
        c.sets(c.listRelatives(node,shapes=True,fullPath=True),edit=True,forceElement=self.e.material(*material))

    def cylinder(self,parent,label,xyz,radius,depth,material,axis=(0,1,0),sides=22):
        self.node_index+=1
        node=c.polyCylinder(name=f"LH_{label}_{self.node_index:03d}",radius=radius,height=depth,
                            axis=axis,subdivisionsX=sides,constructionHistory=False)[0]
        c.xform(node,ws=True,t=xyz)
        self.shade(node,material)
        return c.parent(node,parent)[0]

    def bar(self,parent,label,a,b,radius,material):
        vec=om.MVector(b)-om.MVector(a)
        middle=[(x+y)/2 for x,y in zip(a,b)]
        return self.cylinder(parent,label,middle,radius,vec.length(),material,tuple(vec.normal()),12)

    def mesh(self,parent,label,points,faces,material):
        mesh=om.MFnMesh()
        mesh.create([om.MPoint(*(axis*100 for axis in p)) for p in points],
                    [len(face) for face in faces],[i for face in faces for i in face])
        node=c.rename(c.listRelatives(mesh.fullPathName(),parent=True)[0],label)
        c.polyAutoProjection(node,constructionHistory=False)
        self.shade(node,material)
        return c.parent(node,parent)[0]

    def lathe(self,parent,label,xyz,profile,material,axis="y"):
        x,y,z=xyz
        n=32
        points=[]
        for height,radius in profile:
            for i in range(n):
                a=i*2*math.pi/n
                r,s=radius*math.cos(a),radius*math.sin(a)
                points.append((x+r,y+height,z+s) if axis=="y" else (x+height,y+r,z+s))
        faces=[(n*j+i,n*(j+1)+i,n*(j+1)+(i+1)%n,n*j+(i+1)%n)
               for j in range(len(profile)-1) for i in range(n)]
        node=self.mesh(parent,label,points,faces,material)
        c.polySoftEdge(node,angle=56,constructionHistory=False)
        return node

    def sign(self,parent,key,center,width,height):
        panel=self.solid(parent,"SignBacking",center,(width,.96*height,.055),GREEN)
        node=c.polyPlane(name=f"LH_Sign_{key}",width=width*.97,height=height*.88,
                         axis=(0,0,1),subdivisionsX=1,subdivisionsY=1,constructionHistory=False)[0]
        x,y,z=center
        c.xform(node,ws=True,t=(x,y,z+.031))
        sg=self.e.material("LHSign_"+key,(1,1,1),0,.12)
        shader=c.listConnections(sg+".surfaceShader",source=True,destination=False)[0]
        file=c.shadingNode("file",name="LH_SignTexture_"+key,asTexture=True)
        c.setAttr(file+".fileTextureName",(self.textures/f"lh-sign-{key}.png").as_posix(),type="string")
        c.connectAttr(file+".outColor",shader+".color",force=True)
        c.sets(c.listRelatives(node,shapes=True,fullPath=True),edit=True,forceElement=sg)
        c.parent(node,parent)
        return panel

    def obstacle(self,key,xyz,size):
        self.obstacles.append({"name":"COL_LH_"+key,"position":xyz,"size":size})

    def wall(self,label,xyz,size):
        self.solid(self.arch,label,xyz,size,IVORY)
        self.obstacle(label,xyz,size)

    def record(self,key,title,zone,node,description,view=None,**details):
        center,extent=bounds(node)
        if view is None:
            dx=(-1 if center[0]>0 else 1)*(max(extent[0]/2,extent[2]/3,.25)+1.25)
            view=[center[0]+dx,max(1.7,center[1]+.47),center[2]+.68]
        self.assets.append({"id":key,"title":title,"zone":zone,"node":short(node),
                            "position":center,"view":view,"description":description,
                            "source":"项目原创教学示意，比例及结构经简化，无馆藏编号。",**details})

    def architecture(self):
        # Open a structural portal into the new 30 x 28 m wing. Retain its end bays.
        c.delete(c.ls("NorthWall_0233","NorthWallTrim_0234","NorthWallTrim_0235",type="transform"))
        for side in (-1,1):
            self.wall("SpliceWest" if side<0 else "SpliceEast",(side*9.45,2.5,-15),(11.10,5,.30))
            self.wall("AnnexWest" if side<0 else "AnnexEast",(side*15,2.5,-29),(.30,5,28))
            for z in (-18,-26,-34,-41):
                self.solid(self.arch,"OakPier",(side*14.68,2.38,z),(.35,4.76,.46),OAK)
            for z in (-17.3,-25.3,-33.3,-40.8):
                self.solid(self.arch,"Skirting",(side*14.82,.095,z),(.055,.16,3.2),OAK)
        self.wall("AnnexNorth",(0,2.5,-43),(30,5,.30))
        self.solid(self.arch,"StonePortalBeam",(0,4.42,-15),(8.12,1.15,.45),STONE)
        for x in (-3.97,3.97):
            self.solid(self.arch,"PortalTimber",(x,2.05,-15),(.21,4.07,.51),OAK)
        self.solid(self.arch,"AnnexFoundation",(0,-.133,-29),(30,.235,28),STONE)
        for i in range(7):
            z=-17-4*i
            for x,width,material in ((-9.5,10.994,STONE),(0,7.994,IVORY),(9.5,10.994,STONE)):
                self.solid(self.arch,"TerraceStone",(x,-.05,z),(width,.100,3.994),material)
            self.solid(self.roof,"OakCeilingBeam",(0,4.68,z),(29.68,.25,.15),OAK)
            self.solid(self.roof,"LimeCeiling",(0,4.92,z),(30,.17,3.994),IVORY)
            for x in (-9,0,9):
                self.solid(self.roof,"RecessedLuminaire",(x,4.75,z+.43),(1.9,.065,.14),GLOW)
                if i%2 == 0:
                    self.solid(self.roof,"VentHousing",(x,4.77,z-.65),(.72,.06,.24),INK)
                    for k in range(5):
                        self.solid(self.roof,"VentLouver",(x,4.729,z-.74+k*.045),(.68,.018,.015),OAK)
        for x in (-3.15,3.15):
            for z in (-17.2,-23.5,-29.8,-36.1):
                self.solid(self.arch,"WaterBlueFloorInset",(x,.004,z),(.11,.008,3.6),RIVER)
        for x,z in ((-8.7,-26.4),(8.7,-26.4),(-8.7,-36.5),(8.7,-36.5)):
            node=self.group("bench_"+str(abs(int(x)))+("_L" if x<0 else "_R")+str(abs(int(z))),self.show)
            self.solid(node,"OakSeat",(x,.47,z),(2.45,.11,.54),OAK)
            for dx in (-.89,.89):
                self.solid(node,"BenchFoot",(x+dx,.21,z),(.13,.42,.43),INK)
            self.obstacle(short(node),(x,.27,z),(2.45,.54,.54))

        entry=self.group("entry_gate",self.arch)
        self.solid(entry,"GateStoneBase",(0,-.055,16.83),(6.45,.11,3.25),STONE)
        for x in (-2.59,2.59):
            self.solid(entry,"GatePillar",(x,2.2,15.48),(.43,4.4,.71),OAK)
            self.solid(entry,"StoneFoot",(x,.125,15.48),(.65,.25,.77),STONE)
        for i in range(4):
            self.solid(entry,"TieredEave",(0,4.60+i*.095,15.65),(6.36+i*.18,.105,1.04+i*.14),OAK)
        self.solid(entry,"HeaderStone",(0,4.31,15.50),(5.13,.71,.49),IVORY)
        sign=self.group("title",entry)
        self.sign(sign,"entry",(0,4.30,15.793),4.78,.61)
        self.solid(sign,"SignLight",(0,4,15.88),(4.63,.045,.062),GLOW)
        self.record("title","地方历史文化馆立体门头","entry",sign,"观察木构门楼、古铜标牌边缘与入口雨檐的连接。",
                    [0,2.75,20.5],anchor=[0,4.38,15.94])
        self.record("gate","现代中式入口门楼","entry",entry,"石材柱脚、木柱、横枋和叠涩屋檐形成入口构架。",[0,2.2,22])
        doors=self.group("doors",self.show)
        for label,side in (("left",-1),("right",1)):
            leaf=self.group("door_"+label,doors)
            x=side*1.57
            self.solid(leaf,"GlassLeaf",(x,1.68,15.18),(1.47,3.17,.022),GLASS)
            for y in (.115,3.27):
                self.solid(leaf,"DoorRail",(x,y,15.18),(1.53,.101,.066),BRASS)
            self.solid(leaf,"SafetyStrip",(x,1.03,15.197),(1.46,.034,.010),GREEN)
        self.record("doors","自动玻璃门","entry",doors,"两扇门沿导轨平移，观察闭合位置与入口净宽。",[0,1.75,19],motion="lh_door")
        desk=self.group("desk",self.show)
        self.solid(desk,"DeskStructure",(5.5,.48,11.45),(2.52,.95,.72),OAK)
        self.solid(desk,"DeskStoneTop",(5.5,1.006,11.44),(2.67,.107,.81),IVORY)
        self.solid(desk,"DeskInlaidTrim",(5.5,.82,11.823),(2.55,.095,.031),BRASS)
        for i in range(14):
            self.solid(desk,"DeskLattice",(4.35+i*.176,.42,11.823),(.035,.63,.025),OAK)
        self.obstacle("desk",(5.5,.52,11.45),(2.67,1.06,.81))
        self.record("desk","木质接待服务台","entry",desk,"查看导览地图，选择任意展区开始自由参观。",[4.7,1.65,13.3])
        display=self.group("map_display",self.show)
        self.solid(display,"StonePlinth",(-5.5,.054,11.2),(1.6,.108,.61),STONE)
        self.solid(display,"ScreenStem",(-5.5,.66,11.2),(.18,1.22,.23),OAK)
        self.sign(display,"map",(-5.5,1.44,11.24),1.52,.86)
        self.record("map","电子展馆导览地图","entry",display,"从两翼旧馆进入，沿主廊可前往新增展厅和互动实践区。",[-5.5,1.8,13.4],panel="map")
        for key,title,(x,z),_,_ in ZONES[1:]:
            if key in {"farm","boats","city","folk","practice"}:
                sx=(-1 if x<0 else 1)*9 if x else 0
                sz=-42.77 if key=="practice" else z-2.85
                group=self.group("zone_sign_"+key,self.show)
                if key!="practice":
                    for pos in (sx-.84,sx+.84):
                        self.solid(group,"SignPost",(pos,1.36,sz),(.054,2.72,.098),OAK)
                        self.obstacle("sign_"+key+str(pos),(pos,1.36,sz),(.08,2.72,.12))
                self.sign(group,key,(sx,2.65,sz),2.32,.49)
            else:
                group=self.group("zone_sign_"+key,self.show)
                self.sign(group,key,(x,4.12,z),2.65,.46)

    def finish_entry(self):
        # The legacy backdrop was on the old end wall. Turn the authored panel
        # into a high transom so its teaching imagery survives the through route.
        for node in c.ls("TitleBack_0604","TitleFace_0605","TitleEnd_0606","TitleRail_0607",
                         "TitleEnd_0608","TitleRail_0609","TitleWash_0610",type="transform"):
            c.scale(1,.29,1,node,relative=True,worldSpace=True,pivot=(0,4.7,-14.69))
            c.move(0,.11,.22,node,relative=True,worldSpace=True)
        c.move(0,0,.058,"LH_Sign_entry",relative=True,worldSpace=True)
        c.setAttr("LH_Sign_entryShape.doubleSided",True)
        for key,_title,(x,z),_eye,_goal in ZONES[1:5]:
            node=self.e.lookup("LH_zone_sign_"+key)
            for dx in (-.92,.92):
                self.bar(node,"SignCeilingRod",(x+dx,4.34,z-.018),(x+dx,4.85,z-.018),.018,BRASS)
        # Keep the wooden rake supported on the exhibit slab.
        rake=self.e.lookup("LH_rake")
        for name in self.e.find(rake,"LH_RakeGrip_*"):
            c.xform(name,ws=True,t=(-8.74,1.105,-21.51))
        for x,z in ((-9.32,-21.73),(-8.67,-21.47)):
            self.solid(rake,"RakeMount",(x,1.003,z),(.11,.113,.095),INK)

    def table(self,key,x,z,width,depth):
        node=self.group("table_"+key,self.show)
        self.solid(node,"TableBase",(x,.065,z),(width-.14,.13,depth-.13),INK)
        self.solid(node,"OakCabinet",(x,.473,z),(width-.14,.70,depth-.12),OAK)
        self.solid(node,"StoneDisplayTop",(x,.885,z),(width,.124,depth),IVORY)
        self.solid(node,"BronzeTrim",(x,.76,z+depth/2-.034),(width-.06,.024,.033),BRASS)
        self.obstacle(key,(x,.473,z),(width,.946,depth))
        return node

    def exhibits(self):
        # Existing exhibits are bound as discrete catalog objects. Their original animation names remain intact.
        for key,title,zone,node,description,motion in (
            ("old-probe","考古发掘探方","archaeology","ADV_Stratigraphy","按分层和记录点了解探方，颜色与层厚是教学示意。","archaeology_layers"),
            ("old-pot","史前陶器观察","archaeology","Archaeology","比较展柜内陶器口沿、腹部与底足。","local_vessel_rotate"),
            ("old-wall","淮河地域与历史时间轴","history","HuaiHistoryWall","观察地域示意图及其历史主题安排。","local_gallery_guide"),
            ("old-home","地方传统民居","timber","HuaiTimberHouse","观察民居柱网、檐口与室内家具比例。",None),
            ("old-boat","传统木舟","river","ADV_RiverBoat","观察船肋、舷侧和横座，比较舟船与桥梁空间。","boat_route"),
            ("old-bridge","地方石桥","river","ArchBridge","观察拱桥、桥面与拱下净空。",None),
            ("old-water","动态淮河水面","river","HuaiNavigation","查看水纹和模拟顺水方向。","huai_river_flow"),
            ("old-city","蚌埠城市与交通沙盘","city","BengbuTransport","辨认铁路、道路和河道位置。","local_city_history"),
            ("old-console","地方文化查询屏","history","DigitalStation","由此进入展品目录与实践任务。",None),
        ):
            # Alias entries reuse the original hotspot rather than drawing an extra marker over it.
            self.record(key,title,zone,self.e.lookup(node),description,motion=motion,legacy=True)

        farm=self.table("farm", -10.2,-21.4,6.6,2.04)
        wheelbank=self.group("waterwheel",farm)
        x,y,z=-11.95,1.53,-21.54
        self.solid(wheelbank,"WaterChannel",(x,1.02,z),(.64,.13,1.49),RIVER)
        pivot=self.group("wheel_axis",wheelbank)
        c.xform(pivot,ws=True,t=(x,y,z))
        for side in (-1,1):
            self.bar(wheelbank,"BearingUpright",(x+side*.34,.96,z),(x+side*.34,y,z),.069,OAK)
            self.cylinder(pivot,"WheelHub",(x+side*.195,y,z),.093,.087,BRASS,(1,0,0))
            ring=c.polyTorus(name=f"LH_WheelRim_{side+1}",radius=.48,sectionRadius=.028,
                             subdivisionsX=30,subdivisionsY=8,axis=(1,0,0),constructionHistory=False)[0]
            c.xform(ring,ws=True,t=(x+side*.19,y,z))
            self.shade(ring,OAK)
            c.parent(ring,pivot)
        for i in range(12):
            a=i*math.pi/6
            yy,zz=y+.47*math.cos(a),z+.47*math.sin(a)
            self.bar(pivot,"RadialSpoke",(x,y,z),(x,yy,zz),.022,OAK)
            vane=self.solid(pivot,"BucketVane",(x,yy,zz),(.39,.12,.034),OAK)
            c.rotate(math.degrees(a),0,0,vane,relative=True)
        self.record("waterwheel","传统灌溉水车","farm",wheelbank,"识别叶片、双轮圈、轮轴和承架，观察轴心保持不动。",motion="lh_waterwheel",anchorNode="LH_wheel_axis")

        mill=self.group("mill",farm)
        self.cylinder(mill,"MillStoneLower",(-10.36,1.02,-21.47),.34,.138,STONE)
        upper=self.group("mill_axis",mill)
        c.xform(upper,ws=True,t=(-10.36,1.16,-21.47))
        self.cylinder(upper,"MillStoneUpper",(-10.36,1.16,-21.47),.318,.141,STONE)
        self.lathe(upper,"LH_FeedOpening",(-10.48,1.231,-21.47),[(0,.072),(.028,.076),(.028,.044),(0,.043)],INK)
        self.bar(upper,"MillCrank",(-10.20,1.24,-21.47),(-9.94,1.42,-21.47),.035,OAK)
        self.record("mill","手动石磨","farm",mill,"下盘固定，上盘随推柄绕磨心转动。",motion="lh_mill",anchorNode="LH_mill_axis")

        rake=self.group("rake",farm)
        self.bar(rake,"RakeGrip",(-9.36,.99,-21.76),(-8.12,1.42,-21.29),.029,OAK)
        self.solid(rake,"RakeBeam",(-8.11,1.07,-21.28),(.085,.078,.65),OAK)
        for i in range(8):
            self.bar(rake,"RakeTooth",(-8.11,1.06,-21.56+i*.081),(-7.95,.95,-21.56+i*.081),.012,BRASS)
        self.record("rake","传统木耙","farm",rake,"从横梁及多齿构造辨别平整工具。")

        weir=self.group("irrigation",farm)
        for i in range(5):
            self.solid(weir,"WetSoilRidge",(-13.05,1.016,-22.02+i*.24),(1.07,.113,.14),GREEN)
        self.solid(weir,"OpenDitch",(-13.65,.977,-21.55),(.17,.049,1.09),RIVER)
        for z0 in (-21.90,-21.60,-21.28):
            self.solid(weir,"FieldIntake",(-13.47,1.005,z0),(.31,.021,.045),RIVER)
        self.record("irrigation","传统农田灌溉沙盘","farm",weir,"由渠首观察支沟如何通向田垄。")

        # A dedicated annex case adds a ribbed hull section, working dock crane and a bridge truss.
        dock=self.table("dock",10.2,-21.4,6.6,2.04)
        hull=self.group("hull_section",dock)
        for i in range(8):
            a=math.pi*.11+i*math.pi*.78/7
            yy=1.42-.41*math.sin(a)
            zz=-21.52+.52*math.cos(a)
            plank=self.solid(hull,"HullStrake",(8.29,yy,zz),(1.48,.066,.18),OAK)
            c.rotate(math.degrees(a)-90,0,0,plank,relative=True)
        for x0 in (7.67,8.02,8.46,8.88):
            for j in range(5):
                a=math.pi*.10+j*math.pi*.80/4
                b=math.pi*.10+(j+1)*math.pi*.80/4
                self.bar(hull,"HullRib",(x0,1.44-.37*math.sin(a),-21.52+.44*math.cos(a)),
                         (x0,1.44-.37*math.sin(b),-21.52+.44*math.cos(b)),.025,BRASS)
        self.record("hull-section","木船船体剖面","boats",hull,"对照连续船板与横肋，理解船体如何保持横截面。")

        crane=self.group("dock_crane",dock)
        self.solid(crane,"DockDeck",(10.17,1.00,-21.55),(1.58,.105,1.24),OAK)
        for x0 in (9.56,10.77):
            for z0 in (-22.02,-21.07):
                self.bar(crane,"CraneLeg",(x0,1.07,z0),(x0,1.83,z0),.044,INK)
            self.bar(crane,"TopBracing",(x0,1.83,-22.02),(x0,1.83,-21.07),.046,INK)
        for z0 in (-22.02,-21.07):
            self.solid(crane,"GantryRail",(10.17,1.83,z0),(1.33,.077,.071),OAK)
        load=self.group("dock_load",crane)
        self.bar(load,"HoistingRope",(10.05,1.79,-21.55),(10.05,1.34,-21.55),.011,INK)
        self.solid(load,"CargoCrate",(10.05,1.255,-21.55),(.38,.175,.33),OAK)
        for x0 in (9.94,10.16):
            self.solid(load,"CrateBand",(x0,1.258,-21.72),(.032,.167,.019),BRASS)
        self.record("dock","码头装卸演示","boats",crane,"观察桥架、吊绳和货箱一起移动，讨论装卸与路线组织。",motion="lh_cargo",anchorNode="LH_dock_load")

        bridge=self.group("rail_bridge",dock)
        self.solid(bridge,"RailDeck",(12.18,1.22,-21.55),(2.12,.07,.70),INK)
        for x0 in (11.36,12.99):
            self.solid(bridge,"MasonryAbutment",(x0,1.082,-21.55),(.24,.267,.84),STONE)
        for z0 in (-21.88,-21.22):
            self.bar(bridge,"TopChord",(11.19,1.69,z0),(13.17,1.69,z0),.033,INK)
            for i in range(4):
                xb=11.19+i*.495
                self.bar(bridge,"TrussDiagonal",(xb,1.25,z0),(xb+.248,1.69,z0),.019,BRASS)
                self.bar(bridge,"TrussDiagonal",(xb+.248,1.69,z0),(xb+.495,1.25,z0),.019,BRASS)
        self.record("rail-bridge","淮河铁路桥结构示意","boats",bridge,"沿桥面、桁架、桥台追踪荷载传递。模型未复制具体桥址。")

        practice=self.table("practice",0,-41.2,7.35,1.5)
        pottery=self.group("pottery",practice)
        cp=(1.48,.949,-41.24)
        profile=[(0,.066),(.02,.080),(.09,.104),(.21,.236),(.36,.255),(.48,.184),(.53,.115),
                 (.58,.117),(.59,.133),(.616,.134),(.619,.108),(.58,.099),(.51,.102),(.40,.158),
                 (.33,.222),(.21,.207),(.08,.087),(.034,.026)]
        self.lathe(pottery,"LH_ClayVessel",cp,profile,CLAY)
        for h,r in ((.37,.252),(.40,.239)):
            ring=c.polyTorus(radius=r,sectionRadius=.006,axis=(0,1,0),
                             subdivisionsX=32,subdivisionsY=6,constructionHistory=False)[0]
            c.xform(ring,ws=True,t=(cp[0],cp[1]+h,cp[2]));self.shade(ring,BRASS);c.parent(ring,pottery)
        self.record("pottery","带内壁和底足的陶罐","practice",pottery,"对比口沿、内壁、颈肩和底足，观察容器壁厚。")

        repair=self.group("sherds",practice)
        self.solid(repair,"RepairMat",(2.69,.965,-41.23),(1.23,.032,.95),GREEN)
        for i in range(3):
            shard=self.group("shard_"+str(i+1),repair)
            for j in range(5):
                turn=(j-2)*.08
                stone=self.solid(shard,"CurvedSherd",(2.28+i*.354+j*.044,1.02+.014*abs(j-2),-41.1-i*.12),
                                 (.042,.066,.22-.011*j),CLAY)
                c.rotate(0,0,math.degrees(turn),stone,relative=True)
            self.bar(shard,"IncisedMark",(2.36+i*.354,1.059,-41.175-i*.12),
                     (2.425+i*.354,1.06,-41.118-i*.12),.006,IVORY)
        self.record("sherds","刻划陶片与修复台","practice",repair,"按边缘曲率及接缝识别配对；刻划不提供含义释读。",motion="lh_sherds")

        joint=self.group("joinery",practice)
        self.solid(joint,"ReceivingBlock",(-1.0,1.11,-41.17),(.43,.31,.43),OAK)
        for side in (-1,1):
            self.solid(joint,"MortiseCheek",(-1.0,1.317,-41.17+side*.165),(.43,.109,.099),OAK)
            self.solid(joint,"MortiseWall",(-1.0+side*.176,1.317,-41.17),(.078,.109,.234),OAK)
        tenon=self.group("tenon",joint)
        self.solid(tenon,"TenonBeam",(-1,1.79,-41.17),(.27,.18,.58),OAK)
        self.solid(tenon,"TenonTongue",(-1,1.65,-41.17),(.18,.109,.20),BRASS)
        self.record("joinery","传统木构榫卯装配台","practice",joint,"观察榫头对准槽口再下压，避免直接旋转嵌入。",motion="lh_joinery",anchorNode="LH_tenon")

        bell=self.group("bells",practice)
        for x0 in (-3.25,-1.92):
            self.bar(bell,"BellStand",(x0,.947,-41.21),(x0,1.81,-41.21),.039,OAK)
        self.solid(bell,"BellCrossbar",(-2.59,1.82,-41.21),(1.40,.078,.071),OAK)
        for i in range(4):
            x0=-3.06+i*.31
            y0=1.34+i*.043
            r=.126-i*.014
            hanging=self.group("bell_"+str(i+1),bell)
            c.xform(hanging,ws=True,t=(x0,1.76,-41.21))
            self.bar(hanging,"BellLoop",(x0,1.76,-41.21),(x0,y0+.25,-41.21),.015,BRASS)
            self.lathe(hanging,f"LH_BellBody_{i}",(x0,y0,-41.21),
                       [(0,r),(.015,r),(.13,r*.73),(.24,r*.53),(.249,r*.50),(.24,r*.43),
                        (.13,r*.62),(.025,r*.86),(0,r*.86),(0,r)],BRASS)
        self.record("bells","钟离青铜编钟教学模型","practice",bell,"比较钟体大小与模拟音高；展品未复制馆藏编钟，音色为教学合成。",motion="lh_bells")

        self.city_and_folk()
        self.documents()

    def city_and_folk(self):
        city=self.table("city",10.0,-32,7.0,2.65)
        core=self.group("town",city)
        for i,(x,z,w,h) in enumerate(((7.35,-32.51,.72,.54),(8.25,-32.61,.93,.76),(9.38,-32.63,.8,.63),
                                     (10.57,-32.57,.96,.98),(11.78,-32.47,.80,1.23),(12.82,-32.48,.74,.91))):
            self.solid(core,"BuildingShell",(x,.947+h/2,z),(w,h,.54),IVORY if i>2 else OAK)
            if i<3:
                for side in (-1,1):
                    roof=self.solid(core,"OldRoof",(x,.975+h,z+side*.147),(w+.08,.06,.34),RED)
                    c.rotate(side*19,0,0,roof,relative=True)
            for row in range(2+i//2):
                for k in (-1,0,1):
                    self.solid(core,"Window",(x+k*w*.28,1.085+row*h/(3+i//2),z+.275),(w*.162,.115,.018),RIVER)
        self.solid(core,"TrafficWay",(10,.962,-31.75),(6.31,.032,.46),INK)
        for j in range(19):
            self.solid(core,"TrafficMarking",(7.02+.326*j,.982,-31.75),(.17,.008,.021),IVORY)
        self.record("town","老城与现代街区对照沙盘","city",core,"比较低层街区、现代公共节点和道路组织。比例和建筑均为教学示意。")

        rail=self.group("rail",city)
        for z in (-31.23,-31.49):
            self.bar(rail,"RailHead",(7.6,1.045,z),(12.8,1.045,z),.018,BRASS)
        for i in range(18):
            self.solid(rail,"Sleeper",(7.72+i*.286,1.001,-31.36),(.088,.048,.43),OAK)
        vehicle=self.group("railcar",rail)
        self.solid(vehicle,"PassengerBody",(9.1,1.24,-31.36),(1.28,.29,.31),GREEN)
        self.solid(vehicle,"CoachRoof",(9.1,1.407,-31.36),(1.29,.059,.318),INK)
        for x in (8.68,8.90,9.12,9.34,9.56):
            self.solid(vehicle,"CoachGlazing",(x,1.29,-31.196),(.147,.093,.019),RIVER)
            self.solid(vehicle,"CoachGlazing",(x,1.29,-31.524),(.147,.093,.019),RIVER)
        for x in (8.68,9.51):
            self.solid(vehicle,"Bogie",(x,1.106,-31.36),(.22,.082,.289),INK)
            for z in (-31.48,-31.24):
                self.cylinder(vehicle,"RailWheel",(x,1.10,z),.055,.042,INK,(0,0,1))
        self.record("rail","铁路客车与轨道","city",rail,"观察车厢、车窗、转向架和轮轨配合。",motion="lh_train",anchorNode="LH_railcar")

        stage=self.table("folk",-10.1,-32,7,2.68)
        stage_set=self.group("performance",stage)
        self.solid(stage_set,"StageDeck",(-10.31,1.006,-32.11),(3.4,.111,1.59),OAK)
        for x in (-11.86,-8.76):
            self.bar(stage_set,"StagePost",(x,1.06,-32.78),(x,2.18,-32.78),.044,OAK)
        self.solid(stage_set,"StageBeam",(-10.31,2.18,-32.78),(3.22,.13,.11),OAK)
        for j in range(15):
            self.solid(stage_set,"StageCurtainRib",(-11.8+j*.21,1.62,-32.76),(.111,1.07,.066),RED)
        self.record("stage","花鼓灯表演舞台示意","folk",stage_set,"参考表演所需观演关系搭建舞台示意；配套图文可认识花鼓灯的歌舞与锣鼓。")
        drums=self.group("drums",stage)
        for i in range(3):
            x=-13.02+i*.51
            r=.22-i*.026
            y=1.02
            self.lathe(drums,f"LH_DrumShell_{i}",(x,y,-31.79),[(0,r*.77),(.04,r*.88),(.14,r),(.25,r*.91),(.29,r*.8)],RED)
            self.cylinder(drums,"DrumSkin",(x,1.312,-31.79),r*.83,.021,PAPER)
            for j in range(12):
                a=j*math.pi/6
                self.cylinder(drums,"DrumTack",(x+r*.83*math.cos(a),1.309,-31.79+r*.83*math.sin(a)),.008,.014,BRASS,sides=8)
        self.record("drums","传统鼓组三件","folk",drums,"从鼓面到鼓身认识打击乐器结构。")
        gong=self.group("gong",stage)
        for x in (-9.05,-8.15):
            self.bar(gong,"GongFrame",(x,.949,-31.62),(x,1.89,-31.62),.036,OAK)
        self.bar(gong,"GongFrameTop",(-9.05,1.89,-31.62),(-8.15,1.89,-31.62),.042,OAK)
        disk=self.group("gong_dish",gong)
        c.xform(disk,ws=True,t=(-8.6,1.81,-31.62))
        for x in (-8.73,-8.47):
            self.bar(disk,"GongCord",(x,1.82,-31.62),(x,1.62,-31.62),.011,INK)
        self.cylinder(disk,"BronzeGong",(-8.6,1.404,-31.62),.269,.026,BRASS,(0,0,1),36)
        self.cylinder(disk,"GongBoss",(-8.6,1.404,-31.60),.086,.037,BRASS,(0,0,1))
        self.record("gong","传统悬挂铜锣","folk",gong,"比较悬绳、锣缘和锣心，和鼓的发声部件对照。",motion="lh_gong",anchorNode="LH_gong_dish")
        costume=self.group("costume",stage)
        self.lathe(costume,"LH_CostumeLayer",(-7.25,.955,-32.13),[(0,.31),(.041,.33),(.31,.252),(.54,.193),(.69,.15),(.75,.14)],RED)
        self.lathe(costume,"LH_CostumeJacket",(-7.25,1.645,-32.13),[(0,.147),(.02,.164),(.22,.221),(.32,.18),(.35,.092)],GREEN)
        for side in (-1,1):
            self.bar(costume,"CostumeSleeve",(-7.25+side*.16,1.914,-32.13),(-7.25+side*.41,1.73,-32.11),.077,RED)
        self.cylinder(costume,"CostumeCollar",(-7.25,2.014,-32.13),.097,.054,BRASS)
        self.record("costume","花鼓灯服饰结构示意","folk",costume,"观察袖、衣襟、裙层与配色；式样为原创示意。")

    def documents(self):
        desk=self.table("archive",-10.2,-11.52,3.3,1.14)
        book=self.group("book",desk)
        self.solid(book,"ClothCover",(-10.72,.976,-11.51),(.59,.065,.41),GREEN)
        for j in range(6):
            self.solid(book,"BookSignature",(-10.72,1.011+j*.006,-11.51),(.56,.006,.39),PAPER)
        hinge=self.group("book_hinge",book)
        c.xform(hinge,ws=True,t=(-10.72,1.055,-11.51))
        self.solid(hinge,"Page",(-10.58,1.056,-11.51),(.275,.008,.375),PAPER)
        for k in range(5):
            self.solid(hinge,"InkRule",(-10.67+k*.041,1.061,-11.51),(.006,.002,.291),INK)
        self.record("book","地方历史书籍翻阅模型","history",book,"沿书脊翻阅纸页，正文为示意版式。",motion="lh_page",anchorNode="LH_book_hinge")
        folder=self.group("folder",desk)
        self.solid(folder,"FolderBody",(-9.83,.978,-11.52),(.54,.061,.38),PAPER)
        flap=self.group("folder_flap",folder)
        c.xform(flap,ws=True,t=(-9.83,1.017,-11.68))
        self.solid(flap,"FolderCover",(-9.83,1.016,-11.53),(.528,.012,.293),OAK)
        self.cylinder(flap,"CordButton",(-9.83,1.027,-11.49),.031,.013,BRASS)
        self.record("folder","地方年代档案封套","history",folder,"观察封套、翻盖与棉绳扣的结构。",motion="lh_folder",anchorNode="LH_folder_flap")

        timber=self.table("timberwork",-10.25,5.13,3.25,1.03)
        core=self.group("roof_sample",timber)
        for x in (-10.78,-9.72):
            for z in (4.84,5.42):
                self.bar(core,"TimberColumn",(x,.947,z),(x,1.45,z),.049,OAK)
        for z in (4.84,5.42):
            self.solid(core,"TimberBeam",(-10.25,1.455,z),(1.27,.10,.083),OAK)
        roof=self.group("roof_lid",core)
        for side in (-1,1):
            panel=self.solid(roof,"RoofBacking",(-10.25,1.68,5.13+side*.20),(1.28,.067,.43),OAK)
            c.rotate(side*22,0,0,panel,relative=True)
            for j in range(13):
                x=-10.84+j*.097
                self.bar(roof,"RoofTile",(x,1.795,5.13),(x,1.62,5.13+side*.44),.026,INK)
        self.record("roof","瓦屋顶与梁柱剖面","timber",core,"抬升瓦屋顶后可看到两道梁与支撑柱，瓦片顺坡排列。",motion="lh_roof",anchorNode="LH_roof_lid")

    def add_cameras(self):
        original=("CAM_Entrance","CAM_InteriorWide","CAM_KeyExhibit","CAM_FeatureExhibit","CAM_Digital")
        records=[]
        for i,(key,title,_,eye,target) in enumerate(ZONES):
            name=original[i] if i<len(original) else f"CAM_LH_{key}"
            if not c.objExists(name):
                node=c.camera()[0]
                c.parent(c.rename(node,name),"GRP_CAMERAS")
            self.camera(name,title,eye,target,26,records)
        self.camera("CAM_TopStructure","全馆俯视",(49,60,51),(0,.2,-13),34,records)
        for name,title,eye,goal in (
            ("CAM_LH_detail","编钟与修复台特写",(-2.8,2,-38.75),(-2.65,1.42,-41.21)),
            ("CAM_LH_guide","本地讲解员",(-.55,1.54,13.75),(-2.8,1.32,10.77)),
            ("CAM_LH_walk","主通道步行视角",(0.1,1.7,-13),(0,1.4,-33)),
        ):
            node=c.camera()[0]
            c.parent(c.rename(node,name),"GRP_CAMERAS")
            self.camera(name,title,eye,goal,32 if "guide" in name or "detail" in name else 27,records)
        return records

    def camera(self,node,title,eye,target,focal,records):
        shape=c.listRelatives(node,shapes=True,type="camera")[0]
        c.setAttr(shape+".focalLength",focal)
        c.setAttr(shape+".nearClipPlane",.10)
        c.setAttr(shape+".farClipPlane",135)
        aim_camera(node,eye,target)
        records.append({"name":node,"title":title,"position":eye,"target":target,"focal_length":focal})
