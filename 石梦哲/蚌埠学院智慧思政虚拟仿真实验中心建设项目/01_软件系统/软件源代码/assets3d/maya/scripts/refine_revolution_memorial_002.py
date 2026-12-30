"""Static exhibit refinements for the maintained Revolution Memorial Maya scene."""

from math import cos, pi, sin
import re

import maya.api.OpenMaya as om
import maya.cmds as c

from refine_formal_exhibits import BRASS, CLOTH, Detail, IRON, OAK, PAPER, STEEL, WOOD


STONE = ("MemorialLimestone002", (.49, .41, .32))
SAND = ("MemorialCarvedStone002", (.66, .56, .43))
RIDGE = ("MemorialRidge002", (.43, .35, .26))
TILE = ("MemorialGreyTile002", (.18, .21, .22))
BRICK = ("MemorialGreyBrick002", (.32, .32, .30))
INK = ("MemorialInk002", (.093, .081, .063))
ENAMEL = ("MemorialEnamel002", (.74, .75, .66))
CELADON = ("MemorialGlazedClay002", (.35, .47, .39))
RUSSET = ("MemorialClay002", (.43, .26, .17))
MAP_LINEN = ("MemorialMapLinen002", (.54, .47, .32))
GLASS = ("MemorialDisplayGlass002", (.86, .90, .86), .05)
DIFFUSER = ("MemorialSoffitDiffuser002", (.81, .66, .43), 0, .30)


class Fixture(Detail):
    def mesh(self, section, name, points, faces, material, smooth=False):
        # The Maya API accepts centimeters even in this meter-authored scene.
        node = c.group(empty=True, name=f"SE002_{name}", parent=self.root)
        selection = om.MSelectionList()
        selection.add(node)
        om.MFnMesh().create([om.MPoint(*(v * 100 for v in p)) for p in points],
                            [len(face) for face in faces], [i for face in faces for i in face],
                            parent=selection.getDependNode(0))
        c.polyAutoProjection(node, constructionHistory=False)
        if smooth:
            c.polySoftEdge(node, angle=160, constructionHistory=False)
        c.sets(c.listRelatives(node, shapes=True, fullPath=True), edit=True,
               forceElement=self.exhibit.material(*material))
        self.sections[section][material[0]].append(node)

    def lathe(self, section, name, p, profile, material):
        x, y, z = p
        sides = 24
        points = [(x + radius * cos(2*pi*i/sides), y + level, z + radius * sin(2*pi*i/sides))
                  for level, radius in profile for i in range(sides)]
        faces = [(j*sides+i, (j+1)*sides+i, (j+1)*sides+(i+1)%sides, j*sides+(i+1)%sides)
                 for j in range(len(profile)-1) for i in range(sides)]
        faces.extend((tuple(range(sides)), tuple(reversed(range(len(points)-sides, len(points))))))
        self.mesh(section, name, points, faces, material, smooth=True)

    def rod(self, section, name, a, b, radius, material, sides=10):
        delta = om.MVector(*(end-start for start, end in zip(a,b)))
        center = tuple((start+end)/2 for start,end in zip(a,b))
        self.round(section, name, center, radius, delta.length(), material, tuple(delta.normal()), sides)

    def beaded_book(self, section, p, width=.25, thickness=.026, material=CLOTH, skew=0):
        x,y,z = p
        depth = width*.68
        self.add(section,"Cover",(x,y+.003,z),(width,.006,depth),material,(0,skew,0))
        self.add(section,"Leaves",(x,y+thickness/2+.003,z),(width*.955,thickness,depth*.956),PAPER,(0,skew,0))
        self.add(section,"Cover",(x,y+thickness+.007,z),(width,.008,depth),material,(0,skew,0))
        self.rod(section,"BookSpine",(x-width*.43,y+.014,z-depth*.45),(x-width*.43,y+.014,z+depth*.45),
                 min(.013,thickness/2),material)

    def envelope(self, section, p, width=.24, depth=.145):
        x,y,z = p
        self.add(section,"FoldedEnvelope",(x,y+.002,z),(width,.004,depth),MAP_LINEN)
        self.mesh(section,"FoldedFlap",[(x-width*.48,y+.006,z-depth*.48),
                  (x+width*.48,y+.006,z-depth*.48),(x,y+.007,z+depth*.26)],[(2,1,0)],PAPER)
        self.round(section,"Seal",(x,y+.008,z+depth*.115),.012,.005,CLOTH)

    def cup(self, section, p, size=1, clay=ENAMEL):
        self.lathe(section,"Cup",p,[(a*size,b*size) for a,b in
            ((0,.024),(.007,.035),(.059,.045),(.067,.044),(.067,.038),(.054,.038),(.012,.026))],clay)
        x,y,z=p
        outline=[(x+(.041+.020*cos(i*pi/8))*size,y+(.034+.021*sin(i*pi/8))*size,z) for i in range(-3,4)]
        for a,b in zip(outline,outline[1:]):
            self.rod(section,"CupLoop",a,b,.0044*size,clay)


