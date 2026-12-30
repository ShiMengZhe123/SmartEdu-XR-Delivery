"""SmartEdu SE-SCENE-001 V3 exhibition-hall production candidate.
Run only in Maya 2025 mayapy; no V1 overwrite. All dimensions in meters.
"""
from pathlib import Path
import argparse, json, math, hashlib, subprocess
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as c
import maya.mel as mel
import maya.api.OpenMaya as om

HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("--output", required=True)
p.add_argument("--converter", default="")
p.add_argument("--texture-source", required=True)
a=p.parse_args()
OUT=Path(a.output).resolve()
TEXTURE_SOURCE=Path(a.texture_source).resolve()
if OUT.exists() and any(OUT.iterdir()):
    raise SystemExit("Choose a new empty V3 output directory; refusing overwrite.")
OUT.mkdir(parents=True,exist_ok=True)
import shutil
shutil.copytree(TEXTURE_SOURCE,OUT/"textures")
CONTENT_CONFIG=OUT/"textures"/"content.json"
if not CONTENT_CONFIG.is_file():
    sibling=TEXTURE_SOURCE.parent/"content.json"
    if sibling.is_file():
        shutil.copy2(sibling,CONTENT_CONFIG)
BOARD_CONTENT=json.loads(CONTENT_CONFIG.read_text(encoding="utf-8"))["boards"] if CONTENT_CONFIG.is_file() else []
for folder in ("model-source","fbx","glb","reports"): (OUT/folder).mkdir()
c.file(new=True,force=True)
c.currentUnit(linear="m",angle="degree")
c.upAxis(axis="y")
c.setAttr("defaultResolution.width",1920)
c.setAttr("defaultResolution.height",1080)
c.setAttr("defaultResolution.deviceAspectRatio",1920/1080)
c.loadPlugin("fbxmaya",quiet=True)
ROOT=c.group(empty=True,name="SE_SCENE_001_V3_ROOT")
M={}; assets=[]; hotspots=[]; colliders=[]; cameras=[]
def group(name,parent=ROOT):
    return c.group(empty=True,name=name.replace("-","_"),parent=parent)
def mat(key,color,spec=.15,gloss=22,texture=None,emission=None,transparency=0):
    m=c.shadingNode("phong",asShader=True,name="MAT_"+key)
    c.setAttr(m+".color",*color,type="double3")
    c.setAttr(m+".specularColor",spec,spec,spec,type="double3")
    c.setAttr(m+".cosinePower",gloss)
    if emission: c.setAttr(m+".incandescence",*emission,type="double3")
    if transparency: c.setAttr(m+".transparency",*[transparency]*3,type="double3")
    if texture:
        f=c.shadingNode("file",asTexture=True,name="TEX_"+key,isColorManaged=True)
        u=c.shadingNode("place2dTexture",asUtility=True,name="UV_"+key)
        c.setAttr(f+".fileTextureName",str(OUT/"textures"/texture),type="string")
        c.connectAttr(u+".outUV",f+".uvCoord",force=True)
        c.connectAttr(u+".outUvFilterSize",f+".uvFilterSize",force=True)
        c.connectAttr(f+".outColor",m+".color",force=True)
    sg=c.sets(renderable=True,noSurfaceShader=True,empty=True,name=m+"SG")
    c.connectAttr(m+".outColor",sg+".surfaceShader",force=True)
    M[key]=sg
def assign(node,key):
    c.sets(c.listRelatives(node,shapes=True,fullPath=True),edit=True,forceElement=M[key])
def cube(name,size,pos,key,parent,bevel=0,rot=0):
    o=c.polyCube(name=name.replace("-","_"),width=size[0],height=size[1],depth=size[2],constructionHistory=False)[0]
    if bevel:
        c.polyBevel3(o+".e[*]",offset=bevel,segments=2,autoFit=True,constructionHistory=False)
    c.xform(o,translation=pos,rotation=(0,rot,0),worldSpace=True)
    assign(o,key); c.parent(o,parent)
    return o
def cyl(name,r,h,pos,key,parent):
    o=c.polyCylinder(name=name,radius=r,height=h,subdivisionsX=32,constructionHistory=False)[0]
    c.xform(o,translation=pos,worldSpace=True); assign(o,key); c.parent(o,parent)
    return o
def panel(name,w,h,pos,key,parent,rot=0):
    o=c.polyPlane(name=name.replace("-","_"),width=w,height=h,axis=(0,0,1),subdivisionsX=1,subdivisionsY=1,constructionHistory=False)[0]
    c.xform(o,translation=pos,rotation=(0,rot,0),worldSpace=True)
    assign(o,key); c.parent(o,parent); return o
def collision(name,size,pos):
    # Separate JSON descriptors avoid invisible collision geometry entering FBX/GLB.
    colliders.append({"name":"COL_"+name,"size":list(size),"position":list(pos)})
    node=c.spaceLocator(name="COL_"+name,position=pos)[0]
    c.parent(node,META); c.setAttr(node+".visibility",False)
