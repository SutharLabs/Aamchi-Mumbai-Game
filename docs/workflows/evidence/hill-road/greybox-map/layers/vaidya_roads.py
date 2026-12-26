"""Project the pinned public road network for the playable Vaidya Marg extension."""

import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
OSM = REPO / "assets/maps/reference/bandra-ranwar-modern-osm-2026-11-20/bandra-ranwar-modern.osm"
RUNTIME = REPO / "prototype/world/areas/ranwar_v1/vaidya-roads.json"
STREET_NETWORK = HERE.parents[1] / "map/street-network.json"
VAIDYA = "General Arun Kumar Vaidya Marg"
VERGE_WIDTH = 1.78
MAPPED_CARRIAGEWAYS = {"secondary", "tertiary", "residential", "service", "living_street", "unclassified"}

# Preserve the running game's existing road junctions within their mapped footprint.
# The OSM corners are within 0.65 m of the authored vehicle-loop anchors.
ST_PETERS_CORNER = (155.6672, -477.4557)
VERONICA_CORNER = (93.3773, -243.8123)
EAST_BOUNDARY = (
    (382.48, -369), (403, -355), (481, -343), (520, -259), (519, -252),
    (439, -212), (415, -206), (423, -170), (423, -147), (414, -140), (382.48, -137),
)
JUNCTION_FLARES = (
    ((400.8, -201.8), 3.35, "asphalt"),  # Inside the sharp Chapel Road to Vaidya turn.
    ((411.8, -155.0), 3.15, "concrete"),  # Chapel Road to Veronica Road.
    ((249.0, -131.6), 3.05, "concrete"),  # Veronica Road's main bend.
    ((289.1198, -516.3962), 5.60, "asphalt"),  # Public three-way junction and turnaround.
)

# The one-carriageway widths reflect the mapped lanes and the established map scale.
# The six-run frontage retains the photo-estimated 6.6 m per carriageway.
ROAD_SPECS = (
    (31217228, "Church Street", 4.0),
    (411094964, "Chapel Road", 3.6),
    (1145066138, "Vaidya Marg junction", 5.0),
    (1510452182, "Vaidya Marg junction", 4.7),
    (571791047, VAIDYA, 6.6),
    (1102606607, "Vaidya Marg junction", 4.7),
    (1472187612, VAIDYA, 5.0),
    (1145066139, VAIDYA, 5.0),
    (1145066143, "Vaidya Marg junction", 4.7),
    (1145066140, VAIDYA, 6.6),
    (1510452181, "Vaidya Marg junction", 4.7),
    (1502741460, "Chapel Road", 4.2),
    (1545067173, "Chapel Road", 4.2),
    (1502741459, "Veronica Road", 4.5),
    (31151958, "Veronica Road", 4.5),
    (31151962, "Veronica Road", 4.0),
    (1145066141, "Vaidya Marg junction", 4.7),
    (1145066142, "Vaidya Marg junction", 4.7),
    (1472640109, "Vaidya Marg crossover", 4.9),
    (1472191788, "Vaidya Marg crossover", 4.3),
    (1145063878, "K C Marg approach", 5.0),
    (1145063879, "K C Marg approach", 5.0),
    (31184695, VAIDYA, 5.0),
    (31184684, "Vaidya Playground junction", 4.5),
    (31184740, "Smt. Shobha Bhaskar Joshi Marg", 3.8),
)

FOOT_ROUTE = ((411094964, 1), (31217225, 1), (1472187612, -1),
              (1102606607, -1), (571791047, -1), (1472640110, 1))
# Mapped driveway entrances around the playground. Only the short public
# sidewalk crossing is lowered. These widths describe the modeled curb cuts.
PLAYGROUND_DRIVEWAY_CROSSINGS = ((1134708364, 3.5), (1472191787, 4.6), (1473512475, 4.6))
HOSPITAL_SIDEWALK_STATIONS = (-283.5, -280, -276, -272, -267, -262, -257, -252, -247, -242, -237, -233)
DRIVE_ROUTE = (
    (411094964, 1), (1145066138, 1), (1510452182, 1), (571791047, 1),
    (1102606607, 1), (1472187612, 1),
)
RETURN_ROUTE = (
    (1145066139, 1), (1145066143, 1),
    (1145066140, 1), (1510452181, 1), (1145066138, -1), (1502741460, -1),
    (1545067173, -1), (1502741459, 1), (31151958, 1), (31151962, 1),
)


