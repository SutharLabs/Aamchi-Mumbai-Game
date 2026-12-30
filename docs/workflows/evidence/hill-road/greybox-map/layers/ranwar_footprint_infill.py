"""Fill independently corroborated gaps in the installed Ranwar building layout."""

import argparse
import json
import math
from pathlib import Path

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import split, unary_union
from shapely.strtree import STRtree

from vaidya_context import MODERN, WIDE, load_map


LAYERS = Path(__file__).resolve().parent
REGISTRY = LAYERS / "ranwar_footprint_infill.json"
ROAD_HALF_WIDTHS = {"pedestrian": 1.45, "steps": 1.05, "footway": 1.08, "path": 1.08,
                    "service": 1.9, "cycleway": 1.15, "living_street": 1.8, "residential": 2.35,
                    "unclassified": 2.6, "tertiary": 3.1, "secondary": 3.45}
PLASTER = ("mat_L2_wall_off_white", "mat_L2_wall_cream", "mat_L2_wall_pale_yellow")
FLOOR_HEIGHT = 3.05
GROUND_LEVEL = -0.035
FRONTAGE_DEPTHS = {"paired_balconies": 0.64, "recessed_bays": 0.18, "caged_balconies": 0.27,
                   "circle_trim": 0.17, "classroom_bands": 0.18, "hostel_end": 0.085}


def protected_network(scene, keep_out, bandra_junction, mapped):
    """Use both paved faces and map centerlines, including alleys beyond the older greybox."""
    pavement = [Polygon(face) for key in ("carriageway", "footway", "sidewalk")
                for face in scene["roads"].get(key, ())]
    lanes = [(points, float(half)) for (points, _), half in zip(keep_out.paths, keep_out.path_half_widths, strict=True)]
    lanes.extend((entry["xz"], float(entry["w"]) / 2) for entry in scene.get("road_lines", ()))
    lanes.extend((entry["points"], float(entry["width_m"]) / 2)
                 for entry in bandra_junction.get("roads", ()))
    lanes.extend((points, ROAD_HALF_WIDTHS.get(tags["highway"], 3.0)) for tags, points in mapped.values()
                 if tags.get("highway") not in (None, "construction") and tags.get("layer", "0") == "0")
    pavement.extend(LineString(points).buffer(half + 0.18) for points, half in lanes if len(points) >= 2)
    return STRtree(pavement)


def map_direction(heading):
    bearing = math.radians(heading)
    east, north = math.sin(bearing), math.cos(bearing)
    return (0.11401 * east - 0.99347 * north, -0.99347 * east - 0.11401 * north)


def street_front(footprint, heading):
    outward = map_direction(heading)
    ring = list(footprint.exterior.coords)
    edges = list(zip(ring, ring[1:]))

    def score(edge):
        (ax, az), (bx, bz) = edge
        dx, dz = bx - ax, bz - az
        length = math.hypot(dx, dz)
        alignment = (outward[0] * dz - outward[1] * dx) / length
        return alignment * min(length / 5.0, 1.0)

    return max(edges, key=score)


def frontage_projection(record, footprint, network, parcels, parcel_ways, thresholds):
    first, second = street_front(footprint, record["facade_heading"])
    ax, az = first
    dx, dz = second[0] - ax, second[1] - az
    length = math.hypot(dx, dz)
    nx, nz = dz / length, -dx / length
    requested_depth = record.get("facade_depth_m", FRONTAGE_DEPTHS[record["facade_style"]])
    for depth in (requested_depth, min(requested_depth * 0.75, 0.12)):
        strip = Polygon([(ax + fraction * dx + offset * nx, az + fraction * dz + offset * nz)
                         for fraction, offset in ((0.12, 0.0), (0.88, 0.0), (0.88, depth), (0.12, depth))])
        if len(network.query(strip, predicate="dwithin", distance=0.08)):
            continue
        if len(thresholds.query(strip, predicate="dwithin", distance=0.6)):
            continue
        if any(record["osm_way"] != parcel_ways[index] and strip.intersection(parcels.geometries[index]).area > 0.002
               for index in parcels.query(strip, predicate="intersects")):
            continue
        return (first, second), depth
    return (first, second), 0.0


