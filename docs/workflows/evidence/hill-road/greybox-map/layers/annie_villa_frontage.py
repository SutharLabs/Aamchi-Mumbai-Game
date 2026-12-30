"""Annie Villa's arched entry and covered gallery on mapped Chapel Road."""

import math

import numpy as np

from L2_facades import Bucket, Frame, M, WEA
from anzar_villa_frontage import lettering
from aryan_villa_frontage import _place_modules, terrace_kit
from chapel_frontages import edges
from chapel_junction_lane_houses import ARCH_HOUSE, front_frame
from ranwar_timber_access import tag_collision


WAY_ID = 913464153
# The tiled arch in the Chapel Road survey is the frontage between the
# separate Madheshwari shop and the yellow house. Build the authored façade
# in that frame while retaining its original heights and opening sizes.
ORIGIN, TANGENT, OUTWARD = front_frame(ARCH_HOUSE)
FRONTAGE = ARCH_HOUSE.width
ARCH_CENTER = FRONTAGE / 2


def site_point(station, outward):
    return tuple(origin + station * along + outward * normal
                 for origin, along, normal in zip(ORIGIN, TANGENT, OUTWARD, strict=True))


FOOTPRINT = (site_point(0.0, 0.0), site_point(FRONTAGE, 0.0),
             site_point(FRONTAGE, -5.75), site_point(0.0, -5.85))
EAVE = 6.04
SPRING, RISE, HALF_ARCH = 1.86, 0.94, 0.93
STONE_TOP = 3.67
GALLERY_SILL = 4.79
PASSAGE_EDGE = -1.19
PASSAGE_STOP = -2.67
PAINTED_PLASTER = dict(tex="annie_villa_plaster_painted.png", normal="plaster_normal.png", normal_strength=.28)
PAINTED_STONE = dict(tex="annie_villa_stone_painted.png", normal="plaster_normal.png", normal_strength=.19)
PAINTED_WOOD = dict(tex="annie_villa_timber_painted.png")


def facade_mask(vertices_xz, heights):
    """Drop stock façade dressing mounted on Annie Villa's replaced wall planes."""
    centers = vertices_xz.mean(axis=1)
    matched = np.zeros(len(centers), dtype=bool)
    for start, span, along, normal in edges(FOOTPRINT):
        delta = centers - start
        station, offset = delta @ along, delta @ normal
        matched |= ((station >= -.12) & (station <= span + .12)
                    & (offset >= -.14) & (offset <= .54) & (heights.min(axis=1) < EAVE + .45))
    return matched


def stroke(frame, bucket, a, b, width, depth):
    da, dy = b[0] - a[0], b[1] - a[1]
    scale = width * .5 / math.hypot(da, dy)
    shift_x, shift_y = -dy * scale, da * scale
    p = frame.p
    bucket.face((p(a[0] + shift_x, a[1] + shift_y, depth),
                 p(b[0] + shift_x, b[1] + shift_y, depth),
                 p(b[0] - shift_x, b[1] - shift_y, depth),
                 p(a[0] - shift_x, a[1] - shift_y, depth)), frame.nb)


def arch_height(offset):
    return SPRING + RISE * math.sqrt(max(0, 1 - (offset / HALF_ARCH) ** 2))


def tiled_entry(frame, mesh, width, center):
    left, right = center - HALF_ARCH, center + HALF_ARCH
    for low, high in ((0, left), (right, width)):
        frame.quad(mesh["stone"], low, high, 0, STONE_TOP, 0)
    p = frame.p
    arc = [(center + HALF_ARCH * math.cos(i * math.pi / 16), SPRING + RISE * math.sin(i * math.pi / 16))
           for i in range(16, -1, -1)]
    for (a, a_top), (b, b_top) in zip(arc, arc[1:]):
        mesh["stone"].face((p(a, a_top, 0), p(b, b_top, 0), p(b, STONE_TOP, 0), p(a, STONE_TOP, 0)), frame.nb)
    # The stone return at the left has finer mosaic than the long courses around the gate.
    finish_order = ("ivory", "beige", "ivory", "sand", "beige", "ivory", "sand", "mosaic")
    for start, end, pitch, course in ((.045, left + .17, .108, .056),
                                      (left + .17, width - .045, .274, .086)):
        for row in range(math.ceil((STONE_TOP - .14) / course)):
            low = .14 + row * course
            high = min(STONE_TOP - .005, low + course - .003)
            opening = (HALF_ARCH if low <= SPRING else
                       HALF_ARCH * math.sqrt(max(0, 1 - ((low - SPRING) / RISE) ** 2)))
            bands = ((start, min(end, center - opening - .004)),
                     (max(start, center + opening + .004), end)) if opening else ((start, end),)
            for a0, a1 in bands:
                for column in range(math.floor((a0 - start) / pitch) - 1, math.ceil((a1 - start) / pitch)):
                    x = start + (column + (row % 3) / 3) * pitch
                    a, b = max(a0, x + .003), min(a1, x + pitch - .002)
                    if b - a > .012 and high - low > .010:
                        finish = finish_order[(row * 37 + column * 19 + row * column * 11) % len(finish_order)]
                        frame.quad(mesh[finish], a, b, low, high, .012)

    frame.box(mesh["reveal"], left - .12, left, 0, SPRING, -.76, .006)
    frame.box(mesh["reveal"], right, right + .12, 0, SPRING, -.76, .006)
    for a, b in zip(arc, arc[1:]):
        mesh["reveal"].face((p(*a, 0), p(*b, 0), p(*b, -.65), p(*a, -.65)), (0, 0, -1))
        stroke(frame, mesh["gate"], a, b, .041, -.20)

    # The grille's right leaf is visible while its left leaf rests inside the recessed hall.
    gate = mesh["gate"]
    panel_base, panel_top = .27, .81
    frame.box(gate, center + .015, right - .018, panel_base, panel_top, -.239, -.196, "FKLRTB")
    for x in (center + .018, right - .04):
        frame.box(gate, x, x + .024, panel_top, arch_height(x - center), -.242, -.190, "FKLRTB")
    for index in range(1, 11):
        x = center + (right - center) * index / 11
        frame.box(gate, x - .010, x + .010, panel_top, arch_height(x - center) - .012, -.235, -.194, "FKLRTB")
    frame.box(gate, center + .014, right - .018, SPRING - .033, SPRING + .008, -.238, -.19, "FKLRTB")

    leaf_root = np.asarray(frame.o) + np.asarray(frame.t) * left - np.asarray(frame.n) * .22
    angle = math.radians(65)
    leaf_along = np.asarray(frame.t) * math.cos(angle) - np.asarray(frame.n) * math.sin(angle)
    leaf_front = np.asarray(frame.n) * math.cos(angle) + np.asarray(frame.t) * math.sin(angle)
    leaf = Frame(leaf_root, leaf_along, leaf_front)
    leaf_width = .54
    leaf.box(gate, 0, leaf_width, panel_base, panel_top, -.018, .018, "FKLRTB")
    for index in range(8):
        x = index * leaf_width / 7
        leaf.box(gate, x - .011, x + .011, panel_top, SPRING - .030, -.016, .016, "FKLRTB")
    leaf.box(gate, 0, leaf_width, SPRING - .059, SPRING - .028, -.018, .018, "FKLRTB")
    # The visible stair begins behind the private gate and rises into the hall.
    frame.quad(mesh["reveal"], left, right, .26, SPRING + RISE, -1.83)
    frame.box(mesh["reveal"], left - .095, left - .008, .20, 2.80, -1.83, -.62, "FKLRTB")
    frame.box(mesh["reveal"], right + .005, right + .10, .20, 2.80, -1.83, -.62, "FKLRTB")
    for index in range(6):
        front = -.39 - index * .217
        height = .30 + index * .161
        frame.box(mesh["step"], left + .018, right - .023, .19, height, front - .226, front, "FLRB")
        frame.box(mesh["tread"], left + .018, right - .023, height - .018, height, front - .225, front + .011, "FLT")
        handrail = 1.05 + index * .161
        frame.box(gate, left + .045, left + .071, handrail, handrail + .025, front - .226, front, "FKLRTB")

    step_left, step_right = center - .96, center + .96
    for height, edge in ((.095, .27), (.19, .12)):
        frame.box(mesh["collision"], step_left, step_right, 0, height, -.28, edge)
        frame.box(mesh["step"], step_left, step_right, 0, height, -.28, edge, "FLRB")
        frame.box(mesh["tread"], step_left, step_right, height - .016, height, -.28, edge, "T")
    shelter_left, shelter_width = left + .35, right - left + .27
    shelter = terrace_kit().corrugated_panel(shelter_width, .28, ribs=15, fall=.052)
    _place_modules(frame, {"sheet": mesh["clay"]}, shelter, shelter_left, -.012, 3.14)
    for x in (shelter_left + .105, shelter_left + shelter_width - .105):
        frame.box(mesh["timber"], x, x + .045, 2.96, 3.09, -.015, .20, "FKLRTB")


