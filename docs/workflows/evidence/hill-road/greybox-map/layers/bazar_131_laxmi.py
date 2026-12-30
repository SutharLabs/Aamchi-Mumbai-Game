"""Photo-fitted Shree Laxmi frontage at the 131 Bazar Road panorama."""

from collections import Counter
import math

import numpy as np

from L2_facades import Bucket, M, PLA, WEA
from bandra_studio import write_sign
from bazar_opening_hoarding import round_member
from ranwar_junction_shop_signs import street_frame


WAY = 1422164507
FRONT = ((145.19, -503.45), (146.33, -495.65))
STREET = (148.88, -500.0)
ENTRY = (145.49, -501.40)
ENTRY_WIDTH = 1.10


def facade_mask(vertices_xz, heights):
    """Retire stock upper glazing and hoods only on the photographed wall."""
    start, end = np.asarray(FRONT)
    length = math.dist(start, end)
    tangent = (end - start) / length
    toward_street = np.asarray((tangent[1], -tangent[0]))
    relative = vertices_xz.mean(axis=1) - start
    station = relative @ tangent
    depth = relative @ toward_street
    return ((station > -0.035) & (station < length + 0.035) & (depth > -0.17)
            & (depth < 0.72) & (heights.mean(axis=1) >= 3.08) & (heights.mean(axis=1) <= 6.20))


def finishes():
    palette = {
        "plaster": ((0.674, 0.541, 0.376), 0.95, WEA),
        "board": ((0.872, 0.814, 0.679), 0.86, PLA),
        "cream": ((0.956, 0.911, 0.789), 0.79, {}),
        "gold": ((0.909, 0.705, 0.086), 0.78, {}),
        "badge": ((0.138, 0.179, 0.325), 0.86, {}),
        "soffit": ((0.363, 0.288, 0.205), 0.89, PLA),
        "trim": ((0.358, 0.158, 0.119), 0.83, WEA),
        "plinth": ((0.321, 0.292, 0.254), 0.93, PLA),
        "iron": ((0.275, 0.217, 0.182), 0.86, {}),
        "rail": ((0.55, 0.48, 0.385), 0.42, {"metal": 0.78}),
        "portal": ((0.294, 0.110, 0.081), 0.84, WEA),
        "pier": ((0.52, 0.227, 0.099), 0.86, WEA),
        "infill": ((0.785, 0.752, 0.588), 0.91, PLA),
        "infill_dark": ((0.36, 0.188, 0.134), 0.91, WEA),
        "hessian": ((0.487, 0.403, 0.331), 0.94, WEA),
        "hessian_fold": ((0.395, 0.316, 0.254), 0.96, WEA),
        "recess": ((0.154, 0.132, 0.122), 0.94, {}),
        "glass": ((0.222, 0.249, 0.234), 0.55, {}),
        "tarp": ((0.114, 0.325, 0.484), 0.93, WEA),
        "fold": ((0.080, 0.229, 0.356), 0.94, WEA),
        "cord": ((0.479, 0.399, 0.255), 0.94, {}),
    }
    return {key: Bucket(f"Bazar131_Laxmi_{key}", M(f"bazar_131_laxmi_{key}", color, roughness, **maps))
            for key, (color, roughness, maps) in palette.items()}


def raised_sign(frame, material, label, center, bottom, width, height, depth, relief):
    """Return the scaled lettering its edge thickness, including counters."""
    first_face = len(material.f)
    write_sign(frame, material, label, center, bottom, depth + relief, width, height)
    edges = Counter()
    directions = {}
    for face in material.f[first_face:]:
        for i, j in zip(face, face[1:] + face[:1]):
            a, b = (tuple(round(value, 7) for value in material.v[k]) for k in (i, j))
            if a != b:
                key = tuple(sorted((a, b)))
                edges[key] += 1
                directions[key] = (a, b)
    for key, count in edges.items():
        if count == 1:
            a, b = directions[key]
            back_a = tuple(p - relief * axis for p, axis in zip(a, frame.nb))
            back_b = tuple(p - relief * axis for p, axis in zip(b, frame.nb))
            normal = np.cross(np.asarray(a) - b, np.asarray(back_a) - b)
            material.face([b, a, back_a, back_b], tuple(normal / np.linalg.norm(normal)))


def barred_ground_bay(frame, model, start, end, panel):
    portal, iron = model["portal"], model["iron"]
    inside_left, inside_right = start + 0.061, end - 0.061
    frame.quad(model["recess"], start, end, 0.09, 2.46, 0.025)
    frame.box(portal, start, end, 2.21, 2.46, 0.021, 0.096)
    for a, b in ((start, inside_left), (inside_right, end)):
        frame.box(portal, a, b, 0.095, 2.23, 0.020, 0.101)
    frame.box(model[panel], inside_left, inside_right, 0.13, 1.035, 0.035, 0.075)
    for y in (0.13, 1.035, 1.398):
        frame.box(portal, inside_left, inside_right, y - 0.014, y + 0.014, 0.043, 0.091)

    columns = math.ceil((inside_right - inside_left) / 0.073)
    for index in range(1, columns):
        a = inside_left + (inside_right - inside_left) * index / columns
        frame.box(iron, a - 0.007, a + 0.007, 1.052, 1.404, 0.063, 0.084)
    for y in (1.45, 1.72, 1.99):
        round_member(model["rail"], frame, (inside_left, y, 0.091),
                     (inside_right, y, 0.091), 0.018)


