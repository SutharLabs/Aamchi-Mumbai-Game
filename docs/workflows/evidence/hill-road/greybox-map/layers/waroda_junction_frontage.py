"""Replace the junction chemist with a storefront on its pinned OSM parcel."""

import math

import numpy as np

from L2_facades import Bucket, Frame, M
from bandra_studio import write_sign


WAY = 545339676
WAY_IDS = {WAY}
# Pinned OSM way on the left of the north-facing February 2026 Waroda Road view.
FOOTPRINT = ((133.487, -461.952), (133.677, -472.193), (144.770, -471.905), (144.732, -462.886))
EAVES = 5.68
RIDGE = 6.82
STAIR_COUNT = 16
TREAD_DEPTH = 0.272
STAIR_RECESS_DEPTH = 1.30
STAIR_OUTER_EDGE = -0.055
STAIR_APPROACH_LENGTH = 1.40
STAIR_FOOT_HEIGHT = 0.08
STAIR_LANDING_HEIGHT = 2.88


def frames():
    for start, end in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0])):
        length = math.dist(start, end)
        tangent = tuple((b - a) / length for a, b in zip(start, end))
        yield Frame(start, tangent, (tangent[1], -tangent[0])), length


def facade_mask(vertices_xz, heights):
    """Retire cosmetic faces of the old model without touching neighbouring lots."""
    centers = vertices_xz.mean(axis=1)
    outline = np.asarray(FOOTPRINT)
    nearby = np.flatnonzero(
        np.all((centers >= outline.min(axis=0) - 0.3) & (centers <= outline.max(axis=0) + 0.7), axis=1)
        & (heights.min(axis=1) <= RIDGE)
    )
    masked = np.zeros(len(centers), dtype=bool)
    for frame, length in frames():
        delta = centers[nearby] - frame.o
        along, outward = delta @ frame.t, delta @ frame.n
        masked[nearby[(along > -0.08) & (along < length + 0.08) & (outward > -0.22) & (outward < 0.64)]] = True
    return masked


def brick_strip(frame, materials, start, end, low, high):
    # Raised faces leave a little of the mortar-colored wall visible at each joint.
    for row in range(math.ceil((high - low) / 0.16)):
        sill, crown = low + row * 0.16 + 0.011, min(high, low + (row + 1) * 0.16) - 0.008
        if crown <= sill:
            continue
        offset = -0.18 if row % 2 else 0.0
        for col in range(math.ceil((end - start - offset) / 0.36)):
            a = max(start, start + offset + col * 0.36) + 0.010
            b = min(end, start + offset + (col + 1) * 0.36) - 0.009
            if b > a:
                frame.quad(materials["brick_dark" if (row * 11 + col * 7) % 9 < 3 else "brick"], a, b, sill, crown, 0.012)


def paint_chemist_sign(front, a, b, materials):
    # The February entrance has a warm painted fascia with blue and red brushwork.
    # Original lettering and medicine motifs occupy the same narrow signboard.
    span = b - a
    mark = a + 0.33
    cream, red, blue = (materials[key] for key in ("fascia", "paint_red", "paint_blue"))
    front.box(cream, a - 0.14, b + 0.13, 2.51, 3.005, 0.07, 0.132)
    for low, high in ((2.53, 2.552), (2.961, 2.983)):
        front.quad(red, a - 0.08, b + 0.05, low, high, 0.135)
    y = 2.76
    for ring, radius in ((red, 0.162), (cream, 0.126)):
        # Flat roundel with visible layers of painted enamel.
        d = 0.137 if ring is red else 0.139
        rim = [front.p(mark + radius * math.cos(k * math.tau / 16),
                       y + radius * math.sin(k * math.tau / 16), d) for k in range(16)]
        ring.face(rim, front.nb)
    front.quad(red, mark - 0.079, mark + 0.079, y - 0.022, y + 0.022, 0.141)
    front.quad(red, mark - 0.022, mark + 0.022, y - 0.079, y + 0.079, 0.142)
    write_sign(front, blue, "CARE-N-CURE", a + span * 0.54, 2.771, 0.141, span * 0.68, 0.175)
    write_sign(front, red, "MEDICAL & GENERAL STORES", a + span * 0.54, 2.601,
               0.141, span * 0.67, 0.083)
    for side in (a + 0.57, b - 0.12):
        for i in range(3):
            center = side + i * 0.067
            materials["paint_ochre"].face(
                [front.p(center - 0.017, 2.66, 0.140), front.p(center + 0.031, 2.70, 0.140),
                 front.p(center + 0.011, 2.723, 0.140), front.p(center - 0.035, 2.679, 0.140)], front.nb)


