"""Fit the Variety Emporium frontage and supported street wiring at 131 Bazar Road."""

import math

from mathutils import Vector
import numpy as np
from shapely.geometry import LineString, Point

from L2_facades import Bucket, M, PLA, WEA
from bandra_studio import write_sign
from ranwar_junction_shop_signs import street_frame


VARIETY_WAY = 1422164506
STREET_EDGE = ((148.07, -488.59), (147.70, -495.12))
ENTRY = (147.81, -493.24)
ENTRY_WIDTH = 1.00
UTILITY_POLE = (146.70, -496.08)


def facade_mask(vertices_xz, heights):
    start, end = map(np.asarray, STREET_EDGE)
    length = np.linalg.norm(end - start)
    direction = (end - start) / length
    normal = np.array((-direction[1], direction[0]))
    centers = vertices_xz.mean(axis=1) - start
    along, outward = centers @ direction, centers @ normal
    return ((along > length - 3.25) & (along < length - 0.04)
            & (outward > -0.05) & (outward < 0.64)
            & (heights.min(axis=1) > 2.28) & (heights.max(axis=1) < 3.04))


def member(bucket, a, b, radius, sides=7):
    start, end = Vector(a), Vector(b)
    direction = (end - start).normalized()
    cross = direction.cross(Vector((0.0, 0.0, 1.0)))
    if cross.length < 0.01:
        cross = direction.cross(Vector((0.0, 1.0, 0.0)))
    side = cross.normalized()
    up = direction.cross(side)
    ring = [radius * (side * math.cos(index * math.tau / sides) + up * math.sin(index * math.tau / sides))
            for index in range(sides)]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        bucket.face([tuple(start + p), tuple(start + q), tuple(end + q), tuple(end + p)], tuple((p + q).normalized()))


def drooping_cable(bucket, a, b, drop):
    first, last = Vector(a), Vector(b)
    points = [first.lerp(last, i / 11) - Vector((0.0, 0.0, drop * math.sin(math.pi * i / 11)))
              for i in range(12)]
    for start, end in zip(points, points[1:]):
        member(bucket, start, end, 0.010, sides=5)


def fixtures(models, scene, keep_out):
    point = Point(UTILITY_POLE)
    line = next(road for road in scene["road_lines"] if road["name"] == "Bazar Road")
    vicinity = np.array([(UTILITY_POLE[0] + dx, UTILITY_POLE[1] + dz)
                         for dx, dz in ((-0.22, 0.0), (0.22, 0.0), (0.0, -0.22), (0.0, 0.22))])
    if keep_out.mask(vicinity).any() or LineString(line["xz"]).distance(point) < line["w"] * 0.5 + 0.24:
        raise ValueError("The Bazar cable pole crosses the protected walking or driving route.")

    x, z = UTILITY_POLE
    xy = (x, -z)
    member(models["utility"], (*xy, -0.045), (x + 0.035, -z + 0.075, 7.72), 0.090, sides=10)
    member(models["collision"], (*xy, -0.034), (*xy, 2.18), 0.089)
    member(models["utility"], (*xy, -0.026), (*xy, 0.20), 0.125, sides=9)
    for i in range(3):
        center = Vector((x + 0.18 + i * 0.029, -z + 0.020, 5.12 + i * 0.027))
        points = [center + Vector((0.0, 0.29 * math.cos(j * math.tau / 17), 0.235 * math.sin(j * math.tau / 17)))
                  for j in range(17)]
        for a, b in zip(points, points[1:] + points[:1]):
            member(models["cable"], a, b, 0.010, sides=5)
    member(models["cable"], (x + 0.045, -z + 0.04, 5.45), (x + 0.253, -z + 0.036, 5.38), 0.014)
    # End each span on the pole and a visible wall bracket at the opposite corner.
    for i in range(2):
        anchor = (151.21 - 0.046 * i, 495.04 + i * 0.63, 7.00 + 0.25 * i)
        member(models["utility"], (anchor[0] + 0.16, anchor[1], anchor[2]), anchor, 0.019)
        drooping_cable(models["cable"], (x + 0.035, -z + 0.06, 7.39 + 0.17 * i), anchor, 0.40 + 0.15 * i)


