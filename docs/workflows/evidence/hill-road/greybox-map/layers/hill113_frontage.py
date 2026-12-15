"""Sham's Palace across from Old Street Café, in the 113 Hill Road reference.

Plan from the pinned OSM way. Elevations and compound walls are original meshes
interpreted from the February 2026 reference, with modelled materials and trim.
"""

import math

import numpy as np

from L2_facades import Bucket, Frame, M
from carmel_gate_one import SCHOOL_FOOTPRINT, SCHOOL_WAY, SOURCE_HEIGHT, build_school_wing
from reviewed_access import SHAMS_PALACE_FOOTPRINT as FOOTPRINT
from shams_carmel_frontage import ADDRESS_PIER, gate_frontage_frame, terrace_frame
from shams_palace_driveway import build as build_shams_driveway
from wanton_block_frontages import (FERNS_FOOTPRINT, FERNS_WAY, STOREFRONT_OPENING_HEIGHT, STOREFRONTS,
                                    best_stop, fern_mansion, shop_row)
from wanton_house_frontage import FRONT_OPENING, OPENING_HEIGHT, SIDE_OPENING, build as build_wanton_house


WAY_ID = 255362038
WAY_IDS = {WAY_ID, FERNS_WAY, SCHOOL_WAY}
ROOF_HEIGHT = 24.40
MAIN_LEVELS = (9.45, 12.46, 15.47, 18.48, 21.49)
LOWER_LEVELS = (3.21, 6.27)
MATERIALS = {
    "wall": ((0.83, 0.815, 0.775), 0.88),
    "recess": ((0.63, 0.62, 0.566), 0.90),
    "cream": ((0.93, 0.912, 0.864), 0.81),
    "band": ((0.34, 0.43, 0.415), 0.75),
    "glass": ((0.235, 0.287, 0.266), 0.35),
    "metal": ((0.23, 0.222, 0.194), 0.65, 0.32),
    "roof": ((0.52, 0.509, 0.465), 0.90),
    "rust": ((0.455, 0.234, 0.170), 0.84),
}


def wall_frame(start, end):
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end))
    return Frame(start, tangent, (tangent[1], -tangent[0])), length


def footprint_facade_mask(vertices_xz, heights, outline, original_height):
    centers = vertices_xz.mean(axis=1)
    footprint = np.asarray(outline)
    result = np.zeros(len(centers), dtype=bool)
    near = np.flatnonzero(
        np.all((centers >= footprint.min(axis=0) - 1.6)
               & (centers <= footprint.max(axis=0) + 1.6), axis=1)
        & (heights.min(axis=1) <= original_height + 0.5)
    )
    for start, end in plan_edges(outline):
        frame, length = wall_frame(start, end)
        relative = centers[near] - start
        along = relative @ frame.t
        depth = relative @ frame.n
        result[near[(along >= -0.05) & (along <= length + 0.05) & (depth >= -0.18) & (depth <= 1.60)]] = True
    return result


def facade_mask(vertices_xz, heights):
    """Suppress the two replaced source ways' combined facade meshes and cards."""
    return (footprint_facade_mask(vertices_xz, heights, FOOTPRINT, ROOF_HEIGHT)
            | footprint_facade_mask(vertices_xz, heights, FERNS_FOOTPRINT, 24.40)
            | footprint_facade_mask(vertices_xz, heights, SCHOOL_FOOTPRINT, SOURCE_HEIGHT))


def rounded_plan(left, right, front, back, radii):
    corners = (
        (left, front, 1, 1), (right, front, -1, 1),
        (right, back, -1, -1), (left, back, 1, -1),
    )
    points = []
    for quarter, ((a, d, along, depth), radius) in enumerate(zip(corners, radii)):
        center_a, center_d = a + radius * along, d + radius * depth
        steps = 8 if radius >= 1.0 else 3
        for i in range(steps + 1):
            angle = math.pi * (1 + (quarter + i / steps) / 2)
            points.append((center_a + radius * math.cos(angle), center_d + radius * math.sin(angle)))
    return points


def plan_edges(points):
    return zip(points, (*points[1:], points[0]))