def chemist(front, width, materials):
    wall, trim = materials["wall"], materials["fascia"]
    timber, interior = materials["timber"], materials["interior"]
    a, b = width * 0.15, width * 0.65
    front.quad(wall, 0.0, a, 0.0, 3.06, 0.0)
    front.quad(wall, b, width, 0.0, 3.06, 0.0)
    front.quad(wall, a, b, 2.44, 3.06, 0.0)
    front.box(trim, a - 0.15, b + 0.13, 2.47, 2.99, -0.055, 0.11)
    paint_chemist_sign(front, a, b, materials)
    front.box(materials["concrete"], a - 0.02, b + 0.02, 0.0, 0.16, -0.27, 0.09)
    front.box(materials["concrete"], a, b, 0.0, 0.085, -0.03, 0.22)
    front.box(materials["concrete"], a, b, 0.0, 0.17, -2.30, -0.08)
    front.quad(interior, a, b, 0.17, 2.50, -2.30)
    front.box(interior, a - 0.09, a, 0.17, 2.50, -2.30, 0.01, faces="RT")
    front.box(interior, b, b + 0.09, 0.17, 2.50, -2.30, 0.01, faces="LT")
    front.box(interior, a, b, 2.42, 2.51, -2.30, -0.07, faces="B")
    for jamb in (a, b):
        front.box(timber, jamb - 0.052, jamb + 0.052, 0.16, 2.49, -0.06, 0.035)
    front.box(timber, a + 0.37, b - 0.54, 0.17, 1.01, -1.36, -0.86, faces="FKLRT")
    for level in range(4):
        y = 0.57 + level * 0.46
        front.box(timber, a + 0.24, b - 0.24, y - 0.048, y, -2.25, -1.99, faces="FLRT")
        for stock in range(10):
            x = a + 0.30 + stock * (b - a - 0.62) / 10
            front.box(materials["stock" if (stock + level) % 3 else "fascia"], x, x + 0.14,
                      y, y + 0.12 + 0.025 * ((stock + level) % 3), -2.17, -2.04, faces="FLRT")
    front.box(materials["concrete"], 0.0, width, 2.98, 3.12, -0.03, 0.095)


def upper_front(front, width, materials):
    a, b, c, d = (width * fraction for fraction in (0.12, 0.40, 0.61, 0.86))
    for start, end, low, high in (
        (0.0, width, 3.12, 3.72), (0.0, width, 5.13, EAVES),
        (0.0, a, 3.72, 5.13), (b, c, 3.72, 5.13), (d, width, 3.72, 5.13),
    ):
        front.quad(materials["wall"], start, end, low, high, 0.0)
        brick_strip(front, materials, start, end, low, high)
    for start, end in ((a, b), (c, d)):
        front.box(materials["concrete"], start - 0.08, end + 0.08, 3.66, 3.76, -0.05, 0.14)
        front.quad(materials["glass"], start, end, 3.74, 5.12, -0.13)
        for i in range(9):
            x = start + (end - start) * i / 8
            front.box(materials["timber"], x - 0.021, x + 0.021, 3.75, 5.11, -0.072, 0.01, faces="FLR")
        for h in (3.78, 4.36, 5.08):
            front.box(materials["timber"], start - 0.04, end + 0.04, h, h + 0.060, -0.053, 0.026)


