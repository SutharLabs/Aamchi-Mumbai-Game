"""Photo-fitted details on the cream shop side of 131 Bazar Road."""

import math

import numpy as np

from bandra_studio import write_sign
from L2_facades import Bucket, M, PLA, WEA, area, ring_of
from ranwar_junction_shop_signs import street_frame
from waroda_junction_context import tarp
from waroda_junction_frontage import frames


STAIR_WAY = 792086713
STAIR_EDGE = ((150.14, -506.12), (149.69, -510.90))
STAIR_ENTRY = (149.91, -508.51)
STAIR_CLEAR_HALF = 0.68
KAPASI_WAY = 356425952
KAPASI_EDGE = ((151.19, -493.8), (150.28, -505.86))
KAPASI_END_FRACTION = 0.295
ROAD_SAMPLE = (147.46, -507.51)
STAIR_ROOF = 8.93


def _placement(buildings):
    index = {item["way"]: item for item in buildings}
    stair = index[STAIR_WAY]
    facade, span = street_frame(stair, STAIR_EDGE, ROAD_SAMPLE)
    neighbor, neighbor_span = street_frame(index[KAPASI_WAY], KAPASI_EDGE, ROAD_SAMPLE)
    center = sum((p - o) * t for p, o, t in zip(STAIR_ENTRY, facade.o, facade.t, strict=True))
    if not 4.7 < span < 4.9 or not 2.26 < center < 2.53 or not 11.9 < neighbor_span < 12.3:
        raise ValueError("Review the 131 Bazar cream row after changing its frontage fit.")
    return stair, facade, span, center, neighbor, neighbor_span * KAPASI_END_FRACTION


def facade_mask(buildings):
    """Retire stock balcony plates and hoods behind the fitted upper elevations."""
    _, facade, span, _, neighbor, neighbor_span = _placement(buildings)

    def mask(vertices_xz, heights):
        centers = vertices_xz.mean(axis=1)
        mid = heights.mean(axis=1)
        result = np.zeros(len(centers), dtype=bool)
        for frame, finish in ((facade, span), (neighbor, neighbor_span)):
            delta = centers - frame.o
            along, normal = delta @ frame.t, delta @ frame.n
            result |= ((mid >= 2.90) & (mid <= 9.35) & (normal >= -0.18) & (normal <= 0.89)
                       & (along >= -0.062) & (along <= finish + 0.06))
        return result

    return mask


def _materials():
    finishes = {
        "cream": ((0.78, 0.725, 0.594), 0.91, PLA),
        "sill": ((0.58, 0.511, 0.393), 0.91, WEA),
        "shade": ((0.18, 0.146, 0.12), 0.92, {}),
        "glass": ((0.145, 0.20, 0.20), 0.49, {}),
        "paint": ((0.90, 0.858, 0.756), 0.89, WEA),
        "red": ((0.55, 0.12, 0.105), 0.79, {}),
        "green": ((0.24, 0.39, 0.23), 0.83, {}),
        "blue_ink": ((0.115, 0.244, 0.29), 0.79, {}),
        "jali": ((0.49, 0.197, 0.152), 0.9, WEA),
        "jali_inner": ((0.282, 0.098, 0.075), 0.93, {}),
        "duct": ((0.62, 0.635, 0.589), 0.82, WEA),
        "metal": ((0.23, 0.224, 0.195), 0.83, WEA),
        "shutter": ((0.585, 0.533, 0.435), 0.87, WEA),
        "shutter_crease": ((0.355, 0.311, 0.249), 0.91, WEA),
        "ridge": ((0.681, 0.617, 0.511), 0.82, WEA),
        "galvanized": ((0.484, 0.479, 0.431), 0.68, WEA),
        "brass": ((0.522, 0.399, 0.208), 0.55, {}),
        "folding_grille": ((0.343, 0.145, 0.115), 0.83, WEA),
        "shop_teal": ((0.166, 0.322, 0.319), 0.82, WEA),
        "shop_blue": ((0.201, 0.295, 0.370), 0.80, WEA),
        "shop_glass": ((0.204, 0.292, 0.311), 0.39, {}),
        "glass_edge": ((0.279, 0.373, 0.373), 0.46, {}),
        "stair_stone": ((0.610, 0.522, 0.403), 0.93, PLA),
        "stair_joint": ((0.427, 0.358, 0.266), 0.94, PLA),
        "blue": ((0.147, 0.328, 0.493), 0.87, WEA),
        "blue_fold": ((0.091, 0.23, 0.384), 0.92, WEA),
    }
    return {
        key: Bucket(f"Bazar131East_{key}", M(f"bazar131_east_{key}", color, roughness, **maps))
        for key, (color, roughness, maps) in finishes.items()
    }


