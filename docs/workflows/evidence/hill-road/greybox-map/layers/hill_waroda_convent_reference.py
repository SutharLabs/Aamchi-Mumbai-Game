"""Reference-matched fixtures along the convent side of the Hill Road crossing."""

from math import cos, sin, tau

import numpy as np

from bandra_studio import write_sign
from hill_crossing_street_props import GRADE, OUTWARD, TANGENT
from L2_facades import Bucket, Frame, M, WEA


STALL_MAST = (-16.43, -499.37)
GUARDED_SAPLING = (-13.35, -507.35)
PARKING_SIGN = (-13.38, -512.10)
SOLID_FACES = "FKLRTB"


def _pole(frame, bucket, bottom, top, widths, sides=10):
    rings = []
    for (a, height, d), radius in zip((bottom, top), widths, strict=True):
        rings.append([frame.p(a + radius * cos(i * tau / sides), height,
                              d + radius * sin(i * tau / sides)) for i in range(sides)])
    low, high = rings
    for i in range(sides):
        j = (i + 1) % sides
        angle = (i + 0.5) * tau / sides
        normal = tuple(cos(angle) * t + sin(angle) * n for t, n in zip(frame.tb, frame.nb))
        bucket.face([low[i], low[j], high[j], high[i]], normal)
    bucket.face(high, (0, 0, 1))
    bucket.face(low, (0, 0, -1))


def _box(frame, part, a0, a1, y0, y1, d0, d1):
    frame.box(part, a0, a1, y0, y1, d0, d1, faces=SOLID_FACES)


def _mast(frame, parts, solids):
    _pole(frame, parts["metal"], (0, GRADE, 0), (0, GRADE + 5.21, 0), (0.068, 0.038))
    _pole(frame, parts["green_band"], (0, 1.19, 0), (0, 1.28, 0), (0.063, 0.062))
    _pole(frame, parts["base"], (0, GRADE - 0.01, 0), (0, GRADE + 0.13, 0), (0.100, 0.082))
    _box(frame, solids, -0.078, 0.078, GRADE - 0.01, 2.65, -0.078, 0.078)


def _sapling(frame, parts, solids):
    for i, (a0, a1, d0, d1) in enumerate(((-0.34, 0.34, -0.29, -0.19), (-0.34, 0.34, 0.19, 0.29),
                                          (-0.34, -0.25, -0.19, 0.19), (0.25, 0.34, -0.19, 0.19))):
        trim = parts["curb_yellow" if i in (1, 2) else "base"]
        _box(frame, trim, a0, a1, GRADE - 0.01, GRADE + 0.091, d0, d1)
        _box(frame, solids, a0, a1, GRADE - 0.01, GRADE + 0.091, d0, d1)
    _box(frame, parts["soil"], -0.25, 0.25, GRADE - 0.01, GRADE + 0.019, -0.19, 0.19)
    stem = ((0, 0.164, 0), (-0.051, 0.97, 0.011), (0.009, 1.67, -0.056), (0.055, 2.25, -0.10))
    for i, (low, high) in enumerate(zip(stem, stem[1:])):
        _pole(frame, parts["wood"], low, high, ((0.034, 0.021, 0.013)[i], (0.021, 0.013, 0.006)[i]), sides=7)
    for root, tip in ((stem[1], (-0.24, 1.71, -0.045)), (stem[2], (0.31, 2.19, 0.07)),
                      (stem[2], (-0.15, 2.15, -0.19))):
        _pole(frame, parts["wood"], root, tip, (0.012, 0.003), sides=6)
    for a, d in ((-0.23, 0.15), (0.21, 0.14), (-0.04, -0.15)):
        _pole(frame, parts["metal_dark"], (a, GRADE, d), (0.81 * a, 1.15, 0.83 * d), (0.011, 0.009))
    for y in (0.51, 0.88):
        _box(frame, parts["metal_dark"], -0.225, 0.211, y, y + 0.017, 0.119, 0.134)
    _box(frame, solids, -0.154, 0.154, GRADE, 1.14, -0.117, 0.117)


def _no_parking(frame, parts, solids):
    ground = 0.103
    _pole(frame, parts["metal"], (0, ground, 0), (0, ground + 2.22, 0), (0.026, 0.024))
    _box(frame, solids, -0.036, 0.036, ground - 0.014, 2.28, -0.035, 0.036)
    center = 2.11
    for name, radius, rear, front in (("metal_dark", 0.24, 0.026, 0.049), ("red", 0.229, 0.048, 0.052),
                                       ("white", 0.184, 0.051, 0.055)):
        disc = tuple((radius * cos(i * tau / 36), center + radius * sin(i * tau / 36)) for i in range(36))
        frame.prism(parts[name], disc, rear, front)
    write_sign(frame, parts["metal_dark"], "P", 0.0, 2.011, 0.058, 0.152, 0.191)
    frame.prism(parts["red"], ((-0.168, 1.983), (-0.144, 1.955), (0.165, 2.217),
                              (0.142, 2.245)), 0.061, 0.065)
    _box(frame, parts["white"], -0.242, 0.242, 1.44, 1.778, 0.026, 0.052)
    write_sign(frame, parts["red"], "NO PARKING", 0.0, 1.612, 0.054, 0.401, 0.084)
    for i, width in enumerate((0.31, 0.29)):
        frame.quad(parts["metal_dark"], -width / 2, width / 2, 1.494 + 0.036 * i, 1.501 + 0.036 * i, 0.054)


def build(collection, scene, keep_out):
    colors = {
        "metal": (0.47, 0.44, 0.40), "metal_dark": (0.22, 0.20, 0.17),
        "base": (0.33, 0.29, 0.24), "green_band": (0.18, 0.38, 0.30),
        "curb_yellow": (0.72, 0.53, 0.19), "soil": (0.37, 0.28, 0.18),
        "wood": (0.25, 0.18, 0.11), "red": (0.65, 0.14, 0.13),
        "white": (0.81, 0.79, 0.70),
    }
    parts = {name: Bucket(f"hill_waroda_convent_reference_{name}",
                          M(f"hill_waroda_convent_reference_{name}", color, 0.87, **WEA), uv=0.65)
             for name, color in colors.items()}
    solids = Bucket("hill_waroda_convent_reference_solids", parts["base"].mat)
    for anchor, fixture in ((STALL_MAST, _mast), (GUARDED_SAPLING, _sapling), (PARKING_SIGN, _no_parking)):
        fixture(Frame(anchor, TANGENT, OUTWARD), parts, solids)

    for name, bucket in (*parts.items(), ("collision", solids)):
        points = np.asarray(bucket.v)
        if keep_out.mask(np.column_stack((points[:, 0], -points[:, 1]))).any():
            raise ValueError(f"Convent reference fixture {name} enters a protected lane.")
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if name == "collision" else "props"
        obj["bandra_collision"] = name == "collision"
        yield obj