def plan_infill(scene, keep_out, bandra_junction, playable_outline, access):
    """Reject a candidate if the current map geometry invalidates its reviewed position."""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    wide, modern = load_map(WIDE), load_map(MODERN)
    mapped = wide | modern
    boundary = Polygon(playable_outline)
    if not boundary.is_valid:
        raise ValueError("Footprint infill needs the final valid playable outline.")
    inner_boundary = boundary.buffer(-2.0)
    known = {building["way"] for building in scene["buildings"]}
    network = protected_network(scene, keep_out, bandra_junction, mapped)
    thresholds = STRtree([Point(point["x"], point["z"]) for point in access])
    lands = [(way, Polygon(ring)) for way, (tags, ring) in mapped.items()
             if len(ring) >= 4 and ring[0] == ring[-1] and tags.get("building") not in (None, "no")]
    parcel_ways = [way for way, _ in lands]
    parcels = STRtree([polygon for _, polygon in lands])
    sites, rejected = [], {}
    for record in registry["buildings"]:
        way = record["osm_way"]
        snapshot = modern if record["snapshot"] == "2026-11-20" else wide
        if way in known or way not in snapshot:
            rejected[way] = "an existing shell or a different pinned snapshot now owns the way"
            continue
        tags, points = snapshot[way]
        footprint = orient(Polygon(points), sign=1.0)
        reviewed_area = record.get("reviewed_area_m2")
        area_matches = (32 < footprint.area < 530 if reviewed_area is None
                        else math.isclose(footprint.area, reviewed_area, rel_tol=0.02))
        if not footprint.is_valid or not area_matches or not inner_boundary.covers(footprint):
            rejected[way] = "invalid footprint or outside reviewed playable limits"
        elif len(network.query(footprint, predicate="dwithin", distance=0.28)):
            rejected[way] = "within the protected road or walkway clearance"
        elif len(thresholds.query(footprint, predicate="dwithin", distance=1.3)):
            rejected[way] = "within a registered threshold approach"
        elif any(way != parcel_ways[index] and footprint.intersection(parcels.geometries[index]).area > 0.04
                 for index in parcels.query(footprint, predicate="intersects")):
            rejected[way] = "overlapping another mapped shell"
        elif tags.get("building:levels") and tags["building:levels"] != str(record["floors"]):
            rejected[way] = "mapped storey count changed"
        else:
            if "facade_style" in record:
                edge, depth = frontage_projection(record, footprint, network, parcels, parcel_ways, thresholds)
                record = {**record, "front_edge": edge, "front_depth": depth}
            sites.append((record, footprint))
    return sites, rejected


