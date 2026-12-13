"""Mapped public approaches from the Bandra island to the coast and studio."""

import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import substring, unary_union


OLD_EDGE_Z = 180.42
PROMENADE = ((17.11, 305.43), (1.61, 321.10), (5.08, 339.04), (9.35, 350.01))
STUDIO_GATE = (240.1073, 229.8736)
GALAXY = (50.60, 280.84)


def continuation(line, endpoint, axis, stop=None):
    """Join the existing paved endpoint to the next part of a pinned OSM way."""
    if line.coords[0][axis] > line.coords[-1][axis]:
        line = LineString(tuple(reversed(line.coords)))
    enter = line.project(Point(endpoint))
    leave = line.length if stop is None else line.project(Point(stop))
    if leave - enter < 3.0:
        raise ValueError("The existing Bandra route does not meet its surveyed continuation.")
    return LineString((endpoint, *substring(line, enter, leave).coords[1:]))


def carriageway(left, right, width):
    corridor = Polygon((*left.coords, *reversed(right.coords)))
    if not corridor.is_valid:
        raise ValueError("The two Bandra lanes form an invalid carriageway.")
    return unary_union((left.buffer(width / 2, quad_segs=6), right.buffer(width / 2, quad_segs=6), corridor)), corridor


def outward_chain(points):
    if points.geom_type != "Polygon" or points.interiors:
        raise ValueError("The Bandra approaches must form one boundary with the existing notch.")
    ring = list(orient(points, sign=1.0).exterior.coords)[:-1]
    ends = [i for i, point in enumerate(ring) if math.isclose(point[1], OLD_EDGE_Z, abs_tol=0.01)]
    if len(ends) != 2:
        raise ValueError("The Bandra approach boundary must meet the old edge at two vertices.")
    start, end = sorted(ends, key=lambda i: ring[i][0], reverse=True)
    chain = [ring[index % len(ring)] for index in range(start, end + (len(ring) if end < start else 0) + 1)]
    if len(chain) < 3 or len(chain) > 256:
        raise ValueError("The expanded Bandra boundary has an invalid number of vertices.")
    return [(round(x, 3), round(z, 3)) for x, z in chain]


def rounded_path(path, minimum_gap=0.65):
    result = []
    for x, z in path:
        point = (round(x, 3), round(z, 3))
        if not result or math.dist(result[-1], point) >= minimum_gap:
            result.append(point)
    return result


