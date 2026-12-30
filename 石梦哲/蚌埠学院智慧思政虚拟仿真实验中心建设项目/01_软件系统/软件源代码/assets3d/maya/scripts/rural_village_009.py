"""Editable outdoor extension for SmartEdu's existing 009 scene."""

from math import cos, pi, sin
import maya.cmds as c
from advanced_motion_geometry import bounds
from local_history_010 import Gallery, OAK, STONE, IVORY, BRASS, INK, GREEN, RIVER, CLAY, RED, GLOW, GLASS

GRASS=("Green",(.24,.36,.17),0)
FIELD=("Clay",(.31,.21,.11),0)
SLATE=("Slate",(.12,.17,.18),0)
LEAF=("Leaf",(.27,.41,.115),0)
GRAIN=("Maize",(.74,.55,.16),0)
STEEL=("Steel",(.34,.38,.39),.64)

ZONES=(
 ("entry","入口序厅",(0,16),(0,2.1,19.5),(0,3.2,12.45)),
 ("results","乡村振兴成果馆",(-.6,8),(-.6,2.35,9.5),(4.25,1.1,4.32)),
 ("homes","美丽乡村民居区",(-12,-20),(-11,3.1,-18.1),(-19,1.5,-21.7)),
 ("services","乡村治理及公共服务区",(7,-20),(8,3.0,-18),(15.5,1.9,-22)),
 ("industry","特色产业区",(7,-29),(8,3,-28),(15.7,1.32,-31)),
 ("field","农田生产实践区",(-9,-34),(-9,3,-31.5),(-18,1.0,-34.4)),
 ("greenhouse","智慧农业温室",(-11,-44),(-10.1,2.8,-40.5),(-19,1.6,-46.5)),
 ("machines","现代农业机械区",(8,-38),(7.2,2.8,-36.1),(14.6,1.45,-39.0)),
 ("orchard","生态农业及果园区",(-9,-54),(-10,3.1,-51.8),(-19,1.0,-55.5)),
 ("energy","新能源示范区",(8,-48),(8.2,3.1,-46.0),(15.0,2.2,-50.2)),
 ("river","河道生态治理区",(20,-43),(20,2.8,-41),(26,1,-46.2)),
 ("practice","综合实践教学区",(6,-57),(6.4,2.9,-54.5),(14.45,1.32,-57.85)),
)


