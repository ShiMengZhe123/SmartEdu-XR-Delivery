"""Final-pass art changes on the existing V4 master, in meter units."""
from math import sqrt
import re

import maya.api.OpenMaya as om
import maya.cmds as c

from advanced_motion_geometry import Exhibit, bounds, short
from polish_glb_materials import PROFILES, family


# Each room's ceiling and fill respect its original program and wall palette.
ROOMS = {
    "001": ((.73,.64,.48), (1,.89,.72), "coffers", "ASSET_OPEN_BOOK"),
    "002": ((.56,.45,.33), (1,.84,.64), "timber", "MemorialRelief"),
    "003": ((.68,.52,.42), (1,.82,.72), "coffers", "SpiralLantern"),
    "004": ((.71,.70,.64), (1,.91,.77), "coffers", "FutureCity"),
    "005": ((.61,.69,.76), (.84,.93,1), "services", "RobotCell"),
    "006": ((.67,.55,.36), (1,.85,.61), "timber", "PorcelainVessels"),
    "007": ((.69,.68,.60), (.97,.95,.87), "coffers", "Courtroom"),
    "008": ((.74,.76,.74), (.91,.97,1), "services", "TeachingPodium"),
    "009": ((.68,.70,.53), (.97,1,.82), "timber", "Greenhouse"),
    "010": ((.68,.62,.49), (1,.91,.72), "coffers", "HuaiNavigation"),
}
OAK = ("Oak", (.24,.147,.082), .05)
BRASS = ("Brass", (.48,.32,.14), .62)
STONE = ("Stone", (.44,.38,.28), .05)
PALE = ("Ivory", (.66,.61,.49), 0)
IRON = ("Black", (.077,.087,.091), .15)
BLUE = ("PorcelainBlue", (.075,.16,.28), .05)


def material_key(name):
    known = family(name)
    if known in PROFILES:
        return known
    if re.fullmatch(r"MAT_board_\d+", name, re.I):
        return "board"
    match = re.fullmatch(r"MAT_([a-z]+)", name, re.I)
    if match and match[1].lower() in PROFILES:
        return match[1].lower()
    return None


def assign(e, nodes, spec):
    shading = e.material(*spec)
    for node in nodes:
        shapes = c.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type="mesh")
        if shapes:
            c.sets(shapes, edit=True, forceElement=shading)


def by(scope, pattern):
    roots = c.ls(scope, long=True, type="transform") or []
    from fnmatch import fnmatchcase
    return sorted(
        child for root in roots
        for child in c.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or []
        if fnmatchcase(short(child), pattern) and c.listRelatives(child, shapes=True, noIntermediate=True, type="mesh")
    )


def finish_materials():
    touched = []
    for shader in c.ls(type="phong") or []:
        key = material_key(shader)
        if not key:
            continue
        metallic, roughness = PROFILES[key]
        gloss = max(2.0, min(90.0, 2 / roughness**2 - 2))
        specular = .06 + metallic*.55
        c.setAttr(shader+".cosinePower", gloss)
        c.setAttr(shader+".specularColor", specular,specular,specular,type="double3")
        if not c.attributeQuery("smartEduRoughness", node=shader, exists=True):
            for attribute, value in (("smartEduRoughness",roughness),("smartEduMetalness",metallic)):
                c.addAttr(shader, longName=attribute, attributeType="double", defaultValue=value)
                c.setAttr(shader+"."+attribute, value)
        touched.append(shader)
    return touched


def transform_group(parent, name):
    return c.group(empty=True, name="FINAL_"+name, parent=parent)


def ceiling(e, code):
    palette, lightcolor, design, _ = ROOMS[code]
    root = e.lookup("GRP_CEILING")
    center, extent = bounds(root)
    x, y, z = center
    w, _, d = extent
    mats = ("CeilingWarm",palette,.02)
    roof = by("GRP_CEILING","RoofWing_*") or by("GRP_CEILING","*Panel*")
    fins = by("GRP_CEILING","CeilingFin_*")
    if roof:
        assign(e, roof, mats)
    glow = c.listConnections(e.material(*mats)+".surfaceShader", source=True, destination=False)[0]
    c.setAttr(glow+".incandescence",*(v*.28 for v in palette),type="double3")
    if fins:
        assign(e, fins, mats if design != "timber" else OAK)
    group = transform_group(root,"CeilingDetail")
    shade = min(.87, max(.52,palette[0]+.10))
    baffle = ("CeilingBaffle",(shade,shade*.94,shade*.84),0)
    for side in (-1, 1):
        for i in range(3):
            zz=z+(i-1)*d*.26
            xx=x+side*w*.25
            if design == "coffers":
                for s in (-1,1):
                    e.solid("CrossBeam", group, (xx,y-.13,zz+s*d*.095),
                            (w*.37,.092,.115), baffle)
            elif design == "services":
                e.solid("ServiceCassette", group, (xx,y-.11,zz),
                        (w*.17,.075,d*.14),baffle)
                for s in (-1,1):
                    e.solid("Diffuser",group,(xx+s*w*.053,y-.157,zz),
                             (.065,.025,d*.142),("Ivory",(.78,.74,.64),0,.17))
            else:
                e.solid("TimberTruss",group,(xx,y-.13,zz),(w*.40,.145,.14),OAK)
    ambient = next(iter(c.ls(type="ambientLight") or []),None)
    if ambient:
        c.setAttr(ambient+".intensity", .77)
        c.setAttr(ambient+".color", *lightcolor,type="double3")
    for shape in c.ls(type="spotLight") or []:
        if "BoardWash" in shape:
            c.setAttr(shape+".intensity",1.42)
            c.setAttr(shape+".color",*lightcolor,type="double3")