def _board(frame, mats, a, b, text, ink, *, secondary=None, y=2.5, height=0.43, backing="paint"):
    width = b - a
    center = (a + b) * 0.5
    frame.box(mats["metal"], a, b, y, y + height, 0.05, 0.119)
    frame.quad(mats[backing], a + 0.024, b - 0.024, y + 0.023, y + height - 0.02, 0.124)
    write_sign(frame, mats[ink], text, center, y + (0.15 if secondary else 0.115),
               0.129, width - 0.12, 0.176 if secondary else 0.19)
    if secondary:
        write_sign(frame, mats["blue_ink"], secondary, center, y + 0.058, 0.13, width - 0.14, 0.074)


def _chai_shutter(frame, mats, a, b):
    # Rolled laths seat in two steel channels, with wear concentrated at the folds.
    face_a, face_b = a + 0.036, b - 0.036
    profile = ((0.0, 0.042, "shutter_crease"), (0.014, 0.065, "ridge"),
               (0.038, 0.068, "shutter"), (0.074, 0.052, "shutter"), (0.08, 0.042, "shutter"))
    for i in range(26):
        y = 0.25 + i * 0.08
        for (lower, back, key), (upper, front, _) in zip(profile, profile[1:]):
            mats[key].face([frame.p(face_a, y + lower, back), frame.p(face_b, y + lower, back),
                            frame.p(face_b, y + upper, front), frame.p(face_a, y + upper, front)], frame.nb)
    for x in (a, b):
        frame.box(mats["shutter_crease"], x - 0.027, x + 0.044, 0.18, 2.4, 0.009, 0.056)
        frame.box(mats["galvanized"], x - 0.015, x + 0.033, 0.182, 2.388, 0.055, 0.076, faces="FLRT")
    frame.box(mats["galvanized"], a - 0.023, b + 0.036, 2.33, 2.437, 0.014, 0.084)
    frame.box(mats["shutter_crease"], face_a, face_b, 0.174, 0.25, 0.033, 0.073)
    x = 0.5 * (a + b)
    frame.box(mats["metal"], x - 0.053, x + 0.053, 0.221, 0.291, 0.068, 0.081)
    frame.box(mats["brass"], x - 0.022, x + 0.023, 0.213, 0.249, 0.08, 0.101)


def _stair_surround(frame, mats, center):
    # The side entrance owns the leaf. Put the masonry arch above its jamb.
    spring = 2.33
    for sign in (-1, 1):
        a, b = sorted((center + sign * 0.545, center + sign * 0.676))
        frame.box(mats["stair_stone"], a, b, 0.198, spring, 0.022, 0.113, faces="FLRT")
        for height in (0.64, 1.145, 1.686, 2.16):
            frame.quad(mats["stair_joint"], a + 0.008, b - 0.007, height, height + 0.007, 0.114)

    def segment(angle, radius, rise):
        return center + radius * math.cos(angle), spring + rise * math.sin(angle)

    for i in range(13):
        low, high = i * math.pi / 13, (i + 1) * math.pi / 13
        inner_low, inner_high = segment(low, 0.545, 0.109), segment(high, 0.545, 0.109)
        ext_low, ext_high = segment(low, 0.676, 0.178), segment(high, 0.676, 0.178)
        stone = mats["stair_joint"] if i in (0, 6, 12) else mats["stair_stone"]
        frame.prism(stone, (inner_low, ext_low, ext_high, inner_high), 0.022, 0.113)
        mats["shade"].face([frame.p(*inner_low, 0.106), frame.p(*inner_high, 0.106),
                            frame.p(center, spring, 0.106)], frame.nb)


