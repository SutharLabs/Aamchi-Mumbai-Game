"""Measure gameplay corridor and gate aperture clearance in an exported GLB.

Run with the Blender-bundled Python so NumPy is available.
"""

import argparse
import ast
import json
import math
from pathlib import Path
import runpy

import numpy as np


LAYERS = Path(__file__).resolve().parent
API = runpy.run_path(str(LAYERS / "compact_game_area.py"))


def get_paths(include_vaidya):
    # Reuse the exporter's actual game-frame routes without starting Blender.
    build = LAYERS / "build_game_area.py"
    source = ast.parse(build.read_text(encoding="utf-8"))
    source.body = [node for node in source.body if not _requires_blender(node)]
    variables = {"__file__": str(build), "__name__": "__main__"}
    exec(compile(source, str(build), "exec"), variables)
    scene = json.loads((LAYERS.parent / "scene.json").read_text(encoding="utf-8"))
    return variables["KeepOut"](scene, include_vaidya=include_vaidya)


def _requires_blender(node):
    if isinstance(node, ast.Import):
        return any(alias.name == "bpy" for alias in node.names)
    if isinstance(node, ast.ImportFrom):
        return node.module in {"mathutils", "mathutils.geometry", "deja_vu_passage",
                               "v1_facade_details", "hill113_frontage", "anzar_villa_frontage", "chapel_crosses",
                               "chapel_frontages", "old_street_frontage", "waroda_junction_frontage",
                               "ranwar_village_frontage", "ranwar_village_lanes", "ranwar_village_mural",
                               "ranwar_village_square", "ranwar_square_cottage", "st_paul_frontage", "hearsch_frontage",
                               "ranwar_east_retail_frontages", "royal_manor", "ranwar_bank_frontages",
                               "ranwar_office_frontages"}
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)


def collision_triangle_data(document, data):
    def read(index):
        accessor = document["accessors"][index]
        view = document["bufferViews"][accessor["bufferView"]]
        dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]]
        components = {"SCALAR": 1, "VEC3": 3}[accessor["type"]]
        offset = accessor.get("byteOffset", 0) + view.get("byteOffset", 0)
        return np.frombuffer(data, dtype=dtype, count=accessor["count"] * components, offset=offset).reshape(-1, components)

    result = []
    for node in document["nodes"]:
        if not node["name"].endswith("_collision"):
            continue
        origin = np.array(node["translation"])
        for primitive in document["meshes"][node["mesh"]]["primitives"]:
            vertices = read(primitive["attributes"]["POSITION"]) + origin
            result.append(vertices[read(primitive["indices"]).reshape(-1, 3)])
    return np.concatenate(result)


def road_overlap(triangles, a, b, half_width):
    length = np.linalg.norm(b - a)
    along = (b - a) / length
    across = np.array((-along[1], along[0]))
    local = (triangles - a) @ np.column_stack((along, across))
    rectangle = np.array([[0.0, -half_width], [length, -half_width], [length, half_width], [0.0, half_width]])
    match = (local.min(axis=1) <= rectangle.max(axis=0)).all(axis=1)
    match &= (local.max(axis=1) >= rectangle.min(axis=0)).all(axis=1)
    candidates = local[match]
    axes = np.roll(candidates, 1, axis=1) - candidates
    axes = axes[:, :, ::-1]
    axes[:, :, 0] *= -1
    projections = np.einsum("ijk,ilk->ijl", candidates, axes)
    allowed = rectangle @ axes.transpose(0, 2, 1)
    separated = ((projections.max(axis=1) < allowed.min(axis=1))
                 | (projections.min(axis=1) > allowed.max(axis=1))).any(axis=1)
    result = np.flatnonzero(match)
    return result[~separated]


