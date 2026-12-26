"""Measure tyre intrusion and build fixed coach wheel housings in workshop copies."""
import argparse
import json
import math
from pathlib import Path
import shutil
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


OUTPUT = Path(__file__).resolve().parent
BASELINE = OUTPUT.parents[1] / "buses"
sys.path.insert(0, str(BASELINE))
from rebuild_buses import Finishes, PALETTE, Pieces, export_glb
from workshop_buses import MODELS, area, studio


FLOOR_HINT = {"classic-single": .81, "classic-double": .78, "electric-ac": .32}
FINAL_STAGE = OUTPUT / "10-final-seams"
INSIDE_SIDE_WALL = 1.22
TYRE_TRAVEL = .035
RUBBER_CLEARANCE = .012


def rounded(value):
    return round(value, 5)


def write_report(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def model_path(model):
    return BASELINE / model / f"{Path(MODELS[model][1]).stem}-workshop.blend"


def output_dir(model, final):
    return (FINAL_STAGE if final else OUTPUT) / model


def open_model(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    bpy.context.view_layer.update()


def scene_meshes():
    return [o for o in bpy.context.scene.objects if o.type in {"MESH", "EMPTY"}]


def axle_anchors():
    return sorted((o for o in bpy.context.scene.objects
                   if o.type == "EMPTY" and "wheel" in o.name.lower() and o.name.endswith(" pivot")),
                  key=lambda o: o.name)


def deck_height(model):
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    hint = FLOOR_HINT[model]
    samples = []
    for x in (-3.5, -2.8, -1.1, 0, 1.1, 2.4, 3.1):
        for y in (-.24, 0, .24):
            origin = Vector((x, y, hint + .31))
            hit, position, normal, _, obj, _ = scene.ray_cast(graph, origin, Vector((0,0,-1)), distance=.66)
            if hit and normal.z > .9:
                samples.append((x, y, round(position.z, 3), obj.name))
    if not samples:
        raise ValueError(f"Cabin floor could not be located for {model}")
    common = max(set(z for _,_,z,_ in samples), key=lambda z: sum(q[2]==z for q in samples))
    return common, samples


def tyre_points(anchor, steering=False):
    graph = bpy.context.evaluated_depsgraph_get()
    geometry = []
    for obj in anchor.children_recursive:
        if obj.type != "MESH" or "valve" in obj.name.lower():
            continue
        source = obj.evaluated_get(graph)
        mesh = source.to_mesh()
        geometry.extend(source.matrix_world @ v.co for v in mesh.vertices)
        source.to_mesh_clear()
    if not geometry:
        raise ValueError(f"Missing wheel geometry under {anchor.name}")
    if steering:
        pivot = anchor.matrix_world.translation
        parked = tuple(geometry)
        for degrees in (-32, -16, 16, 32):
            rotation = Matrix.Rotation(math.radians(degrees), 3, "Z")
            geometry.extend(pivot + rotation @ (point - pivot) for point in parked)
    return geometry


def cabin_sweep(anchor, floor, steering=False, travel=0.0):
    side = 1 if anchor.matrix_world.translation.y > 0 else -1
    points = tyre_points(anchor, steering)
    return [(p.x, side * p.y, p.z + travel) for p in points
            if (0 < side * p.y <= INSIDE_SIDE_WALL and p.z + travel >= floor - .008)]


def extents(points):
    if not points:
        return None
    return [[rounded(fn(p[i] for p in points)) for fn in (min,max)] for i in range(3)]


def survey(model, run):
    open_model(model_path(model))
    floor, samples = deck_height(model)
    wheels = []
    for anchor in axle_anchors():
        static = cabin_sweep(anchor, floor)
        moving = cabin_sweep(anchor, floor, "front" in anchor.name.lower(), TYRE_TRAVEL)
        wheels.append({"part": anchor.name, "local_pivot_m": list(map(rounded,anchor.location)),
                       "parked_above_floor": extents(static),
                       "with_steering_and_suspension_margin": extents(moving)})
    if len(wheels) != 4:
        raise ValueError(f"Expected four wheel groups for {model}, found {len(wheels)}")
    report = {"source": str(model_path(model)), "cabin_floor_m": floor, "floor_samples": samples,
              "axes": "+X forward, +Z up, lateral magnitudes from aisle centre",
              "wheels": wheels}
    write_report(OUTPUT / run / f"{model}.json", report)
    for wheel in wheels:
        print(model, wheel["part"], floor, wheel["parked_above_floor"],
              wheel["with_steering_and_suspension_margin"], flush=True)
    return report


COVER_FINISH = {
    "classic-single": "green enamel",
    "classic-double": "green enamel",
    "electric-ac": "sky liner",
}


def moulded_housing(name, floor, bounds, side, parent, finish, wall_y=1.228):
    x0, x1 = bounds[0]
    aisle_y = bounds[1][0] - .020
    cap = bounds[2][1] + .018
    seam = floor - .018
    lip = min(.030, (cap-seam)*.17)
    profile = [
        (x0-.061,seam), (x0-.048,cap-lip), (x0-.030,cap-.005),
        (x0-.013,cap), (x1+.013,cap), (x1+.030,cap-.005),
        (x1+.048,cap-lip), (x1+.061,seam),
    ]
    points = []
    for x, z in profile:
        points.extend(((x,side*aisle_y,seam), (x,side*aisle_y,z),(x,side*wall_y,z)))
    faces = []
    for i in range(0,len(points)-3,3):
        if i==0:
            faces.extend(((i,i+4,i+3),(i+1,i+2,i+5,i+4)))
        elif i==len(points)-6:
            faces.extend(((i,i+1,i+3),(i+1,i+2,i+5,i+4)))
        else:
            faces.extend(((i,i+1,i+4,i+3),(i+1,i+2,i+5,i+4)))
    # The two lip points share the same floor vertex at each end.
    mapping = {1:0,len(points)-2:len(points)-3}
    faces = [tuple(mapping.get(i,i) for i in face) for face in faces]
    if side < 0:
        faces = [tuple(reversed(f)) for f in faces]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="Fleet housing paint")
    for face in mesh.polygons:
        for li in face.loop_indices:
            pos = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = ((pos.x-x0+.061)/(x1-x0+.122), (abs(pos.y)-aisle_y+pos.z-seam)/1.2)
    obj = bpy.data.objects.new(name,mesh)
    parent.users_collection[0].objects.link(obj)
    obj.parent = parent
    mesh.materials.append(finish)
    thickness = obj.modifiers.new("8 mm formed solid panel","SOLIDIFY")
    thickness.thickness = .008
    thickness.offset = -.3
    thickness.use_even_offset = True
    bevel = obj.modifiers.new("Rounded moulded seams","BEVEL")
    bevel.width = .012
    bevel.segments = 4
    smoothing = obj.modifiers.new("Formed panel highlight normals","WEIGHTED_NORMAL")
    smoothing.keep_sharp = True
    obj["cabin_side"] = side
    obj["above_floor_envelope"] = [x0,x1,aisle_y,wall_y,seam,cap]
    return {"object": obj.name, "aisle_edge_m": rounded(aisle_y), "extent_x_m": [rounded(x0-.061),rounded(x1+.061)],
            "top_m": rounded(cap), "start_m": rounded(seam), "side": side}


def trim_old_arches(model, floor):
    suffixes = {"classic-single":("_40","_49"),"classic-double":("_21",),"electric-ac":()}
    centers = [a.matrix_world.translation.x for a in axle_anchors()]
    removed = []
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH" or has_moving_parent(obj):
            continue
        if model=="electric-ac":
            if not obj.name.startswith("Inner wheel-well return"):
                continue
            slots={p.material_index for p in obj.data.polygons}
        else:
            slots={i for i,m in enumerate(obj.material_slots) if m.material and m.material.name.endswith(suffixes[model])}
        if not slots:
            continue
        if obj.data.users>1:
            obj.data=obj.data.copy()
        world=obj.matrix_world.copy()
        inverse=world.inverted_safe()
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)

        def in_arch(face):
            if face.material_index not in slots:
                return False
            pts=[world@v.co for v in face.verts]
            return (min(p.z for p in pts)<1.125 and max(p.z for p in pts)>floor-.02
                    and max(abs(p.y) for p in pts)>.58
                    and any(min(abs(p.x-x) for p in pts)<.64 for x in centers))

        outer=1.218 if model!="electric-ac" else 1.236
        for coordinate, normal in (((0,outer,0),(0,1,0)),((0,-outer,0),(0,1,0)),((0,0,floor-.014),(0,0,1))):
            faces=[f for f in mesh.faces if in_arch(f)]
            verts={v for f in faces for v in f.verts}
            edges={e for f in faces for e in f.edges}
            if faces:
                transformed_normal=(world.to_3x3().transposed()@Vector(normal)).normalized()
                bmesh.ops.bisect_plane(mesh,geom=[*verts,*edges,*faces],dist=.00005,
                                      plane_co=inverse@Vector(coordinate),plane_no=transformed_normal)
        discard=[]
        for face in mesh.faces:
            if not in_arch(face):
                continue
            pts=[world@v.co for v in face.verts]
            center=sum(pts,Vector((0,0,0)))/len(pts)
            if abs(center.y)<outer and center.z>=floor-.0141:
                discard.append(face)
        removed.append({"object":obj.name,"removed_interior_faces":len(discard),
                        "preserved_original_wheel_lip_beyond_lateral_m":outer})
        bmesh.ops.delete(mesh,geom=discard,context="FACES")
        mesh.to_mesh(obj.data)
        mesh.free()
        obj.data.update()
    return removed