class RuralGallery(Gallery):
    def solid(self,parent,name,xyz,size,material):
        # Names of new shaders are isolated from the reusable interior variants.
        if material in (GRASS,FIELD):
            material=("Pasture" if material==GRASS else "TilledSoil",material[1],0)
        return super().solid(parent,name,xyz,size,material)

    def entry_and_landscape(self):
        c.delete("NorthWall_0200","NorthWallTrim_0201","NorthWallTrim_0202")
        for sign in (-1,1):
            self.wall("ArcadeWest" if sign==-1 else "ArcadeEast",(sign*10.3,2.50,-12),(11.40,5,.32))
            self.solid(self.arch,"ExitPier",(sign*4.45,1.90,-12.12),(.31,3.80,.5),OAK)
        self.solid(self.arch,"ArcadeLintel",(0,4.51,-12.04),(9.2,1.02,.42),IVORY)
        for node in c.ls("Title*057*",type="transform"):
            c.scale(1,.25,1,node,relative=True,worldSpace=True,pivot=(0,4.7,-11.68))
            c.move(0,.13,.14,node,relative=True,worldSpace=True)
        self.solid(self.arch,"ExteriorStoneApron",(0,-.055,14.07),(8.2,.11,4.10),STONE)
        entry=self.group("entry",self.arch)
        for x in (-2.77,2.77):
            self.solid(entry,"GateFoundation",(x,.145,12.63),(.69,.29,.72),STONE)
            self.solid(entry,"GateColumn",(x,2.19,12.63),(.42,3.98,.49),OAK)
        for i in range(4):
            self.solid(entry,"EaveLamination",(0,4.71+i*.104,12.79),(6.45+i*.13,.116,1.08+i*.10),OAK)
        self.solid(entry,"GateLintel",(0,4.33,12.64),(5.75,.66,.62),STONE)
        self.sign(entry,"entry",(0,4.24,13.086),5.36,.62)
        c.move(0,0,.045,"LH_Sign_entry",relative=True,worldSpace=True)
        self.solid(entry,"WarmSignStrip",(0,3.925,13.126),(5.12,.037,.052),GLOW)
        self.record("entry","乡村振兴实践馆中文门楼","entry",entry,"观察石柱脚、木柱和分层出檐。门楼使用原创教学设计。",
                    [0,2.7,19.4],anchor=[0,4.28,13.19])
        doors=self.group("doors",self.show)
        for side,name in ((-1,"left"),(1,"right")):
            leaf=self.group("door_"+name,doors)
            self.solid(leaf,"DoorGlass",(side*1.51,1.69,12.36),(1.43,3.12,.018),GLASS)
            for y in (.13,3.27):
                self.solid(leaf,"DoorRail",(side*1.51,y,12.36),(1.50,.099,.056),BRASS)
            self.solid(leaf,"DoorSafetyStripe",(side*1.51,1.10,12.375),(1.40,.037,.01),GREEN)
            self.obstacle("parked_door_"+name,(side*1.51,1.69,12.36),(1.50,3.20,.07))
        self.record("doors","入口玻璃门","entry",doors,"观察滑轨中两扇门的平移。",[0,1.8,16.8],motion="rv_door")
        desk=self.table("reception",-5.25,8.22,2.70,.87)
        info=self.group("reception_screen",desk)
        self.solid(info,"DisplayStand",(-5.25,1.12,8.22),(.21,.36,.23),OAK)
        self.sign(info,"map",(-5.25,1.47,8.27),1.23,.62)
        self.record("reception","接待台与电子导览","entry",desk,"按地图选择展区，或从主廊步行到室外。",[-5.4,1.9,10.3],panel="map")
        # The river occupies its own open channel. Dry slabs and sloped berms stop at its banks.
        self.solid(self.arch,"WestTerrain",(-15.5,-.21,-37),(31,.41,50),GRASS)
        self.solid(self.arch,"EastTerrain",(11,-.28,-37),(22,.545,50),GRASS)
        self.solid(self.arch,"EastWalkStrip",(30,-.28,-37),(2,.545,50),GRASS)
        self.solid(self.arch,"ClayRiverBed",(26,-1,-37),(8,.25,50),FIELD)
        for x,sign in ((22,1),(30,-1)):
            low=x+sign*1.35
            points=[(x,-.007,-12),(x,-.007,-62),(low,-.81,-62),(low,-.81,-12)]
            self.mesh(self.arch,"RV_RiverBerm",points,[(0,1,2,3)] if sign>0 else [(3,2,1,0)],FIELD)
        water=self.group("waterway",self.show)
        self.solid(water,"CanalWater",(26,-.33,-37),(6.75,.054,49.85),RIVER)
        ripples=self.group("current",water)
        for i in range(30):
            z=-13.8-i*1.58
            x=25.95+sin(i*.75)*1.1
            self.solid(ripples,"WaterStreak",(x,-.289,z),(.35+.12*(i%4),.008,.044),("WaterFoam",(.29,.53,.55),0))
        self.record("waterway","河道与分层护岸","river",water,"水面与河床独立，观察护岸坡度和流水方向。",
                    [19.7,2.4,-45.7],anchor=[22.82,.27,-44],motion="rv_water")
        for a,b in ((-62,-44.8),(-41.8,-12)):
            self.obstacle("channel_"+str(abs(a)),(26,.48,(a+b)/2),(8,1.0,b-a))
        for x in (-30.7,30.65):
            self.obstacle("edge_"+str(x),(x,.58,-37),(.42,1.16,50))
        self.obstacle("south",(0,.56,-61.7),(62,1.12,.38))
        road=self.group("main_road",self.arch)
        self.solid(road,"VillageRoad",(0,-.056,-36.62),(6.55,.129,49.33),SLATE)
        for side in (-1,1):
            self.solid(road,"RoadCurb",(side*3.37,.029,-36.62),(.18,.058,49.3),IVORY)
        for z in (-19,-28.5,-38.5,-48,-56):
            for x in (-11.9,11):
                self.solid(road,"SideLane",(x,-.027,z),(17.0,.072,2.65),STONE)
        for i in range(21):
            self.solid(road,"Stripe",(0,.012,-14-i*2.26),(.088,.006,.83),IVORY)
        crossing=self.group("bridge",self.show)
        self.solid(crossing,"StoneBridgeDeck",(25.6,-.126,-43.30),(10.45,.252,2.82),STONE)
        for x in (22.05,29.95):
            self.solid(crossing,"Abutment",(x,-.43,-43.3),(.78,.77,2.89),STONE)
        for side in (-1,1):
            z=-43.30+side*1.38
            for i in range(10):
                self.solid(crossing,"ParapetPost",(20.72+i*1.06,.43,z),(.17,.90,.18),STONE)
            self.solid(crossing,"ParapetCap",(25.7,.92,z),(10.18,.13,.19),STONE)
            self.obstacle("bridge_rail_"+str(side),(26,.45,z),(8.20,.90,.20))
        self.record("bridge","河道石桥","river",crossing,"沿栏杆、桥面和桥台观察道路如何跨水连通。",[19.5,2.2,-42.95])
        for side in (-1,1):
            for z in (-14,-25,-35,-45,-55):
                node=self.group("streetlight_"+str(side)+"_"+str(abs(z)),self.show)
                x=side*4.1
                self.cylinder(node,"LampBase",(x,.105,z),.165,.21,STONE)
                self.bar(node,"LampMast",(x,.17,z),(x,2.9,z),.043,INK)
                self.solid(node,"LampHead",(x-.17*side,2.88,z),(.39,.089,.17),GLOW)
                if z==-25 and side==1:
                    self.record("streetlight","乡村道路照明设施","services",node,"路灯设在车辆通行界面之外。",[5.5,1.8,-24.2])
        for i,(key,title,_,_,_) in enumerate(ZONES[1:]):
            x=(-5.5 if i in (1,4,5,7) else 5.5)
            z=9.7 if key=="results" else ZONES[i+1][2][1]+1.8
            sign=self.group("sign_"+key,self.show)
            for dx in (-.73,.73):
                self.solid(sign,"SignPost",(x+dx,1.48,z),(.071,2.96,.085),OAK)
                self.obstacle("sign_"+key+str(dx),(x+dx,1.42,z),(.08,2.84,.09))
            self.sign(sign,key,(x,2.91,z),2.36,.54)

    def house(self,key,x,z,service=False):
        root=self.group(key,self.show)
        self.solid(root,"RaisedPlinth",(x,-.066,z),(8.24,.132,6.47),STONE)
        for side in (-1,1):
            self.solid(root,"SideWall",(x+side*4.0,1.51,z),(.25,3.02,6.2),IVORY)
            self.solid(root,"FrontWing",(x+side*2.38,1.48,z+3.03),(3.03,2.96,.25),IVORY)
            self.obstacle(key+"wall"+str(side),(x+side*4.0,1.51,z),(.25,3.02,6.2))
            self.obstacle(key+"front"+str(side),(x+side*2.38,1.48,z+3.03),(3.03,2.96,.25))
        self.solid(root,"BackWall",(x,1.51,z-3.04),(8.24,3.02,.25),IVORY)
        self.obstacle(key+"back",(x,1.51,z-3.04),(8.24,3.02,.25))
        self.solid(root,"DoorHead",(x,2.71,z+3.04),(1.83,.50,.29),OAK)
        self.solid(root,"RoofRidge",(x,4.18,z),(8.66,.175,.18),OAK)
        for side in (-1,1):
            slab=self.solid(root,"RoofDeck",(x,3.59,z+side*1.67),(8.62,.115,3.62),SLATE)
            c.rotate(side*17,0,0,slab,relative=True)
            for i in range(31):
                pos=x-4.17+i*.278
                self.bar(root,"TileSeam",(pos,4.16,z),(pos,3.07,z+side*3.57),.023,SLATE)
            self.solid(root,"LowerEave",(x,3.09,z+side*3.53),(8.57,.142,.14),OAK)
        door=self.group(key+"_door",root)
        c.xform(door,ws=True,t=(x-.80,.08,z+2.99))
        self.solid(door,"DoorLeaf",(x-.81,1.24,z+2.99),(.10,2.23,.78),OAK)
        for i in range(5):
            self.solid(door,"DoorInset",(x-.866,.51+i*.32,z+2.99),(.013,.17,.67),STONE)
        furniture=self.group(key+"_furniture",root)
        shift=-1.85 if service else 1.92
        self.solid(furniture,"SolidWoodTop",(x+shift,.79,z-1.02),(2.31,.11,.93),OAK)
        for pos in (-.93,.93):
            self.solid(furniture,"SquareLeg",(x+shift+pos,.356,z-1.02),(.13,.712,.78),OAK)
        self.obstacle(key+"table",(x+shift,.51,z-1.02),(2.35,1.0,.96))
        for i in range(3):
            pos=x+shift-.77+i*.77
            self.solid(furniture,"Seat",(pos,.472,z+.12),(.54,.081,.54),STONE)
            self.solid(furniture,"ChairFoot",(pos,.219,z+.12),(.23,.437,.23),OAK)
            self.solid(furniture,"ChairBack",(pos,.76,z+.33),(.52,.46,.074),OAK)
        self.obstacle(key+"seats",(x+shift,.49,z+.19),(2.14,.98,.72))
        if not service:
            kitchen=self.group("home_kitchen",root)
            self.solid(kitchen,"KitchenCabinet",(x-2.62,.46,z-1.54),(1.82,.90,.65),OAK)
            self.solid(kitchen,"CounterStone",(x-2.62,.941,z-1.54),(1.94,.082,.72),STONE)
            self.lathe(kitchen,"RV_KitchenPot",(x-2.71,.98,z-1.62),[(0,.15),(.03,.21),(.20,.23),(.21,.20),(.03,.17)],INK)
            self.obstacle("kitchen",(x-2.62,.52,z-1.54),(1.94,1.04,.72))
            self.record("kitchen","民居厨房台案","homes",kitchen,"室内开放参观，观察厨房工作面和生活动线。",[x,1.75,z+.43])
        return root,door,furniture

    def residences(self):
        root,door,furniture=self.house("farmhouse",-18.5,-21.2)
        self.record("farmhouse","江淮木瓦民居","homes",root,"可从院前进入，观察坡屋面、墙厚、厨房和客厅。",
                    [-18.5,1.85,-15.75],anchor=[-18.5,1.76,-17.88],motion="rv_home_door")
        self.record("furniture","民居桌椅组","homes",furniture,"对比桌面与座椅的真实使用高度。",[-18.5,1.73,-20.58])
        services,_,desk=self.house("servicehall",14.9,-22.8,True)
        self.record("service","党群服务与议事厅","services",services,"可进入服务厅，在室内观察服务台、等候和议事布置。",
                    [14.9,2.0,-16.93],anchor=[14.9,1.65,-19.40])
        self.record("discussion","村民议事桌椅","services",desk,"对照座位布局辨认主持、交流和等候空间。",[15.1,1.74,-21.5])
        notice=self.group("notice",self.show)
        for x in (17.55,19.48):
            self.solid(notice,"NoticePier",(x,1.37,-18.65),(.11,2.74,.11),OAK)
        self.sign(notice,"services",(18.51,2.05,-18.65),2.28,1.02)
        self.record("notice","乡村治理公告栏","services",notice,"进入乡村规划练习，比较村道及公共设施布局。",[18.6,1.84,-15.8],panel="study")

    def field_and_greenhouse(self):
        base=self.group("crop_beds",self.show)
        for col,(key,plant,material) in enumerate((("rice","水稻",LEAF),("wheat","小麦",GRAIN),
                                                   ("maize","玉米",GREEN),("leafy","叶菜",LEAF))):
            x=-24.80+col*3.65
            root=self.group(key,base)
            self.solid(root,"RaisedEarth",(x,.092,-34.8),(2.76,.184,7.25),FIELD)
            seed=self.group(key+"_plant",root)
            c.xform(seed,ws=True,t=(x,.18,-34.8))
            for side in (-1,1):
                for r in range(8):
                    xx=x+side*.49
                    z=-31.8-r*.81
                    y=.28 if key=="leafy" else 1.03 if key=="maize" else .76 if key=="rice" else .70
                    self.bar(seed,"PlantStem",(xx,.18,z),(xx,y,z),.024 if key=="maize" else .015,material)
                    for h,turn in ((.38,-1),(.56,1),(.70,-1)):
                        top=.19+(y-.18)*h
                        tip=.19+(y-.18)*(h+.18)
                        length=.31 if key=="maize" else .21
                        self.bar(seed,"Blade",(xx,top,z),(xx+turn*length,tip,z+turn*.11),.038 if key in {"maize","leafy"} else .016,LEAF)
                    if key in {"wheat","rice","maize"}:
                        self.cylinder(seed,"SeedHead",(xx,y+.048,z),.043 if key!="maize" else .073,.15, GRAIN,sides=10)
                    else:
                        for a in (0,pi/2,pi,pi*1.5):
                            self.bar(seed,"BroadLeaf",(xx,.21,z),(xx+.23*cos(a),.30,z+.23*sin(a)),.059,LEAF)
            self.obstacle(key,(x,.33,-34.8),(2.80,.70,7.25))
            self.record(key,plant+"形态与生长示意","field",root,"比较茎、叶和穗部形态。阶段为教学示意，不代表真实种植周期。",
                        [x,1.85,-30.17],anchor=[x,.88,-32.0],motion="rv_"+key+"_growth",anchorNode=seed)
        channel=self.group("irrigation",self.show)
        self.solid(channel,"ChannelLiner",(-20,.032,-38.91),(14.3,.071,.94),STONE)
        intake=self.group("flow",channel)
        self.solid(intake,"WaterFeed",(-20,.094,-38.91),(14.02,.025,.61),RIVER)
        for x in (-24.8,-21.15,-17.5,-13.85):
            self.solid(channel,"BranchPipe",(x,.139,-37.95),(.096,.082,1.6),INK)
            self.solid(intake,"BranchFlow",(x,.184,-38.48),(1.06,.028,.27),RIVER)
        self.record("irrigation","田间分水渠","field",channel,"可在实验中选择两条有效支路，观察输水过程。",
                    [-12.2,2.1,-39.25],anchor=[-17.7,.48,-38.65],motion="rv_irrigation")

        x,z=-19.0,-46.7
        root=self.group("greenhouse",self.show)
        self.solid(root,"ConcreteThreshold",(x,-.051,z),(10.03,.102,8.64),STONE)
        for sign in (-1,1):
            xx=x+sign*4.83
            self.obstacle("glasshouse_side"+str(sign),(xx,1.29,z),(.17,2.58,8.62))
            self.solid(root,"GlazedSide",(xx,1.51,z),(.024,2.61,8.45),GLASS)
            self.solid(root,"BaseSill",(xx,.21,z),(.28,.42,8.62),STONE)
            for i in range(6):
                zz=z-4.24+1.696*i
                self.bar(root,"RibPost",(xx,.41,zz),(xx,2.84,zz),.044,STEEL)
                self.bar(root,"Rafter",(xx,2.84,zz),(x,4.24,zz),.046,STEEL)
            sheet=self.solid(root,"RoofGlazing",(x+sign*2.41,3.55,z),(5.04,.027,8.48),GLASS)
            c.rotate(0,0,-sign*16.15,sheet,relative=True)
        for zz in (z-4.28,z+4.28):
            for sign in (-1,1):
                xx=x+sign*2.95
                self.solid(root,"EndGlass",(xx,1.55,zz),(3.72,2.57,.027),GLASS)
                self.obstacle("glass_end"+str(zz)+str(sign),(xx,1.45,zz),(3.72,2.9,.076))
        self.bar(root,"RidgePurlin",(x,4.25,z-4.34),(x,4.25,z+4.34),.056,STEEL)
        self.record("outdoors-greenhouse","可进入玻璃温室","greenhouse",root,"南北门洞贯通，塑造独立番茄育苗与教学水培架。透明围护保留厚度。",
                    [-19,2.1,-40.5],anchor=[-19,2.15,-42.38],panel="study")
        hydro=self.group("hydro",root)
        for k in (-1,1):
            xx=x+k*2.66
            self.solid(hydro,"HydroRack",(xx,.77,z),(1.07,.12,5.4),STEEL)
            for zz in (z-2.3,z+2.3):
                self.solid(hydro,"RackLeg",(xx,.359,zz),(.16,.716,.81),INK)
            for i in range(3):
                dx=(i-1)*.30
                self.bar(hydro,"HydroPipe",(xx+dx,.94,z-2.48),(xx+dx,.94,z+2.48),.111,IVORY)
                for j in range(6):
                    zz=z-2.13+j*.86
                    self.cylinder(hydro,"NetPot",(xx+dx,1.068,zz),.092,.086,INK,sides=10)
                    self.bar(hydro,"Seedling",(xx+dx,1.11,zz),(xx+dx+.076,1.26,zz-.036),.041,LEAF)
            self.obstacle("hydro"+str(k),(xx,.69,z),(1.16,1.33,5.4))
        self.record("hydro","水培种植架","greenhouse",hydro,"可由中间过道观察回流管、营养液槽和根杯。",[-19,1.91,-44.18],panel="study")
        fan=self.group("fan",root)
        pivot=self.group("fan_axis",fan)
        c.xform(pivot,ws=True,t=(x+3.7,2.05,z-4.32))
        self.solid(fan,"FanFrame",(x+3.7,2.05,z-4.28),(1.14,1.17,.102),STEEL)
        for side in (-1,1):
            self.solid(fan,"VentEdge",(x+3.7+side*.62,2.05,z-4.23),(.11,1.2,.08),INK)
        self.cylinder(pivot,"FanHub",(x+3.7,2.05,z-4.15),.143,.11,INK,(0,0,1))
        for i in range(5):
            a=i*2*pi/5
            blade=self.solid(pivot,"FanBlade",(x+3.7+.32*cos(a),2.05+.32*sin(a),z-4.105),(.53,.104,.022),IVORY)
            c.rotate(0,0,a*180/pi,blade,relative=True)
        self.record("fan","温室轴流通风风机","greenhouse",fan,"通风控制改变动画状态；温度为教学模拟。",[-16.9,2,-48.7],motion="rv_fan",anchorNode=pivot)
        shade=self.group("shade",root)
        slide=self.group("shade_panel",shade)
        self.solid(slide,"ShadeWeave",(x,2.92,z),(2.98,.022,3.10),GREEN)
        for dx in (-1.45,1.45):
            self.bar(shade,"ShadeGuide",(x+dx,2.92,z-3.58),(x+dx,2.92,z+3.35),.017,STEEL)
        self.record("shade","温室活动遮阳帘","greenhouse",shade,"遮阳帘沿导轨移动，可比较展开前后的遮光面积。",
                    [-19,1.83,-44.01],motion="rv_shade",anchorNode=slide)
        sensor=self.group("sensor",root)
        self.solid(sensor,"SensorPole",(-18.14,1.0,-44.5),(.064,2,.066),STEEL)
        self.solid(sensor,"SensorShield",(-18.14,2.00,-44.5),(.21,.183,.17),IVORY)
        for j in range(4):
            self.solid(sensor,"SensorLouver",(-18.137,1.94+j*.034,-44.402),(.177,.016,.021),INK)
        self.record("sensor","温湿度传感器与控制入口","greenhouse",sensor,"显示温湿度的教学模拟状态，切换通风、滴灌和补光。",[-19.0,1.82,-43.9],panel="study")
        drip=self.group("drip",root)
        self.bar(drip,"DripHeader",(-20.4,.3,-43.4),(-17.6,.3,-43.4),.037,INK)
        flow=self.group("drip_model",drip)
        for j in range(6):
            self.bar(flow,"Droplet",(-20.32,.34,-43.54-j*.42),(-20.32,.23,-43.54-j*.42),.022,RIVER)
        self.record("drip","温室自动滴灌管路","greenhouse",drip,"观察主管与滴头，动画示意供水间歇。",[-19.05,1.85,-43.6],motion="rv_drip",anchorNode=flow)
        lamps=self.group("growlight",root)
        for zz in (-45,-47.3,-49.5):
            self.solid(lamps,"GrowStrip",(x,2.81,zz),(1.35,.061,.075),GLOW)
        self.record("growlight","温室独立补光条","greenhouse",lamps,"查看补光条布置，练习按情景选择补光。",
                    [-19,1.8,-45.1],anchor=[-19,2.73,-45],panel="study")

    def orchard(self):
        orchard=self.group("orchard",self.show)
        self.solid(orchard,"OrchardSoil",(-19.8,.075,-56.2),(17.2,.15,7.45),FIELD)
        fruits=self.group("orchard_fruits",orchard)
        for i,(x,z) in enumerate(((-24,-55),(-20.9,-55),(-17.8,-55),(-14.6,-55),(-24,-58),(-20.9,-58),(-17.8,-58),(-14.6,-58))):
            self.bar(orchard,"FruitTreeTrunk",(x,.14,z),(x+.20,1.74,z+.09),.118,OAK)
            for j in range(5):
                a=j*2*pi/5
                xx=x+.70*cos(a)
                zz=z+.70*sin(a)
                self.bar(orchard,"FruitTreeBranch",(x+.14,1.36,z+.06),(xx,2.16,zz),.055,OAK)
                node=self.e.solid("FruitTreeCrown",orchard,(xx,2.27,zz),(1.18,.84,1.21),LEAF,"sphere")
                if i%2 == 0 and j in (1,3):
                    self.e.solid("Fruit",fruits,(xx-.10,1.91,zz-.18),(.193,.19,.19),RED,"sphere")
        self.obstacle("orchard",(-19.8,.36,-56.22),(17.22,.93,7.45))
        self.record("orchard","果园树形与果实示意","orchard",orchard,
                    "同类树形作为环境实例，目录按一组资产计。远近比较树干、分枝与果实位置。",[-12,2.8,-51.8],motion="rv_orchard")
        rack=self.group("orchard_deck",self.show)
        for i in range(24):
            self.solid(rack,"BoardwalkPlank",(-26+i*.56,.052,-51.24),(.536,.104,2.05),OAK)
        for i in range(11):
            self.solid(rack,"RailingPost",(-26+1.31*i,.50,-52.17),(.081,1.0,.081),OAK)
        self.solid(rack,"BoardwalkRailing",(-19.45,.972,-52.17),(13.20,.10,.095),OAK)
        self.obstacle("orchard_rail",(-19.45,.53,-52.17),(13.20,1.05,.12))
        self.record("orchard-walk","果园休闲木栈道","orchard",rack,"在栈道上比较参观路线与生产区隔离。",[-12.5,1.91,-50.35])
        compost=self.group("compost",self.show)
        for dx in (-.87,.87):
            self.solid(compost,"CompostWall",(-10.37+dx,.47,-56.8),(.12,.94,1.69),OAK)
        for j in range(6):
            self.solid(compost,"VentSlat",(-10.37,.10+j*.137,-57.63),(1.80,.105,.074),OAK)
        self.solid(compost,"BiomassPile",(-10.37,.32,-56.8),(1.44,.64,1.39),FIELD)
        self.obstacle("compost",(-10.37,.47,-56.8),(1.86,.96,1.7))
        self.record("compost","通风式有机堆肥槽","orchard",compost,"识别通风条和湿物料堆体，现场温度与成分未接入。",[-10.3,1.94,-54.9])

    def industry_and_machines(self):
        platform=self.group("industry",self.show)
        self.solid(platform,"ProcessingPlatform",(15.6,.038,-31.9),(10.1,.077,6.1),STONE)
        for x in (10.9,20.3):
            for z in (-29.2,-34.43):
                self.bar(platform,"CanopyPost",(x,.074,z),(x,3.45,z),.094,STEEL)
        self.solid(platform,"CanopyRoof",(15.6,3.48,-31.8),(10.1,.15,5.62),SLATE)
        line=self.group("belt",platform)
        for x in (12.0,14.0,16.0,18.0,19.4):
            for z in (-31.61,-32.42):
                self.bar(line,"EquipmentLeg",(x,0,z),(x,.89,z),.038,STEEL)
        self.solid(line,"RubberBelt",(15.71,.872,-32.01),(8.3,.083,.88),INK)
        for i in range(20):
            self.cylinder(line,"BeltRoller",(11.72+i*.415,.904,-32.01),.052,.92,STEEL,(0,0,1),12)
        for z in (-32.49,-31.53):
            self.solid(line,"BeltSideRail",(15.71,1.02,z),(8.35,.075,.051),STEEL)
        bins=self.group("crate_run",line)
        for i in range(2):
            x=12.18+i*.93
            self.solid(bins,"CleanCrate",(x,1.03,-32.01),(.47,.20,.56),OAK)
            for z in (-32.21,-31.82):
                self.solid(bins,"CrateRing",(x,1.14,z),(.47,.080,.035),BRASS)
        self.obstacle("belt",(15.71,.51,-32.01),(8.35,1.08,1.05))
        self.record("belt","加工输送线和周转筐","industry",line,"观察货筐与滚筒保持接触，随输送线传递。",[12,2.1,-30.01],
                    motion="rv_belt",anchorNode=bins)
        wash=self.group("washer",platform)
        self.solid(wash,"WashTub",(11.52,.77,-33.65),(1.22,.54,.87),STEEL)
        self.solid(wash,"WashWater",(11.52,1.06,-33.65),(1.05,.04,.67),RIVER)
        for j in range(4):
            self.bar(wash,"SprayBar",(11.08+j*.29,1.43,-33.33),(11.08+j*.29,1.43,-33.96),.024,STEEL)
        self.record("washer","农产品喷淋清洗槽","industry",wash,"选洗净步骤后才能进入分拣与称重。",[10.1,1.87,-33.7],panel="study")
        sorter=self.group("sorter",platform)
        pivot=self.group("sort_arm",sorter)
        c.xform(pivot,ws=True,t=(15.4,1.09,-31.55))
        self.solid(pivot,"SortingPaddle",(15.39,1.139,-31.94),(.095,.14,.69),IVORY)
        self.cylinder(sorter,"SortServo",(15.4,1.04,-31.55),.127,.12,BRASS)
        for x in (15,15.8):
            self.solid(sorter,"DiverterMount",(x,.70,-31.44),(.09,1.4,.11),STEEL)
        self.record("sorter","分拣拨臂","industry",sorter,"观察拨臂旋转如何引导筐由直线进入侧向。",
                    [14.8,1.9,-30.1],motion="rv_sort",anchorNode=pivot)
        pack=self.group("packing",platform)
        head=self.group("press_head",pack)
        for x in (18.12,18.84):
            self.solid(pack,"PackPost",(x,1.43,-32.19),(.13,1.03,1.4),STEEL)
        self.solid(pack,"PackTop",(18.48,1.96,-32.13),(.83,.114,1.02),INK)
        self.solid(head,"PressPlate",(18.48,1.74,-32.10),(.53,.079,.63),BRASS)
        self.bar(head,"PressRam",(18.48,1.78,-32.1),(18.48,1.98,-32.10),.049,STEEL)
        self.record("pack","包装压合设备","industry",pack,"压板沿垂直导向下降，随后复位，流程由实验控制。",
                    [17.2,1.83,-30.35],motion="rv_pack",anchorNode=head)
        scale=self.group("scale",platform)
        self.solid(scale,"ScalePlatform",(17.7,.45,-33.66),(1.05,.21,.92),STEEL)
        self.solid(scale,"ScaleStem",(18.10,.80,-33.96),(.085,.61,.085),INK)
        self.solid(scale,"ScaleDisplay",(18.10,1.10,-33.96),(.32,.188,.112),GREEN)
        self.record("scale","电子称重示意台","industry",scale,"练习按洗净、分级、称重及包装顺序操作。",[17.7,1.76,-34.82],panel="study")
        storage=self.group("storage",platform)
        for x in (19.15,20.20):
            for z in (-33.43,-34.45):
                self.bar(storage,"RackPost",(x,.03,z),(x,2.1,z),.04,STEEL)
        for y in (.42,.98,1.52):
            self.solid(storage,"Shelf",(19.67,y,-33.95),(1.14,.068,1.07),OAK)
            self.solid(storage,"StockCrate",(19.6,y+.17,-33.95),(.57,.27,.61),INK)
        self.obstacle("storage",(19.67,1.03,-33.95),(1.15,2.1,1.1))
        self.record("storage","生产线仓储货架","industry",storage,"装箱后进入仓储环节。架上的重复周转筐只作为结构细节。",[18.55,1.88,-34.61])

        tractor=self.e.lookup("Tractor")
        cab=self.group("tractor_cab",tractor)
        for xx in (1.33,2.06):
            for zz in (-4.28,-3.52):
                self.bar(cab,"CabFrame",(xx,.93,zz),(xx,1.82,zz),.035,STEEL)
        self.solid(cab,"CabRoof",(1.69,1.874,-3.89),(.92,.13,.90),OAK)
        self.solid(cab,"RearSafetyGlass",(1.355,1.47,-3.91),(.025,.57,.69),GLASS)
        self.solid(cab,"CabFrontGlass",(2.06,1.48,-3.90),(.025,.56,.70),GLASS)
        self.bar(cab,"SteeringPost",(1.97,1.05,-3.89),(1.91,1.39,-3.89),.026,INK)
        wheel=c.polyTorus(name="RV_SteeringWheel",radius=.139,sectionRadius=.017,
                          subdivisionsX=20,subdivisionsY=8,constructionHistory=False)[0]
        c.xform(wheel,ws=True,t=(1.91,1.40,-3.89))
        self.shade(wheel,INK);c.parent(wheel,cab)
        tiller=self.group("tiller",tractor)
        c.xform(tiller,ws=True,t=(1.18,.47,-3.90))
        self.bar(tiller,"ThreePointLink",(1.18,.47,-3.90),(.68,.40,-3.90),.047,STEEL)
        self.solid(tiller,"TillerShield",(.72,.39,-3.9),(.49,.214,1.07),GREEN)
        for k in (-2,-1,0,1,2):
            self.bar(tiller,"RotorTine",(.64,.29,-3.90+k*.16),(.78,.17,-3.90+k*.16),.024,STEEL)
        self.record("tiller","拖拉机后挂旋耕器","machines",tiller,"观察牵引端和升降轴，拖拉机仍保留原有稳定动画。",
                    [-.3,1.75,-2.9],motion="rv_tiller",anchorNode=tiller)

        depot=self.group("drone_pad",self.show)
        self.solid(depot,"LandingSlab",(14.8,.069,-38.9),(6.2,.138,5.0),STONE)
        for i in (-1,1):
            self.solid(depot,"LandingMark",(14.8+i*.76,.143,-38.9),(.21,.011,2.6),IVORY)
        self.solid(depot,"LandingCross",(14.8,.143,-38.9),(1.47,.011,.19),IVORY)
        drone=self.group("drone_body",depot)
        c.xform(drone,ws=True,t=(14.8,.71,-38.9))
        self.e.solid("DroneUpperBody",drone,(14.8,.75,-38.9),(.70,.26,.44),GREEN,"sphere")
        self.solid(drone,"BatteryModule",(14.8,.588,-38.9),(.49,.145,.32),INK)
        self.cylinder(drone,"PayloadTank",(14.8,.427,-38.9),.235,.225,IVORY)
        for x,z in ((13.93,-39.7),(15.67,-39.7),(13.93,-38.1),(15.67,-38.1)):
            self.bar(drone,"CarbonArm",(14.8,.69,-38.9),(x,.75,z),.064,INK)
            self.cylinder(drone,"Motor",(x,.822,z),.11,.137,STEEL)
            p=self.group("rotor_"+str(round(x*10))+"_"+str(abs(round(z*10))),drone)
            c.xform(p,ws=True,t=(x,.922,z))
            for a in (0,120,240):
                blade=self.solid(p,"RotorProp",(x+.176*cos(a*pi/180),.922,z+.176*sin(a*pi/180)),(.328,.026,.08),INK)
                c.rotate(0,-a,0,blade,relative=True)
        for dx in (-.23,.23):
            xx=14.8+dx
            self.bar(drone,"SkidBrace",(xx,.55,-38.86),(xx,.23,-38.62),.036,STEEL)
            self.bar(drone,"SkidRunner",(xx,.174,-39.30),(xx,.174,-38.57),.033,INK)
        self.record("drone","农业巡田多旋翼无人机","machines",drone,"教学模型用于视线巡查，观察机臂、电机、旋翼及起落架。",
                    [12.8,2,-36.6],motion="rv_drone_lift",anchorNode=drone)
        self.record("pad","巡田起降坪","machines",depot,"比较起降净空和记录位置。",[12.6,2,-35.7],panel="study")
        bench=self.table("repair",19.1,-39.2,2.8,1.14)
        self.record("repair","农机维修工作台","machines",bench,"部件观察时先停机，按结构区分工作机构和支撑。",
                    [18.4,1.92,-37.56])

    def energy_and_water(self):
        solar=self.group("solar_field",self.show)
        pivot=self.group("solar_axis",solar)
        c.xform(pivot,ws=True,t=(14.05,1.82,-49.7))
        for x in (12.08,16.02):
            self.solid(solar,"SolarFooting",(x,.09,-49.7),(.56,.18,.52),STONE)
            self.bar(solar,"SolarPier",(x,.17,-49.7),(x,1.82,-49.7),.073,STEEL)
        self.bar(pivot,"TrackerTube",(11.46,1.82,-49.70),(16.65,1.82,-49.70),.043,STEEL)
        for i in range(6):
            x=11.91+i*.85
            self.solid(pivot,"PVExtrusion",(x,1.86,-49.71),(.81,.066,1.35),STEEL)
            for j in (-1,0,1):
                self.solid(pivot,"PVCellString",(x,1.901,-49.71+j*.414),(.765,.013,.372),RIVER)
                for k in range(3):
                    self.solid(pivot,"CellBusbar",(x-.24+k*.24,1.909,-49.71+j*.414),(.014,.005,.347),IVORY)
        self.obstacle("solar",(14.05,.85,-49.7),(5.26,1.70,1.38))
        self.record("solar","单轴可调光伏支架","energy",solar,"从轴筒、立柱和电池板观察朝向变化。",
                    [11,2.37,-47.4],motion="rv_solar",anchorNode=pivot)
        wind=self.group("turbine",self.show)
        self.cylinder(wind,"WindFoundation",(18.15,.111,-51.41),.51,.222,STONE)
        self.lathe(wind,"RV_WindMast",(18.15,.22,-51.41),[(0,.235),(.28,.20),(4.8,.098),(5.07,.09)],STEEL)
        self.e.solid("Nacelle",wind,(18.15,5.34,-51.42),(.37,.32,.81),IVORY,"sphere")
        hub=self.group("wind_rotor",wind)
        c.xform(hub,ws=True,t=(18.15,5.34,-50.98))
        self.cylinder(hub,"WindRotorHub",(18.15,5.34,-50.98),.16,.30,BRASS,(0,0,1))
        for i in range(3):
            a=i*2*pi/3
            ax,ay=cos(a),sin(a)
            blade=self.e.solid("TaperedBlade",hub,(18.15+ax*.95,5.34+ay*.95,-50.85),(1.65,.198,.098),IVORY,"sphere")
            c.rotate(0,0,a*180/pi,blade,relative=True)
        self.obstacle("wind_base",(18.15,.9,-51.41),(1.03,1.8,1.04))
        self.record("wind","乡村小型风力机","energy",wind,"三叶片围绕机舱前端轴心旋转。模型不预测真实功率。",
                    [15.4,2.3,-47.3],motion="rv_wind",anchorNode=hub)
        battery=self.group("battery",self.show)
        self.solid(battery,"EnergyCabinet",(14.7,.89,-52.2),(1.56,1.78,.82),GREEN)
        self.solid(battery,"ServiceDisplay",(14.7,1.28,-51.77),(.59,.287,.047),INK)
        for i in range(7):
            self.solid(battery,"CoolingSlot",(14.7,.31+i*.076,-51.767),(1.29,.026,.035),STEEL)
        self.obstacle("battery",(14.7,.89,-52.2),(1.56,1.78,.82))
        self.record("battery","新能源储能与配电柜","energy",battery,"进入配置实验查看模拟供需差，现场没有接电。",
                    [14.7,1.8,-50.8],panel="study")
        gate=self.group("sluice",self.show)
        self.solid(gate,"SluiceFooting",(24,-.635,-46.55),(2.12,.252,1.03),STONE)
        for x in (23.20,24.90):
            self.solid(gate,"SluicePier",(x,.51,-46.55),(.31,2.27,.49),STONE)
            self.solid(gate,"SluiceGuide",(x,.54,-46.32),(.125,2.08,.082),STEEL)
        self.solid(gate,"SluiceHeadBeam",(24.05,1.72,-46.55),(2.13,.24,.43),OAK)
        leaf=self.group("sluice_leaf",gate)
        self.solid(leaf,"GateSteelPlate",(24.05,.305,-46.55),(1.48,1.09,.12),GREEN)
        self.bar(leaf,"LiftingScrew",(24.05,.86,-46.55),(24.05,1.60,-46.55),.045,STEEL)
        self.record("sluice","河道升降水闸","river",gate,"升降板沿立柱导轨移动，可结合流量与水位练习。",
                    [20.2,2.11,-44.55],motion="rv_sluice",anchorNode=leaf)
        wet=self.group("wetland",self.show)
        self.solid(wet,"GravelBank",(21.0,.034,-53.8),(1.52,.08,5.95),STONE)
        for i in range(18):
            xx=21.55+sin(i*3)*.55
            zz=-51.1-i*.31
            for step in (-1,0,1):
                self.bar(wet,"WetlandReed",(xx,.02,zz),(xx+step*.13,.73+step*.11,zz+.12),.019,LEAF)
        self.record("wetland","河岸生态湿地","river",wet,"观察植被与水边缓冲带。水质模型仅用于教学对比。",
                    [18.8,2.12,-54.6],panel="study")
        meter=self.group("water_monitor",self.show)
        self.solid(meter,"WaterSensorBracket",(21.74,.67,-48.77),(.14,1.35,.14),STEEL)
        self.solid(meter,"WaterSensorHead",(21.74,1.38,-48.77),(.42,.31,.23),IVORY)
        self.bar(meter,"WaterProbe",(21.77,.65,-48.77),(22.7,-.51,-48.77),.043,INK)
        self.record("monitor","水质监测教学探头","river",meter,"探头示意进入水体，界面读数由教学模拟产生。",
                    [20.3,1.8,-48.30],panel="study")
        sand=self.table("planning",15.13,-57.68,6.40,3.05)
        self.solid(sand,"PlanningGround",(15.13,.961,-57.68),(6.22,.085,2.89),GRASS)
        for x in (13.4,16.55):
            self.solid(sand,"RoadLayer",(x,1.012,-57.72),(2.7,.018,.31),SLATE)
            for z in (-57.07,-58.42):
                self.solid(sand,"PlotBlock",(x,1.07,z),(1.3,.09,.79),FIELD)
        self.record("plan","综合村庄规划操作台","practice",sand,"按入口和道路配置民居、公服、绿化、农业和新能源资产。",
                    [13.5,2.35,-54.5],panel="study")

    def legacy(self):
        for key,title,zone,node,description in (
            ("old-plan","振兴成果规划沙盘","results","RiverAndPlan","在室内观察村道与水系，比较沿线服务和通行。"),
            ("old-homes","原民居与院落缩比组","homes","VillageCourt","由室内缩比院落对照室外可进入民居。"),
            ("old-tractor","拖拉机","machines","Tractor","可观察新增驾驶室、方向盘、车窗与既有匹配轮距的行驶演示。"),
            ("old-greenhouse","原温室结构对照模型","greenhouse","Greenhouse","比较旧展品的拱架和室外温室的可进入布置。"),
            ("old-field","室内果树与作物沙盘","field","CropField","从主管、支管和作物分区对照室外示意田床。"),
            ("old-produce","原农产品与产业展柜","results","Produce","观察分级、包装、储藏和运输顺序。"),
            ("old-console","振兴成果数字查询台","results","DigitalStation","从既有展板和学习说明辨认五大振兴。"),
        ):
            self.record(key,title,zone,self.e.lookup(node),description,legacy=True)

    def cameras(self):
        aliases=("CAM_Entrance","CAM_InteriorWide","CAM_KeyExhibit","CAM_FeatureExhibit","CAM_Digital")
        records=[]
        for i,(key,title,_,eye,target) in enumerate(ZONES):
            name=aliases[i] if i<len(aliases) else f"CAM_RV_{key}"
            if not c.objExists(name):
                c.parent(c.rename(c.camera()[0],name),"GRP_CAMERAS")
            self.camera(name,title,eye,target,25,records)
        self.camera("CAM_TopStructure","室内外总览",(82,85,66),(0,.13,-22.2),36,records)
        c.setAttr(c.listRelatives("CAM_TopStructure",shapes=True,type="camera")[0]+".farClipPlane",250)
        for name,title,eye,target in (
            ("CAM_RV_detail","温室风机设备特写",(-18.6,2.01,-47.3),(-15.3,2.05,-50.98)),
            ("CAM_RV_role1","乡村讲解员",(.15,1.65,10.68),(-2.7,1.07,8.75)),
            ("CAM_RV_role2","农业技术员",(-13,1.9,-39.61),(-15.6,1.09,-41.03)),
            ("CAM_RV_role3","乡村村民",(-10.8,1.76,-49.5),(-13.0,1.10,-51.15)),
            ("CAM_RV_walk","室内外连接通道",(0,1.73,-8.22),(0,1.2,-32)),
        ):
            c.parent(c.rename(c.camera()[0],name),"GRP_CAMERAS")
            self.camera(name,title,eye,target,34 if name!="CAM_RV_walk" else 23,records)
        return records
