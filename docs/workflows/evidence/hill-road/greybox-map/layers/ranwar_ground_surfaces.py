"""Read authored road surfaces and rebuild the surveyed Astro Turf."""

import json
from pathlib import Path
import re

import numpy as np


ASTRO_TURF = "V1_AstroTurf"
SYNTHETIC_TURF = "mat_L1_synthetic_turf"
SITE = Path(__file__).with_name("site_st_peters.json")
SURFACE_ROAD_CLIPS = Path(__file__).with_name("out") / "ranwar-surface-road-clips.json"
VERONICA_FEEDER_CENTER_XZ = (83.798, -79.046)
VERONICA_FEEDER_MOVE_XZ = (0.10, -0.85)
SOMNATH_WAYSIDE_CROSS = "shrine_01_wayside_cross"
SOMNATH_CROSS_XZ = (-51.90, -194.40)  # Historic wayside cross OSM node 13064902216.
# Reviewed L5 source objects that straddle the travel strip on connected lanes.
INTRUDING_LANE_PROPS = frozenset({"L3_drums_011", "L3_pots_035", "L3_pots_033", "L3_pots_038"})
LOWER_ST_ROQUE = 1104469028
SIDEWALK_HIGHWAYS = {"secondary", "tertiary"}
COORDINATE = re.compile(r"Vector2\((-?[\d.]+),\s*(-?[\d.]+)\)")
DISTRICT_STUB = re.compile(
    r'"name": "([^"]+)", "road": (\d+), "last": (true|false), "width": ([\d.]+),\s*"points": (\[[^\]]+\])'
)


def coordinates(source):
    return [tuple(map(float, pair)) for pair in COORDINATE.findall(source)]


def game_xz(lonlat):
    # Godot supplies a float32 Vector2 before transforming the axes.
    relative = np.asarray(lonlat, dtype=np.float32) - np.asarray(
        (72.8260536, 19.0546940), dtype=np.float32
    )
    east, north = relative * np.asarray((105220.0, 111320.0), dtype=np.float32)
    return np.array((0.11401 * east - 0.99347 * north, -0.99347 * east - 0.11401 * north))


def foundation_roads(game_source):
    """Read the gameplay carriageways and nominal widths in game coordinates."""
    routes = game_source.split("const ROAD_SOURCE: Array = [", 1)[1].split("\n]", 1)[0]
    paths = [[game_xz(point) for point in coordinates(line)] for line in routes.splitlines() if "Vector2" in line]
    width_source = next(line for line in game_source.splitlines() if line.startswith("const V1_ROAD_WIDTHS:"))
    widths = json.loads(width_source.split("=", 1)[1])
    if len(paths) != len(widths):
        raise ValueError("The four authored route paths have changed; review the keep-out design.")
    return paths, widths


def veronica_street_paths(scene):
    """Fit the mapped lane around the retained bakery and its public room."""
    for line in scene["road_lines"]:
        if line["name"] != "Veronica Street":
            continue
        path = np.asarray(line["xz"])
        if np.linalg.norm(path[0] - (66.34, -76.42)) < 0.08:
            path = fit_veronica_bakery_transition(path, float(line["w"]) / 2, scene)
        yield path, float(line["w"]) / 2