def gallery_grille(frame, mesh, left, right, base, head):
    iron = mesh["gate"]
    kit = terrace_kit()
    frame_parts = [
        part for part in kit.flat_window_grille(right - left, head - base)
        if part.name != "Centre Tie" and not part.name.startswith("Straight Bar")
    ]
    _place_modules(frame, {"grille": iron}, frame_parts, left, .044, base)

    count = 17
    inner_left, inner_right = left + .035, right - .035
    pitch = (inner_right - inner_left) / count
    center_y = base + (head - base) * .51
    half_x, half_y = pitch * .34, .087
    for index in range(count):
        first = inner_left + index * pitch
        mid = first + pitch * .5
        rhombus = ((mid - half_x, center_y), (mid, center_y + half_y),
                   (mid + half_x, center_y), (mid, center_y - half_y))
        for a, b in zip(rhombus, rhombus[1:] + rhombus[:1]):
            stroke(frame, iron, a, b, .014, .060)
        stroke(frame, iron, (first, center_y), rhombus[0], .014, .060)
        stroke(frame, iron, rhombus[2], (first + pitch, center_y), .014, .060)
        for x in (first + pitch / 6, first + pitch * 5 / 6):
            frame.box(iron, x - .008, x + .008, base + .024, head - .024, .035, .053, "FKLRTB")
        for low, high in ((base + .024, center_y - half_y), (center_y + half_y, head - .024)):
            frame.box(iron, mid - .008, mid + .008, low, high, .035, .053, "FKLRTB")


def gallery(frame, mesh, width):
    kit = terrace_kit()
    left, right = .23, width - .23
    base, head = GALLERY_SILL, 5.89
    frame.quad(mesh["shade"], left, right, base, head, -1.24)
    for x in (left, width * .53, right - .06):
        frame.box(mesh["timber"], x, x + .06, base, head, -.61, -.52, "FKLRTB")
    gallery_grille(frame, mesh, left, right, base, head)
    frame.box(mesh["timber"], left, right, base - .062, base, 0, .065)

    # A plaster frieze carries the geometric terra-cotta marker seen above the entry.
    frame.box(mesh["rose"], 0, width, STONE_TOP, base, -.12, .038)
    center = width * .53
    frame.quad(mesh["cream"], .24, width - .24, STONE_TOP + .11, base - .16, .040)
    outline = ((center - 1.42, 4.17), (center, 4.52), (center + 1.42, 4.17), (center, 3.82))
    ring = tuple((center + .33 * math.cos(i * math.tau / 24), 4.17 + .28 * math.sin(i * math.tau / 24))
                 for i in range(24))
    for chain in (outline, ring):
        for a, b in zip(chain, chain[1:] + chain[:1]):
            stroke(frame, mesh["oxide"], a, b, .060, .045)
    frame.box(mesh["step"], 0, width, STONE_TOP - .032, STONE_TOP + .068, -.002, .10)

    roof_left, span = .14, width - .28
    rear, front, fall, bearing = -1.22, .30, .14, .030
    depth = front - rear
    finishes = {"sheet": mesh["cover"], "trim": mesh["fascia"], "frame": mesh["timber"]}
    underside = 6.17
    bearing_height = underside - fall * (bearing - rear) / depth
    _place_modules(frame, finishes, kit.beam(span, height=.053), roof_left, bearing, bearing_height - .122)
    frame.box(mesh["fascia"], roof_left, roof_left + span, underside - fall - .085, underside - fall - .015, .22, .252)
    for station in (-1.12, -.71, -.31, bearing, .21):
        roof_y = underside - fall * (station - rear) / depth
        _place_modules(frame, finishes, kit.purlin(span), roof_left, station, roof_y - .032)
    for index in range(12):
        fraction = (index + .5) / 12
        _place_modules(frame, finishes, kit.sloped_rafter(depth, fall), roof_left + span * fraction, rear, underside - .032)
    for index in range(4):
        parts = kit.corrugated_panel(span / 4, depth, fall=fall)
        _place_modules(frame, finishes, parts, roof_left + span * index / 4, rear, underside)
    _place_modules(frame, finishes, kit.drip_edge(span), roof_left, front, underside - fall)
    for x in (.025, width - .16):
        frame.box(mesh["rose"], x, x + .135, base, bearing_height - .122, -.08, bearing)


