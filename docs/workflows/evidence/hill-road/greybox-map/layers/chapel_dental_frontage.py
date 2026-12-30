"""Bring the ground-floor dental clinic and adjoining planting to Chapel Road."""

import math
import random

from L2_facades import Bucket, Frame, M, WEA


WAY_ID = 913464146
FRONT_START = (191.52, -388.62)
FRONT_END = (191.99, -382.45)
WIDTH = math.dist(FRONT_START, FRONT_END)
DEPTH = 6.25
GARDEN_END = WIDTH + 1.22
APRON_DEPTH = 0.24
MIN_WALKWAY = 0.84
_ALONG = tuple((b - a) / WIDTH for a, b in zip(FRONT_START, FRONT_END, strict=True))
FRONT = Frame(FRONT_START, _ALONG, (_ALONG[1], -_ALONG[0]))


def _outline(stations):
    return [(x, -z) for x, z, _ in (FRONT.p(a, 0.0, d) for a, d in stations)]


def road_clearance(scene):
    from shapely.geometry import LineString, Polygon

    road_edges = [LineString(road["xz"]).buffer(road["w"] * 0.5, cap_style="flat")
                  for road in scene["road_lines"] if road["name"] == "Chapel Road"]
    front = Polygon(_outline(((0.0, APRON_DEPTH), (GARDEN_END, APRON_DEPTH),
                              (GARDEN_END, -2.05), (WIDTH, -2.05), (WIDTH, -DEPTH), (0.0, -DEPTH))))
    clearance = min(front.distance(edge) for edge in road_edges)
    if clearance < MIN_WALKWAY:
        raise ValueError(f"The Chapel dental frontage leaves only {clearance:.2f} m for the pavement.")
    return clearance


def _garden(mats, solid):
    left, right = WIDTH + 0.10, GARDEN_END
    front, back = -0.02, -2.05
    for a0, a1, d0, d1 in ((left, right, front - 0.14, front), (left, right, back, back + 0.12),
                            (left, left + 0.12, back + 0.12, front - 0.14),
                            (right - 0.12, right, back + 0.12, front - 0.14)):
        FRONT.box(mats["planter"], a0, a1, 0.03, 0.43, d0, d1)
        FRONT.box(mats["coping"], a0, a1, 0.43, 0.48, d0, d1)
        FRONT.box(solid, a0, a1, 0.03, 0.48, d0, d1)
    FRONT.box(mats["soil"], left + 0.11, right - 0.11, 0.18, 0.35, back + 0.11, front - 0.11, "T")

    rng = random.Random(WAY_ID)
    for a, d, size in ((left + 0.36, -0.40, 0.25), (right - 0.36, -0.66, 0.25),
                       (left + 0.48, -1.04, 0.32), (right - 0.42, -1.57, 0.29)):
        for leaf in range(36):
            heading = rng.uniform(0.0, math.tau)
            reach = rng.uniform(0.20, 1.0) * size
            height = 0.43 + rng.uniform(0.08, 0.47)
            ca, cd = a + math.cos(heading) * reach, d + math.sin(heading) * reach
            da, dd = math.cos(heading) * size, math.sin(heading) * size
            leaf_bucket = mats["leaves_light"] if leaf % 4 == 0 else mats["leaves_dark"]
            leaf_bucket.face((FRONT.p(ca, height, cd), FRONT.p(ca + da * 0.24 + dd * 0.16, height + 0.075, cd + dd * 0.24 - da * 0.16),
                              FRONT.p(ca + da * 0.43, height + 0.11, cd + dd * 0.43),
                              FRONT.p(ca + da * 0.24 - dd * 0.16, height + 0.075, cd + dd * 0.24 + da * 0.16)),
                             (0.0, 0.0, 1.0))


