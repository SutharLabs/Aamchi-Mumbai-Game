"""Wanton House's striped restaurant terrace, doors and Hill Road signage."""

import math

import bpy
from mathutils import Vector

from L2_facades import Bucket, Frame, M
from bandra_studio import write_sign
from reviewed_access import (
    WANTON_DOOR_CENTER as DOOR_CENTER,
    WANTON_DOOR_DEPTH as DOOR_DEPTH,
    WANTON_DOOR_WIDTH as DOOR_WIDTH,
)
from shams_carmel_frontage import ADDRESS_PIER
from wanton_lettering import brush_lettering, script_lettering
from wanton_marathi_signs import SHAPED_SIGNS, SUBTITLE, TITLE_FIRST, TITLE_SECOND


FRONT_OPENING = (0.80, 6.72)
SIDE_OPENING = (0.42, 3.47)
OPENING_HEIGHT = 2.93
DOOR_START, DOOR_END = DOOR_CENTER - DOOR_WIDTH / 2, DOOR_CENTER + DOOR_WIDTH / 2

MATERIALS = {
    "plaster": ((0.79, 0.739, 0.631), 0.83, {"tex": "weathered_paint.jpg"}),
    "iron": ((0.091, 0.071, 0.062), 0.52, {"metal": 0.36}),
    "timber": ((0.52, 0.407, 0.282), 0.78, {"tex": "timber.jpg"}),
    "panel_shadow": ((0.215, 0.154, 0.108), 0.80, {}),
    "panel_edge": ((0.47, 0.371, 0.276), 0.69, {}),
    "copper": ((0.49, 0.305, 0.125), 0.42, {"metal": 0.55}),
    "glass": ((0.64, 0.75, 0.70), 0.19, {"alpha": 0.19}),
    "red": ((0.48, 0.036, 0.032), 0.74, {}),
    "canvas_red": ((0.67, 0.061, 0.042), 0.91, {}),
    "canvas_gold": ((0.89, 0.562, 0.048), 0.91, {}),
    "cover_red": ((0.61, 0.40, 0.30), 0.94, {}),
    "cover_gold": ((0.75, 0.60, 0.38), 0.94, {}),
    "red_letters": ((0.79, 0.022, 0.029), 0.43, {"emit": (0.85, 0.012, 0.015), "emit_strength": 5.0}),
    "blue_backing": ((0.19, 0.45, 0.69), 0.62, {"emit": (0.17, 0.52, 0.95), "emit_strength": 7.0}),
    "gold_letters": ((0.96, 0.70, 0.285), 0.71, {"emit": (0.98, 0.53, 0.14), "emit_strength": 4.5}),
    "ceramic": ((0.43, 0.112, 0.068), 0.83, {}),
    "foliage_light": ((0.29, 0.48, 0.108), 0.88, {}),
    "foliage": ((0.146, 0.308, 0.053), 0.88, {}),
    "soil": ((0.139, 0.103, 0.061), 1.0, {}),
    "stone": ((0.48, 0.434, 0.362), 0.95, {}),
    "joint": ((0.29, 0.267, 0.229), 0.94, {}),
    "lamp_glass": ((0.97, 0.747, 0.43), 0.36, {"emit": (1.0, 0.68, 0.26), "emit_strength": 1.35}),
}


