"""SmartEdu SE-SCENE-001 V2 independent production candidate.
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
    raise SystemExit("Choose a new empty V2 output directory; refusing overwrite.")
OUT.mkdir(parents=True,exist_ok=True)
import shutil
shutil.copytree(TEXTURE_SOURCE,OUT/"textures")
for folder in ("model-source","fbx","glb","reports"): (OUT/folder).mkdir()
c.file(new=True,force=True)
c.currentUnit(linear="m",angle="degree")
c.upAxis(axis="y")
c.setAttr("defaultResolution.width",1920)
c.setAttr("defaultResolution.height",1080)
c.setAttr("defaultResolution.deviceAspectRatio",1920/1080)
c.loadPlugin("fbxmaya",quiet=True)
ROOT=c.group(empty=True,name="SE_SCENE_001_V2_ROOT")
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
ARCH=group("GRP_ARCHITECTURE"); EX=group("GRP_EXHIBITION"); META=group("GRP_METADATA")
LIGHT=group("GRP_LIGHTS"); CAM=group("GRP_CAMERAS")
ambient_shape=c.ambientLight(name="LGT_Ambient",intensity=.52)
ambient_node=c.listRelatives(ambient_shape,parent=True)[0]
c.setAttr(ambient_shape+".color",.58,.62,.66,type="double3")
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
    for i,(lo,hi) in enumerate([(-18,-14),(-11,2),(5,10)]):
        wall("Spine"+side+str(i),x,(lo+hi)/2,.22,hi-lo)
    for j,z in enumerate([-12.5,3.5]):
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
mat("ceiling_diffuse",(.76,.72,.64),.025,12,emission=(.09,.075,.05))
mat("diffuser",(.92,.86,.74),.03,12,emission=(.36,.29,.18))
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
cube("FOYER_FeatureWall",(5.8,4.7,.28),(0,2.35,11.8),"red",foyer,.025)
cube("FOYER_BrassReveal",(5.92,.045,.34),(0,4.72,11.8),"brass",foyer)
panel("FOYER_Title",4.8,2.4,(0,3.16,11.96),"sign_entry",foyer)
for side in (-1,1):
    cube("V21_FoyerWing"+str(side),(.39,4.35,.13),(side*2.67,2.175,12.01),"wood",foyer,.02)
    for k in range(5):
        cube("V21_FoyerFlute%d_%d"%(side,k),(.025,4.0,.028),(side*2.67+(k-2)*.065,2.2,12.087),"brass",foyer,.004)
    cube("V21_FoyerLight"+str(side),(.035,4.0,.025),(side*2.42,2.2,12.085),"diffuser",foyer)
cube("V21_FoyerBase",(5.8,.16,.38),(0,.08,11.84),"wood",foyer,.012)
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
collision("FoyerFeature",(5.8,4.7,.28),(0,2.35,11.8))
collision("OpenBook",(3.4,1.15,1.55),(0,.575,13.5))
hotspot("foyer-intro","序厅 · 导览",(0,1.45,14.65),"了解展馆布局，选择历史、成就、专题或数字互动展区。")
# Reusable detailed furniture; body + reveals + glass + document volumes, anchored on floor.
def cabinet(key,x,z,rot,parent):
    g=group("ASSET_"+key,parent)
    cube(key+"_ToeKick",(1.7,.09,.69),(0,.045,0),"black",g)
    cube(key+"_Body",(1.8,.78,.79),(0,.48,0),"wood",g,.018)
    cube(key+"_Top",(1.85,.055,.83),(0,.895,0),"brass",g,.009)
    cube(key+"_Deck",(1.72,.035,.72),(0,.93,0),"paper",g)
    for side in (-1,1):
        cube(key+"_FrameRail"+str(side),(1.77,.035,.028),(0,1.387,side*.375),"brass",g,.004)
        cube(key+"_EndRail"+str(side),(.028,.035,.73),(side*.87,1.387,0),"brass",g,.004)
        cube(key+"_BaseReveal"+str(side),(1.74,.018,.015),(0,.18,side*.397),"brass",g)
    cube(key+"_ServiceSeam",(.012,.57,.013),(0,.52,.397),"black",g)
    for sx in (-1,1):
        for sz in (-1,1):
            cube(key+"_Post"+str(sx)+str(sz),(.026,.48,.026),(sx*.87,1.165,sz*.375),"brass",g)
    for sx in (-1,1):
        cube(key+"_GlassSide"+str(sx),(.012,.46,.74),(sx*.87,1.17,0),"glass",g)
    for sz in (-1,1):
        cube(key+"_GlassFace"+str(sz),(1.73,.46,.012),(0,1.17,sz*.375),"glass",g)
    cube(key+"_GlassTop",(1.76,.012,.76),(0,1.405,0),"glass",g)
    for i in range(3):
        xx=-.52+i*.46
        cube(key+"_Doc"+str(i),(.34,.028,.48),(xx,.966,0),"paper",g,.004)
        for j in range(4):
            cube(key+"_Print"+str(i)+"_"+str(j),(.23,.001,.008),(xx,.981,-.12+j*.065),"ink",g)
    c.xform(g,translation=(x,0,z),rotation=(0,rot,0),worldSpace=True)
    remember(key,g,(x,0,z),"asset")
    collision(key,(.8,1.42,1.8) if rot else (1.8,1.42,.8),(x,.71,z))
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
# Gallery zones with 3m door clearance and furniture away from spine.
for zone,x,zc,rot,label in [
    ("history",-11.70,3,90,"历史发展"),
    ("achievement",-11.70,-11,90,"建设成就"),
    ("special",11.70,3,-90,"专题教育"),
    ("digital",11.70,-11,-90,"数字互动")]:
    g=group("GRP_ZONE_"+zone.upper(),EX)
    for i,dz in enumerate((-4.1,0,4.1)):
        exhibit(zone,zone+"-panel-"+str(i+1),x,zc+dz,rot,g)
    xx=-8.2 if x<0 else 8.2
    cabinet(zone+"-cabinet-1",xx,zc-2.7,90,g)
    cabinet(zone+"-cabinet-2",xx,zc+2.7,90,g)
    bench(zone+"-bench",(-5.3 if x<0 else 5.3),zc-4.4,g)
    hotspot(zone+"-overview",label,(xx,1.5,zc),"展区导览。正式史料、图片与教学题目须由教师核对后配置。")
    hotspot(zone+"-document",label+" · 文献研读",(xx+(1 if x<0 else -1),1.3,zc-2.7),"原创示意文献模型，非真实历史文物。请关联已审核教学资源。")
    remember("zone-"+zone,g,(0,0,0),"zone")
# Interactive console, with real display and control plinth; screen is not a working UI yet.
digital=group("ASSET_DIGITAL_CONSOLE",EX)
cube("DIG_Base",(2.2,.13,.95),(7,.065,-11),"black",digital,.025)
cube("DIG_Body",(1.9,.86,.78),(7,.56,-11),"wood",digital,.05)
cube("DIG_ScreenHousing",(2.05,.12,.98),(7,1.04,-11),"black",digital,.025)
cube("DIG_ScreenGlass",(1.86,.014,.77),(7,1.107,-11),"glass",digital,.004)
# Horizontal original screen texture faces up.
o=c.polyPlane(name="DIG_ScreenContent",width=1.82,height=.72,axis=(0,1,0),constructionHistory=False)[0]
c.xform(o,translation=(7,1.103,-11),worldSpace=True); assign(o,"sign_digital"); c.parent(o,digital)
remember("digital-console",digital,(7,0,-11),"asset")
collision("DigitalConsole",(2.2,1.12,.98),(7,.56,-11))
hotspot("digital-task","互动任务",(7,1.5,-9.9),"教学任务入口占位，须绑定真实课程任务后方可发布。")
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
    shape=c.spotLight(name="LGT_Warm_%02d"%i,intensity=.95,coneAngle=105,dropOff=0)
    node=c.listRelatives(shape,parent=True)[0]
    c.xform(node,translation=(x,5.05,z),worldSpace=True)
    c.setAttr(shape+".color",1,.86,.69,type="double3")
    c.setAttr(shape+".penumbraAngle",10)
    aim(node,(x,0,z+.4)); c.parent(node,LIGHT)
# Soft ceiling bounce and vertical exhibition washes; runtime GLB still exports geometry only.
for i,(x,z) in enumerate([(-7,3),(7,3),(-7,-11),(7,-11),(0,15)]):
    shape=c.spotLight(name="LGT_V21_Bounce_%02d"%i,intensity=.35,coneAngle=120,dropOff=0)
    node=c.listRelatives(shape,parent=True)[0]
    c.xform(node,translation=(x,3.7,z),worldSpace=True)
    c.setAttr(shape+".color",1,.92,.81,type="double3")
    c.setAttr(shape+".penumbraAngle",8)
    aim(node,(x,5.05,z+.5)); c.parent(node,LIGHT)
for name,pos,target,focal in [
    ("CAM_Entrance",(0,1.72,17.45),(0,2.35,12.2),19),
    ("CAM_InteriorWide",(-6.0,1.85,16.1),(0,2.3,12.0),22),
    ("CAM_KeyExhibit",(-3.3,1.8,5.8),(-10.9,1.6,2),24),
    ("CAM_TopStructure",(0,52,.01),(0,0,0),35),
    ("CAM_Digital",(3.3,1.8,-8.2),(8,1.4,-12),24)]:
    node,shape=c.camera(name=name,focalLength=focal)
    node=c.rename(node,name)
    shape=c.listRelatives(node,shapes=True,type="camera")[0]
    if shape!=name+"Shape":
        shape=c.rename(shape,name+"Shape")
    c.xform(node,translation=pos,worldSpace=True); aim(node,target)
    c.setAttr(shape+".nearClipPlane",.03); c.setAttr(shape+".farClipPlane",180)
    if name=="CAM_TopStructure":
        c.setAttr(shape+".orthographic",True); c.setAttr(shape+".orthographicWidth",72)
    c.parent(node,CAM); cameras.append(dict(name=node,position=pos,target=target,focal_length=focal))
# Save clean Maya master. Source retains cameras, lights and metadata; runtime geometry excludes them.
c.select(clear=True)
scene=OUT/"model-source"/"SE-SCENE-001-V21.ma"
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
    dest=OUT/"fbx"/("SE-SCENE-001-V21-"+key+".fbx")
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
dump("asset-manifest.json",dict(scene_id="SE-SCENE-001",version="V2.1",status="candidate-unreviewed",units="m",up_axis="Y",source=str(scene.relative_to(OUT)),source_sha256=digest(scene),exports=exports,hotspots=hotspots,cameras=cameras,collision_proxies=colliders,mesh_count=len(c.ls(type="mesh")),license_note="Original procedural meshes/textures; Chinese signage font license must be verified before commercial release."))
# External binding template deliberately contains no guessed DB IDs.
dump("scene-binding-template.json",dict(schema=1,asset_key="Full",transform=dict(position=[0,0,0],rotation=[0,0,0],scale=[1,1,1]),material_color="#ffffff",hotspots=hotspots,environment=dict(camera=dict(position=[0,1.7,17.3],target=[0,2.35,12.2])),note="Resolve asset_key to authorized SceneAsset.pk before calling validate_scene_definition."))
print("V2 candidate generated:",OUT)
maya.standalone.uninitialize()