def source():
    root = ET.parse(OSM).getroot()
    points = {}
    for node in root.findall("node"):
        east = (float(node.get("lon")) - 72.8260536) * 105220.0
        north = (float(node.get("lat")) - 19.0546940) * 111320.0
        points[int(node.get("id"))] = (round(0.11401 * east - 0.99347 * north, 4),
                                      round(-0.99347 * east - 0.11401 * north, 4))
    ways = {int(way.get("id")): ([int(nd.get("ref")) for nd in way.findall("nd")],
                                {tag.get("k"): tag.get("v") for tag in way.findall("tag")})
            for way in root.findall("way")}
    return points, ways


def interpolate(a, b, t):
    return tuple(round(first + (last - first) * t, 4) for first, last in zip(a, b))


def at_z(points, z):
    for a, b in zip(points, points[1:]):
        if a[1] != b[1] and min(a[1], b[1]) <= z <= max(a[1], b[1]):
            return interpolate(a, b, (z - a[1]) / (b[1] - a[1]))
    raise ValueError(f"The mapped carriageway has no point at z={z}.")


def cut_from_junction(points, extent):
    """Retain the requested distance along the actual OSM approach."""
    kept = [points[0]]
    for a, b in zip(points, points[1:]):
        distance = math.dist(a, b)
        if distance >= extent:
            kept.append(interpolate(a, b, extent / distance))
            return kept
        kept.append(b)
        extent -= distance
    raise ValueError("The mapped branch is shorter than the planned district cutoff.")


