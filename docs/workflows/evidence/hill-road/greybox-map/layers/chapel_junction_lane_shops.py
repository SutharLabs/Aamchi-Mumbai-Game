"""Reference-fitted low storefronts at the Chapel Road junction (CJ05–16)."""

from functools import lru_cache
import json
import math
from pathlib import Path

from ranwar_east_retail_signs import WEIGHT, write_outline
from ranwar_junction_shop_signs import JEFF_RING, JEFF_WAY


CLASSIC_START = 2.45
CLASSIC_END = 5.78
ROW_START = 4.20
ROW_SETBACK = 2.31
ALLEY_LEFT = 1.36
ALLEY_DEPTH = 1.88
FERN_CENTER = 7.46
FERN_END = 9.04
SAFE_WALL_JOIN = (160.929, -474.086)
MARKET_ROAD_CUT = ((160.657346, -474.306954), (163.496560, -470.921718))
SECONDARY_REAR_WAY = 792086717
MARKET_EAVE = 5.91
HOUSE_EAVE = 5.63
OLD_FOOTWAY = ((165.75, -465.43), (170.81, -467.35))
FERN_SCRIPT = "ए. फर्न्स"
FERN_OUTLINE = Path(__file__).with_suffix(".json")


def fern_access_anchor():
    from chapel_junction_lane_houses import lane_frame

    (x, z), _, (nx, nz) = lane_frame(0, ROW_START + FERN_CENTER, -1, ROW_SETBACK)
    return {"x": round(x, 2), "z": round(z, 2),
            "heading_deg": round(math.degrees(math.atan2(-nx, -nz)) % 360, 2)}


def caterers_alley_fit():
    from chapel_junction_lane_houses import lane_frame

    center = (ALLEY_LEFT + CLASSIC_START) * .5
    mouth, _, outward = lane_frame(0, ROW_START + center, -1, ROW_SETBACK)
    return {"width_m": CLASSIC_START - ALLEY_LEFT, "modeled_depth_m": ALLEY_DEPTH,
            "mouth_xz": mouth,
            "approach_xz": tuple(a + .55 * n for a, n in zip(mouth, outward, strict=True)),
            "inside_xz": tuple(a - 1.23 * n for a, n in zip(mouth, outward, strict=True))}


def _old_return_local(points):
    import numpy as np

    origin, end = np.array(JEFF_RING[1]), np.array(JEFF_RING[2])
    tangent = (end - origin) / np.linalg.norm(end - origin)
    outward = np.array((-tangent[1], tangent[0]))
    offsets = points[:, :, [0, 2]] - origin
    return offsets @ tangent, offsets @ outward


def _exposed_corner_cut(points):
    span, depth = _old_return_local(points)
    return ((span.min(axis=1) > 1.33) & (span.min(axis=1) < 1.92)
            & (span.max(axis=1) <= 6.05) & (depth.min(axis=1) > -0.37)
            & (depth.max(axis=1) < 0.27))


def _legacy_market_cut(points):
    import numpy as np

    start, end = np.asarray((160.8955, -474.0261)), np.asarray((163.498, -470.923))
    length = np.linalg.norm(end - start)
    tangent = (end - start) / length
    normal = np.array((-tangent[1], tangent[0]))
    vertices = points[:, :, [0, 2]] - start
    span, depth = vertices @ tangent, vertices @ normal
    # The parcel cut stands in front of the narrow alley and the relocated Classic display.
    # Match that vertical cut without removing the paving or the wall in front of Safe.
    return ((span.min(axis=1) >= -.003) & (span.max(axis=1) <= length + .003)
            & (np.abs(depth).max(axis=1) < .018) & (np.ptp(points[:, :, 1], axis=1) > 2.4))


def stock_face_mask(points, material):
    """Retire the Classic return fascia and the protruding old corner cut."""
    import numpy as np

    if material == "mat_L2_chapel_market_wall":
        return _exposed_corner_cut(points) | _legacy_market_cut(points)
    prefix = "mat_L2_chapel_market_"
    paint = {"awning", "blue", "ink", "navy", "shutter", "shutter_ridge", "roof_edge"}
    if not material.startswith(prefix) or material[len(prefix):] not in paint:
        return np.zeros(len(points), dtype=bool)
    span, depth = _old_return_local(points)
    return ((span.min(axis=1) > 1.3) & (span.max(axis=1) < 6.30)
            & (depth.min(axis=1) > -0.31) & (depth.max(axis=1) < 0.35))