def photo_right_return(frame, mesh, length):
    return_width = min(length, 1.80)
    frame.quad(mesh["stone"], 0, return_width, .14, STONE_TOP, .007)
    pitch, course = .27, .086
    colors = ("ivory", "beige", "sand", "ivory", "mosaic", "beige", "ivory")
    for row in range(math.ceil((STONE_TOP - .15) / course)):
        low = .15 + row * course
        high = min(low + course - .003, STONE_TOP - .005)
        for column in range(-1, math.ceil(return_width / pitch)):
            x = (column + (row % 3) / 3) * pitch
            left, right = max(.005, x + .004), min(return_width - .005, x + pitch - .003)
            if right - left > .014 and high - low > .01:
                finish = colors[(row * 23 + column * 17 + row * column) % len(colors)]
                frame.quad(mesh[finish], left, right, low, high, .013)
    frame.box(mesh["step"], 0, return_width, STONE_TOP - .028, STONE_TOP + .063, 0, .087)

    left, right = .16, min(1.08, return_width - .08)
    sill, head = 4.23, 5.62
    frame.quad(mesh["shade"], left, right, sill, head, .021)
    for a, b in ((left - .035, left + .025), (right - .025, right + .035)):
        frame.box(mesh["cream"], a, b, sill - .045, head + .040, .014, .048)
    for y in (sill, head):
        frame.box(mesh["cream"], left, right, y - .034, y + .033, .014, .063)
    frame.box(mesh["fascia"], left, right, 4.91, 4.948, .026, .052)
    for fraction in (.25, .50, .75):
        x = left + (right - left) * fraction
        frame.box(mesh["gate"], x - .008, x + .008, sill, head, .043, .060)

    kit = terrace_kit()
    finishes = {"sheet": mesh["cover"], "trim": mesh["fascia"], "frame": mesh["timber"]}
    _place_modules(frame, finishes, kit.corrugated_panel(return_width, .39, ribs=13, fall=.055), 0, -.162, 6.105)
    _place_modules(frame, finishes, kit.drip_edge(return_width), 0, .228, 6.05)
    _place_modules(frame, finishes, kit.beam(return_width, height=.057), 0, .085, 5.968)


def exterior_passage(frame, mesh):
    collision = mesh["collision"]
    # Reserve the route between the closed shutter return and the villa side wall.
    for front, back, top in ((.060, -.53, .083), (-.53, -1.07, .182),
                              (-1.07, -1.61, .281), (-1.61, -2.17, .380),
                              (-2.17, PASSAGE_STOP - .08, .380)):
        frame.box(mesh["step"], PASSAGE_EDGE, -.11, 0, top, back, front, "FLRB")
        frame.box(mesh["passage"], PASSAGE_EDGE, -.11, top - .018, top, back, front, "T")
    # Follow the tread centres with a continuous walk surface, as on the nearby timber stairs.
    grade = ((.42, .008), (.06, .083), (-.24, .083), (-.80, .182),
             (-1.34, .281), (-1.88, .380), (PASSAGE_STOP - .08, .380))
    p = frame.p
    for (front, low), (back, high) in zip(grade, grade[1:]):
        collision.face((p(PASSAGE_EDGE, low, front), p(-.11, low, front),
                        p(-.11, high, back), p(PASSAGE_EDGE, high, back)), (0, 0, 1))
    for material in (mesh["rose"], collision):
        frame.box(material, PASSAGE_EDGE - .13, PASSAGE_EDGE, .035, 2.24, PASSAGE_STOP - .10, -.19, "FKLRTB")
    frame.box(mesh["timber"], PASSAGE_EDGE - .14, PASSAGE_EDGE + .003, 2.24, 2.29, PASSAGE_STOP - .10, -.19)
    for material in (mesh["shade"], collision):
        frame.box(material, PASSAGE_EDGE, -.095, .35, 2.65, PASSAGE_STOP - .10, PASSAGE_STOP, "FKLRTB")
    for index in range(8):
        x = PASSAGE_EDGE + .055 + index * .133
        frame.box(mesh["timber"], x, x + .023, .44, 2.50, PASSAGE_STOP, PASSAGE_STOP + .025)

    # The shallow cover closes the upper section while leaving headroom on every tread.
    for material in (mesh["timber"], collision):
        frame.box(material, PASSAGE_EDGE - .135, -.049, 2.52, 2.65, PASSAGE_STOP - .10, -1.53, "FKLRTB")
    frame.box(mesh["cover"], PASSAGE_EDGE - .145, -.04, 2.64, 2.67, PASSAGE_STOP - .11, -1.48)


def figure_piece(frame, bucket, center, radii, angle=0):
    """Rounded detail for the face, palms and feet of the painted corpus."""
    ca, sa = math.cos(angle), math.sin(angle)
    origin = np.array(frame.p(*center))

    def point(elevation, turn):
        a = radii[0] * math.cos(elevation) * math.cos(turn)
        h = radii[1] * math.sin(elevation)
        d = radii[2] * math.cos(elevation) * math.sin(turn)
        return np.array(frame.p(center[0] + ca * a - sa * h,
                                center[1] + sa * a + ca * h, center[2] + d))

    def face(vertices):
        outward = np.mean(vertices, axis=0) - origin
        bucket.face(vertices, outward / np.linalg.norm(outward))

    around = 12
    rings = [[point(level * math.pi / 6, i * math.tau / around) for i in range(around)]
             for level in range(-2, 3)]
    for lower, upper in zip(rings, rings[1:]):
        for i in range(around):
            j = (i + 1) % around
            face((lower[i], lower[j], upper[j], upper[i]))
    for ring, pole in ((rings[0], point(-math.pi / 2, 0)), (rings[-1], point(math.pi / 2, 0))):
        for i in range(around):
            face((pole, ring[i], ring[(i + 1) % around]))


def sculpted_sweep(frame, bucket, sections, torso=False):
    """Build a continuous cast form from anatomical cross-sections."""
    count = 24
    rings = []
    centers = []
    for index, (position, profile, depth) in enumerate(sections):
        leading = np.asarray(sections[min(index + 1, len(sections) - 1)][0])
        trailing = np.asarray(sections[max(index - 1, 0)][0])
        da, dy = (leading - trailing)[:2]
        scale = math.hypot(da, dy)
        normal_a, normal_y = -dy / scale, da / scale
        a, y, d = position
        centers.append(np.asarray(frame.p(*position)))
        ring = []
        for side in range(count):
            turn = side * math.tau / count
            across, toward_front = math.cos(turn), math.sin(turn)
            shift = across * profile
            relief = 0
            if torso and toward_front > 0:
                relief = .008 * math.exp(-((y - .958) / .021) ** 2 - ((abs(across) - .43) / .31) ** 2)
            local = a + normal_a * shift, y + normal_y * shift, d + toward_front * depth + relief
            ring.append(np.asarray(frame.p(*local)))
        rings.append(ring)
    for index, (lower, upper) in enumerate(zip(rings, rings[1:])):
        center = (centers[index] + centers[index + 1]) * .5
        for side in range(count):
            adjacent = (side + 1) % count
            face = lower[side], lower[adjacent], upper[adjacent], upper[side]
            radial = np.mean(face, axis=0) - center
            bucket.face(face, radial / np.linalg.norm(radial))
    for ring, direction in ((rings[0], centers[0] - centers[1]), (rings[-1], centers[-1] - centers[-2])):
        bucket.face(ring, direction / np.linalg.norm(direction))