def flat_face(bucket, frame, plan, height, up):
    bucket.face([frame.p(a, height, -d) for a, d in plan], (0.0, 0.0, up))


def edge_face(bucket, frame, start, finish, low, high, upper_start=None, upper_finish=None):
    a, d = start
    b, e = finish
    c, f = upper_finish or finish
    g, h = upper_start or start
    along, inward = e - d, a - b
    length = math.hypot(along, inward)
    normal = tuple((t * along - n * inward) / length for t, n in zip(frame.tb, frame.nb))
    bucket.face([frame.p(a, low, -d), frame.p(b, low, -e), frame.p(c, high, -f), frame.p(g, high, -h)], normal)


def layered_slab(frame, materials, at, outline, profile):
    previous = None
    for height, inset, finish in profile:
        plan = outline(inset)
        if previous is None:
            flat_face(materials[finish], frame, plan, at + height, -1.0)
        else:
            prior_height, prior_plan = previous
            for (a, b), (c, d) in zip(plan_edges(prior_plan), plan_edges(plan)):
                edge_face(materials[finish], frame, a, b, at + prior_height, at + height, c, d)
        previous = (height, plan)
    flat_face(materials[profile[-1][2]], frame, plan, at + height, 1.0)


def rail_line(frame, material, plan, height, detailed=True):
    # Both visible sides of the rounded corner. The last segment returns into the core wall.
    edges = [(a, b) for a, b in plan_edges(plan) if min(*a, *b) < -0.10]
    for a, b in edges:
        length = math.dist(a, b)
        tangent = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        origin = frame.p(a[0], 0.0, -a[1])
        axis = tuple(t * tangent[0] - n * tangent[1] for t, n in zip(frame.t, frame.n))
        rail = Frame((origin[0], -origin[1]), axis, (axis[1], -axis[0]))
        rail.box(material, 0.0, length, height + 0.07, height + 0.20, -0.10, 0.10, faces="FKTB")
        rail.box(material, 0.0, length, height + 0.81, height + 0.91, -0.12, 0.12, faces="FKTB")
        count = max(1, round(length / 0.37))
        for i in range(count):
            middle = (i + 0.5) * length / count
            if detailed:
                # Splayed ends and a thicker centre at each painted baluster.
                profile = ((0.075, 0.19), (0.037, 0.29), (0.057, 0.54), (0.070, 0.82))
                shape = [(middle - width, height + y) for width, y in profile]
                shape.extend((middle + width, height + y) for width, y in reversed(profile))
                rail.prism(material, shape, -0.052, 0.052, skip=(3, 7))
            else:
                rail.box(material, middle - 0.043, middle + 0.043, height + 0.19, height + 0.84,
                         -0.049, 0.049, faces="FKLR")


def glazing(frame, glass, trim, center, width, low, high, depth=0.03):
    a, b = center - width / 2, center + width / 2
    frame.quad(glass, a, b, low, high, depth)
    frame.box(trim, a - 0.07, b + 0.07, low - 0.07, low + 0.032, depth - 0.04, depth + 0.15)
    frame.box(trim, a - 0.055, b + 0.055, high - 0.034, high + 0.057, depth - 0.04, depth + 0.084)
    for post in (a, center, b):
        frame.box(trim, post - 0.027, post + 0.027, low, high, depth - 0.015, depth + 0.065)


def tall_grille(frame, metal, start, end, floor, depth):
    frame.box(metal, start, end, floor + 1.06, floor + 1.13, depth - 0.03, depth + 0.04)
    frame.box(metal, start, end, floor + 2.44, floor + 2.50, depth - 0.03, depth + 0.04)
    count = max(2, round((end - start) / 0.30))
    for i in range(count + 1):
        at = start + (end - start) * i / count
        frame.box(metal, at - 0.014, at + 0.014, floor + 1.08, floor + 2.45,
                  depth - 0.022, depth + 0.025, faces="FKLR")
    # Close left and right side returns of the upper safety grille solidly back to the host wall!
    for end_a in (start, end):
        frame.box(metal, end_a - 0.024, end_a + 0.024, floor + 1.06, floor + 1.13, 0.0, depth + 0.04)
        frame.box(metal, end_a - 0.024, end_a + 0.024, floor + 2.44, floor + 2.50, 0.0, depth + 0.04)
        for sd in (0.18, 0.38):
            frame.box(metal, end_a - 0.014, end_a + 0.014, floor + 1.08, floor + 2.45,
                      sd - 0.016, sd + 0.016, faces="FKLR")