def ray_contact(triangles, start, axis, length):
    a, b, c = triangles.transpose(1, 0, 2)
    edge_1, edge_2 = b - a, c - a
    cross = np.cross(axis, edge_2)
    determinant = np.einsum("ij,ij->i", edge_1, cross)
    facing = np.abs(determinant) > 1e-9
    inverse = np.divide(1, determinant, out=np.zeros_like(determinant), where=facing)
    relative = start - a
    u = np.einsum("ij,ij->i", relative, cross) * inverse
    normal = np.cross(relative, edge_1)
    v = (normal @ axis) * inverse
    distance = np.einsum("ij,ij->i", edge_2, normal) * inverse
    hit = facing & (u >= 0) & (v >= 0) & (u + v <= 1) & (distance > 0) & (distance < length)
    return float(np.min(distance[hit])) if hit.any() else None


def check_gate(triangles, gate):
    center = np.array([gate["x"], 0.0, gate["z"]])
    theta = math.radians(gate["heading_deg"])
    outward = np.array([-math.sin(theta), 0.0, -math.cos(theta)])
    tangent = np.array([-outward[2], 0.0, outward[0]])
    lo = triangles.min(axis=1)
    hi = triangles.max(axis=1)
    selected = ((hi >= center - (3.5, 0.0, 3.5)).all(axis=1)
                & (lo <= center + (3.5, 2.0, 3.5)).all(axis=1))
    nearby = triangles[selected]
    depth = 2.1
    hits = []
    for across in (-0.20, 0.0, 0.20):
        for height in (0.3, 0.7, 1.1, 1.5, 1.9):
            start = center + tangent * across * gate["width"] + (0.0, height, 0.0) - outward * depth
            contact = ray_contact(nearby, start, outward, depth * 2.0)
            if contact is not None:
                point = start + outward * contact
                hits.append({"width_fraction": across, "height": height, "position": point.round(3).tolist()})
    return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    args = parser.parse_args()
    asset = args.asset
    document, data = API["read_glb"](asset)
    manifest = json.loads(asset.with_name("area.json").read_text(encoding="utf-8"))
    triangles = collision_triangle_data(document, data)
    height_overlap = (triangles[:, :, 1].max(axis=1) > 0.15) & (triangles[:, :, 1].min(axis=1) < 2.25)
    road_triangles = triangles[height_overlap][:, :, (0, 2)]
    routes = get_paths(bool(manifest.get("vaidya_layout_sha256")))
    widths = [half - (0.05 if index == 4 else 0.10) for index, half in enumerate(routes.path_half_widths)]
    corridors = {}
    def count_hits(path, width):
        hits = set()
        for a, b in zip(path, path[1:]):
            hits.update(map(int, road_overlap(road_triangles, a, b, width)))
        return len(hits)

    for index, (name, (path, _), width) in enumerate(zip(routes.path_names, routes.paths, widths, strict=True)):
        if name == "Bazar Road closure":
            # V1 uses the 5 m mapped carriageway here. The wider legacy stub
            # still supplies the closure gate layout, including its setback.
            width = 2.5
        elif index >= routes.vaidya_path_start:
            # OSM centerlines use nominal widths. The mapped MET wall is 2.76 m
            # off the adjoining centerline and the actual asphalt ends at the parcel.
            width = min(width, 2.65)
        corridors[name] = count_hits(path, width)
    if routes.vaidya:
        for name, width in (("drive_route", 1.0), ("return_drive_route", 1.0), ("walk_route", 0.35)):
            corridors[f"Vaidya survey {name}"] = count_hits(np.asarray(routes.vaidya[name]), width)
    gates = {
        gate["owner"] + "@" + str(gate["x"]) + "," + str(gate["z"]): check_gate(triangles, gate)
        for gate in manifest["access_points"] if gate["kind"].endswith("_gate")
    }
    print(json.dumps({"collision_triangles": len(triangles), "corridor_overlap_counts": corridors,
                      "gate_rays_each": 15, "gates": gates}, indent=2))


if __name__ == "__main__":
    main()
