"""Sweep the editable Activa meshes through their full static steering travel.

Run with Blender in background mode and pass the .blend and report paths after --.
The audit uses fixed ride height and checks triangle surface intersections. Its
reported gaps are sampled vertex-to-triangle distances in both directions.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mumbai_honda_activa_6g import EDITABLE, STEERING_AXIS, STEERING_LOCK_DEGREES


AXIS = Vector(STEERING_AXIS)
EXTERIOR = ("center nose", "stamped steel shoulder", "rolled painted arch hem",
            "painted rear edge flange", "fixed molded upper return", "garnish", "vane",
            "center-cover blind shut line", "front registration", "front plate")
MOVING = {"Steer", "FrontWheel"}


def surface(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    vertices = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    mesh.calc_loop_triangles()
    triangles = [tuple(tri.vertices) for tri in mesh.loop_triangles]
    evaluated.to_mesh_clear()
    return vertices, triangles


def bounds(vertices):
    return [[min(v[i] for v in vertices), max(v[i] for v in vertices)] for i in range(3)]


def rounded_bounds(vertices):
    return [[round(value, 4) for value in interval] for interval in bounds(list(vertices))]


def adjacent(first, second, margin=0):
    return all(a[0] - margin <= b[1] and b[0] <= a[1] + margin for a, b in zip(first, second))


def is_exterior(name):
    return (name.startswith("Apron |") and any(term in name for term in EXTERIOR)) or (
        "floorboard" in name.casefold() and "painted" in name.casefold())


def prepare(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.layer_collection.children[EDITABLE].exclude = False
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    fixed, moving = {}, {}
    for part in bpy.data.collections[EDITABLE].all_objects:
        if part.type not in {"MESH", "CURVE", "FONT"}:
            continue
        name = part.name.removesuffix(" · editable")
        group = part.get("rig_group")
        vertices, triangles = surface(part, depsgraph)
        if vertices and triangles:
            if group in MOVING:
                moving[name] = (vertices, triangles)
            else:
                fixed[name] = (vertices, triangles, bounds(vertices),
                               BVHTree.FromPolygons(vertices, triangles, all_triangles=True))
    rig = bpy.data.objects["MumbaiHondaActiva6G_Rig"]
    pivot = rig.matrix_world @ rig.data.bones["Steer"].head_local
    return fixed, moving, pivot


def audit(fixed, moving, pivot, angle, close):
    rotation = Matrix.Rotation(math.radians(angle), 3, AXIS)
    contacts, minima = {}, {}
    for moving_name, (neutral, moving_faces) in moving.items():
        vertices = [pivot + rotation @ (vertex - pivot) for vertex in neutral]
        moving_bounds = bounds(vertices)
        nearby = [(name, mesh) for name, mesh in fixed.items()
                  if adjacent(moving_bounds, mesh[2], margin=close)]
        if not nearby:
            continue
        moving_bvh = BVHTree.FromPolygons(vertices, moving_faces, all_triangles=True)
        for fixed_name, (fixed_vertices, fixed_faces, fixed_bounds, fixed_bvh) in nearby:
            exterior = is_exterior(fixed_name)
            matches = []
            if adjacent(moving_bounds, fixed_bounds):
                matches = fixed_bvh.overlap(moving_bvh)
            if matches:
                first = {vertex for pair in matches for vertex in fixed_faces[pair[0]]}
                second = {vertex for pair in matches for vertex in moving_faces[pair[1]]}
                contacts[f"{moving_name} <> {fixed_name}"] = {
                    "triangle_pairs": len(matches), "exterior": exterior,
                    "fixed_points": rounded_bounds(fixed_vertices[index] for index in first),
                    "moving_points": rounded_bounds(vertices[index] for index in second),
                    "moving_neutral_points": rounded_bounds(neutral[index] for index in second),
                }
            if not close:
                continue
            if moving_name.startswith("Mudguard |"):
                if not fixed_name.startswith("Apron |"):
                    continue
                categories = ("fender_to_apron", "fender_to_painted_apron") if exterior else ("fender_to_apron",)
            else:
                categories = ("other_steering_to_fixed",)
            if matches:
                distance = 0.0
            else:
                distances = [fixed_bvh.find_nearest(point, close)[3] for point in vertices]
                distances += [moving_bvh.find_nearest(point, close)[3] for point in fixed_vertices]
                distance = min((item for item in distances if item is not None), default=math.inf)
            for name in categories:
                if distance < minima.get(name, {}).get("gap_m", math.inf):
                    minima[name] = {"gap_m": distance, "moving": moving_name, "fixed": fixed_name}
    return {"contacts": contacts, "sampled_vertex_gaps": minima}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--angles", nargs="+", type=float)
    parser.add_argument("--max-step", type=float, default=.5, help="Maximum degrees between full-travel samples")
    parser.add_argument("--near", type=float, default=.012, help="Distance sampling search radius in metres")
    parser.add_argument("--require-clear", action="store_true", help="Fail if any sampled fixed and moving surfaces intersect")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.max_step <= 0 or args.near < 0:
        parser.error("Angle step must be positive and distance search radius cannot be negative")
    angles = args.angles
    if angles is None:
        maximum = math.ceil(STEERING_LOCK_DEGREES)
        steps = math.ceil(maximum / args.max_step)
        angles = sorted({maximum * step / steps for step in range(-steps, steps + 1)}
                        | {-STEERING_LOCK_DEGREES, STEERING_LOCK_DEGREES})
    fixed, moving, pivot = prepare(args.blend.resolve())
    minima, states = {}, {}
    for angle in angles:
        states[str(angle)] = state = audit(fixed, moving, pivot, angle, args.near)
        for name, gap in state["sampled_vertex_gaps"].items():
            if gap["gap_m"] < minima.get(name, {}).get("gap_m", math.inf):
                minima[name] = {"steering_deg": angle, **gap}
    contact_samples = sum(bool(state["contacts"]) for state in states.values())
    report = {"blend": str(args.blend.resolve()), "ride_height": "Uncompressed authored model",
              "minimum_sampled_vertex_gaps": minima, "contact_samples": contact_samples,
              "moving_names": sorted(moving), "fixed_names": sorted(fixed),
              "sampled_angles_degrees": angles, "states": states}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{contact_samples} of {len(angles)} steering samples have triangle intersections.")
    print(json.dumps(minima, indent=2))
    if args.require_clear and contact_samples:
        raise RuntimeError("Steering sweep contains intersections")


if __name__ == "__main__":
    main()
