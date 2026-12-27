"""Preserve the mapped Bazar Road and footway at the Waroda mosque."""

import numpy as np


# OSM carriageway 31151946 and footway 1335037834 in the local map frame.
BAZAR = ((143.28, -594.89), (147.62, -628.85))
FOOTWAY = ((143.28, -594.89), (155.07, -593.90), (169.01, -596.34), (176.25, -628.66))
ENTRANCE = (168.80, -602.08)
BAZAR_WIDTH = 5.0
FOOTWAY_WIDTH = 1.8

_STOCK_FRONTAGE = ("L2_sills_and_chajjas", "L2_frames_and_balconies", "L2_grilles_and_railings",
                    "L2_balcony_", "V1_BandraBalconySideWalls")


def fit_bazar_frontage(name, vertices):
    """Seat surveyed slabs, glazing and ironwork against their own frontage."""
    if not name.startswith(_STOCK_FRONTAGE + ("L2_window_glass_",)):
        return False
    masha_wall = ((144.5133, -589.5681), (144.8459, -594.1264))
    rahat_wall = ((146.8000, -617.0100), (147.9000, -623.9700))
    changed = False
    map_z = -vertices[:, 1]
    for lower, upper, wall, projection_scale in (
        ((143.10, -593.53, 3.00), (145.00, -590.28, 3.25), masha_wall, 0.12),
        ((146.30, -620.10, 2.26), (147.44, -618.00, 2.46), rahat_wall, 0.20),
        ((146.79, -619.78, 0.77), (147.28, -618.24, 2.23), rahat_wall, 0.27),
    ):
        selected = ((vertices[:, 0] >= lower[0]) & (vertices[:, 0] <= upper[0])
                    & (map_z >= lower[1]) & (map_z <= upper[1])
                    & (vertices[:, 2] >= lower[2]) & (vertices[:, 2] <= upper[2]))
        x, z = vertices[selected, 0], map_z[selected]
        (ax, az), (bx, bz) = wall
        wall_x = ax + (z - az) * ((bx - ax) / (bz - az))
        overhang = np.minimum(x - wall_x, 0.0)
        vertices[selected, 0] = x - (1.0 - projection_scale) * overhang
        changed |= bool(np.any(overhang))
    return changed


def approach_surfaces(scene):
    """Build the two surveyed approaches and fill the threshold-to-path gap."""
    from shapely import LineString, Point, Polygon, box, union_all
    from shapely.ops import nearest_points

    limits = box(139, -630, 180, -591)
    footprints = []
    for building in scene["buildings"]:
        ring = building.get("fp")
        if not ring or len(ring) < 3:
            continue
        footprint = Polygon(ring).buffer(0)
        if footprint.intersects(limits):
            footprints.append(footprint.buffer(0.015))
    walls = union_all(footprints)

    road = LineString(BAZAR).buffer(BAZAR_WIDTH / 2, cap_style="flat")
    path = LineString(FOOTWAY)
    step = Point(ENTRANCE)
    nearest = nearest_points(step, path)[1]
    # Start just inside the dated doorway marker. The shell trims the inside,
    # while the visible step sits on top of this continuous apron.
    landing = LineString([(step.x - 0.18, step.y), nearest.coords[0]]).buffer(0.98)
    footway = path.buffer(FOOTWAY_WIDTH / 2, cap_style="flat").union(landing)
    return {
        "carriageway": road.difference(walls),
        "footway": footway.difference(walls.union(road)),
    }