def sculpt_shape(f, section, name, outline, z, front, mat):
    # A closed relief with a carved shoulder that rises from the outer silhouette.
    cx=sum(p[0] for p in outline)/len(outline)
    cy=sum(p[1] for p in outline)/len(outline)
    count=len(outline)
    points=[(x,y,z) for x,y in outline]
    points.extend((x,y,z+front*.26) for x,y in outline)
    points.extend((cx+(x-cx)*.73,cy+(y-cy)*.79,z+front*.82) for x,y in outline)
    points.append((cx,cy,z+front))
    faces=[tuple(reversed(range(count)))]
    for ring in (0,1):
        for i in range(count):
            j=(i+1)%count
            faces.append((ring*count+i,ring*count+j,(ring+1)*count+j,(ring+1)*count+i))
    faces.extend((count*2+i,count*2+(i+1)%count,len(points)-1) for i in range(count))
    f.mesh(section,name,points,faces,mat)


def memorial(f):
    f.add("ReliefBacking","InsetLimestone",(0,1.835,5.773),(4.36,1.59,.062),STONE)
    hills=[(-2.12,1.22),(-1.65,1.29),(-1.38,1.59),(-.87,1.49),(-.47,1.72),(-.08,1.46),
           (.34,1.55),(.65,1.83),(1.09,1.55),(1.58,1.66),(2.12,1.41),(2.12,1.11),(-2.12,1.11)]
    sculpt_shape(f,"BackgroundHills","CarvedLowerGround",list(reversed(hills)),5.803,.029,RIDGE)
    for index, height in enumerate((.72,.95,.84,1.08,.87,.99,.77)):
        x=(index-3)*.52
        s=1 if index%2==0 else -1
        y=1.145
        sculpt_shape(f,"Coats","CarvedCoat",[(x+.18,y+.028),(x+.17,y+height*.42),(x+.097,y+height*.59),
                     (x+.018,y+height*.64),(x-.101,y+height*.556),(x-.192,y+height*.40),(x-.174,y+.028)],
                     5.839,.069,SAND if index%3==1 else STONE)
        head=[(x+s*a,y+height*b) for a,b in ((-.067,.62),(.044,.62),(.084,.72),(.121,.754),(.086,.795),
               (.098,.879),(.063,.952),(-.04,.965),(-.105,.892),(-.111,.781),(-.08,.70))]
        if s<0:
            head.reverse()
        sculpt_shape(f,"Profiles","CarvedFace",head,5.837,.096,SAND)
        brim=[(x-.112,y+height*.876),(x+.113,y+height*.883),(x+.065,y+height*.976),(x-.068,y+height)]
        sculpt_shape(f,"Profiles","FieldHat" if index in (0,3,5) else "HairAndCap",brim,5.850,.079,
                     RIDGE if index%2 else STONE)
        lapel=[(x-.046,y+height*.32),(x+.062,y+height*.516),(x+.039,y+height*.584),(x-.081,y+height*.442)]
        sculpt_shape(f,"Coats","JacketLapel",lapel,5.872,.041,RIDGE)
        for row in range(2):
            f.round("Coats","CarvedFastening",(x+.049,y+height*(.17+row*.105),5.909),.014,.016,STONE,(0,0,1))
    f.add("Plinth","Footing",(0,.085,5.607),(4.72,.17,.674),RIDGE)
    f.add("Plinth","ShadowJoint",(0,.179,5.622),(4.64,.033,.615),IRON)
    f.add("Plinth","CastMolding",(0,1.053,5.819),(4.47,.057,.119),BRASS)
    for x in (-2.20,2.20):
        f.add("Plinth","SideRetainer",(x,1.83,5.777),(.056,1.57,.097),BRASS)
        for y in (1.18,2.50):
            f.round("Plinth","RetainerStud",(x,y,5.83),.022,.018,BRASS,(0,0,1))
    for x in (-1.17,1.17):
        f.add("FolioLedges","Ledge",(x,.916,5.85),(1.81,.046,.172),WOOD)
        f.envelope("FolioLedges",(x+.28,.940,5.85),.28,.11)
        f.beaded_book("FolioLedges",(x-.28,.940,5.839),.22,.016,CLOTH)
        f.add("RecessedVitrines","DisplayShelf",(x,.512,5.827),(1.63,.055,.207),WOOD)
        f.add("RecessedVitrines","DisplayLintel",(x,.806,5.827),(1.63,.032,.207),WOOD)
        f.add("RecessedVitrines","GlazedFront",(x,.667,5.933),(1.56,.242,.009),GLASS)
        for dx in (-.795,.795):
            f.add("RecessedVitrines","SideStile",(x+dx,.666,5.909),(.036,.276,.055),BRASS)
        f.add("RecessedVitrines","ObjectMount",(x-.29,.581,5.849),(.34,.092,.105),WOOD,(20,0,0))
        f.envelope("RecessedVitrines",(x-.29,.630,5.855),.25,.081)
        f.round("RecessedVitrines","CommemorativeDisc",(x+.24,.635,5.881),.068,.023,BRASS,(0,0,1),24)
        f.round("RecessedVitrines","DiscRim",(x+.24,.635,5.894),.051,.010,IRON,(0,0,1),24)