def covered_display(frame, model, left, right):
    frame.quad(model["recess"], left, right, 0.12, 2.43, 0.030)
    frame.box(model["portal"], left, right, 2.35, 2.44, 0.021, 0.091)
    for x in (left + 0.025, right - 0.025):
        frame.box(model["portal"], x - 0.025, x + 0.025, 0.12, 2.36, 0.018, 0.092)
    start, end = left + 0.061, right - 0.052
    for depth, height in ((0.043, 0.754), (0.087, 0.635)):
        round_member(model["iron"], frame, (start, height, depth), (end, height, depth), 0.011)
    for index in range(13):
        x = start + (end - start) * index / 12
        round_member(model["iron"], frame, (x, 0.754, 0.043), (x, 0.635, 0.087), 0.008)
    for x in (start + 0.045, end - 0.045):
        round_member(model["iron"], frame, (x, 0.44, 0.036), (x, 0.64, 0.084), 0.010)

    def cloth_point(u, v):
        top = 2.35 - 0.16 * math.sin(math.pi * u) + 0.025 * math.sin(9 * math.pi * u)
        hem = 0.93 + 0.20 * u + 0.11 * math.sin(3 * math.pi * u) + 0.035 * math.sin(15 * math.pi * u)
        depth = 0.061 + 0.022 * (1 - v) + 0.008 * math.sin(9 * math.pi * u + v)
        return frame.p(start + (end - start) * u + (v - 1) * 0.035, hem + (top - hem) * v, depth)

    for column in range(12):
        a, b = column / 12, (column + 1) / 12
        cloth = model["hessian_fold"] if column in (2, 7, 10) else model["hessian"]
        for row in range(8):
            if (column, row) in ((1, 7), (8, 7), (9, 6), (10, 0)):
                continue
            lo, hi = row / 8, (row + 1) / 8
            cloth.face([cloth_point(a, lo), cloth_point(b, lo), cloth_point(b, hi), cloth_point(a, hi)], frame.nb)
    for u in (0.03, 0.38, 0.72, 0.97):
        x = start + (end - start) * u
        round_member(model["cord"], frame, (x, 2.40, 0.076), (x, 2.28, 0.074), 0.007)


def cage_window(frame, model, a, b, base, top, projection):
    iron = model["iron"]
    frame.quad(model["recess"], a, b, base, top, 0.026)
    frame.quad(model["glass"], a + 0.085, b - 0.085, base + 0.103, top - 0.085, 0.034)
    for x in (a + 0.04, (a + b) * 0.5, b - 0.04):
        frame.box(model["trim"], x - 0.033, x + 0.033, base + 0.075, top - 0.049, 0.02, 0.058)
    for y in (base + 0.08, top - 0.065):
        frame.box(model["trim"], a + 0.05, b - 0.05, y - 0.035, y + 0.035, 0.019, 0.060)
    frame.box(model["soffit"], a - 0.07, b + 0.07, base - 0.072, base, 0.016, projection + 0.021)
    frame.box(model["plinth"], a - 0.08, b + 0.08, top, top + 0.055, 0.015, projection + 0.055)
    for x in (a, b):
        frame.box(iron, x - 0.014, x + 0.014, base, top + 0.014, 0.020, projection + 0.008, faces="FLRTB")
    for level in range(9):
        h = base + 0.014 + (top - base - 0.028) * level / 8
        frame.box(iron, a, b, h - 0.008, h + 0.008, projection - 0.009, projection + 0.009)
        for x in (a, b):
            frame.box(iron, x - 0.006, x + 0.006, h - 0.007, h + 0.007, 0.033, projection)
    columns = math.ceil((b - a) / 0.099)
    for i in range(1, columns):
        x = a + (b - a) * i / columns
        frame.box(iron, x - 0.006, x + 0.006, base + 0.01, top - 0.01, projection - 0.006, projection + 0.006)


def tied_cover(frame, model, a, b, bottom, top, outer):
    """Piecewise sag and patterned folds hung from the cage cornice."""
    def point(u, v):
        shift = 1.0 - v
        vertical = bottom + (top - bottom) * v - 0.12 * math.sin(math.pi * u) * shift
        depth = outer - 0.052 * v + shift * (0.038 * math.sin(u * 10 * math.pi) + 0.024)
        return frame.p(a + (b - a) * u, vertical, depth)

    for i in range(13):
        for j in range(4):
            points = ((i / 13, j / 4), ((i + 1) / 13, j / 4),
                      ((i + 1) / 13, (j + 1) / 4), (i / 13, (j + 1) / 4))
            color = model["fold"] if i in (2, 7, 11) else model["tarp"]
            color.face([point(u, v) for u, v in points], frame.nb)
    for x in (a + 0.04, (a + b) * 0.5, b - 0.046):
        frame.box(model["cord"], x - 0.009, x + 0.009, top - 0.11, top + 0.09, outer - 0.047, outer - 0.032)


