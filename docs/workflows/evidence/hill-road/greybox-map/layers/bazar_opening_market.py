"""Model the produce cart and fabric shade seen at the Bazar Road opening."""

import math
import random

import numpy as np

from L2_facades import Bucket, Frame, M, WEA


STALL = (147.78, -484.25)
GRADE = 0.0
CANOPY_RADIUS = 0.97
UP = (0.0, 0.0, 1.0)


def frame_at_stall():
    direction = (-0.286, -0.958)
    length = math.hypot(*direction)
    tangent = tuple(value / length for value in direction)
    return Frame(STALL, tangent, (-tangent[1], tangent[0]))


def point(frame, angle, radius, height, center=(0.0, 0.0)):
    along, outward = center
    return frame.p(along + math.cos(angle) * radius, GRADE + height,
                   outward + math.sin(angle) * radius)


def canopy(frame, models):
    red, blue, stitching, steel = (models[key] for key in ("red", "blue", "stitching", "steel"))
    center = (0.055, 0.0)
    spokes = 8
    for index in range(spokes):
        material = red if index % 2 == 0 else blue

        def cloth(step, radius, proportion):
            angle = math.tau * (index + step) / spokes
            drape = 0.098 * math.sin(math.pi * step) ** 2 * proportion ** 4
            wrinkle = 0.012 * math.sin(index * 4 + step * 9) * proportion
            height = 2.53 - 0.094 * proportion - 0.28 * proportion ** 2 - drape + wrinkle
            return point(frame, angle, radius, height, center)

        for j in range(5):
            first, last = j / 5, (j + 1) / 5
            a, b = cloth(first, 0.25, 0.25), cloth(last, 0.25, 0.25)
            material.face([point(frame, 0.0, 0.0, 2.53, center), a, b], UP)
            for inner, outer in ((0.25, 0.51), (0.51, 0.76), (0.76, 1.0)):
                material.face([cloth(first, CANOPY_RADIUS * inner, inner),
                               cloth(first, CANOPY_RADIUS * outer, outer),
                               cloth(last, CANOPY_RADIUS * outer, outer),
                               cloth(last, CANOPY_RADIUS * inner, inner)], UP)
            a, b = cloth(first, CANOPY_RADIUS, 1.0), cloth(last, CANOPY_RADIUS, 1.0)
            tail = (0.012 * math.cos(index), 0.012 * math.sin(index), -0.041)
            stitching.face([a, b, tuple(x + y for x, y in zip(b, tail, strict=True)),
                             tuple(x + y for x, y in zip(a, tail, strict=True))], UP)

    frame.box(steel, center[0] - 0.015, center[0] + 0.015,
              GRADE + 0.59, GRADE + 2.55, -0.016, 0.016, faces="FKLRTB")
    frame.box(steel, center[0] - 0.027, center[0] + 0.027,
              GRADE + 2.53, GRADE + 2.57, -0.024, 0.024, faces="FKLRTB")


def wheel(frame, models, center):
    along, outward = center
    rubber, steel = models["rubber"], models["steel"]

    def rim(radius, angle, depth):
        return frame.p(along + radius * math.cos(angle), GRADE + 0.156 + radius * math.sin(angle),
                       outward + depth)

    for i in range(14):
        a, b = math.tau * i / 14, math.tau * (i + 1) / 14
        rubber.face([rim(0.156, a, -0.024), rim(0.156, b, -0.024),
                     rim(0.156, b, 0.024), rim(0.156, a, 0.024)],
                    (frame.tb[0] * math.cos(a), frame.tb[1] * math.cos(a), math.sin(a)))
        for side in (-1, 1):
            depth = side * 0.024
            normal = tuple(side * value for value in frame.nb)
            rubber.face([rim(0.156, a, depth), rim(0.156, b, depth),
                         rim(0.114, b, depth), rim(0.114, a, depth)], normal)
            steel.face([rim(0.112, a, depth * 0.83), rim(0.112, b, depth * 0.83),
                        rim(0.096, b, depth * 0.83), rim(0.096, a, depth * 0.83)], normal)

    for i in range(7):
        a = math.tau * i / 7
        steel.face([rim(0.114, a - 0.024, 0), rim(0.114, a + 0.024, 0),
                    rim(0.012, a + 0.30, 0), rim(0.012, a - 0.30, 0)], frame.nb)


def fruit(frame, material, along, outward, height, radius, stretch, seed):
    rings = []
    for level in (-0.56, 0.06, 0.64):
        band = radius * math.sqrt(1 - level * level)
        rings.append([frame.p(along + band * math.cos(math.tau * i / 7), GRADE + height + level * radius,
                              outward + band * math.sin(math.tau * i / 7) * stretch) for i in range(7)])
    top = frame.p(along, GRADE + height + radius, outward)
    floor = frame.p(along, GRADE + height - radius, outward)
    for i in range(7):
        j = (i + 1) % 7
        angle = math.tau * (i + 0.5) / 7
        normal = tuple(math.cos(angle) * a + math.sin(angle) * b
                       for a, b in zip(frame.tb, frame.nb, strict=True))
        color = material[(i + seed) % len(material)]
        color.face([rings[0][i], rings[0][j], floor], (normal[0], normal[1], -0.5))
        for low, high in zip(rings, rings[1:]):
            color.face([low[i], low[j], high[j], high[i]], normal)
        color.face([rings[-1][i], rings[-1][j], top], (normal[0], normal[1], 0.5))


