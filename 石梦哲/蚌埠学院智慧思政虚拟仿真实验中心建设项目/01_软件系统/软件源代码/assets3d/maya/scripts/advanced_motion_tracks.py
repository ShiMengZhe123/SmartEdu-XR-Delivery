"""Maya-authored motions for the individual teaching exhibits."""
from __future__ import annotations

import math

import maya.cmds as c

from advanced_motion_geometry import (BLACK, BLUE, BRASS, GOLD, IVORY, TEAL, bounds,
                                      guided_nodes, short)


def track_many(e, nodes, attribute, offsets):
    for node in nodes:
        e.track(node, attribute, offsets)


def exhibit_motion(e, cue, scope, label):
    """Assign keys to a known exhibit hierarchy and return the showcase camera."""
    if cue in {"door", "window", "vent", "farm_solar"}:
        item = {"door": ("PortalLeaf", "rotateY", 76), "window": ("PortalLeaf", "rotateY", -67),
                "vent": ("GlazedVent", "rotateX", 38), "farm_solar": ("RuralSolar", "rotateX", 32)}
        group, axis, turn = item[cue]
        e.track(e.parts[group], axis, [0, turn, turn, 0])
    elif cue == "book":
        if e.code == "001":
            page = e.find("ASSET_OPEN_BOOK", "BOOK_R_Page_06")[0]
            spine = bounds(e.find("ASSET_OPEN_BOOK", "BOOK_Spine"))[0]
            group = e.hinge("BookLeaf", "ASSET_OPEN_BOOK", [page], spine)
        else:
            pages = e.find(scope, "BoundVolume_*")
            page = max(pages, key=lambda node: bounds([node])[0][1])
            pivot, size = bounds([page])
            pivot[0] -= size[0]*.47
            group = e.hinge(f"{scope}_Cover", scope, [page], pivot)
        e.track(group, "rotateZ", [0, 96, 151, 151])
    elif cue == "cabinet":
        nodes = e.find("ASSET_V3_BOOKCASE", "V3_BookCase_GlassTop")
        center, size = bounds(nodes)
        center[2] -= size[2] * .48
        group = e.hinge("CabinetLid", "ASSET_V3_BOOKCASE", nodes, center)
        e.track(group, "rotateX", [0, -58, -58, 0])
    elif cue in {"scroll001", "scroll006"}:
        if cue == "scroll001":
            scope = "ASSET_V3_SCROLLCASE"
        scroll = e.find(scope, "*ScrollSheet,ScrollPaper_*")
        rods = e.find(scope, "*ScrollL,*ScrollR,ScrollRod_*")
        center, size = bounds(scroll)
        spread = size[0] * .30
        for rod in sorted(rods, key=lambda node: bounds([node])[0][0]):
            direction = 1 if bounds([rod])[0][0] > center[0] else -1
            e.track(rod, "translateX", [-direction*spread, -direction*spread*.45, 0, 0])
            e.track(rod, "rotateY", [-70 * direction, -34 * direction, 0, 0])
        e.track(scroll[0], "scaleX", [-.62, -.21, 0, 0])
    elif cue == "timeline001":
        nodes = e.find("GRP_V3_EXHIBITION_DETAIL", "BOARD_0[3-9]_Content,BOARD_1[0-2]_Content")
        e.reveal(nodes[:12])
    elif cue in {"screen001", "screen", "classscreen", "case", "clerk", "map002", "local_map"}:
        number = 3 if cue not in {"case", "clerk", "map002", "local_map"} else 4
        panels = {"screen001":"DIG_WallScreen","screen":"DigitalWallFace_*","classscreen":"TeachingDisplayFace_*",
                  "case":"CourtBackdropFace_*","clerk":"MonitorImage_*","map002":"MeetingMapFace_*","local_map":"HuaiMapFace_*"}
        if cue == "screen001":
            scope = "ASSET_DIGITAL_CONSOLE"
        basis, size = bounds(e.find(scope, panels[cue]))
        x,y,z = basis
        width = max(size[0], size[2], .25)
        visual = e.group(label + "_Guide", e.lookup(scope))
        colored = (TEAL, GOLD, BLUE, IVORY)
        forward = 1 if size[0] >= size[2] else 0
        # Outline highlights sit forward of the mapped teaching surface.
        for i in range(number):
            if forward:
                p = (x+(i-(number-1)*.5)*width*.19, y-size[1]*.31, z+.026)
                dims = (width*.13,.04,.053)
            else:
                p = (x+.026, y-size[1]*.31, z+(i-(number-1)*.5)*width*.19)
                dims = (.054,.04,width*.13)
            marker = e.solid("ScreenIndicator", visual, p, dims, colored[i])
            e.reveal([marker], axis="scaleY")
            e.track(marker, "translateY", [-.02, .05 + i*.032, 0, 0], (0, .18+i*.12, .40+i*.12, 1))
    elif cue == "route":
        x,y,z = e.focus(scope)["target"]
        y = .08
        nodes = guided_nodes(e, scope, label + "_Route",
                             [(x+(i-4)*.42, y, z+1.9+.30*math.sin(i*.8)) for i in range(9)])
        e.reveal(nodes, axis="scaleY")
        for i,node in enumerate(nodes):
            e.track(node, "translateY", [0,.16,0,0], (0,.10+.06*i,.22+.06*i,1))
    elif cue == "flame":
        root = e.lookup(scope)
        chimneys = e.find(scope, "Chimney_*")
        for index,glass in enumerate(chimneys):
            loc, size = bounds([glass])
            loc[1] -= size[1]*.18
            flame = e.solid("LampFlame", root, loc, (.058,.142,.058), GOLD, "sphere")
            e.track(flame, "scaleY", [0,-.028,.034,-.023,0])
            e.track(flame, "rotateZ", [0,7,-9,4,0])
    elif cue == "press":
        e.track(e.find(scope,"PressPlate_*")[0],"translateY",[0,-.14,-.14,0])
        lever = e.find(scope,"PressLever_*")[0]
        center, size = bounds([lever])
        center[0] -= size[0]*.45
        axis = e.hinge("PressLeverAxis", scope, [lever], center)
        e.track(axis,"rotateZ",[0,-28,-28,0])
    elif cue == "network":
        frame, _ = bounds(e.find(scope,"StonePlinth_*"))
        x,y,z = frame
        nodes = guided_nodes(e,scope,"LearningNetwork",
                              [(x+1.4*math.cos(i*.7),y+.23,z+1.4*math.sin(i*.7)) for i in range(9)], TEAL)
        e.reveal(nodes, "scaleY")
        for index,node in enumerate(nodes):
            e.track(node,"translateY",[0,.20+index*.027,0,0],(0,.16+.055*index,.32+.055*index,1))
    elif cue == "alcoves":
        for index in range(1,7):
            panel = e.find(f"SpiritAlcove{index}", "TopicBoardFace_*")[0]
            e.track(panel, "translateZ", [0, .10, .23, 0], (0, .11+index*.05, .40+index*.05, 1))
    elif cue == "lantern":
        e.reveal(e.find(scope,"SpiralLight_*"), "scaleY")
    elif cue in {"bicycle", "sewing", "tractor"}:
        wheels = e.wheel_sets(scope)
        for wheel in wheels:
            e.track(wheel,"rotateZ",[0,90,180,270,360])
        if cue == "bicycle":
            wheel = e.hinge("BikeCrank", scope, e.find(scope,"ChainRing_*"))
            e.track(wheel,"rotateZ",[0,45,90,135,180])
            e.shift(e.find(scope,"ChainRun_*")[0],(.07,0,0),(0,1,0,-1,0))
        elif cue == "sewing":
            e.track(e.find(scope,"Needle_*")[0],"translateY",[0,-.11,0,-.11,0])
            e.track(e.find(scope,"Treadle_*")[0],"rotateX",[0,12,0,-12,0])
        else:
            e.shift(e.lookup(scope),(1.65,0,.28),(0,.50,1,1))
    elif cue == "spindle":
        spindle = e.find(scope, "MachineSpindle_*")[0]
        e.track(spindle,"rotateY",[0,120,240,360])
        e.track(spindle,"translateY",[0,-.24,-.24,0])
        e.track(e.find(scope,"ToolingTray_*")[0],"translateZ",[0,.11,.11,0])
    elif cue in {"road", "mini_train", "rail"}:
        if cue == "road":
            for i,node in enumerate(e.find(scope,"ModernTraffic_*")):
                e.shift(node, (.23 if i%2 else -.27,0,.017),(0,.52,1,0))
        elif cue == "mini_train":
            center,size = bounds(e.find(scope,"Rail_*"))
            x,y,z=center
            train = e.group("ReformRailVehicle",e.lookup(scope),pivot=(x,y,z))
            for i in range(3):
                bodyx = x- .51 + i*.51
                e.solid("RailCar",train,(bodyx,y+.12,z),(.47,.20,.20),IVORY)
                e.solid("RailBelt",train,(bodyx,y+.152,z+.10),(.40,.044,.019),TEAL)
                for side in (-1,1):
                    e.solid("Bogey",train,(bodyx+side*.14,y+.02,z),(.105,.073,.181),BLACK)
            e.shift(train,(max(.08, (size[0]-1.7)*.45),0,0),(-1,0,1,0,-1))
        else:
            body = e.find(scope,"AerodynamicNose_*,CockpitWindow_*,HeadLamp_*,CoachBody_*,PassengerWindow_*,RailAxle_*,RailWheel_*")
            root = e.hinge("RailCars",scope,body)
            e.shift(root,(1.25,0,0),(0,.45,1,1))
            track_many(e,e.find(scope,"RailWheel_*"),"rotateY",[0,130,260,390])
    elif cue in {"city", "local_city", "period"}:
        if cue == "period":
            e.reveal(e.find(scope,"CRTGlass_*,PhoneBase_*,RadioGrille_*"), "scaleY")
        else:
            nodes = e.find(scope,"TowerMass_*,TowerFloor_*,Penthouse_*")
            for i,node in enumerate(nodes):
                start_offset = -.28 + i%5*.036
                e.track(node,"translateY",[start_offset,start_offset,0,0],(0,.06+(i%8)*.037,.52+(i%8)*.041,1))
    elif cue in {"night", "village_night"}:
        root = e.lookup(scope)
        towers = e.find(scope, "TowerMass_*" if cue == "night" else "FarmModel_*")
        for i,tower in enumerate(towers):
            loc,size = bounds([tower])
            x,y,z=loc
            for layer in range(3):
                lamp = e.solid("LitWindow", root, (x,y+(layer-1)*size[1]*.22,z+size[2]*.51),
                               (size[0]*.63,.033,.022), GOLD)
                e.track(lamp,"scaleY",[-.98,-.98,0,0],(0,.19+i*.055,.42+i*.055,1))
    elif cue in {"solar", "tracker"}:
        frames = e.find(scope, "ArrayFrame_*")
        centers = [bounds([node])[0] for node in frames]
        teams = [[] for _ in frames]
        for node in e.find(scope,"ArrayFrame_*,PhotovoltaicCell_*,BusBar_*"):
            nearest=min(range(len(teams)), key=lambda i: math.dist(bounds([node])[0],centers[i]))
            teams[nearest].append(node)
        for i,team in enumerate(teams):
            center,size=bounds(team)
            side = -1 if i == 0 else 1
            center[0] += (-side if cue == "solar" else 0) * size[0]*.46
            wing=e.hinge(f"{scope}_Panel{i}",scope,team,center)
            if cue == "solar":
                e.track(wing,"rotateZ",[side*84,side*43,0,0])
            else:
                e.track(wing,"rotateX",[0,33,-14,0])
    elif cue == "orbit_explode":
        for i,node in enumerate(e.find(scope,"LabModule_*,DockingRing_*,CoreModule_*,FrontDock_*,Dish_*,DishFeed_*")):
            center,_=bounds([node])
            x,y,z=center
            sign = 1 if x > -5.2 else -1
            e.shift(node,(sign*(.39+i%3*.17),.11+(i%2)*.18,.08*(i%4)),(0,1,1,0))
    elif cue == "antenna":
        swivel = e.hinge("AntennaSwivel",scope,e.find(scope,"Dish_*,DishFeed_*"))
        e.track(swivel,"rotateY",[0,-46,52,0])
        e.track(swivel,"rotateX",[0,-14,14,0])
    elif cue == "rocket":
        nozzles = e.hinge("RocketPropulsion",scope,e.find(scope,"Nozzle_*,Fin_*"))
        e.shift(nozzles,(.62,.16,.22),(0,1,1,0))
        for i,node in enumerate(e.find(scope,"StageMark_*")):
            e.shift(node,((i+1)*.19, .30+i*.10, -.24),(0,1,1,0))
    elif cue == "robot":
        robot_motion(e,scope)
    elif cue == "conveyor":
        for node in e.find(scope,"ConveyorRoller_*"):
            hinge=e.hinge("Roller_"+short(node),scope,[node])
            e.track(hinge,"rotateZ",[0,90,180,270,360])
        e.shift(e.find(scope,"ProductCarrier_*")[0],(.70,0,0),(0,.5,1,0))
    elif cue == "wind":
        hub=e.find(scope,"RotorHub_*")[0]
        blades=e.find(scope,"TwistBlade_*")
        rotor=e.hinge("WindRotor",scope,[hub]+blades,bounds([hub])[0])
        e.track(rotor,"rotateZ",[0,90,180,270,360])
    elif cue == "lab":
        for i,node in enumerate(e.find(scope,"MonitorHousing_*,MonitorImage_*,MonitorFoot_*,Keyboard_*,LabVessel_*")):
            e.shift(node,((i%3-1)*.29,.21+(i%4)*.08,.08),(0,1,1,0))
    elif cue in {"porcelain", "pottery"}:
        vessel = e.find(scope,"VesselProfile_*")[0]
        spindle = e.hinge("CeramicTurntable",scope,[vessel])
        if cue == "porcelain":
            e.track(spindle, "rotateY", [0,90,180,270,360])
        else:
            e.track(spindle, "scale", [(-.24,-.53,-.24),(-.13,-.21,-.13),(0,0,0),(0,0,0)])
            e.track(spindle, "rotateY", [0,110,220,330])
    elif cue in {"tenon_out", "tenon_in", "dougong"}:
        if cue == "dougong":
            nodes=e.find(scope,"BracketSeat_*,PerpendicularArm_*")
            for i,node in enumerate(sorted(nodes,key=lambda n: bounds([n])[0][1])):
                e.shift(node,(.14, .035*(i+1),0),(0,1,1,0))
        else:
            fixed=e.find(scope,"MortiseCheek_*")
            join=e.hinge("MortiseTenon",scope,e.find(scope,"TenonShoulder_*,TenonTongue_*"))
            for i,node in enumerate(fixed):
                pattern=(0,1,1) if cue == "tenon_out" else (1,1,0)
                e.shift(node,(-.15,.045*i,.07*(i-1)),pattern)
            e.shift(join,(.44,.06,0),(0,1,1) if cue == "tenon_out" else (1,1,0))
    elif cue == "scales":
        arm=e.find(scope,"PivotArm_*")[0]
        pivot=bounds([arm])[0]
        hinge=e.hinge("ScaleBalance",scope,[arm]+e.find(scope,"Suspension_*,ScalePan_*"),pivot)
        e.track(hinge,"rotateZ",[0,11,-7,0])
    elif cue.startswith("avatar_") or cue == "court_roles":
        avatar_motion(e,cue)
    elif cue == "water_irrigate":
        for i,node in enumerate(e.find(scope,"DripBranch_*")[:8]):
            x,y,z=bounds([node])[0]
            drop=e.solid("IrrigationPulse",e.lookup(scope),(x,y+.068,z-.50),(.045,.039,.17),BLUE,"sphere")
            e.track(drop,"translateZ",[0,.61,1.16,0],(0,.30+i*.018,.70+i*.016,1))
    elif cue == "crop":
        for i,node in enumerate(e.find(scope,"Crop_*,LeafPair_*")):
            axis = node + ".scaleY"
            rest = c.getAttr(axis,time=1)
            e.track(node,"scaleY",[-rest*.68,-rest*.32,0,0],(0,.16+i%7*.030,.56+i%7*.036,1))
    elif cue in {"riffle","river010"}:
        track_many(e,e.find(scope,"WaterRiffle_*" if cue == "riffle" else "WaterRipple_*"),
                   "translateZ",[0,.14,.28,0])
    elif cue == "trees":
        for i,node in enumerate(e.find(scope,"Canopy_*,Fruit_*,Branch_*")):
            e.track(node,"rotateZ",[0,(1+i%3)*2,-(1+i%4),0])
    elif cue == "archaeology":
        nodes=e.find(scope,"ADV_SoilLayer_*")
        for i,node in enumerate(nodes):
            e.shift(node,(0,i*.09,.26*i),(0,1,1,0))
    elif cue == "relic":
        for i,node in enumerate(e.find(scope,"BoneHandle_*,GroundStoneTool_*,CarvedBoneTip_*,EarthenBowl_*")):
            e.shift(node,((i-3)*.04,.10+i%3*.058,.11),(0,1,1,0))
    elif cue == "boat":
        hull=e.find(scope,"PlankedBoatHull_*,BoatRib_*,BoatThwart_*,Gunwale_*,OarShaft_*,OarBlade_*")
        boat=e.hinge("RiverBoat",scope,hull)
        e.track(boat,"translate",[(0,0,0),(.22,.018,.11),(.79,0,.20),(1.36,.012,.22)])
        e.track(boat,"rotateY",[0,-5,3,0])
    else:
        raise ValueError(f"Unknown motion {cue}")
    return e.focus(scope)