def crucifix_head(frame, mesh, center):
    """A bowed head with sculpted features and paint bound to the face surface."""
    skin, hair = mesh["figure_skin"], mesh["figure_hair"]
    beard, lips = mesh["figure_shade"], mesh["figure_lips"]
    # Sections describe the jaw, cheekbones, temples, and crown in the head's own frame.
    profile = np.asarray((
        (-.032, .003, .006, .007), (-.026, .011, .010, .011),
        (-.019, .016, .014, .013), (-.011, .019, .017, .015),
        (-.003, .022, .019, .016), (.006, .023, .019, .017),
        (.015, .023, .019, .018), (.024, .022, .018, .016),
        (.031, .018, .015, .012), (.036, .010, .010, .008),
        (.039, .001, .002, .002),
    ))
    bow, tilt = math.radians(12), math.radians(-4)
    cb, sb = math.cos(bow), math.sin(bow)
    ct, st = math.cos(tilt), math.sin(tilt)

    def posed(a, y, d):
        return (center - .010 + a * ct - y * st,
                1.020 + (a * st + y * ct) * cb - d * sb,
                .207 + (a * st + y * ct) * sb + d * cb)

    def point(a, y, d):
        return np.asarray(frame.p(*posed(a, y, d)))

    def dimensions(y):
        return tuple(np.interp(y, profile[:, 0], profile[:, col]) for col in (1, 2, 3))

    def frontal_depth(a, y):
        width, _, front = dimensions(y)
        roundness = math.sqrt(max(0, 1 - (a / width) ** 2))
        side = abs(a)

        def relief(x, h, spread, rise):
            return math.exp(-((side - x) / spread) ** 2 - ((y - h) / rise) ** 2)

        features = (.0023 * relief(.010, .010, .008, .0048)
                    - .0031 * relief(.010, .0040, .0063, .0058)
                    + .0015 * relief(.010, .0033, .0049, .0020)
                    + .0007 * relief(.010, .0002, .0065, .0024)
                    + .0028 * relief(.014, -.0059, .006, .007)
                    - .0009 * relief(.014, -.015, .0048, .006)
                    + .0048 * relief(0, .0020, .0036, .013)
                    + .0051 * relief(0, -.0064, .0040, .0040)
                    + .0018 * relief(.0044, -.0085, .0022, .0028)
                    - .0009 * relief(.0033, -.0102, .0017, .0014)
                    - .0010 * relief(0, -.0125, .0011, .0020)
                    + .0011 * relief(.0025, -.0149, .0037, .0017)
                    - .0006 * relief(0, -.0166, .0068, .0009)
                    + .0015 * relief(0, -.0180, .0059, .0016)
                    + .0013 * relief(0, -.024, .008, .0039))
        return front * roundness + features * min(1, 2.1 * roundness)

    turns = np.linspace(0, math.tau, 64, endpoint=False)
    origin = point(0, 0, 0)

    def round_surface(bucket, rings):
        for lower, upper in zip(rings, rings[1:]):
            for i in range(len(turns)):
                j = (i + 1) % len(turns)
                vertices = (lower[i], lower[j], upper[j], upper[i])
                bucket.face(vertices, np.mean(vertices, axis=0) - origin)

    head = []
    for y in np.linspace(profile[0, 0], profile[-1, 0], 72):
        width, back, _ = dimensions(y)
        ring = []
        for turn in turns:
            a, depth_axis = width * math.cos(turn), math.sin(turn)
            depth = frontal_depth(a, y) if depth_axis > 1e-6 else back * depth_axis
            ring.append(point(a, y, depth))
        head.append(ring)
    round_surface(skin, head)
    skin.face(head[0], (0, 0, -1))
    skin.face(head[-1], (0, 0, 1))

    # Offset the crown directly from the scalp so the part stays outside the forehead.
    cap = []
    crown_height = .0413
    for section in np.linspace(0, .992, 36):
        ring = []
        for turn in turns:
            across, forward = math.cos(turn), math.sin(turn)
            front_weight = max(0.0, forward)
            part = math.exp(-((across + .068 + .12 * section) / .12) ** 2) * front_weight
            edge = -.024 + .048 * front_weight ** 2 + .0020 * part
            height = edge + (crown_height - edge) * section
            scalp_y = min(.0388, height - .0010 * section)
            width, back, _ = dimensions(scalp_y)
            scalp_x = width * across
            scalp_depth = (frontal_depth(scalp_x, scalp_y) if forward > 1e-6
                           else back * forward)
            wave = .00052 * math.sin(15 * turn + 3.4 * section + math.sin(3 * turn))
            trough = .00105 * part
            thickness = max(.0008, .0027 + wave - trough)
            thickness *= math.sqrt(max(.058, 1 - section**6))
            crown_base = .021
            crown_transition = max(0, min(1, (height - .013) / .010))
            crown_transition *= crown_transition * (3 - 2 * crown_transition)
            crown_fraction = max(0, (height - crown_base) / (crown_height - crown_base))
            crown_radius = math.sqrt(max(0, 1 - crown_fraction ** 2))
            scalp_x += across * thickness
            scalp_depth += forward * thickness
            crown_x = across * (.0249 + .56 * wave) * crown_radius
            crown_depth = forward * (.0205 + .56 * wave - .58 * trough) * crown_radius
            ring.append(point(scalp_x + crown_transition * (crown_x - scalp_x), height,
                              scalp_depth + crown_transition * (crown_depth - scalp_depth)))
        cap.append(ring)
    round_surface(hair, cap)
    tip = point(0, crown_height, 0)
    for index, edge in enumerate(cap[-1]):
        hair.face((edge, cap[-1][(index + 1) % len(turns)], tip), (0, 0, 1))
    for side in (-1, 1):
        for lock in (
            ((.014, .027, -.006, .006, .006), (.021, .014, -.009, .007, .007),
             (.023, -.004, -.009, .007, .008), (.025, -.018, -.008, .006, .007),
             (.029, -.028, -.006, .006, .005), (.029, -.037, -.003, .004, .004),
             (.025, -.044, -.001, .001, .001)),
            ((.017, .017, -.002, .004, .005), (.020, .003, -.003, .005, .005),
             (.022, -.012, -.001, .005, .006), (.026, -.024, .001, .004, .005),
             (.024, -.034, .002, .003, .003), (.021, -.039, .004, .001, .001)),
        ):
            sculpted_sweep(frame, hair, [(posed(side * a, y + side * (.027 - y) * .045, d),
                                         radius, depth)
                                        for a, y, d, radius, depth in fabric_profiles(lock)])

    def paint_point(a, y, lift):
        return point(a, y, frontal_depth(a, y) + lift)

    def painted_line(bucket, path, width, lift=.00065):
        controls = np.asarray(path)
        smooth = [controls[0]]
        for i, (start, end) in enumerate(zip(controls, controls[1:])):
            incoming = .5 * (end - controls[max(i - 1, 0)])
            outgoing = .5 * (controls[min(i + 2, len(controls) - 1)] - start)
            for t in (.25, .5, .75, 1):
                smooth.append(start * (2 * t**3 - 3 * t**2 + 1) + incoming * (t**3 - 2 * t**2 + t)
                              + end * (3 * t**2 - 2 * t**3) + outgoing * (t**3 - t**2))
        taper = width * (.22 + .78 * np.sin(np.linspace(0, math.pi, len(smooth))))
        for i, ((a, h), (b, k)) in enumerate(zip(smooth, smooth[1:])):
            w, v = taper[i], taper[i + 1]
            bucket.face((paint_point(a, h - w, lift), paint_point(b, k - v, lift),
                         paint_point(b, k + v, lift), paint_point(a, h + w, lift)), frame.nb)

    # Follow the carved jaw with a soft chin contour and low, irregular curls.
    def beard_point(x, weight):
        edge = (abs(x) / .017) ** 1.7
        ripple = .00035 * math.cos(x * 1060 + .8) + .00028 * math.sin(x * 480)
        low = -.0298 + .0157 * edge + ripple
        high = -.0204 + .0087 * edge + .55 * ripple
        taper = (.89 + .11 * math.cos(x * 194)) * math.sin(weight * math.pi)
        curl = .00033 * math.sin(1150 * x + 3 * weight + math.sin(x * 162))
        return paint_point(x, low + (high - low) * weight, .00034 + (.0014 + curl) * taper)

    fringe = np.linspace(-.017, .017, 53)
    for a, b in zip(fringe, fringe[1:]):
        for i in range(8):
            low, high = i / 8, (i + 1) / 8
            beard.face((beard_point(a, low), beard_point(b, low), beard_point(b, high),
                        beard_point(a, high)), frame.nb)
    painted_line(lips, ((-.0067, -.0168), (-.0035, -.0160), (0, -.0162),
                        (.0034, -.0161), (.0068, -.0170)), .00066, .00032)
    painted_line(beard, ((-.0058, -.0168), (-.0027, -.01647), (0, -.01661),
                         (.0026, -.01652), (.0058, -.01686)), .00017, .00059)
    for side in (-1, 1):
        painted_line(beard, ((side * .0050, .0025), (side * .0080, .0016),
                             (side * .0118, .0015), (side * .0158, .0027)), .00039, .00024)
        painted_line(hair, ((side * .0054, .0093), (side * .0089, .0113),
                            (side * .0134, .0107), (side * .0178, .0085)), .00037, .00026)
        painted_line(beard, ((side * .0024, -.01015), (side * .0033, -.0101),
                             (side * .0044, -.0099)), .00027, .00025)
        painted_line(beard, ((side * .0010, -.0143), (side * .0037, -.0137),
                             (side * .0073, -.0150), (side * .0115, -.0187)), .00084, .00047)


