"""Sham's Palace entrance beside Wanton House on Hill Road."""

import math

from mathutils import Vector

from L2_facades import Bucket, Frame, M
from shams_carmel_frontage import ADDRESS_PIER


DIVIDER_START = (0.74, -1.19)
DIVIDER_LENGTH = 8.35
# Join the Sham's Palace side shell beyond the restaurant glazing.
SCREEN_SHELL_JOIN = (-20.26, 10.73)

MATERIALS = {
    "cream": ((0.83, 0.803, 0.715), 0.88, {"tex": "gen_L2_plaster_soft.png"}),
    "stone": ((0.52, 0.460, 0.362), 0.83, {"tex": "weathered_paint.jpg"}),
    "coping": ((0.667, 0.605, 0.494), 0.85, {}),
    "green_iron": ((0.128, 0.161, 0.134), 0.68, {"metal": 0.34}),
    "trim_iron": ((0.26, 0.227, 0.172), 0.67, {"metal": 0.26}),
    "opal": ((0.88, 0.835, 0.682), 0.43, {}),
    "roof": ((0.535, 0.352, 0.272), 0.75, {"metal": 0.12}),
    "screen": ((0.102, 0.337, 0.61), 0.74, {"metal": 0.12}),
    "divider_coping": ((0.305, 0.288, 0.243), 0.87, {"tex": "weathered_paint.jpg"}),
    "leaves": ((0.277, 0.381, 0.132), 0.91, {}),
    "flowers": ((0.83, 0.515, 0.087), 0.88, {}),
}


def pipe(frame, bucket, path, radius):
    points = [Vector(frame.p(*point)) for point in path]
    front = Vector(frame.nb)
    rings = []
    for i, point in enumerate(points):
        tangent = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        across = tangent.cross(front).normalized()
        rings.append([point + radius * (front * math.cos(j * math.tau / 6)
                                        + across * math.sin(j * math.tau / 6)) for j in range(6)])
    for first, second in zip(rings, rings[1:]):
        center = sum((p for p in first), Vector()) / 6
        for i in range(6):
            j = (i + 1) % 6
            bucket.face([first[i], first[j], second[j], second[i]], (first[i] + first[j]) / 2 - center)


def curl(frame, bucket, a, y, radius, start, turns, side, depth=-0.037):
    points = []
    for i in range(19):
        u = i / 18
        phase = start + side * turns * math.tau * u
        r = radius * (1 - 0.82 * u)
        points.append((a + r * math.cos(phase), y + r * math.sin(phase), depth))
    pipe(frame, bucket, points, 0.012)


