"""Add connected teaching rooms to the current formal 008 Maya scene."""

from math import cos, radians, sin

import maya.cmds as c

from advanced_motion_geometry import bounds, short
from local_history_010 import Gallery, BRASS, GLASS, GLOW, INK, IVORY, RED, STONE

WOOD = ("ClassroomMaple", (.62,.43,.25), 0)
BLUE = ("ClassroomAcousticBlue", (.12,.23,.35), 0)
SCREEN = ("ClassroomScreenBlue", (.11,.21,.34), 0, .34)
METAL = ("ClassroomCoatedSteel", (.23,.29,.33), .3)
FLOOR = ("ClassroomFloor", (.46,.47,.50), 0)
ZONES = (
    ("entry","入口序厅",(0,14.6),(0,2.18,17.6),(0,3.63,12.5)),
    ("class","主智慧课堂",(0,6.5),(0,2.25,7.6),(0,1.92,-7.5)),
    ("tutor","AI数字人教学区",(-9.2,9.9),(-8.0,1.75,9.5),(-9.3,1.42,6.8)),
    ("theatre","沉浸式环幕教学厅",(-9.35,-19.3),(-9.35,2.3,-19.1),(-9.35,2.15,-24)),
    ("discussion","小组研讨区",(9.75,1.65),(9.75,1.75,1.85),(9.75,1.18,4.22)),
    ("practice","虚拟实践教学区",(0,-19.3),(0,2.1,-19.3),(0,1.28,-23.9)),
    ("study","AI自主学习区",(-9.8,-3.3),(-9.8,1.8,-3.0),(-11.65,1.23,-5.7)),
    ("resources","数字教学资源区",(-9,-9.8),(-9,1.9,-9.8),(-12.2,1.35,-10.7)),
    ("control","教师智能控制中心",(9.4,-19.3),(9.4,2,-19.3),(9.4,1.45,-24.4)),
    ("results","教学成果展示区",(10.4,-6.0),(10.4,1.9,-6.0),(12.65,2.15,-8.2)),
)