def fabric_profiles(controls):
    """Sample smooth fabric contours through the authored support points."""
    controls = np.asarray(controls)
    profiles = [controls[0]]
    for index, (start, end) in enumerate(zip(controls, controls[1:])):
        before, after = controls[max(0, index - 1)], controls[min(len(controls) - 1, index + 2)]
        tangent_start, tangent_end = (end - before) * .5, (after - start) * .5
        for t in (.25, .50, .75, 1.0):
            t2, t3 = t * t, t * t * t
            profiles.append((2 * t3 - 3 * t2 + 1) * start + (t3 - 2 * t2 + t) * tangent_start
                            + (-2 * t3 + 3 * t2) * end + (t3 - t2) * tangent_end)
    return np.asarray(profiles)


def wrapped_skirt(frame, cloth, center):
    """Wrap the crossed legs with a skirt that narrows into the lower fall."""
    profiles = fabric_profiles((
        (.654, .012, .201, .027, .027, .036, .003),
        (.681, .010, .203, .032, .031, .037, .004),
        (.726, .008, .206, .042, .034, .041, .004),
        (.776, .000, .205, .049, .035, .041, .0045),
        (.830, .001, .200, .050, .036, .037, .004),
        (.882, .002, .195, .044, .034, .032, .0025),
        (.896, .000, .194, .039, .031, .031, .0018),
    ))

    def relief(across, height):
        drift = (.893 - height) * .55
        return (.95 * math.exp(-((across + .46 + drift) / .17) ** 2)
                - .42 * math.exp(-((across + .15 + drift) / .14) ** 2)
                + .70 * math.exp(-((across - .25 + drift) / .22) ** 2)
                - .57 * math.exp(-((across - .59 + drift) / .19) ** 2))

    def front_surface(station, height):
        a, depth, width, front, _, weight = (
            np.interp(height, profiles[:, 0], dimensions) for dimensions in profiles[:, 1:].T)
        across = max(-1., min(1., (station - center - a) / width))
        forward = math.sqrt(1 - across * across)
        return depth + forward * (front + weight * relief(across, height))

    sections = 32
    rings, centers = [], []
    for height, a, depth, width, front, back, weight in profiles:
        centers.append(np.asarray(frame.p(center + a, height, depth)))
        ring = []
        for index in range(sections):
            turn = index * math.tau / sections
            across, forward = math.sin(turn), math.cos(turn)
            wall = front + weight * relief(across, height) if forward > 0 else back
            ring.append(np.asarray(frame.p(center + a + width * across, height, depth + wall * forward)))
        rings.append(ring)
    for row, (lower, upper) in enumerate(zip(rings, rings[1:])):
        core = (centers[row] + centers[row + 1]) * .5
        for i in range(sections):
            j = (i + 1) % sections
            face = lower[i], lower[j], upper[j], upper[i]
            outward = np.mean(face, axis=0) - core
            cloth.face(face, outward / np.linalg.norm(outward))
    cloth.face(rings[0], (0, 0, -1))
    cloth.face(rings[-1], (0, 0, 1))
    return front_surface