def doorway_surround(front, models, left, right, entry, scene, keep_out):
    jamb_left = entry - 0.5 * ENTRY_WIDTH - 0.105
    jamb_right = entry + 0.5 * ENTRY_WIDTH + 0.105
    if not left < jamb_left < jamb_right < right:
        raise ValueError("Review Variety after changing the mapped store doorway.")

    first_vertices = {key: len(bucket.v) for key, bucket in models.items()}
    # Painted side panel and narrow dark display returns share the portal.
    for a, b in ((left + 0.03, jamb_left), (jamb_right, right - 0.08)):
        front.box(models["reveal"], a, b, 0.10, 2.355, 0.008, 0.064)
        front.box(models["wine"], a, a + 0.075, 0.10, 2.355, 0.031, 0.089)
        front.box(models["wine"], b - 0.081, b, 0.10, 2.355, 0.031, 0.093)
        front.box(models["wine"], a, b, 2.27, 2.357, 0.025, 0.092)
    a, b = left + 0.141, jamb_left - 0.106
    front.box(models["buff"], a, b, 0.83, 2.18, 0.061, 0.084)
    for y in (1.04, 1.28, 1.50, 1.72, 1.93, 2.065):
        front.quad(models["maroon"], a + 0.040, b - 0.047, y, y + 0.024, 0.088)
    a, b = jamb_right + 0.107, right - 0.196
    front.quad(models["dark_glass"], a, b, 0.55, 2.20, 0.068)
    for y in (0.62, 1.13, 1.64, 2.13):
        front.box(models["trim"], a, b, y - 0.01, y + 0.01, 0.067, 0.079)
    front.box(models["wine"], a + (b - a) * 0.48, a + (b - a) * 0.54, 0.55, 2.20, 0.066, 0.092)

    vertices = np.asarray([point for key, bucket in models.items()
                           for point in bucket.v[first_vertices[key]:]])
    xz = vertices[:, (0, 1)] * (1, -1)
    station = (xz - front.o) @ front.t
    lane = next(line for line in scene["road_lines"] if line["name"] == "Bazar Road")
    path = LineString(lane["xz"])
    if (keep_out.mask(xz).any() or ((station > jamb_left + 1e-6) & (station < jamb_right - 1e-6)).any()
            or any(path.distance(Point(point)) < 0.5 * lane["w"] for point in xz)):
        raise ValueError("Variety door surround crossed the protected entry or mapped street.")


def build(collection, scene, keep_out):
    building = next(b for b in scene["buildings"] if b["way"] == VARIETY_WAY)
    front, length = street_frame(building, STREET_EDGE, (150.3, -492.0))
    palette = {
        "paint": ((0.81, 0.729, 0.54), PLA), "maroon": ((0.49, 0.145, 0.109), WEA),
        "ink": ((0.185, 0.244, 0.361), {}), "trim": ((0.41, 0.258, 0.191), WEA),
        "wine": ((0.398, 0.129, 0.108), WEA), "reveal": ((0.178, 0.123, 0.101), {}),
        "buff": ((0.738, 0.583, 0.277), WEA), "dark_glass": ((0.204, 0.236, 0.184), {}),
        "utility": ((0.46, 0.438, 0.39), WEA), "cable": ((0.105, 0.093, 0.078), {}),
        "beads": ((0.42, 0.471, 0.14), {}), "collision": ((0.46, 0.438, 0.39), {}),
    }
    models = {key: Bucket(f"Bazar131Variety_{key}", M(f"bazar_131_variety_{key}", color, 0.89, **finish))
              for key, (color, finish) in palette.items()}
    # The photographed shop adjoins the Laxmi parcel. The existing doorway remains in its mapped bay.
    left, right = length - 3.20, length - 0.15
    front.box(models["paint"], left, right, 2.37, 2.89, -0.02, 0.093)
    front.box(models["maroon"], left - 0.045, right + 0.046, 2.895, 2.970, -0.022, 0.251)
    front.box(models["trim"], left - 0.04, right + 0.04, 2.357, 2.378, 0.001, 0.108)
    center = (left + right) * 0.5
    write_sign(front, models["ink"], "VARIETY EMPORIUM", center, 2.551, 0.096, right - left - 0.15, 0.205)
    for i in range(18):
        along = left + 0.065 + (right - left - 0.13) * i / 17
        sag = 0.08 * math.sin(math.pi * (i % 6) / 5)
        front.box(models["beads"], along - 0.022, along + 0.022, 2.29 - sag, 2.37 - sag * 0.6, 0.103, 0.129)

    entry = (np.asarray(ENTRY) - front.o) @ front.t
    doorway_surround(front, models, left, length - 0.37, entry, scene, keep_out)
    fixtures(models, scene, keep_out)
    result = []
    for key, bucket in models.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "collision" if key == "collision" else "architecture"
        if key == "collision":
            obj["bandra_collision"] = True
        result.append(obj)
    return result