def hotspot(id,label,pos,content):
    node=c.spaceLocator(name="HOTSPOT_"+id.replace("-","_"),position=pos)[0]
    c.parent(node,META)
    for k,v in (("hotspotId",id),("displayTitle",label)):
        c.addAttr(node,longName=k,dataType="string"); c.setAttr(node+"."+k,v,type="string")
    hotspots.append(dict(id=id,label=label,position=list(pos),content=content,target_url=""))
def remember(key,node,origin,kind):
    assets.append(dict(key=key,node=node,origin=list(origin),kind=kind))
def content_board(data,index,x,z,rotation,parent):
    key="board_%02d"%index
    unit=group("ASSET_%s"%key.upper(),parent)
    cube("BOARD_%02d_Back"%index,(.13,1.70,3.02),(x,2.22,z),"wood",unit,.018)
    cube("BOARD_%02d_TopTrim"%index,(.17,.055,3.10),(x,3.08,z),"brass",unit,.008)
    cube("BOARD_%02d_BottomTrim"%index,(.17,.055,3.10),(x,1.36,z),"brass",unit,.008)
    for side in (-1,1):
        cube("BOARD_%02d_SideTrim%s"%(index,side),(.17,1.70,.055),(x,2.22,z+side*1.52),"brass",unit,.008)
    face=panel("BOARD_%02d_Content"%index,2.84,1.42,(x+(.082 if x<0 else -.082),2.22,z),key,unit,rotation)
    try:
        c.setAttr(c.listRelatives(face,shapes=True)[0]+".doubleSided",True)
    except RuntimeError:
        pass
    cube("BOARD_%02d_WashLight"%index,(.11,.045,2.80),(x,3.16,z),"diffuser",unit,.004)
    for side in (-1,1):
        cube("BOARD_%02d_WashGlow%s"%(index,side),(.015,.018,2.68),(x+(.09 if x<0 else -.09),3.095,z+side*1.36),"light",unit,.003)
    remember(key,unit,(x,0,z),"content-board")
    hotspot(
        "board-%02d-%s"%(index,data["hotspot_id"]),
        data["title"],
        (x+(.8 if x<0 else -.8),1.95,z),
        data["body"]+"（教学示意内容，正式事实和图片来源待课程审核。）",
    )
    return unit

def artifact_case(name,x,z,rotation,artifact,parent):
    unit=group("ASSET_%s"%name.upper(),parent)
    cube(name+"_Base",(1.55,.18,.72),(x,.09,z),"black",unit,.025,rotation)
    cube(name+"_Body",(1.35,.78,.58),(x,.57,z),"stone",unit,.035,rotation)
    cube(name+"_Top",(1.45,.06,.66),(x,.99,z),"wood",unit,.018,rotation)
    for side in (-1,1):
        cube(name+"_Post"+str(side),(.035,.68,.035),(x+side*.63,1.36,z),"brass",unit,.005,rotation)
        cube(name+"_Rail"+str(side),(1.27,.035,.035),(x,1.68,z+side*.27),"brass",unit,.005,rotation)
    cube(name+"_GlassFront",(1.22,.62,.018),(x,1.34,z+.28),"glass",unit,.004,rotation)
    cube(name+"_GlassBack",(1.22,.62,.018),(x,1.34,z-.28),"glass",unit,.004,rotation)
    cube(name+"_GlassTop",(1.26,.02,.57),(x,1.68,z),"glass",unit,.004,rotation)
    if artifact=="book":
        cube(name+"_BookA",(.44,.07,.29),(x-.28,1.06,z-.03),"paper",unit,.008,rotation)
        cube(name+"_BookB",(.40,.06,.27),(x+.20,1.05,z+.02),"red",unit,.008,rotation)
        cube(name+"_BookSpine",(.045,.09,.30),(x-.50,1.06,z-.03),"brass",unit,.004,rotation)
    elif artifact=="scroll":
        cyl(name+"_ScrollL",.06,.62,(x-.30,1.12,z),"paper",unit)
        cube(name+"_ScrollSheet",(.68,.015,.30),(x,1.10,z),"paper",unit,.002,rotation)
        cyl(name+"_ScrollR",.06,.62,(x+.30,1.12,z),"paper",unit)
    elif artifact=="model":
        cube(name+"_ModelBase",(.84,.08,.49),(x,1.05,z),"black",unit,.01,rotation)
        cube(name+"_ModelHall",(.58,.30,.34),(x,1.24,z),"stone",unit,.02,rotation)
        cube(name+"_ModelRoof",(.68,.08,.42),(x,1.43,z),"red",unit,.012,rotation)
        for k in (-1,1):
            cube(name+"_ModelColumn"+str(k),(.06,.28,.06),(x+k*.22,1.24,z-.18),"brass",unit,.004,rotation)
    else:
        cyl(name+"_PotBody",.17,.34,(x,1.13,z),"red",unit)
        cyl(name+"_PotNeck",.10,.13,(x,1.36,z),"brass",unit)
        cube(name+"_PotLabel",(.23,.10,.018),(x,1.12,z+.18),"paper",unit,.004,rotation)
    cube(name+"_CaseLight",(1.10,.025,.035),(x,1.70,z),"diffuser",unit,.003,rotation)
    remember(name,unit,(x,0,z),"feature-exhibit")
    collision(name,(1.55,1.72,.72),(x,.86,z))
    return unit
