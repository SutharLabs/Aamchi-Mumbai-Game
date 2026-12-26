"""Fernandes Villa and Bhalla House, the older frontage opposite Sham's Palace.

Footprints are pinned OSM. The February 2026 Hill Road view informs the café
entrance. The MMRHCS inventory and Bhalla House survey inform the heritage roofs,
pediment and verandah. All geometry and materials are authored for the game.
"""

import numpy as np

from L2_facades import Bucket, M
from ranwar_timber_access import TimberPlacement, append_level_guard_collision, tag_collision
from school_building import wall_frame


VILLA = 543967762
# Seen facing the building, the positive facade tangent runs to the left.
SIGN_UVS = ((1, 0), (0, 0), (0, 1), (1, 1))
BHALLA_HOUSE = 1222825329
WAY_IDS = {VILLA, BHALLA_HOUSE}
FOOTPRINTS = {
    VILLA: ((3.32, 31.94), (6.56, 15.36), (19.63, 17.92), (16.38, 34.50)),
    BHALLA_HOUSE: ((2.71, 52.67), (3.39, 42.00), (14.04, 42.96), (12.87, 53.17)),
}
ADJOINING_SHOP = ((6.43, 13.76), (20.68, 17.19), (22.44, 9.87), (8.20, 6.45))
MATERIALS = {
    "plaster": ((0.74, 0.674, 0.547), 0.92),
    "lime": ((0.86, 0.81, 0.686), 0.86),
    "stone": ((0.56, 0.50, 0.379), 0.91),
    "tile": ((0.462, 0.258, 0.181), 0.89),
    "timber": ((0.271, 0.205, 0.134), 0.77),
    "green": ((0.247, 0.338, 0.280), 0.75),
    "dark": ((0.151, 0.16, 0.146), 0.62),
    "rose": ((0.59, 0.244, 0.371), 0.81),
    "blue": ((0.205, 0.409, 0.542), 0.79),
    "yellow": ((0.86, 0.685, 0.245), 0.72),
}


def frames(footprint):
    return [wall_frame(a, b) for a, b in zip(footprint, (*footprint[1:], footprint[0]))]


def distance_to_walls(points, footprint):
    distances = []
    for frame, length in frames(footprint):
        relative = points - frame.o
        station = np.clip(relative @ frame.t, 0, length)
        distances.append(np.linalg.norm(relative - station[:, None] * frame.t, axis=1))
    return np.min(distances, axis=0)


def facade_mask(vertices_xz, heights):
    """Select legacy facade triangles for only the two source footprints."""
    center = vertices_xz.mean(axis=1)
    result = np.zeros(len(center), dtype=bool)
    for way, footprint in FOOTPRINTS.items():
        points = np.array(footprint)
        nearby = np.flatnonzero(
            np.all((center >= points.min(axis=0) - 1.45)
                   & (center <= points.max(axis=0) + 1.45), axis=1)
            & (heights.min(axis=1) < 7.25)
        )
        if way == VILLA:
            samples = center[nearby]
            # The next shop's gable comes within a metre of the villa's east wall.
            nearby = nearby[distance_to_walls(samples, footprint) < distance_to_walls(samples, ADJOINING_SHOP)]
        for frame, length in frames(footprint):
            relative = center[nearby] - frame.o
            distance = relative @ frame.n
            along = relative @ frame.t
            result[nearby[(along >= -0.035) & (along <= length + 0.035)
                          & (distance >= -0.12) & (distance <= 1.45)]] = True
    return result


