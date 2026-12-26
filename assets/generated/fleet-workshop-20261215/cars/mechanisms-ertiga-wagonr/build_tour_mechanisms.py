"""Give the Tour vehicles pivot-local mechanical parts while retaining their closed contour meshes."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json
from math import radians
from pathlib import Path
import shutil
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import car_workshop as workshop

PROFILES=HERE.parent/"proportions-ertiga-wagonr"
PRESETS={
    "ertiga-tour-m":{
        "base":"ErtigaTourM", "wheel":(-1.39,1.35,.742,.742,.313),
        "front_door":(.886,.805,.732), "rear_door":(-.116,.821,.735),
        "steering":(.650,-.370,1.050), "steering_axis":(1,0,.364),
        "gear":(.326,0,.543), "brake":(.015,-.03,.561),
    },
    "wagonr-taxi":{
        "base":"Hatchback", "wheel":(-1.2175,1.2175,.720,.715,.289),
        "front_door":(.834,.739,.745), "rear_door":(-.372,.751,.711),
        "steering":(.480,-.350,1.140), "steering_axis":(1,0,.332),
        "gear":(.354,-.006,.896), "brake":(-.207,-.041,.745),
    },
}
LABELS=("Left","Right")

def vector_unreal_cm(v):
    return Vector((v[0]/100,-v[1]/100,v[2]/100))

def vector_unreal(v):
    return Vector((v[0],-v[1],v[2]))

def discard_studio():
    studio=bpy.data.collections.get("Studio only")
    if studio:
        for obj in list(studio.all_objects):
            bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(studio)

def new_empty(name,origin,group,parent=None):
    obj=bpy.data.objects.new(name,None)
    obj.empty_display_size=.064
    group.objects.link(obj)
    obj.parent=parent
    obj.location=origin
    obj.rotation_mode="QUATERNION"
    return obj

def insert_part(source,pivot,group):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(source))
    imported=[obj for obj in (set(bpy.data.objects)-before) if obj.type=="MESH"]
    transforms=[obj.matrix_world.copy() for obj in imported]
    for obj, old in zip(imported,transforms):
        for c in tuple(obj.users_collection):
            c.objects.unlink(obj)
        group.objects.link(obj)
        obj.parent=pivot
        obj.matrix_parent_inverse=Matrix.Identity(4)
        obj.matrix_basis=old
        obj.name=pivot.name+" service mesh"
    return imported

def kd_static(pieces):
    verts=[]
    for obj in pieces:
        verts.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
    k=KDTree(len(verts))
    for i,point in enumerate(verts):
        k.insert(point,i)
    k.balance()
    return k

def wheel_center(cfg,name):
    rear,front,tr,tf,r=cfg["wheel"]
    is_front="Front" in name
    sign=1 if name.endswith("Left") else -1
    return Vector((front if is_front else rear,sign*(tf if is_front else tr),r))

def in_lerp(z,z0,z1,a,b):
    return a+(b-a)*max(0.,min(1.,(z-z0)/(z1-z0)))

def body_door(p,model,mat):
    x,y,z=p
    side=abs(y)
    if model=="ertiga-tour-m":
        side_floor=.704
        if z<.375 or z>1.635 or side<side_floor:
            return None
        if z<1.095:
            front_max=in_lerp(z,.38,1.10,.811,1.012)
            b=-.095
            aft=in_lerp(z,.43,.75,-.990,-1.215)
        else:
            front_max=in_lerp(z,1.095,1.635,.980,.370)
            b=-.100
            aft=in_lerp(z,1.18,1.62,-1.223,-1.066)
    else:
        side_floor=.634
        if z<.315 or z>1.534 or side<side_floor:
            return None
        if z<.945:
            front_max=in_lerp(z,.325,.95,.835,.875)
            b=-.345
            aft=in_lerp(z,.390,.658,-1.012,-1.179)
        else:
            front_max=in_lerp(z,.945,1.535,.873,.416)
            b=-.355
            aft=-1.175
    # Retain the outer body pillars outside the moving glass opening.
    gap=.016 if z>1.07 else .002
    side_id="Right" if y<0 else "Left"
    if b+gap<x<front_max:
        return "DoorFront"+side_id
    if aft<x<b-gap:
        return "DoorRear"+side_id
    return None

def role(p,verts,model,cfg,material,wipers,wheels):
    x,y,z=p
    if x>.72 and z>.91 and z<1.187:
        for name,tree in wipers.items():
            # The originals are pivot-local. A matched triangle stays within millimetres.
            if len(verts) and all(tree.find(v)[2] < .007 for v in verts):
                return "BakedWiper:"+name
    for name,center in wheels.items():
        distance=(p-center)
        r=cfg["wheel"][-1]
        if abs(distance.y)<.109 and distance.x**2+distance.z**2 < (r+.009)**2:
            return name

    axis=Vector(cfg["steering_axis"]).normalized()
    dist=p-Vector(cfg["steering"])
    axial=dist.dot(axis)
    if (dist-axis*axial).length<.185 and -.087<axial<.031:
        if model=="ertiga-tour-m" and any(k in material for k in ("SteeringWheel","PolishedPlatedMetal","SatinBlack")):
            return "SteeringWheel"
        if model=="wagonr-taxi" and any(material.endswith("_"+k) for k in ("01","06","07","09","10","25","27")):
            return "SteeringWheel"

    if model=="ertiga-tour-m":
        if .245<x<.349 and abs(y)<.043 and .548<z<.69 and not any(k in material for k in ("Carpet","Seat","Beige")):
            return "GearLever"
        if .000<x<.145 and -.064<y<-.008 and .54<z<.66 and any(k in material for k in ("Trim","Polypropylene","Steel")):
            return "Handbrake"
    else:
        if .332<x<.405 and -.053<y<.021 and .896<z<1.057 and any(material.endswith("_"+k) for k in ("01","06","07","08","09","10","25","27")):
            return "GearLever"
        if -.217<x<-.018 and -.064<y<-.013 and .732<z<.821 and any(material.endswith("_"+k) for k in ("01","07","09","11","25","27")):
            return "Handbrake"

    # The cabin trim and outer door skins share these bounds. Leave unrelated body/tyres where they are.
    if .62<abs(y) and .30<z<1.655:
        return body_door(p,model,material)
    return None

def subset(data,indices):
    selected=set(indices)
    mesh=data.copy()
    edit=bmesh.new()
    edit.from_mesh(mesh)
    edit.faces.ensure_lookup_table()
    bmesh.ops.delete(edit,geom=[face for face in edit.faces if face.index not in selected],context="FACES")
    edit.to_mesh(mesh)
    edit.free()
    return mesh

def precut_wagon_side_doors(objects):
    # Split long loft faces at the usable door boundaries. They remain in the closed
    # assembly, but neither leaf can drag a triangle past the adjacent pillar.
    for obj in objects:
        if not obj.data.materials:
            continue
        finish=obj.data.materials[0].name
        if finish.rsplit("_",1)[-1] not in {"00","01","02","03","04","07","25","27","34"}:
            continue
        world=obj.matrix_world.copy()
        inv=world.inverted_safe()
        edit=bmesh.new()
        edit.from_mesh(obj.data)
        changed=False
        planes=[(axis,value) for axis,values in ((0,(-1.176,-1.047,-.369,-.339,.414,.855,.881)),
                                                  (1,(-.636,.636)),(2,(.316,.947,1.532))) for value in values]
        for axis,value in planes:
            affected=[]
            for face in edit.faces:
                points=[world @ vertex.co for vertex in face.verts]
                mid=sum(points,Vector((0,0,0)))/len(points)
                if abs(mid.y)<.59 or not (-1.30<mid.x<.98 and .27<mid.z<1.57):
                    continue
                if not (min(p[axis] for p in points)+.00012 < value < max(p[axis] for p in points)-.00012):
                    continue
                affected.append(face)
            if not affected:
                continue
            selected=set(affected)
            selected.update(v for face in affected for v in face.verts)
            selected.update(edge for face in affected for edge in face.edges)
            normal=Vector((0.,0.,0.))
            normal[axis]=1
            bmesh.ops.bisect_plane(edit,geom=list(selected),dist=.00004,
                                  plane_co=inv @ (normal*value),
                                  plane_no=world.to_3x3().transposed() @ normal)
            changed=True
        if changed:
            edit.normal_update()
            edit.to_mesh(obj.data)
            obj.data.update()
        edit.free()


def moving_door_face_stays_within_leaf(target,vertices,model):
    if not target or not target.startswith("Door") or model!="wagonr-taxi":
        return True
    rear=target.startswith("DoorRear")
    xmin,xmax=(-1.25,-.305) if rear else (-.406,.929)
    sign=1 if target.endswith("Left") else -1
    return all(xmin <= p.x <= xmax and .275 <= p.z <= 1.566 and p.y*sign>=.585 for p in vertices)


def transfer_geometry(objects,joints,model,cfg,wipers,wheels,group):
    ledger=defaultdict(lambda: {"triangles":0,"meshes":0})
    for obj in objects:
        data=obj.data
        world=obj.matrix_world.copy()
        points=[world @ p.co for p in data.vertices]
        buckets=defaultdict(list)
        for face in data.polygons:
            v=[points[i] for i in face.vertices]
            center=sum(v,Vector((0,0,0)))/len(v)
            material=data.materials[face.material_index].name if len(data.materials) else ""
            target=role(center,v,model,cfg,material,wipers,wheels)
            if not moving_door_face_stays_within_leaf(target,v,model):
                target=None
            buckets[target].append(face.index)
            ledger[target or "Fixed"]["triangles"]+=len(v)-2
        if list(buckets)==[None]:
            ledger["Fixed"]["meshes"]+=1
            continue
        for target,indices in buckets.items():
            if target is None or target.startswith("BakedWiper:"):
                continue
            new=subset(data,indices)
            pivot=joints[target]
            new.transform(pivot.matrix_world.inverted_safe() @ world)
            part=bpy.data.objects.new(target+" | "+obj.name,new)
            group.objects.link(part)
            part.parent=pivot
            ledger[target]["meshes"]+=1
        if None in buckets:
            obj.data=subset(data,buckets[None])
            ledger["Fixed"]["meshes"]+=1
        else:
            bpy.data.objects.remove(obj,do_unlink=True)
    return dict(ledger)

def pose_rotation(obj,axis,samples):
    axis=Vector(axis).normalized()
    for frame,angle in samples:
        obj.rotation_quaternion=Quaternion(axis,radians(angle))
        obj.keyframe_insert(data_path="rotation_quaternion",frame=frame)

def mechanics(model,folder):
    cfg=PRESETS[model]
    base=cfg["base"]
    original=PROFILES/model/"original"
    baseline=PROFILES/model/"Refined.blend"
    bpy.ops.wm.open_mainfile(filepath=str(baseline),load_ui=False)
    discard_studio()
    fixed=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    before=workshop.triangles(fixed)
    graph=bpy.context.evaluated_depsgraph_get()
    for obj in fixed:
        if len(obj.modifiers):
            evaluated=obj.evaluated_get(graph)
            obj.data=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=graph)
            obj.modifiers.clear()
    bpy.context.view_layer.update()
    if workshop.triangles(fixed)!=before:
        raise ValueError("Evaluated mesh capture lost part of the source car.")
    original_face_count=before
    if model=="wagonr-taxi":
        precut_wagon_side_doors(fixed)
        bpy.context.view_layer.update()
        before=workshop.triangles(fixed)
    scene=bpy.context.scene
    group=bpy.data.collections.new("Vehicle articulated parts")
    scene.collection.children.link(group)
    joints={}
    part_metadata={}
    for side in LABELS:
        sign=1 if side=="Left" else -1
        for direction,definition in (("Front","front_door"),("Rear","rear_door")):
            name="Door"+direction+side
            x,y,z=cfg[definition]
            joints[name]=new_empty(name,(x,sign*y,z),group)
            part_metadata[name]={"max_open_degrees":58 if direction=="Front" else 55,
                                 "axis_blender":[0,0,1],"pivot_precision":"authored shell and OEM component illustration"}
    wheels={}
    steers={}
    for side in LABELS:
        for axle in ("Front","Rear"):
            name="Wheel"+axle+side
            center=wheel_center(cfg,name)
            wheels[name]=center
            steer=new_empty(name+"Steer",center,group)
            joints[name]=new_empty(name,(0,0,0),group,steer)
            steers[name]=steer
            part_metadata[name]={"pivot_blender_m":list(center),"roll_axis_blender":[0,1,0],"steer_axis_blender":[0,0,1] if axle=="Front" else None}
    for name,key in (("SteeringWheel","steering"),("GearLever","gear"),("Handbrake","brake")):
        joints[name]=new_empty(name,cfg[key],group)

    manifest=json.loads((original/(base+"-wipers.json")).read_text())
    wiper_parts={}
    wiper_meshes={}
    for wiper in manifest["wipers"]:
        part=wiper["part"]
        name=part.removeprefix(base)
        mover=new_empty(name,vector_unreal_cm(wiper["pivot_cm"]),group)
        wiper_meshes[name]=insert_part(original/(part+".glb"),mover,group)
        joints[name]=mover
        part_metadata[name]={"pivot_blender_m":list(mover.location),
                             "axis_blender":list(vector_unreal(wiper["axis"])),
                             "park_to_end_blender_degrees":-wiper["sweep_degrees"],
                             "reference_unreal_sweep_degrees":wiper["sweep_degrees"]}
        bpy.context.view_layer.update()
        wiper_parts[name]=kd_static(wiper_meshes[name])
    bpy.context.view_layer.update()
    ledger=transfer_geometry(fixed,joints,model,cfg,wiper_parts,wheels,group)
    for key in [name for name in joints if not name.startswith("Wiper")]:
        if ledger.get(key,{}).get("triangles",0)<12:
            raise ValueError(f"An expected moving part has no faces: {model} {key}")
        note=part_metadata.setdefault(key,{})
        note.setdefault("pivot_blender_m",list(joints[key].matrix_world.translation))
        note["embedded_mesh_sections"]=ledger[key]["meshes"]

    for name in [key for key in joints if key.startswith("Door")]:
        sign=1 if name.endswith("Right") else -1
        peak=part_metadata[name]["max_open_degrees"]*sign
        motion=[(1,0),(14,0),(36,peak),(58,peak),(80,0),(175,0)]
        pose_rotation(joints[name],(0,0,1),motion)
    for name,roll in [(key,joints[key]) for key in wheels]:
        if "Front" in name:
            pose_rotation(steers[name],(0,0,1),[(1,0),(83,0),(97,-27),(112,26),(126,0),(175,0)])
        pose_rotation(roll,(0,1,0),[(frame,degree) for frame,degree in
                                   ((1,0),(127,0),(132,90),(137,180),(142,270),(147,360),(175,360))])
    pose_rotation(joints["SteeringWheel"],cfg["steering_axis"],[(1,0),(83,0),(97,-104),(112,104),(126,0),(175,0)])
    ratios={1:(-8,-9),2:(-8,9),3:(0,-9),4:(0,9),5:(8,-9),"R":(8,9)}
    for frame,gear in ((1,None),(83,None),(94,1),(101,None),(111,3),(119,None),(128,"R"),(135,None),(175,None)):
        gate=ratios.get(gear,(0,0))
        q=Quaternion((1,0,0),radians(gate[0]))@Quaternion((0,1,0),radians(gate[1]))
        joints["GearLever"].rotation_quaternion=q
        joints["GearLever"].keyframe_insert(data_path="rotation_quaternion",frame=frame)
    pose_rotation(joints["Handbrake"],(0,1,0),[(1,0),(151,0),(162,-18),(169,-18),(175,0)])
    for wiper in manifest["wipers"]:
        name=wiper["part"].removeprefix(base)
        sweep=-wiper["sweep_degrees"]
        pose_rotation(joints[name],vector_unreal(wiper["axis"]),[(1,0),(45,0),(88,0),(101,sweep),(114,0),(127,sweep),(140,0),(175,0)])

    scene.frame_start=1
    scene.frame_end=175
    scene.render.fps=24
    scene.frame_set(1)
    blender=folder/"Mechanisms.blend"
    replacement_wipers=workshop.triangles([o for result in wiper_meshes.values() for o in result])
    prior_wipers=sum(value["triangles"] for key,value in ledger.items() if key.startswith("BakedWiper:"))
    parked_count=workshop.triangles(list(scene.objects))
    expected_parked=before-prior_wipers+replacement_wipers
    if parked_count!=expected_parked:
        raise ValueError(f"Triangular faces were lost partitioning {model}: {parked_count} vs {expected_parked}.")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(blender),compress=True)

    output=folder/"Mechanisms.glb"
    for obj in scene.objects:
        obj.select_set(obj.type in ("MESH","EMPTY"))
    bpy.ops.export_scene.gltf(filepath=str(output),use_selection=True,export_format="GLB",
        export_animations=True,export_animation_mode="SCENE")
    notes={
        "model":model,"original_profile":str(baseline.relative_to(HERE.parents[4])),
        "source_triangle_count":original_face_count,
        "planned_closed_triangle_count":before,"parked_triangles":parked_count,
        "removed_baked_wiper_faces":prior_wipers,"replacement_stock_wiper_faces":replacement_wipers,
        "mesh_partitions":ledger,"mechanical_parts":part_metadata,
        "gear_pattern":{"upper":[1,3,5],"lower":[2,4,"R"],"neutral":"center rail",
                        "manual_pose_degrees":ratios},
        "demo_frames":{"parked":1,"doors_open":44,"steering_left_and_gear":97,
                       "wiper_end":101,"wheel_rolling":137,"park_brake":162},
        "glb_sha256":workshop.digest(output),"blend_sha256":workshop.digest(blender),
    }
    (folder/"mechanisms.json").write_text(json.dumps(notes,indent=2)+"\n",encoding="utf-8")
    return notes

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--model",choices=PRESETS)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in PRESETS:
        if args.model not in (None,model):
            continue
        target=HERE/model
        target.mkdir(exist_ok=True)
        facts=mechanics(model,target)
        print(model,"parts:",len(facts["mechanical_parts"]),flush=True)