def _display(frame, mats, a, b):
    # Make a shadowed backdrop for the separate product racks, flush to the old bay.
    frame.quad(mats["shade"], a, b, 0.21, 2.42, 0.027)
    frame.box(mats["sill"], a, b, 0.126, 0.21, -0.02, 0.085, faces="FLRT")


def _popular_open_front(frame, mats, a, b):
    _display(frame, mats, a, b)
    for x in (a + 0.035, b - 0.035):
        frame.box(mats["folding_grille"], x - 0.026, x + 0.026, 0.207, 2.408, 0.015, 0.072)
    frame.box(mats["metal"], a, b, 2.331, 2.407, 0.023, 0.081, faces="FTB")

    # Park the compressed scissor grille at the far jamb outside the display racks.
    left, right = b - 0.169, b - 0.057
    gate = mats["folding_grille"]
    for x in (left, (left + right) * 0.5, right):
        frame.box(gate, x - 0.009, x + 0.009, 0.248, 2.331, 0.038, 0.082)
    for level in range(8):
        y = 0.264 + 0.247 * level
        for x0, x1, depth in ((left, right, 0.073), (right, left, 0.081)):
            frame.prism(gate, ((x0, y), (x1, y + 0.196), (x1, y + 0.211), (x0, y + 0.015)),
                        depth, depth + 0.007)
    frame.box(mats["galvanized"], left - 0.009, left + 0.047, 1.041, 1.08, 0.084, 0.099)


def _mahalaxmi_open_front(frame, mats, a, b):
    _display(frame, mats, a, b)
    for x in (a + 0.034, b - 0.034):
        frame.box(mats["shop_teal"], x - 0.027, x + 0.027, 0.205, 2.442, 0.016, 0.078)
    # The short raised shutter keeps the shadowed goods bay visible underneath.
    frame.box(mats["metal"], a + 0.048, b - 0.048, 2.159, 2.392, 0.021, 0.063)
    for level in (2.167, 2.224, 2.283, 2.342):
        frame.box(mats["galvanized"], a + 0.049, b - 0.049, level, level + 0.046, 0.057, 0.074,
                  faces="FTB")
    frame.box(mats["metal"], a + 0.044, b - 0.044, 2.143, 2.17, 0.055, 0.085)
    center = 0.5 * (a + b)
    frame.box(mats["metal"], center - 0.026, center + 0.026, 2.107, 2.146, 0.060, 0.075)


def _soloman_glazed_front(frame, mats, a, b):
    _display(frame, mats, a, b)
    center = 0.5 * (a + b)
    for x in (a + 0.03, center - 0.023, center + 0.023, b - 0.03):
        frame.box(mats["shop_blue"], x - 0.016, x + 0.016, 0.212, 2.43, 0.027, 0.077)
    for y in (0.219, 0.615, 2.157, 2.386):
        frame.box(mats["shop_blue"], a + 0.024, b - 0.024, y, y + 0.038, 0.027, 0.077)
    for left, right in ((a + 0.055, center - 0.045), (center + 0.045, b - 0.055)):
        frame.quad(mats["shop_blue"], left, right, 0.257, 0.615, 0.054)
        frame.quad(mats["shop_glass"], left, right, 0.651, 2.157, 0.051)
        frame.quad(mats["glass_edge"], left, left + 0.020, 0.651, 2.157, 0.052)
    for x in (center - 0.089, center + 0.089):
        for y in (0.963, 1.116):
            frame.box(mats["galvanized"], x - 0.012, x + 0.012, y, y + 0.02, 0.050, 0.069)
        frame.box(mats["galvanized"], x - 0.011, x + 0.011, 0.973, 1.124, 0.060, 0.077)