# Textured neutral palette: FBX-compatible Phong, runtime PBR tuning is a separate verified step.
for k,t,s,g in [("stone","limestone",.10,16),("floor","floor",.17,30),("wood","walnut",.12,22),("red","burgundy",.08,12),("brass","brass",.45,60)]:
    mat(k,(.5,.5,.5),s,g,t+".png")
mat("black",(.045,.052,.052),.25,35)
mat("paper",(.82,.76,.62),.04,10)
mat("ink",(.15,.12,.09),.08,10)
mat("ceiling",(.83,.81,.75),.08,15)
mat("light",(.95,.84,.62),.08,10,emission=(.65,.47,.22))
mat("glass",(.77,.84,.83),.5,80,transparency=.84)
for key in ("entry","history","achievement","special","digital"):
    mat("sign_"+key,(1,1,1),.03,10,"sign_"+key+".png")
for index in range(1,25):
    mat("board_%02d"%index,(1,1,1),.03,10,"board_%02d.png"%index)
mat("hero_title",(1,1,1),.03,10,"hero_title.png")
mat("interactive_screen",(1,1,1),.03,12,"interactive_screen.png")
ARCH=group("GRP_ARCHITECTURE"); EX=group("GRP_EXHIBITION"); META=group("GRP_METADATA")
LIGHT=group("GRP_LIGHTS"); CAM=group("GRP_CAMERAS")
ambient_shape=c.ambientLight(name="LGT_Ambient",intensity=1.15)
ambient_node=c.listRelatives(ambient_shape,parent=True)[0]
c.setAttr(ambient_shape+".color",.72,.75,.78,type="double3")
c.parent(ambient_node,LIGHT)
# Architecture: exterior X ±12, Z ±18; floor y=0, ceiling y=5.4.
floor=group("GRP_FLOOR",ARCH)
for i in range(12):
    for j in range(18):
        cube("ARCH_Tile_%02d_%02d"%(i,j),(1.986,.13,1.986),(-11+i*2,-.065,-17+j*2),"floor",floor)
remember("floor",floor,(0,0,0),"architecture")
walls=group("GRP_WALLS",ARCH)
def wall(name,x,z,w,d,h=5.4):
    cube("ARCH_"+name,(w,h,d),(x,h/2,z),"stone",walls)
    collision(name,(w,h,d),(x,h/2,z))
    # Skirting and narrow reveal on both faces, no artificial columns.
    if w>d:
        for side in (-1,1):
            cube("TRIM_"+name+str(side),(w,.14,.035),(x,.07,z+side*(d/2+.016)),"wood",walls)
    else:
        for side in (-1,1):
            cube("TRIM_"+name+str(side),(.035,.14,d),(x+side*(w/2+.016),.07,z),"wood",walls)
wall("West",-11.875,0,.25,36); wall("East",11.875,0,.25,36)
wall("North",0,-17.875,24,.25)
wall("SouthL",-7,17.875,10,.25); wall("SouthR",7,17.875,10,.25)
cube("ARCH_EntranceLintel",(4,1.8,.25),(0,4.5,17.875),"stone",walls)
# Four rooms separated by central circulation spine, with 3m door openings.
for x,side in [(-2,"W"),(2,"E")]:
    for i,(lo,hi) in enumerate([(-18,-14),(-11,-7),(-3,2),(5,10)]):
        wall("Spine"+side+str(i),x,(lo+hi)/2,.22,hi-lo)
    for j,z in enumerate([-12.5,-5.0,3.5]):
        cube("ARCH_PortalHead"+side+str(j),(.22,1.6,3),(x,4.6,z),"wood",walls)
        for k in (-1,1):
            cube("ARCH_PortalJamb"+side+str(j)+str(k),(.30,3.8,.12),(x,1.9,z+k*1.5),"wood",walls)
# Separate galleries west and east at z=-4.
wall("GalleryW",-7,-4,9.75,.22); wall("GalleryE",7,-4,9.75,.22)
remember("walls",walls,(0,0,0),"architecture")
roof=group("GRP_CEILING",ARCH)
# Separate detachable roof: default preview may hide it for top structure.
cube("ARCH_Ceiling",(24,.18,36),(0,5.49,0),"ceiling",roof)
# V2.1: light-colored suspended ceiling fields, perimeter shadow gaps and recessed luminaires.
mat("ceiling_diffuse",(.84,.80,.72),.025,12,emission=(.25,.20,.13))
mat("diffuser",(.98,.90,.75),.03,12,emission=(1.05,.76,.40))
for xi,x in enumerate((-7,0,7)):
    width=8.8 if x else 3.5
    for zi,z in enumerate((-14,-7,0,7,14)):
        prefix="V21_Coffer_%d_%d"%(xi,zi)
        cube(prefix+"_Panel",(width,.10,6.55),(x,5.05,z),"ceiling_diffuse",roof,.018)
        for side in (-1,1):
            cube(prefix+"_Reveal"+str(side),(.085,.07,6.36),(x+side*(width/2-.17),4.98,z),"wood",roof)
            cube(prefix+"_Diffuser"+str(side),(.105,.025,6.12),(x+side*(width/2-.34),4.935,z),"diffuser",roof,.005)
        # Flush downlight housings; modeled separately, no exposed floating lamp.
        for dz in (-2.2,2.2):
            cyl(prefix+"_Trim_"+str(dz).replace("-","N").replace(".","_"),.135,.045,(x,4.975,z+dz),"black",roof)
            cyl(prefix+"_Lens_"+str(dz).replace("-","N").replace(".","_"),.105,.018,(x,4.945,z+dz),"diffuser",roof)