def main_balconies(frame, east, buckets):
    def corner(inset):
        return rounded_plan(-1.56 + inset, 13.22 - inset, -1.72 + inset, 7.70 - inset,
                            (2.52 - inset, 0.91 - inset, 0.48, 0.52))

    def west(inset):
        return rounded_plan(13.58 + inset, 22.36 - inset, -1.02 + inset, 1.31 - inset,
                            (0.95 - inset, 0.76 - inset, 0.30, 0.30))

    for i, floor in enumerate(MAIN_LEVELS):
        profile = ((-0.49, 0.13, "recess"), (-0.37, 0.12, "band"), (-0.28, 0.075, "band"),
                   (-0.19, 0.04, "cream"), (0.0, 0.0, "cream")) if i == 0 else (
                       (-0.32, 0.15, "recess"), (-0.25, 0.09, "cream"), (0.0, 0.0, "cream"))
        layered_slab(frame, buckets, floor, corner, profile)
        layered_slab(frame, buckets, floor - 0.11, west, ((-0.24, 0.08, "recess"), (0.0, 0.0, "cream")))
        rail_line(frame, buckets["cream"], corner(0.17), floor)
        rail_line(frame, buckets["cream"], west(0.14), floor - 0.11, detailed=False)

        for a in (1.30, 4.21, 7.20, 10.28, 15.43, 18.58, 20.97):
            glazing(frame, buckets["glass"], buckets["cream"], a, 1.66, floor + 0.32, floor + 2.43)
        for depth in (2.53, 5.52, 8.56, 12.38, 17.69, 22.28, 27.72, 32.08):
            glazing(east, buckets["glass"], buckets["recess"], depth, 1.60,
                    floor + 0.50, floor + 2.30, depth=0.044)
        if i < 4:
            tall_grille(frame, buckets["metal"], 0.76, 12.43, floor, 0.57)
            tall_grille(east, buckets["metal"], 0.96, 6.66, floor, 0.57)

    layered_slab(frame, buckets, ROOF_HEIGHT, corner, ((-0.26, 0.10, "recess"), (0.0, 0.03, "cream")))
    layered_slab(frame, buckets, ROOF_HEIGHT - 0.06, west, ((-0.24, 0.08, "recess"), (0.0, 0.04, "cream")))
    rail_line(frame, buckets["cream"], corner(0.15), ROOF_HEIGHT, detailed=False)