def electric_seating(housings):
    seat_parts = ("Injection moulded seat pan","Seamed woven seat","Curved polypropylene seat back",
                  "Wear strip on upper grab edge","Seat pedestal frame")
    report = []
    details = [o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith(seat_parts)]
    for row in (-3.60,-2.75,2.30):
        group = [o for o in details if abs(sum((o.matrix_world@Vector(p)).x for p in o.bound_box)/8-row)<.32]
        if row==-3.60:
            for o in group:
                o.location.x -= .10
            report.append({"row_m":row,"adjustment_x_m":-.10,"objects":len(group)})
            continue
        cap = max(h["top_m"] for h in housings if h["extent_x_m"][0]<row<h["extent_x_m"][1])
        lift = cap+.021-(.775-.053)
        for o in group:
            if o.name.startswith("Seat pedestal frame"):
                for vertex in o.data.vertices:
                    vertex.co.z = cap - .006 + (vertex.co.z - .36) * .11
            else:
                o.location.z += lift
        report.append({"row_m":row,"lift_m":rounded(lift),"objects":len(group)})
    return report


def has_moving_parent(obj):
    while obj is not None:
        if "original_pivot_unreal_cm" in obj:
            return True
        obj = obj.parent
    return False


def prepare(model, run, final=False):
    open_model(model_path(model))
    floor, _ = deck_height(model)
    parent = bpy.data.objects["Body pivot"]
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("Enclosed twin-tyre housing", "Ribbed wheel housing top plate")):
            bpy.data.objects.remove(obj, do_unlink=True)
    result = output_dir(model,final)
    result.mkdir(parents=True,exist_ok=True)
    if final and model=="electric-ac":
        PALETTE["graphite wheel plinth"]=((.145,.153,.159),.61,.05,
                                       [(.35,.10,.38,.13,-.12),(.59,.72,.24,.20,.095)])
        finishes=Finishes(model,result/"Painted finishes")
        material=finishes.material("graphite wheel plinth")
        gaskets=Pieces(parent.users_collection[0],parent,finishes)
    else:
        material = bpy.data.materials[f"{model} / {COVER_FINISH[model]}"]
        gaskets=None
    trimmed = trim_old_arches(model,floor) if final else []
    bpy.context.view_layer.update()
    reports = []
    for anchor in axle_anchors():
        side = 1 if anchor.matrix_world.translation.y > 0 else -1
        swept = extents(cabin_sweep(anchor,floor,"front" in anchor.name.lower(),TYRE_TRAVEL))
        if swept:
            state = moulded_housing(f"Closed cabin housing - {anchor.name.removesuffix(' pivot')}",floor,swept,side,parent,material,
                                    wall_y=1.255 if final else 1.228)
            state["wheel"] = anchor.name
            if gaskets:
                x_low,x_high=swept[0]
                overlaps=[]
                for x in (x_low-.044, x_high+.044):
                    return_strip=gaskets.box("Outer corner wheel housing seal",
                                            (x,side*1.253,floor+.198),(.060,.034,.420),
                                            "black grip",.009)
                    return_strip["wheel_housing"]=state["object"]
                    overlaps.append({"x_m":rounded(x),"tyre_sweep_longitudinal_margin_m":.014})
                state["seam_returns"]=overlaps
            reports.append(state)
    seating = electric_seating(reports) if model=="electric-ac" else []
    bpy.context.view_layer.update()
    aisle = min(h["aisle_edge_m"] for h in reports if h["side"]>0)+min(h["aisle_edge_m"] for h in reports if h["side"]<0)
    parts = result/"parts"
    parts.mkdir(parents=True,exist_ok=True)
    base = [o for o in scene_meshes() if not has_moving_parent(o)]
    export_glb(parts/"Body.glb",base)
    for p in (BASELINE/model/"revised-parts").glob("*.glb"):
        if p.name!="Body.glb":
            shutil.copy2(p,parts/p.name)
    export_glb(result/"WheelHousings.glb",scene_meshes())
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(result/"WheelHousings.blend"), compress=True)
    report = {"model":model,"stage":run,"floor_m":floor,"minimum_aisle_between_covers_m":rounded(aisle),
              "housings":reports,"seat_adjustments":seating,"trimmed_interior_liners":trimmed}
    write_report(OUTPUT/run/f"{model}.json",report)
    print(json.dumps(report),flush=True)