def shell_faces(footprint, floors, *, roof_height=None, ridge=None):
    """Return the closed footprint envelope with no roof projection beyond the survey ring."""
    top = floors * FLOOR_HEIGHT if roof_height is None else roof_height
    roof_parts = (footprint,)
    outer = footprint
    def elevation(x, z):
        return top

    if ridge is not None:
        along_x, along_z = map_direction(ridge["heading"])
        center_x, center_z = footprint.centroid.coords[0]
        span = math.hypot(*[b - a for a, b in zip(footprint.bounds[:2], footprint.bounds[2:])])
        ridge_line = LineString([(center_x + offset * along_x, center_z + offset * along_z)
                                 for offset in (-span, span)])
        roof_parts = tuple(split(footprint, ridge_line).geoms)
        outer = orient(unary_union(roof_parts), sign=1.0)

        def cross_offset(x, z):
            return (x - center_x) * along_z - (z - center_z) * along_x

        offsets = [cross_offset(x, z) for x, z in outer.exterior.coords]
        west, east = -min(offsets), max(offsets)

        def elevation(x, z):
            offset = cross_offset(x, z)
            fraction = abs(offset) / (west if offset < 0 else east)
            return top + ridge["rise_m"] * max(0.0, 1.0 - fraction)

    ring = list(outer.exterior.coords)
    for first, second in zip(ring, ring[1:]):
        dx, dz = second[0] - first[0], second[1] - first[1]
        section = [(first[0], -first[1], GROUND_LEVEL), (second[0], -second[1], GROUND_LEVEL),
                   (second[0], -second[1], elevation(*second)), (first[0], -first[1], elevation(*first))]
        yield section, (dz, dx, 0.0), False
    for part in roof_parts:
        for face in constrained_delaunay_triangles(part).geoms:
            ring = list(face.exterior.coords)[:-1]
            yield [(x, -z, GROUND_LEVEL) for x, z in ring], (0.0, 0.0, -1.0), False
            yield [(x, -z, elevation(x, z)) for x, z in ring], (0.0, 0.0, 1.0), True


BALCONY_RAIL_HEIGHTS = {"paired_balconies": 1.02, "caged_balconies": 1.50}


def balcony_spans(length, style):
    spans = ((0.13, 0.43), (0.57, 0.87)) if style == "paired_balconies" else ((0.13, 0.87),)
    return [(start * length, end * length) for start, end in spans]


def build_reference_balcony_returns(record, collection, iron_material):
    """Join both ends of each projected rail to the building in the existing finish."""
    from L2_facades import Bucket, Frame

    style = record.get("facade_style")
    depth = record.get("front_depth", 0.0)
    if style not in BALCONY_RAIL_HEIGHTS or depth <= 0.0 or record["floors"] < 2:
        return None
    first, second = record["front_edge"]
    length = math.dist(first, second)
    dx, dz = ((b - a) / length for a, b in zip(first, second))
    frame = Frame(first, (dx, dz), (dz, -dx))
    name = f"V1_FootprintInfill_{record['osm_way']}_balcony_returns"
    rails = Bucket(name, iron_material)
    floors = record["floors"]
    storey = record.get("roof_height_m", floors * FLOOR_HEIGHT) / floors
    rail_height = BALCONY_RAIL_HEIGHTS[style]
    back, front = 0.003, depth - 0.028
    for floor in range(1, floors):
        base = floor * storey
        for start, end in balcony_spans(length, style):
            for left in (start, end - 0.037):
                right = left + 0.037
                frame.box(rails, left, right, base + rail_height, base + rail_height + 0.036, back, front, "FKLRTB")
                frame.box(rails, left, right, base + 0.17, base + 0.203, back, front, "FKLRTB")
                post_count = max(2, 1 + math.ceil((front - back) / 0.19))
                for index in range(post_count):
                    d = back + 0.017 + (front - back - 0.034) * index / (post_count - 1)
                    frame.box(rails, left, right, base + 0.08, base + rail_height, d - 0.017, d + 0.017, "FKLRTB")
    obj = rails.build(collection)
    obj["bandra_section"] = "architecture"
    obj["source_osm_way"] = record["osm_way"]
    return obj


