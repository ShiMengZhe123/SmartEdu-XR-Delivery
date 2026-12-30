"""Connected teaching wings and original mechanical exhibits for three formal galleries."""

from math import cos, pi, sin

import maya.cmds as c

from advanced_motion_geometry import bounds, short
from local_history_010 import BRASS, GLASS, GLOW, INK, IVORY, OAK, RED, STONE, Gallery

BLUE = ("WingsBlue", (.09, .27, .40), .15)
METAL = ("WingsSteel", (.45, .50, .52), .66)
GREEN = ("WingsTerrain", (.22, .37, .20), 0)
PAPER = ("WingsPaper", (.82, .70, .50), 0)
BRICK = ("WingsBrick", (.28, .26, .24), 0)

SCENES = {
    "002": ("革命历史纪念馆", 26, 34, 36, 2229, BRICK, (
        ("chronicle","革命历史长廊","timeline"), ("base","红色根据地专题","terrain"),
        ("dabie","大别山精神专题区","terrain"), ("life","历史生活复原区","cave"),
        ("signals","历史通信展区","telegraph"), ("practice","沉浸式实践教学区","bench"),
    ), (
        ("MeetingRoom","历史会议室","conference"), ("BrickLane","历史街巷","lane"),
        ("Documents","历史文献档案区","archive"), ("CommunicationAndLight","革命文化传播区","printing"),
        ("MemorialRelief","英模事迹纪念区","memorial"),
    )),
    "003": ("中国精神谱系馆", 28, 30, 30, 2218, RED, (
        ("mountain","井冈山精神专题","terrain"), ("march","长征精神专题","timeline"),
        ("yanan","延安精神专题","cave"), ("science","两弹一星精神专题","satellite"),
        ("ecology","抗洪及生态奉献专题","flume"), ("practice","精神传承实践区","bench"),
    ), (
        ("SpiralLantern","精神谱系中央大厅","network"), ("SpiritAlcove1","伟大建党精神专题","foundation"),
        ("SpiritAlcove3","西柏坡精神专题","xibaipo"), ("SpiritAlcove4","雷锋精神专题","volunteer"),
        ("SpiritAlcove5","新时代精神专题","newera"),
    )),
    "004": ("改革开放成就馆", 30, 30, 38, 2233, BLUE, (
        ("xiaogang","小岗村专题区","terrain"), ("market","年代商业街区","shop"),
        ("rail","交通发展展区","rail"), ("farming","农业现代化展区","terrain"),
        ("bridge","基础设施建设区","bridge"), ("trade","对外开放及贸易区","crane"),
        ("digital","科技及数字经济区","timeline"), ("practice","综合发展实践区","bench"),
    ), (
        ("PeriodHome","年代家庭生活区","home"), ("IndustrialWorkcell","工业发展展区","industry"),
        ("FutureCity","城市发展展区","city"), ("DigitalStation","人民生活成就区","livelihood"),
        ("Bicycle","传统自行车","bicycle"), ("TreadleSewing","脚踏缝纫机","sewing"),
    )),
}