def robot_motion(e, scope):
    housing = e.find(scope,"JointHousing_*")
    caps = e.find(scope,"ServoCap_*")
    links = e.find(scope,"ArmLink_*")
    cables = e.find(scope,"CableGuide_*")
    jaws = e.find(scope,"GripperJaw_*")
    parent=e.lookup(scope)
    joint_groups=[]
    for i,node in enumerate(housing):
        pivot=bounds([node])[0]
        members=[node,caps[i],*links[i*2:i*2+2],cables[i]]
        group=e.group(f"ArmJoint{i}",parent,members,pivot)
        joint_groups.append(short(group))
        parent=group
    for j,jaw in enumerate(jaws):
        pivot=bounds([jaw])[0]
        group=e.group(f"ArmJaw{j}",parent,[jaw],pivot)
        e.track(group,"rotateZ",[0,(j*2-1)*19,0,0,(j*2-1)*12,0])
    e.track(joint_groups[0],"rotateY",[0,12,20,28,-22,0])
    e.track(joint_groups[1],"rotateZ",[0,-13,-28,-18,-12,0])
    e.track(joint_groups[2],"rotateZ",[0,8,21,10,16,0])
    e.track(joint_groups[3],"rotateX",[0,6,-10,14,9,0])
    # Object follows the tabletop handoff route while the arm performs its reach.
    carrier=e.find(scope,"ProductCarrier_*")[0]
    e.track(carrier,"translate",[(0,0,0),(0,0,0),(0,0,0),(-.28,.11,0),(-.46,.12,-.05),(-.52,0,-.10)])