remember("ceiling",roof,(0,0,0),"architecture")
# Entrance feature: anchored open book, layered curved page meshes, no floating rings.
foyer=group("GRP_FOYER",EX)
cube("FOYER_FeatureWall",(4.35,4.7,.28),(0,2.35,11.8),"red",foyer,.025)
cube("FOYER_BrassReveal",(4.47,.045,.34),(0,4.72,11.8),"brass",foyer)
panel("FOYER_Title",3.45,2.15,(0,3.16,11.96),"hero_title",foyer)
for side in (-1,1):
    cube("V21_FoyerWing"+str(side),(.28,4.35,.13),(side*2.02,2.175,12.01),"wood",foyer,.02)
    for k in range(5):
        cube("V21_FoyerFlute%d_%d"%(side,k),(.025,4.0,.028),(side*2.02+(k-2)*.057,2.2,12.087),"brass",foyer,.004)
    cube("V21_FoyerLight"+str(side),(.035,4.0,.025),(side*1.80,2.2,12.085),"diffuser",foyer)
cube("V21_FoyerBase",(4.35,.16,.38),(0,.08,11.84),"wood",foyer,.012)
remember("foyer-feature",foyer,(0,0,0),"zone")
book=group("ASSET_OPEN_BOOK",foyer)
cube("BOOK_Plinth",(3.4,.68,1.55),(0,.34,13.5),"stone",book,.055)
cube("BOOK_PlinthReveal",(3.45,.035,1.60),(0,.68,13.5),"brass",book,.01)
# Deformed subdivided closed meshes retain UVs; paired leaves rise at the gutter and outer edge.
def leaf(name,side,yoff,key):
    thickness=.022 if key=="wood" else .012
    o=c.polyCube(name=name,width=1.42,height=thickness,depth=1.06,subdivisionsX=24,subdivisionsZ=4,constructionHistory=False)[0]
    for v in c.ls(o+".vtx[*]",flatten=True):
        x,y,z=c.xform(v,query=True,translation=True,objectSpace=True)
        t=(x+.71)/1.42
        distance=t if side>0 else 1-t
        lift=.095*(1-distance)**3 + .025*distance**4 + .012*(z/.53)
        c.xform(v,translation=(x,y+lift,z),objectSpace=True)
    c.xform(o,translation=(side*.715,.713+yoff,13.5),worldSpace=True)
    assign(o,key); c.parent(o,book)
    return o
for side in (-1,1):
    pages=[leaf("BOOK_%s_Page_%02d"%("L" if side<0 else "R",i),side,i*.026,"paper" if i else "wood") for i in range(7)]
    bounds=c.exactWorldBoundingBox([pages[0]])
    shift=.6975-bounds[1]
    for page in pages:
        c.xform(page,translation=(0,shift,0),relative=True,worldSpace=True)