class TeachingWing(Gallery):
    profiles = SCENES
    excluded_zones = {"bicycle","sewing"}
    room_notes = {}

    def __init__(self, exhibit, textures, code):
        super().__init__(exhibit, textures)
        self.code=code
        self.title,self.width,self.depth,self.extension,self.wall_index,self.accent,self.rooms,self.original=self.profiles[code]
        self.half=self.width/2
        self.splice=-self.depth/2
        self.end=self.splice-self.extension
        self.zones=[]
        self.motion=[]
        self.exports=[]
        self.links={}

    def part(self,key,parent,at):
        node=self.group(self.code+"_"+key,parent)
        c.xform(node,ws=True,t=at)
        return node

    def add_zone(self,key,label,eye,target):
        self.zones.append({"id":key,"label":label,"arrival":[eye[0],eye[2]],"position":eye,"target":target})

    def slab(self,parent,label,center,size,mat):
        return self.solid(parent,label,center,size,mat)

    def shell(self):
        index=self.wall_index % 1000
        c.delete(f"NorthWall_{index:04d}",f"NorthWallTrim_{index+1:04d}",f"NorthWallTrim_{index+2:04d}")
        h=self.half
        z=self.splice
        middle=(z+self.end)/2
        self.slab(self.arch,"WingFloor",(0,-.145,middle),(self.width,.288,self.extension-.018),STONE)
        self.slab(self.arch,"PassageSill",(0,-.075,z), (self.width,.147,.125),STONE)
        for x in (-h,h):
            self.wall("WingOuterSide"+str(x),(x,2.4,middle),(.32,4.8,self.extension))
        self.wall("WingNorth",(0,2.4,self.end),(self.width,4.8,.31))
        # The original title and north teaching panels stay in place between two portals.
        for x,width in ((0,9.15),(-h+.95,1.90),(h-.95,1.90)):
            self.wall("SplicePier"+str(x),(x,2.55,z),(width,5.1,.32))
        for side in (-1,1):
            x=side*(self.half/2+1.33)
            self.slab(self.arch,"SpliceHeader",(x,4.48,z),(h-5.95,1.25,.32),self.accent)
        self.slab(self.roof,"WingCeiling",(0,4.86,middle),(self.width,.115,self.extension),IVORY)
        for i in range(8):
            zz=z-2.25-i*(self.extension-3)/8
            for x in (-h*.52,h*.52):
                self.slab(self.roof,"SuspendedLight",(x,4.54,zz),(4.4,.17,.19),INK)
                self.slab(self.roof,"Diffuser",(x,4.445,zz),(4.29,.028,.136),GLOW)
        for x in (-2.34,2.34):
            self.slab(self.arch,"AisleInlay",(x,.0045,middle),(.033,.009,self.extension-.08),BRASS)

    def entrance(self):
        z=self.depth/2
        node=self.part("portal",self.arch,(0,0,z))
        self.slab(node,"NameplateFrame",(0,4.59,z+.42),(5.58,.89,.34),self.accent)
        self.sign(node,self.code+"-entry",(0,4.59,z+.61),5.29,.68)
        self.slab(node,"CrownLight",(0,4.993,z+.635),(5.22,.044,.154),GLOW)
        self.slab(node,"EntryApron",(0,-.078,z+3.4),(7,.15,6.95),STONE)
        for x in (-2.48,2.48):
            self.slab(node,"EntryPilaster",(x,2.06,z+.43),(.26,4.12,.18),self.accent)
        # Hinged display leaves are driven by the existing motion player.
        door=self.part("doors",self.show,(0,0,z))
        tracks=[]
        colliders=[]
        for side,label in ((-1,"west"),(1,"east")):
            x=side*1.017
            leaf=self.part("door_"+label,door,(x,0,z))
            self.slab(leaf,"DoorGlass",(x,1.51,z),(1.978,2.83,.031),GLASS)
            for y in (.105,2.933):
                self.slab(leaf,"DoorTrack",(x,y,z),(2.01,.09,.06),METAL)
            for edge in (-.976,.976):
                self.slab(leaf,"DoorStile",(x+edge,1.52,z),(.041,2.76,.058),METAL)
            tracks.append((leaf,"translateX",[0,side*1.89,side*1.89,0]))
            colliders.append(leaf)
        self.add_zone("entry","入口序厅",[0,2.05,z+6.35],[0,3.61,z+.51])
        self.record("title",self.title+"立体门头","entry",node,"在入口门框上观察中文牌面、金属灯槽和厚度。",
                    [0,2.05,z+6.35],anchor=[2.63,4.58,z+.678])
        self.record("doors","入口玻璃滑门","entry",door,"观察两扇玻璃门沿导轨分开并复位。",
                    [0,1.78,z+3.65],anchor=[0,2.20,z+.19],motion="wing_"+self.code+"_door")
        self.exports.extend(((node,"入口系统_"+self.title+"立体门头","title"),(door,"入口系统_玻璃滑门","doors")))
        self.motion.append(("door","玻璃门开合","doors",tracks,colliders,["播放滑门","观察两侧导轨","复原门扇"]))

    def bench(self,root,x,z,width=3,depth=1.15):
        self.slab(root,"Worktop",(x,.84,z),(width,.086,depth),OAK)
        for dx in (-width*.39,width*.39):
            self.slab(root,"Pedestal",(x+dx,.39,z),(.12,.78,depth*.81),INK)
        self.slab(root,"Apron",(x,.74,z-.39),(width*.92,.19,.091),BRASS)
        self.obstacle(short(root),(x,.45,z),(width,.96,depth))

    def terrain(self,root,x,z,key):
        self.bench(root,x,z,4.9,2.25)
        n=22
        top = None
        for shelf in range(3):
            scale=(1,.81,.62)[shelf]
            layer=self.part(key+"_level_"+str(shelf),root,(x,0,z))
            ring=[]
            for y in (.889+shelf*.18,1.045+shelf*.18):
                ring.extend((x+2.25*scale*cos(i*2*pi/n)*(1+.08*sin(i*3*2*pi/n)),y,
                             z+.96*scale*sin(i*2*pi/n)) for i in range(n))
            faces=[tuple(reversed(range(n,2*n))),tuple(range(n))]
            faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
            self.mesh(layer,"WingReliefContour",ring,faces,(STONE, GREEN, PAPER)[shelf])
            top = layer
            if shelf:
                self.motion_tracks.append((layer,"translateY",[0,.23*shelf,.23*shelf,0]))
        for i in range(5):
            xx=x-1+i*.49
            self.slab(top,"ReliefSettlement",(xx,1.512,z+.12*sin(i)),(.21,.22,.19),OAK)
            for side in (-1,1):
                cap=self.slab(top,"ReliefRoof",(xx+side*.055,1.645,z+.12*sin(i)),(.15,.044,.24),INK)
                c.rotate(0,0,-side*24,cap,relative=True)

    def telegraph(self,root,x,z,key):
        self.bench(root,x,z,3.5)
        self.slab(root,"BakeliteBase",(x,.97,z),(1.36,.17,.70),INK)
        self.slab(root,"MetalBed",(x,1.069,z),(1.31,.044,.65),BRASS)
        axis=self.part(key+"_key",root,(x,1.26,z-.20))
        for dx in (-.24,.24):
            self.cylinder(root,"Support",(x+dx,1.17,z-.20),.077,.19,BRASS)
        self.cylinder(root,"Pivot",(x,1.26,z-.20),.037,.61,METAL,(1,0,0))
        self.bar(axis,"KeyLever",(x,1.26,z-.28),(x,1.26,z+.31),.028,BRASS)
        self.cylinder(axis,"KeyCap",(x,1.29,z+.32),.108,.059,INK)
        for i in range(16):
            self.cylinder(root,"CoilTurn",(x-.125+i*.016,1.124,z+.19),.053,.010,BRASS,(1,0,0),16)
        self.cylinder(root,"Contact",(x,1.15,z+.272),.029,.091,METAL)
        self.motion_tracks.append((axis,"rotateX",[0,14,0,14,0,14,0]))

    def satellite(self,root,x,z,key):
        self.bench(root,x,z,5.6)
        body_y=1.78
        self.cylinder(root,"MockSatelliteMast",(x,1.23,z),.081,.70,METAL)
        self.cylinder(root,"SatelliteBus",(x,body_y,z),.34,.68,BRASS,(0,1,0),8)
        self.cylinder(root,"Antenna",(x,2.19,z),.246,.079,METAL)
        self.bar(root,"AntennaRod",(x,2.20,z),(x,2.44,z),.027,METAL)
        for side in (-1,1):
            hinge=self.part(key+"_hinge_"+str(side+1),root,(x+side*.335,body_y,z))
            self.cylinder(root,"PanelPin",(x+side*.34,body_y,z),.057,.52,INK,(0,0,1))
            self.slab(hinge,"Frame",(x+side*.96,body_y,z),(1.22,.066,.54),METAL)
            for i in range(8):
                for j in (-1,1):
                    self.slab(hinge,"PhotovoltaicCell",(x+side*(.42+i*.15),body_y+.041,z+j*.134),
                              (.135,.014,.24),BLUE)
            self.motion_tracks.append((hinge,"rotateZ",[side*80,side*80,0,0]))

    def crane(self,root,x,z,key):
        self.bench(root,x,z,5.4,2.2)
        for dx in (-1.6,1.6):
            for dz in (-.63,.63):
                self.slab(root,"GantryColumn",(x+dx,1.72,z+dz),(.12,1.65,.12),BLUE)
                self.bar(root,"Brace",(x+dx,2.41,z+dz),(x+dx*.74,2.08,z+dz),.034,METAL)
        for dz in (-.63,.63):
            self.slab(root,"GantryRail",(x,2.60,z+dz),(3.39,.14,.12),BLUE)
        trolley=self.part(key+"_trolley",root,(x-1.1,2.51,z))
        self.slab(trolley,"TravelCar",(x-1.1,2.51,z),(.38,.12,1.39),METAL)
        cargo=self.part(key+"_load",trolley,(x-1.10,1.15,z))
        self.slab(cargo,"ContainerBox",(x-1.10,1.15,z),(.73,.49,.54),RED)
        for i in range(10):
            self.slab(cargo,"ContainerCorrugation",(x-1.431+i*.075,1.15,z+.278),(.025,.455,.017),BRASS)
        cable=self.part(key+"_cable",trolley,(x-1.10,2.43,z))
        for dx in (-.22,.22):
            self.bar(cable,"HoistCable",(x-1.10+dx,2.43,z),(x-1.10+dx,1.40,z),.012,INK)
        self.motion_tracks.extend(((trolley,"translateX",[0,0,2.19,2.19]),
                                   (cargo,"translateY",[0,.66,.66,0]),
                                   (cable,"scaleY",[0,-.64,-.64,0])))

    def rail(self,root,x,z,key):
        self.bench(root,x,z,6.4,1.58)
        for i in range(27):
            self.slab(root,"Sleeper",(x-2.98+i*.23,.90,z),(.098,.046,.91),STONE)
        for dz in (-.31,.31):
            self.slab(root,"SteelRail",(x,.953,z+dz),(6.12,.062,.058),METAL)
        car=self.part(key+"_car",root,(x-1.35,1.30,z))
        stations=[(-1.29,.22,1.16,1.44),(-1.08,.32,1.15,1.61),(-.73,.34,1.11,1.69),(1.13,.34,1.10,1.69)]
        points=[]
        for dx,ww,b,t in stations:
            points.extend((x-1.35+dx,y,z+dz) for y,dz in ((b,-ww),(b,ww),(t-.045,ww),(t,0),(t-.045,-ww)))
        faces=[tuple(range(5)),tuple(reversed(range(15,20)))]
        for j in (0,5,10):
            faces.extend((j+i,j+i+5,j+(i+1)%5+5,j+(i+1)%5) for i in range(5))
        body=self.mesh(car,"WingsRailCarShell",points,faces,IVORY)
        c.polySoftEdge(body,angle=45,constructionHistory=False)
        for dz in (-.344,.344):
            for i in range(6):
                self.slab(car,"InsetRailWindow",(x-1.93+i*.283,1.50,z+dz),(.209,.139,.009),BLUE)
        for dx in (-.63,.64):
            ax=x-1.35+dx
            self.slab(car,"Bogie",(ax,1.13,z),(.32,.13,.65),INK)
            pivot=self.part(f"{key}_axle_{1 if dx<0 else 2}",car,(ax,1.09,z))
            for dz in (-.31,.31):
                self.cylinder(pivot,"RailWheel",(ax,1.09,z+dz),.11,.043,INK,(0,0,1))
            self.motion_tracks.append((pivot,"rotateZ",[0,-288,-576,-864,-1152,-1440]))
        self.motion_tracks.append((car,"translateX",[0,2.76]))

    def flume(self,root,x,z,key):
        self.bench(root,x,z,4.2,1.52)
        for dz in (-.48,.48):
            self.slab(root,"FloodBank",(x,1.01,z+dz),(3.92,.28,.29),STONE)
        self.slab(root,"ChannelBed",(x,.89,z),(3.8,.071,.66),GREEN)
        self.slab(root,"TeachingWater",(x,.952,z),(3.77,.035,.65),BLUE)
        gate=self.part(key+"_gate",root,(x,1.12,z))
        for dz in (-.37,.37):
            self.slab(root,"SluicePost",(x,1.32,z+dz),(.125,.90,.121),METAL)
        self.slab(gate,"GateLeaf",(x,1.15,z),(.072,.42,.67),BRASS)
        self.motion_tracks.append((gate,"translateY",[0,.39,.39,0]))

    def timeline(self,root,x,z,key):
        self.bench(root,x,z,4.2)
        self.slab(root,"Rail",(x,1.035,z),(4.06,.082,.30),BRASS)
        for i in range(5):
            xx=x-1.6+i*.80
            self.slab(root,"IndexPlate",(xx,1.38,z-.10),(.43,.72,.138),self.accent)
            self.cylinder(root,"IndexButton",(xx,1.13,z+.22),.065,.052,METAL)
        slider=self.part(key+"_slider",root,(x-1.6,1.12,z+.20))
        self.cylinder(slider,"SlidingCursor",(x-1.6,1.12,z+.20),.104,.053,GLOW)
        self.motion_tracks.append((slider,"translateX",[0,.8,1.6,2.4,3.2]))

    def cave(self,root,x,z,key):
        # An editable half-barrel shell built from radial masonry segments.
        for i in range(16):
            a=i*pi/16
            b=(i+1)*pi/16-.013
            points=[(x+r*cos(u),.48+r*sin(u),z+dz)
                    for dz in (-1.6,1.0) for r,u in ((2.25,a),(2.25,b),(2.02,b),(2.02,a))]
            self.mesh(root,"WingVaultSegment",points,[(0,1,2,3),(7,6,5,4),(1,0,4,5),(2,1,5,6),(3,2,6,7),(0,3,7,4)],STONE)
        self.slab(root,"InteriorRear",(x,1.15,z-1.47),(3.36,2.28,.23),PAPER)
        self.slab(root,"TimberBed",(x-1.05,.39,z-.24),(1.03,.58,1.67),OAK)
        self.slab(root,"Mattress",(x-1.05,.725,z-.24),(.99,.14,1.58),PAPER)
        self.slab(root,"BookTable",(x+.86,.75,z-.56),(1.13,.11,.55),OAK)
        self.obstacle(key+"rear",(x,1.22,z-1.48),(3.4,2.5,.27))

    def shop(self,root,x,z,key):
        self.bench(root,x,z,4.4,1.0)
        for dx in (-2.09,2.09):
            self.slab(root,"ShopPost",(x+dx,1.38,z-.35),(.14,2.76,.14),OAK)
        for y in (1.2,1.58,1.96):
            self.slab(root,"DisplayShelf",(x,y,z-.64),(4.05,.055,.33),OAK)
            for i in range(8):
                self.cylinder(root,"CeramicJar",(x-1.72+i*.47,y+.153,z-.65),.079+(i%3)*.015,.25,PAPER)
        self.slab(root,"ShopCanopy",(x,2.69,z-.26),(4.47,.15,1.23),self.accent)

    def bridge(self,root,x,z,key):
        self.bench(root,x,z,5.4,1.63)
        for dx in (-1.7,1.7):
            self.slab(root,"Pier",(x+dx,1.21,z),(.49,.67,1.10),STONE)
        deck=self.part(key+"_deck",root,(x,1.57,z))
        self.slab(deck,"BridgeSpan",(x,1.58,z),(4.45,.17,.80),METAL)
        for dz in (-.39,.39):
            self.bar(deck,"SafetyRail",(x-2.14,1.79,z+dz),(x+2.14,1.79,z+dz),.023,BLUE)
            for i in range(9):
                xx=x-2.04+.51*i
                self.bar(deck,"RailPost",(xx,1.67,z+dz),(xx,1.79,z+dz),.018,BLUE)
        self.motion_tracks.append((deck,"translateY",[.48,.48,0,0]))

    def build_rooms(self):
        row_count=(len(self.rooms)+1)//2
        depth=self.extension/row_count
        for index,(key,title,kind) in enumerate(self.rooms):
            side=-1 if index%2==0 else 1
            row=index//2
            x=side*(self.half*.54+.65)
            z=self.splice-depth*(row+.53)
            r=self.part(key,self.show,(x,0,z))
            self.motion_tracks=[]
            if kind=="bench":
                self.bench(r,x,z,4)
                self.slab(r,"HandsOnPanel",(x,1.30,z-.25),(2.49,.84,.20),self.accent)
            else:
                getattr(self,kind)(r,x,z,key)
            sign_z=z-2.05
            self.slab(r,"TopicSupport",(x,2.71,sign_z),(3.50,.66,.17),self.accent)
            for offset in (-1.57,1.57):
                self.slab(r,"DisplayPier",(x+offset,1.40,sign_z),(.085,2.80,.12),METAL)
            self.sign(r,self.code+"-"+key,(x,2.71,sign_z+.129),3.35,.48)
            if row<row_count-1:
                px=side*(self.half+2.55)/2
                self.wall("RoomPartition"+str(index),(px,1.65,self.splice-depth*(row+1)),(self.half-2.55,3.3,.19))
            eye=[x,1.79,z+3.08]
            target=[x,1.44,z]
            self.add_zone(key,title,eye,target)
            note={
                "terrain":"分开等高层查看地形。建筑位置和比例为原创教学示意。",
                "telegraph":"观察按键、支点、线圈及触点，了解开关电路。",
                "satellite":"观察铰链和帆板展开。模型仅用于和平航天原理教学。",
                "crane":"观察起升、横移和落位的先后关系，模型采用教学比例。",
                "rail":"沿轨道观察车体、转向架和轮轴。运行速度及车体为教学示意。",
                "flume":"比较水闸开闭和河床结构，水位为教学示意。",
                "timeline":"移动索引指针，按顺序观察五个节点的相对位置。",
                "bridge":"观察梁体落在双桥墩支承上，模型采用教学比例。",
            }.get(kind,"观察空间构件及陈设，可在导览面板打开教学活动。")
            self.record(key,title,key,r,self.room_notes.get(kind,note),eye,anchor=[x,1.52,z+.38])
            self.exports.append((r,title,key))
            if self.motion_tracks:
                clip="wing_"+self.code+"_"+key
                self.assets[-1]["motion"]=clip
                self.motion.append((key,title+"结构演示",key,self.motion_tracks,[],["观察初始结构","播放并观察工作机构","复原到初始状态"]))

    def existing(self, proxies):
        for node,label,key in self.original:
            center,ext=bounds(node)
            x,y,z=center
            candidates=[
                [x-3.0,1.85,z+ext[2]/2+1.40],[x+3,1.85,z+ext[2]/2+1.4],
                [x,1.85,z-ext[2]/2-1.55],[x,1.85,z+ext[2]/2+1.55],
            ]
            view=next((p for p in candidates if abs(p[0])<self.half-.75 and not blocked(p,proxies)),None)
            if view is None:
                raise ValueError(f"No view for {node}")
            if key not in self.excluded_zones:
                self.add_zone(key,label,view,center)
            self.links[self.code+"-"+node.lower()]=node
            self.exports.append((node,label,key))
        if self.code=="004":
            eye=[-10.8,1.9,-10]
            self.add_zone("history","改革开放历史长廊",eye,[-14.1,1.8,-8.1])

    def bake(self,clips):
        start=max(row["end_frame"] for row in clips.values())+20
        for key,title,target,tracks,colliders,steps in self.motion:
            clip=f"wing_{self.code}_{key}"
            row=next(row for row in self.assets if row["id"]==target)
            self.e.begin(clip,start,start+96)
            for node,attribute,values in tracks:
                self.e.track(node,attribute,values,[0,.25,.75,1] if key=="door" else None)
            clips[clip]={"id":clip,"title":title,"asset_id":"wg-"+target,"asset_title":row["title"],
                         "hotspot_id":"wg-"+target,"start_frame":start,"end_frame":start+96,"duration_seconds":4,
                         "loop":False,"shared":False,"collision_nodes":[short(node) for node in colliders],
                         "focus":{"position":row["view"],"target":row["anchor"]},"teaching":row["description"],"steps":steps}
            start+=108


def blocked(point,boxes):
    x,_,z=point
    return any(abs(x-p["position"][0])<p["size"][0]/2+.34 and abs(z-p["position"][2])<p["size"][2]/2+.34
               and p["position"][1]-p["size"][1]/2<1.78 and p["position"][1]+p["size"][1]/2>.04 for p in boxes)
