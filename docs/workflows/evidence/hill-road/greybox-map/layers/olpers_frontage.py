"""Olpers timber verandah on the pinned Waroda Road footprint."""

import math

import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from ranwar_footprint_infill import street_front


WAY_ID = 357472126
FOOTPRINT = ((161.63, -357.82), (162.59, -366.50), (148.99, -368.02), (148.02, -359.33))
PHOTO = "https://www.google.com/maps/@?api=1&map_action=pano&pano=-xGRDLQyzLx6t-SGyUKyZw&heading=218"
VENTED_FLOOR = 3.12
EAVE = 5.92
RIDGE = 7.66
UPPER_RECESS = 0.50


def geometry():
    footprint = orient(Polygon(FOOTPRINT), sign=1.0)
    front = street_front(footprint, 38.0)
    ring = list(footprint.exterior.coords)[:-1]
    start = ring.index(front[0])
    return (*ring[start:], *ring[:start])


def facade_mask(vertices_xz, heights):
    """Retire old upper frontage dressing around the Olpers verandah face."""
    first, second, *_ = geometry()
    tangent = np.subtract(second, first)
    length = np.linalg.norm(tangent)
    tangent /= length
    outward = np.array((tangent[1], -tangent[0]))
    relative = vertices_xz.mean(axis=1) - first
    along, depth = relative @ tangent, relative @ outward
    return ((along >= 0.08) & (along <= length - 0.08) & (depth >= -0.28) & (depth <= 0.73)
            & (heights.min(axis=1) >= 2.75) & (heights.min(axis=1) < 6.8))