# Broad book cradle carries the covers rather than leaving them floating.
cube("V21_BookCradle",(2.92,.045,1.09),(0,.675,13.5),"wood",book,.008)
# Gold spine and title plaque mounted onto plinth face.
cube("BOOK_Spine",(.055,.14,1.06),(0,.87,13.5),"brass",book,.012)
cube("BOOK_Label",(1.75,.22,.035),(0,.38,14.285),"wood",book,.012)
remember("open-book",book,(0,0,13.5),"asset")
collision("FoyerFeature",(4.35,4.7,.28),(0,2.35,11.8))
collision("OpenBook",(3.4,1.15,1.55),(0,.575,13.5))
hotspot("foyer-intro","序厅 · 导览",(0,1.45,14.65),"了解展馆布局，选择历史、成就、专题或数字互动展区。")
# Reusable detailed furniture; body + reveals + glass + document volumes, anchored on floor.
def cabinet(key,x,z,rot,parent):
    g=group("ASSET_"+key,parent)
    cube(key+"_ToeKick",(1.7,.09,.73),(0,.045,0),"black",g)
    cube(key+"_Body",(1.80,.82,.81),(0,.50,0),"wood",g,.018)
    cube(key+"_Top",(1.86,.06,.86),(0,.94,0),"brass",g,.009)
    cube(key+"_Deck",(1.72,.035,.74),(0,.977,0),"paper",g)
    for side in (-1,1):
        cube(key+"_FrameRail"+str(side),(1.77,.035,.028),(0,1.455,side*.405),"brass",g,.004)
        cube(key+"_EndRail"+str(side),(.028,.035,.785),(side*.87,1.455,0),"brass",g,.004)
        cube(key+"_BaseReveal"+str(side),(1.74,.018,.015),(0,.18,side*.409),"brass",g)
    cube(key+"_ServiceSeam",(.012,.58,.013),(0,.54,.411),"black",g)
    cube(key+"_Shelf",(1.64,.025,.67),(0,1.22,0),"brass",g,.004)
    for sx in (-1,1):
        for sz in (-1,1):
            cube(key+"_Post"+str(sx)+str(sz),(.026,.52,.026),(sx*.87,1.205,sz*.397),"brass",g)
    for sx in (-1,1):
        cube(key+"_GlassSide"+str(sx),(.012,.50,.79),(sx*.87,1.205,0),"glass",g)
    for sz in (-1,1):
        cube(key+"_GlassFace"+str(sz),(1.73,.50,.012),(0,1.205,sz*.397),"glass",g)
    cube(key+"_GlassTop",(1.76,.012,.81),(0,1.465,0),"glass",g)
    for i in range(4):
        xx=-.58+i*.38
        cube(key+"_Doc"+str(i),(.30,.028,.47),(xx,.998,0),"paper",g,.004)
        for j in range(5):
            cube(key+"_Print"+str(i)+"_"+str(j),(.20,.001,.006),(xx,1.014,-.14+j*.065),"ink",g)
    variant=sum(ord(ch) for ch in key)%3
    if variant==0:
        for i in range(3):
            cube(key+"_Book"+str(i),(.30,.055,.24),(-.48+i*.28,1.255,.02),"red" if i==1 else "paper",g,.004)
        cyl(key+"_Seal",.12,.035,(.53,1.272,.05),"brass",g)
    elif variant==1:
        cyl(key+"_Vessel",.15,.29,(.48,1.305,0),"red",g)
        cyl(key+"_VesselNeck",.09,.10,(.48,1.495,0),"brass",g)
        cube(key+"_OpenBook",(.48,.018,.32),(-.38,1.265,0),"paper",g,.003)
    else:
        cube(key+"_ModelBase",(.62,.045,.44),(0,1.272,0),"black",g,.006)
        cube(key+"_ModelHall",(.46,.18,.30),(0,1.384,0),"stone",g,.012)
        cube(key+"_ModelRoof",(.52,.045,.35),(0,1.496,0),"red",g,.008)
    for side in (-1,1):
        cube(key+"_CaseLight"+str(side),(.018,.013,.66),(side*.67,1.448,0),"light",g,.002)
    c.xform(g,translation=(x,0,z),rotation=(0,rot,0),worldSpace=True)
    remember(key,g,(x,0,z),"asset")
    collision(key,(.86,1.48,1.86) if rot else (1.86,1.48,.86),(x,.74,z))
def bench(key,x,z,parent):
    g=group("ASSET_"+key,parent)
    for s in (-1,1):
        cube(key+"_Leg"+str(s),(.12,.37,.48),(s*.7,.185,0),"black",g,.012)
    cube(key+"_Seat",(1.85,.12,.58),(0,.43,0),"wood",g,.035)
    cube(key+"_Pad",(1.75,.055,.51),(0,.516,0),"red",g,.025)
    c.xform(g,translation=(x,0,z),worldSpace=True)
    remember(key,g,(x,0,z),"asset"); collision(key,(1.85,.55,.58),(x,.275,z))
def exhibit(zone,key,x,z,rot,parent):
    g=group("ASSET_"+key,parent)
    cube(key+"_Backing",(3.0,2.82,.10),(0,1.72,0),"wood",g,.015)
    cube(key+"_Inner",(2.88,2.68,.035),(0,1.72,.061),"stone",g)
    panel(key+"_Header",2.72,1.36,(0,2.22,.085),"sign_"+zone,g)
    for i in range(3):
        cube(key+"_Card"+str(i),(.81,.65,.035),(-.9+i*.9,.93,.09),"paper",g,.005)
        for j in range(4):
            cube(key+"_Rule"+str(i)+"_"+str(j),(.60,.014,.004),(-.9+i*.9,1.12-j*.11,.111),"ink",g)
    cube(key+"_WashLight",(2.8,.055,.11),(0,3.18,.12),"diffuser",g)
    if zone=="history":
        cube(key+"_Timeline",(2.62,.025,.025),(0,1.46,.10),"brass",g)
        for j in range(5):
            cyl(key+"_TimelinePin"+str(j),.035,.036,(-1.1+j*.55,1.46,.13),"brass",g)
    elif zone=="achievement":
        for j in range(4):
            h=.15+j*.08
            cube(key+"_DiagramBar"+str(j),(.12,h,.028),(-.96+j*.23,.55+h/2,.13),"brass",g,.005)
    elif zone=="special":
        for j in range(4):
            cube(key+"_ReadingTab"+str(j),(.11,.45,.028),(-1.15+j*.31,1.06,.13),"wood",g,.005)
    else:
        cube(key+"_DisplayBezel",(1.02,.68,.045),(.80,.94,.14),"black",g,.015)
        panel(key+"_Display",.94,.58,(.80,.94,.164),"sign_digital",g)
    c.xform(g,translation=(x,0,z),rotation=(0,rot,0),worldSpace=True)
    remember(key,g,(x,0,z),"asset")