def prepare(osm=None):
    points, ways = source() if osm is None else osm

    def mapped(way):
        return [points[node] for node in ways[way][0]]

    roads, footways, gates = {}, {}, []
    for way, name, width in ROAD_SPECS:
        _, tags = ways[way]
        if tags.get("access") in {"private", "permissive", "no", "customers", "destination"}:
            raise ValueError(f"OSM way {way} cannot be a public game road.")
        if tags.get("motorcar") in {"private", "no"}:
            raise ValueError(f"OSM way {way} excludes cars.")
        line = mapped(way)
        if way == 411094964:
            line[0] = ST_PETERS_CORNER
        if way == 31151962:
            line[-1] = VERONICA_CORNER
        roads[way] = {"osm_way": way, "name": name, "points": line, "width_m": width,
                      "directions": {"yes": 1, "-1": 2}.get(tags.get("oneway"), 3),
                      "surface": tags.get("surface", "asphalt")}

    # Give public routes a visible end where the wider district is still pending.
    # These are game boundary gates, not claims about real-world street closures.
    for way, extent, reverse, label in (
        (1145063878, 50.0, True, "K C Marg inlet"),
        (1145063879, 51.0, False, "K C Marg outlet"),
        (31184695, 18.0, False, "Vaidya Marg coastal continuation"),
        (31184684, 16.0, False, "Vaidya Playground junction east"),
        (31184740, 19.0, True, "Smt. Shobha Bhaskar Joshi Marg"),
    ):
        road = roads[way]
        whole = list(reversed(road["points"])) if reverse else road["points"]
        retained = cut_from_junction(whole, extent)
        gate = cut_from_junction(whole, extent - 2.4)[-1]
        gates.append({"label": label, "center": gate, "outside": retained[-1], "width_m": road["width_m"]})
        road["points"] = list(reversed(retained)) if reverse else retained

    # The garden access is permissive on foot. The marked middle crossover
    # excludes passenger cars, while the adjacent crossover accepts them.
    for way, name, width, surface in (
        (31217225, "Vaidya Playground footpath", 1.8, "pavers"),
        (1472640110, "Vaidya Marg pedestrian crossover", 4.9, "asphalt"),
    ):
        footways[way] = {"osm_way": way, "name": name, "points": mapped(way),
                         "width_m": width, "surface": surface}

    def chain(route, drive=False):
        joined = []
        for way, direction in route:
            record = roads.get(way) or footways[way]
            if drive and not record["directions"] & (1 if direction == 1 else 2):
                raise ValueError(f"Vehicle survey uses the wrong direction on OSM way {way}.")
            line = record["points"] if direction == 1 else list(reversed(record["points"]))
            if not drive and way == 411094964:
                line = line[:2]
            if not drive and way == 571791047:
                line = line[:2]
            if joined and math.dist(joined[-1], line[0]) > 0.001:
                raise ValueError(f"Survey breaks at OSM way {way}: {joined[-1]} to {line[0]}.")
            joined.extend(line[1:] if joined else line)
        return joined

    walk = chain(FOOT_ROUTE)
    sidewalk_lane = roads[1145066140]["points"]
    walk.extend((round(at_z(sidewalk_lane, z)[0] + 4.32, 4), z) for z in HOSPITAL_SIDEWALK_STATIONS)
    result = {
        "schema_version": 1,
        "source": {"file": str(OSM.relative_to(REPO).as_posix()), "snapshot": "2026-11-20",
                   "attribution": "OpenStreetMap contributors, ODbL 1.0"},
        "east_boundary": EAST_BOUNDARY,
        "roads": list(roads.values()), "footways": list(footways.values()), "gates": gates,
        "junction_flares": [{"center": center, "radius_m": radius, "surface": surface}
                            for center, radius, surface in JUNCTION_FLARES],
        "walk_route": walk, "drive_route": chain(DRIVE_ROUTE, drive=True),
        "return_drive_route": chain(RETURN_ROUTE, drive=True),
        "landmarks": [
            {"name": "Mumbai Educational Trust", "point": (359.7, -292.0), "osm_way": 237027564},
            {"name": "Lilavati Hospital", "point": (439.3, -274.5), "osm_way": 635504469},
            {"name": "Vaidya Playground", "point": (290.04, -390.99)},
        ],
    }
    RUNTIME.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def ground(plan, buildings, osm_ways, osm_nodes):
    """Make one continuous paved corridor and clip it against mapped shells."""
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union

    from ranwar_ground_surfaces import foundation_roads, side_road_stubs
    from ranwar_road_curves import ease_road_lines

    footpaths = {item["osm_way"]: LineString(item["points"]) for item in plan["footways"]}
    protected = [*buildings, *[line.buffer(.42) for line in footpaths.values()]]
    eased, eased_bends = ease_road_lines(
        [(item["osm_way"], item["points"], item["width_m"]) for item in plan["roads"]], protected)
    print(f"[RoadCurves] Vaidya approaches eligible bends eased: {eased_bends}", flush=True)
    lines = {**footpaths, **{way: LineString(points) for way, points, _ in eased}}

    def paved(item):
        return lines[item["osm_way"]].buffer(item["width_m"] / 2, quad_segs=5)

    flares = [(Point(flare["center"]).buffer(flare["radius_m"], quad_segs=6), flare["surface"])
              for flare in plan["junction_flares"]]
    concrete = unary_union([paved(item) for item in plan["roads"] if item["surface"] == "concrete"]
                           + [flare for flare, surface in flares if surface == "concrete"])
    road = unary_union([paved(item) for item in plan["roads"]]
                       + [paved(item) for item in plan["footways"] if item["surface"] == "asphalt"]
                       + [flare for flare, _ in flares])
    footpath = unary_union([paved(item) for item in plan["footways"] if item["surface"] != "asphalt"])
    notch = Polygon(plan["east_boundary"])
    allowed = box(-205.87, -681.16, 382.48, 180.42).union(notch)
    if road.difference(allowed).area > 0.01 or footpath.difference(allowed).area > 0.01:
        raise ValueError("The projected street is outside the planned playable area.")

    def between(first, second, stations):
        return Polygon([at_z(first, z) for z in stations] + [at_z(second, z) for z in reversed(stations)])

    lanes = {item["osm_way"]: item["points"] for item in plan["roads"]}
    front = (lanes[571791047], lanes[1145066140])
    upper = (lanes[1472187612], lanes[1145066139])
    road_envelope = road.union(between(*front, (-298, -289, -282.26, -274.14, -255, -241.53, -229)))
    upper_low = max(min(z for _, z in lane) for lane in upper)
    upper_high = min(max(z for _, z in lane) for lane in upper)
    upper_stations = sorted({z for lane in upper for _, z in lane if upper_low < z < upper_high}
                            | {upper_low + 0.002, upper_high})
    road_envelope = road_envelope.union(between(*upper, upper_stations))
    building_search_area = road_envelope.buffer(2.0)
    relevant_buildings = [poly for poly in buildings if poly.intersects(building_search_area)]
    shells = unary_union(relevant_buildings)
    road = road.difference(shells)
    concrete = concrete.intersection(road)
    walk = road_envelope.buffer(VERGE_WIDTH, quad_segs=5).difference(road_envelope).union(footpath)
    walk = walk.difference(road).difference(shells.buffer(0.045)).intersection(allowed)

    # At the original Ranwar junctions, the older foundation supplies the road.
    # Keep the raised Vaidya verge and playground path out of those carriageways.
    world = REPO / "prototype" / "world"
    existing_paths, widths = foundation_roads((world / "phase1_world.gd").read_text(encoding="utf-8"))
    district = (world / "ranwar_district_edges.gd").read_text(encoding="utf-8")
    side_roads = list(zip(existing_paths[1:], widths[1:], strict=True))
    side_roads.extend((path, width) for _, path, width in side_road_stubs(district, existing_paths, include_chapel=False))
    existing_carriageways = unary_union([
        LineString(path).buffer(width / 2 + 0.025, quad_segs=12) for path, width in side_roads
    ])
    walk = walk.difference(existing_carriageways)

    # Open curb cuts at existing public side roads omitted from the extension
    # layout. Pave just the old curb strip to meet the existing road on both
    # sides. Already registered roads retain their authored ends and gates.
    connections = []
    for item in json.loads(STREET_NETWORK.read_bytes())["ways"]:
        way = item["osm_way"]
        if way in lines or item["highway"] not in MAPPED_CARRIAGEWAYS:
            continue
        tags = osm_ways[way][1]
        if any(tags.get(key) in {"private", "no"} for key in ("access", "vehicle", "motor_vehicle", "motorcar")):
            continue
        center = LineString(item["xz"])
        if center.intersection(walk).length < 0.20:
            continue
        carriageway = center.buffer(item["proposed_width_m"] / 2 + 0.025, cap_style="flat", quad_segs=8)
        mouth = walk.intersection(carriageway)
        if mouth.area >= 0.05 and mouth.distance(road) <= 0.06:
            connections.append(carriageway)

    for way, width in PLAYGROUND_DRIVEWAY_CROSSINGS:
        ids, _ = osm_ways[way]
        approach = cut_from_junction([osm_nodes[node] for node in ids], 6.0)
        driveway = LineString(approach).buffer(width / 2, cap_style="flat", quad_segs=8)
        mouth = walk.intersection(driveway)
        if mouth.area < 0.05 or mouth.distance(road) > 0.06:
            raise ValueError(f"Vaidya playground driveway {way} no longer meets the sidewalk and road.")
        connections.append(driveway)
    # The Waroda–Church Street join leaves an isolated sliver of paving beside
    # the older Waroda carriageway. Lower it to the same level as the shoulder.
    junction = Point(132.95, -337.46)
    connections.extend(part for part in getattr(walk, "geoms", (walk,))
                       if part.area < 0.60 and part.distance(junction) < 0.10)
    road_cuts = unary_union(connections)
    road = road.union(walk.intersection(road_cuts))
    walk = walk.difference(road_cuts)

    for point in plan["walk_route"][-len(HOSPITAL_SIDEWALK_STATIONS):]:
        if not walk.covers(Point(point)):
            raise ValueError(f"The hospital pavement survey point {point} lies outside its walkable surface.")
    for point in plan["drive_route"] + plan["return_drive_route"]:
        if road.boundary.distance(Point(point)) < 0.75 or not road.covers(Point(point)):
            raise ValueError(f"The vehicle survey point {point} lacks clearance inside its mapped travel surface.")

    # The photographed median is a series of narrow islands, with gaps for
    # side entrances and the two mapped crossovers at the hospital frontage.
    islands = []
    for paired, sections in (
        (front, ((-296.0, -287.5), (-270.0, -264.0), (-261.6, -254.2), (-251.2, -243.0), (-240, -233))),
        (upper, ((-496, -473), (-436, -424), (-414, -389), (-385, -373), (-359, -346), (-343, -327))),
    ):
        for zs in sections:
            center = [(sum(at_z(lane, z)[0] for lane in paired) * 0.5, z) for z in zs]
            part = LineString(center).buffer(0.37, quad_segs=5).difference(road.buffer(0.04))
            islands.extend(p for p in getattr(part, "geoms", (part,)) if p.geom_type == "Polygon" and p.area >= 0.1)

    return road, concrete, walk, islands, notch


if __name__ == "__main__":
    plan = prepare()
    print(f"Vaidya Marg: {len(plan['roads'])} OSM road segments and {len(plan['footways'])} pedestrian links.")