def cart(frame, models):
    boards, rim, leg, crate = (models[key] for key in ("boards", "rim", "steel", "crate"))

    def box(material, a0, a1, low, high, d0, d1):
        frame.box(material, a0, a1, GRADE + low, GRADE + high, d0, d1, faces="FKLRTB")

    for i in range(6):
        a = -0.60 + i * 0.20
        box(boards, a, a + 0.198, 0.66, 0.704, -0.322, 0.322)
    for a in (-0.53, 0.49):
        box(leg, a, a + 0.040, 0.14, 0.68, -0.255, -0.222)
        box(leg, a, a + 0.040, 0.14, 0.68, 0.222, 0.255)
        box(leg, a, a + 0.042, 0.133, 0.165, -0.32, 0.32)
    for d in (-0.32, 0.285):
        box(rim, -0.61, 0.61, 0.698, 0.752, d, d + 0.035)
    for a in (-0.61, 0.578):
        box(rim, a, a + 0.032, 0.698, 0.751, -0.315, 0.315)
    for along in (-0.50, 0.51):
        for outward in (-0.296, 0.296):
            wheel(frame, models, (along, outward))

    for lo, hi in ((-0.545, -0.11), (0.11, 0.547)):
        box(crate, lo, hi, 0.705, 0.727, -0.29, 0.29)
        for a in (lo, hi - 0.027):
            for y in (0.73, 0.785):
                box(crate, a, a + 0.027, y, y + 0.029, -0.29, 0.29)
        for d in (-0.289, 0.263):
            for y in (0.73, 0.785):
                box(crate, lo, hi, y, y + 0.029, d, d + 0.027)

    rng = random.Random(13724)
    melons = (models["melon"], models["melon_stripe"], models["melon"])
    citrus = (models["lime"], models["lime_gold"], models["lime"])
    for i in range(3):
        for j in range(4):
            fruit(frame, melons, -0.49 + i * 0.134, -0.226 + j * 0.147,
                  0.785, rng.uniform(0.061, 0.072), 1.13, i + j)
    for i in range(7):
        for j in range(9):
            x = 0.145 + i * 0.059 + rng.uniform(-0.008, 0.008)
            z = -0.248 + j * 0.061 + rng.uniform(-0.008, 0.008)
            height = 0.775 + 0.028 * math.sin(math.pi * i / 6) * math.sin(math.pi * j / 8)
            material = citrus if rng.random() < 0.42 else (models["lime"],)
            fruit(frame, material, x, z, height, rng.uniform(0.026, 0.035), 1.04, i + j)


def build(collection, scene, keep_out):
    frame = frame_at_stall()
    palette = {
        "red": ((0.46, 0.126, 0.11), 0.87, WEA), "blue": ((0.094, 0.29, 0.39), 0.86, WEA),
        "stitching": ((0.33, 0.26, 0.20), 0.93, WEA), "steel": ((0.23, 0.24, 0.22), 0.70, WEA),
        "rubber": ((0.101, 0.092, 0.078), 0.91, WEA), "boards": ((0.37, 0.27, 0.17), 0.94, WEA),
        "rim": ((0.49, 0.58, 0.47), 0.88, WEA), "crate": ((0.17, 0.31, 0.26), 0.85, WEA),
        "melon": ((0.096, 0.183, 0.087), 0.72, {}), "melon_stripe": ((0.156, 0.238, 0.090), 0.73, {}),
        "lime": ((0.41, 0.44, 0.089), 0.71, {}), "lime_gold": ((0.68, 0.52, 0.115), 0.73, {}),
    }
    models = {key: Bucket(f"BazarMarket_{key}", M(f"bazar_market_{key}", color, roughness, **finish))
              for key, (color, roughness, finish) in palette.items()}
    canopy(frame, models)
    cart(frame, models)
    footprint = np.asarray([[x, -y] for bucket in models.values() for x, y, _ in bucket.v])
    if keep_out.mask(footprint).any():
        raise ValueError("The Bazar Road cart crosses a protected street or path.")
    road = next(road for road in scene["road_lines"] if road["name"] == "Bazar Road")
    for first, last in zip(road["xz"], road["xz"][1:]):
        a, b = np.asarray(first), np.asarray(last)
        delta = b - a
        nearest = a + np.clip(((footprint - a) @ delta) / (delta @ delta), 0.0, 1.0)[:, None] * delta
        if (np.linalg.norm(footprint - nearest, axis=1) < road["w"] / 2 + 0.08).any():
            raise ValueError("The Bazar Road cart crosses the mapped carriageway.")
    result = []
    for bucket in models.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{bucket.name}"
            obj["bandra_section"] = "props"
            result.append(obj)
    return result
