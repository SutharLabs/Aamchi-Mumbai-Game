"""Measure floor and seat contact in the refined Maruti cabin assemblies and add support where absent."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parent
CARS=ROOT.parent
sys.path.insert(0,str(CARS))
import car_workshop

MODELS=("ertiga-tour-m","wagonr-taxi")
PART_GROUP="Seat rails and floor attachments"


def hash_file(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()


def mesh_tree(objects, predicate):
    points=[]
    faces=[]
    for obj in objects:
        mesh=obj.data
        transform=obj.matrix_world
        old=[transform @ v.co for v in mesh.vertices]
        offset=len(points)
        points.extend(old)
        mesh.calc_loop_triangles()
        for triangle in mesh.loop_triangles:
            mat=mesh.materials[triangle.material_index].name if len(mesh.materials) else ""
            triangle_points=[old[i] for i in triangle.vertices]
            center=sum(triangle_points,Vector())/3
            if predicate(mat,center,triangle_points):
                faces.append(tuple(offset+i for i in triangle.vertices))
    if not faces:
        raise ValueError("No surfaces available for seat mounting probe.")
    return BVHTree.FromPolygons(points,faces,all_triangles=True)


def ray(tree,x,y,z,direction,length):
    hit,_,_,_=tree.ray_cast(Vector((x,y,z)),Vector((0,0,direction)),length)
    return hit.z if hit is not None else None


def stock_geometry(slug):
    src=CARS/"mechanisms-ertiga-wagonr"/slug/"Mechanisms.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    meshes=[obj for obj in scene.objects if obj.type=="MESH" and obj.parent is None]
    return src, scene, meshes


def test_positions(slug):
    if slug=="ertiga-tour-m":
        for index, (row,seat,ys,xs,lower) in enumerate((
          ("Front","driver",(-.506,-.235),(.010,.268),.430),
          ("Front","passenger",(.235,.506),(.010,.268),.430),
          ("Middle","right split",(-.609,-.317),(-.894,-.645),.479),
          ("Middle","left split",(-.043,.476),(-.894,-.645),.479),
          ("Third","right seat",(-.425,-.213),(-1.547,-1.314),.462),
          ("Third","left seat",(.213,.425),(-1.547,-1.314),.462),
        )):
            for y in ys:
                for x in xs:
                    yield row,seat,x,y,lower
    else:
        for name, ys in (("driver",(-.511,-.189)),("passenger",(.189,.511))):
            for y in ys:
                for x in (-.158,.104):
                    yield "Front",name,x,y,.770
        for y in (-.493,.493):
            for x in (-1.134,-.895):
                yield "Rear","bench",x,y,.750


def material(name, color, metal, roughness):
    item=bpy.data.materials.new(name)
    item.use_nodes=True
    p=item.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Metallic"].default_value=metal
    p.inputs["Roughness"].default_value=roughness
    return item


def move_to(obj, group):
    for collection in list(obj.users_collection):
        collection.objects.unlink(obj)
    group.objects.link(obj)


def box(name, xyz, xyz_size, finish, group, bevel=.003):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz)
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=xyz_size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(finish)
    move_to(obj,group)
    rounded=obj.modifiers.new("Stamped edge radius","BEVEL")
    rounded.width=bevel
    rounded.segments=3
    normal=obj.modifiers.new("Panel normal balance","WEIGHTED_NORMAL")
    normal.keep_sharp=True
    return obj


def bolt(name, x,y,z, finish, group):
    bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.007,depth=.006,location=(x,y,z))
    obj=bpy.context.object
    obj.name=name
    obj.data.materials.append(finish)
    move_to(obj,group)
    return obj


def floor_finish(slug, mat, center, vertices):
    z=center.z
    if slug=="ertiga-tour-m":
        return "InteriorRubberAndCarpet" in mat and .275<z<.365
    return mat.endswith("_05") and .48<z<.716


def probe(slug, meshes):
    carpet=mesh_tree(meshes,lambda mat,c,verts:floor_finish(slug,mat,c,verts))
    results=[]
    for row,seat,x,y,expected in test_positions(slug):
        foot=ray(carpet,x,y,1.0,-1,1.0)
        if foot is None:
            raise ValueError(f"No cabin floor below {slug} {row} {seat} {x}, {y}")
        if slug=="ertiga-tour-m":
            kinds=("DarkWindowTrimAndGrille","CabinCharcoal","BrushedAndStamped",
                   "DarkGreySeatFabric","WarmBeige")
        else:
            kinds=("Hatchback_Finish",)
        band=mesh_tree(meshes,lambda mat,c,vs:any(k in mat for k in kinds)
             and expected-.029 < c.z < expected+.09 and abs(c.x-x)<.38 and abs(c.y-y)<.35)
        probe_from=.756 if slug=="wagonr-taxi" and row=="Front" else expected-.022
        seat_z=ray(band,x,y,probe_from,1,.135)
        if seat_z is None:
            # At a rolled-over shell edge, look slightly toward the middle of the seat.
            direction=1 if y<0 else -1
            moved_y=y+direction*.011
            seat_z=ray(band,x,moved_y,probe_from,1,.135)
            if seat_z is None:
                raise ValueError(f"No verified seat underside below {slug} {row} {seat} {x}, {y}")
            y=moved_y
        if not (.025 < seat_z-foot < .325):
            raise ValueError(f"Unexpected contact distance for {slug} {row} {seat}: {seat_z-foot}")
        results.append({"row":row,"seat":seat,"x_m":x,"y_m":y,"floor_z_m":foot,
                        "underside_z_m":seat_z,"baseline_floor_to_underside_mm":round((seat_z-foot)*1000,1)})
        if slug=="wagonr-taxi" and row=="Front":
            # The earlier front runner and foot already occupy part of this interval.
            supports=mesh_tree(meshes,lambda mat,c,vs:"Hatchback_Finish" in mat
                and .552<c.z<seat_z-.006 and abs(c.x-x)<.35 and abs(c.y-y)<.15)
            raised=ray(supports,x,y,seat_z-.005,-1,seat_z-foot-.007)
            seated=ray(supports,x,y,foot+.001,1,seat_z-foot-.007)
            results[-1]["previous_runner_to_seat_mm"]=round((seat_z-raised)*1000,1) if raised is not None else None
            results[-1]["previous_runner_to_floor_mm"]=round((seated-foot)*1000,1) if seated is not None else None
    return results


def build_mounts(slug, positions, group):
    enamel=material("Black e-coated seat bracket",(.024,.026,.029),.37,.58)
    zinc=material("Zinc seat anchor heads",(.225,.235,.245),.53,.48)
    slide=material("Low-sheen slide channel",(.049,.053,.057),.56,.47)
    for index,pos in enumerate(positions,1):
        x,y=pos["x_m"],pos["y_m"]
        lo,hi=pos["floor_z_m"],pos["underside_z_m"]
        name=f'{pos["row"]} {pos["seat"]} mount {index:02d}'
        floor_plate=box(name+" | floor flange",(x,y,lo+.003),(.074,.056,.010),enamel,group)
        core=box(name+" | reinforced foot",(x,y,(lo+hi)/2),(.046,.035,hi-lo+.004),enamel,group)
        top=box(name+" | upper mounting face",(x,y,hi-.002),(.061,.047,.011),enamel,group)
        box(name+" | stiffening side rib",(x+.012,y+.013,lo+(hi-lo)*.46),(.014,.007,(hi-lo)*.75),
            enamel,group)
        bolt(name+" | floor fixing",x+.028,y,lo+.008,zinc,group)
        for obj in (floor_plate,core,top):
            obj["seat_row"]=pos["row"]
        bpy.context.view_layer.update()
        floor_attachment=min((floor_plate.matrix_world @ v.co).z for v in floor_plate.data.vertices)
        seat_attachment=max((top.matrix_world @ v.co).z for v in top.data.vertices)
        if floor_attachment>=lo or seat_attachment<=hi:
            raise ValueError(f"Mount {name} does not reach the measured surfaces.")
        pos["floor_overlap_mm"]=round((lo-floor_attachment)*1000,3)
        pos["seat_overlap_mm"]=round((seat_attachment-hi)*1000,3)
    if slug=="ertiga-tour-m":
        for row,seat in sorted({(p["row"],p["seat"]) for p in positions if p["row"]!="Third"}):
            chosen=[p for p in positions if (p["row"],p["seat"])==(row,seat)]
            for y in sorted({p["y_m"] for p in chosen}):
                group_points=[p for p in chosen if abs(p["y_m"]-y)<.019]
                if len(group_points)<2:
                    continue
                start,end=sorted(group_points,key=lambda p:p["x_m"])[::len(group_points)-1]
                elevation=min(start["underside_z_m"],end["underside_z_m"])-.012
                box(f"{row} {seat} | formed slide guide",((start["x_m"]+end["x_m"])/2,y,elevation),
                    (end["x_m"]-start["x_m"]+.053,.035,.021),slide,group)
    return list(group.objects)


def exports(slug,folder,scene,new):
    bpy.context.preferences.filepaths.save_version=0
    for ob in scene.objects:
        ob.select_set(False)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"SeatMounts.blend"),compress=True)
    for ob in scene.objects:
        ob.select_set(ob.type in {"MESH","EMPTY"})
    bpy.ops.export_scene.gltf(filepath=str(folder/"SeatMounts.glb"),export_format="GLB",
        use_selection=True,export_apply=True,export_animations=True,export_animation_mode="SCENE")
    for ob in scene.objects:
        ob.select_set(False)
    for ob in new:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder/"SeatMountsParts.glb"),export_format="GLB",
        use_selection=True,export_apply=True,export_animations=False)


def run(slug):
    folder=ROOT/slug
    folder.mkdir(exist_ok=True)
    source,scene,meshes=stock_geometry(slug)
    measurements=probe(slug,meshes)
    group=bpy.data.collections.new(PART_GROUP)
    scene.collection.children.link(group)
    new=build_mounts(slug,measurements,group)
    bpy.context.view_layer.update()
    before=car_workshop.triangles([obj for obj in scene.objects if obj not in new])
    totals=car_workshop.triangles(list(scene.objects))
    exports(slug,folder,scene,new)
    (folder/"mount-verification.json").write_text(json.dumps({
        "source":str(source),"source_sha256":hash_file(source),"model":slug,
        "baseline_triangles":before,"output_triangles":totals,"added_mounts":len(measurements),
        "mount_sites":measurements,
        "previous_art_and_animation":"Inherited all source objects and animation data. Added one fixed cabin collection.",
        "source_precision":"Floor and underside heights measured from the workspace body. Bracket shapes are model-scale interpretations.",
        "revised_glb_sha256":hash_file(folder/"SeatMounts.glb"),
    },indent=2)+"\n",encoding="utf-8")
    print(f"{slug} {len(measurements)} measured mounting sites, {before} -> {totals} triangles",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--model",choices=MODELS)
    config=ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if config.model not in (None,model):
            continue
        run(model)
