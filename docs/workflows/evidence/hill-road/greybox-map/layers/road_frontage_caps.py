"""Close road-facing cuts in the existing mapped building shells."""

import ast
import hashlib
import json
import math
from pathlib import Path
import re


LAYERS = Path(__file__).resolve().parent
SCENE = LAYERS.parent / "scene.json"
KITS = LAYERS.parent / "kits.json"
BUILDER = LAYERS / "build_game_area.py"
CAPS = LAYERS / "out" / "road-frontage-caps.json"
SOURCE_BUILDING = re.compile(r"T\d+_(\d+)(?:_|$)")
SHOP_SHELLS = {357472313, 360291657}
DEJA_VU = 1227731049


def clearance_digest(rings):
    # Metre coordinates can differ in their last digits between Blender's
    # NumPy and the standalone planner. Use integer micrometres for the receipt.
    coordinates = [[[round(float(value) * 1_000_000) for value in point] for point in ring] for ring in rings]
    encoded = json.dumps(coordinates, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def clearance_rings(scene):
    """Load the geometry rules without launching Blender."""
    import numpy as np
    from ranwar_ground_surfaces import coordinates, foundation_roads, game_xz, side_road_stubs

    definitions = {"coordinates", "game_xz", "point_in_ring", "KeepOut", "VisualClearance"}
    tree = ast.parse(BUILDER.read_text(encoding="utf-8"), filename=str(BUILDER))
    body = [node for node in tree.body if getattr(node, "name", None) in definitions]
    scope = {
        "WORLD": LAYERS.parents[5] / "prototype" / "world",
        "SHOPS": SHOP_SHELLS,
        "COORDINATE": re.compile(r"Vector2\((-?[\d.]+),\s*(-?[\d.]+)\)"),
        "PLANAR": (0, 1),
        "INSET_ST_PETERS": True,
        "REPAIR_VISIBILITY": True,
        "Path": Path,
        "math": math,
        "re": re,
        "json": json,
        "np": np,
        "coordinates": coordinates,
        "game_xz": game_xz,
        "foundation_roads": foundation_roads,
        "side_road_stubs": side_road_stubs,
    }
    exec(compile(ast.Module(body=body, type_ignores=[]), str(BUILDER), "exec"), scope)
    return scope["VisualClearance"](scope["KeepOut"](scene)).rings


def gable_ridge(building):
    from shapely.geometry import LineString

    if building["roof"] != "gable":
        return None
    corners = building["mrr"]
    center = tuple(sum(axis) / 4 for axis in zip(*corners))
    tip = corners[1 if building["ridge_along_01"] else 3]
    direction = tuple(end - start for start, end in zip(corners[0], tip))
    # Match the source greybox's 0.45 m roof overhang along the ridge.
    scale = 0.5 + 0.45 / math.hypot(*direction)
    return LineString([tuple(c + sign * scale * d for c, d in zip(center, direction)) for sign in (-1, 1)])


def prepare():
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    scene = json.loads(SCENE.read_text(encoding="utf-8"))
    replaced_buildings = set(json.loads(KITS.read_text(encoding="utf-8"))["replace_buildings"])
    replaced_buildings.update(SHOP_SHELLS | {DEJA_VU})
    rings = clearance_rings(scene)
    removal = unary_union([Polygon(ring) for ring in rings])
    prepared = {}
    total_area = total_length = 0.0
    for building in scene["buildings"]:
        way = building["way"]
        if way in replaced_buildings:
            continue
        footprint = Polygon(building["fp"])
        if not footprint.is_valid or not removal.intersects(footprint):
            continue
        removed = footprint.intersection(removal).area
        if removed < 0.05:
            continue
        difference = footprint.difference(removal)
        old_boundary = footprint.boundary
        ridge = gable_ridge(building)
        new_edges = []
        for remainder in getattr(difference, "geoms", [difference]):
            if remainder.geom_type != "Polygon" or remainder.area < 0.05:
                continue
            polygon = orient(remainder, sign=1.0)
            for ring in (polygon.exterior, *polygon.interiors):
                for a, b in zip(ring.coords, list(ring.coords)[1:]):
                    edge = LineString([a, b])
                    if edge.length < 0.025 or old_boundary.distance(edge.interpolate(0.5, normalized=True)) < 0.002:
                        continue
                    crossing = edge.intersection(ridge) if ridge is not None else None
                    if crossing and crossing.geom_type == "Point" and 1e-5 < edge.project(crossing) < edge.length - 1e-5:
                        middle = crossing.coords[0]
                        new_edges.extend(([a, middle], [middle, b]))
                    else:
                        new_edges.append([a, b])
                    total_length += edge.length
        if new_edges:
            prepared[str(way)] = {"segments": new_edges, "removed_area_m2": round(removed, 3)}
            total_area += removed
    CAPS.parent.mkdir(exist_ok=True)
    receipt = {"schema": 1, "clearance_sha256": clearance_digest(rings), "buildings": prepared}
    CAPS.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(prepared)} frontage caps, {total_length:.2f} m of new edges, {total_area:.2f} m² cut.")


def append_frontage_caps(originals, prepared, collection):
    """Create the wall faces omitted by a planar cut, retaining the existing roofs."""
    import bpy
    from mathutils import Vector

    from L2_facades import planar_uv

    if prepared.get("schema") != 1:
        raise ValueError("Unsupported road-frontage cap receipt")
    specs = prepared["buildings"]
    result = []
    for original in originals:
        match = SOURCE_BUILDING.match(original.name)
        if not match or match[1] not in specs or original.type != "MESH" or original.get("superseded_by"):
            continue
        way = match[1]
        if not original.data.materials or original.data.materials[0] is None:
            raise ValueError(f"Mapped building {way} has no wall material")
        world = original.matrix_world
        inverse = world.inverted()
        down = inverse.to_3x3() @ Vector((0.0, 0.0, -1.0))
        source_height = float(original["height_m"])
        vertices, faces = [], []

        for a, b in specs[way]["segments"]:
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz)
            count = max(1, math.ceil(length / 0.4))
            nx, nz = -dz / length, dx / length
            for step in range(count + 1):
                fraction = step / count
                x, z = a[0] + dx * fraction, a[1] + dz * fraction
                sample = min(max(fraction, 0.002), 0.998)
                origin = Vector((a[0] + dx * sample + nx * 0.006,
                                 -(a[1] + dz * sample + nz * 0.006), source_height + 8.0))
                hit, local_point, _, _ = original.ray_cast(inverse @ origin, down)
                height = (world @ local_point).z if hit else 0.0
                if height < 0.5:
                    height = source_height
                # The sub-centimetre inset avoids coincident boundary rasterization.
                x, z = x + nx * 0.002, z + nz * 0.002
                start = len(vertices)
                vertices.extend(((x, -z, 0.0), (x, -z, height)))
                if step:
                    faces.append((start - 2, start - 1, start + 1, start))

        if not faces:
            continue
        name = f"V1_RoadEdge_{way}"
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(original.data.materials[0])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        obj["osm_way"] = int(way)
        collection.objects.link(obj)
        planar_uv(obj, {0: 3.0})
        result.append(obj)
    return result


if __name__ == "__main__":
    prepare()