def draped_sheet(frame, cloth, hem, contours, folds, fold_height, bordered=False, support=None):
    """Follow stitched cloth edges with a thin shell and softly varying folds."""
    divisions = 22
    profiles = fabric_profiles([(*a, *b, amplitude) for a, b, amplitude in contours])
    grid = []
    for row, profile in enumerate(profiles):
        left, right, amplitude = profile[:3], profile[3:6], profile[6]
        descent = row / (len(profiles) - 1)
        samples = []
        for index in range(divisions + 1):
            portion = index / divisions
            a, y, d = (a + portion * (b - a) for a, b in zip(left, right))
            phase = portion * math.tau * folds + .7 * math.sin(portion * math.pi + descent * 1.5)
            pleat = (.70 * math.sin(phase) + .30 * math.sin(phase * .57 + descent)) * math.sin(portion * math.pi)
            y += fold_height * amplitude * pleat
            if support is not None:
                d = support(a, y) + d
            samples.append((a, y, d + amplitude * pleat))
        grid.append(samples)

    thickness = .0016
    p = frame.p
    back_normal = tuple(-value for value in frame.nb)
    for row, (previous, current) in enumerate(zip(grid, grid[1:])):
        for index in range(divisions):
            rectangle = previous[index], previous[index + 1], current[index + 1], current[index]
            face = tuple(p(*vertex) for vertex in rectangle)
            underside = tuple(p(a, y, d - thickness) for a, y, d in rectangle)
            cloth.face(face, frame.nb)
            cloth.face(underside, back_normal)
            if bordered and row == len(grid) - 2:
                first, second, third, fourth = rectangle
                line = tuple(a + (b - a) * .70 for a, b in zip(first, fourth))
                end = tuple(a + (b - a) * .70 for a, b in zip(second, third))
                hem.face(tuple(p(a, y, d + .0007) for a, y, d in (line, end, third, fourth)), frame.nb)

    border = (grid[0] + [row[-1] for row in grid[1:]]
              + grid[-1][-2::-1] + [row[0] for row in grid[-2:0:-1]])
    for a, b in zip(border, border[1:] + border[:1]):
        opposite_a, opposite_b = (*a[:2], a[2] - thickness), (*b[:2], b[2] - thickness)
        rim = tuple(np.asarray(p(*point)) for point in (a, b, opposite_b, opposite_a))
        outward = np.cross(rim[1] - rim[0], rim[-1] - rim[0])
        area = np.linalg.norm(outward)
        if area > 1e-11:
            cloth.face(rim, outward / area)


def crucifix_hand(frame, skin, center, side):
    """Seat the back of the palm against the beam and curve each finger away from it."""
    # The radial edge is raised on each hand, following the supinated arm pose.
    along_a, along_y = side * .73, math.sqrt(1 - .73 ** 2)
    across_a, across_y = -side * along_y, .73

    def carve(sections):
        sculpted_sweep(frame, skin, [
            ((center + side * .177 + along_a * reach + across_a * spread,
              1.039 + along_y * reach + across_y * spread, depth), width, thickness)
            for reach, spread, depth, width, thickness in sections
        ])

    carve((
        (-.003, 0., .176, .0063, .0057),
        (.001, 0., .172, .0064, .0060),
        (.006, 0., .1682, .0092, .0072),
        (.012, -.0005, .1688, .0100, .0073),
        (.016, -.0008, .1700, .0086, .0056),
        (.018, -.0009, .1707, .0070, .0045),
    ))
    # The knuckles start inside the palm. Each tip has its own reach and bend.
    for offset, start, reach, fan, radius in (
        (.0062, .0148, .0106, .0023, .0026),
        (.0019, .0158, .0137, .0008, .0027),
        (-.0024, .0157, .0118, -.0007, .00245),
        (-.0065, .0136, .0087, -.0024, .00205),
    ):
        carve((
            (start - .0013, offset, .1704, radius, radius * .95),
            (start + reach * .36, offset + fan * .40, .1702, radius * .94, radius * .91),
            (start + reach * .67, offset + fan * .78, .1724, radius * .76, radius * .76),
            (start + reach * .91, offset + fan, .1754, radius * .63, radius * .66),
            (start + reach, offset + fan, .1769, radius * .36, radius * .44),
        ))
    carve((
        (.0050, .0050, .1705, .0035, .0035),
        (.0093, .0090, .1711, .0031, .0030),
        (.0127, .0119, .1734, .0026, .0026),
        (.0161, .0132, .1760, .0020, .0020),
        (.0170, .0133, .1770, .0012, .00125),
    ))


def painted_corpus(frame, mesh, center):
    skin, cloth = mesh["figure_skin"], mesh["figure_cloth"]

    def at(a, y, d):
        return center + a, y, d

    def sweep(material, sections, torso=False):
        sculpted_sweep(frame, material, [(at(a, y, d), breadth, thick)
                                        for a, y, d, breadth, thick in sections], torso)

    def piece(material, a, y, d, breadth, height, thick, angle=0):
        figure_piece(frame, material, at(a, y, d), (breadth, height, thick), angle)

    def fabric(sections, folds, amplitude, bordered=False, support=None):
        draped_sheet(frame, cloth, mesh["figure_hem"],
                     [(at(*left), at(*right), weight) for left, right, weight in sections],
                     folds, amplitude, bordered, support)

    sweep(skin, ((-.003, .871, .190, .031, .019), (-.003, .894, .200, .034, .024),
                 (-.005, .925, .205, .036, .024), (-.006, .950, .209, .051, .025),
                 (-.008, .968, .200, .058, .021), (-.009, .975, .192, .049, .018),
                 (-.010, .982, .187, .034, .015), (-.010, .991, .187, .013, .012),
                 (-.010, 1.007, .190, .012, .012)), torso=True)
    for side in (-1, 1):
        sweep(skin, ((side * .034, .965, .198, .018, .016),
                     (side * .049, .971, .198, .018, .017),
                     (side * .069, .979, .199, .017, .015),
                     (side * .095, .987, .201, .014, .013),
                     (side * .115, .997, .200, .011, .010),
                     (side * .137, 1.007, .194, .012, .010),
                     (side * .161, 1.022, .191, .009, .007),
                     (side * .170, 1.031, .182, .0074, .0066),
                     (side * .177, 1.039, .173, .0062, .0058)))
        crucifix_hand(frame, skin, center, side)

    crucifix_head(frame, mesh, center)

    # The front foot crosses the other below the pleated white wrap.
    sweep(skin, ((-.020, .775, .182, .021, .014), (-.018, .715, .196, .018, .014),
                 (-.011, .657, .197, .012, .011), (.002, .627, .206, .010, .010)))
    sweep(skin, ((.024, .776, .184, .022, .016), (.022, .717, .211, .020, .015),
                 (.014, .660, .210, .010, .010), (.009, .617, .220, .009, .010)))
    piece(skin, .004, .629, .216, .013, .015, .009, .07)
    piece(skin, .010, .610, .225, .012, .016, .010, .14)
    for index in range(4):
        piece(skin, .005 + index * .004, .598 + index * .0015, .229, .0028, .004, .003)

    skirt_surface = wrapped_skirt(frame, cloth, center)
    # The outer panel falls from a right hip gather across the lower wrap.
    fabric((((-.038, .892, .004), (.039, .875, .004), .0023),
            ((-.043, .869, .004), (.051, .856, .006), .0043),
            ((-.046, .835, .004), (.054, .833, .004), .0046),
            ((-.044, .787, .004), (.053, .794, .005), .0040),
            ((-.039, .749, .005), (.042, .766, .006), .0038),
            ((-.033, .715, .005), (.034, .753, .006), .0036),
            ((-.031, .697, .006), (.029, .749, .006), .0027)),
           2.5, .26, bordered=True, support=skirt_surface)
    fabric((((-.038, .900, .004), (.041, .882, .006), .0022),
            ((-.042, .891, .008), (.048, .871, .010), .0030),
            ((-.043, .879, .010), (.053, .857, .012), .0038),
            ((-.044, .868, .006), (.051, .847, .008), .0026)),
           1.7, .55, support=skirt_surface)

    # The two loose shoulder drapes remain separate from the torso over the open loops.
    fabric((((-.066, .975, .182), (-.052, .971, .185), .0016),
            ((-.081, .962, .184), (-.067, .951, .186), .0028),
            ((-.100, .936, .184), (-.082, .927, .186), .0036),
            ((-.107, .906, .183), (-.085, .902, .184), .0036),
            ((-.100, .878, .185), (-.077, .882, .190), .0037),
            ((-.079, .854, .194), (-.064, .871, .200), .0038),
            ((-.039, .854, .202), (-.033, .874, .209), .0021)),
           1.35, .42)
    fabric((((.044, .973, .182), (.063, .977, .181), .0019),
            ((.055, .957, .184), (.078, .952, .184), .0032),
            ((.062, .928, .181), (.094, .917, .184), .0045),
            ((.062, .895, .181), (.106, .879, .184), .0058),
            ((.070, .865, .183), (.119, .855, .181), .0062),
            ((.080, .842, .187), (.131, .846, .180), .0063),
            ((.089, .812, .183), (.127, .829, .183), .0050)),
           2.6, .76)


