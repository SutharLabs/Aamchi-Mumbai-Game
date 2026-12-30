"""The tiled upper veranda immediately east of Aryan Villa on Chapel Road."""

import math

import numpy as np
from mathutils import Vector

from L2_facades import Bucket, Frame, M, PLA, WEA, clip_rect
from chapel_frontages import edges, wall_with_openings
from ranwar_timber_access import tag_collision


WAY_ID = 913464141
# Mapped wall polygon in the district frame, beginning at the Aryan Villa end.
FOOTPRINT = ((181.98, -416.90), (178.45, -429.40), (170.84, -427.77),
             (173.25, -421.66), (172.29, -415.55))
ENTRANCE_XZ = (179.07, -427.19)
ENTRANCE_WIDTH = 1.10
DECK_HEIGHT = 2.92
EAVE_HEIGHT = 5.53
RIDGE_HEIGHT = 7.03
SIDE_EAVE = 0.19
STREET_EAVE = 0.28
PLINTH_HEIGHT = 0.57


def facade_mask(vertices_xz, heights):
    """Remove façade dressing inherited from the rectangular retail block."""
    centers = vertices_xz.mean(axis=1)
    masked = np.zeros(len(centers), dtype=bool)
    for start, length, along, normal in edges(FOOTPRINT):
        relative = centers - start
        station, depth = relative @ along, relative @ normal
        masked |= ((station >= -0.07) & (station <= length + 0.07)
                   & (depth >= -0.12) & (depth <= 0.90) & (heights.min(axis=1) <= 6.12))
    return masked


def _roof_eaves():
    normals = [np.asarray(normal) for _, _, _, normal in edges(FOOTPRINT)]
    projection = [STREET_EAVE] + [SIDE_EAVE] * (len(normals) - 1)
    sides = list(zip(normals, projection, strict=True))
    return [np.asarray(point) + np.linalg.solve((left, right), (left_depth, right_depth))
            for point, (left, left_depth), (right, right_depth)
            in zip(FOOTPRINT, sides[-1:] + sides[:-1], sides, strict=True)]


def _tile_slope(tile, timber, points):
    """Lay courses along a separate eave datum for each side of the hip roof."""
    start, end = points[:2]
    along = (end - start).normalized()
    up_slope = points[2] - start
    up_slope = (up_slope - along * up_slope.dot(along)).normalized()
    uv = [((point - start).dot(along) / 3.60, (point - start).dot(up_slope) / 3.60)
          for point in points]
    up = (0, 0, 1)
    down = Vector((0, 0, -0.105))
    tile.face(points, up, uv)
    timber.face([point + down for point in points], (0, 0, -1))
    edge_normal = -up_slope.copy()
    edge_normal.z = 0.0
    timber.face((start, end, end + down, start + down), edge_normal)


def _ridge_caps(bucket, start, end):
    axis = (end - start).normalized()
    up = Vector((0, 0, 1))
    across = up.cross(axis).normalized()
    profile = [across * x + up * h for x, h in ((-.112, -.028), (-.075, .032),
                                                (0, .061), (.075, .032), (.112, -.028))]
    length = (end - start).length
    count = math.ceil(length / .37)
    for index in range(count):
        a = start + axis * (length * index / count)
        b = start + axis * min(length, length * (index + 1) / count + .014)
        head = [a + offset * 0.93 for offset in profile]
        toe = [b + offset for offset in profile]
        for part in range(len(profile) - 1):
            bucket.face((head[part], toe[part], toe[part + 1], head[part + 1]), up)
        bucket.face(head, -axis)
        bucket.face(toe, axis)