def entry_leaf(frame, buckets, jamb, side):
    """A carved leaf swung 90 degrees inward along its jamb."""
    origin = frame.p(jamb, 0.0, DOOR_DEPTH)
    leaf = Frame((origin[0], -origin[1]), tuple(-v for v in frame.n), tuple(v * side for v in frame.t))
    timber, shadow, edge = (buckets[key] for key in ("timber", "panel_shadow", "panel_edge"))
    leaf.box(timber, 0.00, 0.745, 0.035, 2.372, -0.028, 0.028, "FLRTBK")
    for at in (0.065, 0.683):
        leaf.box(edge, at - 0.014, at + 0.014, 0.071, 2.336, -0.035, 0.037, "FLRTBK")
    for i in range(7):
        row = 0.23 + 0.32 * i
        for at in (0.228, 0.503):
            if i % 3 == 1:
                profile = [(-1.0, -1.0), (1.0, -1.0), (1.0, 0.09), (0.72, 0.58),
                           (0.0, 1.05), (-0.72, 0.58), (-1.0, 0.09)]
            else:
                profile = [(math.sin(j * math.pi / 4), math.cos(j * math.pi / 4)) for j in range(8)]
            for sign in (-1, 1):
                for material, scale, depth in ((edge, 1.0, 0.037), (shadow, 0.82, 0.040),
                                               (timber, 0.60, 0.043)):
                    points = [(at + p * 0.104 * scale, row + q * 0.098 * scale) for p, q in profile]
                    leaf.prism(material, points, sign * (depth - 0.006), sign * depth)
    for sign in (-1, 1):
        ring = [(0.649 + 0.038 * math.cos(i * math.tau / 16),
                 1.06 + 0.049 * math.sin(i * math.tau / 16)) for i in range(16)]
        inner = [(0.649 + 0.028 * math.cos(i * math.tau / 16),
                  1.06 + 0.038 * math.sin(i * math.tau / 16)) for i in range(16)]
        for i in range(16):
            next_i = (i + 1) % 16
            leaf.prism(buckets["copper"], [ring[i], ring[next_i], inner[next_i], inner[i]], sign * 0.039, sign * 0.056)


def storefront(front, east, buckets):
    iron, glass, wall = (buckets[key] for key in ("iron", "glass", "plaster"))
    facade_bays = ((FRONT_OPENING[0], 2.05), (2.05, DOOR_START), (DOOR_END, FRONT_OPENING[1]))
    for frame, spans, depth in ((front, facade_bays, -0.42),
                                (east, (SIDE_OPENING,), -0.19)):
        for low, high in spans:
            frame.box(wall, low, high, 0.0, 0.685, depth - 0.12, depth + 0.03, "FLRTBK")
            frame.box(wall, low, high, 2.36, OPENING_HEIGHT, depth - 0.12, depth + 0.03, "FLRTBK")
            frame.quad(glass, low, high, 0.685, 2.36, depth)
            mullions = max(1, round((high - low) / 0.94))
            for line in range(mullions + 1):
                at = low + line * (high - low) / mullions
                frame.box(iron, at - 0.027, at + 0.027, 0.658, 2.387, depth - 0.055, depth + 0.05, "FLRTBK")
            for y in (0.664, 1.978, 2.345):
                frame.box(iron, low, high, y, y + 0.036, depth - 0.055, depth + 0.05, "FLRTBK")
    for low, high in ((DOOR_START - 0.095, DOOR_START), (DOOR_END, DOOR_END + 0.095)):
        front.box(wall, low, high, 0.0, 2.55, -0.568, -0.31, "FLRTBK")
        front.box(buckets["panel_shadow"], low + 0.012, high - 0.012, 0.04, 2.43, -0.323, -0.299, "FLRTBK")
    front.box(iron, DOOR_START - 0.095, DOOR_END + 0.095, 2.43, 2.53, -0.555, -0.31, "FLRTBK")
    front.box(wall, DOOR_START, DOOR_END, 2.53, OPENING_HEIGHT, -0.54, -0.38, "FLRTBK")
    front.box(buckets["stone"], DOOR_START, DOOR_END, 0.00, 0.050, -0.43, -0.02, "FLRTBK")
    front.box(buckets["stone"], FRONT_OPENING[0], FRONT_OPENING[1], -0.012, 0.04, -0.43, 0.12, "FLRTBK")
    # Offset the thickness of each open leaf toward the adjacent glazing.
    entry_leaf(front, buckets, DOOR_START - 0.04, 1)
    entry_leaf(front, buckets, DOOR_END + 0.04, -1)


