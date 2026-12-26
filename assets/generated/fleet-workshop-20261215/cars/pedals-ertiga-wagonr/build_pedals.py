"""Rebuild the Maruti foot controls and demonstrate separate clutch and brake travel."""
from __future__ import annotations

import argparse
import json
from math import cos, radians, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
CARS = ROOT.parent
sys.path.insert(0, str(CARS))
sys.path.insert(0, str(CARS / "seat-mounts-ertiga-wagonr"))
from fit_seat_mounts import box, material, move_to
import car_workshop

MODELS = ("ertiga-tour-m", "wagonr-taxi")
GROUP = "Driver pedals and carriers"
MASK = {
    "ertiga-tour-m": (
        (.817, .966, .381, .585),
        {"ErtigaTourM_BrushedAndStampedSteel", "ErtigaTourM_DarkWindowTrimAndGrille"},
        (-.286, -.382, -.463),
    ),
    "wagonr-taxi": (
        (.657, .814, .609, .809),
        {"Hatchback_Finish_09", "Hatchback_Finish_10", "Hatchback_Finish_11"},
        (-.230, -.360, -.470),
    ),
}
MOTION_FRAMES = (1, 26, 60, 83, 175)


def remove_original_pedals(scene, slug):
    (x0, x1, z0, z1), finishes, locations = MASK[slug]
    tally = {y: 0 for y in locations}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.parent or not obj.name.startswith("Body section - "):
            continue
        if not any(m.name in finishes for m in obj.data.materials):
            continue
        mesh = bmesh.new()
        mesh.from_mesh(obj.data)
        faces = []
        for face in mesh.faces:
            positions = [obj.matrix_world @ v.co for v in face.verts]
            for y in locations:
                if all(x0 <= p.x <= x1 and z0 <= p.z <= z1 and abs(p.y - y) <= .038 for p in positions):
                    tally[y] += len(face.verts) - 2
                    faces.append(face)
                    break
        if faces:
            bmesh.ops.delete(mesh, geom=faces, context="FACES")
            mesh.to_mesh(obj.data)
            obj.data.update()
        mesh.free()
    if min(tally.values()) < 500:
        raise ValueError(f"Could not isolate all three original controls in {slug}: {tally}")
    return tally


def cylinder(name, start, end, radius, finish, group, segments=24):
    start, end = Vector(start), Vector(end)
    span = end - start
    bpy.ops.mesh.primitive_cylinder_add(vertices=segments, radius=radius, depth=span.length,
                                       location=(start + end) / 2)
    obj = bpy.context.object
    obj.rotation_euler = span.to_track_quat("Z", "Y").to_euler()
    obj.name = name
    obj.data.materials.append(finish)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    move_to(obj, group)
    return obj


def curve_solid(name, points, radius, finish, group):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 3
    data.use_fill_caps = True
    path = data.splines.new("POLY")
    path.points.add(len(points) - 1)
    for point, coordinates in zip(path.points, points):
        point.co = (*coordinates, 1)
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    data.materials.append(finish)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    return obj


