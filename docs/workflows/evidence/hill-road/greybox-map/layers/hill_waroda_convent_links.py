"""Continuous low frontage for the convent-side stalls by the Hill Road turn."""

import numpy as np

from hill_crossing_street_props import GRADE, OUTWARD, STALLS, TANGENT
from L2_facades import Bucket, Frame, M, WEA


UP = (0.0, 0.0, 1.0)
SOLID_FACES = "FKLRTB"


def _edge(start, end):
    tangent = np.asarray(end) - start
    span = np.linalg.norm(tangent)
    tangent /= span
    return Frame(start, tangent, (tangent[1], -tangent[0])), span


def _wall(frame, span, parts, solids, *, piers):
    frame.box(parts["wall"], 0, span, -0.04, 1.77, -0.25, 0, faces=SOLID_FACES)
    frame.box(parts["base"], 0, span, 0.141, 0.63, 0.002, 0.017)
    frame.box(parts["cap"], 0, span, 1.745, 1.84, -0.275, 0.034, faces=SOLID_FACES)
    frame.box(solids, 0, span, -0.04, 1.84, -0.25, 0.017, faces=SOLID_FACES)
    for x in piers:
        frame.box(parts["wall"], x - 0.102, x + 0.102, 0.135, 1.91, -0.265, 0.062, faces=SOLID_FACES)
        frame.prism(parts["cap"], ((x - 0.117, 1.91), (x + 0.117, 1.91),
                                  (x + 0.082, 1.97), (x - 0.074, 1.97)), -0.28, 0.065)
    for y in (1.94, 2.43):
        frame.box(parts["iron"], 0.04, span - 0.04, y, y + 0.024, -0.066, -0.032)
    for x in np.arange(0.08, span - 0.04, 0.124):
        frame.prism(parts["iron"], ((x, 1.82), (x + 0.017, 1.82), (x + 0.017, 2.47),
                                   (x + 0.008, 2.52), (x, 2.47)), -0.058, -0.043)
    for i, x in enumerate(np.arange(0.16, span - 0.065, 0.28)):
        width = 0.036 + 0.024 * (i % 5) / 4
        height = 0.47 + 0.18 * (i % 6)
        frame.quad(parts["stain"], x, x + width, height, 1.737, 0.003)


def _roof_strip(frame, bucket, a, b, d0, d1, y0, y1, rise=0):
    frame_quad = (frame.p(a, y0, d0), frame.p(b, y0 + rise, d0),
                  frame.p(b, y1 + rise, d1), frame.p(a, y1, d1))
    bucket.face(frame_quad, UP)


def _stall_joins(frame, parts, solids):
    # Seams measured between the three existing stalls in the food kiosk frame.
    for a, b, d, high, color in ((-2.07, -1.285, 0.443, 2.47, "brick"),
                                  (1.285, 2.29, 0.323, 2.47, "wall")):
        frame.box(parts[color], a, b, GRADE, high, -1.73, d, faces=SOLID_FACES)
        frame.box(solids, a, b, GRADE - 0.015, high, -1.72, d, faces=SOLID_FACES)
        frame.box(parts["base"], a, b, GRADE, GRADE + 0.098, d, d + 0.014)
        for x in (a + 0.018, b - 0.102):
            frame.box(parts["jamb"], x, x + 0.083, GRADE + 0.093, high - 0.03, d, d + 0.036)
        frame.box(parts["timber"], a - 0.055, b + 0.052, high - 0.032, high + 0.045, -1.73, d + 0.042)
        for i, x in enumerate(np.arange(a - 0.095, b + 0.062, 0.12)):
            shade = "tin_edge" if i % 3 == 1 else "tin"
            _roof_strip(frame, parts[shade], x, x + 0.12, -1.78, d + 0.12,
                        high + 0.252, high + 0.097, 0.009 * (i % 2))

    for run in ((-4.69, -2.07), (-2.07, 1.285), (1.285, 5.53)):
        for i, a in enumerate(np.arange(*run, 0.16)):
            material = "tin_edge" if i % 4 == 0 else "tin"
            _roof_strip(frame, parts[material], a, min(a + 0.16, run[1]), -1.82, -0.91,
                        2.748 + 0.015 * (i % 3), 2.682 + 0.013 * (i % 2))


def build(collection, scene, keep_out):
    colors = {
        "wall": (0.64, 0.56, 0.43), "base": (0.47, 0.41, 0.33),
        "cap": (0.47, 0.42, 0.34), "stain": (0.34, 0.33, 0.24),
        "jamb": (0.70, 0.66, 0.53), "brick": (0.55, 0.34, 0.29),
        "timber": (0.28, 0.23, 0.17), "iron": (0.22, 0.22, 0.19),
        "tin": (0.37, 0.29, 0.25), "tin_edge": (0.51, 0.40, 0.33),
    }
    parts = {name: Bucket(f"hill_waroda_convent_link_{name}",
                          M(f"hill_waroda_convent_link_{name}", color, 0.88, **WEA), uv=1.4)
             for name, color in colors.items()}
    solids = Bucket("hill_waroda_convent_link_solids", parts["wall"].mat)
    _stall_joins(Frame(STALLS[1], TANGENT, OUTWARD), parts, solids)

    # The low wall comes out at the stalls from the surveyed inner boundary.
    frame, span = _edge((-20.94, -495.81), (-17.85, -495.59))
    _wall(frame, span, parts, solids, piers=(0.23, span - 0.25))
    # The shutter's cheek leads to the cabinet bank and the returning side wall.
    frame, span = _edge((-18.14, -511.16), (-17.42, -505.74))
    _wall(frame, span, parts, solids, piers=(0.24, 2.14, span - 0.24))
    frame, span = _edge((-21.05, -510.37), (-18.14, -511.16))
    _wall(frame, span, parts, solids, piers=(0.24, span - 0.23))

    for name, bucket in (*parts.items(), ("collision", solids)):
        points = np.asarray(bucket.v)
        frontage = np.column_stack((points[:, 0], -points[:, 1]))
        if keep_out.mask(frontage).any():
            raise ValueError(f"The convent stall frontage {name} overlaps a protected route.")
        obj = bucket.build(collection)
        collidable = name == "collision"
        obj["bandra_section"] = "collision" if collidable else "architecture"
        obj["bandra_collision"] = collidable
        yield obj