def _hood(frame, mats, a, b, y, projection):
    rear = -0.026
    low = y - 0.055
    count = max(2, round((b - a) / 0.058))
    for i in range(count):
        x0, x1 = a + (b - a) * i / count, a + (b - a) * (i + 1) / count
        h0 = 0.022 if i % 2 == 0 else 0.0
        h1 = 0.022 - h0
        mats["metal"].face([frame.p(x0, y + h0, rear), frame.p(x1, y + h1, rear),
                            frame.p(x1, low + h1, projection), frame.p(x0, low + h0, projection)], (0, 0, 1))
    for x in (a + 0.065, b - 0.065):
        frame.box(mats["metal"], x - 0.012, x + 0.012, low - 0.075, low + 0.006, 0.015, projection,
                  faces="FBLR")


def _jali(frame, mats, a, b, y):
    # Lacy clay blocks have open centers and a shadowed plane well behind the inserts.
    frame.quad(mats["shade"], a, b, y, y + 0.45, 0.019)
    height = 0.112
    columns = 10
    pitch = (b - a) / columns
    segments = 8
    for row in range(4):
        for col in range(columns):
            cx = a + (col + 0.5) * pitch
            cy = y + (row + 0.5) * height

            def ring(i, inner, d):
                angle = i * math.tau / segments
                grow = 0.315 if inner else 0.493
                return frame.p(cx + pitch * grow * math.cos(angle), cy + height * grow * math.sin(angle), d)

            for i in range(segments):
                nxt = (i + 1) % segments
                mats["jali"].face([ring(i, False, 0.09), ring(nxt, False, 0.09), ring(nxt, True, 0.09),
                                   ring(i, True, 0.09)], frame.nb)
                mid = (i + 0.5) * math.tau / segments
                normal = (-math.cos(mid) * frame.t[0], math.cos(mid) * frame.t[1], -math.sin(mid))
                mats["jali_inner"].face([ring(i, True, 0.09), ring(nxt, True, 0.09), ring(nxt, True, 0.055),
                                         ring(i, True, 0.055)], normal)
    for h in (y - 0.02, y + 0.446):
        frame.box(mats["sill"], a - 0.039, b + 0.038, h, h + 0.036, 0.018, 0.107, faces="FTB")


def _cage(frame, mats, a, b, sill, head, depth):
    frame.quad(mats["glass"], a, b, sill + 0.031, head - 0.037, 0.033)
    frame.box(mats["sill"], a - 0.05, b + 0.05, sill - 0.09, sill, -0.026, depth + 0.04, faces="FLRTB")
    for i in range(9):
        h = sill + (head - sill) * i / 8
        frame.box(mats["metal"], a, b, h, h + 0.01, depth - 0.012, depth + 0.014, faces="F")
        for x in (a, b):
            frame.box(mats["metal"], x - 0.006, x + 0.006, h, h + 0.01, 0.028, depth, faces="LR")
    for i in range(11):
        x = a + (b - a) * i / 10
        frame.box(mats["metal"], x - 0.006, x + 0.006, sill, head, depth - 0.008, depth + 0.009, faces="F")


def _air_conditioner(frame, mats, x, y):
    frame.box(mats["duct"], x - 0.26, x + 0.26, y, y + 0.37, 0.053, 0.287)
    frame.box(mats["metal"], x - 0.3, x + 0.3, y - 0.03, y, 0.028, 0.31, faces="FLRTB")
    for i in range(8):
        delta = (i - 3.5) * 0.03
        half = math.sqrt(0.135 ** 2 - delta ** 2)
        frame.quad(mats["metal"], x - half, x + half, y + 0.18 + delta, y + 0.186 + delta, 0.29)