def conference(f):
    for x in (2.82,6.98):
        f.add("TableFrame","EndStretcher",(x,.365,-3.60),(.067,.074,1.17),WOOD)
        f.add("TableFrame","EndApron",(x,.728,-3.60),(.071,.135,1.23),OAK)
        for z in (-4.19,-3.01):
            f.add("TableFrame","SplayedFoot",(x,.033,z),(.133,.066,.126),WOOD)
            f.round("TableFrame","HardwoodPin",(x,.391,z+.043),.013,.016,OAK,(0,0,1))
    f.add("TableFrame","LongStretcher",(4.9,.365,-3.60),(4.10,.083,.077),WOOD)
    for z in (-4.313,-2.887):
        f.add("TableFrame","RolledEdge",(4.9,.837,z),(4.32,.038,.024),OAK)
    for index in range(5):
        x=3.11+index*.91
        for side in (-1,1):
            z=-3.60+side*1.12
            for dx in (-.215,.215):
                for dz in (-.19,.19):
                    f.add("ChairJoinery","LegSleeve",(x+dx,.225,z+dz),(.052,.45,.054),WOOD)
                f.add("ChairJoinery","SideStretcher",(x+dx,.165,z),(.040,.061,.394),WOOD)
                f.add("ChairJoinery","RearUpright",(x+dx,.681,z+side*.215),(.055,.47,.056),WOOD)
                f.round("ChairJoinery","Peg",(x+dx,.301,z+side*.213),.013,.012,OAK,(0,0,1))
            f.add("ChairJoinery","UnderSeat",(x,.413,z+side*.18),(.43,.064,.041),WOOD)
            f.add("ChairJoinery","RearStretcher",(x,.166,z+side*.19),(.416,.054,.052),OAK)
            f.add("ChairJoinery","BackSlat",(x,.592,z+side*.224),(.406,.081,.030),WOOD)
            p=(x,.901,-3.60+side*.435)
            if (index+(side>0))%2:
                f.envelope("PlaceSettings",p)
            else:
                f.beaded_book("PlaceSettings",p,.22,.014,CLOTH,0)
            f.rod("PlaceSettings","FountainPen",(x+.138,.913,p[2]-.078),(x+.155,.913,p[2]+.073),.006,INK)
            f.rod("PlaceSettings","PenBand",(x+.147,.913,p[2]-.013),(x+.151,.913,p[2]+.013),.007,BRASS)
            if index%2==0:
                f.cup("PlaceSettings",(x+.26,.901,p[2]+.092),.89,ENAMEL)
    f.lathe("TeaService","ClayTeapot",(6.64,.900,-3.60),
            ((0,.074),(.025,.12),(.10,.129),(.137,.094),(.151,.064),(.150,.054),(.132,.054)),RUSSET)
    f.lathe("TeaService","Lid",(6.64,1.051,-3.60),((0,.064),(.016,.061),(.024,.02),(.041,.018)),RUSSET)
    for a,b in zip(((6.738,.983,-3.60),(6.795,1.018,-3.60),(6.833,1.075,-3.60)),
                   ((6.795,1.018,-3.60),(6.833,1.075,-3.60),(6.861,1.092,-3.60))):
        f.rod("TeaService","Spout",a,b,.018,RUSSET)
    for a,b in zip(((6.515,.960,-3.60),(6.474,.976,-3.60),(6.472,1.038,-3.60)),
                   ((6.474,.976,-3.60),(6.472,1.038,-3.60),(6.547,1.059,-3.60))):
        f.rod("TeaService","PotHandle",a,b,.017,RUSSET)
    f.lathe("TeaService","EnamelThermos",(6.14,.900,-3.425),
            ((0,.067),(.022,.079),(.244,.076),(.275,.054),(.307,.036),(.320,.036)),CELADON)
    f.lathe("TeaService","ThermosCap",(6.14,1.216,-3.425),((0,.041),(.034,.041),(.040,.034)),BRASS)
    f.lathe("OilLamp","FootAndReservoir",(2.996,.9,-3.58),
            ((0,.083),(.015,.098),(.036,.089),(.096,.051),(.129,.034)),BRASS)
    f.lathe("OilLamp","SmokeTintedChimney",(2.996,1.024,-3.58),
            ((0,.044),(.062,.066),(.121,.049),(.23,.027),(.234,.034),(.202,.032)),("MemorialChimney002",(.57,.42,.23)))
    f.add("MapFurniture","BottomRail",(4.90,.977,-5.853),(4.83,.080,.115),WOOD)
    f.add("MapFurniture","InsetDisplaySill",(4.90,.881,-5.751),(4.86,.070,.205),OAK)
    for x in (2.721,7.079):
        f.add("MapFurniture","TimberPier",(x,.455,-5.853),(.13,.895,.17),WOOD)
        f.add("MapFurniture","PierShoe",(x,.071,-5.824),(.226,.14,.26),OAK)
    for x in (3.30,4.90,6.50):
        f.add("MapFurniture","CabinetEnd",(x-.36,.437,-5.736),(.06,.858,.36),WOOD)
        f.add("MapFurniture","CabinetEnd",(x+.36,.437,-5.736),(.06,.858,.36),WOOD)
        for y in (.094,.43,.84):
            f.add("MapFurniture","CabinetShelf",(x,y,-5.725),(.74,.047,.36),OAK)
        for i in range(4):
            f.add("MapFurniture","ArchiveFolder",(x-.243+i*.16,.594,-5.704),(.11,.271,.21),MAP_LINEN)
            f.add("MapFurniture","IndexTab",(x-.243+i*.16,.653,-5.590),(.070,.041,.009),PAPER)


