"""Continuous original street painting on Cecilia Villa's lane wall."""

import math

import numpy as np


CECILIA_VILLA = 541428940
FRONT = ((321.89, -217.86), (312.23, -221.34))
RETURN = ((312.23, -221.34), (307.59, -208.44))
PAINT_BOTTOM = 0.20
PAINT_TOP = 5.57
PAINT_DEPTH = 0.014
RETURN_LENGTH = 3.50
# Iter-29 Clean Mural Canvas: shift the single service doorway cleanly to the far right margin
# outside the painted portrait face, and remove the barred grilles that sliced through the portrait!
DOOR = (8.62, 9.48, PAINT_BOTTOM, 2.34)
WINDOWS = ()
RETURN_WINDOW = None


def wall_vectors(edges):
    start, finish = edges
    length = math.dist(start, finish)
    tangent = tuple((b - a) / length for a, b in zip(start, finish))
    # The pinned footprint is clockwise in projected game coordinates.
    return tangent, (-tangent[1], tangent[0]), length


def facade_mask(vertices_xz, heights):
    """Select generated facade details within the two authored paint spans."""
    centers = vertices_xz.mean(axis=1)
    covered = np.zeros(len(centers), dtype=bool)
    low = heights.min(axis=1)
    for edges, span in ((FRONT, math.dist(*FRONT)), (RETURN, RETURN_LENGTH)):
        tangent, normal, _ = wall_vectors(edges)
        delta = centers - np.asarray(edges[0])
        along = delta @ tangent
        distance = delta @ normal
        covered |= ((along >= 0.010) & (along <= span - 0.010)
                    & (distance >= -0.13) & (distance <= 1.26)
                    & (low <= PAINT_TOP - 0.16))
    return covered


def paint(frame, bucket, span, physical_span, uv_span, holes):
    """Map one continuous image strip around the footprint without drawing across frames."""
    left, right = physical_span
    u0, u1 = uv_span
    columns = sorted({left, right, *(x for cut in holes for x in cut[:2])})
    rows = sorted({PAINT_BOTTOM, PAINT_TOP, *(y for cut in holes for y in cut[2:])})
    for a, b in zip(columns, columns[1:]):
        ua, ub = (u0 + min(1.0, max(0.0, x / span)) * (u1 - u0) for x in (a, b))
        for c, d in zip(rows, rows[1:]):
            x, y = (a + b) / 2, (c + d) / 2
            if any(lo < x < hi and low < y < high for lo, hi, low, high in holes):
                continue
            v0, v1 = ((h - PAINT_BOTTOM) / (PAINT_TOP - PAINT_BOTTOM) for h in (c, d))
            frame.quad(bucket, a, b, c, d, PAINT_DEPTH, uv=[(ua, v0), (ub, v0), (ub, v1), (ua, v1)])


def barred_window(frame, dark, trim, steel, hole):
    left, right, low, high = hole
    frame.quad(dark, left, right, low, high, 0.019)
    for a, b in ((left - 0.016, left + 0.052), (right - 0.052, right + 0.016)):
        frame.box(trim, a, b, low - 0.034, high + 0.038, 0.012, 0.063)
    for bottom, top in ((low - 0.045, low + 0.052), (high - 0.044, high + 0.029)):
        frame.box(trim, left, right, bottom, top, 0.012, 0.075)
    pieces = max(2, round((right - left) / 0.14))
    for index in range(1, pieces):
        x = left + (right - left) * index / pieces
        frame.box(steel, x - 0.012, x + 0.012, low + 0.04, high - 0.04, 0.040, 0.076)
    for height in (low + (high - low) * 0.34, low + (high - low) * 0.68):
        frame.box(steel, left + 0.042, right - 0.042, height - 0.012, height + 0.012, 0.045, 0.081)


def build(collection, scene):
    from L2_facades import Bucket, Frame, M

    building = next(building for building in scene["buildings"] if building["way"] == CECILIA_VILLA)
    ring = building["fp"]
    for index, pinned in ((4, FRONT), (5, RETURN)):
        for a, b in zip(pinned, ring[index:index + 2], strict=True):
            if math.dist(a, b) > 0.025:
                raise ValueError("The Chapel Road mural anchor must match the pinned footprint.")
    front_tangent, front_normal, width = wall_vectors(FRONT)
    side_tangent, side_normal, length = wall_vectors(RETURN)
    front = Frame(FRONT[0], front_tangent, front_normal)
    side = Frame(RETURN[0], side_tangent, side_normal)
    if length <= RETURN_LENGTH:
        raise ValueError("The Chapel Road mural return must stay inside the mapped run.")
    material = M("ranwar_village_mural_wrapped", (1, 1, 1), 0.95,
                 tex="chapel_mural_wrapped.png", normal="plaster_normal.png", normal_strength=0.24)
    painting = Bucket("V1_Chapel_Road_Painted_Wall", material)
    dark = Bucket("V1_Chapel_Painted_Wall_Window_Recess", M("chapel_mural_recess", (0.082, 0.077, 0.067), 0.81))
    trim = Bucket("V1_Chapel_Painted_Wall_Trim", M("chapel_mural_trim", (0.37, 0.28, 0.24), 0.91))
    steel = Bucket("V1_Chapel_Painted_Wall_Grilles", M("chapel_mural_wrought_iron", (0.17, 0.145, 0.135), 0.68, metal=0.3))
    door = Bucket("V1_Chapel_Painted_Wall_Door", M("chapel_mural_old_door", (0.44, 0.235, 0.26), 0.79,
                                                   tex="timber.jpg"))
    split = width / (width + RETURN_LENGTH)
    # Intersect the two offset paint planes over the corner instead of leaving exposed plaster.
    offset = PAINT_DEPTH * (1.0 - np.dot(front.n, side.n))
    front_miter = offset / np.dot(front.t, side.n)
    side_miter = offset / np.dot(side.t, front.n)
    paint(front, painting, width, (0.014, width + front_miter), (0.0, split), (*WINDOWS, DOOR))
    paint(side, painting, RETURN_LENGTH, (side_miter, RETURN_LENGTH - 0.014), (split, 1.0),
          (RETURN_WINDOW,) if RETURN_WINDOW is not None else ())
    for hole in WINDOWS:
        barred_window(front, dark, trim, steel, hole)
    if RETURN_WINDOW is not None:
        barred_window(side, dark, trim, steel, RETURN_WINDOW)
    a, b, low, high = DOOR
    front.box(trim, a - 0.043, b + 0.043, low - 0.02, high + 0.066, 0.009, 0.045)
    front.quad(door, a + 0.016, b - 0.016, low + 0.018, high - 0.027, 0.055)
    front.box(steel, a + 0.15, a + 0.265, 1.03, 1.056, 0.054, 0.115)
    result = [obj for bucket in (painting, dark, trim, steel, door) if (obj := bucket.build(collection)) is not None]
    for obj in result:
        obj["village_section"] = "architecture"
    return result