def gate_leaf(frame, buckets, hinge, pier_face, width, angle, direction, depth=-0.115):
    radians = math.radians(angle)
    tangent = tuple(direction * math.cos(radians) * t - math.sin(radians) * n for t, n in zip(frame.t, frame.n))
    origin = frame.p(hinge, 0.0, depth)
    leaf = Frame((origin[0], -origin[1]), tangent, (tangent[1], -tangent[0]))
    iron, trim = (buckets[key] for key in ("green_iron", "trim_iron"))

    # Coordinates run from hinge to meeting stile on both leaves.
    def crown(at):
        return 1.985 + 0.655 * (at / width) ** 3

    for at, y in ((0.024, crown(0.024)), (width - 0.024, crown(width - 0.012))):
        leaf.box(iron, at - 0.024, at + 0.024, 0.105, y, -0.025, 0.025, "FLRTBK")
    for y in (0.126, 0.515, 1.324, 1.968):
        leaf.box(iron, 0.01, width - 0.01, y - 0.021, y + 0.021, -0.024, 0.024, "FLRTBK")
    for i in range(1, 14):
        at = width * i / 14
        leaf.box(iron, at - 0.012, at + 0.012, 0.155, 1.948, -0.016, 0.016, "FLRTBK")
        if crown(at) > 2.065:
            leaf.box(iron, at - 0.009, at + 0.009, 1.957, crown(at), -0.012, 0.012, "FLRTBK")
            continue
        tip_y = 1.981 + 0.022 * (i % 2)
        leaf.prism(iron, [(at - 0.019, tip_y), (at, tip_y + 0.046), (at + 0.019, tip_y)],
                   -0.018, 0.018)
    pipe(leaf, iron, [(width * i / 16, crown(width * i / 16), 0.0) for i in range(17)], 0.018)
    for inset, y, radius in ((0.16, 2.37, 0.146), (0.41, 2.205, 0.18),
                              (0.73, 2.092, 0.13), (1.00, 2.033, 0.095)):
        curl(leaf, trim, width - inset, y, radius, 1.5 * math.pi, 1.08, -1, 0.006)
    center = width / 2
    for side in (-1, 1):
        for y, turn in ((0.751, 1), (1.146, -1)):
            pipe(leaf, trim, [(center, 0.950, -0.037), (center + side * 0.16, y + 0.055 * turn, -0.037),
                              (center + side * 0.36, y, -0.037)], 0.012)
            curl(leaf, trim, center + side * 0.243, y, 0.117, 0 if side == 1 else math.pi, 1.0, side * turn)
    for at in (0.16, width - 0.16):
        pipe(leaf, trim, [(at, 0.515, -0.035), (at, 1.278, -0.035)], 0.012)
    for i in range(6):
        at = 0.225 + (width - 0.45) * i / 5
        curl(leaf, trim, at, 1.412, 0.086, -math.pi / 2, 1.0, 1)
    attachment = sorted((hinge, pier_face))
    for y in (0.43, 1.65):
        frame.box(iron, attachment[0] - 0.022, attachment[1] + 0.023,
                  y - 0.029, y + 0.028, depth - 0.028, depth + 0.029, "FLRTBK")
        frame.box(trim, pier_face - 0.022, pier_face + 0.025, y - 0.058, y + 0.059,
                  depth - 0.071, depth + 0.071, "FLRTBK")
        leaf.box(iron, 0.004, 0.192, y - 0.025, y + 0.025, -0.043, 0.043, "FLRTBK")
        turned_stone(frame, trim, hinge, depth, ((y - 0.076, 0.026), (y - 0.066, 0.038),
                     (y + 0.059, 0.038), (y + 0.071, 0.024)))
    leaf.box(trim, width - 0.14, width + 0.008, 0.896, 0.938, -0.041, 0.027, "FLRTBK")


def hinge_return(frame, bucket, jamb, pier, depth):
    """Anchor the folding leaf outside the projecting corner column."""
    frame.box(bucket, jamb - 0.027, jamb + 0.045, 0.0, 1.985,
              depth - 0.047, depth + 0.046, "FLRTBK")
    for y in (0.126, 0.515, 1.324, 1.968):
        frame.box(bucket, jamb, pier + 0.018, y - 0.021, y + 0.021,
                  depth - 0.026, depth + 0.026, "FLRTBK")
        frame.box(bucket, pier - 0.029, pier + 0.022, y - 0.030, y + 0.030,
                  -0.012, depth + 0.027, "FLRTBK")
    for i in range(1, 6):
        at = jamb + (pier - jamb) * i / 6
        frame.box(bucket, at - 0.011, at + 0.011, 0.13, 1.966,
                  depth - 0.014, depth + 0.014, "FLRTBK")


def turned_stone(frame, bucket, at, depth, profile, sides=12):
    for (lo, r0), (hi, r1) in zip(profile, profile[1:]):
        for i in range(sides):
            a = math.tau * i / sides
            b = math.tau * (i + 1) / sides
            coordinates = [(lo, r0, a), (lo, r0, b), (hi, r1, b), (hi, r1, a)]
            vertices = [frame.p(at + r * math.cos(angle), height, depth + r * math.sin(angle))
                        for height, r, angle in coordinates]
            angle = (a + b) * 0.5
            normal = tuple(t * math.cos(angle) + n * math.sin(angle) for t, n in zip(frame.tb, frame.nb))
            bucket.face(vertices, normal)