def _hip_roof(front, width, mesh):
    points = [Vector((x, -z, EAVE_HEIGHT)) for x, z in _roof_eaves()]
    ridge = [Vector(front.p(station, RIDGE_HEIGHT, -3.64))
             for station in (2.20, 6.95, width - 2.26)]
    near, middle, far = ridge
    # The kink in the back wall gets its own slope returns inside the mapped lot.
    slopes = ((points[0], points[1], far, middle, near), (points[1], points[2], far),
              (points[2], points[3], middle, far), (points[3], points[4], near, middle),
              (points[4], points[0], near))
    for slope in slopes:
        _tile_slope(mesh["clay"], mesh["eave"], slope)
    for a, b in ((near, far), (points[0].lerp(near, .037), near),
                 (points[1].lerp(far, .037), far), (points[2].lerp(far, .037), far),
                 (points[3].lerp(middle, .037), middle), (points[4].lerp(near, .037), near)):
        _ridge_caps(mesh["cap"], a, b)
    return slopes


def _recess_trim(frame, mesh, left, right, bottom, head, *, door=False):
    timber, glass = mesh["aged_wood"], mesh["glass"]
    frame.quad(glass, left, right, bottom, head, -.15)
    for a, b in ((left, left + .055), (right - .055, right)):
        frame.box(timber, a, b, bottom, head, -.15, -.048)
    for a, b in ((bottom, bottom + .060), (head - .060, head)):
        frame.box(timber, left, right, a, b, -.15, -.048)
    if door:
        middle = (left + right) / 2
        frame.box(timber, left + .05, right - .05, bottom + .055, bottom + .87, -.15, -.083)
        frame.box(timber, middle - .02, middle + .02, bottom, head, -.14, -.067)


def _metal_lines(frame, bucket, path, thickness, depth, limits=None):
    half = thickness / 2
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        sx = -(y1 - y0) * half / length
        sy = (x1 - x0) * half / length
        strip = [(x0 + sx, y0 + sy), (x1 + sx, y1 + sy), (x1 - sx, y1 - sy), (x0 - sx, y0 - sy)]
        if limits:
            strip = clip_rect(strip, *limits)
        if len(strip) >= 3:
            bucket.face([frame.p(x, y, depth) for x, y in strip], frame.nb)


def _upper_screen(frame, wire, left, right, bottom, head):
    """Clip crossed wire strands to the mint-painted frame."""
    height = head - bottom
    spacing = .078
    count = math.ceil((right - left + height) / spacing)
    limits = (left, right, bottom, head)
    for index in range(count):
        x = left + (index + .5) * spacing
        _metal_lines(frame, wire, ((x - height, bottom), (x, head)), .005, .017, limits)
        _metal_lines(frame, wire, ((x, bottom), (x - height, head)), .005, .019, limits)


def _gallery_rail(frame, grille, left, right, bottom, head):
    """Repeat the light iron diamond and scroll work below the upper mesh."""
    for y in (bottom, head - .024):
        frame.box(grille, left, right, y, y + .024, -.025, .028, "FKLTB")
    count = max(4, round((right - left) / .30))
    step = (right - left) / count
    for index in range(count):
        center = left + (index + .5) * step
        reach = step * .31
        lower, upper = bottom + .16, head - .18
        center_y = (lower + upper) / 2
        _metal_lines(frame, grille, ((center, bottom + .024), (center, head - .024)), .014, .023)
        _metal_lines(frame, grille, ((center, lower), (center + reach, center_y), (center, upper),
                                     (center - reach, center_y), (center, lower)), .015, .028)
        for y, direction in ((lower, -1), (upper, 1)):
            for side in (-1, 1):
                _metal_lines(frame, grille, ((center, y), (center + reach * side, y + direction * .045),
                                             (center + reach * .7 * side, y + direction * .10)),
                             .013, .029)


def _security_guard(frame, grille, left, right, bottom, head):
    """Use overlapping, softly cornered rectangular loops in the street grille."""
    for x in (left, right - .033):
        frame.box(grille, x, x + .033, bottom, head, .009, .056, "FLRTB")
    for y in (bottom, head - .034):
        frame.box(grille, left, right, y, y + .034, .008, .059, "FLRTB")
    count = max(2, round((right - left) / .37))
    span = (right - left - .055) / count
    row = (head - bottom - .054) / 4
    for level in range(4):
        y = bottom + .027 + level * row
        _metal_lines(frame, grille, ((left + .025, y + row / 2), (right - .025, y + row / 2)), .014, .046)
        offset = .23 if level % 2 else .0
        for index in range(count):
            a = left + .027 + (index + .16 + offset) * span
            b = min(a + span * .64, right - .029)
            radius = .03
            lo, hi = y + .029, y + row - .029
            _metal_lines(frame, grille,
                         ((a + radius, lo), (b - radius, lo), (b, lo + radius), (b, hi - radius),
                          (b - radius, hi), (a + radius, hi), (a, hi - radius), (a, lo + radius),
                          (a + radius, lo)), .015, .054)


