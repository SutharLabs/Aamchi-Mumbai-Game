"""Rebuild the period floor controls and the Ace Gold Diesel pedal box."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"pedals-ertiga-wagonr"))
from build_reference_fitment import PEAK, pedal_face, pivot_mount, export, section_panel
from build_pedals import box, cylinder, material, pedal_finish
import car_workshop

PARAMETERS={
    "hindustan-ambassador": {
        "control":(
            ("Clutch",(.710,-.267,.230),(.628,-.267,.382),.056,.060,21,-24),
            ("Brake",(.712,-.376,.232),(.637,-.376,.365),.061,.059,24,-22),
            ("Accelerator",(.655,-.488,.271),(.709,-.490,.360),.040,.104,50,-24),
        ),
        "floor":.257,"toe":.813,"brand":"Ambassador",
    },
    "tata-ace-gold":{
        "control":(
            ("Clutch",(1.752,-.257,.869),(1.624,-.249,.620),.065,.056,24,17),
            ("Brake",(1.752,-.358,.869),(1.616,-.358,.611),.069,.054,21,12),
            ("Accelerator",(1.765,-.472,.798),(1.655,-.472,.574),.040,.085,24,12),
        ),
        "floor":.462,"toe":1.825,"brand":"Ace Gold",
    },
}


def replace_legacy(scene, slug):
    if slug=="hindustan-ambassador":
        placed=[obj for obj in scene.objects if obj.name.startswith("Period rubber pedal tread")]
        if len(placed)!=3:
            raise ValueError("Expected three period pedal pads from the workshop staging.")
        counts=car_workshop.triangles(placed)
        for obj in placed:
            bpy.data.objects.remove(obj,do_unlink=True)
        return counts
    count=0
    for obj in scene.objects:
        if obj.type!="MESH" or obj.parent or not obj.name.endswith(("Gold_BrushedAndStampedSteel","Gold_DarkWindowTrimAndGrille")):
            continue
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        faces=[]
        for face in mesh.faces:
            points=[obj.matrix_world@v.co for v in face.verts]
            if any(all(1.599<=v.x<=1.74 and .533<=v.z<=.720 and abs(v.y-y)<=.037 for v in points)
                   for y in (-.266,-.362,-.443)):
                faces.append(face)
                count+=len(face.verts)-2
        if faces:
            bmesh.ops.delete(mesh,geom=faces,context="FACES")
            mesh.to_mesh(obj.data)
            obj.data.update()
        mesh.free()
    if not (650<count<4200):
        raise ValueError(f"Ace original pedal triangle range unexpected, found {count}.")
    return count


def make_period_hardware(group, finish):
    steel,zinc,rubber,grip=finish
    for name,at,pad,_,_,_,_ in PARAMETERS["hindustan-ambassador"]["control"]:
        x,y,z=at
        cylinder(name+" | fixed period cross pin",(x,y-.028,z),(x,y+.028,z),.006,zinc,group,24)
        for sign in (-1,1):
            box(name+f" | captured hinge cheek {sign:+}",(x,y+sign*.020,z),
                (.036,.008,.031),steel,group,.003)
            cylinder(name+f" | exposed nut {sign:+}",(x,y+sign*.026,z),
                     (x,y+sign*.030,z),.007,zinc,group,6)
        if name=="Accelerator":
            box("Mechanical accelerator floor-mount heel bracket",(x,y,.265),(.048,.041,.017),steel,group,.004)
            continue
        box(name+" | captive underside floor flange",(x,y,.251),(.066,.076,.014),steel,group,.004)
        # This join follows the shank between the hidden shaft and cabin, near the slotted floor seal.
        seal_x=x-.026
        for side in (-1,1):
            box(name+f" | underside floor slot rubber cheek {side:+}",(seal_x,y+side*.016,.261),
                (.064,.012,.009),rubber,group,.002)
        for side in (-1,1):
            box(name+f" | slot bumper {side:+}",(seal_x+side*.031,y,.261),
                (.012,.037,.009),grip,group,.002)
    px,py=.682,-.141
    cylinder("Period foot dipper | base stud",(px,py,.253),(px,py,.281),.013,steel,group,24)
    cylinder("Period foot dipper | round metal switch cap",(px,py,.280),(px,py,.294),.010,zinc,group,24)


def make_truck_hardware(group, finish):
    steel,zinc,rubber,_=finish
    box("Ace Gold | shared clutch and brake mounting bracket",
        (1.711,-.309,.923),(.142,.193,.037),steel,group,.005)
    for y in (-.375,-.275):
        cylinder("Ace Gold | captive bracket bolt",(1.651,y,.905),(1.651,y,.947),.007,zinc,group,6)
        box("Ace Gold | vertical carrier gusset",(1.718,y,.889),(.068,.027,.066),steel,group,.003)
    for name,at,_,_,_,_,_ in PARAMETERS["tata-ace-gold"]["control"]:
        pivot_mount("Tata Ace Gold",name,Vector(at),group,finish)
    ys=(-.688,-.621,-.531,-.425,-.326,-.228,-.131,-.069)
    vertices=[]
    for y in ys:
        wrap=max(0,abs(y+.36)-.175)*.61
        vertices.append([(1.787-wrap,y,.458),(1.828-wrap,y,.496),(1.837-wrap*.57,y,.674),
                         (1.817-wrap*.37,y,.832),(1.765-wrap*.17,y,.947)])
    liner=material("Ace Gold textured graphite bulkhead liner",(.047,.050,.053),0,.84)
    section_panel("Ace Gold | fitted front cabin bulkhead and wheelhouse liner",vertices,group,liner,depth=.013)
    brow=[[(1.509,y,.940),(1.563,y,.857+.070*abs(y+.365)),(1.641,y,.846+.057*abs(y+.365)),
           (1.711,y,.896),(1.783,y,.941)] for y in ys]
    section_panel("Ace Gold | lower dash cover at pedal mounts",brow,group,liner,depth=.011)


def travel(scene, data, parts):
    minimum={name:[1.0,1.0] for name in parts}
    measured={}
    for frame in (*range(1,90),175):
        scene.frame_set(frame)
        g=bpy.context.evaluated_depsgraph_get()
        at_frame={}
        for name,(pivot,face) in parts.items():
            triangle_mesh=face.evaluated_get(g)
            at=[triangle_mesh.matrix_world @ v.co for v in triangle_mesh.data.vertices]
            bottom=min(v.z for v in at)-data["floor"]
            ahead=data["toe"]-max(v.x for v in at)
            minimum[name][0]=min(minimum[name][0],bottom)
            minimum[name][1]=min(minimum[name][1],ahead)
            at_frame[name]={"pad_center_m":[round(c,6) for c in sum(at,Vector())/len(at)],
                            "fixed_pivot_m":[round(c,6) for c in pivot.matrix_world.translation]}
        if frame in (1,175,*PEAK.values()):
            measured[frame]=at_frame
    for name,peak in PEAK.items():
        delta=measured[peak][name]["pad_center_m"][0]-measured[1][name]["pad_center_m"][0]
        if delta<.025 or measured[175][name]!=measured[1][name]:
            raise ValueError(f"{data['brand']} {name} has no useful forward motion.")
        if any(measured[peak][other]!=measured[1][other] for other in parts if other!=name):
            raise ValueError(f"{data['brand']} {name} moves an adjacent pedal.")
    if min(n for checks in minimum.values() for n in checks)<.006:
        raise ValueError(f"{data['brand']} foot control clearance too narrow: {minimum}")
    scene.frame_set(1)
    return {n:{"floor_mm":round(f*1000,2),"toe_mm":round(t*1000,2)} for n,(f,t) in minimum.items()},measured


def run(slug):
    data=PARAMETERS[slug]
    folder=HERE/slug
    folder.mkdir(exist_ok=True)
    source=HERE.parent/slug/"Workshop.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    removed=replace_legacy(scene,slug)
    group=bpy.data.collections.new("Driver foot controls")
    scene.collection.children.link(group)
    steel=material("Foot control dipped low sheen black steel",(.033,.039,.045),.59,.49)
    zinc=material("Foot lever pins with passivated coating",(.202,.204,.198),.67,.49)
    rubber=pedal_finish()
    grip=material("Molded rubber runner tread",(.022,.025,.029),0,.77)
    finish=(steel,zinc,rubber,grip)
    parts={}
    for name,pivot,pad,width,height,rake,angle in data["control"]:
        parts[name]=pedal_face(data["brand"],name,Vector(pivot),Vector(pad),width,height,rake,group,finish,angle)
    if slug=="hindustan-ambassador":
        make_period_hardware(group,finish)
    else:
        make_truck_hardware(group,finish)
    clearance,poses=travel(scene,data,parts)
    export(folder,scene,group)
    receipt={"source":str(source),"source_sha256":car_workshop.digest(source),
             "glb_sha256":car_workshop.digest(folder/"Pedals.glb"),
             "name":data["brand"],"replaced_baseline_triangles":removed,
             "positions_and_motion":poses,"clearance_mm":clearance}
    (folder/"verification.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(f"FITTED {slug} legacy triangles {removed}, clearance {clearance}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=PARAMETERS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in PARAMETERS:
        if args.model in (None,model):
            run(model)