def roof(frame, buckets, length, depth, eave, rise, overhang):
    tile, timber = buckets["tile"], buckets["timber"]
    p = frame.p
    left, right = -overhang, length + overhang
    face, back = overhang, -depth - overhang
    shoulder = min(depth * 0.38, length * 0.30)
    ridge_d = -depth / 2
    fa, fb = p(left, eave, face), p(right, eave, face)
    ba, bb = p(left, eave, back), p(right, eave, back)
    ra, rb = p(shoulder, eave + rise, ridge_d), p(length - shoulder, eave + rise, ridge_d)
    for face_points in ((fa, fb, rb, ra), (ba, bb, rb, ra), (fa, ba, ra), (fb, bb, rb)):
        tile.face(face_points, (0, 0, 1))
    frame.box(tile, shoulder - 0.08, length - shoulder + 0.08,
              eave + rise - 0.032, eave + rise + 0.089, ridge_d - 0.12, ridge_d + 0.12)
    frame.box(timber, left, right, eave - 0.17, eave - 0.031, back, face, faces="FLRK")
    for row in range(1, 11):
        ratio = row / 12
        height = eave + rise * ratio + 0.02
        inset = (shoulder + overhang) * ratio
        for outer in (face, back):
            d = outer + (ridge_d - outer) * ratio
            frame.box(tile, left + inset, right - inset, height - 0.01, height + 0.024, d - 0.028, d + 0.028,
                      faces="FKT")


def shutter(frame, buckets, at, low, high, width, depth=0.04):
    a, b = at - width * 0.5, at + width * 0.5
    frame.box(buckets["lime"], a - 0.105, b + 0.105, low - 0.10, high + 0.10, depth - 0.07, depth)
    frame.box(buckets["green"], a, b, low, high, depth, depth + 0.027)
    for leaf_a, leaf_b in ((a + 0.049, at - 0.02), (at + 0.02, b - 0.049)):
        for i in range(1, round((high - low) / 0.115)):
            y = low + 0.115 * i
            frame.box(buckets["timber"], leaf_a, leaf_b, y, y + 0.022, depth + 0.018, depth + 0.053,
                      faces="FT")
    frame.box(buckets["stone"], a - 0.17, b + 0.17, low - 0.11, low - 0.035, depth - 0.07, depth + 0.16)


def pointed_arch(frame, buckets, center, width, depth, top):
    spring = 1.61
    half = width * 0.5
    stone, dark = buckets["stone"], buckets["dark"]
    left, right = center - half, center + half
    frame.box(dark, left - 0.06, right + 0.06, 0.10, top + 0.03, depth - 0.17, depth - 0.10)
    for a, b in ((left - 0.20, left), (right, right + 0.20)):
        frame.box(stone, a, b, 0.15, spring + 0.035, depth - 0.10, depth + 0.17)
        for y in (0.43, 0.76, 1.09, 1.40):
            frame.box(buckets["lime"], a - 0.012, b + 0.012, y, y + 0.04, depth + 0.10, depth + 0.183)
    wedges = []
    for i in range(15):
        q = -1 + i / 7
        y = spring + (top - spring) * (1.0 - abs(q) ** 1.34) ** 0.57
        wedges.append(((center + q * half, y), (center + q * (half + 0.20), y + 0.17)))
    for (a, outer_a), (b, outer_b) in zip(wedges, wedges[1:]):
        frame.prism(stone, (a, b, outer_b, outer_a), depth - 0.13, depth + 0.165)
        p = frame.p
        buckets["plaster"].face([p(*outer_a, depth), p(*outer_b, depth),
                                 p(outer_b[0], 3.085, depth), p(outer_a[0], 3.085, depth)], frame.nb)