# Gallery zones keep the central route clear; display cases sit just inside
# the continuous graphic walls so sight lines remain readable from the portals.
for zone,x,zc,rot,label in [
    ("history",-8.75,3,90,"历史发展"),
    ("achievement",-8.75,-11,90,"建设成就"),
    ("special",8.75,3,-90,"专题教育"),
    ("digital",8.75,-11,-90,"数字互动")]:
    g=group("GRP_ZONE_"+zone.upper(),EX)
    xx=x
    for i,dz in enumerate((-3.0,0,3.0)):
        cabinet(zone+"-cabinet-"+str(i+1),xx,zc+dz,rot,g)
    bench(zone+"-bench",(-5.3 if x<0 else 5.3),zc-4.4,g)
    hotspot(zone+"-overview",label,(xx,1.5,zc),"展区导览。正式史料、图片与教学题目须由教师核对后配置。")
    hotspot(zone+"-document",label+" · 文献研读",(xx+(1 if x<0 else -1),1.3,zc-2.7),"原创示意文献模型，非真实历史文物。请关联已审核教学资源。")
    remember("zone-"+zone,g,(0,0,0),"zone")
# Interactive console, with real display and control plinth; screen is not a working UI yet.
digital=group("ASSET_DIGITAL_CONSOLE",EX)
cube("DIG_Base",(2.2,.13,.95),(5.5,.065,-15.5),"black",digital,.025)
cube("DIG_Body",(1.9,.86,.78),(5.5,.56,-15.5),"wood",digital,.05)
cube("DIG_ScreenHousing",(2.05,.12,.98),(5.5,1.04,-15.5),"black",digital,.025)
cube("DIG_ScreenGlass",(1.86,.014,.77),(5.5,1.107,-15.5),"glass",digital,.004)
# Horizontal original screen texture faces up.
o=c.polyPlane(name="DIG_ScreenContent",width=1.82,height=.72,axis=(0,1,0),constructionHistory=False)[0]
c.xform(o,translation=(5.5,1.103,-15.5),worldSpace=True); assign(o,"interactive_screen"); c.parent(o,digital)
# The digital zone also has a full-height learning wall so the screen is a
# visible part of the exhibition composition rather than a tabletop prop.
cube("DIG_WallBacking",(4.55,2.55,.16),(5.5,2.34,-17.53),"black",digital,.035)
cube("DIG_WallTrimTop",(4.70,.055,.20),(5.5,3.63,-17.51),"brass",digital,.008)
cube("DIG_WallTrimBottom",(4.70,.055,.20),(5.5,1.05,-17.51),"brass",digital,.008)
panel("DIG_WallScreen",4.28,2.26,(5.5,2.34,-17.43),"interactive_screen",digital)
for side in (-1,1):
    cube("DIG_WallTrimSide%s"%side,(.055,2.62,.20),(5.5+side*2.30,2.34,-17.51),"brass",digital,.008)
remember("digital-console",digital,(5.5,0,-15.5),"asset")
collision("DigitalConsole",(2.2,1.12,.98),(5.5,.56,-15.5))
hotspot("digital-task","互动任务",(5.5,1.5,-14.4),"教学任务入口占位，须绑定真实课程任务后方可发布。")
# V3 exhibition system: complete framed text boards, real display cases,
# layered wall paneling, corridor ceiling slats and floor guidance.
DETAIL=group("GRP_V3_EXHIBITION_DETAIL",EX)
ARCH_DETAIL=group("GRP_V3_ARCH_DETAIL",ARCH)
board_z=[-16.1,-13.1,-10.1,-7.1,-4.1,-1.1,1.9,4.9,7.9,10.9,13.9,16.4]
board_index=1
for side in (-1,1):
    x=side*11.54
    rotation=90 if side<0 else -90
    for z in board_z:
        if board_index<=len(BOARD_CONTENT):
            content_board(BOARD_CONTENT[board_index-1],board_index,x,z,rotation,DETAIL)
            board_index+=1
# Reusable cases contain distinct model types rather than generic cylinders.
for name,label,hotspot_id,x,z,artifact in [
    ("V3_BookCase","文献档案","exhibit-documents",-6.0,-15.2,"book"),
    ("V3_ScrollCase","历史卷轴","exhibit-scroll",6.0,-15.2,"scroll"),
    ("V3_ModelCase","纪念建筑模型","exhibit-model",-6.0,10.4,"model"),
    ("V3_PotteryCase","主题器皿","exhibit-pottery",6.0,10.4,"pottery"),
]:
    artifact_case(name,x,z,0,artifact,DETAIL)
    hotspot(hotspot_id,label,(x,1.45,z+1.2),"观察展品结构，并结合展板内容完成学习记录。")
