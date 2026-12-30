"""Fit Tony Stores and its roadside display beside the Chapel junction enclosure."""

import json
import math
from bisect import bisect_right
from pathlib import Path
import random

from L2_facades import Bucket, Frame, M, PLA
from bandra_studio import write_sign
from chapel_tarp_mesh import cloth_patch, smooth_cloth
from ranwar_east_retail_signs import WEIGHT, write_outline
from st_peters_retail_frontage import bar
from wanton_house_exterior import planter
from waroda_holy_cross import FRONT, RIGHT


# CJ02–03 show the side wall, stall depth and planters. CJ09–10 resolve the
# shop face and its position between the existing enclosure and the ochre house.
FRONT_CENTER = (159.85, -467.60)
CURB_CENTER = (159.85, -466.64)
CURB_NORMAL = (0.7561738651686402, -0.6543707554864592)
ACROSS, ALONG = FRONT, RIGHT
# The former 3.93 m frontage is split at its midpoint. Tony occupies the
# Chapel half and the Waroda hut occupies the other half.
LEFT, RIGHT_EDGE = -0.655, 1.31
BACK = -1.83
FLOOR = 0.149
DOOR_HEAD = 2.23
SHUTTER_DEPTH = -0.039
CHAPEL_SHUTTER_SPAN = (-1.47, -0.44)
CROSS_SHUTTER_SPAN = (-0.350, 0.962)
COUNTER_ARMS = ((0.42, 1.19, -0.42, -0.12), (0.89, 1.19, -0.70, -0.42))
LABELS = {"tony": "टोनी", "stores": "स्टोर्स"}
OUTLINES = Path(__file__).with_suffix(".json")

BOX = "FKLRTB"
WORN_CEMENT = {
    "tex": "waroda_shop_worn_plaster.png",
    "normal": "waroda_shop_worn_plaster_junction_normal.png",
    "roughness_texture": "waroda_shop_worn_plaster_junction_roughness.png",
    "normal_strength": 0.55,
}
TARP_FABRIC = {
    "tex": "waroda_shop_canvas.png",
    "normal": "waroda_shop_canvas_junction_normal.png",
    "roughness_texture": "waroda_shop_canvas_junction_roughness.png",
    "normal_strength": 0.24,
}
PALETTE = {
    "render": ((0.96, 0.95, 0.90), 0.94, WORN_CEMENT),
    "base": ((0.42, 0.34, 0.25), 0.94, PLA),
    "curb": ((0.81, 0.75, 0.65), 0.95, WORN_CEMENT),
    "shade": ((0.113, 0.100, 0.071), 0.95, {}),
    "iron": ((0.22, 0.19, 0.15), 0.83, {"metal": 0.18}),
    "frameblue": ((0.35, 0.49, 0.53), 0.83, {}),
    "shutter": ((0.38, 0.41, 0.39), 0.79, {"metal": 0.33}),
    "shutter_beam": ((0.29, 0.30, 0.27), 0.80, {"metal": 0.35}),
    "sign": ((0.86, 0.79, 0.66), 0.85, {}),
    "ink": ((0.036, 0.058, 0.092), 0.84, {}),
    "redink": ((0.66, 0.21, 0.11), 0.83, {}),
    "tarp": ((0.10, 0.41, 0.87), 0.84, TARP_FABRIC),
    "tie": ((0.56, 0.47, 0.30), 0.89, {}),
    "counter": ((0.153, 0.23, 0.42), 0.73, {}),
    "counter_top": ((0.43, 0.27, 0.13), 0.77, {}),
    "white": ((0.81, 0.82, 0.76), 0.70, {}),
    "ice": ((0.48, 0.55, 0.51), 0.29, {}),
    "red": ((0.68, 0.18, 0.10), 0.76, {}),
    "orange": ((0.97, 0.43, 0.095), 0.58, {}),
    "yellow": ((0.96, 0.70, 0.14), 0.59, {}),
    "green": ((0.45, 0.72, 0.10), 0.58, {}),
    "blue": ((0.13, 0.30, 0.69), 0.56, {}),
    "pink": ((0.73, 0.23, 0.33), 0.58, {}),
    "ceramic": ((0.52, 0.25, 0.15), 0.91, {}),
    "soil": ((0.16, 0.113, 0.076), 0.96, {}),
    "foliage": ((0.22, 0.34, 0.14), 0.91, {}),
    "foliage_light": ((0.36, 0.48, 0.19), 0.91, {}),
}