def podium(frame, east, buckets, street_length):
    cream = buckets["cream"]
    for edge, length in ((frame, street_length), (east, 7.80)):
        for column in (0.48, 3.65, 6.75) if edge == east else (0.48, 6.92, 10.12, 12.51, 16.56, 20.38):
            base = LOWER_LEVELS[0] if edge is frame and column > 0.48 else 0.26
            edge.box(cream, column - 0.34, column + 0.34, base, 8.96, 0.02, 0.58)
            if base == 0.26:
                edge.box(cream, column - 0.38, column + 0.38, 0.27, 0.57, 0.02, 0.62)
            for low in (3.04, 6.12, 8.73):
                edge.box(cream, column - 0.385, column + 0.385, low, low + 0.14, 0.03, 0.64)
        for level in LOWER_LEVELS:
            edge.box(cream, 0.18, length - 0.50, level - 0.26, level, 0.00, 0.75, faces="FLRTBK")
            edge.box(buckets["band"], 0.18, length - 0.50, level - 0.29, level - 0.21, 0.64, 0.80)
            edge.box(cream, 0.18, length - 0.50, level + 0.72, level + 0.81, 0.49, 0.66)
            for i in range(1, round(length / 0.29)):
                pos = i * 0.29
                if pos < length - 0.50:
                    edge.box(cream, pos - 0.042, pos + 0.042, level - 0.01, level + 0.74, 0.52, 0.62,
                             faces="FLRK")
            # Proper side closure & return balusters connecting both railing ends back into the facade wall!
            for end_a in (0.24, length - 0.56):
                edge.box(cream, end_a - 0.06, end_a + 0.06, level + 0.72, level + 0.81, 0.0, 0.66, faces="FLRTBK")
                edge.box(cream, end_a - 0.055, end_a + 0.055, level - 0.01, level + 0.18, 0.0, 0.64, faces="FLRTBK")
                for sd in (0.16, 0.34, 0.50):
                    edge.box(cream, end_a - 0.042, end_a + 0.042, level + 0.16, level + 0.74, sd - 0.042, sd + 0.042,
                             faces="FLRK")

    for floor in (0.0, *LOWER_LEVELS):
        centers = (2.07, 5.40, 8.55, 14.57, 18.51, 21.89) if floor else ()
        for a in centers:
            glazing(frame, buckets["glass"], buckets["recess"], a, 2.23, floor + 0.76, floor + 2.63)
        side_centers = (5.2, 8.7, 12.4, 17.08, 21.3, 25.97, 30.86, 34.98)
        if floor:
            side_centers = (2.0, *side_centers)
        for depth in side_centers:
            ground_door = floor == 0.0 and depth == 17.08
            glazing(east, buckets["glass"], buckets["recess"], depth, 1.20 if ground_door else 1.54,
                    floor + (0.14 if ground_door else 0.83), floor + 2.48)


def quieter_elevations(east, west, rear, buckets):
    for floor in (*LOWER_LEVELS, *MAIN_LEVELS):
        for start, end in ((8.10, 13.90), (16.38, 20.52), (24.30, 31.07)):
            east.box(buckets["recess"], start, end, floor - 0.20, floor, 0.0, 0.77)
            east.box(buckets["wall"], start + 0.04, end - 0.04, floor, floor + 0.82, 0.60, 0.77)
            # Side masonry parapet returns closing each east balcony back into the wall
            east.box(buckets["wall"], start + 0.04, start + 0.18, floor, floor + 0.82, 0.0, 0.62)
            east.box(buckets["wall"], end - 0.18, end - 0.04, floor, floor + 0.82, 0.0, 0.62)
        for edge, centers in ((west, (3.8, 7.6, 11.4, 15.2, 19.0, 22.8, 26.6, 30.4, 34.2)),
                              (rear, (2.75, 6.15, 9.55, 12.95, 16.35, 19.75))):
            for center in centers:
                glazing(edge, buckets["glass"], buckets["recess"], center, 1.48,
                        floor + 0.72, floor + 2.32)
    for depth in (7.75, 14.70, 23.60, 33.33):
        east.box(buckets["cream"], depth - 0.34, depth + 0.34, 0.38, ROOF_HEIGHT - 0.22, -0.01, 0.30)
    for edge, length in ((west, 37.16), (rear, 22.87)):
        edge.box(buckets["cream"], 0, length, ROOF_HEIGHT - 0.22, ROOF_HEIGHT + 0.60, -0.044, 0.080)