def avatar_motion(e,cue):
    prefix = "CourtRole" if cue == "court_roles" else "ClassroomGuide"
    root = e.lookup(e.parts[prefix])
    def pose(joint, axis, values):
        e.track(prefix + ":DH_" + joint, "rotate" + axis, values)
    if cue in {"avatar_walk","court_roles"}:
        for side,sign in (("L",1),("R",-1)):
            pose(f"hip_{side}", "X", [0,24*sign,0,-24*sign,0])
            pose(f"knee_{side}","X",[0,18*(1 if sign>0 else 0),0,18*(1 if sign<0 else 0),0])
            pose(f"shoulder_{side}","X",[0,-19*sign,0,19*sign,0])
        if cue == "court_roles":
            e.shift(root,(1.38,0,-.44),(0,.46,1,1))
    elif cue in {"avatar_sit","avatar_stand"}:
        v = [0,1,1,1] if cue == "avatar_sit" else [1,1,.4,0]
        for side in ("L","R"):
            pose(f"hip_{side}","X",[-67*k for k in v])
            pose(f"knee_{side}","X",[74*k for k in v])
        pose("spine","X",[12*k for k in v])
        e.shift(root,(0,-.45,.05),v)
    elif cue in {"avatar_talk","avatar_raise"}:
        n = -63 if cue == "avatar_raise" else -21
        pose("shoulder_R","Z",[0,n*.5,n,n,0])
        pose("elbow_R","X",[0,16,46,29,0])
        pose("head","Y",[0,-8,7,-3,0])
        if cue == "avatar_talk":
            pose("jaw","X",[0,5,-2,4,0])
    else:
        e.shift(root,(0,.012,0),(0,1,0,-1,0))
        pose("spine","Z",[0,1.5,0,-1.5,0])
