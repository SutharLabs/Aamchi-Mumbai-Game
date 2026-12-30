"""Flush utility covers visible beside the Chapel Road junction enclosure."""

import math

from L2_facades import Bucket, Frame, M, WEA


# The rectangular covers appear in the view across the fork toward Classic.
# Their placement and dimensions are photo estimates on the existing foundation.
SERVICE_TRENCH = ((154.73, -474.47), (155.21, -473.25))
FOUNDATION_Y = 0.015


def rectangle(model, frame, start, end, left, right, height):
    model.face([frame.p(start, height, left), frame.p(end, height, left),
                frame.p(end, height, right), frame.p(start, height, right)], (0, 0, 1))


def build(collection):
    start, end = SERVICE_TRENCH
    length = math.dist(start, end)
    along = tuple((b - a) / length for a, b in zip(start, end))
    frame = Frame(start, along, (along[1], -along[0]))
    palette = {
        "mortar": ((0.31, 0.29, 0.25), 0.96, WEA),
        "frame": ((0.25, 0.25, 0.23), 0.89, {}),
        "plates": ((0.34, 0.34, 0.31), 0.86, WEA),
        "ribs": ((0.43, 0.41, 0.38), 0.84, {}),
        "recess": ((0.16, 0.16, 0.15), 0.96, {}),
    }
    parts = {
        key: Bucket(f"junction_utility_{key}", M(f"junction_utility_{key}", color, roughness, **maps), uv=1.6)
        for key, (color, roughness, maps) in palette.items()
    }
    y = FOUNDATION_Y
    outline = ((-0.12, -0.35), (0.29, -0.35), (0.61, -0.39), (1.39, -0.32), (1.45, 0.24),
               (1.27, 0.34), (0.41, 0.32), (-0.10, 0.29))
    mortar_center = frame.p(0.65, y + 0.003, -0.03)
    mortar_edge = [frame.p(a, y + 0.003, d) for a, d in outline]
    for a, b in zip(mortar_edge, mortar_edge[1:] + mortar_edge[:1], strict=True):
        parts["mortar"].face([mortar_center, a, b], (0, 0, 1))
    rectangle(parts["frame"], frame, 0.0, length, -0.268, 0.268, y + 0.004)
    for left, right in ((0.028, 0.614), (0.651, length - 0.027)):
        rectangle(parts["plates"], frame, left, right, -0.235, 0.235, y + 0.005)
        for at in (left + 0.06, right - 0.065):
            rectangle(parts["recess"], frame, at - 0.019, at + 0.019, -0.038, 0.038, y + 0.007)
        for row in range(7):
            at = left + 0.093 + row * 0.066
            for column in range(5):
                lateral = -0.158 + column * 0.079
                slope = 0.026 * (1 if (row + column) % 2 else -1)
                ribs = ((at, lateral), (at + slope, lateral + 0.035),
                        (at + slope + 0.011, lateral + 0.035), (at + 0.011, lateral))
                parts["ribs"].face([frame.p(a, y + 0.006, d) for a, d in ribs], (0, 0, 1))

    objects = [part.build(collection) for part in parts.values()]
    for obj in objects:
        obj["bandra_section"] = "props"
        obj["bandra_collision"] = False
    return objects