def reference_frontage(frame, length, record, trim, accent, iron, glass):
    """Use only the façade features resolved by the dated public view."""
    style, depth, floors = (record[key] for key in ("facade_style", "front_depth", "floors"))
    if depth == 0.0:
        return
    start, end = 0.13 * length, 0.87 * length
    z_top = record.get("roof_height_m", floors * FLOOR_HEIGHT)
    storey = z_top / floors
    frame.box(trim, start, end, z_top - 0.16, z_top + 0.14, 0.0, min(depth, 0.16))
    if style == "paired_balconies":
        center = length * 0.5
        frame.box(accent, center - 0.19, center + 0.19, 0.45, z_top - 0.13, 0.0, 0.085)
    if style == "classroom_bands" and depth > 0.5:
        left, right = length * 0.33, length * 0.67
        frame.quad(glass, left, right, 0.17, 2.85, 0.047)
        frame.box(trim, left - 0.18, right + 0.18, 3.01, 3.25, 0.0, depth)
    for floor in range(floors):
        base = floor * storey
        if style == "hostel_end":
            width = min(0.82, length * 0.16)
            center = length * 0.50
            frame.box(accent, center - width, center + width, base + 0.55,
                      base + storey - 0.38, 0.0, min(depth, 0.044))
            frame.quad(glass, center - width * 0.68, center + width * 0.68,
                       base + 0.82, base + storey - 0.57, min(depth, 0.055))
        elif style == "classroom_bands":
            if floor == 0 and depth > 0.5:
                continue
            frame.box(trim, 0.065 * length, 0.935 * length, base + 0.61, base + 0.82, 0.0, min(depth, 0.19))
            count = record.get("front_bays", max(2, round(length * 0.82 / 2.40)))
            step = (end - start) / count
            for index in range(count):
                left = start + index * step
                frame.quad(trim, left + 0.08, left + step - 0.08,
                           base + 0.91, base + storey - 0.43, 0.032)
                frame.quad(glass, left + 0.16, left + step - 0.16,
                           base + 1.01, base + storey - 0.53, 0.041)
        elif style in BALCONY_RAIL_HEIGHTS:
            if floor == 0:
                if style == "caged_balconies":
                    frame.quad(glass, start, end, 0.15, 2.5, 0.043)
                    for fraction in (0.14, 0.39, 0.62, 0.86):
                        x = fraction * length
                        frame.box(trim, x - 0.10, x + 0.10, 0.08, 2.55, 0.045, min(depth, 0.22))
                continue
            for a, b in balcony_spans(length, style):
                frame.box(trim, a, b, base - 0.11, base + 0.08, 0.0, depth)
                high = BALCONY_RAIL_HEIGHTS[style]
                frame.box(iron, a, b, base + high, base + high + 0.036, depth - 0.045, depth)
                frame.box(iron, a, b, base + 0.17, base + 0.203, depth - 0.045, depth)
                count = max(3, math.ceil((b - a) / 0.26))
                for index in range(count):
                    x = a + (b - a) * (index + 0.5) / count
                    frame.box(iron, x - 0.018, x + 0.018, base + 0.18, base + high, depth - 0.041, depth)
            if style == "paired_balconies":
                y = base + 1.44
                iron.face([frame.p(a, b, 0.091) for a, b in ((center - 0.10, y), (center, y - 0.14),
                                                               (center + 0.10, y), (center, y + 0.14))], frame.nb)
        elif style == "recessed_bays":
            for frac in (0.14, 0.40, 0.65, 0.86):
                x = frac * length
                frame.box(trim, x - 0.053, x + 0.053, base + 0.40, base + 2.66, 0.0, depth)
            for y in (base + 0.39, base + 2.65):
                frame.box(trim, start, end, y - 0.053, y + 0.053, 0.0, depth)
            frame.quad(glass, length * 0.687, length * 0.809, base + 0.65, base + 2.35, 0.045)
            for i in range(8):
                y = base + 0.69 + 0.22 * i
                frame.box(accent, length * 0.687, length * 0.809, y, y + 0.075, 0.046, min(depth, 0.11))
        else:
            frame.box(accent, start, end, base + 0.68, base + 0.81, 0.035, depth)
            for fraction in (0.28, 0.72):
                x, y = fraction * length, base + 0.41
                for index in range(12):
                    a, b = (index + 0) * math.tau / 12, (index + 1) * math.tau / 12
                    ring = [frame.p(x + radius * math.cos(angle), y + radius * math.sin(angle), depth)
                            for radius, angle in ((0.15, a), (0.15, b), (0.112, b), (0.112, a))]
                    accent.face(ring, frame.nb)


