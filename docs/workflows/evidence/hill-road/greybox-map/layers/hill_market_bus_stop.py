"""Place the reusable Heritage Red shelter and its separate stop flag on Hill Road."""

import numpy as np

from best_bus_stop_kit import build_best_bus_stop
from hill_crossing_street_props import GRADE, OUTWARD, TANGENT
from L2_facades import Bucket, Frame, M, WEA


HILL_MARKET_STOP = {
    "slug": "hill_road_market",
    "variant": "heritage_red",
    "material_prefix": "V_Heritage_HillMarket",
    "header_tex": "best_stop_header_hill_road.png",
    "advert_tex": "best_stop_advert_hill_road.png",
    "game_xz": (-13.06, -486.85),
    "yaw_deg": 94.65,
    "footway_y": GRADE,
    "skip_bay_markings": True,
}


def build_stop_flag(collection):
    tones = {
        "steel": (0.30, 0.27, 0.24),
        "metal": (0.49, 0.46, 0.41),
        "blue": (0.14, 0.29, 0.50),
        "yellow": (0.85, 0.68, 0.22),
        "white": (0.78, 0.74, 0.61),
    }
    parts = {key: Bucket(key, M(f"hill_market_shelter_{key}", color, 0.85, **WEA))
             for key, color in tones.items()}
    solids = Bucket("flag_collision", parts["metal"].mat)
    frame = Frame((-13.12, -493.1), TANGENT, OUTWARD)

    def box(part, along, height, depth):
        frame.box(part, *along, GRADE + height[0], GRADE + height[1], *depth, faces="FKLRTB")

    for along in ((-0.28, -0.23), (0.24, 0.29)):
        for part in (parts["metal"], solids):
            box(part, along, (-0.025, 2.18), (-0.027, 0.027))
    box(parts["steel"], (-0.34, 0.34), (1.54, 2.19), (-0.035, 0.045))
    box(parts["white"], (-0.326, 0.326), (1.552, 2.177), (0.044, 0.058))
    box(parts["blue"], (-0.20, 0.325), (1.98, 2.17), (0.057, 0.062))
    box(parts["yellow"], (-0.32, -0.20), (1.98, 2.17), (0.057, 0.063))
    for level in (1.67, 1.76, 1.87):
        box(parts["metal"], (-0.257, 0.228), (level, level + 0.018), (0.058, 0.063))

    for name, part in (*parts.items(), ("collision", solids)):
        obj = part.build(collection)
        obj.name = f"V1_HillMarketStopFlag_{name}"
        obj["bandra_section"] = "collision" if name == "collision" else "props"
        obj["bandra_collision"] = name == "collision"
        yield obj


def build(collection, keep_out):
    shelter = build_best_bus_stop(collection, HILL_MARKET_STOP)
    flag = list(build_stop_flag(collection))
    for obj in shelter + flag:
        positions = np.array([(v.co.x, -v.co.y) for v in obj.data.vertices])
        if keep_out.mask(positions).any():
            raise ValueError(f"{obj.name} overlaps a protected lane at Hill Road Market.")
    return shelter + flag