def _street_front(front, width, mesh):
    delta = np.asarray(ENTRANCE_XZ) - front.o
    station = float(delta @ front.t)
    half = ENTRANCE_WIDTH / 2
    entry = (station - half, station + half, .115, 2.34)
    lower_bays = ((.29, 3.09, PLINTH_HEIGHT, 1.99), (3.27, 6.44, PLINTH_HEIGHT, 1.99),
                  (6.63, entry[0] - .18, PLINTH_HEIGHT, 1.99),
                  (entry[1] + .15, width - .22, PLINTH_HEIGHT, 1.99))
    wall_with_openings(front, mesh["aggregate"], width, DECK_HEIGHT, (*lower_bays, entry))
    for left, right in ((.014, entry[0] - .026), (entry[1] + .026, width - .014)):
        front.box(mesh["yellow"], left, right, 0, PLINTH_HEIGHT, 0, .038, "FLRT")
        front.box(mesh["stone"], left, right, PLINTH_HEIGHT - .077, PLINTH_HEIGHT + .01, .021, .059, "FLRTB")
    for opening in lower_bays:
        _recess_trim(front, mesh, *opening)
        _security_guard(front, mesh["red_iron"], *opening)
    _recess_trim(front, mesh, *entry, door=True)
    front.box(mesh["stone"], entry[0] - .11, entry[1] + .11, 0, entry[2], -.145, .17, "FKLRTB")
    front.box(mesh["solid"], entry[0] - .11, entry[1] + .11, 0, entry[2], -.145, .17, "FKLRTB")
    # The full wall line remains solid behind the shallow non-walk-in bays.
    front.quad(mesh["solid"], 0, width, 0, DECK_HEIGHT, -.15)
    front.box(mesh["eave"], .045, width - .045, DECK_HEIGHT - .19, DECK_HEIGHT + .035, -.83, .078,
              "FKLRTB")

    back, side = .83, .11
    point = front.p(side, 0, -back)
    back_start = (point[0], -point[1])
    recess = Frame(back_start, front.t, front.n)
    bays = [0.19, 2.65, 5.21, 7.77, 10.32, width - .19]
    upper_windows = [(a + .24 - side, b - .24 - side, DECK_HEIGHT + .60, EAVE_HEIGHT - .29)
                     for a, b in zip(bays, bays[1:])]
    # Leave a real view into the covered gallery ahead of its recessed sash wall.
    wall_with_openings(recess, mesh["lime"], width - side, EAVE_HEIGHT,
                       ((0, width - side, 0, DECK_HEIGHT), *upper_windows))
    for index, window in enumerate(upper_windows):
        _recess_trim(recess, mesh, *window)
        if index in (0, 3):
            left, right, sill, head = window
            leaf = (right - left) * .32
            front_edge = (left + leaf) if index == 0 else right
            recess.box(mesh["sage"], front_edge - leaf, front_edge, sill + .04, head - .04, -.032, .004)
            for rail in (.24, .50, .76):
                y = sill + (head - sill) * rail
                recess.box(mesh["aged_wood"], front_edge - leaf, front_edge, y - .007, y + .007, .002, .009)
    recess.quad(mesh["solid"], 0, width - side, DECK_HEIGHT, EAVE_HEIGHT, -.12)
    front.box(mesh["solid"], .045, width - .045, DECK_HEIGHT - .19, DECK_HEIGHT, -.85, .028, "FKLRTB")
    rail_top = DECK_HEIGHT + .78
    for a, b in zip(bays, bays[1:]):
        _gallery_rail(front, mesh["cream_iron"], a + .063, b - .063, DECK_HEIGHT + .075, rail_top)
        front.box(mesh["sage"], a, b, rail_top, rail_top + .057, -.075, .047)
        _upper_screen(front, mesh["wire"], a + .063, b - .063, rail_top + .057, EAVE_HEIGHT - .195)
    front.box(mesh["solid"], .09, width - .09, DECK_HEIGHT, DECK_HEIGHT + .65, -.053, .034, "FKLRTB")
    front.box(mesh["eave"], .045, width - .045, EAVE_HEIGHT - .24, EAVE_HEIGHT - .091, -.115, .065, "FKLRTB")
    for x in bays:
        front.box(mesh["sage"], x - .065, x + .065, DECK_HEIGHT, EAVE_HEIGHT - .19, -.124, .011, "FKLRTB")
    tails = math.ceil(width / .43)
    for index in range(tails):
        station = width * (index + .5) / tails
        front.box(mesh["eave"], station - .027, station + .027, EAVE_HEIGHT - .174, EAVE_HEIGHT - .096,
                  -.25, STREET_EAVE - .045, "FKLRB")