def crest(frame, buckets, at, base, depth, scale):
    outline = [(-0.62, 0.82), (-0.48, 0.88), (-0.42, 0.98), (-0.14, 1.06), (0, 1.23),
               (0.14, 1.06), (0.42, 0.98), (0.48, 0.88), (0.62, 0.82), (0.51, 0.70),
               (0.43, 0.22), (0.29, 0.18), (0.20, 0.05), (0, 0.0), (-0.20, 0.05),
               (-0.29, 0.18), (-0.43, 0.22), (-0.51, 0.70)]
    for part, inset, offset in (("gold_letters", 1.0, 0.0), ("canvas_red", 0.86, 0.014)):
        points = [(at + inset * scale * a, base + scale * (0.6 + inset * (y - 0.6))) for a, y in outline]
        for p, q in zip(points, (*points[1:], points[0])):
            frame.prism(buckets[part], [(at, base + 0.60 * scale), p, q],
                        depth - 0.027 - offset, depth + offset)
    for name, h in (("WON", 0.64), ("TON", 0.39)):
        write_sign(frame, buckets["plaster"], name, at, base + h * scale, depth + 0.019,
                   0.76 * scale, 0.22 * scale)
    write_sign(frame, buckets["gold_letters"], "Since 1969", at, base + 0.235 * scale, depth + 0.019,
               0.69 * scale, 0.093 * scale)


def write_marathi_sign(frame, ink, label, center, bottom, depth, width, height):
    vertices, triangles = SHAPED_SIGNS[label]
    left = min(x for x, _ in vertices)
    right = max(x for x, _ in vertices)
    low = min(y for _, y in vertices)
    high = max(y for _, y in vertices)
    scale = min(width / (right - left), height / (high - low))
    mid = (left + right) / 2
    reading = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
    positions = [frame.p(center + reading * (x - mid) * scale, bottom + (y - low) * scale, depth)
                 for x, y in vertices]
    for a, b, c in triangles:
        ink.face([positions[a], positions[b], positions[c]], frame.nb)


def backlit_letters(frame, red, blue, label, center, width, draw_sign, bottom=2.865, height=.235):
    first_face = len(red.f)
    draw_sign(frame, red, label, center, bottom, 0.192, width, height)
    outline = set()
    for polygon in red.f[first_face:]:
        points = [red.v[i] for i in polygon]
        for start, end in zip(points, (*points[1:], points[0])):
            edge = (start, end)
            reverse = (end, start)
            if reverse in outline:
                outline.remove(reverse)
            else:
                outline.add(edge)
    normal = Vector(frame.nb)
    offsets = {}
    for a, b in sorted(outline):
        outward = (Vector(b) - Vector(a)).cross(normal).normalized()
        for point in (a, b):
            offsets.setdefault(point, Vector((0, 0, 0)))
            offsets[point] += outward
    inset = 0.023 * normal
    for a, b in sorted(outline):
        start, end = Vector(a) - inset, Vector(b) - inset
        blue.face([start, end, end + offsets[b].normalized() * 0.012,
                   start + offsets[a].normalized() * 0.012], frame.nb)


