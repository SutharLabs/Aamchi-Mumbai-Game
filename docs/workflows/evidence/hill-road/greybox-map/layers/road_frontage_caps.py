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


def clearance_rules():
    """Load the exporter’s shared geometry rules without launching Blender."""
    import numpy as np
    from ranwar_ground_surfaces import coordinates, foundation_roads, game_xz, side_road_stubs, veronica_street_paths

    definitions = {"point_in_ring", "KeepOut", "VisualClearance"}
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
        "veronica_street_paths": veronica_street_paths,
    }
    exec(compile(ast.Module(body=body, type_ignores=[]), str(BUILDER), "exec"), scope)
    return scope["KeepOut"], scope["VisualClearance"]


def clearance_rings(scene):
    keep_out, visual_clearance = clearance_rules()
    return visual_clearance(keep_out(scene)).rings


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
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    from ranwar_ground_surfaces import veronica_street_paths

    scene = json.loads(SCENE.read_text(encoding="utf-8"))
    replaced_buildings = set(json.loads(KITS.read_text(encoding="utf-8"))["replace_buildings"])
    replaced_buildings.update(SHOP_SHELLS | {DEJA_VU, 1019698315})  # The bakery has its own walk-in frontage.
    rings = clearance_rings(scene)
    removal = unary_union([Polygon(ring) for ring in rings])
    veronica = unary_union([LineString(path).buffer(half, cap_style="flat", quad_segs=12)
                            for path, half in veronica_street_paths(scene)])
    source_road = unary_union([LineString(road["xz"]).buffer(road["w"] / 2, cap_style="flat", quad_segs=12)
                               for road in scene["road_lines"] if road["name"] == "Veronica Street"])
    asphalt_gaps = [veronica.difference(source_road.buffer(-0.02))]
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
            prepared[str(way)] = {"segments": new_edges, "removed_area_m2": round(removed, 3),
                                  "roof": building["roof"], "parapet_m": building["parapet"],
                                  "source_outline": list(orient(footprint, sign=1).exterior.coords)}
            total_area += removed
            gap = veronica.intersection(footprint)
            if gap.area > 0.05:
                asphalt_gaps.append(gap.buffer(0.02).intersection(veronica))
    CAPS.parent.mkdir(exist_ok=True)
    asphalt = constrained_delaunay_triangles(unary_union(asphalt_gaps)).geoms
    receipt = {"schema": 1, "clearance_sha256": clearance_digest(rings), "buildings": prepared,
               "veronica_asphalt": [list(orient(face, sign=-1).exterior.coords)[:-1]
                                    for face in asphalt if face.area > 1e-6]}
    CAPS.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(prepared)} frontage caps, {total_length:.2f} m of new edges, {total_area:.2f} m² cut.")


def fit_road_edge_windows(originals, specs, clearance, collection):
    """Re-seat the panes from removed wall runs in their rebuilt frontage."""
    import bpy
    import numpy as np
    from L2_facades import Bucket, Frame, Grid
    from v1_facade_details import pane_faces

    walls = Grid(10.0)
    for way, spec in specs.items():
        if spec.get("roof") != "flat":
            continue
        outline = spec["source_outline"]
        for a, b in zip(outline, outline[1:]):
            start = np.asarray(a)
            unit = np.asarray(b) - start
            length = np.linalg.norm(unit)
            if length < 1.5:
                continue
            unit /= length
            normal = unit[::-1] * (1, -1)
            walls.add((way, start, unit, normal, length),
                      min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))

    glass_material = next(obj.data.materials[0] for obj in originals if obj.name.startswith("L2_window_glass_"))
    frame_material = next(obj.data.materials[0] for obj in originals if obj.name.startswith("L2_frames_and_balconies_"))
    glass = Bucket("RoadEdgeWindowGlass", glass_material)
    frame = Bucket("RoadEdgeWindowFrames", frame_material)
    for pane in pane_faces(originals, "L2_window_glass_"):
        support = pane.center - pane.normal * 0.065
        nearby = walls.near(*support, 0.2)
        if not nearby or not clearance.contains_point(support):
            continue
        half = pane.width / 2
        for way, start, unit, normal, length in nearby:
            if (normal @ pane.normal < 0.97 or abs((support - start) @ normal) > 0.08
                    or not half <= (support - start) @ unit <= length - half):
                continue
            closest = None
            for a, b in specs[way]["segments"]:
                origin = np.asarray(a)
                tangent = np.asarray(b) - origin
                span = np.linalg.norm(tangent)
                if span < pane.width + 0.32:
                    continue
                tangent /= span
                outward = tangent[::-1] * (1, -1)
                along = (support - origin) @ tangent
                distance = (support - origin) @ outward
                if (outward @ normal < 0.85 or not half + 0.12 <= along <= span - half - 0.12
                        or not 0.03 < distance < 4.0):
                    continue
                if closest is None or distance < closest[0]:
                    closest = distance, origin + along * tangent, tangent, outward
            if closest is None:
                continue
            _, center, tangent, outward = closest
            # The rebuilt wall is inset 2 mm. A low-profile frame leaves the
            # glass sitting on that wall with sufficient vehicle clearance.
            mount = Frame(center - outward * 0.004, tangent, outward)
            mount.box(frame, -half - 0.055, half + 0.055, pane.bottom - 0.055, pane.top + 0.055,
                      0.0, 0.021, "FLRTB")
            mount.quad(glass, -half, half, pane.bottom, pane.top, 0.024)
            mount.quad(frame, -0.022, 0.022, pane.bottom, pane.top, 0.027)
            break

    result = [actor for bucket in (frame, glass) if (actor := bucket.build(collection)) is not None]
    for actor in result:
        actor["lod"] = 0
        actor["bandra_section"] = "near"
    return result


