"""Measure the exported workshop door against the untouched Blender source."""

from __future__ import annotations

import json
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent / "green-cargo-maxima-c"


def vertices(obj):
    return [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]


def capture_components():
    groups = ("CargoRickshawTailgate", "CargoRickshawLoad",
              "CargoRickshawFork", "CargoRickshawWiperFront")
    return {
        name: [(obj.name, tuple(tuple(vertex) for vertex in vertices(obj)))
               for obj in collection.objects if obj.type == "MESH"]
        for name in groups
        if (collection := bpy.data.collections.get(name))
    }


def run():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "original" / "CargoRickshaw.blend"), load_ui=False)
    doors = [obj for obj in bpy.context.scene.objects if obj.name.startswith("Pressed lower cab door")]
    if len(doors) != 2:
        raise ValueError(f"Expected two baseline pressed door skins, found {len(doors)}.")
    right = min(doors, key=lambda obj: sum(vertex.y for vertex in vertices(obj)))
    left = next(obj for obj in doors if obj is not right)
    left_name = left.name
    reference_left = [tuple(vertex) for vertex in vertices(left)]
    right.data.calc_loop_triangles()
    reference_right = BVHTree.FromPolygons(
        vertices(right), [tuple(triangle.vertices) for triangle in right.data.loop_triangles], all_triangles=True,
    )
    components = capture_components()

    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "revised.blend"), load_ui=False)
    revised = bpy.data.objects["Right pressed door with shallow impact crease"]
    sampled_depths = []
    for vertex in vertices(revised):
        start = Vector((vertex.x, -2, vertex.z))
        location, _, _, _ = reference_right.ray_cast(start, Vector((0, 1, 0)), 3)
        if location is not None:
            sampled_depths.append((vertex.y - location.y) * 1000)
    peak = max(sampled_depths)
    if not 6.0 <= peak <= 7.1:
        raise ValueError(f"The translated source comparison measured {peak:.2f} mm depth.")
    if min(sampled_depths) < -.005:
        raise ValueError("Part of the revised skin extended outside the source skin.")
    if [tuple(vertex) for vertex in vertices(bpy.data.objects[left_name])] != reference_left:
        raise ValueError("The left door was moved during the right door rework.")
    if capture_components() != components:
        raise ValueError("The original cargo, wheel, wiper or tailgate geometry moved.")
    details = {
        "right_door_peak_inward_depth_mm": round(peak, 2),
        "compared_vertex_count": len(sampled_depths),
        "compared_source": "original/CargoRickshaw.blend",
        "left_door_geometry_preserved": True,
        "other_original_components_geometry_preserved": sorted(components),
    }
    (ROOT / "door-surface-verification.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(details, indent=2), flush=True)


if __name__ == "__main__":
    run()
