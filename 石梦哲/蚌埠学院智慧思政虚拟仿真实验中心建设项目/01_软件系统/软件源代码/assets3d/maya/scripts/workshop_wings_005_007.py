"""Theme-specific exhibits in the existing 005–007 formal scenes."""

from math import cos, pi, sin

import maya.cmds as c

from advanced_motion_geometry import bounds
from local_history_010 import BRASS, GLOW, INK, IVORY, OAK, RED, STONE
from teaching_wings_002_004 import BLUE, BRICK, GREEN, METAL, PAPER, TeachingWing

PROFILES = {
    "005": ("科技创新实践馆",30,28,56,2218,BLUE,(
        ("timeline","科技发展长廊","timeline"), ("precision","精密机械实验区","gears"),
        ("vehicle","新能源汽车区","chassis"), ("manufacturing","智能制造区","sorting"),
        ("city","智慧城市展区","traffic"), ("communication","现代通信展区","network"),
        ("practice","综合仿真实训区","bench"),
    ), (
        ("Spacecraft","航天科技大厅","space"), ("OrbitalStation","空间站体验区","orbital"),
        ("RobotCell","工业机器人区","robot"), ("RailVehicle","轨道交通展区","rail"),
        ("RenewableEnergy","智慧能源区","energy"), ("ResearchBench","科研创新实验室","research"),
        ("DigitalStation","人工智能展区","ai"),
    )),
    "006": ("中华文化传承馆",30,30,38,2233,OAK,(
        ("ceramics","陶瓷文化区","porcelain"), ("painting","中国绘画区","scroll"),
        ("paper","印刷及造纸区","papermaking"), ("furniture","传统家具区","furniture"),
        ("weaving","传统织造区","loom"), ("liuchixiang","家风廉政专题区","alley"),
        ("folklore","非遗民俗区","lantern"), ("practice","综合文化实践区","bench"),
    ), (
        ("TimberGateway","中式庭院","courtyard"), ("JoineryWorkshop","榫卯工艺区","joinery"),
        ("PorcelainVessels","青花瓷教学陈列","porcelain-original"), ("BronzeWare","青铜文化区","bronze"),
        ("LiteratiStudio","书法文化区","calligraphy"), ("DigitalStation","传统建筑区","architecture"),
    )),
    "007": ("法治教育展馆",28,30,27,2218,BLUE,(
        ("civil","民事法律教育区","casefiles"), ("criminal","刑事法律教育区","casefiles"),
        ("administrative","行政法律教育区","service"), ("evidence","证据教学区","evidence"),
        ("mediation","人民调解室","mediation"), ("campus","校园法治区","campus"),
        ("privacy","网络法治与权益区","privacy"),
    ), (
        ("Courtroom","模拟法庭","court"), ("Documents","宪法教育厅","constitution"),
        ("JusticeScales","法治历史长廊","history"), ("DigitalStation","综合法治实践区","practice"),
    )),
}

DETAIL = {"005":"precision", "006":"weaving", "007":"evidence"}
GUIDE_NOTES = {
    "005": ("科技讲解员",(3.86,.005,10.72),175,(.20,.40,.48),
            "在精密机械实验区观察主动轮和从动轮，比较齿数、方向和角速度。"),
    "006": ("文化讲解员",(3.86,.005,11.72),175,(.57,.28,.21),
            "观察织机梭子穿过经线的方向，再去榫卯区查看原有木构装配。"),
    "007": ("法治教学讲解员",(3.86,.005,11.72),175,(.24,.32,.42),
            "先看证据教学台，再加入模拟庭审。教学房间可切换席位与材料讨论阶段。"),
}
COBALT = ("HeritageCobalt",(.035,.15,.37),0)
CERAMIC = ("HeritageGlaze",(.84,.84,.76),0)
ALUMINUM = ("EngineeringAluminum",(.63,.70,.74),.63)


