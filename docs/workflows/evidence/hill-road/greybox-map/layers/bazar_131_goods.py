"""Fit the household-goods displays seen at the November 2024 Bazar frontage."""

import math

import numpy as np
from shapely.geometry import LineString, MultiPoint

from L2_facades import Bucket, M
from bazar_131_variety import member
from ranwar_junction_shop_signs import street_frame


POPULAR = 792086713
KAPASI = 356425952
DISPLAY_EDGES = {
    POPULAR: ((149.69, -510.90), (150.14, -506.12)),
    KAPASI: ((150.28, -505.86), (151.19, -493.80)),
}
DOORWAYS = {
    POPULAR: ((149.91, -508.51), 1.00),
    KAPASI: ((150.74, -499.83), 1.80),
}
UP = (0.0, 0.0, 1.0)


def tub(frame, bucket, a, d, bottom, radius, height):
    """Open, tapered moulding with a thick rolled lip and a recessed inside."""
    contour = ((0.69, 0.0), (1.0, 0.86), (1.02, 1.0), (0.88, 1.0), (0.66, 0.14))
    rings = [[frame.p(a + radius * scale * math.cos(math.tau * i / 12), bottom + h * height,
                     d + radius * scale * math.sin(math.tau * i / 12)) for i in range(12)]
             for scale, h in contour]
    for layer, (low, high) in enumerate(zip(rings, rings[1:])):
        for i in range(12):
            next_i = (i + 1) % 12
            angle = math.tau * (i + 0.5) / 12
            radial = tuple(math.cos(angle) * x + math.sin(angle) * z
                           for x, z in zip(frame.tb, frame.nb, strict=True))
            normal = UP if layer == 2 else tuple(-x for x in radial) if layer == 3 else radial
            bucket.face([low[i], low[next_i], high[next_i], high[i]], normal)
    bucket.face(rings[-1], UP)


def stack(frame, models, sequence, a, d, y, radius, height=0.11):
    for index, color in enumerate(sequence):
        tub(frame, models[color], a, d, y + 0.038 * index, radius - 0.002 * index, height)


def wire_basket(frame, metal, a, y, width, depth):
    back, front = 0.062, 0.062 + depth
    left, right = a - width * 0.5, a + width * 0.5
    for h, inset in ((y, 0.018), (y + 0.052, 0.012), (y + 0.106, 0.006), (y + 0.154, 0.0)):
        corners = [(left + inset, back), (right - inset, back),
                   (right - inset, front - inset), (left + inset, front - inset)]
        for p, q in zip(corners, corners[1:] + corners[:1]):
            member(metal, frame.p(p[0], h, p[1]), frame.p(q[0], h, q[1]), 0.0041, sides=5)
    for i in range(7):
        at = left + 0.020 + (width - 0.04) * i / 6
        member(metal, frame.p(at, y, back), frame.p(at, y, front - 0.018), 0.0036, sides=5)
        member(metal, frame.p(at, y, front - 0.018), frame.p(at, y + 0.154, front), 0.0038, sides=5)