def globe_pier(frame, buckets):
    at, depth = 2.90, -0.238
    cream, coping, iron = (buckets[key] for key in ("cream", "coping", "green_iron"))
    frame.box(cream, at - 0.27, at + 0.27, 0.00, 2.23, -0.52, 0.055, "FLRTBK")
    frame.box(coping, at - 0.29, at + 0.29, 0.02, 0.15, -0.55, 0.076, "FLRTBK")
    frame.box(cream, at - 0.317, at + 0.317, 2.20, 2.335, -0.56, 0.10, "FLRTBK")
    frame.box(buckets["stone"], at - 0.328, at + 0.328, 2.295, 2.37, -0.57, 0.108, "FLRTBK")
    turned_stone(frame, iron, at, depth, ((2.368, 0.067), (2.419, 0.051), (2.502, 0.039), (2.516, 0.053)))
    profile = [(2.63 - 0.139 * math.cos(i * math.pi / 10), 0.139 * math.sin(i * math.pi / 10))
               for i in range(1, 10)]
    turned_stone(frame, buckets["opal"], at, depth, ((2.492, 0.006), *profile, (2.769, 0.006)), 16)


def corrugated_canopy(frame, buckets):
    a0, a1 = 0.40, 2.75
    y0, y1 = 2.109, 2.51
    clay, cream = (buckets[key] for key in ("roof", "cream"))
    for eave in (-1.32, 0.195):
        direction = 1 if eave > -0.56 else -1
        for i in range(79):
            a, b = (a0 + (a1 - a0) * k / 79 for k in (i, i + 1))
            da, db = (0.010 * math.sin(k * math.tau / 4) for k in (i, i + 1))
            clay.face([frame.p(a, y0 + da, eave), frame.p(b, y0 + db, eave),
                       frame.p(b, y1 + db, -0.56), frame.p(a, y1 + da, -0.56)], (0, 0, 1))
        support = eave - 0.036 * direction
        frame.box(cream, a0, a1, 2.053, 2.114, support - 0.017, support + 0.018, "FLRTBK")
    frame.box(clay, a0, a1, y1 - 0.015, y1 + 0.017, -0.599, -0.522, "FLRTBK")
    gable = [(-1.32, y0), (0.195, y0), (-0.56, y1)]
    for at in (a0 + 0.04, a1 - 0.04):
        x, neg_z, _ = frame.p(at, 0, 0)
        side = Frame((x, -neg_z), frame.n, frame.t)
        side.prism(cream, gable, -0.034, 0.034)


def circle_relief(frame, bucket, at, y, radius, width, depth, sides=24):
    for i in range(sides):
        start, end = (k * math.tau / sides for k in (i, i + 1))
        vertex = [(at + r * math.cos(angle), y + r * math.sin(angle))
                  for r, angle in ((radius, start), (radius, end), (radius - width, end), (radius - width, start))]
        frame.prism(bucket, vertex, depth - 0.019, depth)


def pavilion(frame, buckets):
    wall, stone, coping = (buckets[key] for key in ("cream", "stone", "coping"))
    # Tie the pavilion back into the shared Carmel gate pier behind the stone face.
    frame.box(wall, 0.41, 2.70, 0.0, 2.103, -1.19, 0.04, "FLRTBK")
    frame.box(stone, 0.44, 2.70, 0.00, 0.197, -1.20, 0.053, "FLRTBK")
    frame.box(coping, 0.43, 2.73, 2.004, 2.097, -1.23, 0.071, "FLRTBK")
    # The diamond joints are inset bands in the pale stone, surrounding a round relief.
    for side in (-1, 1):
        for i in range(-7, 9):
            base = 0.47 + 0.223 * i
            lo, hi = sorted(((0.46 - base) / side, (2.69 - base) / side))
            lo = max(lo, 0.0)
            hi = min(hi, 1.77)
            if hi - lo > 0.025:
                pipe(frame, coping, [(base + side * lo, 0.218 + lo, 0.043), (base + side * hi, 0.218 + hi, 0.043)], 0.007)
    center = 1.45
    disk = [(center + 0.312 * math.cos(i * math.tau / 32), 0.951 + 0.312 * math.sin(i * math.tau / 32)) for i in range(32)]
    frame.prism(stone, disk, 0.041, 0.071)
    circle_relief(frame, coping, center, 0.951, 0.301, 0.034, 0.093)
    circle_relief(frame, coping, center, 0.951, 0.236, 0.015, 0.093)
    relief = [(center, 1.123), (center + 0.078, 1.055), (center + 0.105, 0.925),
              (center, 0.833), (center - 0.105, 0.925), (center - 0.078, 1.055)]
    frame.prism(coping, relief, 0.071, 0.099)
    corrugated_canopy(frame, buckets)
    at, d = 2.32, 0.115
    turned_stone(frame, stone, at, d, ((0.00, 0.103), (0.17, 0.106), (0.20, 0.143), (0.27, 0.146),
                 (0.31, 0.091), (0.78, 0.084), (0.89, 0.134), (0.94, 0.132), (0.96, 0.094)))


