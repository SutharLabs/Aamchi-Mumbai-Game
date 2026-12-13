"""Continue the mapped Bandstand frontage beyond the current play boundary."""

import math
import random

from vaidya_context import WIDE, load_map, pieces
from vaidya_roads import OSM


COASTLINE_WAY = 1459343479
SEAFRONT_ROADS = (39480556, 783730700)
PROMENADE_WAY = 31184544
SEAFRONT_LANE_WIDTH = 6.0
FIRST_BANK = (-6.693, 345.673)
LAST_BANK = (892.208, 861.348)
TURNAROUND = (39.38, 352.63)
ROAD_WIDTHS = {"secondary": 6.6, "tertiary": 6.0, "residential": 4.8,
               "unclassified": 4.6, "living_street": 3.8, "service": 3.2}
PATH_WIDTHS = {"footway": 1.9, "cycleway": 2.1, "pedestrian": 2.5, "path": 1.5, "steps": 1.6}


def faces(shape, height, cell_size=None):
    """Sample surface heights in small cells so each coastal tile can cull independently."""
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import box
    from shapely.prepared import prep

    if shape.is_empty:
        return []
    if cell_size:
        low_x, low_z, high_x, high_z = shape.bounds
        cells = (box(x * cell_size, z * cell_size, (x + 1) * cell_size, (z + 1) * cell_size)
                 for z in range(math.floor(low_z / cell_size), math.ceil(high_z / cell_size))
                 for x in range(math.floor(low_x / cell_size), math.ceil(high_x / cell_size)))
        prepared = prep(shape)
        regions = (shape.intersection(cell) for cell in cells if prepared.intersects(cell))
    else:
        regions = (shape,)
    return [[(x, z, height(x, z)) for x, z in list(triangle.exterior.coords)[:-1]]
            for region in regions
            for part in pieces(region, "Polygon")
            for triangle in constrained_delaunay_triangles(part).geoms
            if triangle.area > 0.00001]


def building_levels(tags, footprint):
    count = tags.get("building:levels", "")
    if count.isdecimal() and 1 <= int(count) <= 40:
        return int(count), True
    use = tags["building"]
    if use in {"house", "bungalow", "hut", "shed", "garage"}:
        return (1 if use in {"hut", "shed", "garage"} else 2), False
    if use == "apartments":
        return (4 if footprint.area < 220 else 6), False
    return (1 if footprint.area < 90 else 3), False