def collision_face_mask(points):
    """Trim just the obsolete upright cut immediately in front of Classic."""
    return ((_exposed_corner_cut(points) & (points[:, :, 1].max(axis=1) > 0.50))
            | _legacy_market_cut(points))


@lru_cache(maxsize=1)
def fern_outline():
    baked = json.loads(FERN_OUTLINE.read_text(encoding="utf-8"))
    sign = baked["signs"]["fern"]
    if (baked["language"], baked["weight"], sign["nfc"]) != ("mr", WEIGHT, FERN_SCRIPT):
        raise ValueError("Regenerate the A. Fern’s sign outlines")
    return sign


def _classic(frame, materials):
    from bandra_studio import write_sign

    a, b = CLASSIC_START, CLASSIC_END
    box = frame.box
    box(materials["blue"], a, b, 2.465, 3.087, -.01, .133)
    box(materials["blue_edge"], a - .024, b + .024, 3.061, 3.146, -.035, .166)
    write_sign(frame, materials["white"], "Classic Furnishing", (a + b) * .5,
               2.640, .141, b - a - .20, .225)
    box(materials["roof"], a - .015, b + .015, 3.147, 3.207, -.035, .317)
    frame.quad(materials["interior"], a + .04, b - .04, .13, 2.465, .044)
    box(materials["stone"], a - .015, b + .025, .02, .128, -.015, .052)
    box(materials["wood"], a + .048, b - .048, 2.375, 2.472, .047, .30)
    for center in (a + .052, b - .13):
        box(materials["wood"], center, center + .086, .128, 2.433, .044, .30)

    # Fabric stock is visible against the back of the opening. Keep the
    # central reveal open and group the display rolls beside the jambs.
    for level in (.46, .83, 1.21, 1.61, 2.01):
        box(materials["wood"], a + .19, b - .58, level, level + .028, .052, .164)
    swatches = ("rust", "blue", "plum", "green", "natural")
    for row, level in enumerate((.49, .86, 1.24, 1.64, 2.04)):
        for column in range(6):
            lo = a + .21 + column * .37
            top = level + .18 + ((column + row) % 3) * .035
            box(materials[swatches[(row + column) % len(swatches)]],
                lo, lo + .275, level, top, .058, .125)
            box(materials["natural"], lo + .035, lo + .058, level, top, .125, .13)

    box(materials["stone"], a + .15, a + .91, .028, .739, .17, .287)
    box(materials["wood"], a + .13, a + .94, .737, .781, .15, .312)
    for index, (center, y0, rows) in enumerate(((a + 1.04, .19, 4), (b - .56, .23, 8), (b - .27, .20, 4))):
        box(materials["wood"], center - .092, center + .102, .028, y0 - .072, .122, .309)
        for row in range(rows):
            cloth = materials[swatches[(2 * index + row) % len(swatches)]]
            _fabric_roll(frame, cloth, materials["natural"],
                         center + .013 * (row % 2), y0 + row * .153, .074)


def _fabric_roll(frame, cloth, rim, a, y, radius):
    profile = tuple((a + radius * math.cos(step * math.tau / 12),
                     y + radius * math.sin(step * math.tau / 12)) for step in range(12))
    frame.prism(cloth, profile, .124, .311)
    for spin in (1.0, .68, .37):
        outer = radius * spin
        inner = outer - .009
        for step in range(12):
            angles = (step * math.tau / 12, (step + 1) * math.tau / 12)
            points = [frame.p(a + r * math.cos(theta), y + r * math.sin(theta), .312)
                      for r, theta in ((outer, angles[0]), (outer, angles[1]),
                                       (inner, angles[1]), (inner, angles[0]))]
            rim.face(points, frame.nb)


