"""Recreate the gated parking entrance beside KGN Palace on Chapel Road."""

import math


KGN_PALACE_WAY = 440051867
# Fit the two pier centers to the baked KGN Palace and Marian Terrace corners.
# 75 Chapel Road, February 2026, Street View panorama aS3OfWRHQJ6Xl7MVW3rjxA.
# The reference shows open leaves. The game poses them closed for private parking.
PIER_CENTERS_XZ = ((343.70, -211.83), (345.89, -211.76))
PIER_RADIUS = 0.24


def build_kgn_palace_gate(collection):
    from L2_facades import Bucket, Frame, M, PLA, wall

    first, second = PIER_CENTERS_XZ
    length = math.dist(first, second)
    dx, dz = ((b - a) / length for a, b in zip(first, second))
    frame = Frame(first, (dx, dz), (dz, -dx))

    cream = wall("cream")
    concrete = M("concrete_light", (0.84, 0.83, 0.80), 0.85, **PLA)
    dark_iron = M("iron", (0.09, 0.13, 0.10), 0.5, metal=0.6)
    base = Bucket("KGN_PalaceGate_Masonry", concrete)
    courses = Bucket("KGN_PalaceGate_StoneCourses", cream)
    rails = Bucket("KGN_PalaceGate_IronLeaves", dark_iron)
    red_iron = M("kgn_gate_oxide_red", (0.43, 0.18, 0.13), 0.67, metal=0.24)
    bands = Bucket("KGN_PalaceGate_DecorativeBands", red_iron)
    block = Bucket("KGN_PalaceGate_ClosedCollision", dark_iron)

    for center in (0.0, length):
        left, right = center - PIER_RADIUS, center + PIER_RADIUS
        frame.box(base, left, right, -0.12, 1.81, -0.29, 0.19, faces="FKLRTB")
        for index in range(7):
            y = 0.12 + 0.24 * index
            frame.box(courses, left - 0.017, right + 0.017,
                      y, y + 0.218, -0.306, 0.207, faces="FKLRTB")
        frame.box(base, left - 0.065, right + 0.065, 1.80, 1.93, -0.35, 0.25,
                  faces="FKLRTB")
        frame.box(courses, left - 0.04, right + 0.04, 1.93, 1.985, -0.33, 0.23,
                  faces="FKLRTB")

    midpoint = length * 0.5
    for start, end in ((PIER_RADIUS, midpoint - 0.012), (midpoint + 0.012, length - PIER_RADIUS)):
        for a in (start + 0.024, end - 0.024):
            frame.box(rails, a - 0.024, a + 0.024, 0.06, 1.73, -0.04, 0.04, faces="FKLRTB")
        for height in (0.08, 0.26, 0.98, 1.45, 1.69):
            frame.box(rails, start, end, height, height + 0.043, -0.033, 0.033, faces="FKLRTB")
        for index in range(1, 6):
            a = start + (end - start) * index / 6
            frame.box(rails, a - 0.012, a + 0.012, 0.1, 1.69, -0.023, 0.023, faces="FKLRTB")
            for height in (0.177, 1.577):
                # Four straight pieces of the red iron scroll-band motif.
                for sign in (-1, 1):
                    b = a + sign * 0.061
                    frame.prism(bands, ((a, height + 0.074), (b, height), (b - sign * 0.018, height),
                                        (a, height + 0.050)), -0.036, 0.042)
                    frame.prism(bands, ((a, height - 0.074), (b, height), (b - sign * 0.018, height),
                                        (a, height - 0.050)), -0.036, 0.042)
    frame.box(bands, midpoint - 0.075, midpoint + 0.075, 0.91, 0.97, 0.035, 0.068, faces="FKLRTB")

    # Give the closed leaves continuous collision through the gaps in the bars.
    frame.box(block, PIER_RADIUS - 0.07, length - PIER_RADIUS + 0.07,
              -0.06, 1.73, -0.045, 0.045, faces="FKLRTB")
    objects = []
    for bucket in (base, courses, rails, bands, block):
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if bucket is block else "architecture"
        obj["bandra_collision"] = bucket in (base, block)
        objects.append(obj)
    return objects