def build(collection, scene):
    from solid_architecture import footprint_volume

    road_clearance(scene)
    palette = {
        "plaster": ((0.83, 0.80, 0.72), 0.91, WEA),
        "plinth": ((0.28, 0.31, 0.29), 0.86, WEA),
        "roof": ((0.55, 0.54, 0.47), 0.93, WEA),
        "glass": ((0.19, 0.30, 0.34), 0.32, {}),
        "frames": ((0.29, 0.34, 0.36), 0.65, {"metal": 0.18}),
        "trim": ((0.62, 0.72, 0.69), 0.84, {}),
        "sign": ((1.0, 1.0, 1.0), 0.68, {"tex": "shop_sign_15.png"}),
        "planter": ((0.43, 0.42, 0.34), 0.92, WEA),
        "coping": ((0.63, 0.61, 0.50), 0.91, WEA),
        "soil": ((0.23, 0.18, 0.12), 0.97, WEA),
        "leaves_dark": ((0.17, 0.29, 0.12), 0.82, {}),
        "leaves_light": ((0.27, 0.39, 0.13), 0.84, {}),
    }
    mats = {name: Bucket(f"ChapelDental_{name}", M(f"chapel_dental_{name}", color, roughness, **maps))
            for name, (color, roughness, maps) in palette.items()}
    solid = Bucket("ChapelDental_Solid", mats["plaster"].mat)
    for bucket in (mats["plinth"], solid):
        FRONT.box(bucket, 0.0, WIDTH, 0.015, 0.155, -DEPTH, APRON_DEPTH)
    for bucket in (mats["plaster"], solid):
        FRONT.box(bucket, 0.0, 0.15, 0.14, 3.33, -DEPTH, 0.0)
        FRONT.box(bucket, WIDTH - 0.15, WIDTH, 0.14, 3.33, -DEPTH, 0.0)
        FRONT.box(bucket, 0.15, WIDTH - 0.15, 2.52, 3.33, -0.20, 0.0)
    FRONT.box(mats["plaster"], 0.15, WIDTH - 0.15, 0.14, 3.33, -DEPTH, -DEPTH + 0.12)
    for bucket in (mats["roof"], solid):
        FRONT.box(bucket, -0.04, WIDTH + 0.04, 3.30, 3.45, -DEPTH, 0.16)

    # Close the clinic at the recessed glass doors while keeping the threshold walkable.
    FRONT.box(solid, 0.15, WIDTH - 0.15, 0.155, 2.52, -0.30, -0.21)
    FRONT.quad(mats["glass"], 0.29, WIDTH - 0.29, 0.43, 2.47, -0.205)
    for a0, a1 in ((0.15, 0.29), (WIDTH - 0.29, WIDTH - 0.15), (2.18, 2.29), (3.84, 3.95)):
        FRONT.box(mats["frames"], a0, a1, 0.155, 2.52, -0.24, 0.035)
    FRONT.box(mats["plaster"], 0.29, 2.18, 0.155, 0.43, -0.21, 0.0)
    FRONT.box(mats["plaster"], 3.95, WIDTH - 0.29, 0.155, 0.43, -0.21, 0.0)
    FRONT.quad(mats["glass"], 2.29, 3.84, 0.155, 0.43, -0.205)
    FRONT.box(mats["frames"], 3.028, 3.095, 0.155, 2.51, -0.24, 0.035)
    for a in (2.93, 3.15):
        FRONT.box(mats["trim"], a, a + 0.039, 0.84, 1.11, 0.025, 0.077)
    FRONT.box(mats["frames"], 0.15, WIDTH - 0.15, 2.43, 2.52, -0.21, 0.025)
    FRONT.box(mats["trim"], 0.17, WIDTH - 0.17, 2.60, 3.22, 0.0, 0.082)
    FRONT.quad(mats["sign"], 0.20, WIDTH - 0.20, 2.63, 3.19, 0.085,
               uv=[(1, 0), (0, 0), (0, 1), (1, 1)])
    _garden(mats, solid)

    result = []
    for bucket in (*mats.values(), solid):
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if bucket is solid else "architecture"
        if bucket is solid:
            obj["bandra_collision"] = True
        result.append(obj)
    core = _outline(((0.14, -0.30), (WIDTH - 0.14, -0.30),
                     (WIDTH - 0.14, -DEPTH + 0.06), (0.14, -DEPTH + 0.06)))
    result.append(footprint_volume(collection, "V1_ChapelDental_InnerVolume", core, 0.14, 3.32,
                                   mats["plaster"].mat, collision_only=True))
    return result