def entrance(f):
    for x in (-2.48,2.48):
        f.add("EntryStonework","PierFoot",(x,.174,17.528),(.257,.348,.162),STONE)
        f.add("EntryStonework","PierCapital",(x,3.981,17.53),(.273,.222,.173),BRASS)
        for y in (.74,1.55,2.36,3.17):
            f.add("EntryStonework","MortiseReveal",(x,y,17.529),(.19,.012,.072),WOOD)
    for x in (-2.71,2.71):
        f.round("PortalHardware","CornerStud",(x,4.675,17.595),.034,.026,BRASS,(0,0,1),12)
    f.add("EntryStonework","SillReveal",(0,4.131,17.54),(5.04,.050,.137),STONE)
    f.add("Soffit","RecessedSoffitRail",(0,4.257,17.331),(4.53,.086,.153),WOOD)
    for x in (-1.41,0,1.41):
        f.add("Soffit","LightHousing",(x,4.210,17.326),(1.27,.046,.131),IRON)
        f.add("Soffit","WarmLouver",(x,4.184,17.329),(1.19,.011,.091),DIFFUSER)
    for x in (-1.91,1.91):
        f.add("EntryStonework","ThresholdEnd",(x,-.008,17.22),(.62,.061,.51),STONE)


def street(f):
    for house_x in (-7.,-3.3):
        f.add("Eave","Fascia",(house_x,2.891,-4.849),(3.68,.147,.102),WOOD)
        f.add("Eave","DripEdge",(house_x,2.816,-4.798),(3.68,.038,.072),TILE)
        for i in range(14):
            x=house_x-1.739+i*.2484
            f.round("Eave","TileNose",(x,2.952,-4.842),.044,.091,TILE,(0,0,1),12)
            f.add("Eave","ExposedRafter",(x,2.792,-4.927),(.074,.094,.24),OAK)
        for i in range(15):
            f.round("TileRidge","RidgeCapping",(house_x-1.74+i*.247,3.443,-6.20),.058,.239,TILE,(1,0,0),12)
        for side in (-1,1):
            x=house_x+side*1.075
            f.add("Sill","WindowStoneSill",(x,1.108,-4.992),(.80,.062,.18),STONE)
            f.add("Sill","WindowLintel",(x,2.184,-5.006),(.79,.073,.135),WOOD)
            for course in range(3):
                for j in range(4):
                    px=x+(.176*(j-1.5))+(.019 if course%2 else -.019)
                    f.add("Masonry","PlinthBrick",(px,.245+course*.092,-5.015),(.172,.085,.072),BRICK)
        f.add("Sill","CutStoneThreshold",(house_x,.139,-4.971),(.74,.115,.296),STONE)
        for dx in (-.51,.51):
            f.round("JambHardware","TimberPin",(house_x+dx,1.012,-5.009),.027,.046,BRASS,(0,0,1))