def replace_olpers(originals, scene, collection):
    """Retain the original ground outline and lower threshold positions."""
    from mathutils import Vector

    from L2_facades import Bucket, Frame, M
    from chapel_aryan_neighbor import _gallery_rail, _ridge_caps, _tile_slope

    mapped = next(row for row in scene["buildings"] if row["way"] == WAY_ID)
    if Polygon(mapped["fp"]).symmetric_difference(Polygon(FOOTPRINT)).area > 0.001:
        raise ValueError("Olpers must match the pinned building outline before rebuilding its roof.")
    legacy = [obj for obj in originals if obj.name.startswith(f"T2_{WAY_ID}_")]
    if len(legacy) != 1:
        raise ValueError("Could not identify the original Olpers building.")

    materials = {
        "lime": M("olpers_limewash", (0.93, 0.84, 0.73), 0.95, tex="chapel_timber_limewash_painted.png"),
        "wood": M("olpers_gallery_timber", (0.79, 0.58, 0.40), 0.89, tex="chapel_timber_timber_painted.png"),
        "deck": M("olpers_gallery_deck", (0.57, 0.42, 0.31), 0.88, tex="chapel_timber_timber_painted.png"),
        "paint": M("olpers_decorative_cream", (0.92, 0.88, 0.76), 0.84, tex="chapel_timber_rail_painted.png"),
        "cap": M("olpers_roof_ridge", (0.39, 0.28, 0.21), 0.90),
        "tile": M("olpers_weathered_grey_brown_tile", (0.67, 0.61, 0.53), 0.91, tex="bandra_clay_tile.png",
                  normal="bandra_clay_tile_normal.png", normal_strength=0.7),
        "glass": M("olpers_recess_glass", (0.11, 0.14, 0.14), 0.46),
    }
    mesh = {key: Bucket(f"V1_Olpers_{key}", material, uv=2.7) for key, material in materials.items()}
    corners = geometry()
    edges = []
    for a, b in zip(corners, (*corners[1:], corners[0]), strict=True):
        span = math.dist(a, b)
        dx, dz = (b[0] - a[0]) / span, (b[1] - a[1]) / span
        edges.append((Frame(a, (dx, dz), (dz, -dx)), span))
    front, width = edges[0]
    for frame, span in edges:
        frame.quad(mesh["lime"], 0.0, span, 0.005, VENTED_FLOOR, 0.0)
        if frame is not front:
            frame.quad(mesh["lime"], 0.0, span, VENTED_FLOOR, EAVE, 0.0)

    left, right = 0.25, width - 0.25
    front.quad(mesh["lime"], 0.0, left, VENTED_FLOOR, EAVE, 0.0)
    front.quad(mesh["lime"], right, width, VENTED_FLOOR, EAVE, 0.0)
    front.box(mesh["lime"], left - 0.04, left, VENTED_FLOOR, EAVE, -UPPER_RECESS, 0.0, faces="R")
    front.box(mesh["lime"], right, right + 0.04, VENTED_FLOOR, EAVE, -UPPER_RECESS, 0.0, faces="L")
    front.quad(mesh["wood"], left, right, VENTED_FLOOR, EAVE, -UPPER_RECESS)
    front.box(mesh["deck"], left, right, VENTED_FLOOR - 0.12, VENTED_FLOOR,
              -UPPER_RECESS, -0.025, faces="FLRTB")
    front.box(mesh["wood"], left, right, 5.58, 5.75, -UPPER_RECESS, -0.025)
    for fraction in (0.05, 0.28, 0.51, 0.74, 0.95):
        x = left + (right - left) * fraction
        front.box(mesh["wood"], x - 0.063, x + 0.063, VENTED_FLOOR, 5.62, -0.15, -0.02)
    # Reuse the patterned iron work from the nearby surveyed timber verandah.
    x, y, _ = front.p(0.0, 0.0, -0.06)
    rail_frame = Frame((x, -y), front.t, front.n)
    _gallery_rail(rail_frame, mesh["paint"], left + 0.12, right - 0.12, 3.19, 4.06)
    for fraction in (0.23, 0.51, 0.77):
        x = fraction * width
        front.quad(mesh["paint"], x - 0.61, x + 0.61, 3.98, 5.31, -0.475)
        front.quad(mesh["glass"], x - 0.54, x + 0.54, 4.05, 5.24, -0.466)

    # Keep both roof eaves inside the parcel. The upper wall is recessed behind
    # the real verandah, so its slab, posts and small gable read as a projection.
    a, b, c, d = (Vector((x, -z, EAVE)) for x, z in corners)
    ridge_a = (a + b) * 0.5
    ridge_b = (c + d) * 0.5
    ridge_a.z = RIDGE
    ridge_b.z = RIDGE
    _tile_slope(mesh["tile"], mesh["wood"], (a, d, ridge_b, ridge_a))
    _tile_slope(mesh["tile"], mesh["wood"], (c, b, ridge_a, ridge_b))
    _ridge_caps(mesh["cap"], ridge_a, ridge_b)
    mesh["wood"].face((a, b, ridge_a), front.nb)
    mesh["wood"].face((c, d, ridge_b), edges[2][0].nb)
    for column in np.linspace(width * .12, width * .88, 19):
        head = EAVE + (RIDGE - EAVE) * (1 - abs(column - width * .5) / (width * .5)) - .05
        front.box(mesh["deck"], column - 0.013, column + 0.013, EAVE + .04, head, -0.028, -0.006)

    center = width * 0.58
    half = min(1.55, width * 0.23)
    small_low, small_high = 5.13, 6.29
    tip = Vector(front.p(center, small_high, -0.04))
    tail = Vector(front.p(center, small_high + 0.13, -1.19))
    corners = [Vector(front.p(x, small_low, range_end)) for x in (center - half, center + half)
               for range_end in (-0.04, -1.19)]
    p, q, r, s = corners
    _tile_slope(mesh["tile"], mesh["wood"], (p, q, tail, tip))
    _tile_slope(mesh["tile"], mesh["wood"], (s, r, tip, tail))
    _ridge_caps(mesh["cap"], tip, tail)
    mesh["wood"].face((p, r, tip), front.nb)
    for left_handed in (-1.0, 1.0):
        for index in range(15):
            p0, p1 = index / 15, (index + 1) / 15
            x0, x1 = center + left_handed * half * p0, center + left_handed * half * p1
            y0 = small_high + (small_low - small_high) * p0
            y1 = small_high + (small_low - small_high) * p1
            xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            mesh["paint"].face([front.p(x0, y0, -0.025), front.p(x1, y1, -0.025),
                                front.p(x1, y1 - 0.10, -0.025), front.p(xm, ym - 0.155, -0.025),
                                front.p(x0, y0 - 0.10, -0.025)], front.nb)

    additions = []
    for name, bucket in mesh.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj["bandra_section"] = "architecture"
            if name in {"lime", "wood", "deck"}:
                obj["bandra_collision"] = True
            if name == "lime":
                # Retain the road-side trim already applied to the previous shell.
                obj["clip_to_frontage"] = True
            obj["source_osm_way"] = WAY_ID
            additions.append(obj)
    print("OLPERS_FRONTAGE", WAY_ID, "deck recessed 0.50 m, exterior timber and two gables", flush=True)
    return [obj for obj in originals if obj not in legacy and not obj.name.startswith(f"L3_tank_{WAY_ID}_")] + additions
