"""Add the mapped Apostolic Carmel frontage to the pinned Ranwar source scene."""

import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[1]
PLAN = HERE / "out" / "carmel-campus.json"
CAMPUS = "1421613461"
SERVICE_ROAD = 1553346698
CLASSIC_CORNER_CLASSROOM = 255362231
GATES = ("13064131461", "13064131462")
COURT = "V1_CarmelForecourt"
WALL = "V1_CarmelFrontage"


def game_position(node):
    e = (float(node.get("lon")) - 72.8260536) * 105220.0
    n = (float(node.get("lat")) - 19.0546940) * 111320.0
    return 0.11401 * e - 0.99347 * n, -0.99347 * e - 0.11401 * n


def prepare():
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union

    osm = ET.parse(EVIDENCE / "osm" / "bandra-wide.osm").getroot()
    campus = next(way for way in osm.findall("way") if way.get("id") == CAMPUS)
    node_ids = [node.get("ref") for node in campus.findall("nd")]
    coordinates = {node.get("id"): game_position(node) for node in osm.findall("node")
                   if node.get("id") in node_ids}
    ring = [coordinates[node] for node in node_ids]
    if len(ring) < 5 or not set(GATES).issubset(node_ids[:4]):
        raise ValueError("The Carmel school outline or its two Hill Road gates changed.")
    school = Polygon(ring)
    frontage = LineString(ring[:4])

    streets = json.loads((EVIDENCE / "map" / "street-network.json").read_text(encoding="utf-8"))
    driveway = next(way for way in streets["ways"] if way["osm_way"] == SERVICE_ROAD)
    access = LineString(driveway["xz"])
    half_driveway = float(driveway["proposed_width_m"]) * 0.5
    scene = json.loads((HERE.parent / "scene.json").read_text(encoding="utf-8"))
    buildings = unary_union([Polygon(footprint["fp"]).buffer(0)
                             for footprint in scene["buildings"]])
    # Pave the documented Hill Road access forecourt. Preserve the access asphalt
    # and building footprints, along with the existing grounds deeper in the campus.
    forecourt = school.intersection(box(-68.0, -49.0, -12.0, 4.5))
    forecourt = forecourt.difference(buildings.buffer(0.08)).difference(access.buffer(half_driveway + 0.10))
    paving = [list(triangle.exterior.coords)[:3]
              for triangle in constrained_delaunay_triangles(forecourt).geoms if triangle.area > 0.002]

    gate_centres = [Point(coordinates[node]) for node in GATES]
    # The two OSM datasets locate the secondary gate and the drive's entrance
    # about 2.3 m apart. Keep the full union of both openings clear.
    if any(access.distance(centre) > 2.7 for centre in gate_centres):
        raise ValueError("A mapped Carmel gate no longer matches its driveway.")
    gates = unary_union([centre.buffer(2.1) for centre in gate_centres])
    keep_clear = access.buffer(half_driveway + 0.50).union(gates).union(buildings.buffer(0.22))
    edge = frontage.difference(keep_clear)
    components = [edge] if edge.geom_type == "LineString" else list(edge.geoms)
    walls = []
    posts = []
    for component in components:
        if component.length < 0.48:
            continue
        points = list(component.coords)
        for start, end in zip(points, points[1:]):
            if math.dist(start, end) > 0.14:
                walls.append([start, end])
        for endpoint in (points[0], points[-1]):
            point = Point(endpoint)
            if min(point.distance(centre) for centre in gate_centres) < 3.0:
                posts.append(endpoint)
    if not paving or len(walls) < 2:
        raise ValueError("The mapped Carmel frontage has no clear forecourt or boundary.")

    # At the Classic Corner end the parcel edge turns inward into the mapped classroom.
    corner = Point(ring[3])
    side_boundary = LineString(ring[3:5])
    classroom = next(footprint for footprint in scene["buildings"]
                     if footprint["way"] == CLASSIC_CORNER_CLASSROOM)
    classroom_join = side_boundary.intersection(Polygon(classroom["fp"]))
    if classroom_join.geom_type != "LineString" or classroom_join.is_empty:
        raise ValueError("The Classic Corner boundary no longer meets the mapped classroom.")
    if corner.distance(Point(walls[-1][1])) > 0.01:
        raise ValueError("The Carmel frontage no longer reaches the Classic Corner parcel corner.")
    inset = min(side_boundary.project(Point(point)) for point in classroom_join.coords) + 0.10
    wall_return = [ring[3], tuple(side_boundary.interpolate(inset).coords[0])]

    # Keep the full surveyed Gate No. 2 opening. Its outer pier stands inside the wall run.
    posts.append(walls[1][0])

    PLAN.parent.mkdir(exist_ok=True)
    PLAN.write_text(json.dumps({"court_triangles": paving, "wall_segments": walls, "posts": posts,
                                "wall_return": wall_return,
                                "gate_anchors_xz": {node: coordinates[node] for node in GATES}},
                               indent=2) + "\n", encoding="utf-8")
    print(f"Apostolic Carmel: {forecourt.area:.2f} m² forecourt, {len(walls)} wall spans, {len(posts)} gate piers.")


