"""Read authored road surfaces and rebuild the surveyed Astro Turf."""

import json
from pathlib import Path
import re

import numpy as np


ASTRO_TURF = "V1_AstroTurf"
SYNTHETIC_TURF = "mat_L1_synthetic_turf"
SITE = Path(__file__).with_name("site_st_peters.json")
SURFACE_ROAD_CLIPS = Path(__file__).with_name("out") / "ranwar-surface-road-clips.json"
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