def _fern(frame, materials):
    from bandra_studio import write_sign

    center = FERN_CENTER
    a, b = CLASSIC_END + .08, FERN_END

    frame.box(materials["black"], a, b, 2.51, 3.38, -.025, .113)
    frame.box(materials["black"], a, b, 2.371, 2.518, -.025, .123)
    frame.box(materials["wood"], a + .07, b - .07, 2.245, 2.371, -.01, .085)
    frame.box(materials["stone"], center - .57, center + .57, .03, .125, -.73, .16)
    frame.box(materials["black"], center - .56, center - .50, .123, 2.25, -.59, .08)
    frame.box(materials["black"], center + .51, center + .57, .123, 2.25, -.59, .08)
    frame.box(materials["glass"], center - .503, center + .508, .139, 2.211, -.53, -.498)
    frame.box(materials["black"], center - .025, center + .025, .128, 2.25, -.527, -.451)
    for height in (.129, 2.214):
        frame.box(materials["black"], center - .51, center + .512, height, height + .041, -.529, -.454)
    frame.box(materials["white"], center + .035, center + .049, 1.04, 1.248, -.457, -.443)
    for start, end in ((a, center - .55), (center + .55, center + .72)):
        frame.box(materials["black"], start, end, .131, 2.39, -.016, .10)
    frame.box(materials["glass"], center + .725, b - .095, .194, 2.213, .018, .061)
    for start in (center + .73, b - .127):
        frame.box(materials["black"], start, start + .042, .164, 2.26, .055, .077)
    frame.box(materials["black"], center + .71, b - .072, .16, .201, .055, .077)
    frame.box(materials["black"], center + .71, b - .072, 2.212, 2.261, .055, .077)

    mid = (a + b) / 2
    write_outline(frame, materials["white"], fern_outline(), a + .68, 2.831, .119, 1.10, .29)
    write_sign(frame, materials["white"], "A. Fern’s", b - .73, 2.82, .119, 1.26, .245)
    frame.box(materials["white"], mid - .31, mid + .31, 2.616, 2.764, .111, .120)
    write_sign(frame, materials["black"], "SINCE 1962", mid, 2.645, .124, .55, .082)
    write_sign(frame, materials["white"], "The Bespoke Studio", mid, 2.412, .129, 1.54, .073)
    frame.prism(materials["white"], ((mid - .081, 3.132), (mid + .081, 3.132),
                (mid + .063, 3.263), (mid, 3.316), (mid - .063, 3.263)), .111, .126)