def divider_wall(frame, buckets):
    """Run the lot divider inward from the back of the pavilion."""
    along, depth = DIVIDER_START
    x, neg_z, _ = frame.p(along, 0.0, depth)
    frame = Frame((x, -neg_z), tuple(-component for component in frame.n), frame.t)
    wall, trim, coping = (buckets[key] for key in ("divider_wall", "divider_trim", "divider_coping"))
    frame.box(wall, 0.0, DIVIDER_LENGTH, 0.0, 1.237, -0.13, 0.13, "FLRTBK")
    frame.box(coping, -0.018, DIVIDER_LENGTH + 0.024, 1.23, 1.335, -0.172, 0.172, "FLRTBK")
    frame.box(trim, 0.0, DIVIDER_LENGTH, 0.014, 0.177, -0.141, 0.141, "FLRTBK")
    piers = (0.64, 4.40, DIVIDER_LENGTH - 0.18)
    for start, end in zip(piers, piers[1:]):
        first, last = start + 0.24, end - 0.24
        for y in (0.243, 1.073):
            frame.box(trim, first, last, y, y + 0.027, 0.128, 0.156, "FLRTBK")
        for at in (first, last - 0.028):
            frame.box(trim, at, at + 0.028, 0.268, 1.074, 0.128, 0.155, "FLRTBK")
    for at in piers:
        frame.box(wall, at - 0.134, at + 0.134, 0.0, 1.534, -0.176, 0.176, "FLRTBK")
        frame.box(trim, at - 0.161, at + 0.161, 1.508, 1.575, -0.196, 0.196, "FLRTBK")
        rim = [(at + a * 0.149, d * 0.178) for a, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for (a, d), (b, e) in zip(rim, (*rim[1:], rim[0])):
            normal = tuple(t * ((a + b) / 2 - at) + n * ((d + e) / 2) + up * 0.12
                           for t, n, up in zip(frame.tb, frame.nb, (0.0, 0.0, 1.0)))
            trim.face([frame.p(a, 1.574, d), frame.p(b, 1.574, e), frame.p(at, 1.793, 0.0)], normal)


def boundary_frame(start, end):
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end))
    return Frame(start, tangent, (tangent[1], -tangent[0])), length


def screen_returns(screen, length, gate, buckets):
    wall, iron, panel = (buckets[key] for key in ("cream", "green_iron", "screen"))
    x, neg_z, _ = gate.p(ADDRESS_PIER, 0.0, -0.43)
    end_x, end_neg_z, _ = screen.p(0.06, 0.0, -0.028)
    rail, span = boundary_frame((x, -neg_z), (end_x, -end_neg_z))
    # The low plinth and rail close the side of the folded leaf without narrowing the gate.
    rail.box(wall, 0.0, span, 0.0, 0.39, -0.065, 0.065, "FLRTBK")
    for y in (0.45, 1.58):
        rail.box(iron, 0.0, span, y - 0.022, y + 0.022, -0.022, 0.022, "FLRTBK")
    bars = math.ceil(span / 0.14)
    for i in range(bars + 1):
        at = span * i / bars
        rail.box(iron, at - 0.012, at + 0.012, 0.38, 1.59, -0.015, 0.015, "FLRTBK")

    x, neg_z, _ = screen.p(length - 0.04, 0.0, -0.028)
    rear, span = boundary_frame((x, -neg_z), SCREEN_SHELL_JOIN)
    rear.box(panel, 0.0, span, 0.0, 3.42, -0.033, 0.033, "FLRTBK")