def bazar_road_repairs(scene):
    """Fit the playable road around mapped walls at the bend and junction."""
    from shapely import LineString, Polygon, box, union_all

    bazar = next(line for line in scene["road_lines"] if line["name"] == "Bazar Road")
    half_width = bazar["w"] / 2
    axis = LineString(bazar["xz"])
    paved = axis.buffer(half_width, cap_style="flat")
    # Use the available width at the Chapel tie-in. The connecting foundation
    # already owns the far end, so only fill the seam on the Bazar approach.
    junction = paved.intersection(box(152.30, -481.12, 158.05, -478.86))

    # Kapasi's mapped corner approaches the axis. Taper into the open side
    # opposite the corner so the usable width does not disappear at the bend.
    # These dimensions fit the game's mapped geometry and are not survey data.
    start, stop = np.asarray(bazar["xz"][-2:], dtype=float)
    along = (stop - start) / np.linalg.norm(stop - start)
    normal = np.array((-along[1], along[0]))
    stations = ((11.5, 0.0), (17.0, 0.58), (19.6, 0.58), (24.2, 0.0))
    outer = [start + along * s + normal * (half_width + extra) for s, extra in stations]
    inner = [start + along * s + normal * (half_width - 0.08) for s, _ in reversed(stations)]
    pinch = Polygon([*outer, *inner])

    limits = junction.union(pinch).envelope
    masks = (Polygon(building["fp"]).buffer(0.08) for building in scene["buildings"]
             if len(building.get("fp", ())) >= 3)
    footways = (Polygon(face) for key in ("footway", "sidewalk") for face in scene["roads"][key])
    occupied = union_all([shape for shapes in (masks, footways) for shape in shapes if shape.intersects(limits)])
    return junction.difference(occupied), pinch.difference(occupied)


def build_mosque_approach(scene, collection):
    import bpy
    from shapely import constrained_delaunay_triangles
    from L2_facades import Bucket

    surfaces = approach_surfaces(scene)
    objects = []
    for key, name, material, height in (
        ("carriageway", "WarodaMosqueBazarCarriageway", "mat_L1_asphalt_lane", 0.046),
        ("footway", "WarodaMosquePublicFootway", "mat_L1_concrete", 0.056),
    ):
        bucket = Bucket(name, bpy.data.materials[material], uv=4.0)
        for face in constrained_delaunay_triangles(surfaces[key]).geoms:
            points = [(x, -z, height) for x, z in list(face.exterior.coords)[:-1]]
            bucket.face(points, (0, 0, 1))
        obj = bucket.build(collection)
        obj["bandra_section"] = "ground"
        obj["bandra_collision"] = True
        objects.append(obj)
    junction, pinch = bazar_road_repairs(scene)
    for name, patch, heights in (
        ("WarodaBazarJunctionPavement", junction, ((-481.12, -478.86), (0.041, 0.030))),
        ("BazarKapasiCarriageway", pinch, ((-506.0, -486.0), (0.042, 0.042))),
    ):
        apron = Bucket(name, bpy.data.materials["mat_L1_asphalt_lane"], uv=4.0)
        for face in constrained_delaunay_triangles(patch).geoms:
            points = [(x, -z, float(np.interp(z, *heights))) for x, z in list(face.exterior.coords)[:-1]]
            apron.face(points, (0, 0, 1))
        pavement = apron.build(collection)
        pavement["bandra_section"] = "ground"
        pavement["bandra_collision"] = True
        objects.append(pavement)
    return objects


def mosque_frontage_mask(name, triangles):
    """Retire low stock projections identified on the two public approaches."""
    collision = name.startswith("V1_BandraBalconyCollision")
    if not collision and not name.startswith(_STOCK_FRONTAGE):
        return None

    # Input coordinates are Blender x, -map z, height. Isolate individual
    # pieces by the complete bounds so wall faces and upper floors survive.
    low = triangles.min(axis=1)
    high = triangles.max(axis=1)

    def within(x_min, x_max, z_min, z_max, y_min, y_max):
        lower = np.array((x_min, -z_max, y_min))
        upper = np.array((x_max, -z_min, y_max))
        return ((low >= lower - 0.006) & (high <= upper + 0.006)).all(axis=1)

    if collision:
        # The AABB-only proxy for the retired Rahat Manzil balcony.
        return within(145.807, 147.335, -620.564, -617.601, 3.579, 4.692)

    if name.startswith("L2_sills_and_chajjas"):
        return (
            within(144.28, 146.38, -599.20, -596.12, 2.59, 2.74)
            | within(146.48, 148.32, -620.55, -617.91, 2.28, 2.47)
            | within(145.95, 148.12, -623.79, -620.40, 3.82, 4.04)
        )

    # All balusters, returns and fascia of the affected projections are
    # removed together. The adjoining windows and doors use separate faces.
    return (
        within(145.79, 147.47, -620.75, -617.47, 3.55, 4.80)
        | within(146.38, 149.15, -596.01, -594.62, 1.70, 2.00)
    )