def reference_roof_cap(bucket, footprint, top, style):
    if style not in {"paired_balconies", "caged_balconies", "circle_trim"}:
        return
    center = footprint.buffer(-0.9).representative_point()
    cap = box(center.x - 0.95, center.y - 0.55, center.x + 0.95, center.y + 0.55)
    if not footprint.buffer(-0.25).covers(cap):
        return
    ring = list(orient(cap, sign=1.0).exterior.coords)
    rise = 1.06 if style == "circle_trim" else 0.40
    for first, second in zip(ring, ring[1:]):
        dx, dz = second[0] - first[0], second[1] - first[1]
        bucket.face([(x, -z, height) for (x, z), height in ((first, top), (second, top),
                                                          (second, top + rise), (first, top + rise))], (dz, dx, 0.0))
    bucket.face([(x, -z, top + rise) for x, z in ring[:-1]], (0.0, 0.0, 1.0))


def reference_court(footprint, top, marking, fencing):
    """Fit the photographed court furniture and markings inside the roof."""
    from L2_facades import Frame

    perimeter = orient(footprint.buffer(-0.30, join_style="mitre"), sign=1.0)
    ring = list(perimeter.exterior.coords)
    longest = max(zip(ring, ring[1:]), key=lambda segment: math.dist(*segment))
    ax, az = longest[0]
    bx, bz = longest[1]
    width = math.dist(*longest)
    dx, dz = (bx - ax) / width, (bz - az) / width
    nx, nz = -dz, dx
    inside = [(x - ax) * nx + (z - az) * nz for x, z in ring]
    depth = max(inside)
    lines = [(station - 0.002, station + 0.002, 0.19, 0.81) for station in (0.20, 0.50, 0.80)]
    lines.extend((0.20, 0.80, station - 0.003, station + 0.003) for station in (0.19, 0.81))
    for left, right, near, far in lines:
        strip = Polygon([(ax + u * width * dx + v * depth * nx, az + u * width * dz + v * depth * nz)
                         for u, v in ((left, near), (right, near), (right, far), (left, far))])
        for face in constrained_delaunay_triangles(strip.intersection(perimeter)).geoms:
            marking.face([(x, -z, top + 0.023) for x, z in list(face.exterior.coords)[:-1]], (0.0, 0.0, 1.0))
    for (ax, az), (bx, bz) in zip(ring, ring[1:]):
        length = math.hypot(bx - ax, bz - az)
        if length < 0.1:
            continue
        dx, dz = (bx - ax) / length, (bz - az) / length
        edge = Frame((ax, az), (dx, dz), (dz, -dx))
        edge.box(marking, 0.0, length, top, top + 0.26, 0.0, 0.12)
        posts = max(1, math.ceil(length / 3.0))
        for count in range(posts):
            pos = length * count / posts
            edge.box(fencing, pos, min(length, pos + 0.042), top + 0.18, top + 1.95, 0.0, 0.044)
        edge.box(fencing, 0.0, length, top + 1.87, top + 1.91, 0.0, 0.039)