class WorkshopWing(TeachingWing):
    profiles = PROFILES
    excluded_zones = {"porcelain-original"}
    room_notes = {
        "gears":"比较同模数 18 齿主动轮与 30 齿从动轮。反向旋转，演示角速度比为 5 比 3。",
        "sorting":"跟随工件经过检测门、分流拨板和接料道。运动路径为教学模型预设。",
        "porcelain":"观察圈足、肩腹、瓶颈、口沿及内外壁。蓝纹为原创教学演示纹样。",
        "loom":"观察梭子横穿经线，踏板随阶段摆动，卷布轴在一个循环末端推进少量。",
        "alley":"取材于桐城六尺巷的礼让主题。院墙与门楼采用原创教学构图。",
        "evidence":"打开编号材料，比较纸质文书、支付记录与聊天记录的来源和内容。",
        "mediation":"观察调解桌、记录侧和双方当事人座位。案例为课堂讨论素材。",
    }

    def gears(self, root, x, z, key):
        self.bench(root,x,z,4.9,1.82)
        for count,px,phase in ((18,x-.54,0),(30,x+.54,pi-pi/30)):
            center=(px,1.63,z)
            cog=self.part(f"{key}_gear_{count}",root,center)
            pitch=count*.0225
            radii=(pitch-.054,pitch+.041,pitch+.041,pitch-.054)
            ring=[((j+f)*2*pi/count+phase,r) for j in range(count)
                  for f,r in zip((0,.19,.59,.81),radii)]
            n=len(ring)
            points=[(px+r*cos(a),1.63+r*sin(a),z+dz) for dz in (-.063,.063) for a,r in ring]
            faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
            faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
            self.mesh(cog,f"WingGear{count}",points,faces,METAL if count==18 else BRASS)
            self.cylinder(cog,"GearCollar",center,pitch*.37,.21,ALUMINUM,(0,0,1))
            self.cylinder(root,"Shaft",center,.073,.44,INK,(0,0,1))
            self.slab(root,"BearingPedestal",(px,1.21,z-.22),(.21,.66,.23),BLUE)
            angle=360 if count==18 else -216
            self.motion_tracks.append((cog,"rotateZ",[0,angle*.25,angle*.50,angle*.75,angle]))

    def chassis(self,root,x,z,key):
        self.bench(root,x,z,5.35,1.92)
        for dz in (-.49,.49):
            self.bar(root,"FrameRail",(x-2.23,1.126,z+dz),(x+2.23,1.126,z+dz),.075,ALUMINUM)
        pack=self.part(key+"_battery",root,(x,1.21,z))
        self.slab(pack,"BatteryTray",(x,1.21,z),(2.39,.17,.87),BLUE)
        for i in range(10):
            self.slab(pack,"Module",(x-1.08+i*.24,1.327,z),(.207,.067,.76),ALUMINUM)
        for side in (-1,1):
            self.cylinder(root,"Axle",(x+side*1.77,1.19,z),.062,1.59,ALUMINUM,(0,0,1))
            for dz in (-.66,.66):
                self.cylinder(root,"LowProfileTire",(x+side*1.77,1.22,z+dz),.331,.16,INK,(0,0,1))
                self.cylinder(root,"Hub",(x+side*1.77,1.22,z+dz),.224,.18,ALUMINUM,(0,0,1))
        self.motion_tracks.append((pack,"translateY",[0,.55,.55,0]))

    def sorting(self,root,x,z,key):
        self.bench(root,x,z,5.1,1.48)
        for i in range(24):
            self.cylinder(root,"Roller",(x-2.22+i*.193,1.01,z),.061,.76,METAL,(0,0,1),16)
        for dz in (-.44,.44):
            self.slab(root,"RollerFrame",(x,1.0,z+dz),(4.69,.185,.091),BLUE)
        for dz in (-.46,.46):
            self.slab(root,"SensorPost",(x-.56,1.37,z+dz),(.12,.75,.12),INK)
        self.slab(root,"SensorCrossbeam",(x-.56,1.75,z),(.12,.105,1.08),BLUE)
        self.cylinder(root,"Detector",(x-.56,1.659,z),.061,.078,GLOW)
        cargo=self.part(key+"_cargo",root,(x-1.92,1.19,z))
        self.slab(cargo,"Workpiece",(x-1.92,1.19,z),(.32,.23,.25),BRASS)
        diverter=self.part(key+"_lever",root,(x+.91,1.19,z-.39))
        self.slab(diverter,"Diverter",(x+1.2,1.19,z-.39),(.57,.12,.045),BLUE)
        self.slab(root,"ReceivingDeck",(x+1.42,1.025,z+.55),(1.18,.092,.74),METAL)
        self.motion_tracks.extend((
            (cargo,"translateX",[0,1.34,1.34,2.95,3.42]),
            (cargo,"translateZ",[0,0,0,0,.51]),
            (diverter,"rotateY",[0,0,0,-63,-63]),
        ))

    def traffic(self,root,x,z,key):
        self.bench(root,x,z,4.7,1.68)
        self.slab(root,"Roadway",(x,.897,z),(4.52,.025,1.19),INK)
        for i in range(11):
            self.slab(root,"LaneMark",(x-2+i*.4,.916,z),(.18,.009,.023),IVORY)
        for i in range(6):
            xx=x-1.92+i*.72
            self.slab(root,"CityFacade",(xx,1.23+(i%3)*.13,z-.65),(.44,.65+(i%3)*.26,.37),METAL)
            for j in range(3):
                self.slab(root,"Glazing",(xx,1.07+j*.14,z-.46),(.32,.037,.017),BLUE)
        car=self.part(key+"_vehicle",root,(x-1.75,1.016,z+.29))
        self.slab(car,"VehicleBody",(x-1.75,1.016,z+.29),(.29,.13,.16),RED)
        self.slab(car,"VehicleRoof",(x-1.79,1.101,z+.29),(.16,.065,.14),BLUE)
        self.motion_tracks.append((car,"translateX",[0,1.37,1.37,3.52]))

    def network(self,root,x,z,key):
        self.bench(root,x,z,4.6)
        for i in range(3):
            xx=x-1.48+i*1.48
            self.slab(root,"SwitchChassis",(xx,1.048,z),(.66,.29,.51),INK)
            for j in range(5):
                self.slab(root,"Port",(xx-.24+j*.12,1.064,z+.261),(.068,.048,.009),METAL)
        self.bar(root,"CommunicationTrunk",(x-1.84,.966,z+.41),(x+1.84,.966,z+.41),.018,BLUE)
        signal=self.part(key+"_signal",root,(x-1.48,1.01,z+.41))
        self.cylinder(signal,"SignalPulse",(x-1.48,1.01,z+.41),.08,.053,GLOW)
        self.motion_tracks.append((signal,"translateX",[0,1.48,1.48,2.96]))

    def porcelain(self,root,x,z,key):
        self.bench(root,x,z,4.45,1.55)
        turn=self.part(key+"_turntable",root,(x,.96,z))
        self.cylinder(turn,"ViewingPlinth",(x,.933,z),.53,.092,INK)
        outer=[(.101,.25),(.145,.27),(.225,.28),(.37,.37),(.56,.44),(.73,.443),
               (.87,.39),(1.01,.257),(1.125,.16),(1.24,.14),(1.30,.182),(1.33,.184)]
        inner=[(h,r-.025) for h,r in reversed(outer[2:])]
        profile=[*outer,*inner,(.18,.07),(.178,.002)]
        self.lathe(turn,"CeramicClosedWall",(x,.88,z),profile,CERAMIC)
        for at in (2,4,7,10):
            h,r=outer[at]
            h2,r2=outer[at+1]
            t=.18 if at==10 else .23
            self.lathe(turn,"PorcelainBand",(x,.88,z),
                       [(h+.004,r+.002),(h+(h2-h)*t,r+(r2-r)*t+.002)],COBALT)
        self.motion_tracks.append((turn,"rotateY",[0,90,180,270,360]))

    def scroll(self,root,x,z,key):
        self.bench(root,x,z,4.2)
        painting=self.part(key+"_painting",root,(x-1.38,1.05,z))
        self.slab(painting,"PaperField",(x,1.05,z),(2.76,.024,.65),PAPER)
        for i in range(19):
            xx=x-1.2+i*.123
            self.slab(painting,"InkStudyStroke",(xx,1.068,z+.19*sin(i*.8)),(.067,.009,.26-abs(sin(i))*.12),COBALT)
        for side in (-1,1):
            self.cylinder(painting,"ScrollRoller",(x+side*1.40,1.068,z),.043,.74,OAK,(0,0,1))
        self.motion_tracks.append((painting,"scaleX",[-.77,-.77,0,0]))

    def papermaking(self,root,x,z,key):
        self.bench(root,x,z,4.6,1.7)
        self.slab(root,"VatBase",(x,.99,z),(2.14,.177,1.13),OAK)
        for dz in (-.51,.51):
            self.slab(root,"VatSide",(x,1.12,z+dz),(2.18,.23,.085),OAK)
        for dx in (-1.04,1.04):
            self.slab(root,"VatEnd",(x+dx,1.12,z),(.085,.23,1.02),OAK)
        self.slab(root,"PulpSurface",(x,1.147,z),(1.98,.018,.91),PAPER)
        mould=self.part(key+"_mould",root,(x,1.18,z))
        for dz in (-.34,.34):
            self.slab(mould,"ScreenEdge",(x,1.18,z+dz),(1.52,.058,.041),OAK)
        for dx in (-.735,.735):
            self.slab(mould,"ScreenEdge",(x+dx,1.18,z),(.04,.058,.68),OAK)
        for i in range(23):
            self.bar(mould,"ScreenSlat",(x-.68+i*.062,1.178,z-.31),(x-.68+i*.062,1.178,z+.31),.007,BRASS)
        self.motion_tracks.append((mould,"translateY",[0,.28,.44,.44]))

    def furniture(self,root,x,z,key):
        for i in range(3):
            panel=self.part(f"{key}_leaf_{i}",root,(x-1.58+i*1.05,.08,z))
            xx=x-1.055+i*1.05
            self.slab(panel,"ScreenPaper",(xx,1.24,z),(1.016,1.93,.052),PAPER)
            for a in (-.50,.50):
                self.slab(panel,"ScreenPost",(xx+a,1.24,z),(.065,2.31,.125),OAK)
            for y in (.27,2.21):
                self.slab(panel,"ScreenRail",(xx,y,z),(1.04,.09,.128),OAK)
            for j in range(7):
                self.slab(panel,"Lattice",(xx-.43+j*.143,1.24,z+.043),(.019,1.86,.019),OAK)
            if i!=1:
                self.motion_tracks.append((panel,"rotateY",[0,(1-i)*28,(1-i)*28,0]))
        self.obstacle(key,(x,1.14,z),(3.28,2.3,.88))

    def loom(self,root,x,z,key):
        for dx in (-1.54,1.54):
            for dz in (-.66,.66):
                self.slab(root,"LoomPost",(x+dx,1.02,z+dz),(.146,2.04,.148),OAK)
            self.slab(root,"LoomSideBeam",(x+dx,1.43,z),(.143,.16,1.56),OAK)
        for dz in (-.68,.68):
            self.slab(root,"LoomCrossBrace",(x,.31,z+dz),(3.15,.15,.114),OAK)
        roll=self.part(key+"_roll",root,(x,1.28,z+.57))
        self.cylinder(roll,"ClothRoll",(x,1.28,z+.57),.124,2.83,OAK,(1,0,0))
        self.cylinder(roll,"WovenLayer",(x,1.28,z+.57),.130,2.15,PAPER,(1,0,0))
        self.cylinder(root,"WarpRoll",(x,1.45,z-.59),.107,2.85,OAK,(1,0,0))
        for i in range(40):
            xx=x-1.06+i*.054
            self.bar(root,"WarpThread",(xx,1.49,z-.58),(xx,1.405,z+.57),.004,PAPER)
        shuttle=self.part(key+"_shuttle",root,(x-1.19,1.491,z+.04))
        self.lathe(shuttle,"ShuttleBody",(x-1.19,1.491,z+.04),
                   [(-.22,.004),(-.12,.052),(.106,.052),(.22,.004)],OAK,"x")
        pedal=self.part(key+"_pedal",root,(x,.25,z-.49))
        self.slab(pedal,"Treadle",(x,.25,z-.049),(.17,.055,.91),OAK)
        self.motion_tracks.extend(((shuttle,"translateX",[0,0,2.38,2.38,0]),
                                   (pedal,"rotateX",[0,12,12,0,0]),(roll,"rotateX",[0,0,0,18,33])))
        self.obstacle(key,(x,1.02,z),(3.27,2.04,1.49))

    def alley(self,root,x,z,key):
        self.slab(root,"StoneLane",(x,.017,z),(2.94,.035,4.26),STONE)
        for side in (-1,1):
            xx=x+side*1.56
            self.slab(root,"GreyBrickWall",(xx,1.19,z),(.26,2.38,4.01),BRICK)
            for course in range(13):
                self.slab(root,"BrickGrout",(xx-side*.132,.16+course*.157,z),(.008,.012,3.96),STONE)
            for row in range(26):
                self.cylinder(root,"EaveTile",(xx,2.43,z-1.97+row*.157),.084,.49,OAK,(1,0,0),14)
            self.obstacle(key+str(side),(xx,1.19,z),(.28,2.38,4.01))

    def lantern(self,root,x,z,key):
        self.bench(root,x,z,4.6,1.6)
        for i in range(3):
            xx=x-1.31+i*1.31
            self.lathe(root,"PaperLantern",(xx,1.38,z),[(-.37,.13),(-.30,.23),(-.17,.34),
                       (.03,.38),(.23,.32),(.33,.13)],RED)
            for y in (1.008,1.717):
                self.cylinder(root,"LanternRing",(xx,y,z),.146,.04,BRASS)
            self.bar(root,"LanternStand",(xx,1.72,z),(xx,2.04,z),.013,INK)
        self.slab(root,"LanternRail",(x,2.08,z),(4.2,.07,.10),OAK)

    def casefiles(self,root,x,z,key):
        self.bench(root,x,z,4.5,1.4)
        for i in range(3):
            xx=x-1.37+i*1.37
            self.slab(root,"FileHolder",(xx,.991,z),(.87,.21,.73),OAK)
            cover=self.part(f"{key}_doc_{i}",root,(xx,1.105,z-.28))
            self.slab(cover,"DocumentCover",(xx,1.105,z),(.76,.037,.57),BLUE if i!=1 else RED)
            self.slab(cover,"FileLabel",(xx,1.127,z+.05),(.39,.009,.10),PAPER)
            if i==0:
                self.motion_tracks.append((cover,"rotateX",[0,-54,-54,0]))

    def evidence(self,root,x,z,key):
        self.casefiles(root,x,z,key)
        self.slab(root,"EvidenceScreenBacking",(x,1.95,z-.66),(2.69,1.19,.13),INK)
        self.slab(root,"EvidenceDisplay",(x,1.95,z-.587),(2.48,1.03,.019),BLUE)
        for dx in (-1.04,1.04):
            self.bar(root,"EvidenceSupport",(x+dx,.886,z-.67),(x+dx,1.96,z-.67),.041,METAL)

    def service(self,root,x,z,key):
        self.bench(root,x,z,4.84,1.19)
        for dx in (-2.37,2.37):
            self.slab(root,"ServiceFrame",(x+dx,1.62,z),(.076,1.42,.086),METAL)
        self.slab(root,"ServiceHeader",(x,2.32,z),(4.83,.14,.18),BLUE)
        self.slab(root,"WritingCounter",(x,1.064,z),(4.79,.085,.52),OAK)
        for dx in (-1.32,1.32):
            self.slab(root,"ServiceTerminal",(x+dx,1.42,z-.14),(.47,.33,.079),INK)

    def mediation(self,root,x,z,key):
        self.bench(root,x,z,3.7,1.13)
        for dz in (-.99,.99):
            for dx in (-1.08,0,1.08):
                self.slab(root,"MediationSeat",(x+dx,.47,z+dz),(.48,.10,.45),OAK)
                self.slab(root,"MediationBack",(x+dx,.73,z+1.19*(1 if dz>0 else -1)),(.48,.49,.10),OAK)
                for edge in (-.16,.16):
                    self.bar(root,"ChairLeg",(x+dx+edge,.01,z+dz+.145),(x+dx+edge,.46,z+dz+.145),.022,INK)
            self.obstacle(key+str(dz),(x,.47,z+dz),(2.68,.93,.53))
        for dx in (-.87,0,.87):
            self.slab(root,"AgreementFolder",(x+dx,.898,z),(.34,.028,.26),PAPER)

    def campus(self,root,x,z,key):
        self.bench(root,x,z,4.8,1.73)
        self.slab(root,"SchoolMainBlock",(x,1.14,z-.18),(3.48,.53,.68),STONE)
        for i in range(10):
            xx=x-1.56+i*.345
            self.slab(root,"ClassroomWindow",(xx,1.23,z+.177),(.23,.14,.02),BLUE)
        for dx in (-1.92,1.92):
            self.slab(root,"CampusWing",(x+dx,1.08,z-.03),(.29,.43,.86),OAK)
        for i in range(23):
            self.slab(root,"Paving",(x-2.19+i*.193,.907,z+.56),(.11,.037,.50),METAL)

    def privacy(self,root,x,z,key):
        self.network(root,x,z,key)
        for i in range(3):
            xx=x-1.48+i*1.48
            self.slab(root,"PrivacyTerminal",(xx,1.47,z-.2),(.65,.48,.085),INK)
            self.slab(root,"PrivacySurface",(xx,1.47,z-.151),(.57,.40,.009),BLUE)

    def court_seats(self):
        rows = (
            ("judge","审判席","Seat_0628",[0,-7.35],[0,1.28,-2.7],[0,1.82,-9]),
            ("clerk","书记员席","ClerkBench",[-4.45,-5.53],[0,1.48,-6.35],[-5.76,1.76,-3.62]),
            ("claimant","原告席","PartyBenchL",[-3.78,-.50],[0,1.62,-6.16],[-6.15,1.76,.12]),
            ("respondent","被告席","PartyBenchR",[3.78,-.50],[0,1.62,-6.16],[6.04,1.76,.12]),
            ("observer-left","旁听席左位","PublicGallery",[-1.37,3.38],[0,1.76,-6.16],[-1.37,1.76,5.81]),
            ("observer-right","旁听席右位","PublicGallery",[1.37,3.38],[0,1.76,-6.16],[1.37,1.76,5.81]),
        )
        return [{"id":"seat-"+key,"node":node,"title":name,"position":[xz[0],.99,xz[1]],
                 "eye":[xz[0],1.24,xz[1]],"target":target,"view":view}
                for key,name,node,xz,target,view in rows]