def signage(frame, buckets):
    # The sign is a separate panel under the roller cassette.
    origin = frame.p(0, 0, 0.718)
    frame = Frame((origin[0], -origin[1]), frame.t, frame.n)
    frame.box(buckets["plaster"], 0.85, 6.66, 2.44, 3.205, 0.01, 0.151, "FLRTBK")
    for y in (2.444, 3.186):
        frame.box(buckets["iron"], 0.83, 6.69, y, y + 0.027, 0.092, 0.182, "FLRTBK")
    for at in (0.855, 6.665):
        frame.box(buckets["iron"], at - 0.023, at + 0.023, 2.45, 3.199, 0.100, 0.172, "FLRTBK")
    red, blue, gold = (buckets[key] for key in ("red_letters", "blue_backing", "gold_letters"))
    backlit_letters(frame, red, blue, "WANTON HOUSE", 4.99, 2.88, brush_lettering, 2.829, .307)
    for label, bottom in ((TITLE_FIRST, 3.002), (TITLE_SECOND, 2.826)):
        backlit_letters(frame, red, blue, label, 1.91, 1.28, write_marathi_sign, bottom, .147)
    script_lettering()(frame, gold, "Chinese Pan Asian", 4.94, 2.632, 0.181, 2.82, .185)
    write_marathi_sign(frame, gold, SUBTITLE, 1.92, 2.658, 0.181, 1.78, 0.176)
    crest(frame, buckets, 3.18, 2.642, 0.192, 0.43)