def panels():
    corrected = []
    for face in c.ls("Board_*Face_*","BOARD_*_Content",long=True,type="transform"):
        parents = c.listRelatives(face,parent=True,fullPath=True) or []
        if not parents:
            continue
        x, _, _ = c.xform(face,q=True,ws=True,t=True)
        if abs(x) < 4:
            continue
        # Pull the artwork clear of the surrounding trim and co-planar backing.
        c.move(-.014 if x>0 else .014,0,0,face,relative=True,worldSpace=True)
        for shape in c.listRelatives(face,shapes=True,noIntermediate=True,type="mesh") or []:
            c.setAttr(shape+".doubleSided", True)
        corrected.append(short(face))
    return corrected


def details(e, code):
    scope = ROOMS[code][3]
    root = e.lookup(scope)
    group = transform_group(root,"ExhibitDetail")
    if code == "001":
        page = e.lookup("ADV_BookLeaf")
        points = by("ADV_BookLeaf","BOOK_R_Page_*")
        (x,y,z),(w,h,d)=bounds(points)
        for i in range(3):
            e.solid("PageEdge",page,(x-w*.44,y-h*.18+i*.021,z),(.021,.009,d*.83),PALE)
        base = bounds(e.find(scope,"BOOK_Plinth"))[0]
        e.solid("RecessedPlinthBand",group,(base[0],base[1]+.05,base[2]+.61),(2.58,.034,.025),BRASS)
    elif code == "002":
        pieces=by(scope,"ReliefHead_*")+by(scope,"ReliefBody_*")+by(scope,"ReliefShoulder_*")
        assign(e,pieces,("Stone",(.43,.34,.255),.08))
        # Original symbolic carved figures, with varied profiles and no portrait claim.
        c.delete(pieces)
        x,y,z=bounds(e.find(scope,"ReliefBack_*"))[0]
        for i in range(7):
            height=(.72,.95,.84,1.08,.87,.99,.77)[i]
            sign=-1 if i%2 else 1
            silhouette=[(-.18,0),(.15,0),(.116,.36),(.19,.46),(.15,.59),
                        (.076,.64),(.118,.77),(.086,.91),(.032,1),
                        (-.056,.985),(-.105,.898),(-.126,.77),
                        (-.077,.65),(-.15,.59),(-.20,.46),(-.10,.35)]
            ox=x+(i-3)*.52
            knots=[(ox+a*sign,y-.52+b*height,z+.153) for a,b in silhouette]
            body=c.polyCreateFacet(point=knots,name=f"FINAL_CarvedFigure_{i+1:02d}",
                                   constructionHistory=False)[0]
            body=c.parent(body,group)[0]
            c.polyExtrudeFacet(body+".f[0]", thickness=.034, constructionHistory=False)
            c.polyAutoProjection(body,constructionHistory=False)
            assign(e,[body],("Stone",(.43,.34,.255),.08))
        x,y,z=bounds(e.find(scope,"ReliefBack_*"))[0]
        for i in (-1,1):
            e.solid("InscriptionRail",group,(x+i*1.17,y-.81,z+.172),(1.9,.16,.048),BRASS)
        press=e.lookup("CommunicationAndLight")
        for node in by(press,"PressUpright_*"):
            (xx,yy,zz),size=bounds(node)
            e.solid("PressFastener",press,(xx,yy+size[1]*.38,zz+size[2]*.51),(.072,.072,.025),IRON,"sphere")
    elif code == "003":
        leaves=by(scope,"SpiralLeaf_*")
        for i,node in enumerate(leaves):
            mat=(("Oak",(.24,.125,.078),.06) if i%3 else ("Brass",(.46,.27,.11),.42))
            assign(e,[node],mat)
            (x,y,z),(w,h,d)=bounds(node)
            if i%3 != 0:
                continue
            e.solid("LeafEdge",group,(x,y+h*.31,z+d*.49),(.037,h*.42,.027),BRASS)
        for i in range(1,7):
            panel=e.lookup(f"SpiritAlcove{i}")
            (x,y,z),(w,h,d)=bounds(by(panel,"TopicBoardFace_*"))
            e.solid("BookRest",panel,(x,y-h*.70,z+.14),(w*.69,.026,.27),OAK)
            for sign in (-1,1):
                e.solid("ReadingSupport",panel,(x+sign*w*.23,y-h*.79,z+.14),(.035,.19,.14),BRASS)
    elif code == "004":
        for i,tower in enumerate(by(scope,"TowerMass_*")):
            (x,y,z),(w,h,d)=bounds(tower)
            for side in (-1,0,1):
                e.solid("FacadeMullion",group,(x+side*w*.26,y,z+d*.51),(.019,h*.91,.018),IRON)
            e.solid("RooftopCoping",group,(x,y+h*.5,z),(w*1.04,.023,d*1.04),PALE)
        road=by(scope,"MainRoad_*")
        if road:
            (x,y,z),(w,h,d)=bounds(road)
            for side in (-1,1):
                e.solid("SidewalkCurb",group,(x,y+h*.49,z+side*d*.54),(w,.028,.05),STONE)
    elif code == "005":
        rail=e.lookup("ADV_RailCars")
        (x,y,z),(w,h,d)=bounds(by(rail,"CoachBody_*"))
        for side in (-1,1):
            e.solid("TrainSill",rail,(x,y-h*.27,z+side*d*.503),(w*.94,.045,.018),BLUE)
        (x,y,z),(w,h,d)=bounds(by("Spacecraft","LaunchPad_*"))
        for i in (-1,1):
            e.solid("LaunchPadFitting",e.lookup("Spacecraft"),(x+i*w*.31,y+h*.52,z),(.22,.086,.21),IRON)
        for i in (0,1):
            pivot=e.lookup(f"ADV_OrbitalStation_Panel{i}")
            x,y,z=c.xform(pivot,q=True,ws=True,t=True)
            e.solid("SolarHinge",pivot,(x,y,z),(.12,.085,.49),BRASS)
    elif code == "006":
        frame=e.lookup("TimberGateway")
        for board in by(frame,"MainBeam_*"):
            (x,y,z),(w,h,d)=bounds(board)
            for sign in (-1,1):
                e.solid("BeamEndCap",frame,(x+sign*w*.48,y,z),(.076,h*.88,d*1.01),BRASS)
        joinery=e.lookup("JoineryWorkshop")
        # Four pieces form a socket open on the positive X insertion side. The
        # existing tongue enters from X=-6.15 to X=-6.59 at y=.94, z=1.91.
        for sign in (-1,1):
            e.solid("MortiseSide",joinery,(-6.67,.94,1.91+sign*.111),
                    (.253,.163,.053),OAK)
            e.solid("MortiseLip",joinery,(-6.67,.94+sign*.072,1.91),
                    (.253,.034,.165),OAK)
        e.solid("MortiseEnd",joinery,(-6.81,.94,1.91),(.038,.178,.27),BRASS)
        for vase in by(scope,"VesselProfile_*"):
            (x,y,z),(w,h,d)=bounds(vase)
            e.solid("VesselSupport",group,(x,y-h*.5-.007,z),(w*.72,.016,d*.72),OAK)
    elif code == "007":
        for desk in by(scope,"BenchInset_*"):
            (x,y,z),(w,h,d)=bounds(desk)
            assign(e,[desk],("Oak",(.22,.135,.073),.04))
            e.solid("BenchInsetBead",group,(x,y-h*.38,z+d*.53),(w*.90,.025,.035),BRASS)
        for panel in ("PartyBenchL","PartyBenchR","ClerkBench"):
            if c.objExists(panel):
                assign(e,by(panel,"Seat_*")+by(panel,"Backrest_*"),("Oak",(.22,.135,.073),.04))
    elif code == "008":
        for panel in by(scope,"TeachingDisplayBack_*"):
            (x,y,z),(w,h,d)=bounds(panel)
            for side in (-1,1):
                for i in range(5):
                    e.solid("AcousticFelt",group,(x+side*w*.59,y+(i-2)*h*.17,z-.053),
                            (w*.10,h*.095,.076),("Ivory",(.55,.57,.58),0))
            e.solid("DisplayCableRail",group,(x,y-h*.57,z),(w*.86,.073,.047),IRON)
        seats=by("GRP_StudentSeats","Seat_*")+by("GRP_StudentSeats","Backrest_*")
        assign(e,seats,("Oak",(.243,.265,.272),.04))
    elif code == "009":
        (x,y,z),(w,h,d)=bounds(by(scope,"PlantingBed_*"))
        for side in (-1,1):
            e.solid("DrainageChannel",group,(x+side*w*.52,y-h*.48,z),(w*.037,.033,d*.94),STONE)
        tractor=e.lookup("Tractor")
        for bar in by(tractor,"RollBar_*"):
            (x,y,z),(w,h,d)=bounds(bar)
            if h>.5:
                e.solid("RollbarMount",tractor,(x,y-h*.5+.025,z),(.18,.072,.16),IRON)
    elif code == "010":
        for post in by(scope,"BridgeAbutment_*"):
            (x,y,z),(w,h,d)=bounds(post)
            for side in (-1,1):
                e.solid("AbutmentCourse",group,(x,y+side*h*.24,z+d*.503),(w*.92,.028,.028),STONE)
        datum=by("Archaeology","ADV_ProbeDatum_*")
        if datum:
            (x,y,z),(w,h,d)=bounds(datum)
            for i in range(10):
                e.solid("StratumMeasure",e.lookup("Archaeology"),(x+(i-4.5)*w*.09,y+h*.51,z),
                        (.017,.009,d*.73),IRON if i%2 else PALE)
    return scope