# Feature walls on the outer perimeter use layered wood and brass reveals.
for side in (-1,1):
    x=side*11.70
    for z in (-15,-9,-3,6,12,16):
        rot=90 if side<0 else -90
        cube("V3_WallWood_%s_%s"%(side,z),(.10,2.25,4.4),(x,1.20,z),"wood",ARCH_DETAIL,.025,rot)
        cube("V3_WallReveal_%s_%s"%(side,z),(.14,.045,4.25),(x,2.35,z),"brass",ARCH_DETAIL,.006,rot)
        cube("V3_WallInset_%s_%s"%(side,z),(.12,1.20,3.90),(x,1.04,z),"red" if z in (6,12) else "stone",ARCH_DETAIL,.014,rot)
    cube("V3_Skirting_%s"%side,(.18,.16,34.0),(x,.08,0),"wood",ARCH_DETAIL,.018)
# A shadow reveal and dark stone threshold make the entrance read as a real
# architectural portal rather than an opening left in a generic box.
cube("V3_EntryThreshold",(4.2,.055,.54),(0,.032,17.55),"black",ARCH_DETAIL,.012)
for side in (-1,1):
    cube("V3_EntryJamb_%s"%side,(.30,4.42,.30),(side*2.16,2.21,17.76),"stone",ARCH_DETAIL,.025)
    cube("V3_EntryReveal_%s"%side,(.035,4.20,.045),(side*1.995,2.18,17.60),"brass",ARCH_DETAIL,.008)
cube("V3_EntryHeadReveal",(4.15,.045,.045),(0,4.39,17.60),"brass",ARCH_DETAIL,.008)
for i,x in enumerate((-1.45,0,1.45)):
    cube("V3_EntryRoute_%02d"%i,(.055,.012,31.0),(x,.014,0),"brass",ARCH_DETAIL,.004)
# Slatted ceiling over the central circulation, with recessed warm strips.
for index,z in enumerate([-17+i*1.15 for i in range(30)]):
    cube("V3_CeilingSlat_%02d"%index,(3.15,.09,.12),(0,4.91,z),"black",ARCH_DETAIL,.012)
for side in (-1,1):
    cube("V3_CorridorLight_%s"%side,(.045,.035,32.0),(side*1.52,4.88,0),"diffuser",ARCH_DETAIL,.004)
cube("V3_CorridorGuide",(.08,.012,31.0),(0,.014,0),"light",ARCH_DETAIL,.004)
# Warm practical lighting: actual Maya lights plus emissive fixtures.
def aim(node,target):
    position=om.MVector(c.xform(node,query=True,worldSpace=True,translation=True))
    forward=om.MVector(target)-position
    forward.normalize()
    right=forward ^ om.MVector(0,1,0)
    if right.length()<1e-6:
        right=om.MVector(1,0,0)
    right.normalize()
    corrected_up=right ^ forward
    corrected_up.normalize()
    # Maya matrices use row-vector local-to-world multiplication.
    matrix=om.MMatrix([
        [right.x,right.y,right.z,0],
        [corrected_up.x,corrected_up.y,corrected_up.z,0],
        [-forward.x,-forward.y,-forward.z,0],
        [0,0,0,1],
    ])
    rotation=om.MTransformationMatrix(matrix).rotation(asQuaternion=False)
    c.xform(node,worldSpace=True,rotation=tuple(math.degrees(v) for v in rotation))
for i,(x,z) in enumerate([(0,15),(-7,14),(7,14),(-7,5),(7,5),(-7,-2),(7,-2),(-7,-10),(7,-10),(-7,-16),(7,-16),(0,0),(0,-12)]):
    shape=c.spotLight(name="LGT_Warm_%02d"%i,intensity=2.1,coneAngle=105)
    node=c.listRelatives(shape,parent=True)[0]
    c.xform(node,translation=(x,5.05,z),worldSpace=True)
    c.setAttr(shape+".color",1,.86,.69,type="double3")
    c.setAttr(shape+".penumbraAngle",10)
    aim(node,(x,0,z+.4)); c.parent(node,LIGHT)
# Soft ceiling bounce and vertical exhibition washes; runtime GLB still exports geometry only.
for i,(x,z) in enumerate([(-7,3),(7,3),(-7,-11),(7,-11),(0,15)]):
    shape=c.spotLight(name="LGT_V21_Bounce_%02d"%i,intensity=.8,coneAngle=120)
    node=c.listRelatives(shape,parent=True)[0]
    c.xform(node,translation=(x,3.7,z),worldSpace=True)
    c.setAttr(shape+".color",1,.92,.81,type="double3")
    c.setAttr(shape+".penumbraAngle",8)
    aim(node,(x,5.05,z+.5)); c.parent(node,LIGHT)
# Focused wall washes reveal every framed teaching board and the continuous
# display-case bank without flattening the whole room with a uniform fill.
for side in (-1,1):
    for i,z in enumerate((-15,-10,-5,0,5,10,15)):
        shape=c.spotLight(name="LGT_BoardWash_%s_%02d"%(side,i),intensity=1.45,coneAngle=58)
        node=c.listRelatives(shape,parent=True)[0]
        c.xform(node,translation=(side*8.9,4.35,z),worldSpace=True)
        c.setAttr(shape+".color",1,.89,.74,type="double3")
        c.setAttr(shape+".penumbraAngle",18)
        aim(node,(side*11.45,2.2,z))
        c.parent(node,LIGHT)