def chronicle(f):
    for x in (-8.79,-6.55):
        for dx in (-.55,.55):
            f.add("DocumentDrawers","CabinetEnd",(x+dx,.399,-23.416),(.074,.78,.76),WOOD)
        f.add("DocumentDrawers","Plinth",(x,.042,-23.411),(1.16,.084,.79),OAK)
        for y in (.215,.445,.666):
            f.add("DocumentDrawers","DovetailDrawerFace",(x,y,-23.001),(1.00,.184,.065),WOOD)
            f.add("DocumentDrawers","Nameplate",(x,y+.047,-22.964),(.145,.048,.016),BRASS)
            for dx in (-.114,.114):
                f.round("DocumentDrawers","PullSocket",(x+dx,y-.022,-22.951),.023,.044,BRASS,(0,0,1))
            f.rod("DocumentDrawers","DrawerPull",(x-.115,y-.022,-22.929),(x+.115,y-.022,-22.929),.011,BRASS)
    for i in range(5):
        x=-9.27+i*.80
        f.add("Interpretation","DocumentMount",(x,1.477,-23.378),(.370,.403,.033),WOOD)
        f.add("Interpretation","Leaf",(x,1.481,-23.354),(.308,.331,.010),MAP_LINEN)
        f.add("Interpretation","LeafBar",(x,1.628,-23.347),(.235,.025,.009),CLOTH)
        for j in range(4):
            f.add("Interpretation","InkLine",(x-.02,1.557-j*.047,-23.344),(.205-j*.013,.007,.005),INK)
    f.beaded_book("ReadingObjects",(-8.64,.885,-22.98),.28,.021,CLOTH)
    f.beaded_book("ReadingObjects",(-6.67,.885,-22.99),.25,.019,WOOD)
    f.envelope("ReadingObjects",(-7.68,.886,-22.972),.25,.115)