def build(collection):
    """Build the mapped shell, shaded timber veranda, and weathered hipped covering."""
    from solid_architecture import roof_volume

    materials = {
        "lime": M("chapel_hip_weathered_lime", (.79, .77, .69), .91, **PLA),
        "aggregate": M("chapel_hip_weathered_aggregate", (.55, .52, .46), .92, **WEA),
        "yellow": M("chapel_hip_ochre_plinth", (.82, .51, .04), .88, **WEA),
        "stone": M("chapel_hip_threshold", (.50, .47, .39), .92, tex="concrete.jpg"),
        "clay": M("chapel_hip_clay_course", (.64, .57, .51), .89, tex="bandra_clay_tile.png",
                  normal="bandra_clay_tile_normal.png", normal_strength=.66),
        "cap": M("chapel_hip_clay_caps", (.385, .208, .136), .90),
        "eave": M("chapel_hip_timber_eave", (.35, .32, .25), .87, tex="timber.jpg"),
        "aged_wood": M("chapel_hip_dark_timber", (.54, .43, .34), .86, tex="timber.jpg"),
        "sage": M("chapel_hip_sage_posts", (.35, .62, .50), .86, **WEA),
        "glass": M("chapel_hip_recess_glass", (.26, .30, .28), .42),
        "cream_iron": M("chapel_hip_gallery_openwork", (.80, .77, .66), .74, metal=.14),
        "red_iron": M("chapel_hip_red_security_grilles", (.33, .15, .117), .75, metal=.23),
        "wire": M("chapel_hip_gallery_wire", (.43, .44, .38), .77, metal=.18),
    }
    materials["solid"] = materials["stone"]
    mesh = {key: Bucket(f"V1_ChapelHipVeranda_{key}", material, 2.2) for key, material in materials.items()}
    walls = [(Frame(start, along, normal), width) for start, width, along, normal in edges(FOOTPRINT)]
    front, width = walls[0]
    _street_front(front, width, mesh)
    for frame, length in walls[1:]:
        frame.quad(mesh["lime"], 0, length, 0, EAVE_HEIGHT, 0)
        frame.quad(mesh["solid"], 0, length, 0, EAVE_HEIGHT, 0)
        frame.box(mesh["eave"], 0, length, DECK_HEIGHT - .13, DECK_HEIGHT + .03, -.03, .053)
    slopes = _hip_roof(front, width, mesh)
    roof_solid = roof_volume(collection, "V1_ChapelHipVeranda_RoofSolid", slopes, .105, materials["clay"])
    tag_collision(roof_solid)

    made = []
    for key, bucket in mesh.items():
        obj = bucket.build(collection)
        if key == "solid":
            tag_collision(obj)
        else:
            obj["bandra_section"] = "architecture"
        obj["chapel_hip_veranda_site"] = WAY_ID
        made.append(obj)
    roof_solid["chapel_hip_veranda_site"] = WAY_ID
    made.append(roof_solid)
    return made