def _tutorials(materials):
    from bandra_studio import write_sign
    from chapel_junction_lane_houses import CROSS_PORCH, lane_frame
    from L2_facades import Frame

    # The tutorial board faces both approaches. Its right-hand wall seam
    # follows the lower return ahead of the existing cross-braced gallery.
    frame = Frame(*lane_frame(1, 4.72, -1, 2.65))
    frame.box(materials["cement"], 0, 2.30, .029, 3.32, -.30, .0, faces="FLRT")
    frame.box(materials["interior"], .08, .77, .14, 2.375, .006, .02)
    frame.box(materials["wood"], .082, .153, .135, 2.43, .021, .095)
    frame.box(materials["wood"], .713, .785, .135, 2.43, .021, .095)
    frame.box(materials["wood"], .083, .786, 2.36, 2.447, .021, .095)
    frame.box(materials["stone"], .09, .77, .03, .14, .02, .148)
    # CJ13–16 show an opaque blue-grey service door next to the tutorial board.
    frame.box(materials["wood"], 1.17, 1.75, .24, 2.22, .020, .058)
    frame.box(materials["service_door"], 1.223, 1.685, .275, 2.135, .057, .073)
    for height in (.315, 1.226):
        frame.quad(materials["sheet_crease"], 1.244, 1.666, height, height + .009, .075)
    for height in (.43, 1.95):
        frame.box(materials["rust"], 1.667, 1.706, height, height + .061, .073, .085)
    frame.box(materials["black"], 1.248, 1.269, 1.012, 1.115, .074, .096)
    frame.box(materials["cement"], 1.10, 1.82, 2.14, 2.275, .012, .204)
    frame.box(materials["blue"], .84, 1.42, .285, 1.637, .062, .088)
    frame.quad(materials["paper"], .871, 1.39, .319, 1.603, .091)
    write_sign(frame, materials["blue"], "S.S. TUTORIALS", 1.13, 1.397, .095, .46, .077)
    # The remaining lesson lettering is indistinct in the supplied photo.
    for index, width in enumerate((.37, .42, .34, .41, .27, .36)):
        frame.quad(materials["ink_secondary"], 1.13 - width / 2, 1.13 + width / 2,
                   1.237 - .127 * index, 1.246 - .127 * index, .093)

    origin_x, origin_y, _ = frame.p(.84, 0, .08)
    hanger = Frame((origin_x, -origin_y), frame.n, frame.t)
    hanger.box(materials["blue"], .0, .53, 1.97, 2.762, -.027, .027, faces="FKLRTB")
    for scale in (-1, 1):
        pane = Frame(hanger.o, hanger.t, tuple(scale * n for n in hanger.n))
        pane.quad(materials["paper"], .039, .49, 2.009, 2.723, .030)
        pane.quad(materials["ink_secondary"], .062, .468, 2.397, 2.416, .032)
        write_sign(pane, materials["blue"], "S.S.", .265, 2.226, .035, .33, .116)
        write_sign(pane, materials["blue"], "TUTORIALS", .265, 2.103, .035, .39, .071)
    frame.box(materials["black"], .817, .867, 2.756, 2.797, .046, .647)

    strip_station = CROSS_PORCH.start - .35
    seam = Frame(*lane_frame(1, strip_station, -1, CROSS_PORCH.setback - .09))
    seam.box(materials["sheet"], 0, .40, .062, 5.40, -.031, .006, faces="FLRT")
    for index in range(7):
        a = .012 + .054 * index
        seam.box(materials["sheet"] if index % 3 else materials["sheet_crease"],
                 a, a + .024, .081, 5.365 - .008 * index, .005, .026, faces="FLRT")
    for low, high, start in ((.14, .415, .026), (.43, .71, .172), (4.77, 5.33, .312)):
        seam.quad(materials["rust"], start, start + .012, low, high, .028)


def _edge_frame(start, end):
    from L2_facades import Frame

    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    return Frame(start, tangent, (-tangent[1], tangent[0])), length


def _world(frame, station, depth=0.0):
    x, minus_z, _ = frame.p(station, 0.0, -depth)
    return (x, -minus_z)


def _corner_station(frame, next_origin, next_tangent):
    dx, dz = (q - p for p, q in zip(frame.o, next_origin, strict=True))
    tx, tz = frame.t
    vx, vz = next_tangent
    return (dx * vz - dz * vx) / (tx * vz - tz * vx)


def _rear_edge_depth(frame, station, edge):
    """Intersect a Chapel-normal section with the recorded market rear edge."""
    local = []
    for point in edge:
        offset = tuple(v - o for v, o in zip(point, frame.o, strict=True))
        local.append((sum(v * t for v, t in zip(offset, frame.t, strict=True)),
                      -sum(v * n for v, n in zip(offset, frame.n, strict=True))))
    (a, low), (b, high) = local
    return low + (station - a) * (high - low) / (b - a)