def terrain(f,x,z,ridges):
    for index in range(4):
        xx=x-1.90+.17*(index%2)
        yy=.884+index*.019
        f.add("SurveyLegend","SurveyCard",(xx,yy,z+.665-index*.035),(.28,.027,.31),PAPER,(0,index*5,0))
    for index,(xx,zz) in enumerate(ridges):
        f.add("SurveyLegend","SampleStand",(x+xx,.905,z+zz),(.26,.047,.22),WOOD)
        f.lathe("SurveyLegend","SurveyMarker",(x+xx,.927,z+zz),((0,.055),(.048,.06),(.067,.035)),
                RUSSET if index%2 else CELADON)
    f.add("ContourTable","TrestleTie",(x,.265,z),(3.88,.09,.085),WOOD)
    for px in (-1.83,1.83):
        f.add("ContourTable","BaseShoe",(x+px,.05,z),(.247,.10,1.67),OAK)


def base(f):
    terrain(f,7.67,-23.36,((1.85,.64),(1.81,-.66)))
    f.add("FieldRegistry","LinenRoll",(8.91,.943,-22.53),(.38,.114,.13),MAP_LINEN)
    for x in (8.80,9.01):
        f.round("FieldRegistry","RollTie",(x,.943,-22.53),.070,.022,CLOTH,(1,0,0))
    f.add("FieldRegistry","FolioRackRail",(7.67,1.858,-25.29),(3.12,.102,.131),WOOD)
    for x in (6.54,7.67,8.80):
        f.add("FieldRegistry","FolioRackBatten",(x,1.745,-25.291),(.068,.31,.098),WOOD)
        f.add("FieldRegistry","LinenWallet",(x,2.028,-25.234),(.45,.293,.077),MAP_LINEN,(9,0,0))
        f.round("FieldRegistry","BrassToggle",(x,2.045,-25.176),.026,.017,BRASS,(0,0,1))


def mountains(f):
    terrain(f,-7.67,-35.36,((1.87,.60),(1.87,-.60)))
    f.add("FieldCompass","InstrumentBox",(-8.87,.907,-34.54),(.38,.052,.32),WOOD)
    f.round("FieldCompass","CompassCase",(-8.88,.95,-34.54),.135,.064,BRASS)
    f.round("FieldCompass","CompassDial",(-8.88,.984,-34.54),.110,.008,PAPER)
    f.add("FieldCompass","Needle",(-8.88,.992,-34.54),(.022,.010,.158),IRON,(0,27,0))
    f.add("TravelEquipment","KitRail",(-7.67,1.812,-37.29),(3.16,.102,.148),OAK)
    for x in (-8.72,-6.69):
        f.add("TravelEquipment","ShelfCorbel",(x,1.706,-37.35),(.081,.26,.159),WOOD)
    f.lathe("TravelEquipment","FieldCanteen",(-8.18,1.865,-37.215),
            ((0,.065),(.035,.131),(.147,.145),(.244,.085),(.273,.048),(.311,.041)),CELADON)
    f.round("TravelEquipment","CanteenCap",(-8.18,2.182,-37.215),.043,.029,IRON)
    f.add("TravelEquipment","CanvasSatchel",(-7.14,2.007,-37.213),(.40,.28,.17),CLOTH)
    f.add("TravelEquipment","CanvasFlap",(-7.14,2.066,-37.116),(.368,.136,.035),MAP_LINEN)
    f.round("TravelEquipment","SatchelButton",(-7.14,2.042,-37.091),.022,.020,BRASS,(0,0,1))