def popular_display(frame, models):
    # Shelves are screwed into the sides of the existing opening. Its live
    # approach is on the deeper side of this display, around station 2.4 m.
    steel, shelf = models["rack"], models["rack_board"]
    for a in (3.23, 3.88):
        frame.box(steel, a, a + 0.019, 0.22, 1.82, -0.025, 0.048, faces="FKLRTB")
        for y in (0.25, 0.71, 1.25):
            frame.box(steel, a, a + 0.035, y - 0.06, y, -0.035, 0.295, faces="FKLRTB")
    for y in (0.25, 0.71, 1.25):
        frame.box(shelf, 3.24, 3.89, y, y + 0.028, 0.030, 0.305, faces="FKLRTB")

    stack(frame, models, ("blue", "green", "pink", "blue", "lime"), 3.39, 0.172, 0.278, 0.112)
    stack(frame, models, ("pink", "blue", "green", "cream"), 3.67, 0.178, 0.278, 0.103)
    stack(frame, models, ("cream", "blue", "cream", "pink"), 3.40, 0.158, 0.738, 0.096, 0.128)
    stack(frame, models, ("orange", "pink"), 3.67, 0.164, 0.738, 0.102, 0.167)
    wire_basket(frame, models["wire"], 3.53, 1.281, 0.456, 0.201)
    wire_basket(frame, models["wire"], 3.53, 1.575, 0.390, 0.203)
    for a in (3.35, 3.72):
        frame.box(steel, a - 0.014, a + 0.014, 1.557, 1.580, -0.023, 0.136)

    # Upright handled goods held in a wall rail rather than loose in the lane.
    for y in (0.31, 1.19):
        frame.box(steel, 4.03, 4.42, y, y + 0.03, -0.034, 0.136, faces="FKLRTB")
    for i, color in enumerate(("blue", "green", "pink", "orange", "lime", "blue")):
        a = 4.06 + i * 0.057
        member(models[color], frame.p(a, 0.29, 0.102), frame.p(a + 0.021, 1.38 + (i % 3) * 0.17, 0.084),
               0.012, sides=5)


def kapasi_display(frame, models):
    # The Mahalaxmi end of the next bay has less room than Popular Stores.
    # Use a shallow wall-mounted rack with straps behind the wirework.
    for a in (0.20, 0.87):
        frame.box(models["rack"], a - 0.015, a + 0.015, 0.95, 1.78, -0.027, 0.055)
    for a in (0.38, 0.73):
        wire_basket(frame, models["wire"], a, 1.09, 0.275, 0.064)
        frame.box(models["rack"], a - 0.119, a + 0.119, 1.071, 1.092, -0.02, 0.10)
    for i, color in enumerate(("orange", "green", "blue", "pink", "lime")):
        a = 0.29 + 0.105 * i
        frame.box(models[color], a - 0.028, a + 0.028, 1.10, 1.25 + 0.02 * (i % 3), 0.053, 0.122)


def build(collection, scene, keep_out):
    road = next(road for road in scene["road_lines"] if road["name"] == "Bazar Road")
    centerline = LineString(road["xz"])
    palette = {
        "rack": (0.255, 0.238, 0.205), "rack_board": (0.379, 0.311, 0.235), "wire": (0.48, 0.46, 0.42),
        "blue": (0.166, 0.351, 0.520), "green": (0.185, 0.432, 0.286), "pink": (0.553, 0.245, 0.334),
        "orange": (0.564, 0.281, 0.126), "lime": (0.565, 0.510, 0.200), "cream": (0.68, 0.624, 0.526),
    }
    models = {name: Bucket(f"Bazar131Goods_{name}", M(f"bazar_131_goods_{name}", color, 0.72))
              for name, color in palette.items()}
    properties = {site["way"]: site for site in scene["buildings"] if site["way"] in DISPLAY_EDGES}
    for way, append in ((POPULAR, popular_display), (KAPASI, kapasi_display)):
        edge = DISPLAY_EDGES[way]
        frame, _ = street_frame(properties[way], edge, (146.7, edge[0][1]))
        before = {name: len(bucket.v) for name, bucket in models.items()}
        append(frame, models)
        footprint = np.array([(x, -y) for name, bucket in models.items()
                              for x, y, _ in bucket.v[before[name]:]])
        hull = MultiPoint(footprint).convex_hull
        anchor, width = DOORWAYS[way]
        door = np.array(anchor)
        outward = np.array(frame.n)
        entry = LineString([door - 0.09 * outward, door + 0.84 * outward]).buffer(
            width * 0.5 + 0.16, cap_style="flat")
        if keep_out.mask(footprint).any() or hull.distance(centerline) < road["w"] * 0.5 + 0.09:
            raise ValueError(f"The Bazar goods display at {way} crosses the protected carriageway.")
        if hull.intersects(entry):
            raise ValueError(f"The Bazar goods display at {way} crosses its documented doorway.")

    result = []
    for bucket in models.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{bucket.name}"
            obj["bandra_section"] = "props"
            result.append(obj)
    return result