def _stair_block(stair, facade, span, center, mats):
    post_a = center - STAIR_CLEAR_HALF
    post_b = center + STAIR_CLEAR_HALF
    for x in (0.074, post_a - 0.041, post_b + 0.041, span - 0.076):
        facade.box(mats["cream"], x - 0.038, x + 0.038, 0.25, 2.44, -0.036, 0.047, faces="FLRT")
    _chai_shutter(facade, mats, 0.142, post_a - 0.099)
    _stair_surround(facade, mats, center)
    _popular_open_front(facade, mats, post_b + 0.085, span - 0.128)
    _board(facade, mats, 0.13, post_a - 0.023, "CHAI STATION", "red", secondary="& CAFE")
    _board(facade, mats, post_b + 0.025, span - 0.074, "POPULAR STORES", "red", secondary="HOME AND KITCHEN")
    _board(facade, mats, post_b + 0.08, span - 0.099, "PRESTIGE", "paint", y=3.39,
           height=0.52, backing="red")
    _hood(facade, mats, 0.087, post_a - 0.033, 2.99, 0.24)
    _hood(facade, mats, post_b + 0.005, span - 0.027, 3.01, 0.26)
    _hood(facade, mats, post_a + 0.052, post_b - 0.053, 2.55, 0.17)
    facade.quad(mats["cream"], 0.014, span - 0.014, 2.942, STAIR_ROOF - 0.018, 0.017)
    for x in (post_a + 0.072, post_b - 0.072):
        facade.box(mats["cream"], x - 0.063, x + 0.063, 3.074, STAIR_ROOF - 0.064,
                   -0.016, 0.105, faces="FLRTB")
    for y in (3.22, 4.19, 5.31, 6.48, 7.65):
        _jali(facade, mats, post_a + 0.144, post_b - 0.144, y)
    for x in (0.56, 1.17):
        _air_conditioner(facade, mats, x, 3.008)
    for a, b in ((0.17, post_a - 0.14), (post_b + 0.148, span - 0.14)):
        for y, head in ((4.01, 5.43), (6.48, 7.96)):
            _cage(facade, mats, a, b, y, head, 0.36 if y > 6 else 0.32)
        _hood(facade, mats, a - 0.038, b + 0.039, 8.87, 0.54)
        tarp(facade, mats["blue"], mats["blue_fold"], a - 0.023, b + 0.04, 7.32, 8.85, stand_off=0.452)

    # The mapped footprint determines the continuous upper returns over the retained shell.
    ring = ring_of(stair)
    if area(ring) < 0:
        ring.reverse()
    for edge, length in frames(ring):
        if abs(edge.n[0] - facade.n[0]) + abs(edge.n[1] - facade.n[1]) > 0.01:
            edge.quad(mats["cream"], 0.0, length, stair["h"] - 0.01, STAIR_ROOF, 0.0)
    return ring


def _kapasi_end(neighbor, span, mats):
    neighbor.quad(mats["cream"], 0.01, span, 2.94, 8.99, 0.023)
    shops = ((0.07, 1.83, "MAHALAXMI", "STEEL & APPLIANCES", "red", _mahalaxmi_open_front),
             (1.87, span - 0.032, "SOLOMAN", "STORES", "green", _soloman_glazed_front))
    for a, b, text, second, ink, front in shops:
        _board(neighbor, mats, a, b, text, ink, secondary=second)
        front(neighbor, mats, a + 0.031, b - 0.027)
        _cage(neighbor, mats, a + 0.112, b - 0.112, 3.35, 4.83, 0.46)
        _cage(neighbor, mats, a + 0.13, b - 0.14, 5.98, 7.52, 0.39)
        _hood(neighbor, mats, a - 0.027, b + 0.026, 8.95, 0.57)
        tarp(neighbor, mats["blue"], mats["blue_fold"], a, b, 7.08, 8.94, stand_off=0.461)
    _hood(neighbor, mats, 0.05, span - 0.018, 2.97, 0.29)


def build(collection, scene, keep_out):
    from solid_architecture import footprint_volume

    stair, facade, span, center, neighbor, neighbor_span = _placement(scene["buildings"])
    mats = _materials()
    roof_ring = _stair_block(stair, facade, span, center, mats)
    _kapasi_end(neighbor, neighbor_span, mats)

    result = []
    for bucket in mats.values():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "architecture"
        obj["clip_to_frontage"] = True
        result.append(obj)
    result.append(footprint_volume(collection, "V1_Bazar131_StairRoof", roof_ring, STAIR_ROOF - 0.15, STAIR_ROOF,
                                   mats["metal"].mat))
    return result