def life(f):
    for x in (6.19,7.053):
        for z in (-36.35,-34.85):
            f.add("TimberJoinery","BedPost",(x,.400,z),(.090,.80,.098),WOOD)
    for z in (-36.34,-34.85):
        f.add("TimberJoinery","BedsideRail",(6.62,.62,z),(.87,.087,.060),OAK)
    f.add("Bedding","FoldedQuilt",(6.62,.841,-35.44),(.90,.093,.82),CLOTH)
    for index in range(5):
        f.add("Bedding","QuiltSeam",(6.62,.892,-35.77+index*.16),(.80,.010,.017),MAP_LINEN)
    f.add("Bedding","Pillow",(6.62,.846,-36.175),(.67,.112,.32),PAPER)
    for x in (8.03,9.03):
        for z in (-36.14,-35.71):
            f.add("SmallTable","WoodLeg",(x,.365,z),(.066,.73,.068),WOOD)
    f.add("SmallTable","Apron",(8.53,.660,-35.715),(1.04,.113,.057),WOOD)
    f.beaded_book("DomesticObjects",(8.26,.806,-35.982),.224,.024,WOOD)
    f.cup("DomesticObjects",(8.76,.806,-35.886),1.03,CELADON)
    f.lathe("DomesticObjects","EarthenJug",(8.93,.806,-36.05),
            ((0,.065),(.033,.084),(.139,.094),(.176,.047),(.195,.040),(.195,.031),(.161,.026)),RUSSET)


def signals(f):
    f.add("TerminalBoard","BakeliteStrip",(-8.70,.914,-47.38),(.43,.057,.24),WOOD)
    for i in range(3):
        x=-8.83+i*.124
        f.round("TerminalBoard","TerminalCollar",(x,.954,-47.38),.025,.030,BRASS)
        f.round("TerminalBoard","TerminalHead",(x,.977,-47.38),.018,.016,BRASS,(0,1,0),8)
        f.add("TerminalBoard","SlottedHead",(x,.986,-47.38),(.021,.004,.005),IRON)
    f.add("KeyToolTray","WoodRest",(-6.55,.921,-47.45),(.61,.076,.43),WOOD)
    f.rod("KeyToolTray","ScrewdriverShaft",(-6.74,.978,-47.41),(-6.42,.978,-47.56),.013,STEEL)
    f.rod("KeyToolTray","FlutedGrip",(-6.54,.981,-47.503),(-6.43,.981,-47.553),.029,OAK)
    f.beaded_book("KeyToolTray",(-6.55,.885,-46.99),.30,.024,MAP_LINEN)
    for i in range(3):
        f.rod("TerminalBoard","ClampedWire",(-8.83+i*.124,.955,-47.38),(-8.9+i*.124,.910,-47.13),.009,IRON)


def workshop(f):
    for x in (6.37,8.97):
        f.add("ControlFrame","PanelSideTrim",(x,1.27,-47.493),(.105,.83,.081),WOOD)
    for y in (.947,1.665):
        f.add("ControlFrame","PanelRail",(7.67,y,-47.483),(2.55,.061,.074),WOOD)
    for index in range(3):
        x=6.90+index*.77
        f.add("ReadingStations","RecessedMount",(x,1.336,-47.484),(.55,.47,.048),IRON)
        f.add("ReadingStations","IllustratedCard",(x,1.338,-47.454),(.464,.386,.013),PAPER)
        f.add("ReadingStations","SectionMarker",(x,1.46,-47.445),(.33,.044,.008),CLOTH)
        for j in range(3):
            f.add("ReadingStations","GraphicRule",(x-.020,1.375-j*.061,-47.439),(.26-j*.047,.012,.005),INK)
        f.round("ReadingStations","FixingCap",(x+.23,1.52,-47.440),.014,.015,BRASS,(0,0,1))
    f.beaded_book("ObservationTools",(6.51,.885,-47.03),.30,.035,CLOTH)
    f.envelope("ObservationTools",(8.71,.885,-47.027),.36,.202)


