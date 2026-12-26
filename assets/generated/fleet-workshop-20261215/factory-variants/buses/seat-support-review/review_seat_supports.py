"""Measure seat mounts on the three staged factory BEST buses."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


OUTPUT=Path(__file__).resolve().parent
ROOT=OUTPUT.parent
sys.path.insert(0,str(ROOT))
from build_factory_buses import export, json_receipt, meshes, studio
from rebuild_buses import Pieces
from review_factory_exports import motion_parent, clip_members
from verify_workshop import count, digest, glb
from workshop_buses import add_collection, area, import_glb


MIN_GAP=.008
FLOOR_BANDS={"classic-single":(.91,),"classic-double":(.78,2.77),"electric-ac":(.65,)}


def make_foot(name,x,y,bottom,deck,driver=False):
    return {"name":name,"position_m":[x,y,bottom],"deck_m":deck,"driver":driver}


def vintage_points(model):
    feet=[]
    if model=="classic-single":
        for row in (-1.53,-.64,.25,1.14,2.03,2.92,3.79):
            for center,width in ((-.84,.59),(.819,.652)):
                for sign in (-1,1):
                    side=center+sign*(width-.033)*.5
                    floor=1.05 if abs(row-2.96)<.46 and abs(side)>.79 else .902
                    for end in (-.144,.132):
                        feet.append(make_foot(f"Bench {row:g} {side:.3f} {end:.3f}",-row-end,-side,floor,.91))
        feet.append(make_foot("MUTP driver's pedestal",3.76,-.82,1.25-.332-.0115,.91,True))
        return feet
    for deck,rows,tables in (
        (.78,(-2.19,-1.28,-.37,.54,1.45,2.36),(-.905,.841)),
        (2.77,(-3.78,-2.91,-2.05,-1.18,-.31,.56,1.43,2.30,3.17),(-.871,.871)),
    ):
        for row in rows:
            for center in tables:
                if center>0 and row >= (.91 if deck==.78 else .23):
                    continue
                width=.86 if deck==.78 and center<0 else 1
                for side in (-1,1):
                    y=-(center+side*.296*width)
                    for end in (-.214,.190):
                        feet.append(make_foot(f"Deck {deck:g} bench {row:g} {y:.3f} {end:.3f}",-row-end,y,deck,deck))
    feet.append(make_foot("Double-decker driver's pedestal",3.36,-.610,.928-.144,.78,True))
    return feet


def electric_points():
    results=[]
    graph=bpy.context.evaluated_depsgraph_get()
    for obj in bpy.context.scene.objects:
        if not obj.name.startswith("Seat pedestal frame"):
            continue
        evaluated=obj.evaluated_get(graph)
        geometry=evaluated.to_mesh()
        points=[evaluated.matrix_world@vertex.co for vertex in geometry.vertices]
        evaluated.to_mesh_clear()
        mid=.5*(min(p.x for p in points)+max(p.x for p in points))
        for index,samples in enumerate(([v for v in points if v.x<=mid],[v for v in points if v.x>mid])):
            height=min(p.z for p in samples)
            lowest=[v for v in samples if v.z<height+.012]
            center=sum(lowest,Vector((0,0,0)))/len(lowest)
            results.append(make_foot(f"{obj.name} foot {index+1}",center.x,center.y,height,.65))
    driver=bpy.data.objects["Operator adjustable seat base"]
    points=[driver.matrix_world@Vector(v) for v in driver.bound_box]
    center=sum(points,Vector((0,0,0)))/len(points)
    results.append(make_foot("Electric operator adjustable seat base",center.x,center.y,
                             min(v.z for v in points),.65,True))
    return results


def is_floor(model,obj):
    if model=="electric-ac":
        return obj.name=="Low-floor chassis deck"
    body_name="BestBusBody" if model=="classic-single" else "BestDoubleDeckerBody"
    return obj.name==body_name


def structural_geometry(model,include_repairs):
    graph=bpy.context.evaluated_depsgraph_get()
    points=[]
    faces=[]
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH":
            continue
        housing=obj.name.startswith("Closed cabin housing")
        repair=obj.name.startswith(("Fitted mounting pedestal","Seat support extension","Supporting seat floor plate"))
        flooring=is_floor(model,obj)
        if not (housing or flooring or include_repairs and repair):
            continue
        evaluated=obj.evaluated_get(graph)
        source=evaluated.to_mesh()
        world=[evaluated.matrix_world@v.co for v in source.vertices]
        offset=len(points)
        for poly in source.polygons:
            if flooring and model!="electric-ac":
                vertex_z=[world[i].z for i in poly.vertices]
                if poly.area < .024 or not any(all(abs(z-band)<.026 for z in vertex_z) for band in FLOOR_BANDS[model]):
                    continue
            faces.append(tuple(i+offset for i in poly.vertices))
        points.extend(world)
        evaluated.to_mesh_clear()
    return BVHTree.FromPolygons(points,faces)


def read_gaps(model,include_repairs=False):
    structure=structural_geometry(model,include_repairs)
    feet=electric_points() if model=="electric-ac" else vintage_points(model)
    results=[]
    for sample in feet:
        x,y,z=sample["position_m"]
        hit,_,_,_=structure.ray_cast(Vector((x,y,z+.019)),Vector((0,0,-1)),.46)
        if hit is None and not include_repairs:
            # An existing mount can pass through a wheel housing. Check above the foot
            # to establish documented contact instead of treating that as a gap.
            upper,_,_,_=structure.ray_cast(Vector((x,y,z+.29)),Vector((0,0,-1)),.33)
            if upper is not None and upper.z>=z:
                hit=upper
        item=dict(sample)
        item["support_top_m"]=round(hit.z,5) if hit else None
        item["gap_mm"]=round((z-hit.z)*1000,2) if hit else None
        results.append(item)
    return results


def open_scene(model,path=None):
    bpy.ops.wm.open_mainfile(filepath=str(path or ROOT/model/"FactoryBus.blend"),load_ui=False)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def summary(feet):
    missing=[x["name"] for x in feet if x["gap_mm"] is None]
    unsupported=[x for x in feet if x["gap_mm"] is not None and x["gap_mm"]>MIN_GAP*1000]
    return {"tested_mounts":len(feet),"unmeasured":missing,"unsupported":unsupported,"mounts":feet}


def read_original(model):
    open_scene(model)
    result=summary(read_gaps(model))
    json_receipt(OUTPUT/f"{model}-before.json",result)
    print(model,result["tested_mounts"],"unmeasured",result["unmeasured"],
          "unsupported",[(x["name"],x["gap_mm"],[round(v,3) for v in x["position_m"]])
                         for x in result["unsupported"]],flush=True)


def driver_cushion_joint(model):
    probes={
        "classic-single":(3.76,-.82,1.180),
        "classic-double":(3.36,-.610,1.093),
        "electric-ac":(3.175,-.638,1.035),
    }
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    sample=Vector(probes[model])
    result=[]
    for direction in (-1,1):
        hit,p,normal,face,obj,_=scene.ray_cast(graph,sample,Vector((0,0,direction)),distance=.14)
        item=None
        if hit:
            evaluated=obj.evaluated_get(graph)
            material=evaluated.data.polygons[face].material_index
            item={"object":obj.name,"z_m":round(p.z,6),"material":obj.material_slots[material].material.name,
                  "normal_z":round(normal.z,2)}
        result.append(item)
    distance=round((result[1]["z_m"]-result[0]["z_m"])*1000,2) if all(result) else None
    genuine_gap=all(result) and result[0]["normal_z"]>.7 and result[1]["normal_z"]<-.7
    current={"sample_m":list(sample),"below":result[0],"above":result[1],
             "visible_gap_mm":distance if genuine_gap else 0 if distance is not None else None,
             "overlap_mm":distance if distance is not None and not genuine_gap else 0}
    mount=bpy.data.objects.get("Driver cushion slider mounting plate")
    if genuine_gap and mount is not None:
        tree=BVHTree.FromObject(mount,graph)
        inverse=mount.matrix_world.inverted_safe()
        lower=tree.ray_cast(inverse@(sample+Vector((0,0,-.075))),Vector((0,0,1)),.14)[0]
        upper=tree.ray_cast(inverse@(sample+Vector((0,0,.075))),Vector((0,0,-1)),.14)[0]
        if lower is not None and upper is not None:
            low=(mount.matrix_world@lower).z
            high=(mount.matrix_world@upper).z
            current["mount_extent_m"]=[round(low,6),round(high,6)]
            current["visible_gap_mm"]=round(1000*max(low-result[0]["z_m"],result[1]["z_m"]-high,0),3)
    return current


class SeatFinishes:
    def __init__(self, model):
        self.model=model

    def material(self, finish):
        return bpy.data.materials[f"{self.model} / {finish}"]


def mount_parts(model,feet,driver_joint=None):
    body=bpy.data.objects["Body pivot"]
    group=add_collection("Seat mount repairs")
    parts=Pieces(group,body,SeatFinishes(model))
    revisions=[]
    for foot in feet:
        x,y,seat_bottom=foot["position_m"]
        floor=foot["support_top_m"]
        height=seat_bottom-floor
        course_z=(floor+seat_bottom)*.5
        finish="green enamel" if model=="classic-single" else "pressed steel"
        if foot["driver"]:
            part=parts.box("Fitted mounting pedestal - driver suspension",
                           (x,y,course_z),(.268,.269,height+.020),"black grip",.023)
            parts.box("Supporting seat floor plate - driver",(x,y,floor+.006),(.354,.343,.025),"pressed steel",.010)
            for side in(-1,1):
                parts.box("Operator seat slider mounting rail",(x,y+side*.142,seat_bottom+.006),
                          (.329,.036,.023),"pressed steel",.006)
        elif model=="classic-single":
            part=parts.box("Seat support extension - period pressed riser",(x,y,course_z),
                           (.045,.050,height+.014),finish,.006)
            parts.box("Supporting seat floor plate - period frame",(x,y,floor+.002),(.082,.070,.012),finish,.005)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.028,depth=height+.015,location=(x,y,course_z))
            part=parts.add(bpy.context.object,"Seat support extension - fitted pedestal sleeve",finish)
            bevel=part.modifiers.new("Turned sleeve edge","BEVEL")
            bevel.width=.003
            bevel.segments=3
            parts.box("Supporting seat floor plate - steel pedestal",(x,y,floor+.003),(.081,.072,.014),"black grip",.007)
        part["seat_contact"]=foot["name"]
        part["prior_gap_mm"]=foot["gap_mm"]
        revisions.append({"mount":foot["name"],"prior_gap_mm":foot["gap_mm"],"part":part.name})
    if driver_joint and driver_joint["visible_gap_mm"]>MIN_GAP*1000:
        x,y,_=driver_joint["sample_m"]
        low=driver_joint["below"]["z_m"]
        high=driver_joint["above"]["z_m"]
        z=(low+high)*.5
        boss=parts.box("Driver cushion slider mounting plate",(x,y,z),(.233,.188,high-low+.014),"pressed steel",.006)
        for side in (-1,1):
            parts.box("Classic driver seat slider rail",(x,y+side*.106,z),(.294,.033,high-low+.012),"black grip",.005)
        revisions.append({"mount":"Single-decker driver cushion-to-pedestal joint",
                          "prior_gap_mm":driver_joint["visible_gap_mm"],"part":boss.name})
    bpy.context.view_layer.update()
    return revisions


def save_rollback(model):
    old=ROOT/model
    backup=OUTPUT/"rollback"/model
    for name in ("FactoryBus.blend","FactoryBus.glb","verification.json","parts/Body.glb"):
        src=old/name
        target=backup/name
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():
            shutil.copy2(src,target)
    return backup


def animation_values(path):
    metadata=glb(path)
    blob=path.read_bytes()
    json_size=struct.unpack_from("<I",blob,12)[0]
    binary=28+json_size
    def data(index):
        accessor=metadata["accessors"][index]
        view=metadata["bufferViews"][accessor["bufferView"]]
        length={"SCALAR":1,"VEC3":3,"VEC4":4}[accessor["type"]]
        assert accessor["componentType"]==5126
        return struct.unpack_from(f"<{length*accessor['count']}f",blob,binary+view.get("byteOffset",0)+accessor.get("byteOffset",0))
    output={}
    for clip in metadata["animations"]:
        for channel in clip["channels"]:
            node=metadata["nodes"][channel["target"]["node"]]
            sampler=clip["samplers"][channel["sampler"]]
            output[clip["name"],node["name"],channel["target"]["path"]]=(data(sampler["input"]),data(sampler["output"]))
    return output


VIEWS={
    "classic-single":{"rear-bench":((-1.93,.12,1.38),(-2.94,.96,1.08),39),
                      "driver-slider":((3.46,-.23,1.28),(3.74,-.814,1.165),43)},
    "classic-double":{"lower-bench":((1.31,.14,1.25),(2.12,.87,.93),36)},
    "electric-ac":{"passenger-mounts":((-.02,.14,1.13),(-.44,.78,.74),38),
                   "driver-plinth":((2.91,.14,1.20),(3.18,-.63,.84),41)}
}


def capture(model,stage,path=None):
    open_scene(model,path)
    frame_result=OUTPUT/"photos"/model
    frame_result.mkdir(parents=True,exist_ok=True)
    scene,camera,bounce=studio()
    scene.render.threads=2
    scene.cycles.samples=5
    scene.render.resolution_x=780
    scene.render.resolution_y=510
    for light in bounce:
        light.hide_render=True
    for name,(eye,target,lens) in VIEWS[model].items():
        camera.location=eye
        camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens=lens
        camera.data.clip_start=.030
        fill=area("Seat mount work light",(eye[0]-.34,eye[1]+.16,eye[2]+.39),target,
                  48,.46,(.96,.97,1.0),camera.users_collection[0])
        scene.render.filepath=str(frame_result/f"{stage}-{name}.png")
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(fill,do_unlink=True)


def install(model):
    old=ROOT/model
    before=json.loads((OUTPUT/f"{model}-before.json").read_text(encoding="utf-8"))
    if before["unmeasured"]:
        raise ValueError("Check unmeasured mounting locations before editing")
    if not before["unsupported"]:
        event={"model":model,"geometry_changed":False,"before":before,"after":before}
        json_receipt(OUTPUT/f"{model}-result.json",event)
        return
    backup=save_rollback(model)
    open_scene(model,backup/"FactoryBus.blend")
    original_joint=driver_cushion_joint(model)
    changes=mount_parts(model,before["unsupported"],original_joint)
    after=summary(read_gaps(model,include_repairs=True))
    assert not after["unsupported"] and not after["unmeasured"],after
    new_joint=driver_cushion_joint(model)
    assert new_joint["visible_gap_mm"] is not None and new_joint["visible_gap_mm"]<=MIN_GAP*1000,new_joint
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(old/"FactoryBus.blend"),compress=True)
    export(old/"FactoryBus.glb",meshes(),True)
    clip_members(model)
    export(old/"parts"/"Body.glb",[obj for obj in meshes() if not motion_parent(obj)])
    assert animation_values(old/"FactoryBus.glb")==animation_values(backup/"FactoryBus.glb")
    raw=glb(old/"FactoryBus.glb")
    body=glb(old/"parts"/"Body.glb")
    for item in changes:
        assert all(any(node.get("name")==item["part"] for node in scene["nodes"]) for scene in (raw,body)),item
    notes=json.loads((backup/"verification.json").read_text(encoding="utf-8"))
    notes["seat_mount_review"]=f"../seat-support-review/{model}-result.json"
    notes["glb_sha256"]=digest(old/"FactoryBus.glb")
    notes["body_sha256"]=digest(old/"parts"/"Body.glb")
    notes["triangles"]=count(raw)["triangles"]
    json_receipt(old/"verification.json",notes)
    json_receipt(OUTPUT/f"{model}-result.json",{"model":model,"geometry_changed":True,
                 "before":before,"after":after,"driver_joint_before":original_joint,
                 "driver_joint_after":new_joint,"repaired":changes,"triangles":notes["triangles"],
                 "animation_curves_preserved":True,"glb_sha256":notes["glb_sha256"],"body_sha256":notes["body_sha256"]})
    print(model,len(changes),"repaired mounts",notes["triangles"],"triangles",flush=True)


def verify_glb(model):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/model/"FactoryBus.glb"
    import_glb(path,add_collection("Reimported final GLB"))
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    report=summary(read_gaps(model,include_repairs=True))
    assert not report["unsupported"] and not report["unmeasured"],report
    report["driver_cushion_joint"]=driver_cushion_joint(model)
    assert report["driver_cushion_joint"]["visible_gap_mm"] is not None and report["driver_cushion_joint"]["visible_gap_mm"]<=MIN_GAP*1000
    json_receipt(OUTPUT/f"{model}-glb-check.json",report)
    print(model,"reimported GLB supports",report["tested_mounts"],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["survey","install","before-photos","after-photos","verify","driver-joints"])
    parser.add_argument("models",type=lambda value:value.split(","))
    opts=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for kind in opts.models:
        if opts.action=="survey":
            read_original(kind)
        elif opts.action=="install":
            install(kind)
        elif opts.action=="verify":
            verify_glb(kind)
        elif opts.action=="driver-joints":
            backup=OUTPUT/"rollback"/kind/"FactoryBus.blend"
            open_scene(kind,backup if backup.exists() else None)
            joint=driver_cushion_joint(kind)
            json_receipt(OUTPUT/f"{kind}-driver-joint-before.json",joint)
            print(kind,json.dumps(joint),flush=True)
        else:
            before=opts.action=="before-photos"
            backup=OUTPUT/"rollback"/kind/"FactoryBus.blend"
            capture(kind,"before" if before else "after",backup if before and backup.exists() else None)