class Classroom(Gallery):
    def annex(self):
        c.delete("NorthWall_0176","NorthWallTrim_0177","NorthWallTrim_0178")
        self.solid(self.arch,"ClassroomFoundation",(0,-.14,-20.08),(28,.278,15.86),FLOOR)
        self.solid(self.arch,"ClassroomSill",(8.78,-.072,-12.12),(3.35,.144,.34),FLOOR)
        self.wall("AnnexLinkWest",(-3.26,2.25,-12),(20.86,4.5,.32))
        self.wall("AnnexLinkEast",(12.22,2.25,-12),(3.08,4.5,.32))
        self.solid(self.arch,"AnnexLinkHeader",(8.72,3.91,-12),(3.06,1.18,.32),IVORY)
        self.wall("AnnexNorth",(0,2.23,-28),(28,4.46,.32))
        for x in (-13.84,13.84):
            self.wall("AnnexSide",(x,2.23,-20),( .32,4.46,16))
        for x in (-4.65,4.65):
            self.wall("AcousticPartition",(x,2.23,-22.61),(.22,4.46,10.45))
        self.solid(self.roof,"AnnexCeiling",(0,4.54,-20),(28,.17,16),IVORY)
        for x in (-11.85,-6.95,-2.4,2.4,6.95,11.85):
            self.solid(self.roof,"LinearLightHousing",(x,4.364,-22.23),(.16,.10,9.05),METAL)
            self.solid(self.roof,"LinearLightDiffuser",(x,4.305,-22.23),(.116,.020,8.96),GLOW)
        for key,_,_,_,target in ZONES[3:]:
            if key not in {"theatre","practice","control"}:
                continue
            x = target[0]
            self.solid(self.arch,"TeachingPortalHeader",(x,3.68,-17.1),(7.72,.82,.24),BLUE)
            for side in (-1,1):
                self.solid(self.arch,"TeachingPortalPost",(x+side*3.81,1.81,-17.1),(.15,3.62,.24),WOOD)
        for z in (-14.67,-16.31):
            self.solid(self.arch,"AnnexPathInlay",(0,.004,z),(26.3,.006,.038),STONE)

    def nameplates(self):
        entrance=self.group("portal",self.arch)
        for x in (-2.29,2.29):
            self.solid(entrance,"AnodizedPortalJamb",(x,1.89,12.43),(.18,3.78,.23),METAL)
        self.solid(entrance,"EntranceCanopy",(0,4.42,12.53),(5.14,.19,1.02),METAL)
        self.sign(entrance,"c8-entry",(0,3.85,12.59),4.75,.68)
        self.record("portal","沉浸式思政课堂立体门头","entry",entrance,"从南侧通行入口进入。可由地图前往课堂及北侧教学厅。",[0,2.1,17.2],anchor=[0,3.90,12.65],panel="map")
        signs={
            "class":(0,3.69,8.7),"tutor":(-9.3,3,8.3),"theatre":(-9.35,3.68,-16.93),
            "discussion":(9.75,2.61,4.2),"practice":(0,3.68,-16.93),
            "study":(-11.65,2.42,-5.2),"resources":(-11.9,2.58,-10.1),
            "control":(9.4,3.68,-16.93),"results":(11.8,3.1,-8.25),
        }
        for key,xyz in signs.items():
            self.sign(self.show,"c8-"+key,xyz,2.54,.42)
        door=self.group("classroom_entry_door",self.show)
        for side,key in ((-1,"west"),(1,"east")):
            x=1.063*side
            node=self.group("classroom_door_"+key,door)
            self.solid(node,"EntryGlass",(x,1.515,12.06),(2.04,2.97,.037),GLASS)
            for y in (.087,2.965):
                self.solid(node,"DoorRail",(x,y,12.06),(2.065,.096,.053),METAL)
            self.solid(node,"GlassSafetyMark",(x,1.14,12.084),(1.94,.056,.009),IVORY)
            for dx in (-1.007,1.007):
                self.solid(node,"Stile",(x+dx,1.519,12.06),(.043,2.80,.058),METAL)
        self.record("doors","入口玻璃滑门","entry",door,"进入感应区时玻璃门打开，也可在卡片中播放。",[0,1.86,15.4],
                    anchor=[0,2.24,12.12],motion="cr_doors")

    def seats(self, original):
        rows = []
        obstacles = {}
        for proxy in original:
            if "StudentSeat" in proxy["name"]:
                obstacles[tuple(round(v,2) for v in proxy["position"][::2])] = proxy
        # The Maya base already contains four detailed rows. Share each fourth-row mesh for the fifth row.
        for row in range(1,6):
            for column,x in enumerate((-6.4,-4.9,-3.4,-1.9,1.9,3.4,4.9,6.4),1):
                key=f"{row:02d}-{column:02d}"
                if row==5:
                    source=f"StudentSeat_04_{column:02d}"
                    node=c.duplicate(source,instanceLeaf=True,returnRootsOnly=True,name=f"StudentSeat_05_{column:02d}")[0]
                    c.move(0,0,2.27,node,relative=True,worldSpace=True)
                    self.obstacle(f"StudentDesk_05_{column:02d}",(x,.39,4.70),(1.16,.78,.66))
                    self.obstacle(f"StudentSeat_05_{column:02d}",(x,.43,5.35),(.53,.86,.54))
                z=round(-3.73+(row-1)*2.27,2)
                if row<5 and (x,z) not in obstacles:
                    raise ValueError(f"Missing existing seat proxy {key}")
                node=f"StudentSeat_{row:02d}_{column:02d}"
                center,extent=bounds(node)
                if abs(center[0]-x)>.12 or not 1.05<extent[2]<1.65:
                    raise ValueError(f"Unexpected seat geometry {node}: {center}, {extent}")
                rows.append({"id":f"seat-{key}","node":node,"title":f"第 {row} 排第 {column} 座",
                             "position":[x,.86,z],"eye":[x,1.18,z],"target":[0,1.92,-7.83],
                             "sitting_anchor":[x,.47,z],"view":[x,1.80,z+.86]})
        return rows

    def monitor(self,parent,label,x,y,z,width,height):
        self.solid(parent,label+"Mount",(x,y-.31,z-.09),(.14,.37,.10),METAL)
        self.solid(parent,label+"Frame",(x,y,z),(width,height,.083),INK)
        self.solid(parent,label+"Surface",(x,y,z+.044),(width-.072,height-.072,.009),SCREEN)
        self.solid(parent,label+"Indicator",(x+width*.43,y-height*.47,z+.048),(.015,.013,.004),GLOW)

    def table(self,parent,x,z,width,depth):
        self.solid(parent,"MapleWorktop",(x,.755,z),(width,.052,depth),WOOD)
        for side in (-1,1):
            xx=x+side*(width/2-.13)
            self.solid(parent,"SteelTablePedestal",(xx,.37,z),(.055,.74,depth-.15),METAL)
        self.solid(parent,"CableRail",(x,.64,z-.20),(width-.16,.11,.098),METAL)

    def theatre(self):
        node=self.group("classroom_cinema",self.show)
        cx,cz=-9.35,-22.90
        segments=18
        for i in range(segments):
            angles=[radians(-135+270*(i+j)/segments) for j in (0,1)]
            arc=[(cx+3.78*sin(a),cz-3.78*cos(a)) for a in angles]
            self.mesh(node,"C8_DisplayHousing",[(x,y,z) for y in (.58,3.14) for x,z in arc],[(0,1,3,2)],INK)
            trim=angles[0]+.006,angles[1]-.006
            display=[(cx+3.747*sin(a),cz-3.747*cos(a)) for a in trim]
            self.mesh(node,"C8_DisplayTile",[(x,y,z) for y in (.73,2.98) for x,z in display],[(0,1,3,2)],SCREEN)
        for row,z in enumerate((-22.0,-20.69)):
            for x in (-10.98,-10.15,-8.55,-7.72):
                floor=.10*row
                self.solid(node,"CinemaSeat",(x,.435+floor,z),(.66,.13,.48),BLUE)
                self.solid(node,"CinemaBack",(x,.704+floor,z+.21),(.64,.54,.084),BLUE)
                self.solid(node,"CinemaPedestal",(x,.205+floor,z),(.13,.41,.14),METAL)
                for dx in (-.36,.36):
                    self.solid(node,"CinemaArm",(x+dx,.58+floor,z+.035),(.061,.077,.42),METAL)
                self.obstacle(f"CinemaSeat_{x}_{row}",(x,.48,z),(.71,.89,.56))
        self.record("cinema","270度环形教学屏","theatre",node,"十八块显示段围成 270 度观看面。观察屏幕接缝和两排座位的通行关系。",
                    [-9.35,2.3,-19.1],anchor=[-9.35,2.20,-26.6])
        for x in (-13.43,-5.27):
            for y in (1.15,2.87):
                self.solid(node,"CinemaSpeaker",(x,y,-24.72),(.24,.48,.31),METAL)

    def other_zones(self):
        practice=self.group("classroom_practice",self.show)
        for x in (-2.65,2.65):
            self.table(practice,x,-24.7,2.25,1.01)
            self.monitor(practice,"PracticeDisplay",x,1.19,-25.0,.69,.43)
            self.obstacle(f"PracticeBench_{x}",(x,.49,-24.7),(2.25,.98,1.01))
        for side in (-1,1):
            self.solid(practice,"SafetyLine",(side*1.52,.007,-23.30),(.046,.010,4.32),BRASS)
        self.record("practice","虚拟实践工作站","practice",practice,"打开跨场馆实践可进入已有场景。现场实训设备接入需单独配置。",
                    [0,1.9,-21.5],anchor=[0,1.19,-24.65],activity="missions")

        control=self.group("classroom_control",self.show)
        self.table(control,9.4,-24.6,5.5,1.14)
        for x in (7.36,8.38,9.4,10.42,11.44):
            self.monitor(control,"ControlDisplay",x,1.20,-24.95,.87,.51)
        for x in (7.05,11.75):
            self.solid(control,"ControllerRack",(x,.36,-24.61),(.64,.70,.61),METAL)
            for i in range(5):
                self.solid(control,"RackVent",(x,.19+i*.073,-24.296),(.43,.024,.012),INK)
        self.obstacle("ControlDesk",(9.4,.50,-24.6),(5.5,1.0,1.14))
        self.record("control","多屏教师控制台","control",control,"教师从这里打开已绑定课程并管理当前教学房间。",
                    [9.4,1.88,-22.8],activity="control")

        study=self.group("classroom_study",self.show)
        for z in (-5.17,-6.86,-8.55):
            self.table(study,-11.63,z,1.49,1.03)
            self.monitor(study,"StudyDisplay",-11.63,1.18,z-.32,.67,.40)
            self.solid(study,"HeadphoneStand",(-11.05,1.01,z),(.04,.46,.062),METAL)
            self.cylinder(study,"HeadphoneEarCup",(-11.05,1.245,z),.071,.061,INK,(1,0,0))
        self.obstacle("StudyBays",(-11.63,.58,-6.86),(1.49,1.16,4.44))
        self.record("study","独立学习工位与耳机","study",study,"从课程智能体入口访问可用服务及课程资源。",[-9.3,1.80,-6.66],activity="study")

        books=self.group("classroom_resources",self.show)
        for side in (-1,1):
            self.solid(books,"BookcaseUpright",(-11.84+side*1.35,1.1,-11.39),(.089,2.2,.39),WOOD)
        for y in (.19,.66,1.16,1.65,2.17):
            self.solid(books,"BookcaseShelf",(-11.84,y,-11.39),(2.68,.045,.39),WOOD)
        for level,y in enumerate((.84,1.34,1.83)):
            for i in range(20):
                self.solid(books,"TextbookSpine",(-13.05+i*.121,y+(i%4)*.011,-11.36),(.098,.302+(i%4)*.023,.241),
                           (BLUE,RED,IVORY,WOOD)[(i+level)%4])
        self.obstacle("Bookshelves",(-11.84,1.1,-11.39),(2.78,2.20,.41))
        self.record("resources","数字教学教材资源架","resources",books,"从课程页面查看已发布且有权访问的教材、微课和附件。",[-9.3,1.82,-9.4],activity="control")

        results=self.group("classroom_results",self.show)
        for z in (-8.7,-7.26,-5.82):
            self.solid(results,"ResultBacking",(13.48,1.87,z),(.18,1.44,1.32),METAL)
            self.solid(results,"ResultPanel",(13.38,1.87,z),(.031,1.33,1.20),SCREEN)
            self.solid(results,"ResultShelf",(13.31,1.11,z),(.36,.11,1.29),WOOD)
        self.record("results","教学成果展示墙","results",results,"学习记录和成绩以关联课程中的实际发布结果为准。",[10.75,1.75,-7.1],activity="control")

    def motions(self, clips):
        self.e.begin("cr_doors",680,776)
        for side,tag in ((-1,"west"),(1,"east")):
            self.e.track(self.e.lookup("LH_classroom_door_"+tag),"translateX",[0,side*1.97,side*1.97,0],[0,.26,.82,1])
        clips["cr_doors"]={
            "id":"cr_doors","title":"玻璃滑门开合","asset_id":"cr-doors","asset_title":"入口玻璃滑门",
            "hotspot_id":"cr-doors","start_frame":680,"end_frame":776,"duration_seconds":4,"loop":False,"shared":False,
            "collision_nodes":["LH_classroom_door_west","LH_classroom_door_east"],
            "focus":{"position":[0,1.86,15.4],"target":[0,1.58,12.1]},
            "teaching":"观察门扇沿上导轨平移。","steps":["在入口感应区停留","观察门扇打开","等待并查看复原"],
        }