def place_extension(mapped, existing_roads, old_notch):
    # Two OSM traces describe each direction. Preserve the previously built pavement at the seams.
    hill_out = continuation(mapped(1137489456), existing_roads[2][1][-1], axis=0)
    hill_return = continuation(mapped(783730705), existing_roads[3][1][-1], axis=0)
    bj_seaward = continuation(mapped(39480556), existing_roads[6][1][0], axis=1, stop=(34.51, 360.12))
    bj_inland = continuation(mapped(783730700), existing_roads[7][1][-1], axis=1, stop=(41.63, 354.95))
    hill, hill_center = carriageway(hill_out, hill_return, 6.5)
    coast, _ = carriageway(bj_seaward, bj_inland, 6.0)

    lane_reserve = unary_union((hill_out.buffer(3.35), hill_return.buffer(3.35)))
    median = hill_center.difference(lane_reserve).intersection(box(127.0, 185.0, 220.0, 260.0))
    median = median.buffer(-0.23, quad_segs=4).buffer(0.21, quad_segs=4)
    median = unary_union([part for part in getattr(median, "geoms", (median,)) if part.area >= 1.4])
    coast_track = substring(mapped(1575931198), 0, mapped(1575931198).length)
    promenade = LineString(PROMENADE)
    public_walk = coast_track.buffer(1.1, quad_segs=4).union(promenade.buffer(1.85, quad_segs=5))

    # The boundary has two outward arms and retains the full existing district.
    # Each arm extends beyond the pavement to keep decorative walls out of walking space.
    shoreline = LineString(((-6, 243), (-10, 280), (-12, 321), (-9, 349), (-1, 372)))
    base = unary_union((Polygon(old_notch), hill.buffer(20, quad_segs=4),
                        coast.buffer(22, quad_segs=4), public_walk.buffer(12, quad_segs=4),
                        shoreline.buffer(13, quad_segs=4)))
    outward = base.intersection(box(-120, OLD_EDGE_Z, 325, 400)).simplify(0.60, preserve_topology=True)
    # Simplification retains the two baseline anchors as well as the corridor's public pavement.
    outline = outward_chain(outward)
    public = unary_union((hill, coast, public_walk)).intersection(box(-120, OLD_EDGE_Z, 325, 400))
    if public.difference(Polygon(outline).buffer(0.01)).area > 0.02:
        raise ValueError("Bandra boundary clips pavement or the public waterfront path.")

    hill_full = rounded_path((*existing_roads[2][1], *hill_out.coords[1:]))
    bj_full = rounded_path((*existing_roads[7][1], *bj_inland.coords[1:]))
    b_walk = [
        (30.10, 165.98), (29.75, 174.80), (28.86, 181.18), (26.25, 194.50), (23.67, 200.50),
        (22.12, 208.12), (19.50, 219.91), (17.11, 240.96), (16.19, 244.02),
        (11.51, 259.56), (7.14, 282.37), (4.69, 299.82), *PROMENADE[1:],
    ]
    # Follow the middle of the public sidewalk from the fork, then cross
    # the curb cut onto the studio's public forecourt.
    h_walk = [
        (48.0, 159.79), (70.0, 171.84), (81.5, 178.14), (85.0, 179.79),
        (102.15, 187.54), (145.65, 207.19), (147.3, 207.82), (185.0, 216.30),
        (190.0, 217.43), (232.0, 227.81), (235.2, 228.58), (236.5, 228.70),
        (238.1, 229.07), (241.78, 230.05),
    ]
    hill_drive = [point for point in hill_full if point[0] < 239.5]
    hill_drive.append((241.0, 234.10))
    bj_drive = [point for point in bj_full if point[1] < 351]
    bj_drive.append((39.38, 352.63))
    routes = dict(bandstand_walk=rounded_path(b_walk), bandstand_drive=rounded_path(bj_drive),
                  mehboob_walk=rounded_path(h_walk), mehboob_drive=rounded_path(hill_drive))
    # Keep the original playable labels and append the mapped lane continuations.
    new_roads = [("Hill Road", rounded_path(hill_out.coords), 6.5),
                 ("Hill Road", rounded_path(hill_return.coords), 6.5),
                 ("B.J. Road", rounded_path(bj_inland.coords), 6.0),
                 ("B.J. Road", rounded_path(bj_seaward.coords), 6.0)]
    metadata = {
        "landmarks": [{"name": name, "position": position} for name, position in (
            ("Bandstand Promenade", PROMENADE[2]), ("Galaxy Apartments", GALAXY), ("Mehboob Studios", STUDIO_GATE))],
        "footway": PROMENADE,
        "routes": routes,
    }
    paint = []
    # The coastal roadway is undivided. Recreate the faded pair of white curve lines.
    seaward_length, inland_length = bj_seaward.length, bj_inland.length
    steps = max(1, math.ceil(min(seaward_length, inland_length) / 2.1))
    midpoint = LineString([tuple((a + b) * 0.5 for a, b in zip(
        bj_seaward.interpolate(i / steps, normalized=True).coords[0],
        bj_inland.interpolate(i / steps, normalized=True).coords[0])) for i in range(steps + 1)])
    for offset in (-0.18, 0.18):
        line = midpoint.offset_curve(offset)
        if line.geom_type != "LineString":
            continue
        for start in range(0, math.floor(line.length) - 2, 5):
            paint.append(substring(line, start, start + 3.8).buffer(0.036, cap_style="flat"))
    return {
        "road": hill.union(coast), "path": public_walk, "outline": outline, "median": median,
        "road_records": new_roads, "metadata": metadata, "paint": unary_union(paint).intersection(coast),
    }