def tarp(frame, buckets):
    # Keep the lettering clear of the front hem and gather the slack cloth
    # farther down at the two corners.
    ties = (
        (-0.70, 2.33, 0.22), (-0.54, 2.55, 0.30), (-0.32, 2.58, 0.35),
        (-0.11, 2.52, 0.43), (0.16, 2.57, 0.35), (0.40, 2.61, 0.32),
        (0.73, 2.54, 0.45), (1.03, 2.60, 0.38), (1.37, 2.53, 0.31),
    )
    anchors = [tie[0] for tie in ties]
    rollover = 0.25

    def bezier(a, b, c, d, t):
        s = 1.0 - t
        return s ** 3 * a + 3.0 * s * s * t * b + 3.0 * s * t * t * c + t ** 3 * d

    def profile(u, v):
        x = anchors[0] + (anchors[-1] - anchors[0]) * u
        i = min(len(ties) - 2, bisect_right(anchors, x) - 1)
        x0, hem0, reach0 = ties[i]
        x1, hem1, reach1 = ties[i + 1]
        fraction = (x - x0) / (x1 - x0)
        eased = fraction * fraction * (3.0 - 2.0 * fraction)
        hem = hem0 + (hem1 - hem0) * eased + 0.005 * math.sin(53.0 * u)
        reach = reach0 + (reach1 - reach0) * eased
        lip = max(2.54, hem + 0.105)
        rear = 2.70 + 0.11 * math.sin(math.pi * u)
        if v < rollover:
            t = v / rollover
            height = bezier(hem, hem + 0.45 * (lip - hem), lip - 0.024, lip, t)
            depth = bezier(reach - 0.065, reach + 0.009, reach + 0.005, reach - 0.048, t)
        else:
            t = (v - rollover) / (1.0 - rollover)
            height = bezier(lip, lip + 0.072, rear + 0.025, rear, t)
            depth = bezier(reach - 0.048, reach - 0.207, -0.82, BACK - 0.09, t)
        # The cloth gathers into diagonal, low-amplitude folds that taper
        # toward the back fastening line.
        folds = (0.025 * math.sin(25.0 * u - 3.6 * v)
                 + 0.010 * math.sin(58.0 * u + 8.0 * v)) * math.sin(math.pi * v)
        return x, height + folds, depth + 0.50 * folds

    def canopy(u, v):
        return frame.p(*profile(u, v))

    def side_drape(u, v, side):
        x, height, depth = profile(1.0 if side > 0 else 0.0, u)
        edge = 0.08 + 0.92 * math.sin(math.pi * u) ** 0.70
        # Keep the Chapel shutter head clear and avoid draping across the hut.
        drop = (0.20 + 0.05 * math.sin(18.0 * u + side)) * edge
        reach = (0.085 if side > 0 else 0.035) * math.sin(0.86 * math.pi * v) * edge
        wrinkle = 0.024 * math.sin(31.0 * u - 2.7 * v) * edge * v
        return frame.p(x + side * (reach + wrinkle), height - drop * v ** 1.47,
                       depth + 0.022 * math.sin(19.0 * u + side) * v * edge)

    def rear_drape(u, v):
        x, height, depth = profile(u, 1.0)
        edge = 0.08 + 0.92 * math.sin(math.pi * u) ** 0.65
        depth -= (0.102 * math.sin(math.pi * v * 0.82) + 0.019 * math.sin(24.0 * u) * v) * edge
        return frame.p(x, height - (0.23 + 0.068 * math.sin(16.0 * u)) * edge * v ** 1.53, depth)

    cloth = buckets["tarp"]
    cloth_patch(cloth, canopy, 58, 24, (0.0, 0.0, 1.0), (3.3, 2.5))
    for side in (-1, 1):
        normal = tuple(side * component for component in frame.tb)
        cloth_patch(cloth, lambda u, v: side_drape(u, v, side), 24, 11, normal, (2.5, 0.72))
    cloth_patch(cloth, rear_drape, 58, 10, tuple(-component for component in frame.nb), (3.3, 0.58))
    # The patches share their sewn edges so the smooth normals continue from
    # the crown into the hanging wings. UV seams stay in the corner loops.
    welded = {}
    index_map = [welded.setdefault(point, len(welded)) for point in cloth.v]
    cloth.v = list(welded)
    cloth.f = [tuple(index_map[index] for index in face) for face in cloth.f]
    bar(frame, buckets["tie"], 1.29, 2.22, 1.11, 2.55, 0.28, width=0.008)
    bar(frame, buckets["tie"], -0.63, 2.23, -0.43, 2.56, 0.21, width=0.008)


def shutter_opening(frame, buckets, solid, wall_span, opening, *, movable=False):
    """Fit an independent shutter and its guides in a shallow shell reveal."""
    start, end = wall_span
    left, right = opening
    for material in (buckets["render"], solid):
        for a, b in ((start, left), (right, end)):
            frame.box(material, a, b, FLOOR, 2.62, -0.112, 0.0, BOX)
        frame.box(material, left, right, DOOR_HEAD, 2.62, -0.112, 0.0, BOX)
    for edge in (left, right):
        frame.box(buckets["frameblue"], edge - 0.023, edge + 0.023, FLOOR, DOOR_HEAD, -0.126, -0.020, BOX)
    roller_shutter(frame, buckets, left, right, DOOR_HEAD, SHUTTER_DEPTH, movable=movable)