def villa(buckets):
    perimeter = frames(FOOTPRINTS[VILLA])
    front, length = perimeter[0]
    eave = 6.34
    wall, lime, trim = buckets["plaster"], buckets["lime"], buckets["stone"]
    for frame, span in perimeter[1:]:
        frame.quad(wall, 0, span, 0, eave, 0)
        frame.box(trim, 0, span, 0, 0.38, -0.045, 0.04)
        for i in range(1, round(span / 2.68)):
            at = span * i / round(span / 2.68)
            shutter(frame, buckets, at, 0.98, 2.46, 0.92)
            shutter(frame, buckets, at, 3.82, 5.50, 1.02)
    front.quad(wall, 0, length, 0, eave, -0.24)
    front.quad(wall, 0, length, 3.10, eave, 0)
    front.box(trim, 0.08, length - 0.08, 2.98, 3.19, -0.24, 0.23)
    front.box(lime, 0.08, length - 0.08, 5.88, 6.12, -0.05, 0.19)
    for start, end in ((0, 0.55), (5.72, 6.31), (8.87, 10.03), (14.21, length)):
        front.box(wall, start, end, 0, 3.09, -0.24, 0.015, faces="FLRTB")
        front.box(trim, start, end, 0, 0.37, -0.22, 0.075)
    # Street-facing order is pink painted panel, dark roller shutter and blue painted shutter.
    front.box(buckets["blue"], 0.52, 2.08, 0.12, 2.52, -0.19, 0.062)
    front.quad(buckets["blue_paint"], 0.57, 2.03, 0.18, 2.44, 0.071, uv=SIGN_UVS)
    front.box(buckets["dark"], 2.11, 4.03, 0.12, 2.52, -0.21, -0.012)
    for y in (0.20 + 0.071 * i for i in range(32)):
        front.box(buckets["dark"], 2.16, 3.98, y, y + 0.025, -0.011, 0.011, faces="FT")
    for a in (2.11, 4.02):
        front.box(buckets["timber"], a - 0.027, a + 0.027, 0.14, 2.51, -0.014, 0.038)
    front.box(buckets["rose"], 4.06, 5.72, 0.12, 2.52, -0.19, 0.062)
    front.quad(buckets["pink_paint"], 4.11, 5.68, 0.18, 2.44, 0.072, uv=SIGN_UVS)
    front.box(buckets["yellow"], 0.55, 5.48, 2.49, 2.99, -0.16, 0.135)
    front.quad(buckets["fascia_paint"], 0.565, 5.465, 2.51, 2.97, 0.141, uv=SIGN_UVS)
    front.box(buckets["dark"], 0.57, 5.46, 2.43, 2.49, -0.08, 0.082)
    front.box(buckets["timber"], 0.44, 5.60, 2.966, 3.026, 0.11, 0.42)
    tile = buckets["tile"]
    tile.face([front.p(0.44, 3.00, 0.43), front.p(5.60, 3.00, 0.43),
               front.p(5.60, 3.13, 0.11), front.p(0.44, 3.13, 0.11)], (0, 0, 1))
    for i in range(38):
        at = 0.47 + i * 0.134
        tile.face([front.p(at, 3.01, 0.436), front.p(at + 0.037, 3.02, 0.437),
                   front.p(at + 0.037, 3.15, 0.11), front.p(at, 3.14, 0.11)], (0, 0, 1))
    # Gold Marathi lettering on its own dark board above the corrugated hood.
    front.box(buckets["dark"], 1.51, 4.52, 3.19, 3.56, 0.074, 0.245, faces="FLRTBK")
    front.quad(buckets["marathi_paint"], 1.527, 4.503, 3.202, 3.550, 0.248, uv=SIGN_UVS)
    pointed_arch(front, buckets, 7.63, 2.04, 0.036, 2.66)
    front.box(buckets["timber"], 10.09, 14.17, 0.15, 2.49, -0.20, -0.025)
    for y in (0.25 + 0.095 * i for i in range(23)):
        front.box(trim, 10.14, 14.12, y, y + 0.037, -0.022, 0.028, faces="FT")
    for at in (1.62, 4.94, 8.33, 11.68, 15.08):
        shutter(front, buckets, at, 3.65, 5.64, 1.47)
    for at in (0.35, 3.24, 6.65, 10.02, 13.52, 16.41):
        front.box(lime, at - 0.115, at + 0.115, 3.18, 5.93, -0.045, 0.16)
        front.box(trim, at - 0.18, at + 0.18, 3.18, 3.45, 0.01, 0.20)
        front.box(lime, at - 0.18, at + 0.18, 5.73, 5.95, 0.01, 0.20)
    mid = length / 2
    front.prism(lime, [(mid - 3.08, 6.04), (mid + 3.08, 6.04), (mid, 7.58)], -0.63, 0.09)
    front.prism(trim, [(mid - 2.57, 6.17), (mid + 2.57, 6.17), (mid, 7.43)], 0.095, 0.153)
    front.prism(lime, [(mid - 2.11, 6.27), (mid + 2.11, 6.27), (mid, 7.30)], 0.157, 0.18)
    roof(front, buckets, length, perimeter[1][1], eave, 2.02, 0.22)