def stamped_arm(name, pivot, pad, finish, group):
    dx, _, dz = pad - pivot
    points = [(0, 0, .017), (-.001, 0, -.017), (-.010, 0, dz*.26),
              (-.020, 0, dz*.46), (-.020, 0, dz*.67),
              (dx*.62, 0, dz*.88), (dx+.008, 0, dz)]
    vertices = []
    for i, point in enumerate(points):
        lo, hi = Vector(points[max(0, i-1)]), Vector(points[min(i+1, len(points)-1)])
        tangent = (hi - lo).normalized()
        depth = Vector((-tangent.z, 0, tangent.x)) * (.0065 if i < 3 else .005)
        width = Vector((0, .0105 if i < 4 else .009, 0))
        center = pivot + Vector(point)
        vertices.extend(tuple(center + d*depth + w*width) for d,w in ((1,1),(-1,1),(-1,-1),(1,-1)))
    faces = [(3, 2, 1, 0)] + [tuple((i*4+n, i*4+(n+1)%4, (i+1)*4+(n+1)%4, (i+1)*4+n))
             for i in range(len(points)-1) for n in range(4)] + [tuple(range(len(vertices)-4, len(vertices)))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    mesh.materials.append(finish)
    bevel = obj.modifiers.new("Rounded stamped-steel edges", "BEVEL")
    bevel.width, bevel.segments = .003, 3
    normals = obj.modifiers.new("Balanced steel normals", "WEIGHTED_NORMAL")
    normals.keep_sharp = True
    return obj


def make_toe_board(group, finish):
    front = Vector((.898, -.347, .548))
    top = Vector((.766, front.y, .942))
    tall = (top-front).length
    inner = box("WagonR | molded driver toe board", (front+top)/2, (.015, .487, tall), finish, group, .005)
    inner.rotation_euler.y = -radians(18.52)
    rail = box("WagonR | upper toe-board flange", (.768, -.347, .933), (.028, .478, .019), finish, group, .004)
    return inner, rail


def pedal_finish():
    face = material("Fine textured low sheen pedal rubber", (.028, .031, .035), 0.0, .79)
    nodes = face.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .23
    bump.inputs["Distance"].default_value = .00045
    face.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    face.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return face


def make_pedal(group, name, pivot, pad, depth, width, height, rake, degrees, finish):
    steel, fastener, rubber, grip = finish
    pitch = Quaternion((0, 1, 0), radians(rake))
    root = bpy.data.objects.new(name + "Pedal", None)
    group.objects.link(root)
    root.location, root.rotation_mode, root.empty_display_size = pivot, "QUATERNION", .028
    root["vehicle_local_fixed_rotation_axis"] = "Y"
    backing = box(name+" | stamped pad backing", pad+pitch@Vector((depth*.47, 0, 0)),
                  (.005, width*.90, height*.90), steel, group, .0024)
    backing.rotation_mode, backing.rotation_quaternion = "QUATERNION", pitch
    foot = box(name+" | rounded molded rubber pad", pad, (depth, width, height), rubber, group, .0042)
    foot.rotation_mode, foot.rotation_quaternion = "QUATERNION", pitch
    arm = stamped_arm(name+" | formed steel foot lever", pivot, pad, steel, group)
    sleeve = cylinder(name+" | moving pivot sleeve", pivot-Vector((0,.0125,0)),
                      pivot+Vector((0,.0125,0)), .014, fastener, group)
    pieces = [arm, foot, backing, sleeve]
    rows = 8 if name == "Accelerator" else 6
    for index in range(rows):
        z = (index/(rows-1)-.5)*height*.74
        pos = pad + pitch @ Vector((-depth/2-.00015, 0, z))
        tread = box(f"{name} | molded grip rib {index+1}", pos, (.0025, width*.84, .0036), grip, group, .00105)
        tread.rotation_mode, tread.rotation_quaternion = "QUATERNION", pitch
        pieces.append(tread)
    bpy.context.view_layer.update()
    for obj in pieces:
        pose = obj.matrix_world.copy()
        obj.parent = root
        obj.matrix_world = pose
    if degrees:
        for frame in MOTION_FRAMES:
            active = (frame == 26 and name == "Clutch") or (frame == 60 and name == "Brake")
            root.rotation_quaternion = Quaternion((0, 1, 0), radians(-degrees if active else 0))
            root.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    return root, foot


def fixed_hardware(name, pivot, wall, finish, group):
    steel, zinc, rubber, _ = finish
    x, y, z = pivot
    wall_x, wall_z = wall
    plate = box(name+" | body attachment flange", (wall_x, y, wall_z),
                (.013, .059, .075), steel, group, .005)
    for sign in (-1, 1):
        edge = y + sign*.018
        start, end = Vector((x-.012,edge,z-.010)), Vector((wall_x+.004,edge,wall_z))
        link = box(name+f" | fixed carrier ear {sign:+}", (start+end)/2,
                   ((end-start).length, .007, .033), steel, group, .0030)
        link.rotation_euler = (end-start).to_track_quat("X", "Z").to_euler()
        head_z = wall_z+sign*.026
        cylinder(name+f" | firewall bolt {sign:+}", (wall_x-.008,y,head_z),
                 (wall_x-.014,y,head_z), .0056, zinc, group, 6)
    cylinder(name+" | stationary transverse hinge pin", (x,y-.027,z), (x,y+.027,z), .006, zinc, group)
    for sign in (-1, 1):
        cylinder(name+f" | pin washer {sign:+}", (x,y+sign*.020,z), (x,y+sign*.024,z), .009, zinc, group)
    if name != "Accelerator":
        winding = [(x+.018*cos(tau*i/20), y-.013+.026*i/100, z+.018*sin(tau*i/20))
                   for i in range(101)]
        spring = curve_solid(name+" | return spring winding", winding, .0015, steel, group)
        box(name+" | upper rubber stop", (x+.023,y,z+.026), (.012,.023,.012), rubber, group, .002)
        spring["fixed_coil_reference"] = "The visible spring winding stays centered on the hinge."
    return plate


def make_hardware(scene, slug):
    ertiga = slug == "ertiga-tour-m"
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    steel = material("Satin coated stamped pedal steel", (.059,.064,.075), .66, .35)
    zinc = material("Zinc steel fasteners and pivot sleeves", (.28,.294,.32), .68, .36)
    tread = material("Raised tread rubber edge", (.036,.040,.046), 0.0, .73)
    finish = steel, zinc, pedal_finish(), tread
    if not ertiga:
        liner = material("WagonR driver toe-board lining", (.025,.028,.033), 0.0, .82)
        make_toe_board(group, liner)
    setup = ((-.286,.923,.691,.845,.438,.058,.060,.976,.691,18),
             (-.382,.919,.689,.840,.449,.062,.060,.975,.689,14),
             (-.463,.922,.651,.850,.432,.038,.081,.974,.651,0)) if ertiga else (
             (-.230,.778,.888,.711,.647,.064,.060,.784,.883,20),
             (-.360,.777,.885,.704,.658,.068,.059,.785,.880,15),
             (-.470,.783,.859,.730,.632,.041,.087,.797,.855,0))
    parts = {}
    for name, (y,x,z,foot_x,foot_z,width,height,wx,wz,deg) in zip(("Clutch","Brake","Accelerator"),setup):
        pivot, pad = Vector((x,y,z)), Vector((foot_x,y,foot_z))
        parts[name] = make_pedal(group,name,pivot,pad,.014,width,height,17 if ertiga else 19,deg,finish)
        fixed_hardware(name,pivot,(wx,wz),finish,group)
    return group, parts


def validate_travel(scene, slug, parts):
    samples = {}
    minimum_gap = {name: {"floor": 1.0, "toe_board": 1.0} for name in parts}
    for frame in (*range(1,84), 175):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        current = {}
        for name,(pivot,pad) in parts.items():
            positions = [pad.matrix_world @ point.co for point in pad.data.vertices]
            floor = .356 if slug == "ertiga-tour-m" else .568
            def board(z):
                if slug == "ertiga-tour-m":
                    return .951
                return .898 - (.132/.394)*(z-.548)-.008
            measured = {"floor": min(p.z-floor for p in positions),
                        "toe_board": min(board(p.z)-p.x for p in positions)}
            for dimension,value in measured.items():
                minimum_gap[name][dimension] = min(minimum_gap[name][dimension],value)
            current[name] = {"rotation_degrees": round(pivot.rotation_quaternion.angle*180/3.141592653589793,3),
                             "pivot_m": [round(v,5) for v in pivot.matrix_world.translation],
                             "pad_m": [round(v,5) for v in pad.matrix_world.translation]}
        if frame in MOTION_FRAMES:
            samples[frame] = current
    for name, peak in (("Clutch",26),("Brake",60)):
        opposing = "Brake" if name == "Clutch" else "Clutch"
        if not (samples[peak][name]["pad_m"][0]-samples[1][name]["pad_m"][0] > .060
                and samples[peak][opposing] == samples[1][opposing]
                and samples[peak][name]["pivot_m"] == samples[1][name]["pivot_m"]
                and samples[175][name] == samples[1][name]):
            raise ValueError(f"{slug}: {name} motion failed separation, forward travel or fixed-axis checks.")
    if min(gap for result in minimum_gap.values() for gap in result.values()) < .004:
        raise ValueError(f"{slug}: pedal pad contacts lining during travel: {minimum_gap}")
    scene.frame_set(1)
    return samples, {name:{k:round(v*1000,2) for k,v in row.items()} for name,row in minimum_gap.items()}


def run(slug):
    source = CARS / "seat-mounts-ertiga-wagonr" / slug / "SeatMounts.blend"
    folder = ROOT / slug
    folder.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    before = car_workshop.triangles(list(scene.objects))
    removed = remove_original_pedals(scene, slug)
    group, parts = make_hardware(scene, slug)
    poses, gaps = validate_travel(scene, slug, parts)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Pedals.blend"),compress=True)
    for obj in scene.objects:
        obj.select_set(obj.type in {"MESH","EMPTY"})
    target = folder/"Pedals.glb"
    bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", use_selection=True,
                             export_apply=True, export_animations=True, export_animation_mode="SCENE")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in group.objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder/"PedalParts.glb"), export_format="GLB", use_selection=True,
                             export_apply=True, export_animations=True, export_animation_mode="SCENE")
    result = {"source":str(source), "source_sha256":car_workshop.digest(source),
              "glb_sha256":car_workshop.digest(target), "baseline_triangles":before,
              "replaced_legacy_triangles":removed, "pad_clearance_mm":gaps, "motion_frame_samples":poses,
              "controls":"Clutch and brake are independently animated. Accelerator geometry is fixed.",
              "source_precision":"Hinge and pad dimensions are fitted to the cabin model. Full factory travel dimensions were unavailable."}
    (folder/"pedal-receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"VERIFIED {slug} {removed} {gaps}",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if args.model in (None,model):
            run(model)