def archives(f):
    f.add("InsetCabinetFoot","ToeKick",(12.428,.036,7.25),(.47,.072,1.66),WOOD)
    for z in (6.52,7.96):
        f.add("InsetCabinetFoot","EndShoe",(12.42,.038,z),(.52,.076,.16),OAK)
    f.add("FolioTable","BindingThread",(10.69,.881,7.12),(.021,.024,.14),CLOTH)
    f.rod("FolioTable","InkPen",(10.65,.804,7.62),(10.84,.804,7.73),.008,INK)


def printing(f):
    # Fixtures on the front lip stay outside the articulated press envelope.
    for x in (9.73,10.52):
        f.round("BenchFasteners","PressAnchor",(x,1.02,-8.19),.046,.027,STEEL,(0,1,0),8)
        f.round("BenchFasteners","Nut",(x,1.038,-8.19),.030,.020,IRON,(0,1,0),6)
    f.add("TypeCase","Galley",(9.36,1.041,-8.257),(.32,.034,.238),WOOD)
    for row in range(3):
        for i in range(7):
            x=9.245+i*.038
            z=-8.323+row*.062
            f.add("TypeCase","MovableType",(x,1.067,z),(.031,.024,.047),STEEL)
            f.add("TypeCase","RaisedFace",(x,1.082,z),(.019,.008,.027),IRON)
    f.rod("TypeCase","InkRollerAxle",(8.935,1.055,-8.222),(9.105,1.055,-8.222),.015,BRASS)
    f.rod("TypeCase","InkRoller",(8.946,1.056,-8.222),(9.087,1.056,-8.222),.031,IRON)


def digital(f):
    for x in (-9.67,-6.93):
        f.add("Conduit","BoardShoe",(x,.172,11.85),(.161,.344,.134),WOOD)
        f.round("Conduit","CornerPin",(x,.261,11.927),.023,.015,BRASS,(0,0,1))
    f.add("Conduit","CableRaceway",(-8.30,.99,11.49),(2.86,.085,.068),IRON)
    for x in (-9.42,-8.30,-7.18):
        f.add("Conduit","MountBracket",(x,1.021,11.50),(.08,.135,.084),STEEL)


SCOPES = (
    ("entry","LH_002_portal",entrance),
    ("memorial","MemorialRelief",memorial),
    ("conference","MeetingRoom",conference),
    ("lane","BrickLane",street),
    ("chronicle","LH_002_chronicle",chronicle),
    ("base","LH_002_base",base),
    ("dabie","LH_002_dabie",mountains),
    ("life","LH_002_life",life),
    ("signals","LH_002_signals",signals),
    ("practice","LH_002_practice",workshop),
    ("archive","Documents",archives),
    ("printing","CommunicationAndLight",printing),
    ("digital","DigitalStation",digital),
)

FIGURE_NAME = re.compile(r"FINAL_CarvedFigure_0[1-7]")


def restore_relief_figures():
    for name in c.ls("FINAL_CarvedFigure_*", type="transform"):
        if not FIGURE_NAME.fullmatch(name.rsplit("|",1)[-1]):
            continue
        c.setAttr(name+".scale",100,100,100,type="double3")
        c.setAttr(name+".translateZ",.105)


def add_zone(zone, builder):
    fixture = Fixture("002", "Revolution_" + zone)
    builder(fixture)
    result = fixture.finish()
    if zone == "memorial":
        c.setAttr("ADV_M_MemorialDisplayGlass002.transparency",.82,.82,.82,type="double3")
    return result