def edit_motion(code, clips, exhibit):
    if code == "005":
        return grasp(exhibit, clips["robot_pick_place"])

    changes = {}
    if code == "009":
        clip = clips["farm_tractor_motion"]
        start,end=clip["start_frame"],clip["end_frame"]
        tractor=c.ls("Tractor",long=True,type="transform")[0]
        wheels=c.ls("ADV_Tractor_Wheel*",long=True,type="transform")
        for wheel in wheels:
            tire=by(wheel,"Tire_*")[0]
            _, size=bounds(tire)
            radius=max(size[:2])*.5
            c.cutKey(wheel,at="rotateZ",time=(start,end),clear=True)
            for frame in range(start,end+1,2):
                c.currentTime(frame,update=True)
                v=c.getAttr(tractor+".translate")[0]
                baseline=c.getAttr(tractor+".translate",time=start)[0]
                distance=sqrt((v[0]-baseline[0])**2+(v[2]-baseline[2])**2)
                c.setKeyframe(wheel,at="rotateZ",time=frame,value=-57.295779513*distance/radius,
                              inTangentType="linear",outTangentType="linear")
            changes[short(wheel)]={"radius_m":radius,"method":"distance / radius"}
    return changes


def grasp(e, clip):
    arm=e.lookup("RobotCell")
    left=e.lookup("ADV_ArmJaw0")
    right=e.lookup("ADV_ArmJaw1")
    start,end=clip["start_frame"],clip["end_frame"]
    acquire,release=start+39,start+67

    def jaw_target(frame):
        c.currentTime(frame,update=True)
        p,q=(c.exactWorldBoundingBox(x) for x in (left,right))
        middle=[(p[i]+p[i+3]+q[i]+q[i+3])*.25 for i in range(3)]
        middle[1]=min(p[1],q[1])+.038
        return middle

    pickup=jaw_target(acquire)
    drop=jaw_target(release)
    carrier=by(arm,"ProductCarrier_*")[0]
    c.cutKey(carrier,attribute=["translateX","translateY","translateZ"],time=(start,end),clear=True)
    e.clips[clip["id"]]["tracks"].pop(short(carrier),None)
    c.currentTime(1,update=True)
    puck=e.solid("TrainingWorkpiece",arm,pickup,(.155,.068,.092),BLUE)
    for i,(x,y,z) in enumerate((pickup,drop)):
        e.solid("TransferDock",arm,(x,y-.068,z),(.22,.060,.18),IRON)
        # The dock back supports the deck clear of the gripper approach path.
        e.solid("DockStanchion",arm,(x,y*.48,z-.066),(.068,max(y-.105,.1),.052),IRON)
    e.active=e.clips[clip["id"]]
    offsets=[]
    errors=[]
    for frame in range(start,end+1):
        if frame<acquire:
            point=pickup
        elif frame>release:
            point=drop
        else:
            point=jaw_target(frame)
        offsets.append(tuple(a-b for a,b in zip(point,pickup)))
    c.currentTime(1,update=True)
    e.track(puck,"translate",offsets)
    for frame in range(acquire,release+1):
        expected=jaw_target(frame)
        actual=c.xform(puck,q=True,ws=True,t=True)
        errors.append(sqrt(sum((a-b)**2 for a,b in zip(expected,actual))))
    c.currentTime(1,update=True)
    return {"grasp":{"acquire_frame":acquire,"release_frame":release,
                      "max_tracking_error_m":max(errors),
                      "pickup_m":pickup,"release_m":drop}}