def repair_turnaround_cap(asphalt, walk, mapped):
    """Replace the wraparound curb on the real continuation, behind the drive endpoint."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    corridor = unary_union([mapped(way).buffer(SEAFRONT_LANE_WIDTH / 2, quad_segs=3)
                             for way in SEAFRONT_ROADS])
    near_turnaround = box(-20.0, TURNAROUND[1] + 1.37, 95.0, 385.5)
    cap = walk.intersection(corridor).intersection(near_turnaround)
    if not 10.0 < cap.area < 32.0 or asphalt.distance(cap) > 0.01:
        raise ValueError("Bandstand's mapped road no longer matches the current turnaround curb.")
    return asphalt.union(cap), walk.difference(cap), cap.area


def prepare_peninsula(existing_shore, playable, asphalt, walk, retained_buildings):
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    wide = load_map(WIDE)
    mapped = wide | load_map(OSM)
    raw_shore = wide[COASTLINE_WAY][1]

    def shore_index(point):
        index = min(range(len(raw_shore)), key=lambda i: math.dist(point, raw_shore[i]))
        if math.dist(raw_shore[index], point) > 0.03:
            raise ValueError("A Bandstand coastline anchor is outside the pinned survey.")
        return index

    first = shore_index(FIRST_BANK)
    seam = shore_index(existing_shore[-1])
    last = shore_index(LAST_BANK)
    shoreline = (*existing_shore, *raw_shore[seam + 1:last + 1])
    if not first < seam < last or any(a[1] >= b[1] for a, b in zip(shoreline, shoreline[1:])):
        raise ValueError("Bandstand's west coast is no longer an ordered ocean boundary.")
    coast = LineString(raw_shore[first:last + 1])
    shore_extension = LineString(raw_shore[seam:last + 1])
    # A landward visual corridor between the real coastline and the hill
    # parcels contains the public road, the promenade and nearby internal lanes.
    setting = coast.buffer(-165.0, single_sided=True, quad_segs=5)
    existing = unary_union([Polygon(site["ring"]) for site in retained_buildings])
    active = unary_union((playable, asphalt, walk))
    land = setting.difference(active).difference(existing.buffer(0.04))
    seam_zone = setting.intersection(playable).intersection(Point(TURNAROUND).buffer(57.0))
    seam_zone = seam_zone.difference(asphalt.union(walk).union(existing))

    def grade(x, z):
        distance_to_shore = coast.distance(Point(x, z))
        seam_blend = min(1.0, max(0.0, (z - 385.0) / 90.0))
        # Until an elevation grid is adopted, use a shallow graded apron
        # that rises inland and joins the established road height smoothly.
        return -0.020 + min(4.8, distance_to_shore * 0.036) * seam_blend

    buildings, footprints, park_shapes = [], [], []
    for way, (tags, ring) in sorted(mapped.items()):
        if len(ring) < 4 or ring[0] != ring[-1]:
            continue
        building = tags.get("building")
        green = tags.get("leisure") in {"park", "garden"} or tags.get("landuse") in {"grass", "greenfield"}
        if not green and (not building or building in {"no", "construction"}):
            continue
        footprint = Polygon(ring)
        if not footprint.is_valid or footprint.area < 9.0 or not setting.intersects(footprint):
            continue
        if green:
            park_shapes.append(footprint.intersection(land))
        if not building or not land.covers(footprint) or existing.distance(footprint) < 0.3:
            continue
        if active.distance(footprint) < 0.42:
            continue
        shell = orient(footprint, sign=1.0)
        count, mapped_height = building_levels(tags, shell)
        center = shell.centroid
        buildings.append({"way": way, "name": tags.get("name", ""), "use": building,
                          "levels": count, "levels_from_map": mapped_height,
                          "height_offset": grade(center.x, center.y),
                          "foundation": min(grade(x, z) for x, z in shell.exterior.coords) - 0.02,
                          "ring": list(shell.exterior.coords)[:-1], "roof": faces(shell, lambda _x, _z: 0.0)})
        footprints.append(shell)
    shells = unary_union(footprints)
    street_traces, path_traces, records = [], [], []
    seam_streets, seam_paths = [], []
    for way, (tags, coordinates) in sorted(mapped.items()):
        highway = tags.get("highway")
        if highway not in ROAD_WIDTHS and highway not in PATH_WIDTHS:
            continue
        if tags.get("layer", "0") != "0" or tags.get("tunnel") not in (None, "no"):
            continue
        clipped = LineString(coordinates).intersection(land)
        if clipped.length < 2.0:
            continue
        road = highway in ROAD_WIDTHS
        width = ROAD_WIDTHS[highway] if road else PATH_WIDTHS[highway]
        if way == PROMENADE_WAY:
            width = 3.1
        if way in SEAFRONT_ROADS:
            width = SEAFRONT_LANE_WIDTH
        trace = clipped.buffer(width / 2.0, quad_segs=3)
        (street_traces if road else path_traces).append(trace)
        if way in {*SEAFRONT_ROADS, PROMENADE_WAY}:
            tie = LineString(coordinates).intersection(setting).buffer(width / 2.0, quad_segs=3)
            (seam_streets if road else seam_paths).append(tie)
        records.append({"way": way, "name": tags.get("name", ""), "type": highway,
                        "width_m": width, "trace_m": round(clipped.length, 2)})

    street = unary_union(street_traces).intersection(land).difference(shells.buffer(0.12))
    footway = unary_union((*path_traces, street.buffer(0.92, quad_segs=3)))
    footway = footway.intersection(land).difference(street.union(shells.buffer(0.16)))
    # Carry the visual pavement across the existing turnaround safety margin.
    # The shared play boundary, physical ground and survey endpoints stay put.
    seam_street = unary_union(seam_streets).intersection(seam_zone)
    seam_walk = unary_union((*seam_paths, seam_street.buffer(0.92, quad_segs=3)))
    seam_walk = seam_walk.intersection(seam_zone).difference(seam_street)
    seam_paving = seam_street.union(seam_walk)
    join_check = Point(TURNAROUND).buffer(57.0)
    if (seam_paving.intersection(asphalt.union(walk)).area > 0.001
            or asphalt.intersection(join_check).distance(seam_street) > 0.01
            or street.intersection(join_check).distance(seam_street) > 0.01):
        raise ValueError("Mapped Bandstand continuation does not meet the rendered turnaround street.")
    parks = unary_union(park_shapes).difference(street.union(footway).union(shells))
    clearance = street.union(footway).buffer(1.35).union(shells.buffer(2.8)).union(active.buffer(1.5))
    available = land.difference(clearance).difference(coast.buffer(2.7))

    rng = random.Random(20261206)
    trees = []
    for station in range(12, int(coast.length) - 18, 16):
        center = coast.interpolate(station)
        ahead = coast.interpolate(station + 1.0)
        dx, dz = ahead.x - center.x, ahead.y - center.y
        for setback in (9.0, 27.0):
            offset = setback + rng.uniform(-2.7, 2.7)
            point = Point(center.x + dz * offset, center.y - dx * offset)
            if not available.covers(point) or any(point.distance(Point(tree[:2])) < 6.5 for tree in trees):
                continue
            style = "palm" if rng.random() < (0.50 if setback < 24 else 0.20) else "spreading"
            trees.append((point.x, point.y, style, rng.uniform(8.4, 15.1),
                          rng.uniform(2.4, 3.3) if style == "palm" else rng.uniform(3.0, 5.1),
                          rng.uniform(0.0, math.tau), grade(point.x, point.y)))

    mapped_ways = {entry["way"] for entry in records}
    if len(buildings) < 20 or not {*SEAFRONT_ROADS, PROMENADE_WAY} <= mapped_ways:
        raise ValueError("The peninsula must retain its mapped public approaches and nearby parcels.")
    new_rock = shore_extension.buffer(7.5, single_sided=True, quad_segs=4)
    fallback = shore_extension.buffer(38.0, single_sided=True, quad_segs=4)
    xmin, zmin, xmax, zmax = land.union(fallback).bounds
    metadata = {"coastline_way": COASTLINE_WAY, "scenery_bounds_xz": [xmin, zmin, xmax, zmax],
                "playable": False, "mapped_road_and_path_ways": records,
                "building_ways": [{"way": site["way"], "name": site["name"], "levels": site["levels"],
                                   "levels_from_map": site["levels_from_map"]} for site in buildings],
                "land_m2": round(land.area, 2), "coast_extension_m": round(shore_extension.length, 2),
                "road_m2": round(street.area, 2), "footway_m2": round(footway.area, 2),
                "visual_seam_m2": round(seam_paving.area, 2),
                "plant_count": len(trees), "building_path_overlap_m2": round(shells.intersection(street.union(footway)).area, 6)}
    ground = land.difference(street.union(footway).union(parks))
    return {"metadata": metadata, "shoreline": shoreline, "buildings": buildings, "trees": trees,
            "ground": faces(ground, grade, 18),
            "green": faces(parks, grade, 18),
            "street": faces(street, lambda x, z: grade(x, z) + 0.065, 18),
            "footway": faces(footway, lambda x, z: grade(x, z) + 0.095, 18),
            "seam_street": faces(seam_street, lambda x, z: grade(x, z) + 0.067, 18),
            "seam_footway": faces(seam_walk, lambda x, z: grade(x, z) + 0.097, 18),
            "rock": faces(new_rock, lambda x, z: -0.020 - 0.079 * shore_extension.distance(Point(x, z)), 12),
            "water": faces(fallback, lambda _x, _z: -0.42, 18)}


def build_peninsula(plan, bucket, add, edge, plant, road_material, footway_material):
    from L2_facades import Bucket, M

    ground = Bucket("Bandra_Peninsula_Land", M("bandra_peninsula_land",
                    (0.64, 0.60, 0.52), 0.97, tex="gen_L1_dirt.png"), 8.0)
    green = Bucket("Bandra_Peninsula_Gardens", M("bandra_peninsula_gardens",
                   (0.56, 0.64, 0.38), 0.97, tex="gen_L1_maidan.png"), 9.0)
    street = Bucket("Bandra_Peninsula_Asphalt", road_material, 2.9)
    walk = Bucket("Bandra_Peninsula_Footpath", footway_material, 1.4)
    stone = bucket("Peninsula_Intertidal_Basalt", (0.113, 0.112, 0.103), 0.93)
    water = bucket("Peninsula_Arabian_Sea_Fallback", (0.068, 0.162, 0.17), 0.47)
    for key, material in (("ground", ground), ("green", green), ("street", street),
                          ("footway", walk), ("seam_street", street), ("seam_footway", walk),
                          ("rock", stone), ("water", water)):
        for triangle in plan[key]:
            material.face([(x, -z, height) for x, z, height in triangle], (0, 0, 1))
    for material in (ground, green, street, walk, stone, water):
        add(material, "ground", scenic=True)

    plaster = [bucket(f"Peninsula_Render_{i}", color, 0.91)
               for i, color in enumerate(((0.57, 0.535, 0.46), (0.69, 0.675, 0.615),
                                          (0.48, 0.505, 0.478), (0.61, 0.538, 0.468)))]
    border = bucket("Peninsula_Floor_Bands", (0.41, 0.399, 0.357), 0.89)
    glass = bucket("Peninsula_Shaded_Glazing", (0.095, 0.145, 0.154), 0.43, 0.1)
    roofs = bucket("Peninsula_Roofs", (0.30, 0.278, 0.246), 0.91)
    for building in plan["buildings"]:
        ring = building["ring"]
        offset = building["height_offset"]
        roof_level = offset + 3.04 * building["levels"]
        exterior = plaster[building["way"] % len(plaster)]
        for triangle in building["roof"]:
            roofs.face([(x, -z, roof_level) for x, z, _ in triangle], (0, 0, 1))
        for a, b in zip(ring, ring[1:] + ring[:1]):
            frame, span = edge(a, b)
            frame.quad(exterior, 0, span, building["foundation"], roof_level + 0.23, 0)
            if span < 2.6:
                continue
            bays = max(1, round(span / 3.05))
            cell = span / bays
            for floor in range(building["levels"]):
                height = offset + floor * 3.04
                for bay in range(bays):
                    low, high = (bay + 0.18) * cell, (bay + 0.82) * cell
                    frame.quad(glass, low, high, height + 0.87, height + 2.53, 0.015)
                    if building["use"] == "apartments" and floor > 0 and (bay + building["way"]) % 3 != 0:
                        frame.box(border, low - 0.11, high + 0.11, height + 0.73, height + 0.86,
                                  0.0, 0.45, "FLRT")
                frame.quad(border, 0, span, height + 0.07, height + 0.19, 0.013)
    for material in (*plaster, border, glass, roofs):
        add(material, "architecture", scenic=True)

    for index, (x, z, style, height, radius, yaw, ground_height) in enumerate(plan["trees"]):
        obj = plant(f"Bandra_Peninsula_Tree_{index:02}", (x, z), style, height, radius, yaw, ground_height)
        obj["bandra_scenery"] = True