def capture(model, run, revised, final=False):
    input_blend = output_dir(model,final)/"WheelHousings.blend" if revised else model_path(model)
    open_model(input_blend)
    floor, _ = deck_height(model)
    output = OUTPUT/run/model
    output.mkdir(parents=True,exist_ok=True)
    scene, camera, bounce = studio()
    scene.render.threads=2
    scene.cycles.samples=4
    scene.render.resolution_x=700
    scene.render.resolution_y=470
    for direction in ("front","rear"):
        anchor = next(w for w in axle_anchors() if direction in w.name.lower() and w.matrix_world.translation.y>0)
        x = anchor.matrix_world.translation.x
        aim = (x,.96,floor+.16)
        eye = (x + (-.87 if direction=="front" else .96),.13,floor+.59)
        camera.location=eye
        camera.rotation_euler=(Vector(aim)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens=25
        camera.data.clip_start=.035
        for lamp in bounce:
            lamp.hide_render=True
        panel_light=area("Cabin wheel housing", (eye[0]-.17,-.22,floor+1.29),aim,110,.55,(.92,.96,1.0),camera.users_collection[0])
        path=output/f"{'revised' if revised else 'original'}-{direction}.png"
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(panel_light,do_unlink=True)
    write_report(OUTPUT/run/f"{model}.json",
                 {"source":str(input_blend),"frames":[str(p.relative_to(OUTPUT)) for p in sorted(output.glob("*.png"))]})


def prove_shell(model, anchor, floor, graph, intervals):
    side = 1 if anchor.matrix_world.translation.y > 0 else -1
    housing = bpy.data.objects[f"Closed cabin housing - {anchor.name.removesuffix(' pivot')}"]
    evaluated = housing.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    nonmanifold = sum(not edge.is_manifold for edge in bm.edges)
    bm.free()
    evaluated.to_mesh_clear()
    tree = BVHTree.FromObject(housing, graph)
    local = housing.matrix_world.inverted_safe()
    d_side = (local.to_3x3() @ Vector((0,side,0))).normalized()
    d_roof = (local.to_3x3() @ Vector((0,0,-1))).normalized()
    x0,x1,aisle_edge,wall,seam,roof = housing["above_floor_envelope"]
    points = cabin_sweep(anchor,floor,"front" in anchor.name.lower(),TYRE_TRAVEL)
    side_leaks = []
    roof_leaks = []
    for x,y,z in points:
        # Glass and body are kept out of the test so the halting surface is the housing itself.
        if z>=floor and tree.ray_cast(local@Vector((x,0,z)),d_side,y)[0] is None:
            side_leaks.append((x,y,z))
        if tree.ray_cast(local@Vector((x,side*y,roof+.045)),d_roof,roof+.045-z)[0] is None:
            roof_leaks.append((x,y,z))
    gaps = []
    edges = [x0-.061,x1+.061]
    gasket_clearances=[]
    for strip in bpy.context.scene.objects:
        if strip.get("wheel_housing")!=housing.name:
            continue
        strip_x=[(strip.matrix_world@Vector(p)).x for p in strip.bound_box]
        edges.extend(strip_x)
        gasket_clearances.append(rounded(max(x0-max(strip_x),min(strip_x)-x1)))
    for label, a, b, door_side in intervals:
        if side!=door_side:
            continue
        gap = max(a-max(edges),min(edges)-b)
        gaps.append({"door":label,"longitudinal_gap_m":rounded(gap)})
    stair_gap = None
    if model=="classic-double" and side<0 and "rear" in anchor.name.lower():
        low_x = x0-.061
        step = math.floor((low_x+3.55)/.25)
        stair_gap = rounded(.78+step*.199-roof)
    return {"part":anchor.name,"tested_tyre_points":len(points),"edge_manifold_failures":nonmanifold,
            "aisle_ray_leaks":len(side_leaks),"roof_ray_leaks":len(roof_leaks),
            "first_side_leaks":[list(map(rounded,p)) for p in side_leaks[:3]],
            "first_roof_leaks":[list(map(rounded,p)) for p in roof_leaks[:3]],
            "door_checks":gaps,"stair_bottom_clearance_m":stair_gap,
            "corner_seal_tyre_clearances_m":gasket_clearances}


def audit(model, run, final=False):
    open_model(output_dir(model,final)/"WheelHousings.blend")
    floor, _ = deck_height(model)
    graph = bpy.context.evaluated_depsgraph_get()
    door_intervals = {"classic-single":[("front two leaves",2.92,4.08,1)],
                      "classic-double":[("rear platform",-4.34,-2.91,1)],
                      "electric-ac":[("front folding",2.94,4.06,1),("centre exit",-.18,.96,1)]}
    result = [prove_shell(model,a,floor,graph,door_intervals[model]) for a in axle_anchors()]
    assert len(result)==4
    errors = [r for r in result if r["aisle_ray_leaks"] or r["roof_ray_leaks"] or r["edge_manifold_failures"]
              or any(x["longitudinal_gap_m"]<0 for x in r["door_checks"])
              or any(clearance<.010 for clearance in r["corner_seal_tyre_clearances_m"])
              or r["stair_bottom_clearance_m"] is not None and r["stair_bottom_clearance_m"]<.02]
    write_report(OUTPUT/run/f"{model}.json",{"wheels":result,"passed":not errors})
    print(model,json.dumps(result),flush=True)
    return errors


def surface_receipt(model, run, final=False):
    open_model(output_dir(model,final)/"WheelHousings.blend")
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    result = []
    for anchor in axle_anchors():
        side = 1 if anchor.matrix_world.translation.y>0 else -1
        x_axle = anchor.matrix_world.translation.x
        hits = {}
        for dx in (-.39,-.28,-.16,-.06,0,.06,.16,.28,.39):
            for y in (.67,.79,.90,1.02,1.12,1.20,1.23,1.245,1.26):
                hit,p,_,index,obj,_ = scene.ray_cast(graph,Vector((x_axle+dx,side*y,1.18)),Vector((0,0,-1)),distance=.82)
                if not hit:
                    continue
                actor = obj.evaluated_get(graph)
                slot = actor.data.polygons[index].material_index if index>=0 else 0
                mat = obj.material_slots[slot].material.name if slot < len(obj.material_slots) else ""
                hits.setdefault(f"{obj.name} | {mat}",[]).append([round(v,4) for v in p])
        result.append({"wheel":anchor.name,"visible_surfaces":hits})
    write_report(OUTPUT/run/f"{model}.json",result)
    for station in result:
        print(model,station["wheel"],[(k,len(v),max(q[2] for q in v)) for k,v in station["visible_surfaces"].items()],flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["survey","build","before","after","audit","surface"])
    parser.add_argument("run")
    parser.add_argument("models", type=lambda value: value.split(","))
    parser.add_argument("--final",action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    failed = []
    for model in args.models:
        if args.action=="survey":
            survey(model,args.run)
        elif args.action=="build":
            prepare(model,args.run,args.final)
        elif args.action=="audit":
            failed.extend(audit(model,args.run,args.final))
        elif args.action=="surface":
            surface_receipt(model,args.run,args.final)
        else:
            capture(model,args.run,args.action=="after",args.final)
    if failed:
        raise RuntimeError("A wheel-housing geometry test failed. See the recorded receipts.")