def check_clearance(frame, model, scene, keep_out, left, right):
    points = np.asarray([point for bucket in model.values() for point in bucket.v])
    xz = points[:, (0, 1)] * (1, -1)
    station = (xz - frame.o) @ frame.t
    if ((points[:, 2] < 2.45) & (station > left) & (station < right)).any():
        raise ValueError("Shree Laxmi frontage crossed the retained shop aperture.")

    low = xz[points[:, 2] < 3.26]
    if keep_out.mask(low).any():
        raise ValueError("Shree Laxmi frontage crossed a protected passage.")
    road = next(line for line in scene["road_lines"] if line["name"] == "Bazar Road")
    for start, end in zip(road["xz"], road["xz"][1:]):
        a, b = np.asarray(start), np.asarray(end)
        along = b - a
        nearest = a + np.clip(((low - a) @ along) / (along @ along), 0.0, 1.0)[:, None] * along
        if (np.linalg.norm(low - nearest, axis=1) < road["w"] * 0.5).any():
            raise ValueError("Shree Laxmi fascia extends into the mapped carriageway.")


def build(collection, scene, keep_out):
    """Dress the existing shell, retaining the registered 1.10 m side entry."""
    building = next(item for item in scene["buildings"] if item["way"] == WAY)
    frame, width = street_frame(building, FRONT, STREET)
    entry = sum((co - origin) * axis for co, origin, axis in zip(ENTRY, frame.o, frame.t))
    left = entry - ENTRY_WIDTH * 0.5 - 0.11
    right = entry + ENTRY_WIDTH * 0.5 + 0.11
    if not (7.81 < width < 7.95 and 5.10 < left < 5.20 and 6.43 < right < 6.52):
        raise ValueError("Review the Shree Laxmi façade after moving its mapped shop entry.")

    model = finishes()
    frame.quad(model["plaster"], 0.043, width - 0.043, 3.05, 6.05, 0.019)
    frame.box(model["board"], 0.43, width - 0.36, 2.49, 3.18, 0.016, 0.082, faces="FLRTB")
    frame.box(model["soffit"], 0.43, width - 0.36, 3.178, 3.254, 0.006, 0.095, faces="FLRTB")
    frame.box(model["trim"], 0.43, width - 0.36, 2.454, 2.492, 0.018, 0.086, faces="FLRTB")
    raised_sign(frame, model["cream"], "SHREE LAXMI", 5.08, 2.830, 4.25, 0.273, 0.085, 0.028)
    raised_sign(frame, model["gold"], "BAR   RESTAURANT", 5.48, 2.566, 3.68, 0.194, 0.086, 0.021)
    raised_sign(frame, model["badge"], "SHREE LAXMI", 1.83, 2.865, 2.34, 0.149, 0.083, 0.012)
    raised_sign(frame, model["gold"], "BAR & RESTAURANT", 1.82, 2.647, 2.19, 0.110, 0.083, 0.013)
    disc = [(3.35 + math.cos(i * math.tau / 16) * 0.119,
             2.902 + math.sin(i * math.tau / 16) * 0.119) for i in range(16)]
    frame.prism(model["badge"], disc, 0.082, 0.097)
    write_sign(frame, model["gold"], "LB", 3.35, 2.857, 0.101, 0.148, 0.083)

    for a, b, panel in ((0.45, 1.91, "infill_dark"), (2.04, 3.55, "infill_dark"),
                        (3.69, left - 0.09, "infill")):
        barred_ground_bay(frame, model, a, b, panel)
    for a, b in ((0.41, 0.48), (1.925, 2.025), (3.565, 3.682),
                 (left - 0.078, left - 0.008), (right + 0.010, right + 0.135),
                 (width - 0.41, width - 0.34)):
        frame.box(model["pier"], a, b, 0.10, 2.46, -0.008, 0.082)
        frame.box(model["portal"], a, b, 0.09, 0.22, 0.026, 0.086)
    covered_display(frame, model, right + 0.142, width - 0.417)

    for a, b, projection in ((0.83, 2.40, 0.15), (2.6, 4.41, 0.30), (4.66, 6.20, 0.40),
                             (6.35, width - 0.18, 0.43)):
        cage_window(frame, model, a, b, 3.35, 4.88, projection)
    for a, b, projection in ((1.32, 2.45, 0.19), (2.81, 4.40, 0.30), (4.66, 6.20, 0.40),
                             (6.44, width - 0.19, 0.43)):
        cage_window(frame, model, a, b, 5.04, 5.98, projection)
    for a, b, bottom, depth in ((2.72, 4.41, 5.32, 0.36), (4.65, 6.22, 5.26, 0.47),
                                (6.25, width - 0.14, 5.15, 0.49)):
        tied_cover(frame, model, a, b, bottom, 5.99, depth)

    check_clearance(frame, model, scene, keep_out, left, right)

    objects = []
    for bucket in model.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{bucket.name}"
            obj["bandra_section"] = "architecture"
            obj["clip_to_frontage"] = True
            objects.append(obj)
    return objects
