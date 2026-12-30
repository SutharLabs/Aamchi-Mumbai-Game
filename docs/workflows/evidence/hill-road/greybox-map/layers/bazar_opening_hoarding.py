"""Build the dated worksite screen along the west side of the Bazar opening."""

import math
import random

import numpy as np

from L2_facades import Bucket, Frame, M, WEA


START = (149.36, -483.63)
END = (147.59, -487.96)


def round_member(bucket, frame, start, end, radius, taper=1.0):
    """An eight-sided member between two worksite-frame points."""
    a, b = (np.asarray(frame.p(*point)) for point in (start, end))
    axis = b - a
    axis /= np.linalg.norm(axis)
    side = np.cross(axis, frame.nb)
    side /= np.linalg.norm(side)
    across = np.cross(axis, side)
    rim = [radius * (side * math.cos(i * math.tau / 8) + across * math.sin(i * math.tau / 8))
           for i in range(8)]
    for i, p in enumerate(rim):
        q = rim[(i + 1) % 8]
        normal = (p + q) / np.linalg.norm(p + q)
        bucket.face([tuple(a + p), tuple(a + q), tuple(b + q * taper), tuple(b + p * taper)], tuple(normal))
    for center, scale, normal in ((a, 1.0, -axis), (b, taper, axis)):
        bucket.face([tuple(center + p * scale) for p in rim], tuple(normal))


def corrugated_sheets(frame, length, buckets):
    # World order goes from the junction toward Bazar Road. Each stepped
    # profile repeats within a sheet and the edges overlap at the fasteners.
    palette = ("cream", "cream", "red", "blue", "blue", "cream", "blue")
    profile = ((0.0, 0.020), (0.22, 0.020), (0.37, 0.066), (0.71, 0.066),
               (0.86, 0.020), (1.0, 0.020))
    rng = random.Random(130711)
    bay = length / len(palette)
    spacing = bay / 4
    for panel, finish in enumerate(palette):
        material = buckets[finish]
        panel_top = 1.90 + rng.uniform(-0.065, 0.055)
        for rib in range(4):
            base = panel * bay + rib * spacing
            for (a, da), (b, db) in zip(profile, profile[1:]):
                left, right = base + a * spacing, base + b * spacing
                top = panel_top + 0.028 * math.sin((panel * 4 + rib) * 1.63)
                material.face([frame.p(left, 0.017, da), frame.p(right, 0.017, db),
                               frame.p(right, top, db), frame.p(left, top, da)], frame.nb)
                material.face([frame.p(left, 0.017, da - 0.006), frame.p(right, 0.017, db - 0.006),
                               frame.p(right, top, db - 0.006), frame.p(left, top, da - 0.006)],
                              tuple(-v for v in frame.nb))
                if rng.random() < (0.63 if finish == "red" else 0.35):
                    bottom = rng.choice((0.02, rng.uniform(0.46, 1.26), rng.uniform(1.43, 1.78)))
                    high = min(top, bottom + rng.uniform(0.06, 0.77))
                    if high > bottom:
                        width, offset = right - left, 0.002
                        buckets["rust"].face([
                            frame.p(left + width * 0.20, bottom, da + (db - da) * 0.20 + offset),
                            frame.p(right, bottom + (high - bottom) * 0.13, db + offset),
                            frame.p(right, high - (high - bottom) * 0.22, db + offset),
                            frame.p(left + width * 0.34, high, da + (db - da) * 0.34 + offset),
                        ], frame.nb)
            for h in (0.41, panel_top - 0.19):
                x = base + spacing * 0.55
                frame.box(buckets["fastener"], x - 0.008, x + 0.008, h - 0.008, h + 0.008,
                          0.063, 0.075, faces="FLRTB")
        if panel:
            x = panel * bay
            frame.box(buckets["rust"], x - 0.011, x + 0.005, 0.024, panel_top,
                      0.015, 0.029, faces="FLR")


def fabric(frame, left, right, top, bottom, depth, buckets, *, torn=False):
    rows, columns = (10, 26) if torn else (15, 17)
    front, dark = (buckets["green"], buckets["green_fold"]) if torn else (buckets["grey"], buckets["grey_fold"])

    def point(i, j, back=0.0):
        u, v = i / columns, j / rows
        loose = math.sin(math.pi * u)
        hem = (0.30 if torn else 0.07) * loose
        height = bottom + (top - bottom) * v - (0.10 + hem) * (1.0 - v) - 0.09 * loose * v
        wave = (0.077 * math.sin(16 * u + 4.5 * v) + 0.036 * math.sin(37 * u - 6 * v)) * loose
        billow = (0.15 if torn else 0.095) * loose * math.sin(math.pi * v)
        return frame.p(left + (right - left) * u, height, depth + wave * (1.0 - 0.63 * v) + billow + back)

    for i in range(columns):
        for j in range(rows):
            if torn and (i, j) in {(7, 4), (7, 5), (8, 4), (18, 1), (19, 0), (20, 0)}:
                continue
            winding = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            finish = dark if (i + 2 * j) % 13 in (2, 3) else front
            finish.face([point(x, y) for x, y in winding], frame.nb)
            dark.face([point(x, y, -0.004) for x, y in winding], tuple(-v for v in frame.nb))