def append_frontage_caps(originals, prepared, collection, clearance):
    """Create the wall faces omitted by a planar cut, retaining the existing roofs."""
    import bpy
    from mathutils import Vector

    from L2_facades import planar_uv

    if prepared.get("schema") != 1:
        raise ValueError("Unsupported road-frontage cap receipt")
    specs = prepared["buildings"]
    result = []
    fitted_specs = {}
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
        spec = specs[way]
        parapet = spec.get("parapet_m", 0.0)
        vertices, faces = [], []

        for a, b in spec["segments"]:
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz)
            count = max(1, math.ceil(length / 0.4))
            nx, nz = -dz / length, dx / length
            section = []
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
                section.append((x, z, height))

            # A new perimeter edge cuts through the recessed terrace deck.
            # Continue its masonry up to the existing rim, then wrap the top
            # and the inner return over the deck with a solid wall thickness.
            terrace = parapet > 0.0 and min(height for _, _, height in section) < source_height - 0.1
            if terrace:
                start = len(vertices)
                for step, (x, z, height) in enumerate(section):
                    index = len(vertices)
                    vertices.extend(((x, -z, 0.0), (x, -z, source_height),
                                     (x + nx * 0.18, -(z + nz * 0.18), source_height),
                                     (x + nx * 0.18, -(z + nz * 0.18), height - 0.01)))
                    if step:
                        faces.extend(((index - 4, index - 3, index + 1, index),
                                      (index - 3, index - 2, index + 2, index + 1),
                                      (index - 2, index - 1, index + 3, index + 2)))
                end = len(vertices) - 4
                faces.extend(((start, start + 3, start + 2, start + 1),
                              (end, end + 1, end + 2, end + 3)))
            else:
                start = len(vertices)
                for x, z, height in section:
                    vertices.extend(((x, -z, 0.0), (x, -z, height)))
                for index in range(start + 2, len(vertices), 2):
                    faces.append((index - 2, index - 1, index + 1, index))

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
        fitted_specs[way] = spec

    asphalt = prepared.get("veronica_asphalt", [])
    if asphalt:
        carriageway = next(obj for obj in originals if obj.name == "carriageway")
        vertices = [(x, -z, 0.0405) for face in asphalt for x, z in face]
        faces = [tuple(range(i, i + 3)) for i in range(0, len(vertices), 3)]
        mesh = bpy.data.meshes.new("V1_VeronicaStreetAsphalt")
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(carriageway.data.materials[0])
        mesh.update()
        obj = bpy.data.objects.new(mesh.name, mesh)
        obj["bandra_section"] = "ground"
        obj["bandra_collision"] = True
        collection.objects.link(obj)
        planar_uv(obj, {0: 4.0})
        result.append(obj)
    return result + fit_road_edge_windows(originals, fitted_specs, clearance, collection)


if __name__ == "__main__":
    prepare()