def build_footprint_infill(scene, keep_out, bandra_junction, playable_outline, access, collection):
    import bpy
    from L2_facades import Bucket, Frame
    from district_review_paint import facade_paint_materials
    from kgn_palace_gate import KGN_PALACE_WAY, build_kgn_palace_gate
    from solid_architecture import mark_closed_solid

    sites, rejected = plan_infill(scene, keep_out, bandra_junction, playable_outline, access)
    objects = []
    for record, footprint in sites:
        way, floors = record["osm_way"], record["floors"]
        height = record.get("roof_height_m", floors * FLOOR_HEIGHT)
        storey = height / floors
        name = f"V1_FootprintInfill_{way}"
        paint = facade_paint_materials(way)
        shell = Bucket(name, paint.get("body") or bpy.data.materials[record.get("body_material", PLASTER[way % len(PLASTER)])])
        roof = Bucket(f"{name}_roof", paint.get("roof") or bpy.data.materials[record.get("roof_material", "mat_L2_roof_concrete")])
        glass = Bucket(f"{name}_window", paint.get("glass") or bpy.data.materials["mat_L2_glass"])
        trim = Bucket(f"{name}_trim", paint.get("trim") or bpy.data.materials["mat_L2_wall_off_white"])
        accent = Bucket(f"{name}_accent", paint.get("accent") or bpy.data.materials[record.get("accent_material", "mat_L2_wall_cream")])
        iron = Bucket(f"{name}_rail", paint.get("iron") or bpy.data.materials["mat_L2_iron"])
        for points, normal, top in shell_faces(footprint, floors, roof_height=height, ridge=record.get("ridge")):
            shell.face(points, normal)
            if top:
                roof.face([(x, z, y + 0.012) for x, z, y in points], normal)
        ring = list(footprint.exterior.coords)
        for (ax, az), (bx, bz) in zip(ring, ring[1:]):
            length = math.hypot(bx - ax, bz - az)
            if length < 3.0:
                continue
            dx, dz = (bx - ax) / length, (bz - az) / length
            facade = Frame((ax, az), (dx, dz), (dz, -dx))
            is_front = record.get("front_edge") == ((ax, az), (bx, bz))
            style = record.get("facade_style")
            if is_front:
                reference_frontage(facade, length, record, trim, accent, iron, glass)
            if record.get("blank_outer_walls") or (is_front and style in {"hostel_end", "classroom_bands"}):
                continue
            bays = max(1, round(length / 3.0))
            width = min(0.65, length / bays * 0.27)
            for floor in range(floors):
                base = floor * storey + 0.95
                for bay in range(bays):
                    center = length * (bay + 0.5) / bays
                    facade.quad(trim, center - width - 0.085, center + width + 0.085,
                                base - 0.085, base + 1.24, 0.026)
                    facade.quad(glass, center - width, center + width, base, base + 1.16, 0.032)
        reference_roof_cap(roof, footprint, height, record.get("facade_style"))
        if record.get("roof_court"):
            reference_court(footprint, height, trim, iron)
        solid = mark_closed_solid(shell.build(collection))
        solid["osm_way"] = way
        objects.append(solid)
        for detail in (roof, trim, glass, accent, iron):
            obj = detail.build(collection)
            if obj is not None:
                obj["bandra_section"] = "architecture"
                obj["source_osm_way"] = way
                objects.append(obj)
        balcony_returns = build_reference_balcony_returns(record, collection, iron.mat)
        if balcony_returns is not None:
            objects.append(balcony_returns)
        if way == KGN_PALACE_WAY:
            objects.extend(build_kgn_palace_gate(collection))
    print("RANWAR_FOOTPRINT_INFILL", json.dumps({"built_ways": [row["osm_way"] for row, _ in sites],
                                                 "rejected": rejected}), flush=True)
    return objects


if __name__ == "__main__":
    from road_frontage_caps import clearance_rules

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("area", type=Path, help="installed area.json used to validate the candidate locations")
    args = parser.parse_args()
    area = json.loads(args.area.read_text(encoding="utf-8"))
    scene = json.loads((LAYERS.parent / "scene.json").read_text(encoding="utf-8"))
    keep_out, _ = clearance_rules()
    sites, rejected = plan_infill(scene, keep_out(scene), area["bandra_junction"],
                                 area["playable_outline_xz"], area["access_points"])
    building_rows = [{"way": row["osm_way"], "name": row["reference_name"],
                      "floor_area_m2": round(footprint.area, 2),
                      "shell_faces": len(list(shell_faces(footprint, row["floors"], roof_height=row.get("roof_height_m"),
                                                          ridge=row.get("ridge")))),
                      "frontage_projection_m": row.get("front_depth")}
                     for row, footprint in sites]
    print(json.dumps({"buildings": building_rows, "rejected": rejected}, indent=2))