def build(collection):
    import bpy

    from carmel_gate_one import CREST_DEPTH, CREST_END, build_gate_one
    from L2_facades import Bucket, Frame
    from shams_carmel_frontage import gate_frontage_frame

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    court = Bucket(COURT, bpy.data.materials["mat_L1_pavers"], 1.3)
    frontage = Bucket(WALL, bpy.data.materials["mat_L2_wall_cream"], 2.5)
    for triangle in plan["court_triangles"]:
        court.face([(x, -z, 0.012) for x, z in triangle], (0.0, 0.0, 1.0))
    gate_start, gate_end = plan["wall_segments"][0]
    gate = gate_frontage_frame()
    end_along = sum((end - origin) * axis for end, origin, axis in zip(gate_end, gate.o, gate.t))
    # Gate No. 1 and its continuing street wall meet on the same curb chord.
    gate.box(frontage, end_along, CREST_END, 0.0, 1.4, -.126, CREST_DEPTH, "FKLRTB")
    for start, end in plan["wall_segments"][1:]:
        span = math.dist(start, end)
        direction = tuple((b - a) / span for a, b in zip(start, end))
        frame = Frame(start, direction, (-direction[1], direction[0]))
        frame.box(frontage, 0.0, span, 0.0, 1.4, -0.12, 0.12, "FKLRTB")
    start, end = plan["wall_return"]
    span = math.dist(start, end)
    direction = tuple((b - a) / span for a, b in zip(start, end))
    side = Frame(start, direction, (-direction[1], direction[0]))
    # The small overlap makes the two solid spans meet at the parcel corner.
    side.box(frontage, -0.08, span, 0.0, 1.4, -0.12, 0.12, "FKLRTB")
    side.box(frontage, -0.08, span, 1.35, 1.43, -0.15, 0.15, "FKLRTB")
    for centre in plan["posts"]:
        if math.dist(centre, gate_start) < 0.01:
            continue
        if math.dist(centre, gate_end) < 0.01:
            gate.box(frontage, end_along - .20, end_along + .20, 0.0, 1.9, -.113, CREST_DEPTH, "FKLRTB")
            continue
        start, end = plan["wall_segments"][1]
        span = math.dist(start, end)
        direction = tuple((b - a) / span for a, b in zip(start, end))
        frame = Frame(centre, direction, (-direction[1], direction[0]))
        frame.box(frontage, 0.0, 0.40, 0.0, 1.9, -0.20, 0.20, "FKLRTB")
    court_mesh = court.build(collection)
    frontage_mesh = frontage.build(collection)
    court_mesh.name, frontage_mesh.name = COURT, WALL
    return [court_mesh, frontage_mesh, *build_gate_one(collection)], plan["gate_anchors_xz"]


if __name__ == "__main__":
    prepare()