def fit_veronica_bakery_transition(path, half_width, scene):
    """Soften only the two authored offset joins before the measured street corner."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    start, bend = path[:2]
    length = np.linalg.norm(bend - start)
    along = (bend - start) / length
    away = np.array((along[1], -along[0]))
    shift = 1.90
    lead, return_start = 18.0, length - 6.0
    return_offset = shift * 0.48
    baseline = np.vstack((start + away * shift, start + along * lead + away * shift,
                          bend - along * 6.0 + away * return_offset, path[1:]))
    span = 2.0
    if return_start - lead <= span * 2:
        return baseline
    approach_grade = (return_offset - shift) / (return_start - lead)
    exit_grade = -return_offset / 6.0
    samples = sample_road_offset(
        ((0.0, shift), (lead, shift), (return_start, return_offset), (length, 0.0)),
        ((lead - span, lead + span, 0.0, approach_grade),
         (return_start - span, return_start + span, approach_grade, exit_grade)),
    )
    points = [start + along * station + away * offset for station, offset in samples[:-1]]
    rounded = np.vstack((*points, path[1:]))

    def corridor(points):
        return LineString(points).buffer(half_width, cap_style="flat", quad_segs=12)

    # Accept only the change that already has paved support and avoids the
    # pedestrian surfaces and building footprints beside this approach.
    added = corridor(rounded).difference(corridor(baseline).buffer(0.005))
    if added.is_empty:
        return rounded
    paved = unary_union([face for face in map(Polygon, scene["roads"]["carriageway"])
                         if face.intersects(added)])
    if added.difference(paved).area > 0.0001:
        return baseline
    pedestrian = (face for key in ("sidewalk", "footway") for face in map(Polygon, scene["roads"][key]))
    if any(added.intersection(face).area > 0.0001 for face in pedestrian if face.intersects(added)):
        return baseline
    if any(added.intersection(Polygon(building["fp"]).buffer(0)).area > 0.0001
           for building in scene["buildings"]):
        return baseline
    return rounded


def sample_road_offset(stations, transitions, step_m=0.25):
    """Join straight offset runs with tangent-matched cubic spans."""
    chainages, offsets = np.asarray(stations, dtype=float).T
    samples = set(chainages)
    for start, end, _, _ in transitions:
        divisions = int(np.ceil((end - start) / step_m))
        samples.update(np.linspace(start, end, divisions + 1))
    result = []
    for chainage in sorted(samples):
        lateral = np.interp(chainage, chainages, offsets)
        for start, end, in_grade, out_grade in transitions:
            if not start <= chainage <= end:
                continue
            before, after = np.interp((start, end), chainages, offsets)
            length = end - start
            t = (chainage - start) / length
            t2, t3 = t * t, t * t * t
            lateral = (before * (2 * t3 - 3 * t2 + 1) + after * (-2 * t3 + 3 * t2)
                       + length * (in_grade * (t3 - 2 * t2 + t) + out_grade * (t3 - t2)))
            break
        result.append((float(chainage), float(lateral)))
    return result


def somnath_lane_fit(scene):
    """Keep the mapped cross in place and fit a 5 m paved lane around it."""
    road = next(line for line in scene["road_lines"] if line["name"] == "Somnath Lane")
    start, end = np.asarray(road["xz"][:2])
    along = (end - start) / np.linalg.norm(end - start)
    away = np.array((along[1], -along[0]))
    relative = np.asarray(SOMNATH_CROSS_XZ) - start
    if relative @ away > 0.0:
        away *= -1
    at = relative @ along
    half = float(road["w"]) / 2
    # The cross is pinned to its OSM node. The roadway offset is an in-game
    # fit around the existing 1.2 m plinth, with 8 cm of edge clearance.
    offset = half + 0.08 + relative @ away + 0.60 * np.abs(away).sum()
    stations = [(at - 10.0, 0.0), (at - 2.0, offset), (at + 2.0, offset), (at + 10.0, 0.0)]
    first, last = stations[0][0], stations[-1][0]
    climb = offset / 8.0
    # Preserve the full straight offset alongside the plinth, including its clearance margin.
    knee = min(1.25, 2.0 - 0.60 * np.abs(along).sum() - 0.08)
    transitions = (
        (first, first + 5.0, 0.0, climb),
        (at - 2.0 - knee, at - 2.0 + knee, climb, 0.0),
        (at + 2.0 - knee, at + 2.0 + knee, 0.0, -climb),
        (last - 5.0, last, -climb, 0.0),
    )
    rounded = sample_road_offset(stations, transitions)
    old_chainages, old_offsets = np.asarray(stations).T
    sleeve = np.interp([s for s, _ in rounded], old_chainages, old_offsets)
    rounded_offsets = np.asarray([d for _, d in rounded])
    if (rounded_offsets < -1.0e-8).any() or (rounded_offsets > sleeve + 1.0e-8).any():
        raise ValueError("The Somnath bend would leave its existing paved sleeve.")

    def point(chainage, lateral):
        return tuple((start + along * chainage + away * lateral).tolist())

    def strip(left, right, low, high):
        a, d = left
        b, e = right
        p0, p1 = point(a, low(d)), point(b, low(e))
        p2, p3 = point(b, high(e)), point(a, high(d))
        return [(p0, p1, p2), (p0, p2, p3)]

    edges = list(zip(rounded, rounded[1:]))
    lane = [face for a, b in edges for face in strip(a, b, lambda d: d - half, lambda d: d + half)]
    verge = [face for a, b in edges for face in strip(a, b, lambda _: -half, lambda d: d - half)]
    # The opposite shoulder fills the recovered asphalt strip using the same paving as the cross verge.
    for (a, b), (outer_left, outer_right) in zip(edges, zip(sleeve, sleeve[1:]), strict=True):
        p0, p1 = point(a[0], a[1] + half), point(b[0], b[1] + half)
        p2, p3 = point(b[0], outer_right + half), point(a[0], outer_left + half)
        verge.extend([(p0, p1, p2), (p0, p2, p3)])
    old_surface = [point(first, -half), point(first, half), point(last, half), point(last, -half)]
    return {"old_surface": old_surface, "centerline": [point(s, off) for s, off in rounded],
            "width_m": half * 2, "lateral_fit_m": float(offset), "lane": lane, "verge": verge}


def build_somnath_lane(scene, collection):
    import bpy
    from L2_facades import Bucket

    plan = somnath_lane_fit(scene)
    result = []
    for name, key, material in (("SomnathLaneCarriageway", "lane", "mat_L1_asphalt_lane"),
                                ("SomnathCrossVerge", "verge", "mat_L1_pavers")):
        bucket = Bucket(name, bpy.data.materials[material], uv=4.0)
        for triangle in plan[key]:
            a, b, c = triangle
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 1e-7:
                bucket.face([(x, -z, 0.04) for x, z in triangle], (0, 0, 1))
        actor = bucket.build(collection)
        actor["bandra_section"] = "ground"
        actor["bandra_collision"] = True
        result.append(actor)
    return result


def side_road_stubs(district_source, roads, *, include_chapel):
    records = district_source.split("const STUBS := [", 1)[1].split("\n]", 1)[0]
    for name, route, take_last, width, shape in DISTRICT_STUB.findall(records):
        if int(route) == 0 or (not include_chapel and name == "Chapel Road"):
            continue
        path = [roads[int(route)][-1 if take_last == "true" else 0]]
        path.extend(game_xz(point) for point in coordinates(shape))
        direction = path[-1] - path[-2]
        path.append(path[-1] + direction * (15.0 / np.linalg.norm(direction)))
        yield name, path, float(width)


def prepare_surface_road_clips():
    """Remove the source scene's mistaken at-grade depiction of lower St Roque."""
    from shapely import constrained_delaunay_triangles, union_all
    from shapely.geometry import LineString
    from shapely.geometry.polygon import orient
    from vaidya_roads import STREET_NETWORK, source

    _, ways = source()
    if ways[LOWER_ST_ROQUE][1].get("layer") != "-1":
        raise ValueError("The lower St Roque mapping changed. Review its at-grade alignment.")

    streets = json.loads(STREET_NETWORK.read_text(encoding="utf-8-sig"))["ways"]
    inherited = next(street for street in streets if street["osm_way"] == LOWER_ST_ROQUE)
    false_line = LineString(inherited["xz"])
    half_width = inherited["proposed_width_m"] / 2
    # The inherited mesh rounds its coordinates to centimetres.
    spill = 0.04
    false_road = false_line.buffer(half_width + spill)
    false_walk = false_line.buffer(half_width + 1.6 + spill)
    protected_paths, protected_walks = [], []
    for street in streets:
        if street["osm_way"] == LOWER_ST_ROQUE:
            continue
        line = LineString(street["xz"])
        if line.length < 0.5:
            continue
        width = (street["proposed_width_m"] or 3.0) / 2
        path = line.buffer(width + spill)
        if path.intersects(false_walk):
            protected_paths.append(path)
        if street["highway"] in SIDEWALK_HIGHWAYS:
            walk = line.buffer(width + 1.6 + spill, cap_style="flat")
            if walk.intersects(false_walk):
                protected_walks.append(walk)

    road = false_road.difference(union_all(protected_paths))
    walk = false_walk.difference(union_all(protected_paths + protected_walks))
    plan = {"source_way": LOWER_ST_ROQUE}
    for name, area in (("road", road), ("sidewalk", walk)):
        triangles = constrained_delaunay_triangles(area).geoms
        plan[name] = [list(orient(triangle, sign=1).exterior.coords)[:-1]
                      for triangle in triangles if triangle.area > 1e-6]
    from st_roque_pavement import prepare_st_roque_pavement

    scene_path = Path(__file__).resolve().parent.parent / "scene.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8-sig"))
    plan["st_roque"] = prepare_st_roque_pavement(streets, scene, plan["road"])
    return plan


