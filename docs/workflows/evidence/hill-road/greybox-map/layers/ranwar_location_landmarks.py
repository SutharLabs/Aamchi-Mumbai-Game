"""Fit the Hill Road hall and St Stanislaus School to the reviewed campus plan."""

import json
import math
from pathlib import Path

import numpy as np


LAYERS = Path(__file__).resolve().parent
OUTPUT = LAYERS / "out/campus-reconstruction.json"
SCHOOL_WAY = 255362025
HALL_PREFIX = "kit_st_peters_hall_"
EAVE = 8.55
ARCADE_SOFFIT = 3.42
ARCADE_RECESS = 1.42
PLINTH = 0.16
PETERS_SHELTER_RECESS = (
    (17.380, -356.819),
    (19.040, -356.918),
    (19.633, -346.936),
    (17.973, -346.837),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_layout():
    layout = read_json(OUTPUT)
    if layout["school_way"] != SCHOOL_WAY:
        raise ValueError("The campus reconstruction does not match St Stanislaus.")
    return layout


def direction(points):
    delta = np.subtract(points[1], points[0])
    return delta / np.linalg.norm(delta)


def polygon_members(geometry):
    from shapely import get_parts

    return [part for part in get_parts(geometry) if part.geom_type == "Polygon" and part.area > 0.0001]


def triangulate(geometry):
    from shapely import constrained_delaunay_triangles

    for part in polygon_members(geometry):
        for triangle in constrained_delaunay_triangles(part).geoms:
            yield list(triangle.exterior.coords)[:3]


def footprint(part, depth=None):
    from shapely.geometry import Polygon

    along = np.asarray(part["u"])
    inward = np.array((-along[1], along[0]))
    front = np.asarray(part["c"]) - inward * part["d"] / 2
    eave = part.get("over", 0)
    half_width = part["w"] / 2 + eave
    far = (part["d"] if depth is None else depth) + eave
    return Polygon([front + along * a + inward * b for a, b in (
        (-half_width, -eave), (half_width, -eave), (half_width, far), (-half_width, far)
    )])


def hall_layout(kits, roads, turf):
    from shapely.affinity import translate
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    groups = {group["name"]: group["prims"] for group in kits["groups"]}
    _, main_roof, wing, wing_roof = groups["st_peters_hall"][:4]
    along = np.asarray(wing["u"])
    inward = np.array((-along[1], along[0]))
    front = np.asarray(wing["c"]) - inward * wing["d"] / 2
    asphalt = unary_union(
        [LineString(roads[name]).buffer(roads["width_m"] / 2) for name in ("eastbound", "westbound")]
        + [LineString(link["points"]).buffer(link["width_m"] / 2, cap_style="flat")
           for link in roads["junction_connectors"]]
    )
    frontage = unary_union([footprint(part) for part in groups["st_peters_frontage"] if part["p"] == "box"])
    return_margin = 1.0
    eave_clearance = turf.buffer(return_margin)
    for shift in np.arange(0.0, 2.01, 0.10):
        hall_offset = inward * shift
        if translate(unary_union((footprint(main_roof), footprint(wing_roof, 8.4))),
                     *hall_offset).distance(asphalt) >= 0.85:
            break
    else:
        raise ValueError("The Hill Road hall cannot clear the mapped carriageway with the tested setback.")
    for shift in np.arange(0.0, 3.01, 0.10):
        frontage_offset = inward * shift
        if translate(frontage, *frontage_offset).distance(asphalt) >= 0.35:
            break
    else:
        raise ValueError("The church frontage cannot clear the mapped carriageway with the tested setback.")

    # The frontage and main hall stay in the photo-derived proportions. Shorten
    # the wing from the rear so its eaves retain the narrow path beside the turf.
    candidates = [
        depth / 100 for depth in range(825, 1900)
        if not translate(footprint(wing_roof, depth / 100), *hall_offset).intersects(eave_clearance)
    ]
    if not candidates:
        raise ValueError("The hall eaves do not leave the required path along the hockey field.")
    wing_depth = max(candidates)
    return {
        "hall_offset_xz": hall_offset.tolist(),
        "frontage_offset_xz": frontage_offset.tolist(),
        "hall_front_xz": front.tolist(),
        "hall_inward_xz": inward.tolist(),
        "hall_wing_depth_m": wing_depth,
        "hall_eave_to_turf_m": translate(footprint(wing_roof, wing_depth), *hall_offset).distance(turf),
        "frontage_to_asphalt_m": translate(frontage, *frontage_offset).distance(asphalt),
    }


def hipped_roof(zone, rise):
    from shapely.geometry import Point

    low = 0.0
    high = min(zone.bounds[2] - zone.bounds[0], zone.bounds[3] - zone.bounds[1]) / 2
    for _ in range(25):
        mid = (low + high) / 2
        if zone.buffer(-mid, join_style="mitre").area > 0.02:
            low = mid
        else:
            high = mid
    ridge = zone.buffer(-low * 0.94, join_style="mitre")
    if ridge.is_empty:
        raise ValueError("The school roof ridge is outside its wing.")
    sloping = zone.difference(ridge)
    faces = [
        [(x, z, EAVE + (rise if ridge.boundary.distance(Point(x, z)) < 1e-6 else 0.0))
         for x, z in triangle]
        for triangle in triangulate(sloping)
    ]
    faces.extend([[(x, z, EAVE + rise) for x, z in triangle] for triangle in triangulate(ridge)])
    return faces


def school_layout(building, turf):
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    original = np.asarray(building["fp"])
    shell = Polygon(original)
    north_joint = original[19] + (original[18] - original[19]) * 0.78
    # The satellite plan shows the classroom wings meeting at different roof
    # directions. Keep every wing inside the surveyed parcel including the
    # low return along the southern edge of the hockey field.
    wing_polygons = [
        (Polygon(original[[2, 3, 4, 5, 6]]), 2.75),
        (Polygon(original[[14, 15, 16, 17, 18]]), 2.55),
        (Polygon([original[20], original[0], north_joint, original[19]]), 2.88),
    ]
    sections = [(shell.intersection(part), rise) for part, rise in wing_polygons]
    remainder = shell.difference(unary_union([part for part, _ in sections]))
    sections.append((remainder, 3.02))
    roofs = [hipped_roof(part, rise) for shape, rise in sections for part in polygon_members(shape)]
    roof_area = sum(Polygon([(x, z) for x, z, _ in face]).area for roof in roofs for face in roof)
    if abs(roof_area - shell.area) > 0.05 or shell.intersection(turf).area > 0.05:
        raise ValueError("The school footprint or roof coverage disagrees with the surveyed campus.")

    ccw = shell.exterior.is_ccw
    recesses = []
    arcades = []
    # Courtyard edges of the school, derived from the ordered OSM footprint.
    for index in (2, 15, 17, 18):
        start, end = original[index:index + 2]
        if not ccw:
            start, end = end, start
        tangent = direction((start, end))
        outward = np.array((tangent[1], -tangent[0]))
        length = float(np.linalg.norm(end - start))
        a = start + tangent * 0.65
        b = end - tangent * 0.65
        recess = Polygon((a, b, b - outward * ARCADE_RECESS, a - outward * ARCADE_RECESS))
        # Guard against moving a gallery through a sharp corner into the yard.
        if recess.difference(shell.buffer(1e-5)).area > 0.01:
            continue
        recesses.append(Polygon((a + outward * .02, b + outward * .02,
                                 b - outward * ARCADE_RECESS, a - outward * ARCADE_RECESS)))
        arcades.append({"start": a.tolist(), "end": b.tolist(), "outward": outward.tolist()})
    core = shell.difference(unary_union(recesses))

    def rings(geometry):
        return [list(orient(part).exterior.coords)[:-1] for part in polygon_members(geometry)]

    return {
        "school_way": SCHOOL_WAY,
        "school_footprint": list(orient(shell).exterior.coords)[:-1],
        "school_wall_rings": rings(core),
        "school_plinth_triangles": list(triangulate(shell)),
        "school_arcades": arcades,
        "school_roofs": roofs,
        "school_area_m2": shell.area,
        "school_roof_area_m2": roof_area,
    }


def prepare():
    from shapely.geometry import Polygon

    road_path = LAYERS.parents[5] / "prototype/world/areas/ranwar_v1/hill-road.json"
    scene = read_json(LAYERS.parent / "scene.json")
    kits = read_json(LAYERS.parent / "kits.json")
    field = Polygon(read_json(LAYERS / "site_st_peters.json")["turf"]["corners_xz"])
    school = next(item for item in scene["buildings"] if item["way"] == SCHOOL_WAY)
    layout = hall_layout(kits, read_json(road_path), field)
    layout.update(school_layout(school, field))
    OUTPUT.write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
    print(f"Hall wing {layout['hall_wing_depth_m']:.2f} m deep, {layout['hall_eave_to_turf_m']:.2f} m eave-to-field clearance.")
    print(f"School footprint and roof {layout['school_area_m2']:.2f} m², {len(layout['school_arcades'])} verandah sides.")


def revise_hall_geometry(name, coordinates, layout):
    if not name.startswith(HALL_PREFIX):
        return
    front = np.asarray(layout["hall_front_xz"])
    inward = np.asarray(layout["hall_inward_xz"])
    xz = coordinates[:, :2] * (1, -1)
    depth = (xz - front) @ inward
    # The low 7.5 m hall plus its 0.7 m eaves stay fixed. Compress only the
    # eastern wing's rear and gable geometry beyond the shared depth.
    fixed = 8.23
    amount = np.maximum(depth - fixed, 0.0) * (layout["hall_wing_depth_m"] - 19.0) / (19.6 - fixed)
    coordinates[:, :2] += (amount[:, None] * inward) * (1, -1)


def remove_peters_gate_arch_fragments():
    """Retire the legacy beam arches laid across the Gate 1 walkway."""
    import bmesh
    import bpy

    frontage = bpy.data.objects["kit_st_peters_frontage_trim"]
    gate_center = np.array((12.24, -410.34))
    gate_axis = np.array((-.09531, -.99545))
    gate_depth = np.array((.99545, -.09531))
    bm = bmesh.new()
    try:
        bm.from_mesh(frontage.data)
        beams = []
        for face in bm.faces:
            points = np.array([frontage.matrix_world @ vertex.co for vertex in face.verts])
            height = points[:, 2]
            if height.min() < 2.45 or height.max() > 3.47:
                continue
            horizontal = points[:, :2] * (1, -1) - gate_center
            if np.max(np.abs(horizontal @ gate_axis)) < .33 and np.max(np.abs(horizontal @ gate_depth)) < 2.06:
                beams.append(face)
        if len(beams) != 108:
            raise ValueError(f"Expected eighteen six-face St Peter's arch beams, found {len(beams)} faces.")
        bmesh.ops.delete(bm, geom=beams, context="FACES")
        bm.to_mesh(frontage.data)
    finally:
        bm.free()


def build_peters_shelter_recess(collection):
    """Reconnect the church boundary behind the BEST seating and side approaches."""
    import bpy
    from L2_facades import Bucket, Frame

    masonry = Bucket("st_peters_shelter_recess_masonry", bpy.data.materials["mat_L2_wall_cream"])
    railing = Bucket("st_peters_shelter_recess_railing", bpy.data.materials["mat_L2_iron"])
    collision = Bucket("st_peters_shelter_recess_collision", masonry.mat)
    box_faces = "FKLRTB"
    for start, end in zip(PETERS_SHELTER_RECESS, PETERS_SHELTER_RECESS[1:]):
        delta = np.subtract(end, start)
        length = float(np.linalg.norm(delta))
        along = delta / length
        frame = Frame(start, along, (-along[1], along[0]))
        frame.box(masonry, -.12, length + .12, -.025, .60, -.12, .12, box_faces)
        frame.box(collision, -.12, length + .12, -.025, 1.78, -.12, .12, box_faces)
        for height in (.69, 1.71):
            frame.box(railing, 0, length, height, height + .04, -.022, .022, box_faces)
        for station in np.arange(.22, length - .15, .17):
            frame.box(railing, station - .012, station + .012, .59, 1.75, -.014, .014, box_faces)
        for station in np.linspace(0.0, length, math.ceil(length / 2.85) + 1)[1:-1]:
            frame.box(masonry, station - .22, station + .22, -.025, 1.84, -.22, .22, box_faces)

    for center in PETERS_SHELTER_RECESS:
        pier = Frame(center, (1.0, 0.0), (0.0, 1.0))
        pier.box(masonry, -.22, .22, -.025, 1.84, -.22, .22, box_faces)
        pier.box(collision, -.22, .22, -.025, 1.84, -.22, .22, box_faces)

    wall, fence, barrier = [bucket.build(collection) for bucket in (masonry, railing, collision)]
    for piece in (wall, fence):
        piece["bandra_section"] = "architecture"
    barrier["bandra_section"] = "collision"
    barrier["bandra_collision"] = True
    return wall, fence, barrier


def school_facade_mask(vertices_xz, heights, layout):
    center = vertices_xz.mean(axis=1)
    footprint = np.asarray(layout["school_footprint"])
    near = np.flatnonzero(
        np.all((center >= footprint.min(axis=0) - 1.45) & (center <= footprint.max(axis=0) + 1.45), axis=1)
        & (heights.max(axis=1) <= 13.5)
    )
    result = np.zeros(len(center), dtype=bool)
    for start, end in zip(footprint, np.roll(footprint, -1, axis=0)):
        tangent = direction((start, end))
        outward = np.array((tangent[1], -tangent[0]))
        relative = center[near] - start
        along = relative @ tangent
        away = relative @ outward
        result[near[(along >= -0.03) & (along <= np.linalg.norm(end - start) + 0.03)
                    & (away >= -0.15) & (away <= 1.45)]] = True
    return result


def replace_school(originals, collection, scene):
    from school_building import build_school

    retained = [
        obj for obj in originals
        if obj.get("osm_way") != SCHOOL_WAY
        and not obj.name.startswith((f"V1_RoadEdge_{SCHOOL_WAY}", f"L3_tank_{SCHOOL_WAY}_"))
    ]
    if len(retained) == len(originals):
        raise ValueError("The original St Stanislaus mesh was not present for replacement.")
    layout = read_layout()
    return [*retained, *build_school(layout, collection)]


if __name__ == "__main__":
    prepare()