def shrine_tiles(frame, mesh, left, right):
    """Lay the offset masonry pattern around the white crucifix."""
    colors = ("shrine_tan", "shrine_ivory", "shrine_ochre", "shrine_ivory",
              "shrine_burgundy", "shrine_tan", "shrine_ivory", "shrine_burgundy", "shrine_ochre")
    rows = 18
    columns = 12
    course, bay = .057, (right - left) / columns
    filled = np.zeros((rows, columns), dtype=bool)

    def tile(row, column, height, width, material):
        x, y = left + column * bay, .275 + row * course
        frame.quad(mesh[material], x + .0011, x + width * bay - .0011, y,
                   y + height * course - .0022, .104)
        filled[row:row + height, column:column + width] = True

    frame.box(mesh["shrine_tan"], left, right, .270, 1.312, .020, .100, "FKLRTB")
    for row, column, height, width, material in (
        (2, 2, 3, 2, "shrine_ochre"), (4, 7, 3, 2, "shrine_tan"),
        (7, 3, 2, 2, "shrine_tan"), (10, 1, 3, 2, "shrine_ochre"),
        (12, 5, 3, 2, "shrine_tan"), (13, 10, 3, 2, "shrine_ochre"),
    ):
        tile(row, column, height, width, material)
    for row in range(rows):
        column = 0
        while column < columns:
            if filled[row, column]:
                column += 1
                continue
            next_column = column + 1
            preferred = 1 + (row * 5 + column * 19 + row * column) % 3
            while next_column < min(columns, column + preferred) and not filled[row, next_column]:
                next_column += 1
            material = colors[(row * 17 + column * 31 + row * column) % len(colors)]
            tile(row, column, 1, next_column - column, material)
            column = next_column


def shrine_inscription(frame, gold, center):
    """These small raised letters keep the photographed serif and spacing."""
    stems = {
        "I": (((0, 0), (0, 1)), ((-.24, 0), (.24, 0)), ((-.24, 1), (.24, 1))),
        "N": (((-.33, 0), (-.33, 1)), ((.33, 0), (.33, 1)),
              ((-.33, 1), (.33, 0)), ((-.49, 0), (-.17, 0)), ((.17, 1), (.49, 1))),
        "R": (((-.31, 0), (-.31, 1)), ((-.47, 0), (-.14, 0)),
              ((-.34, 1), (.07, 1), (.27, .91), (.31, .72), (.23, .59), (.05, .54),
               (-.31, .54)), ((.02, .54), (.36, .015), (.47, .015))),
    }
    for letter, station in zip("INRI", (-.137, -.046, .046, .137)):
        for segment in stems[letter]:
            for a, b in zip(segment, segment[1:]):
                first = center + station + a[0] * .044, 1.254 + a[1] * .043
                second = center + station + b[0] * .044, 1.254 + b[1] * .043
                stroke(frame, gold, first, second, .0031, .1875)


def wayside_shrine(frame, mesh, center):
    left, right = center - .27, center + .27
    frame.box(mesh["collision"], left - .055, right + .055, 0, 1.43, .014, .304, "FKLRTB")
    frame.box(mesh["shrine_plinth"], left - .055, right + .055, 0, .125, .014, .307, "FKLRTB")
    frame.box(mesh["shrine_plinth_lip"], left - .047, right + .047, .107, .128, .014, .312, "FKLRTB")
    frame.box(mesh["shrine_plinth"], left - .026, right + .026, .125, .262, .014, .265, "FKLRTB")
    frame.box(mesh["shrine_plinth_lip"], left - .032, right + .032, .250, .276, .014, .272, "FKLRTB")

    shrine_tiles(frame, mesh, left, right)
    for a, b in ((left - .016, left + .012), (right - .012, right + .016)):
        frame.box(mesh["shrine_ochre"], a, b, .276, 1.337, .025, .121, "FKLRTB")
    frame.prism(mesh["shrine_gable"], [(left, 1.312), (right, 1.312), (center, 1.464)], .034, .244)
    for row in range(8):
        y = 1.326 + row * .0165
        for index in range(20):
            a = left + .021 + index * .0255 + (row % 2) * .01275
            nearest_eave = abs(a - center) + .0125
            top = 1.309 + .152 * (1 - nearest_eave / (right - center))
            if y + .0081 >= top:
                continue
            bottom = frame.p(a, y - .0080, .246)
            left_point = frame.p(a - .0120, y, .246)
            ridge = frame.p(a, y + .0079, .248)
            right_point = frame.p(a + .0120, y, .246)
            dark, light = mesh["shrine_gable_dark"], mesh["shrine_gable_woven"]
            if (index + row) % 3 == 0:
                dark, light = light, dark
            dark.face((left_point, bottom, ridge), frame.nb)
            light.face((bottom, right_point, ridge), frame.nb)
    for edge, inner in ((left - .037, left - .034), (right + .037, right + .034)):
        frame.prism(mesh["shrine_roof"], [(edge, 1.326), (center, 1.502),
                                         (center, 1.467), (inner, 1.296)], .012, .310)
        stroke(frame, mesh["shrine_roof_lip"], (edge, 1.322), (center, 1.498), .013, .314)
        stroke(frame, mesh["shrine_roof_shadow"], (inner, 1.306), (center, 1.481), .010, .3145)

    cross = mesh["shrine_cross"]
    frame.box(cross, center - .036, center + .036, .272, 1.251, .107, .161, "FKLRTB")
    for a, b in ((left + .018, center - .036), (center + .036, right - .018)):
        frame.box(cross, a, b, 1.009, 1.085, .107, .161, "FKLRTB")
    frame.prism(mesh["shrine_ivory"], [(center - .182, 1.245), (center + .182, 1.245),
                                      (center + .188, 1.308), (center - .186, 1.308)], .145, .186)
    shrine_inscription(frame, mesh["shrine_gold"], center)
    painted_corpus(frame, mesh, center)