def stairway(gable, width, materials):
    start = width * 0.49
    approach = start - STAIR_APPROACH_LENGTH
    landing = start + STAIR_COUNT * TREAD_DEPTH
    inner, outer = -STAIR_RECESS_DEPTH, STAIR_OUTER_EDGE
    low, high = STAIR_FOOT_HEIGHT, STAIR_LANDING_HEIGHT
    wall, concrete = materials["wall"], materials["concrete"]

    gable.quad(wall, 0.0, approach, 0.0, EAVES, 0.0)
    gable.quad(wall, approach, width, 0.0, high, inner)
    gable.quad(wall, approach, landing, high, EAVES, 0.0)
    gable.quad(wall, landing, width, 4.94, EAVES, 0.0)
    gable.box(wall, approach - 0.05, approach, 0.0, high, inner, 0.0, faces="R")
    # The door remains at the top of the stairs, with clear turning space in front.
    gable.quad(materials["stair_door"], landing, width, high, 4.94, inner)
    gable.box(concrete, approach, start, 0.0, low, inner, 0.0, faces="FLRT")
    gable.box(concrete, landing, width, high - 0.18, high, inner, outer, faces="FLRTB")

    rise = (high - low) / STAIR_COUNT
    for index in range(STAIR_COUNT):
        tread = start + index * TREAD_DEPTH
        height = low + (index + 0.5) * rise
        gable.box(materials["stair_treads"], tread, tread + TREAD_DEPTH,
                  0.0, height, inner, outer, faces="FRLT")
    # A shallow collision rise through the tread centers gives a continuous
    # walking surface in both engines while keeping the concrete treads visible.
    ramp = materials["stair_collision"]
    ramp.face([gable.p(start, low, outer), gable.p(landing, high, outer),
               gable.p(landing, high, inner), gable.p(start, low, inner)], (0, 0, 1))
    ramp.face([gable.p(start, 0.0, outer), gable.p(landing, 0.0, outer),
               gable.p(landing, high, outer), gable.p(start, low, outer)], gable.nb)


def build(collection):
    palette = {
        "wall": ((0.37, 0.241, 0.184), 0.92), "brick": ((0.43, 0.191, 0.124), 0.92),
        "brick_dark": ((0.345, 0.146, 0.095), 0.95), "timber": ((0.106, 0.071, 0.050), 0.72),
        "glass": ((0.147, 0.175, 0.163), 0.40), "fascia": ((0.83, 0.743, 0.549), 0.82),
        "paint_red": ((0.53, 0.082, 0.070), 0.85), "paint_blue": ((0.059, 0.126, 0.307), 0.85),
        "paint_ochre": ((0.76, 0.37, 0.10), 0.87), "interior": ((0.60, 0.544, 0.404), 0.94),
        "stock": ((0.43, 0.497, 0.411), 0.92), "concrete": ((0.38, 0.357, 0.309), 0.93),
        "roof": ((0.31, 0.176, 0.120), 0.94),
    }
    materials = {name: Bucket(f"Waroda_{name}", M(f"waroda_chemist_{name}", *finish))
                 for name, finish in palette.items()}
    for key, material in (("stair_door", "timber"), ("stair_treads", "concrete"),
                          ("stair_collision", "concrete")):
        materials[key] = Bucket(f"Waroda_{key}", materials[material].mat)
    (back, back_width), (gable, gable_width), (front, width), (other, other_width) = tuple(frames())
    wall, roof = materials["wall"], materials["roof"]
    chemist(front, width, materials)
    upper_front(front, width, materials)
    back.quad(wall, 0.0, back_width, 0.0, EAVES, 0.0)
    other.quad(wall, 0.0, other_width, 0.0, EAVES, 0.0)
    stairway(gable, gable_width, materials)
    for gable_frame, length in ((gable, gable_width), (other, other_width)):
        wall.face([gable_frame.p(0.0, EAVES, 0.0), gable_frame.p(length, EAVES, 0.0),
                   gable_frame.p(length * 0.5, RIDGE, 0.0)], gable_frame.nb)
    roof.face([front.p(0.0, EAVES, 0.0), front.p(width, EAVES, 0.0),
               other.p(other_width * 0.5, RIDGE, 0.0), gable.p(gable_width * 0.5, RIDGE, 0.0)], (0, 0, 1))
    roof.face([back.p(0.0, EAVES, 0.0), back.p(back_width, EAVES, 0.0),
               gable.p(gable_width * 0.5, RIDGE, 0.0), other.p(other_width * 0.5, RIDGE, 0.0)], (0, 0, 1))
    objects = []
    for key, bucket in materials.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f"V1_WarodaChemist_{key}"
        # The reviewed parcel, entrance and stair recess are already laid out
        # against the road. Keep their solid faces through route clearance.
        obj["bandra_section"] = "collision" if key == "stair_collision" else "architecture"
        if key in {"wall", "concrete", "interior", "glass", "roof", "stair_door", "stair_collision"}:
            obj["bandra_collision"] = True
        objects.append(obj)
    return objects