def build_hoarding(collection, scene, keep_out):
    """Build the worksite on its existing playable setback."""
    length = math.dist(START, END)
    tangent = ((END[0] - START[0]) / length, (END[1] - START[1]) / length)
    frame = Frame(START, tangent, (-tangent[1], tangent[0]))
    finishes = {
        "cream": ((0.77, 0.70, 0.51), 0.83, 0.34),
        "red": ((0.54, 0.22, 0.16), 0.83, 0.30),
        "blue": ((0.20, 0.45, 0.55), 0.76, 0.33),
        "rust": ((0.36, 0.17, 0.075), 0.90, 0.05),
        "fastener": ((0.25, 0.23, 0.18), 0.87, 0.29),
        "bamboo": ((0.39, 0.32, 0.20), 0.93, 0.0),
        "rope": ((0.23, 0.19, 0.13), 0.94, 0.0),
        "green": ((0.17, 0.53, 0.33), 0.96, 0.0),
        "green_fold": ((0.105, 0.39, 0.25), 0.97, 0.0),
        "grey": ((0.57, 0.55, 0.49), 0.98, 0.0),
        "grey_fold": ((0.42, 0.40, 0.35), 0.98, 0.0),
    }
    buckets = {
        key: Bucket("BazarHoarding_" + key, M("bazar_2024_hoarding_" + key, color, roughness,
                                             metal=metal, **WEA), uv=0.9 if key in ("green", "green_fold") else 1.3)
        for key, (color, roughness, metal) in finishes.items()
    }
    solid = Bucket("BazarHoarding_collider", buckets["fastener"].mat)
    frame.box(solid, 0.025, length - 0.025, 0.0, 1.96, -0.16, 0.06, faces="FKLRTB")
    corrugated_sheets(frame, length, buckets)

    stations = ((0.10, 3.84), (1.54, 3.72), (2.98, 4.04), (length - 0.08, 3.65))
    for i, (x, top) in enumerate(stations):
        offset = 0.025 * (i - 1)
        round_member(buckets["bamboo"], frame, (x, 0.0, -0.11), (x + offset, top + 0.12, -0.14), 0.040, 0.71)
        for h in (1.83, 2.45, top - 0.10):
            round_member(buckets["rope"], frame, (x + offset * h / top, h, -0.13),
                         (x + offset * h / top, h + 0.045, -0.13), 0.048)
    for (x1, y1), (x2, y2) in zip(stations, stations[1:]):
        round_member(buckets["bamboo"], frame, (x1, y1 - 0.10, -0.13), (x2, y2 - 0.10, -0.13), 0.033, 0.88)
        round_member(buckets["bamboo"], frame, (x1, 2.46, -0.14), (x2, 2.49, -0.14), 0.028)
    round_member(buckets["bamboo"], frame, (1.61, 0.18, -0.25), (2.99, 2.48, -0.15), 0.033, 0.88)
    fabric(frame, 0.125, 2.97, 3.64, 1.95, -0.04, buckets, torn=True)
    fabric(frame, 3.06, length - 0.045, 3.49, 2.05, -0.045, buckets, torn=True)
    fabric(frame, 2.84, 3.05, 3.61, 0.12, 0.082, buckets)
    for edge, top, depth, anchor, rail in (
        (0.125, 3.64, -0.04, 0.10, 3.74), (2.97, 3.64, -0.04, 3.00, 3.94),
        (3.06, 3.49, -0.045, 3.00, 3.94), (length - 0.045, 3.49, -0.045, length - 0.08, 3.55),
        (2.84, 3.61, 0.082, 3.00, 3.94), (3.05, 3.61, 0.082, 3.00, 3.94),
    ):
        round_member(buckets["rope"], frame, (edge, top, depth), (anchor, rail, -0.13), 0.008)

    for bucket in (*buckets.values(), solid):
        samples = np.asarray([(x, -y) for x, y, _ in bucket.v])
        if len(samples) and keep_out.mask(samples).any():
            raise ValueError(f"{bucket.name} enters the playable road at the Bazar opening")

    result = []
    for bucket in (*buckets.values(), solid):
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = "V1_" + bucket.name
        obj["bandra_section"] = "architecture" if bucket is not solid else "collision"
        if bucket is solid:
            obj["bandra_collision"] = True
        result.append(obj)
    return result