def property_gate(buckets, terrace, frame):
    wall, metal, rust = (buckets[name] for name in ("wall", "metal", "rust"))
    terrace.box(rust, ADDRESS_PIER, 8.63, 0.00, 0.49, -0.38, 0.0, "FLRTBK")
    terrace.box(wall, ADDRESS_PIER, 8.63, 0.49, 1.07, -0.38, 0.0, "FLRTBK")
    terrace.box(buckets["cream"], ADDRESS_PIER, 8.63, 1.07, 1.17, -0.43, 0.06, "FLRTBK")
    # The right-hand address pier is shared by the terrace and private driveway.
    at, size, height = ADDRESS_PIER, 0.27, 2.16
    frame.box(wall, at - size, at + size, 0.0, height, -0.48, 0.055, "FLRTBK")
    frame.box(rust, at - size - 0.048, at + size + 0.048, height - 0.07, height + 0.047, -0.51, 0.105,
              "FLRTBK")
    frame.box(metal, at - 0.05, at + 0.05, height + 0.044, height + 0.109, -0.273, -0.173, "FLRTBK")
    center_y = height + 0.22
    ring = [(math.cos(i * math.tau / 12), math.sin(i * math.tau / 12)) for i in range(12)]
    for i, (x, d) in enumerate(ring):
        b, e = ring[(i + 1) % len(ring)]
        for j in range(6):
            part = j / 6 * math.pi
            next_part = (j + 1) / 6 * math.pi
            lower, upper = math.sin(part) * 0.134, math.sin(next_part) * 0.134
            y0, y1 = center_y - math.cos(part) * 0.134, center_y - math.cos(next_part) * 0.134
            normal = (x * frame.tb[0] + d * frame.nb[0], x * frame.tb[1] + d * frame.nb[1], 0.0)
            points = [frame.p(at + a * r, y, -0.22 + depth * r)
                      for a, depth, r, y in ((x, d, lower, y0), (b, e, lower, y0),
                                              (b, e, upper, y1), (x, d, upper, y1))]
            if j == 0:
                points.pop(1)
            if j == 5:
                points.pop()
            buckets["cream"].face(points, normal)


def street_shell(frame, length, wall, plinth, openings=()):
    previous = 0.0
    for start, end, head in (*openings, (length, length, ROOF_HEIGHT)):
        if not previous <= start <= end <= length:
            raise ValueError(f"Hill Road shell openings overlap or exceed the frontage: {(start, end)}")
        frame.quad(wall, previous, start, 0.0, ROOF_HEIGHT, 0.0)
        frame.box(plinth, previous, start, 0.0, 0.18, -0.015, 0.025)
        if start < end:
            frame.quad(wall, start, end, head, ROOF_HEIGHT, 0.0)
        previous = end


def build(collection):
    buckets = {part: Bucket(f"Hill113_{part}", M(f"hill113_{part}", *material))
               for part, material in MATERIALS.items()}
    wall, path = buckets["wall"], buckets["rust"]
    corners = [wall_frame(a, b) for a, b in plan_edges(FOOTPRINT)]
    (front, street_width), (west, _), (rear, _), _ = corners
    east, east_length = wall_frame(FOOTPRINT[3], FOOTPRINT[0])
    east = Frame(FOOTPRINT[0], (-east.t[0], -east.t[1]), east.n)
    storefronts = ((*FRONT_OPENING, OPENING_HEIGHT),
                  *((left, right, STOREFRONT_OPENING_HEIGHT) for left, right in STOREFRONTS))
    street_shell(front, street_width, wall, path, storefronts)
    street_shell(east, east_length, wall, path, ((*SIDE_OPENING, OPENING_HEIGHT),))
    for frame, length in corners[1:3]:
        street_shell(frame, length, wall, path)
    flat_face(buckets["roof"], front, ((0.0, 0.0), (street_width, 0.0),
                                      (street_width, corners[1][1]), (0.0, corners[1][1])), ROOF_HEIGHT + 0.035, 1.0)
    main_balconies(front, east, buckets)
    podium(front, east, buckets, street_width)
    quieter_elevations(east, west, rear, buckets)
    property_front, gate_front = terrace_frame(), gate_frontage_frame()
    property_gate(buckets, property_front, gate_front)

    objects = []
    for part, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is None:
            raise ValueError(f"Hill Road frontage lacks material section {part}.")
        obj.name = f"V1_Hill113_{part}"
        if part in {"wall", "rust"}:
            obj["osm_way"] = WAY_ID
        objects.append(obj)
    objects.extend(build_shams_driveway(collection, gate_front, WAY_ID, site=property_front))
    objects.extend(build_wanton_house(collection, front, east, property_front, WAY_ID, address_frame=gate_front))
    objects.extend(shop_row(collection, front, WAY_ID))
    objects.extend(best_stop(collection))
    objects.extend(fern_mansion(collection))
    objects.extend(build_school_wing(collection))
    return objects