def facade(frame, buckets, solid):
    trim, render = buckets["shutter_beam"], buckets["render"]
    for material in (buckets["base"], solid):
        frame.box(material, LEFT, RIGHT_EDGE, 0.018, FLOOR, BACK, 0.08, BOX)
    for material in (render, solid):
        frame.box(material, LEFT, LEFT + 0.112, FLOOR, 2.62, BACK, 0.0, BOX)
        frame.box(material, LEFT, RIGHT_EDGE, FLOOR, 2.62, BACK, BACK + 0.112, BOX)
    frame.box(buckets["shade"], LEFT, RIGHT_EDGE, 2.54, 2.62, BACK, 0.0, BOX)

    x, minus_z, _ = frame.p(RIGHT_EDGE, 0.0, 0.0)
    chapel = Frame((x, -minus_z), frame.n, frame.t)
    shutter_opening(frame, buckets, solid, (LEFT, RIGHT_EDGE), CROSS_SHUTTER_SPAN)
    shutter_opening(chapel, buckets, solid, (BACK, 0.0), CHAPEL_SHUTTER_SPAN, movable=True)
    # One corner pier anchors the two shutter assemblies around the return.
    frame.box(trim, RIGHT_EDGE - 0.129, RIGHT_EDGE + 0.012, FLOOR, 2.60, -0.125, 0.012, BOX)

    frame.box(buckets["sign"], -0.53, 1.18, 2.362, 2.565, 0.012, 0.046, BOX)
    write_sign(frame, buckets["ink"], "TONY STORES", 0.016, 2.407, 0.049, 1.01, 0.113)
    signs = json.loads(OUTLINES.read_text(encoding="utf-8"))
    if (signs["language"], signs["weight"], {key: sign["nfc"] for key, sign in signs["signs"].items()}) != (
        "mr", WEIGHT, LABELS
    ):
        raise ValueError("Regenerate Tony Stores' shaped Devanagari")
    for key, height in (("tony", 2.462), ("stores", 2.373)):
        write_outline(frame, buckets["redink"], signs["signs"][key], 0.82, height, 0.049, 0.48, 0.076)


def roller_shutter(frame, buckets, left, right, head, depth, *, movable):
    """Fit the housing and guide channels, with a fixed raised curtain where needed."""
    shutter, beam = buckets["shutter"], buckets["shutter_beam"]
    for a in (left, right):
        frame.box(beam, a - 0.021, a + 0.021, FLOOR + 0.015, head - 0.03,
                  depth - 0.026, depth + 0.021, BOX)
        frame.box(shutter, a - 0.009, a + 0.009, FLOOR + 0.02, head - 0.038,
                  depth + 0.020, depth + 0.024, "F")
    frame.box(beam, left - 0.025, right + 0.025, head - 0.014, head + 0.125,
              depth - 0.09, depth + 0.062, BOX)
    if movable:
        return
    frame.box(shutter, left + 0.014, right - 0.014, head - 0.139, head - 0.014,
              depth - 0.021, depth + 0.011, BOX)
    for index in range(4):
        y = head - 0.138 + index * 0.032
        frame.box(beam, left + 0.016, right - 0.016, y, y + 0.009,
                  depth + 0.010, depth + 0.019, "FTB")


def sales_counter(frame, buckets, solid):
    """Wrap the shared frontage corner with a service counter and clear end passages."""
    for left, right, back, front in COUNTER_ARMS:
        frame.box(solid, left, right, FLOOR, 1.00, back, front, BOX)
        frame.box(buckets["shade"], left + 0.012, right - 0.012, FLOOR, 0.232,
                  back + 0.021, front - 0.021, BOX)
        frame.box(buckets["counter"], left + 0.009, right - 0.009, 0.232, 0.956,
                  back + 0.009, front - 0.009, BOX)
        frame.box(buckets["counter_top"], left, right, 0.956, 1.00, back, front, BOX)
    for left, right in ((0.43, 0.63), (0.65, 0.85)):
        frame.box(buckets["iron"], left, right, 0.782, 0.925, -0.431, -0.409, BOX)
        center = (left + right) / 2
        frame.box(buckets["ice"], center - 0.045, center + 0.045, 0.838, 0.854, -0.444, -0.429, BOX)