def support(frame, bucket, foot, top, thickness):
    start, end = Vector(frame.p(*foot)), Vector(frame.p(*top))
    axis = (end - start).normalized()
    across = Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.8 else Vector(frame.tb)
    across = (across - axis * across.dot(axis)).normalized()
    normal = axis.cross(across)
    corners = [(across * a + normal * d) * thickness for a, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in zip(corners, (*corners[1:], corners[0])):
        bucket.face([start + a, start + b, end + b, end + a], (a + b).normalized())
    bucket.face([start + p for p in corners], -axis)
    bucket.face([end + p for p in corners], axis)


def awning(frame, boundary, buckets):
    first, last = FRONT_OPENING[0], 6.75
    rear_depth, rear_y = 0.853, 3.502
    front_y = 3.288
    plane_cosine = sum(a * b for a, b in zip(frame.n, boundary.n))

    def apron_edge(at):
        return -sum((a + at * b - c) * d for a, b, c, d in zip(frame.o, frame.t, boundary.o, boundary.n)) / plane_cosine

    def front_depth(at):
        return 1.82 + 0.32 * (at - first) / (last - first)

    # The fabric starts outside the podium face and the existing balcony balusters.
    def roof_point(at, rise, sag, fraction):
        depth = rear_depth + fraction * (front_depth(at) - rear_depth)
        return frame.p(at, rise - sag * 0.010, depth)

    profile = ((0.0, rear_y), (0.22, 3.469), (0.73, 3.327), (1.0, front_y))
    count = 38
    width = (last - first) / count
    for i in range(count):
        left = first + width * i
        color = "gold" if i % 2 == 0 else "red"
        cover, canvas = buckets[f"cover_{color}"], buckets[f"canvas_{color}"]
        along = [(left + width * j / 4, math.sin(math.pi * j / 4)) for j in range(5)]
        for (a, sag_a), (b, sag_b) in zip(along, along[1:]):
            for (f0, y0), (f1, y1) in zip(profile, profile[1:]):
                cover.face([roof_point(a, y0, sag_a, f0), roof_point(b, y0, sag_b, f0),
                            roof_point(b, y1, sag_b, f1), roof_point(a, y1, sag_a, f1)],
                            (0, 0, 1))
            canvas.face([frame.p(a, 3.092 - 0.041 * sag_a, front_depth(a)),
                         frame.p(b, 3.092 - 0.041 * sag_b, front_depth(b)),
                         roof_point(b, front_y, sag_b, 1.0), roof_point(a, front_y, sag_a, 1.0)], frame.nb)
        frame.box(canvas, left, left + width, rear_y - 0.032, rear_y + 0.018,
                  rear_depth - 0.022, rear_depth + 0.023, "FLRTBK")
    iron, rails, posts = (buckets[key] for key in ("iron", "awning_rails", "awning_posts"))
    support(frame, rails, (first, front_y - 0.016, front_depth(first) - 0.021),
            (last, front_y - 0.016, front_depth(last) - 0.021), 0.023)
    for at in (0.807, 6.735):
        # The end brackets land in the render columns, beside the existing balusters.
        frame.box(rails, at - 0.017, at + 0.017, rear_y - 0.053, rear_y + 0.029,
                  0.568, rear_depth + 0.013, "FLRTBK")
        support(frame, rails, (at, rear_y - 0.038, rear_depth),
                (at, front_y - 0.016, front_depth(at) - 0.021), 0.016)
    for foot, top in ((0.905, 0.990), (6.675, 6.675)):
        base_depth = apron_edge(foot) + 0.147
        top_depth = front_depth(top) - 0.021
        frame.box(buckets["stone"], foot - 0.086, foot + 0.086, 0.012, 0.169,
                  base_depth - 0.084, base_depth + 0.084, "FLRTBK")
        frame.box(posts, foot - 0.052, foot + 0.052, 0.166, 0.189,
                  base_depth - 0.052, base_depth + 0.052, "FLRTBK")
        support(frame, posts, (foot, 0.181, base_depth), (top, front_y - 0.016, top_depth), 0.026)
        frame.box(rails, top - 0.049, top + 0.049, front_y - 0.091, front_y - 0.010,
                  top_depth - 0.039, top_depth + 0.039, "FLRTBK")
    for at in (1.47, 2.79, 4.12, 5.45, 6.36):
        frame.box(iron, at - 0.051, at + 0.051, 2.427, 2.453, 0.812, 0.882, "FLRTBK")
        frame.box(buckets["lamp_glass"], at - 0.033, at + 0.033, 2.407, 2.430, 0.826, 0.874, "FLRTBK")


def planter(frame, buckets, at, depth, size, angle, palm):
    circle = [(math.cos(i * math.tau / 14), math.sin(i * math.tau / 14)) for i in range(14)]

    def ring(radius, y):
        return [frame.p(at + a * radius, y, depth + b * radius) for a, b in circle]

    rings = tuple(ring(size * radius, size * y + 0.045)
                  for radius, y in ((0.34, 0), (0.47, 0.86), (0.52, 0.86), (0.52, 1),
                                    (0.44, 1), (0.43, 0.91)))
    for earlier, later in zip(rings, rings[1:]):
        for i, (a, b) in enumerate(circle):
            j = (i + 1) % len(circle)
            normal = tuple(a * t + b * n for t, n in zip(frame.tb, frame.nb))
            buckets["ceramic"].face([earlier[i], earlier[j], later[j], later[i]], normal)
    buckets["soil"].face(rings[-1], (0, 0, 1))

    for i in range(10):
        azimuth = angle + i * 2.399963
        a, d = math.cos(azimuth), math.sin(azimuth)
        reach = size * (1.13 + 0.14 * (i % 4))
        height = size * (1.34 + 0.22 * (i % 5))

        def leaf_position(t, offset=0.0, down=0.0):
            return frame.p(at + a * reach * t - d * offset,
                           size + height * (0.26 * t + 0.75 * math.sin(math.pi * 0.78 * t)) - down,
                           depth + d * reach * t + a * offset)

        leaf = buckets["foliage_light" if i % 4 == 0 else "foliage"]
        if palm:
            for k in range(9):
                start = k / 9
                leaf.face([leaf_position(start, -0.009), leaf_position(start, 0.009),
                           leaf_position((k + 1) / 9, 0.007), leaf_position((k + 1) / 9, -0.007)], (0, 0, 1))
            for j in range(1, 9):
                t = j / 10
                width = reach * 0.34 * math.sin(math.pi * t)
                for side in (-1, 1):
                    leaf.face([leaf_position(t), leaf_position(t + 0.11, side * width, width * 0.38),
                               leaf_position(t + 0.04, side * width * 0.53, width * 0.14),
                               leaf_position(t + 0.07)], (0, 0, 1))
        else:
            for side in (-1, 1):
                leaf.face([leaf_position(0.0), leaf_position(0.44, side * reach * 0.29, reach * 0.13),
                           leaf_position(1.0), leaf_position(0.49)], (0, 0, 1))


def terrace(frame, buckets, address_frame):
    red, iron, stone = (buckets[key] for key in ("red", "iron", "stone"))
    first, last = 8.46, 14.07
    opening_right, opening_left = 11.35, 12.81
    frame.box(buckets["joint"], first, last, 0.00, 0.037, -2.38, -0.012, "FLRTBK")
    slab = (last - first) / 13
    for i in range(13):
        for j in range(6):
            a = first + i * slab
            d = -2.38 + j * 0.393
            frame.box(stone, a + 0.008, a + slab - 0.008, 0.037, 0.045, d + 0.008, d + 0.387, "FLRT")
    for start, stop, panels in ((first, opening_right, 4), (opening_left, last, 2)):
        panel_width = (stop - start) / panels
        for y in (0.128, 0.392, 0.694, 0.967):
            frame.box(red, start, stop, y, y + 0.050, -0.069, -0.018, "FLRTBK")
        for i in range(panels + 1):
            a = start + panel_width * i
            frame.box(red, a - 0.042, a + 0.042, 0.055, 1.048, -0.095, 0.009, "FLRTBK")
            if i == panels:
                continue
            for span, y0, y1 in ((0.19, 0.17, 0.74), (0.43, 0.40, 0.97), (0.66, 0.17, 0.74),
                                  (0.83, 0.40, 0.97)):
                at = a + panel_width * span
                frame.box(red, at, at + 0.039, y0, y1, -0.064, -0.025, "FLRTBK")
    origin = frame.p(opening_right, 0.0, -0.056)
    leaf = Frame((origin[0], -origin[1]), tuple(-x for x in frame.n), frame.t)
    leaf.box(red, 0.00, 0.625, 0.075, 0.98, -0.034, 0.034, "FLRTBK")
    inset = [(0.078, 0.18), (0.545, 0.18), (0.545, 0.65), (0.47, 0.78), (0.31, 0.85),
             (0.146, 0.78), (0.078, 0.65)]
    for sign in (-1, 1):
        leaf.prism(buckets["canvas_red"], inset, sign * 0.034, sign * 0.046)
    for at, depth, size, angle, palm in ((8.87, -0.38, 0.41, 0.6, False),
                                         (9.47, -0.39, 0.32, 2.4, True),
                                         (10.34, -0.45, 0.31, 3.3, True),
                                         (10.77, -1.52, 0.28, 1.1, True),
                                         (13.37, -0.41, 0.37, 1.8, False),
                                         (13.76, -1.34, 0.27, 2.0, True)):
        planter(frame, buckets, at, depth, size, angle, palm)
    # The hanging board cantilevers from the restaurant side of the driveway.
    pole, sign_at = 8.87, 8.50
    frame.box(iron, pole - 0.018, pole + 0.018, 0.032, 3.56, -0.584, -0.544, "FLRTBK")
    frame.box(iron, sign_at - 0.41, pole + 0.032, 3.523, 3.562, -0.586, -0.541, "FLRTBK")
    for at in (sign_at - 0.26, sign_at + 0.26):
        frame.box(iron, at - 0.007, at + 0.007, 3.31, 3.536, -0.576, -0.559, "FLRTBK")
    frame.box(buckets["panel_edge"], sign_at - 0.37, sign_at + 0.37, 2.78, 3.35, -0.588, -0.525, "FLRTBK")
    frame.box(buckets["panel_shadow"], sign_at - 0.34, sign_at + 0.34, 2.81, 3.319, -0.533, -0.519, "FLRTBK")
    write_sign(frame, buckets["red_letters"], "WANTON HOUSE", sign_at, 3.103, -0.517, 0.59, 0.12)
    write_sign(frame, buckets["gold_letters"], "Chinese Pan Asian", sign_at, 2.942, -0.516, 0.59, 0.11)
    frame, address = address_frame, ADDRESS_PIER
    frame.box(buckets["plaster"], address - 0.165, address + 0.165, 1.355, 1.785, 0.053, 0.074, "FLRTBK")
    write_sign(frame, iron, "SHAM'S PALACE", address, 1.681, 0.075, 0.297, 0.055)
    write_sign(frame, iron, "98", address, 1.522, 0.076, 0.20, 0.119)
    write_sign(frame, iron, "HILL ROAD", address, 1.410, 0.075, 0.275, 0.05)


def cafe(frame, buckets):
    # A shallow counter beside the carved doors and a slatted waiting bench opposite it.
    iron, timber, glass = (buckets[key] for key in ("iron", "timber", "glass"))
    counter, bench = 1.58, 5.34
    frame.box(timber, counter + 0.02, counter + 1.38, 0.05, 0.797, 0.035, 0.65, "FLRTBK")
    frame.box(buckets["plaster"], counter - 0.05, counter + 1.43, 0.767, 0.824, 0.017, 0.692, "FLRTBK")
    frame.quad(glass, counter + 0.01, counter + 1.37, 0.821, 1.14, 0.639)
    frame.box(iron, counter - 0.02, counter + 1.40, 1.137, 1.154, 0.016, 0.650, "FLRTBK")
    for at in (counter, counter + 1.38):
        frame.box(iron, at - 0.013, at + 0.013, 0.824, 1.148, 0.621, 0.652, "FLRTBK")
    for i in range(7):
        x = counter + 0.17 + 0.167 * i
        frame.box(buckets["gold_letters"], x - 0.048, x + 0.049, 0.824, 0.858 + 0.013 * (i % 3),
                  0.239, 0.424, "FLRTBK")
    frame.box(buckets["panel_shadow"], counter - 0.07, counter + 1.52, 1.984, 2.258, -0.358, -0.276, "FLRTBK")
    write_sign(frame, buckets["plaster"], "Coffee & Desserts", counter + 0.73, 2.052, -0.27, 1.42, 0.145)
    for at in (bench, bench + 1.04):
        frame.box(iron, at - 0.038, at + 0.038, 0.039, 0.478, 0.042, 0.101, "FLRTBK")
        frame.box(iron, at - 0.031, at + 0.031, 0.039, 0.890, 0.332, 0.392, "FLRTBK")
    for depth in (0.054, 0.128, 0.202, 0.276):
        frame.box(timber, bench - 0.06, bench + 1.10, 0.450, 0.485, depth, depth + 0.068, "FLRTBK")
    for y in (0.618, 0.715, 0.812):
        frame.box(timber, bench - 0.06, bench + 1.10, y, y + 0.083, 0.355, 0.387, "FLRTBK")


def build(collection, frontage, east, boundary, way_id, *, address_frame=None):
    buckets = {key: Bucket(f"V1_Wanton_House_{key}",
                           M(f"wanton_entry_{key}", color, roughness, **options))
               for key, (color, roughness, options) in MATERIALS.items()}
    for key in ("awning_rails", "awning_posts"):
        buckets[key] = Bucket(f"V1_Wanton_House_{key}", buckets["iron"].mat)
    buckets["glass"].mat.surface_render_method = "BLENDED"
    for key in ("canvas_red", "canvas_gold", "cover_red", "cover_gold", "foliage", "foliage_light", "glass"):
        buckets[key].mat.use_backface_culling = False
    storefront(frontage, east, buckets)
    signage(frontage, buckets)
    awning(frontage, boundary, buckets)
    terrace(boundary, buckets, address_frame or boundary)
    cafe(frontage, buckets)
    objects = []
    for key, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            if key in {"glass", "plaster", "red", "stone", "timber", "awning_posts"}:
                obj["osm_way"] = way_id
            objects.append(obj)
    return objects