def build(collection):
    finishes = {
        "rose": M("annie_villa_rose_plaster", (.82, .48, .34), .88, **PAINTED_PLASTER),
        "cream": M("annie_villa_frieze_cream", (.89, .79, .64), .87, **PAINTED_PLASTER),
        "stone": M("annie_villa_stone_backing", (.61, .51, .41), .90, **PAINTED_STONE),
        "ivory": M("annie_villa_ivory_course", (.80, .71, .57), .86, **PAINTED_STONE),
        "beige": M("annie_villa_cream_stone", (.70, .57, .44), .86, **PAINTED_STONE),
        "sand": M("annie_villa_sand_stone", (.60, .46, .35), .88, **PAINTED_STONE),
        "mosaic": M("annie_villa_terracotta_mosaic", (.56, .34, .22), .88, **PAINTED_STONE),
        "clay": M("annie_villa_oxide_trim", (.48, .23, .17), .88, **WEA),
        "oxide": M("annie_villa_frieze_motif", (.72, .42, .28), .88, **PAINTED_PLASTER),
        "reveal": M("annie_villa_warm_arch_reveal", (.69, .49, .22), .92, **PAINTED_PLASTER),
        "shade": M("annie_villa_porches", (.117, .072, .042), .9),
        "gate": M("annie_villa_ironwork", (.115, .092, .062), .74, metal=.25),
        "step": M("annie_villa_threshold_risers", (.75, .64, .41), .92, **PAINTED_STONE),
        "tread": M("annie_villa_threshold_treads", (.36, .47, .36), .90, **PAINTED_STONE),
        "passage": M("annie_villa_passage_stone", (.51, .47, .40), .92, **PAINTED_STONE),
        "timber": M("annie_villa_eave_timber", (.46, .30, .19), .91, **PAINTED_WOOD),
        "fascia": M("annie_villa_eave_fascia", (.69, .52, .35), .89, **PAINTED_WOOD),
        "cover": M("annie_villa_corrugated_cover", (.42, .26, .18), .88, **WEA),
        "shrine_burgundy": M("annie_villa_shrine_burgundy_tiles", (.53, .185, .13), .47, **PAINTED_STONE),
        "shrine_tan": M("annie_villa_shrine_tan_tiles", (.68, .50, .37), .51, **PAINTED_STONE),
        "shrine_ivory": M("annie_villa_shrine_ivory_tiles", (.92, .81, .60), .52, **PAINTED_STONE),
        "shrine_ochre": M("annie_villa_shrine_ochre_tiles", (.76, .59, .37), .51, **PAINTED_STONE),
        "shrine_gable": M("annie_villa_shrine_amber_infill", (.56, .37, .16), .77, **PAINTED_WOOD),
        "shrine_gable_dark": M("annie_villa_shrine_infill_detail", (.40, .25, .11), .85, **PAINTED_WOOD),
        "shrine_gable_woven": M("annie_villa_shrine_woven_infill_highlight", (.69, .47, .22), .83, **PAINTED_WOOD),
        "shrine_plinth": M("annie_villa_shrine_green_plinth", (.077, .13, .113), .67, **PAINTED_STONE),
        "shrine_plinth_lip": M("annie_villa_shrine_green_edge", (.17, .25, .21), .62, **PAINTED_STONE),
        "shrine_roof": M("annie_villa_shrine_weathered_slate", (.153, .197, .221), .81, **PAINTED_STONE),
        "shrine_roof_shadow": M("annie_villa_shrine_dark_fascia", (.067, .092, .102), .84, **PAINTED_WOOD),
        "shrine_roof_lip": M("annie_villa_shrine_weathered_fascia", (.36, .40, .39), .84, **PAINTED_WOOD),
        "shrine_cross": M("annie_villa_shrine_ivory_cross", (.95, .85, .71), .80, **PAINTED_WOOD),
        "shrine_gold": M("annie_villa_shrine_gold_lettering", (.61, .39, .15), .57, metal=.13),
        "figure_skin": M("annie_villa_shrine_painted_skin", (.93, .69, .50), .75),
        "figure_hair": M("annie_villa_shrine_painted_dark_hair", (.110, .065, .044), .90),
        "figure_shade": M("annie_villa_shrine_painted_beard", (.253, .126, .085), .89),
        "figure_lips": M("annie_villa_shrine_lip_paint", (.47, .168, .133), .81),
        "figure_cloth": M("annie_villa_shrine_painted_cloth", (.99, .965, .90), .91),
        "figure_hem": M("annie_villa_shrine_gold_hem", (.72, .58, .38), .83),
    }
    finishes["collision"] = finishes["stone"]
    mesh = {key: Bucket(f"V1_AnnieVilla_{key}", value, 2.6) for key, value in finishes.items()}
    frames = [(Frame(start, along, normal), span) for start, span, along, normal in edges(FOOTPRINT)]
    front, width = frames[0]
    tiled_entry(front, mesh, width, ARCH_CENTER)
    gallery(front, mesh, width)
    shrine = Frame(site_point(0.0, -.03), TANGENT, OUTWARD)
    wayside_shrine(shrine, mesh, ARCH_CENTER + 1.28)
    exterior_passage(front, mesh)
    plaque = ARCH_CENTER - .26
    front.box(mesh["step"], plaque - .24, plaque + .24, 3.37, 3.59, .008, .038)
    front.box(mesh["cream"], plaque - .214, plaque + .214, 3.39, 3.571, .035, .043)
    for index, (frame, span) in enumerate(frames):
        if index:
            frame.quad(mesh["rose"], 0, span, 0, EAVE, 0)
        frame.quad(mesh["collision"], 0, span, 0, EAVE, -.22 if index == 0 else 0)
        if index == 1:
            photo_right_return(frame, mesh, span)
    for bucket in (mesh["stone"], mesh["collision"]):
        bucket.face([(x, -z, EAVE) for x, z in FOOTPRINT], (0, 0, 1))

    result = []
    for name, bucket in mesh.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        if name == "collision":
            tag_collision(obj)
        else:
            obj["bandra_section"] = "architecture"
            if name.startswith("figure_"):
                import bmesh

                editable = bmesh.new()
                editable.from_mesh(obj.data)
                bmesh.ops.remove_doubles(editable, verts=list(editable.verts), dist=.000015)
                editable.to_mesh(obj.data)
                editable.free()
                for face in obj.data.polygons:
                    face.use_smooth = True
        obj["annie_villa_way"] = WAY_ID
        result.append(obj)
    sign = lettering(front, collection, finishes["gate"], "ANNIE VILLA", (plaque, 3.516, .048), .066, .38)
    sign.name = "V1_AnnieVilla_name"
    sign["bandra_section"] = "architecture"
    sign["annie_villa_way"] = WAY_ID
    result.append(sign)
    return result