def cottage(buckets):
    perimeter = frames(FOOTPRINTS[BHALLA_HOUSE])
    front, width = perimeter[0]
    eave = 3.46
    porch = 1.28
    wall, lime, trim = buckets["plaster"], buckets["lime"], buckets["stone"]
    for index, (frame, span) in enumerate(perimeter[1:]):
        frame.quad(wall, 0, span, 0, eave, 0)
        for fraction in ((0.27, 0.73) if index == 2 else (0.27, 0.50, 0.73)):
            shutter(frame, buckets, fraction * span, 0.97, 2.55, 0.92)
    side, side_width = perimeter[-1]
    side.box(buckets["timber"], side_width / 2 - 0.50, side_width / 2 + 0.50,
             0.13, 2.66, 0.025, 0.10)
    front.quad(wall, 0, width, 0.36, eave, -porch)
    front.box(trim, 0, width, 0, 0.37, -porch, 0, faces="FLRTBK")
    front.box(lime, 0.04, width - 0.04, 3.12, eave - 0.04, -porch, 0.035)
    for at in (0.31, 2.47, 4.65, 6.16, 8.24, width - 0.29):
        front.box(buckets["timber"], at - 0.09, at + 0.09, 0.36, 3.13, -0.19, -0.01)
        front.box(trim, at - 0.145, at + 0.145, 0.34, 0.57, -0.235, 0.035)
        front.box(buckets["timber"], at - 0.14, at + 0.14, 2.95, 3.12, -0.235, 0.02)
    for at in (1.52, 3.72, 7.21, 9.45):
        shutter(front, buckets, at, 1.02, 2.65, 1.27, -porch + 0.051)
    door = width / 2
    front.box(buckets["timber"], door - 0.54, door + 0.54, 0.37, 2.76, -porch, -porch + 0.08)
    front.box(buckets["dark"], door - 0.40, door + 0.40, 0.45, 2.59, -porch + 0.083, -porch + 0.108)
    for a, b in ((0.34, 4.45), (6.36, width - 0.31)):
        for y in (0.58, 1.10):
            front.box(buckets["green"], a, b, y, y + 0.08, -0.118, -0.03)
        for i in range(1, round((b - a) / 0.20)):
            at = a + 0.20 * i
            front.box(buckets["green"], at - 0.017, at + 0.017, 0.60, 1.12, -0.113, -0.038)
        # The survey porch retains its slender metal railing and central opening.
        x, y, _ = front.p(a, 0.0, -0.074)
        anchor = TimberPlacement((x, -y), tuple(front.t), 0.37)
        append_level_guard_collision(anchor, b - a, 0.81, 0.088, buckets["guard_collision"])
    roof(front, buckets, width, perimeter[1][1], eave, 1.87, 0.38)


def build(collection):
    result = []
    for way in (VILLA, BHALLA_HOUSE):
        label = "FernandesVilla" if way == VILLA else "BhallaHouse"
        buckets = {name: Bucket(label + "_" + name, M("old_street_" + name, *values))
                   for name, values in MATERIALS.items()}
        if way == VILLA:
            for finish in ("fascia", "pink", "blue", "marathi"):
                name = f"{finish}_paint"
                image = f"old_street_{name}.png"
                buckets[name] = Bucket(f"{label}_{name}", M(f"old_street_{name}", (1, 1, 1), 0.90, tex=image))
            villa(buckets)
        else:
            buckets["guard_collision"] = Bucket(f"{label}_porch_guard_collision", buckets["green"].mat)
            cottage(buckets)
        for name, bucket in buckets.items():
            obj = bucket.build(collection)
            if obj is None:
                continue
            obj.name = f"V1_{label}_{name}"
            if name == "guard_collision":
                tag_collision(obj)
            elif name in {"plaster", "stone"}:
                obj["osm_way"] = way
            result.append(obj)
    return result