def _chapel_rear_geometry(scene, frame, corner, tutorial_frame):
    """Plan the roof extents from the retained OSM parcel and its neighbor."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import split

    mapped = {row["way"]: Polygon(row["fp"]) for row in scene["buildings"]
              if row["way"] in (JEFF_WAY, SECONDARY_REAR_WAY)}
    market = mapped[JEFF_WAY]
    if not market.equals(Polygon(JEFF_RING)):
        raise ValueError("Review the Chapel shop row against the changed market footprint.")
    start, end = MARKET_ROAD_CUT
    span = tuple(b - a for a, b in zip(start, end, strict=True))
    cut = LineString((tuple(a - 2.0 * v for a, v in zip(start, span, strict=True)),
                      tuple(b + 2.0 * v for b, v in zip(end, span, strict=True))))
    # The established market roof already covers the larger retained portion.
    retained = max(split(market, cut).geoms, key=lambda part: part.area)

    edge = (JEFF_RING[3], JEFF_RING[2])
    depths = [_rear_edge_depth(frame, station, edge) for station in (CLASSIC_START, FERN_END)]
    market_front = [_world(frame, station) for station in (CLASSIC_START, FERN_END)]
    market_back = [_world(frame, station, depth) for station, depth in
                   zip((CLASSIC_START, FERN_END), depths, strict=True)]

    # The photos establish these house fronts but the local extract does not
    # identify a rear ring for them. Reuse the market cross-parcel scale and
    # keep a measured gap from the separate unnamed-footway building.
    houses_front = [market_front[-1], _world(frame, corner), tutorial_frame.o, _world(tutorial_frame, 2.25)]
    shoulder = math.dist(JEFF_RING[1], JEFF_RING[2])
    cap = shoulder * .88
    other = mapped[SECONDARY_REAR_WAY]
    houses_back = [market_back[-1]]
    for index, point in enumerate(houses_front[1:], start=1):
        start = houses_front[index - 1]
        end = houses_front[min(index + 1, len(houses_front) - 1)]
        tangent = ((end[0] - start[0]) / math.dist(start, end), (end[1] - start[1]) / math.dist(start, end))
        inward = (tangent[1], -tangent[0])
        far = tuple(p + (cap + .9) * n for p, n in zip(point, inward, strict=True))
        occupied = LineString((point, far)).intersection(other)
        distance = cap if occupied.is_empty else min(cap, other.distance(point) - .9)
        houses_back.append(tuple(p + distance * n for p, n in zip(point, inward, strict=True)))
    house_ring = Polygon(houses_front + list(reversed(houses_back)))
    if not house_ring.is_valid or house_ring.distance(other) < .70:
        raise ValueError("The Chapel house rear no longer clears its mapped footway neighbor.")
    return retained, market_front, market_back, houses_front, houses_back


def _point_height(point, height):
    return (point[0], -point[1], height)


def _midpoint(a, b, fraction):
    return tuple(p + (q - p) * fraction for p, q in zip(a, b, strict=True))


def _roof_slope(a, b, c, d, near, far, materials, collision, retained=None):
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import LineString, Point, Polygon

    whole = Polygon((a, b, c, d))
    patch = whole if retained is None else whole.difference(retained)
    if patch.is_empty:
        return
    base, crest = LineString((a, b)), LineString((d, c))

    def height(point):
        location = Point(point)
        before, after = location.distance(base), location.distance(crest)
        return near + (far - near) * before / (before + after)

    for triangle in constrained_delaunay_triangles(patch).geoms:
        if triangle.area < 1e-5:
            continue
        points = [_point_height(point, height(point)) for point in list(triangle.exterior.coords)[:-1]]
        materials["roof"].face(points, (0.0, 0.0, 1.0))
        collision.face(points, (0.0, 0.0, 1.0))

    # A stepped abutment closes the roof joint without covering the retained roof.
    if retained is not None:
        joint = whole.intersection(retained.boundary)
        center = retained.representative_point()
        for run in getattr(joint, "geoms", (joint,)):
            if run.geom_type != "LineString" or run.length < .02:
                continue
            for start, end in zip(run.coords[:-1], run.coords[1:], strict=True):
                if math.dist(start, end) < .008:
                    continue
                face = [_point_height(start, MARKET_EAVE), _point_height(end, MARKET_EAVE),
                        _point_height(end, max(6.10, height(end))),
                        _point_height(start, max(6.10, height(start)))]
                outside = ((start[0] + end[0]) * .5 - center.x,
                           center.y - (start[1] + end[1]) * .5, 0.0)
                materials["roof"].face(face, outside)
                collision.face(face, outside)


def _rear_wall(a, b, low, high, materials, collision, retained=None):
    from shapely.geometry import LineString, Point

    axis = LineString((a, b))
    exposed = axis if retained is None else axis.difference(retained.buffer(.004))
    for run in getattr(exposed, "geoms", (exposed,)):
        if run.is_empty or run.geom_type != "LineString" or run.length < .02:
            continue
        left, right = run.coords[0], run.coords[-1]
        dx, dz = right[0] - left[0], right[1] - left[1]
        left_height = low + (high - low) * axis.project(Point(left)) / axis.length
        right_height = low + (high - low) * axis.project(Point(right)) / axis.length
        face = [_point_height(left, .015), _point_height(right, .015),
                _point_height(right, right_height), _point_height(left, left_height)]
        outside = (-dz, -dx, 0.0)
        materials["plaster"].face(face, outside)
        collision.face(face, outside)
        plinth = [_point_height(left, .015), _point_height(right, .015),
                  _point_height(right, .246), _point_height(left, .246)]
        materials["stone"].face([(x - dz * .005 / run.length, y - dx * .005 / run.length, z)
                                 for x, y, z in plinth], outside)


def _roofed_rear(front, back, eave, rise, materials, collision, retained=None, open_left=False):
    crest = [_midpoint(a, b, .46) for a, b in zip(front, back, strict=True)]
    for a, b, c, d, e, f in zip(front[:-1], front[1:], crest[1:], crest[:-1],
                               back[1:], back[:-1], strict=True):
        _roof_slope(a, b, c, d, eave, eave + rise, materials, collision, retained)
        _roof_slope(d, c, e, f, eave + rise, eave, materials, collision, retained)
        _rear_wall(e, f, eave, eave, materials, collision, retained)
    for index in ((-1,) if open_left else (0, -1)):
        edge = (front[index], crest[index], back[index])
        heights = (eave, eave + rise, eave)
        if index == 0:
            edge = edge[::-1]
        for a, b, low, high in zip(edge[:-1], edge[1:], heights[:-1], heights[1:], strict=True):
            _rear_wall(a, b, low, high, materials, collision, retained)


def _build_rear_volumes(scene, frame, corner, tutorial_frame, materials, collision):
    retained, market, market_back, houses, houses_back = _chapel_rear_geometry(
        scene, frame, corner, tutorial_frame)
    _roofed_rear(market, market_back, MARKET_EAVE, .65, materials, collision, retained)
    _roofed_rear(houses, houses_back, HOUSE_EAVE, .58, materials, collision, open_left=True)

    # Keep the only visible near-side return at the photographed narrow alley.
    frame.box(materials["cement"], CLASSIC_START, CLASSIC_START + .074,
              .015, MARKET_EAVE, -ALLEY_DEPTH, -.040, "L")
    frame.box(collision, CLASSIC_START, CLASSIC_START + .074,
              .015, MARKET_EAVE, -ALLEY_DEPTH, -.040, "L")


def _attached_house(frame, a, b, materials, collision):
    frame.quad(materials["plaster"], a, b, .011, HOUSE_EAVE, 0.0)
    frame.quad(collision, a, b, .00, HOUSE_EAVE, 0.0)
    frame.box(materials["stone"], a, b, .02, .24, -.025, .047)
    frame.box(materials["weatherboard"], a, b, 2.745, 2.862, -.033, .072)
    frame.box(materials["weatherboard"], a, b, 4.976, 5.034, -.033, .052)
    for y in (1.03, 3.25):
        count = max(1, round((b - a) / 1.65))
        for index in range(count):
            center = a + (index + .5) * (b - a) / count
            half = min(.40, (b - a) / (3.0 * count))
            frame.box(materials["wood"], center - half - .042, center + half + .042,
                      y - .042, y + 1.13, -.015, .075)
            frame.quad(materials["interior"], center - half, center + half, y, y + 1.085, .078)
            frame.box(materials["stone"], center - half - .058, center + half + .058,
                      y - .055, y - .010, -.021, .104)
            for bar in range(1, 6):
                x = center - half + (bar / 6) * 2 * half
                frame.box(materials["black"], x - .010, x + .010, y, y + 1.080, .081, .100)
            for y_bar in (y + .23, y + .62, y + .91):
                frame.box(materials["black"], center - half, center + half, y_bar, y_bar + .019, .082, .104)


def _narrow_alley(frame, materials, collision):
    # CA02 establishes a pedestrian gap. The inward return closes the modeled
    # segment beyond the part discernible from the street.
    a, b = ALLEY_LEFT, CLASSIC_START
    frame.box(materials["cement"], a - .085, a, .015, 5.80, -ALLEY_DEPTH, .0, "FKLRT")
    frame.box(collision, a - .085, a, .015, 5.80, -ALLEY_DEPTH, .0, "FKR")
    frame.box(materials["interior"], a, b, .02, 3.30, -ALLEY_DEPTH - .08, -ALLEY_DEPTH, "F")
    frame.quad(collision, a, b, .015, 3.30, -ALLEY_DEPTH)
    frame.box(materials["stone"], a, b, .026, .13, -ALLEY_DEPTH, .26, "FT")
    frame.box(collision, a, b, .026, .13, -ALLEY_DEPTH, .26, "T")
    # Connect the uneven mouth to the existing asphalt across the inherited verge seam.
    lead_in = [frame.p(a, .13, .259), frame.p(b, .13, .259),
               frame.p(b, .030, .728), frame.p(a, .030, .728)]
    materials["stone"].face(lead_in, (0.0, 0.0, 1.0))
    collision.face(lead_in, (0.0, 0.0, 1.0))
    for y in (.23, 1.10, 1.17, 1.24):
        frame.box(materials["wood"], a - .008, a + .014, y, y + .020, -ALLEY_DEPTH + .03, -.055)

    # The utility post and visible cable follow the Classic jamb outside the walk line.
    post = b + .11
    frame.box(materials["blue_edge"], b + .004, b + .17, .131, 3.128, -.019, .104)
    frame.box(materials["black"], post - .048, post + .049, .130, 4.16, .094, .189)
    frame.box(materials["stone"], post - .065, post + .077, .132, .258, .081, .207)
    frame.box(collision, post - .048, post + .049, .130, 4.16, .094, .189, "FLR")
    frame.box(materials["paper"], post - .031, post + .073, 1.18, 1.51, .188, .221)


def _connected_row(scene, materials, collision):
    from chapel_junction_lane_houses import lane_frame
    from L2_facades import Frame

    frame = Frame(*lane_frame(0, ROW_START, -1, ROW_SETBACK))
    next_origin, next_tangent, _ = lane_frame(1, 0.0, -1, ROW_SETBACK)
    corner = _corner_station(frame, next_origin, next_tangent)
    tutorial_frame = Frame(*lane_frame(1, 4.72, -1, 2.65))
    row_edge = _world(frame, ALLEY_LEFT)
    joint_frame, joint_width = _edge_frame(SAFE_WALL_JOIN, row_edge)

    # Complete the Safe corner up to the narrow confirmed alley mouth.
    joint_frame.quad(materials["cement"], 0.0, joint_width, .0, 5.91, 0.0)
    joint_frame.quad(collision, 0.0, joint_width, .0, 5.91, 0.0)
    joint_frame.box(materials["roof"], 0.0, joint_width, 5.75, 5.92, -.49, .022)
    _narrow_alley(frame, materials, collision)

    _build_rear_volumes(scene, frame, corner, tutorial_frame, materials, collision)
    left, right = FERN_CENTER - .55, FERN_CENTER + .55
    for a, b in ((CLASSIC_START, left), (right, FERN_END)):
        frame.quad(materials["cement"], a, b, .0, 3.355, -.019)
        frame.quad(collision, a, b, .0, 3.355, -.019)
    frame.quad(collision, left, right, .03, 2.405, -.57)
    frame.quad(collision, left, right, 2.405, 3.355, -.019)
    frame.box(collision, left, right, .078, .125, -.57, .13, "T")
    for x, side in ((left, "R"), (right, "L")):
        frame.box(collision, x - .021, x + .021, .10, 2.405, -.57, -.019, side)

    # One upper storey ties the market frontage to the recolored house wall.
    frame.quad(materials["weatherboard"], CLASSIC_START, FERN_END, 3.356, 5.77, 0.0)
    frame.quad(collision, CLASSIC_START, FERN_END, 3.355, MARKET_EAVE, 0.0)
    frame.box(materials["wood"], CLASSIC_START, FERN_END, 3.44, 3.56, -.025, .151)
    frame.box(materials["wood"], CLASSIC_START, FERN_END, 5.463, 5.55, -.021, .152)
    frame.box(materials["roof"], CLASSIC_START, FERN_END, 5.763, MARKET_EAVE, -.016, .084, "FRT")
    for center in (2.91, 3.83, 4.75, 5.67, 6.59, 7.51, 8.43):
        frame.box(materials["wood"], center - .416, center + .416, 3.66, 5.36, -.021, .084)
        frame.quad(materials["glass"], center - .368, center + .368, 4.26, 5.313, .088)
        frame.box(materials["white"], center - .397, center + .397, 4.215, 4.276, .070, .109)
        frame.box(materials["white"], center - .02, center + .02, 4.251, 5.327, .077, .115)
        for x in (-.30, -.17, -.04, .09, .22, .35):
            frame.box(materials["white"], center + x - .010, center + x + .010,
                      3.719, 4.215, .074, .109)

    _classic(frame, materials)
    _fern(frame, materials)
    _attached_house(frame, FERN_END, corner, materials, collision)
    house_frame, house_width = _edge_frame(_world(frame, corner), tutorial_frame.o)
    _attached_house(house_frame, 0.0, house_width, materials, collision)
    tutorial_frame.quad(materials["plaster"], 0.0, 2.25, 3.31, HOUSE_EAVE, 0.0)
    tutorial_frame.quad(collision, 0.0, 2.25, .0, HOUSE_EAVE, -.20)

    # Keep the existing steps along the neighboring row. The Classic entrance meets at-grade asphalt.
    for edge, a, b, depth in ((frame, CLASSIC_END, corner, .31),
                              (house_frame, 0.0, house_width, .31),
                              (tutorial_frame, 0.0, 2.25, .31)):
        edge.box(materials["stone"], a, b, .029, .149, -.04, depth, "FT")
        edge.box(collision, a, b, .029, .149, -.04, depth, "T")


def build(collection, scene, keep_out):
    import numpy as np
    from L2_facades import Bucket, M, PLA, WEA

    materials = {}
    for name, color, finish in (
        ("stone", (.74, .687, .596), PLA), ("cement", (.65, .57, .46), PLA),
        ("wood", (.28, .19, .106), WEA), ("interior", (.07, .059, .042), {}),
        ("black", (.118, .116, .109), {}), ("glass", (.135, .18, .162), {}),
        ("blue", (.12, .22, .42), {}), ("blue_edge", (.18, .33, .55), WEA),
        ("plum", (.39, .19, .26), {}),
        ("green", (.27, .36, .24), {}), ("natural", (.77, .653, .524), {}),
        ("rust", (.42, .236, .155), {}), ("white", (.91, .875, .798), {}),
        ("paper", (.76, .77, .75), WEA), ("ink_secondary", (.35, .32, .318), {}),
        ("sheet", (.60, .56, .50), WEA), ("sheet_crease", (.46, .405, .36), WEA),
        ("service_door", (.25, .28, .29), WEA), ("plaster", (.70, .62, .49), WEA),
        ("weatherboard", (.51, .57, .43), WEA), ("roof", (.24, .20, .16), WEA),
    ):
        key = "chapel_lane_shop_" + name
        materials[name] = Bucket(key, M(key, color, .80, **finish), 2.0)

    collision = Bucket("chapel_lane_shop_collision", materials["cement"].mat)
    _connected_row(scene, materials, collision)
    _tutorials(materials)
    objects = []
    for bucket in (*materials.values(), collision):
        if not bucket.f:
            continue
        vertices = np.array([(x, -y) for x, y, height in bucket.v if height > .060]).reshape(-1, 2)
        for (path, _), half in zip(keep_out.paths, keep_out.path_half_widths, strict=True):
            if len(path) > 2 and np.allclose(path[:2], OLD_FOOTWAY, atol=.01):
                continue
            for a, b in zip(path, path[1:]):
                if keep_out.segment_mask(vertices, a, b, half + .025).size:
                    raise ValueError(f"Chapel shop overlaps the circulation corridor: {bucket.name}")
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if bucket is collision else "architecture"
        if bucket is collision:
            obj["bandra_collision"] = True
        objects.append(obj)
    return objects


if __name__ == "__main__":
    from ranwar_east_retail_signs import bake

    bake({"fern": FERN_SCRIPT}, FERN_OUTLINE, WEIGHT)