def blue_screen(frame, gate, buckets):
    # Clad the side return behind the restaurant-side gate wing, clear of the drive and dining room.
    bucket = buckets["screen"]
    start = frame.p(7.23, 0.0, -2.46)
    end = frame.p(6.73, 0.0, -5.34)
    length = math.dist(start, end)
    tangent = ((end[0] - start[0]) / length, (start[1] - end[1]) / length)
    screen = Frame((start[0], -start[1]), tangent, (tangent[1], -tangent[0]))
    screen.box(bucket, 0.0, length, 0.0, 0.35, -0.070, 0.018, "FLRTBK")
    spacing = length / 36
    for i in range(36):
        a = i * spacing
        path = ((0.0, 0.0), (0.24 * spacing, 0.011), (0.68 * spacing, 0.011), (spacing, 0.0))
        for (p, d), (q, e) in zip(path, path[1:]):
            bucket.face([screen.p(a + p, 0.33, d), screen.p(a + q, 0.33, e),
                         screen.p(a + q, 3.42, e), screen.p(a + p, 3.42, d)], screen.nb)
    for at in (0.035, length / 2, length - 0.035):
        screen.box(bucket, at - 0.034, at + 0.034, 0.0, 3.451, -0.077, -0.003, "FLRTBK")
    screen_returns(screen, length, gate, buckets)


def flowering_shrub(frame, leaves, flowers):
    for i in range(33):
        a = 0.78 + 0.56 * (i % 10) / 9 + 0.08 * math.sin(i * 2.4)
        y = 0.085 + 0.68 * (i % 11) / 10
        d = 0.153 + 0.085 * math.sin(i * 1.46)
        for k in range(3):
            turn = i * 2.39 + k * math.tau / 3
            dx, dz = 0.086 * math.cos(turn), 0.086 * math.sin(turn)
            leaves.face([frame.p(a, y, d), frame.p(a + dx * 0.40, y + 0.012, d + dz * 0.91),
                         frame.p(a + dx, y + 0.047, d + dz),
                         frame.p(a + dx * 0.65, y + 0.039, d + dz * 0.20)], (0, 0, 1))
        if i % 3 == 0:
            disk = []
            for k in range(12):
                angle = k * math.pi / 6
                radius = 0.023 if k % 2 == 0 else 0.011
                disk.append((a + radius * math.cos(angle), y + 0.024 + radius * math.sin(angle)))
            frame.prism(flowers, disk, d + 0.03, d + 0.035)


def build(collection, frame, osm_way, *, site=None):
    buckets = {part: Bucket(f"V1_Shams_Drive_{part}", M(f"shams_drive_{part}", color, roughness, **options))
               for part, (color, roughness, options) in MATERIALS.items()}
    for part, finish in (("divider_wall", "cream"), ("divider_trim", "coping")):
        buckets[part] = Bucket(f"V1_Shams_Drive_{part}", buckets[finish].mat)
    for part in ("leaves", "flowers", "roof", "screen"):
        buckets[part].mat.use_backface_culling = False
    hinge_return(frame, buckets["green_iron"], 6.995, 7.85, 0.08)
    gate_leaf(frame, buckets, 6.95, 6.995, 1.39, 82.4, -1, 0.08)
    gate_leaf(frame, buckets, 3.203, 3.17, 2.33, 56.0, 1)
    globe_pier(frame, buckets)
    pavilion(frame, buckets)
    divider_wall(frame, buckets)
    blue_screen(site or frame, frame, buckets)
    flowering_shrub(frame, buckets["leaves"], buckets["flowers"])
    objects = []
    for part, bucket in buckets.items():
        obj = bucket.build(collection)
        obj.name = bucket.name
        if part in {"cream", "stone", "coping", "green_iron", "screen", "divider_wall", "divider_coping", "divider_trim"}:
            obj["osm_way"] = osm_way
        objects.append(obj)
    return objects