# Corridor wall washers keep the inner faces from reading as black voids and
# provide a warm transition from the foyer into the four teaching galleries.
for side in (-1,1):
    for i,z in enumerate((-15,-10,-5,0,5,8)):
        shape=c.spotLight(name="LGT_CorridorWash_%s_%02d"%(side,i),intensity=1.05,coneAngle=52)
        node=c.listRelatives(shape,parent=True)[0]
        c.xform(node,translation=(side*.72,4.15,z),worldSpace=True)
        c.setAttr(shape+".color",1,.90,.77,type="double3")
        c.setAttr(shape+".penumbraAngle",20)
        aim(node,(side*1.86,2.05,z-1.3))
        c.parent(node,LIGHT)
for name,pos,target,focal in [
    ("CAM_Entrance",(-4.8,2.10,16.0),(-0.5,1.72,11.0),22),
    ("CAM_InteriorWide",(7.0,2.05,12.3),(8.9,1.70,-1.0),20),
    ("CAM_KeyExhibit",(-6.1,1.90,6.4),(-11.35,1.70,1.4),21),
    ("CAM_FeatureExhibit",(6.8,2.10,16.5),(0,1.45,13.1),28),
    ("CAM_TopStructure",(42,43,48),(0,0.6,0),40),
    ("CAM_Digital",(6.9,1.90,-11.8),(5.5,1.70,-16.5),24)]:
    node,shape=c.camera(name=name,focalLength=focal)
    node=c.rename(node,name)
    shape=c.listRelatives(node,shapes=True,type="camera")[0]
    if shape!=name+"Shape":
        shape=c.rename(shape,name+"Shape")
    c.xform(node,translation=pos,worldSpace=True); aim(node,target)
    c.setAttr(shape+".nearClipPlane",.03); c.setAttr(shape+".farClipPlane",180)
    c.parent(node,CAM); cameras.append(dict(name=node,position=pos,target=target,focal_length=focal))
# Save clean Maya master. Source retains cameras, lights and metadata; runtime geometry excludes them.
c.select(clear=True)
scene=OUT/"model-source"/"SE-SCENE-001-V3.ma"
c.file(rename=str(scene)); c.file(save=True,type="mayaAscii")
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def export(key,nodes,origin=(0,0,0)):
    # Geometry-only duplicates, moved to local floor-level pivot for reusable assets.
    temp=group("EXPORT_TEMP")
    for n in nodes:
        dup=c.duplicate(n,returnRootsOnly=True)[0]
        dup=c.parent(dup,temp)[0]
        c.rename(dup,n.split("|")[-1])
    c.xform(temp,translation=tuple(-v for v in origin),worldSpace=True)
    c.select(temp,replace=True)
    dest=OUT/"fbx"/("SE-SCENE-001-V3-"+key+".fbx")
    mel.eval("FBXResetExport;")
    mel.eval("FBXExportSmoothingGroups -v true;")
    mel.eval("FBXExportEmbeddedTextures -v true;")
    mel.eval("FBXExportCameras -v false;")
    mel.eval("FBXExportLights -v false;")
    mel.eval("FBXExportInputConnections -v false;")
    mel.eval('FBXExport -f "%s" -s;'%dest.as_posix())
    c.delete(temp)
    if not dest.exists() or dest.stat().st_size<100: raise RuntimeError("Missing export "+key)
    rec=dict(key=key,fbx=str(dest.relative_to(OUT)),bytes=dest.stat().st_size,sha256=digest(dest),origin=list(origin))
    if a.converter:
        glb=OUT/"glb"/dest.stem
        subprocess.run([a.converter,"--binary","--pbr-metallic-roughness","--compute-normals","missing","--input",str(dest),"--output",str(glb)],check=True)
        glb=glb.with_suffix(".glb")
        if glb.read_bytes()[:4]!=b"glTF": raise RuntimeError("Invalid GLB "+key)
        rec.update(glb=str(glb.relative_to(OUT)),glb_sha256=digest(glb))
    return rec
exports=[export("Full",[ARCH,EX]),export("Architecture",[ARCH]),export("Exhibition",[EX])]
for item in assets:
    exports.append(export(item["key"],[item["node"]],item["origin"]))
def dump(name,obj):
    (OUT/"reports"/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
dump("asset-manifest.json",dict(scene_id="SE-SCENE-001",version="V3",status="art-production-candidate",units="m",up_axis="Y",source=str(scene.relative_to(OUT)),source_sha256=digest(scene),exports=exports,hotspots=hotspots,cameras=cameras,collision_proxies=colliders,mesh_count=len(c.ls(type="mesh")),license_note="Original procedural meshes and board layouts; Chinese font rasterization and final source review required before commercial release."))
# External binding template deliberately contains no guessed DB IDs.
dump("scene-binding-template.json",dict(schema=1,asset_key="Full",transform=dict(position=[0,0,0],rotation=[0,0,0],scale=[1,1,1]),material_color="#ffffff",hotspots=hotspots,environment=dict(camera=dict(position=[-4.8,2.10,16.0],target=[-0.5,1.72,11.0])),note="Resolve asset_key to authorized SceneAsset.pk before calling validate_scene_definition."))
print("V3 candidate generated:",OUT)
maya.standalone.uninitialize()
