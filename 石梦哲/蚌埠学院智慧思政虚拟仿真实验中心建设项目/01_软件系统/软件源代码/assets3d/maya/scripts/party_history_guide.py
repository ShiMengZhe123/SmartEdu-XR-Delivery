"""Local editable guide using the project's original technical rig."""

import maya.cmds as c

from advanced_motion_geometry import avatar_for_scene
from party_history_gallery import BRASS, INK, RED

JACKET = ("Ivory", (.76,.71,.61), 0)


def build_guide(exhibit, master, *, location=(3.45,0,16.20), angle=160,
                tag="PHGuide", jacket=JACKET, scarf_material=RED, prefix="guide", offset=0):
    root = avatar_for_scene(exhibit, master, "GRP_EXHIBITION", tag, (3.45,0,16.20))
    # Skin already inherits the placed joint hierarchy through its deformation matrix.
    c.setAttr(f"{tag}:SE_DH_MESH.inheritsTransform", False)
    c.xform(root, ws=True, rotation=(0,143,0), scale=(.88,.88,.88))

    def object_named(name):
        return exhibit.lookup(f"{tag}:DH_{name}")

    def set_material(nodes, color):
        shader = exhibit.material(*color)
        for name in nodes:
            node = object_named(name)
            c.sets(c.listRelatives(node,shapes=True,fullPath=True), edit=True, forceElement=shader)

    set_material(("Torso","ArmL","ArmR"), jacket)
    set_material(("LegL","LegR"), INK)
    set_material(("ChestBadge",), BRASS)
    c.setAttr(object_named("ChestBadge")+".visibility", False)
    chest = object_named("chest")
    # Work at the original design axes then parent the lapels and scarf to the existing chest joint.
    c.xform(root, ws=True, rotation=(0,0,0), scale=(1,1,1))
    for x,r in ((-.107,17),(.107,-17)):
        lapel=exhibit.solid("GuideLapel",root,(3.45+x,1.402,16.024),(.088,.255,.026),jacket)
        c.rotate(0,0,r,lapel,relative=True)
        c.parent(lapel,chest,absolute=True)
    scarf=exhibit.solid("GuideScarf",root,(3.45,1.536,16.012),(.118,.123,.04),scarf_material)
    c.parent(scarf,chest,absolute=True)
    badge=exhibit.solid("GuideBadge",root,(3.56,1.336,16.005),(.102,.037,.016),BRASS)
    c.parent(badge,chest,absolute=True)
    c.xform(root, ws=True, rotation=(0,angle,0), scale=(.88,.88,.88), translation=location)

    program = (
        ("guide_idle","待机",736,784,True,(("chest","rotateZ",[0,1.9,0,-1.9,0]),)),
        ("guide_welcome","欢迎挥手",793,865,False,(("shoulder_R","rotateZ",[0,57,65,58,0]),
             ("elbow_R","rotateZ",[0,25,39,28,0]),("wrist_R","rotateY",[0,-19,21,-18,0]))),
        ("guide_point","指引展区",874,934,False,(("shoulder_L","rotateZ",[0,-22,-32,-20,0]),
             ("chest","rotateY",[0,7,13,6,0]),("head","rotateY",[0,10,18,7,0]))),
        ("guide_nod","点头",943,983,False,(("head","rotateX",[0,14,-4,9,0]),)),
        ("guide_speak","口型与讲解手势",992,1064,False,(("jaw","rotateX",[0,-14,-4,-12,0]),
             ("elbow_L","rotateY",[0,11,-7,10,0]),("head","rotateY",[0,-5,4,7,0]))),
        ("guide_finish","结束讲解",1073,1121,False,(("head","rotateX",[0,6,11,6,0]),
             ("chest","rotateX",[0,3,5,3,0]))),
    )
    clips = {}
    for key,title,start,end,loop,tracks in program:
        key=key.replace("guide",prefix,1)
        start+=offset
        end+=offset
        exhibit.begin(key,start,end)
        for node,channel,values in tracks:
            exhibit.track(object_named(node),channel,values)
        clips[key] = {
            "id":key,"title":title,"asset_id":"party-history-guide","asset_title":"本地技术讲解员",
            "hotspot_id":"ph-guide","start_frame":start,"end_frame":end,
            "duration_seconds":round((end-start)/24,4),"loop":loop,"shared":False,
            "collision_nodes":[],"teaching":"观看本地导览动作，结合展区文字完成观察任务。",
            "steps":["观察讲解动作","打开地图前往推荐展区"],
            "focus":{"position":[1.43,1.51,16.90],"target":[3.43,1.29,16.2]},
        }
    for frame in (1,831+offset):
        c.currentTime(frame,update=True)
        shape=c.listRelatives(object_named("ShoeL"),shapes=True,noIntermediate=True,fullPath=True)[0]
        box=c.exactWorldBoundingBox(shape)
        if abs(box[1]-location[1])>.015 or abs(box[2]-location[2])>.60:
            raise ValueError(f"Guide foot is outside its entry position at frame {frame}: {box}")
    c.currentTime(1,update=True)
    return root, clips
