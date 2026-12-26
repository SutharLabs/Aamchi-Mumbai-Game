"""Sample suspended panels in source and revised scenes against identical world-space rays."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import car_workshop
from formed_metal import PRESSINGS


def capture(objects, pressing):
    vertex_positions = []
    faces = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        selection = {i for i, slot in enumerate(obj.material_slots)
                     if slot.material and slot.material.name == pressing.finish}
        if not selection:
            continue
        base = len(vertex_positions)
        vertex_positions += [obj.matrix_world @ v.co for v in obj.data.vertices]
        faces += [tuple(base + i for i in face.vertices)
                  for face in obj.data.polygons if face.material_index in selection]
    if not faces:
        raise ValueError(f"No faces for the {pressing.finish} stamp")
    return BVHTree.FromPolygons(vertex_positions, faces)


def values(tree, pressing, side):
    result = {}
    for x in range(-23, 24):
        offset = x / 20 * pressing.length
        for z in range(-23, 24):
            level = pressing.z + offset * pressing.incline + z / 20 * pressing.height
            hit, _, _, _ = tree.ray_cast((pressing.x + offset, side * 1.20, level), (0, -side, 0), .55)
            if hit and side * hit.y >= pressing.minimum_side:
                radius = ((x / 20) ** 2 + (z / 20) ** 2) ** .5
                result[x, z] = radius, side * hit.y
    return result


def run(model):
    path = HERE / model
    pressing = PRESSINGS[model][0]
    scene, objects, *unused = car_workshop.load_model(model, path)
    source = capture(objects, pressing)
    bpy.ops.wm.open_mainfile(filepath=str(path / "Workshop.blend"))
    destination = capture(bpy.context.scene.objects, pressing)
    rows = []
    for side in [-1, 1]:
        before, after = values(source, pressing, side), values(destination, pressing, side)
        deltas = [(before[cell][0], (before[cell][1] - after[cell][1]) * 1000)
                  for cell in before.keys() & after.keys()]
        active = [change for radius, change in deltas if radius <= 1]
        edges = [abs(change) for radius, change in deltas if radius >= 1.05]
        rows.append({
            "side": "left" if side > 0 else "right",
            "points_compared": len(deltas),
            "maximum_inward_mm": round(max(active, default=0), 3),
            "maximum_outward_mm": round(-min(active, default=0), 3),
            "edge_maximum_absolute_mm": round(max(edges, default=0), 3),
            "missing_surface_samples": len(before.keys() - after.keys()),
        })
    assert sum(k["points_compared"] for k in rows) > 500
    assert max(k["maximum_inward_mm"] for k in rows) > pressing.depth * 1000 * .65
    report = {"input": model, "zone": pressing.name, "geometry": rows}
    print(json.dumps(report), flush=True)
    (path / "independent-metal-audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("model", choices=PRESSINGS)
    run(args.parse_args(sys.argv[sys.argv.index("--") + 1:]).model)