def build_astro_turf(collection):
    import bpy

    turf = json.loads(SITE.read_text(encoding="utf-8"))["turf"]
    corners = turf["corners_xz"]
    if len(corners) != 4 or len({tuple(corner) for corner in corners}) != 4:
        raise ValueError("The surveyed Astro Turf needs four distinct corners")

    material = bpy.data.materials.get(SYNTHETIC_TURF)
    if material is None:
        raise ValueError("The reviewed Ranwar scene lacks its synthetic turf material")
    # Match the source surface and its 8 m repeat, which spans two rolls.
    height = turf["surface_y"]
    mesh = bpy.data.meshes.new(ASTRO_TURF)
    mesh.from_pydata([(x, -z, height) for x, z in corners], [], [(0, 1, 2, 3)])
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    center_x, center_z = turf["centre_xz"]
    right_x, right_z = turf["right_xz"]
    along_x, along_z = turf["axis_xz"]
    for loop in mesh.loops:
        x, z = corners[loop.vertex_index]
        dx, dz = x - center_x, z - center_z
        uv.data[loop.index].uv = ((dx * right_x + dz * right_z) / 8.0,
                                  (dx * along_x + dz * along_z) / 8.0)
    mesh.update()
    obj = bpy.data.objects.new(ASTRO_TURF, mesh)
    collection.objects.link(obj)
    return obj


if __name__ == "__main__":
    plan = prepare_surface_road_clips()
    SURFACE_ROAD_CLIPS.parent.mkdir(parents=True, exist_ok=True)
    SURFACE_ROAD_CLIPS.write_text(json.dumps(plan, separators=(",", ":")) + "\n", encoding="utf-8")