def merchandise(frame, buckets, solid):
    # Shelves occupy the back wall. The return door and the central route
    # between the two shutters stay clear for walking.
    for material in (buckets["white"], solid):
        frame.box(material, -0.54, -0.19, FLOOR, 0.80, -1.55, -0.95, BOX)
    frame.box(buckets["ice"], -0.53, -0.20, 0.802, 0.822, -1.51, -0.98, BOX)
    frame.box(buckets["red"], -0.44, -0.28, 0.20, 0.57, -0.951, -0.947, "F")
    frame.box(buckets["counter"], -0.54, 1.13, FLOOR, 0.31, -1.70, -1.55, BOX)
    sales_counter(frame, buckets, solid)

    rng = random.Random(6086)
    packet_colors = ("blue", "orange", "green", "yellow", "red", "pink")
    for shelf in range(3):
        y = 0.49 + shelf * 0.38
        frame.box(buckets["shade"], -0.51, 1.14, y - 0.040, y, -1.70, -1.51, BOX)
        for i in range(13):
            center = -0.455 + i * 0.121
            width = rng.uniform(0.059, 0.102)
            height = rng.uniform(0.105, 0.208)
            tint = packet_colors[(i + shelf * 2) % len(packet_colors)]
            frame.box(buckets[tint], center, center + width, y, y + height, -1.669, -1.566, "FLRT")
            frame.quad(buckets["sign"], center + 0.010, center + width - 0.009,
                       y + height * 0.33, y + height * 0.60, -1.565)

    # Hanging packet strips sit behind the shutter guides in the Chapel reference.
    # Recess the two edge displays inside the shop and above the counter.
    for index, center in enumerate((-0.255, 0.845)):
        depth = -0.151
        frame.box(buckets["tie"], center - 0.002, center + 0.002, 1.82, 2.23, depth - 0.012, depth - 0.008, BOX)
        for packet in range(3):
            low = 1.83 + packet * 0.102
            half = (0.029, 0.033, 0.031)[packet]
            tint = packet_colors[(packet * 2 + index) % len(packet_colors)]
            frame.box(buckets[tint], center - half, center + half, low, low + 0.085,
                      depth - 0.016, depth + 0.003, BOX)
            frame.quad(buckets["sign"], center - half + 0.009, center + half - 0.009,
                       low + 0.042, low + 0.062, depth + 0.004)


def stone_edge(frame, stone):
    # CA04–05 show separate worn blocks on the existing raised shop apron.
    joints = (-1.04, -0.61, -0.26, 0.14, 0.53, 0.89, 1.21, 1.51)
    for i, (start, end) in enumerate(zip(joints, joints[1:])):
        a, b = start + 0.006, end - 0.007
        def point(s, y, d):
            return frame.p(s, y, 1.945 - 0.016 * s + d)

        toe = 0.032 + 0.003 * (i % 3)
        crown = FLOOR + 0.004 - 0.001 * (i % 2)
        stone.face((point(a, toe, 0.009), point(b, toe, 0.009),
                    point(b, crown - 0.022, 0.009), point(a, crown - 0.022, 0.009)), frame.nb)
        stone.face((point(a, crown - 0.022, 0.009), point(b, crown - 0.022, 0.009),
                    point(b, crown, -0.028), point(a, crown, -0.024)), (0.0, 0.0, 1.0))
        stone.face((point(a, crown, -0.024), point(b, crown, -0.028),
                    point(b, crown, -0.101), point(a, crown, -0.095)), (0.0, 0.0, 1.0))


def build(collection, scene=None, keep_out=None):
    """Build the small shop overlay while retaining the mapped junction surfaces."""
    frame = Frame(FRONT_CENTER, ALONG, ACROSS)
    buckets = {
        key: Bucket(f"V1_ChapelLane_Tony_{key}", M(f"chapel_lane_tony_{key}", color, roughness, **kwargs), 0.85)
        for key, (color, roughness, kwargs) in PALETTE.items()
    }
    solid = Bucket("V1_ChapelLane_Tony_Solids", buckets["iron"].mat)
    facade(frame, buckets, solid)
    tarp(frame, buckets)
    merchandise(frame, buckets, solid)
    curb_tangent = (-CURB_NORMAL[1], CURB_NORMAL[0])
    stone_edge(Frame(CURB_CENTER, curb_tangent, CURB_NORMAL), buckets["curb"])

    planter(frame, buckets, -0.52, 0.19, 0.115, 1.13, False)
    for key in ("ceramic", "soil", "foliage", "foliage_light"):
        buckets[key].v = [(x, y, z + FLOOR - 0.045) for x, y, z in buckets[key].v]

    objects = []
    for bucket in (*buckets.values(), solid):
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = bucket.name
        if bucket is buckets["tarp"]:
            smooth_cloth(obj)
        obj["bandra_section"] = "collision" if bucket is solid else "architecture"
        if bucket is solid:
            obj["bandra_collision"] = True
        objects.append(obj)
    return objects
