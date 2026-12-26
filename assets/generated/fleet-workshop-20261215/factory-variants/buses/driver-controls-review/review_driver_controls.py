"""Fit and verify the foot controls on the staged BEST buses."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import shutil
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree


OUTPUT=Path(__file__).resolve().parent
ROOT=OUTPUT.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"seat-support-review"))
from build_factory_buses import export, json_receipt, key_rotation, local_anchor, meshes, studio, wire_parent
from rebuild_buses import Pieces
from review_factory_exports import clip_members, motion_parent
from review_seat_supports import animation_values, driver_cushion_joint, open_scene, read_gaps, summary
from verify_workshop import count, digest, glb
from workshop_buses import add_collection, area, import_glb, mat_plain


ORIGINAL={
    "classic-single":{"body":"BestBusBody","ys":(-.676,-.795,-.915),"pad":(4.044,1.024),"arm":(4.06,4.255,1.028,1.22)},
    "classic-double":{"body":"BestDoubleDeckerBody","ys":(-.479,-.672,-.856),"pad":(4.111,.893),"arm":(4.111,4.218,.808,.893)},
}
FOOTWELL={
    "classic-single":{"seat_x":3.76,"seat_y":-.82,"floor":.90},
    "classic-double":{"seat_x":3.36,"seat_y":-.610,"floor":.78},
    "electric-ac":{"seat_x":3.202,"seat_y":-.638,"floor":.65},
}
VIEWS={
    "classic-single":{"entrance":((3.55,-.272,1.43),(4.04,-.797,1.10),22),
                      "footwell":((3.804,-.620,1.126),(4.035,-.803,1.012),24)},
    "classic-double":{"entrance":((3.30,-.357,1.40),(3.95,-.62,.98),24),
                      "footwell":((3.56,-.600,1.17),(4.097,-.618,.911),30)},
    "electric-ac":{"entrance":((3.39,-.265,1.25),(3.758,-.63,.863),23),
                   "footwell":((3.42,-.66,.987),(3.82,-.634,.786),28)},
}
PEDALS={
    "classic-single": (
        ("Clutch",(4.004,-.648,1.028),(4.158,-.648,1.090),(.072,.055),-.40,-22),
        ("Service brake",(4.018,-.806,1.032),(4.159,-.806,1.090),(.102,.061),-.51,-18),
        ("Accelerator",(4.080,-.950,.994),(4.113,-.950,.915),(.045,.115),-.34,17),
    ),
    "classic-double": (
        ("Clutch",(4.082,-.442,.929),(4.232,-.442,1.139),(.073,.063),-.42,-21),
        ("Service brake",(4.100,-.604,.940),(4.232,-.604,1.139),(.105,.066),-.56,-18),
        ("Accelerator",(4.156,-.755,.889),(4.196,-.755,.795),(.043,.127),-.33,18),
    ),
    "electric-ac": (
        ("Service brake",(3.788,-.543,.804),(3.974,-.543,1.079),(.107,.071),-.62,-18),
        ("Accelerator",(3.852,-.723,.763),(3.901,-.723,.665),(.048,.139),-.38,17),
    ),
}
BLOCKS={"classic-single":(30,{"BestBus_Classic_Finish_04","BestBus_Classic_Finish_10"}),
        "classic-double":(28,{"BestDoubleDecker_Classic_Finish_33","BestDoubleDecker_Classic_Finish_37"})}


def extents(points):
    return [[min(v[i] for v in points),max(v[i] for v in points)] for i in range(3)]


def close_to(values,target,margin):
    return all(abs(x-target)<margin for x in values)


def old_pedal_faces(model):
    spec=ORIGINAL[model]
    obj=bpy.data.objects[spec["body"]]
    world=[obj.matrix_world@v.co for v in obj.data.vertices]
    pad_x,pad_z=spec["pad"]
    ax0,ax1,az0,az1=spec["arm"]
    groups=defaultdict(list)
    for poly in obj.data.polygons:
        xyz=[world[i] for i in poly.vertices]
        if not all(pad_x-.07<v.x<ax1+.021 and az0-.060<v.z<max(az1+.025,pad_z+.070) for v in xyz):
            continue
        for side,y in enumerate(spec["ys"]):
            if not close_to([v.y for v in xyz],y,.045):
                continue
            pad=all(abs(v.x-pad_x)<.065 and abs(v.z-pad_z)<.066 for v in xyz)
            arm=all(abs(v.y-y)<.016 and ax0-.021<v.x<ax1+.019 and az0-.020<v.z<az1+.019 for v in xyz)
            if pad or arm:
                groups[side].append(poly.index)
    return obj,groups


def describe_old_pedals(model):
    if model=="electric-ac":
        parts=[o.name for o in bpy.context.scene.objects if "pedal" in o.name.lower()]
        return {"named_old_foot_controls":parts}
    obj,groups=old_pedal_faces(model)
    result=[]
    for side,indices in groups.items():
        polys=[obj.data.polygons[i] for i in indices]
        vertices={index for poly in polys for index in poly.vertices}
        result.append({"source_pedal_index":side,"faces":len(polys),
                       "bounds":extents([obj.matrix_world@obj.data.vertices[idx].co for idx in vertices]),
                       "materials":{obj.material_slots[poly.material_index].material.name for poly in polys}})
    for item in result:
        item["materials"]=sorted(item["materials"])
    return {"old_pedal_regions":result}


def ray(scene,graph,origin,direction,distance):
    hit,point,normal,index,obj,_=scene.ray_cast(graph,Vector(origin),Vector(direction),distance=distance)
    if not hit:
        return None
    return {"point_m":[round(v,5) for v in point],"normal":[round(v,3) for v in normal],
            "object":obj.name,"polygon":index}


def survey(model):
    open_scene(model)
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    base=FOOTWELL[model]
    samples=[]
    for length in (.28,.38,.48,.58,.68,.78,.88):
        x=base["seat_x"]+length
        for lateral in (.22,.10,-.02,-.15,-.25):
            y=base["seat_y"]+lateral
            samples.append({"xy_m":[round(x,4),round(y,4)],
                            "overhead":ray(scene,graph,(x,y,base["floor"]+.19),(0,0,1),.48),
                            "deck":ray(scene,graph,(x,y,base["floor"]+.10),(0,0,-1),.18),
                            "toe_wall":ray(scene,graph,(x,y,base["floor"]+.12),(1,0,0),.42)})
    result={"model":model,"source":str(ROOT/model/"FactoryBus.blend"),"footwell":base,
            "sections":samples,**describe_old_pedals(model)}
    json_receipt(OUTPUT/f"{model}-before.json",result)
    print(model,json.dumps(describe_old_pedals(model)),flush=True)


def capture(model, stage, view=None, *, path=None, photo_root=None):
    if path is None and stage=="before":
        path=OUTPUT/"rollback"/model/"FactoryBus.blend"
    open_scene(model,path if path and path.exists() else None)
    directory=(photo_root or OUTPUT/"photos")/model
    directory.mkdir(parents=True,exist_ok=True)
    scene,camera,bounce=studio()
    scene.render.threads=2
    scene.cycles.samples=5
    scene.render.resolution_x=780
    scene.render.resolution_y=510
    for light in bounce:
        light.hide_render=True
    for name,(eye,target,lens) in VIEWS[model].items():
        if view and name!=view:
            continue
        camera.location=eye
        camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens=lens
        camera.data.clip_start=.032
        fill=area("Driver footwell review fill",(eye[0]-.17,eye[1]+.12,eye[2]+.17),target,
                  32,.40,(.95,.97,1.0),camera.users_collection[0])
        scene.render.filepath=str(directory/f"{stage}-{name}.png")
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(fill,do_unlink=True)


class ControlFinishes:
    def __init__(self,model):
        self.materials={}
        for finish,color,roughness,metallic in (
            ("Tread rubber",(.022,.025,.024),.79,0),
            ("Grip edges",(.043,.044,.040),.72,0),
            ("Painted steel",(.074,.080,.079),.62,.54),
            ("Pin metal",(.28,.29,.27),.47,.76),
            ("Boot rubber",(.033,.033,.031),.81,0),
        ):
            self.materials[finish]=mat_plain(model+" / "+finish,color,roughness,metallic)

    def material(self,finish):
        return self.materials[finish]


def remove_old_controls(model):
    if model not in ORIGINAL:
        return 0
    body,groups=old_pedal_faces(model)
    expected,materials=BLOCKS[model]
    assert set(groups)=={0,1,2} and all(len(group)==expected for group in groups.values()),groups
    for indices in groups.values():
        assert {body.material_slots[body.data.polygons[i].material_index].material.name for i in indices}==materials
    chosen={index for indices in groups.values() for index in indices}
    geo=bmesh.new()
    geo.from_mesh(body.data)
    geo.faces.ensure_lookup_table()
    bmesh.ops.delete(geo,geom=[geo.faces[i] for i in chosen],context="FACES")
    geo.to_mesh(body.data)
    geo.free()
    body.data.update()
    return len(chosen)


def recess_electric_cowl():
    pod=bpy.data.objects["Operator instrument pod"]
    assert pod.type=="MESH"
    bpy.ops.mesh.primitive_cube_add(size=1,location=(3.773,-.675,.807))
    cutter=bpy.context.object
    cutter.dimensions=(.830,.514,.566)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    radius=cutter.modifiers.new("Footwell tool radius","BEVEL")
    radius.width=.032
    radius.segments=5
    bpy.ops.object.modifier_apply(modifier=radius.name)
    bpy.context.view_layer.objects.active=pod
    recess=pod.modifiers.new("Driver footwell recess","BOOLEAN")
    recess.operation="DIFFERENCE"
    recess.solver="EXACT"
    recess.object=cutter
    original_counts=(len(pod.data.vertices),len(pod.data.polygons))
    bpy.ops.object.modifier_apply(modifier=recess.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    assert original_counts!=(len(pod.data.vertices),len(pod.data.polygons))
    eased=pod.modifiers.new("Molded footwell lip","BEVEL")
    eased.width=.007
    eased.segments=3
    eased.limit_method="ANGLE"
    bpy.context.view_layer.update()


def install_pedals(model):
    body=bpy.data.objects.get(ORIGINAL.get(model,{}).get("body","Operator instrument pod"))
    floor=FOOTWELL[model]["floor"]
    collection=add_collection("Driver foot controls")
    pieces=Pieces(collection,None,ControlFinishes(model))
    assemblies=[]
    for role,pad_xyz,pivot_xyz,size,tilt,travel in PEDALS[model]:
        pad=Vector(pad_xyz)
        pivot=Vector(pivot_xyz)
        joint=local_anchor(body,role+" pedal pivot",body.matrix_world.inverted()@pivot)
        joint["control"]=role
        joint["travel_degrees"]=travel
        joint["axis"]="Y in Blender / local axle in export"
        rotating=Matrix.Rotation(tilt,3,"Y")
        width,height=size
        def plate(label,offset,dimensions,finish,rounding):
            obj=pieces.box(role+" "+label,pad+rotating@Vector(offset),dimensions,finish,rounding)
            obj.rotation_euler.y=tilt
            bpy.context.view_layer.update()
            wire_parent(obj,joint)
            return obj

        is_throttle=role=="Accelerator"
        tread=plate("pedal pad",(0,0,0),(.016,width,height),"Tread rubber",.011)
        plate("backplate",(.012,0,0),(.010,width*.86,height*.94),"Painted steel",.006)
        ribs=8 if is_throttle else 5 if role=="Service brake" else 4
        for i in range(ribs):
            z=(i/(ribs-1)-.5)*height*.73
            plate(f"traction rib {i+1}",(-.0088,0,z),(.004,width*(.79 if i in (0,ribs-1) else .89),.006),
                  "Grip edges",.002)
        bend=Vector((pivot.x-.025,pivot.y,pad.z+(.004 if is_throttle else .037)))
        arm_start=pivot+Vector((-.003,0,.013 if is_throttle else -.013))
        arm_end=pad+rotating@Vector((.018,0,-.016 if is_throttle else -.008))
        for label,a,b in (("upper linkage",arm_start,bend),("lower linkage",bend,arm_end)):
            span=b-a
            obj=pieces.box(role+" "+label,(a+b)/2,(.026,.023,span.length+.011),"Painted steel",.006)
            obj.rotation_euler=span.to_track_quat("Z","Y").to_euler()
            bpy.context.view_layer.update()
            wire_parent(obj,joint)
        pin=pieces.tube(role+" transverse pin",[pivot+Vector((0,-.024,0)),pivot+Vector((0,.024,0))],.007,"Pin metal")
        wire_parent(pin,body)
        if is_throttle:
            mount=pieces.box(role+" floor hinge base",(pivot.x,pivot.y,floor+.009),(.081,.063,.019),"Painted steel",.009)
            wire_parent(mount,body)
            for yface in (-.020,.020):
                shoulder=pieces.box(role+" floor bracket",(pivot.x,pivot.y+yface,pivot.z-.003),
                                    (.042,.012,.028),"Boot rubber",.006)
                wire_parent(shoulder,body)
        else:
            scene=bpy.context.scene
            graph=bpy.context.evaluated_depsgraph_get()
            roof=ray(scene,graph,pivot+Vector((0,0,.027)),(0,0,1),.32)
            top=max(pivot.z+.023,roof["point_m"][2] if roof else pivot.z+.075)
            hang=pieces.box(role+" support casting",(pivot.x+.014,pivot.y,(top+pivot.z)/2),
                            (.039,.067,top-pivot.z+.008),"Painted steel",.007)
            wire_parent(hang,body)
            for lateral in (-.025,.025):
                cap=pieces.fastener(role+" pin retaining washer",pivot+Vector((0,lateral,0)),.008,"Y","Pin metal")
                wire_parent(cap,body)
        assemblies.append((joint,tread,travel))
    bpy.context.view_layer.update()
    return assemblies


def surface_tree(obj,graph,region=None):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    try:
        vertices=[evaluated.matrix_world@vertex.co for vertex in mesh.vertices]
        faces=[tuple(poly.vertices) for poly in mesh.polygons
               if region is None or all(max(vertices[i][axis] for i in poly.vertices)>=region[axis][0] and
                                        min(vertices[i][axis] for i in poly.vertices)<=region[axis][1] for axis in range(3))]
        return BVHTree.FromPolygons(vertices,faces) if faces else None
    finally:
        evaluated.to_mesh_clear()


def clearances(model,assemblies):
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    footwell=FOOTWELL[model]
    floor=footwell["floor"]
    region=((footwell["seat_x"]+.25,4.39),(footwell["seat_y"]-.26,footwell["seat_y"]+.23),(floor-.034,floor+.40))
    static=[]
    labels=tuple(joint["control"]+" " for joint,_,_ in assemblies)
    for obj in scene.objects:
        if obj.type!="MESH" or obj.name.startswith(labels):
            continue
        bound=extents([obj.matrix_world@Vector(point) for point in obj.bound_box])
        if any(a>region[i][1] or b<region[i][0] for i,(a,b) in enumerate(bound)):
            continue
        tree=surface_tree(obj,graph,region)
        if tree:
            static.append((obj.name,tree))
    result=[]
    for joint,pad,travel in assemblies:
        pedal=[]
        original_mode=joint.rotation_mode
        rest_rotation=joint.matrix_basis.to_quaternion()
        joint.rotation_mode="QUATERNION"
        for step in range(5):
            angle=travel*step/4
            joint.rotation_quaternion=rest_rotation@Quaternion((0,1,0),math.radians(angle))
            bpy.context.view_layer.update()
            vertex_box=extents([pad.matrix_world@Vector(point) for point in pad.bound_box])
            tree=surface_tree(pad,graph)
            hits=[name for name,fixture in static if tree.overlap(fixture)]
            pedal.append({"degrees":angle,"pad_bounds_m":vertex_box,"touches_existing_cabin_surfaces":hits,
                          "centre_x_m":round(sum(vertex_box[0])/2,6),
                          "lowest_pad_edge_above_deck_mm":round((vertex_box[2][0]-floor)*1000,1)})
        assert all(b["centre_x_m"]-a["centre_x_m"]>.001 for a,b in zip(pedal,pedal[1:])),(joint.name,pedal)
        joint.rotation_quaternion=rest_rotation
        if original_mode!="QUATERNION":
            joint.rotation_euler=rest_rotation.to_euler(original_mode)
            joint.rotation_mode=original_mode
        bpy.context.view_layer.update()
        forward_mm=round((pedal[-1]["centre_x_m"]-pedal[0]["centre_x_m"])*1000,1)
        result.append({"control":joint["control"],"pivot_m":[round(v,5) for v in joint.matrix_world.translation],
                       "full_press_forward_mm":forward_mm,"poses":pedal})
    gaps=[]
    for left,right in zip(result,result[1:]):
        gap=min(left_pose["pad_bounds_m"][1][0]-right_pose["pad_bounds_m"][1][1]
                for left_pose in left["poses"] for right_pose in right["poses"])
        gaps.append({"from":left["control"],"to":right["control"],"gap_mm":round(gap*1000,1)})
    base=bpy.data.objects["Accelerator floor hinge base"]
    lowest=min((base.matrix_world@Vector(v)).z for v in base.bound_box)
    point=base.matrix_world.translation
    heights=[]
    for dx,dy in ((0,0),(-.022,-.015),(-.022,.015),(.022,-.015),(.022,.015)):
        start=Vector((point.x+dx,point.y+dy,lowest+.016))
        contacts=[]
        for name,tree in static:
            hit,_,_,_=tree.ray_cast(start,Vector((0,0,-1)),.07)
            if hit is not None:
                contacts.append((hit.z,name))
        z,surface=max(contacts)
        heights.append({"gap_mm":round((lowest-z)*1000,3),"object":surface})
    assert all(abs(sample["gap_mm"])<3 for sample in heights),heights
    return {"pedals":result,"edge_gaps":gaps,"floor_bracket_contacts":heights,
            "objects_tested":[name for name,_ in static]}


def rollback(model):
    directory=OUTPUT/"rollback"/model
    for name in ("FactoryBus.blend","FactoryBus.glb","verification.json","parts/Body.glb"):
        target=directory/name
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/model/name,target)
    return directory


def install(model,check_only):
    existing=ROOT/model
    backup=rollback(model)
    open_scene(model,backup/"FactoryBus.blend")
    replaced=remove_old_controls(model)
    if model=="electric-ac":
        recess_electric_cowl()
    assemblies=install_pedals(model)
    proof=clearances(model,assemblies)
    json_receipt(OUTPUT/f"{model}-fit.json",proof)
    for row in proof["pedals"]:
        for pose in row["poses"]:
            assert not pose["touches_existing_cabin_surfaces"] and pose["lowest_pad_edge_above_deck_mm"]>5,(row["control"],pose)
    assert all(gap["gap_mm"]>=50 for gap in proof["edge_gaps"]),proof["edge_gaps"]
    print(model,"five measured sweep positions per pedal",proof["edge_gaps"],flush=True)
    if check_only:
        return
    mounts=summary(read_gaps(model,include_repairs=True))
    assert not mounts["unmeasured"] and not mounts["unsupported"]
    driver=driver_cushion_joint(model)
    assert driver["visible_gap_mm"] is not None and driver["visible_gap_mm"]<=8,driver
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(existing/"FactoryBus.blend"),compress=True)
    export(existing/"FactoryBus.glb",meshes(),True)
    clip_members(model)
    export(existing/"parts"/"Body.glb",[obj for obj in meshes() if not motion_parent(obj)])
    assert animation_values(existing/"FactoryBus.glb")==animation_values(backup/"FactoryBus.glb")
    full=glb(existing/"FactoryBus.glb")
    body=glb(existing/"parts"/"Body.glb")
    expected={pivot.name for pivot,_,_ in assemblies}|{pad.name for _,pad,_ in assemblies}
    for document in (full,body):
        assert expected<={node.get("name") for node in document["nodes"]}
    report=json.loads((backup/"verification.json").read_text(encoding="utf-8"))
    report["driver_controls_review"]=f"../driver-controls-review/{model}-result.json"
    report["glb_sha256"]=digest(existing/"FactoryBus.glb")
    report["body_sha256"]=digest(existing/"parts"/"Body.glb")
    report["triangles"]=count(full)["triangles"]
    json_receipt(existing/"verification.json",report)
    json_receipt(OUTPUT/f"{model}-result.json",{"model":model,"replaced_legacy_faces":replaced,
                "pedal_count":len(assemblies),"footwell_checks":proof,"triangle_count":report["triangles"],
                "animation_curve_samples_unchanged":True,"seat_mount_locations_preserved":mounts["tested_mounts"],
                "driver_seat_joint":driver,"glb_sha256":report["glb_sha256"],"body_sha256":report["body_sha256"]})


def verify_export(model):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/model/"FactoryBus.glb"
    import_glb(path,add_collection("Reimported export"))
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    assemblies=[]
    for role,_,pivot,_,_,travel in PEDALS[model]:
        joint=bpy.data.objects[role+" pedal pivot"]
        pad=bpy.data.objects[role+" pedal pad"]
        assert pad.parent==joint and (joint.matrix_world.translation-Vector(pivot)).length<.0001
        assert joint["control"]==role and joint["travel_degrees"]==travel
        joint.animation_data_clear()
        assemblies.append((joint,pad,travel))
    proof=clearances(model,assemblies)
    assert all(not pose["touches_existing_cabin_surfaces"] and pose["lowest_pad_edge_above_deck_mm"]>5
               for pedal in proof["pedals"] for pose in pedal["poses"]),proof
    assert all(gap["gap_mm"]>=50 for gap in proof["edge_gaps"]),proof
    json_receipt(OUTPUT/f"{model}-glb-check.json",proof)
    print(model,len(assemblies),"pedal controls fit after GLB reimport",flush=True)


def add_motion(model):
    current=ROOT/model
    scratch=OUTPUT/"motion-staging"/model
    scratch.mkdir(parents=True,exist_ok=True)
    open_scene(model)
    expected={}
    for role,_,_,_,_,travel in PEDALS[model]:
        pivot=bpy.data.objects[role+" pedal pivot"]
        name=role+" pedal press and return"
        key_rotation(pivot,1,((1,0),(10,travel),(16,travel),(27,0)))
        pivot.animation_data.action.name=name
        expected[name]=(pivot.name,travel)
    bpy.context.scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(scratch/"FactoryBus.blend"),compress=True)
    target=scratch/"FactoryBus.glb"
    export(target,meshes(),True)
    asset,members=clip_members(model,target)
    named={clip["name"] for clip in asset["animations"]}
    assert set(expected)<=named,(expected,named)
    old=animation_values(OUTPUT/"rollback"/model/"FactoryBus.glb")
    values=animation_values(target)
    assert all(values[key]==channel for key,channel in old.items())
    for name,(node,travel) in expected.items():
        times,rotations=values[name,node,"rotation"]
        assert len(times)>=4 and all(abs(a-b)<.00001 for a,b in zip(rotations[:4],rotations[-4:]))
        base=Quaternion((rotations[3],*rotations[:3]))
        angles=[math.degrees(base.rotation_difference(Quaternion((rotations[i+3],*rotations[i:i+3]))).angle)
                for i in range(0,len(rotations),4)]
        assert abs(max(angles)-abs(travel))<.10,(name,angles)
    (scratch/"FactoryBus.blend").replace(current/"FactoryBus.blend")
    target.replace(current/"FactoryBus.glb")
    receipt=json.loads((current/"verification.json").read_text(encoding="utf-8"))
    receipt["scene_clip_names"]=[clip["name"] for clip in asset["animations"]]
    receipt["animated_nodes"]=sorted(members)
    receipt["glb_sha256"]=digest(current/"FactoryBus.glb")
    json_receipt(current/"verification.json",receipt)
    result_path=OUTPUT/f"{model}-result.json"
    result=json.loads(result_path.read_text(encoding="utf-8"))
    result["glb_sha256"]=receipt["glb_sha256"]
    result["pedal_press_and_return_clips"]=list(expected)
    json_receipt(result_path,result)
    print(model,"verified staged pedal clips",list(expected),flush=True)


def find_footwell_view(model):
    open_scene(model)
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    sample=FOOTWELL[model]
    focus=Vector((PEDALS[model][0][1][0],sample["seat_y"],sample["floor"]+.125))
    preferred=focus+Vector((-.38,.0,.22))
    ranked=[]
    for ahead in range(8):
        for side in range(-5,8):
            for height in range(10):
                eye=focus+Vector((-.20-.045*ahead,side*.050,.05+.051*height))
                hits=[]
                for label,xyz,*_ in PEDALS[model]:
                    direction=Vector(xyz)-eye
                    target=ray(scene,graph,eye,direction,direction.length+.015)
                    hits.append(target and target["object"].startswith(label+" "))
                if all(hits):
                    ranked.append(((eye-preferred).length,[round(e,3) for e in eye]))
    print(model,"clear pad views",sorted(ranked)[:9],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["survey","before","after","compare","fit","install","verify","motion","viewpoints"])
    parser.add_argument("models",type=lambda value:value.split(","))
    parser.add_argument("--view",choices=["footwell","entrance"])
    options=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for model in options.models:
        if options.action=="survey":
            survey(model)
        elif options.action in {"fit","install"}:
            install(model,options.action=="fit")
        elif options.action=="verify":
            verify_export(model)
        elif options.action=="motion":
            add_motion(model)
        elif options.action=="viewpoints":
            find_footwell_view(model)
        elif options.action=="compare":
            for stage in ("before","after"):
                capture(model,stage,options.view)
        else:
            capture(model,options.action,options.view)
