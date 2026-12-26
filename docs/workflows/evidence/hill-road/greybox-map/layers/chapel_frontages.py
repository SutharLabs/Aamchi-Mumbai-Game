"""Chapel Road street façades from the February 2026 survey views."""

import math

import numpy as np


GONSALVES_WAY = 357472278
SIDE_STAIR_CLEAR_DEPTH = 0.72
# OSM way outlines projected into the fixed Ranwar frame. The survey façades
# are identified by the cross-side street edge and footprint size.
PARCELS = {
    1421889462: (((208.5268, -327.7953), (207.8986, -332.8663),
                  (203.6706, -332.3454), (204.2976, -327.2639)), 5.73, 2),
    357472090: (((194.1643, -362.4767), (181.8847, -360.3380),
                 (179.8204, -372.1296), (192.7027, -374.4428)), 5.36, 3),
    # The street photo shows two shutter rows. Eave height is an estimate.
    GONSALVES_WAY: (((196.02, -342.63), (195.93, -351.21),
                     (186.91, -351.12), (186.99, -342.53)), 5.32, 0),
}
WAY_IDS = frozenset(PARCELS)


def edges(ring):
    signed = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1]))
    hand = 1 if signed > 0 else -1
    for start, end in zip(ring, ring[1:] + ring[:1]):
        length = math.dist(start, end)
        along = tuple((b - a) / length for a, b in zip(start, end))
        yield start, length, along, (hand * along[1], -hand * along[0])


def facade_mask(vertices_xz, heights):
    centers = vertices_xz.mean(axis=1)
    result = np.zeros(len(centers), dtype=bool)
    for ring, eave, _ in PARCELS.values():
        footprint = np.asarray(ring)
        near = np.flatnonzero(np.all((centers >= footprint.min(axis=0) - 1.2)
                                    & (centers <= footprint.max(axis=0) + 1.2), axis=1)
                              & (heights.min(axis=1) < eave + 1.2))
        for start, length, along, normal in edges(ring):
            relative = centers[near] - start
            position, depth = relative @ along, relative @ normal
            result[near[(position >= -0.08) & (position <= length + 0.08)
                        & (depth >= -0.18) & (depth <= 1.20)]] = True
    return result


def wall_with_openings(frame, stone, length, height, openings):
    """Lay out the wall around real inset door and window openings."""
    divisions = sorted({0.0, length, *(v for lo, hi, _, _ in openings for v in (lo, hi))})
    for left, right in zip(divisions, divisions[1:]):
        middle = (left + right) * 0.5
        cutouts = sorted((low, top) for lo, hi, low, top in openings if lo < middle < hi)
        fill = 0.0
        for base, top in cutouts + [(height, height)]:
            if base > fill + 0.0001:
                frame.quad(stone, left, right, fill, base, 0.0)
            fill = top


def build_gonsalves(collection, ring, eave, front_edge):
    """Build the visible two-level facade with the existing rear and ridge assumptions."""
    from L2_facades import Bucket, Frame, M

    def bucket(label, color, roughness=0.91, **kwargs):
        mat = M(f"chapel_gonsalves_{label}", color, roughness, **kwargs)
        return Bucket(f"V1_Chapel_{GONSALVES_WAY}_{label}", mat, 2.4)

    wall = bucket("plaster", (0.58, 0.31, 0.25))
    reveal = bucket("reveal", (0.35, 0.18, 0.14))
    timber = bucket("shutters", (0.24, 0.17, 0.12))
    panel = bucket("shutter_panels", (0.33, 0.23, 0.15))
    trim = bucket("trim", (0.48, 0.29, 0.21))
    roof = bucket("roof", (0.70, 0.61, 0.56), tex="bandra_clay_tile.png",
                  normal="bandra_clay_tile_normal.png", normal_strength=0.62)
    collision = Bucket(f"V1_Chapel_{GONSALVES_WAY}_collision", wall.mat, 2.4)
    frames = [(Frame(origin, tangent, outward), length)
              for origin, length, tangent, outward in edges(ring)]

    for index, (frame, length) in enumerate(frames):
        frame.quad(collision, 0.0, length, 0.0, eave, 0.0)
        if index != front_edge:
            frame.quad(wall, 0.0, length, 0.0, eave, 0.0)
            continue

        centers = (length * 0.30, length * 0.70)
        half_width = 0.59
        openings = [(center - half_width, center + half_width, sill, top)
                    for sill, top in ((0.96, 2.31), (3.43, 4.73)) for center in centers]
        wall_with_openings(frame, wall, length, eave, openings)
        for left, right, sill, top in openings:
            arch_rise = 0.19 if sill < 2.0 else 0.0
            spring = top - arch_rise
            arc = [(left, top), (right, top)]
            if arch_rise:
                center = (left + right) / 2.0
                radius = (half_width ** 2 + arch_rise ** 2) / (2.0 * arch_rise)
                arc = [(x, top - radius + math.sqrt(radius ** 2 - (x - center) ** 2))
                       for x in (left + (right - left) * step / 8 for step in range(9))]

            backing = [(left, sill), (right, sill), *reversed(arc)]
            frame.prism(reveal, backing, -0.12, -0.10)
            for (a, ha), (b, hb) in zip(arc, arc[1:]):
                if arch_rise:
                    points = [frame.p(a, ha, 0.0), frame.p(b, hb, 0.0),
                              frame.p(b, top, 0.0), frame.p(a, top, 0.0)]
                    wall.face(list(dict.fromkeys(points)), frame.nb)
                reveal.face([frame.p(a, ha, 0.0), frame.p(b, hb, 0.0),
                             frame.p(b, hb, -0.10), frame.p(a, ha, -0.10)], (0, 0, -1))

            for a, b in ((left, left + 0.045), (right - 0.045, right)):
                frame.box(timber, a, b, sill, spring, -0.10, 0.018, "FKLRTB")
            frame.box(trim, left - 0.025, right + 0.025, sill - 0.035, sill, -0.09, 0.038, "FKLRTB")
            middle = (left + right) / 2.0
            for a, b in ((left + 0.052, middle - 0.012), (middle + 0.012, right - 0.052)):
                frame.box(timber, a, b, sill + 0.04, spring - 0.032, -0.09, -0.047, "FKLRTB")
                for low, high in ((sill + 0.12, sill + 0.59), (sill + 0.68, spring - 0.085)):
                    frame.quad(panel, a + 0.045, b - 0.045, low, high, -0.044)

        # The visible level fascia stays tight to the mapped frontage.
        frame.box(trim, 0.0, length, eave - 0.11, eave, -0.035, 0.085, "FKLRTB")

    # Preserve the pinned scene's longitudinal ridge orientation and 1.9 m rise.
    # The far elevation and roof covering are authored estimates.
    a, b, c, d = ring
    near_ridge = tuple((p + q) / 2 for p, q in zip(a, b))
    far_ridge = tuple((p + q) / 2 for p, q in zip(d, c))
    def point(p, height):
        return p[0], -p[1], height

    near = point(near_ridge, eave + 1.9)
    far = point(far_ridge, eave + 1.9)
    for vertices in ([point(b, eave), point(c, eave), far, near],
                     [point(d, eave), point(a, eave), near, far]):
        roof.face(vertices, (0, 0, 1))
        collision.face(vertices, (0, 0, 1))
    for index, vertices in ((0, [point(a, eave), point(b, eave), near]),
                            (2, [point(c, eave), point(d, eave), far])):
        wall.face(vertices, frames[index][0].nb)
        collision.face(vertices, frames[index][0].nb)

    made = []
    for part in (wall, reveal, timber, panel, trim, roof, collision):
        obj = part.build(collection)
        obj["vaidya_section"] = "collision" if part is collision else "architecture"
        if part is wall:
            obj["osm_way"] = GONSALVES_WAY
        if part is collision:
            obj["vaidya_collision"] = True
        made.append(obj)
    return made


def side_stair_guard(frame, iron, collision):
    """Continue the iron rake along the outer edge of the upper landing."""
    lower, upper, landing_end = 3.91, 1.00, 0.26
    rail_top, rail_bottom = 3.095, 3.04
    frame.box(iron, landing_end, upper, rail_bottom, rail_top, 0.67, 0.70, "FKLRTB")
    for position in (0.285, 0.505, 0.725):
        frame.box(iron, position - 0.013, position + 0.013, 2.34, rail_bottom, 0.67, 0.70, "FKLRTB")

    # Match the visible rail while keeping the collision entirely outboard of
    # the treads. The landing return runs parallel to the doorway approach.
    inner = SIDE_STAIR_CLEAR_DEPTH
    outer = inner + 0.05
    frame.prism(collision, [(lower, 0.17), (upper, 2.34), (upper, rail_top), (lower, 0.935)], inner, outer)
    frame.box(collision, landing_end, upper, 2.34, rail_top, inner, outer, "FKLRTB")


def build(collection):
    from L2_facades import Bucket, Frame, M

    palette = {
        "blue": ((0.62, 0.68, 0.70), 0.88), "pale": ((0.76, 0.75, 0.67), 0.9),
        "worn": ((0.66, 0.62, 0.50), 0.88), "quoin": ((0.51, 0.55, 0.55), 0.85),
        "stone": ((0.48, 0.47, 0.43), 0.9), "iron": ((0.23, 0.24, 0.22), 0.66),
        "glass": ((0.25, 0.34, 0.37), 0.33), "timber": ((0.32, 0.24, 0.16), 0.77),
        "tile": ((0.49, 0.28, 0.19), 0.90), "seam": ((0.37, 0.21, 0.15), 0.87),
    }
    materials = {name: M(f"chapel_frontage_{name}", color, roughness)
                 for name, (color, roughness) in palette.items()}
    made = []

    for way, (ring, eave, front_edge) in PARCELS.items():
        if way == GONSALVES_WAY:
            made.extend(build_gonsalves(collection, ring, eave, front_edge))
            continue
        blue = way == 1421889462
        mesh = {name: Bucket(f"V1_Chapel_{way}_{name}", mat, 1.8) for name, mat in materials.items()}
        wall = mesh["blue" if blue else "pale"]
        mapping = [(Frame(start, along, normal), length) for start, length, along, normal in edges(ring)]

        def box(frame, material, left, right, base, top, back, front):
            frame.box(mesh[material], left, right, base, top, back, front, "FKLRTB")

        def inset_window(frame, left, right, base, top, shutters, bars):
            frame.quad(mesh["glass"], left, right, base, top, -0.11)
            trim = "timber" if shutters else ("quoin" if blue else "worn")
            for x0, x1 in ((left - 0.045, left + 0.055), (right - 0.055, right + 0.045)):
                box(frame, trim, x0, x1, base, top, -0.12, 0.025)
            for a, b in ((base - 0.05, base + 0.06), (top - 0.055, top + 0.045)):
                box(frame, trim, left, right, a, b, -0.12, 0.025)
            box(frame, "stone", left - 0.08, right + 0.08, base - 0.085, base - 0.025, -0.015, 0.10)
            if shutters:
                width = right - left
                for index in (0, 1):
                    x0 = left + index * width * 0.51
                    x1 = x0 + width * (0.21 if bars else 0.47)
                    box(frame, "timber", x0 + 0.035, x1, base + 0.06, top - 0.065, -0.082, -0.018)
                    for level in range(8):
                        y = base + 0.14 + level * (top - base - 0.26) / 8
                        box(frame, "seam", x0 + 0.05, x1 - 0.02, y, y + 0.011, -0.018, -0.013)
            if bars:
                for index in range(1, 6):
                    x = left + index * (right - left) / 6
                    box(frame, "iron", x - 0.010, x + 0.010, base + 0.04, top - 0.04, -0.049, -0.023)
                for portion in (0.32, 0.65):
                    y = base + (top - base) * portion
                    box(frame, "iron", left + 0.04, right - 0.04, y - 0.011, y + 0.011, -0.049, -0.023)

        for index, (frame, length) in enumerate(mapping):
            if index == front_edge:
                fractions = (0.29, 0.71) if blue else (0.25, 0.67)
            elif not blue and index == 2:
                fractions = (0.31, 0.72)
            else:
                fractions = (0.49,)
            width = min(1.19 if blue else 1.41, length / 3)
            openings = [(p * length - width / 2, p * length + width / 2, y, y + h)
                        for p in fractions for y, h in ((0.92, 1.08), (3.20, 1.22))]
            upper_door = blue and index == 1
            wall_with_openings(frame, wall, length, eave,
                               openings + ([(0.29, 0.96, 2.34, 4.45)] if upper_door else []))
            for left, right, y, top in openings:
                inset_window(frame, left, right, y, top, shutters=not blue, bars=y < 2.0 or blue)
            if upper_door:
                frame.quad(mesh["timber"], 0.29, 0.96, 2.34, 4.45, -0.12)
                for left, right in ((0.28, 0.34), (0.60, 0.65), (0.91, 0.97)):
                    box(frame, "quoin", left, right, 2.34, 4.46, -0.13, 0.015)
                box(frame, "quoin", 0.28, 0.97, 4.40, 4.47, -0.12, 0.025)
            box(frame, "stone", 0, length, -0.02, 0.34, -0.023, 0.025)
            box(frame, "quoin" if blue else "worn", 0, length, eave - 0.20, eave - 0.08, -0.012, 0.08)
            if blue:
                box(frame, "quoin", 0, length, eave - 0.04, eave + 0.10, -0.12, 0.085)
            if blue and index in (front_edge, 3):
                for high_side in (False, True):
                    for row in range(13):
                        depth = 0.29 if row % 2 else 0.42
                        lo, hi = (length - depth, length) if high_side else (0, depth)
                        box(frame, "quoin", lo, hi, 0.34 + row * 0.39, 0.69 + row * 0.39, -0.006, 0.035)

        front, length = mapping[front_edge]
        if blue:
            for portion in (0.29, 0.71):
                center = length * portion
                box(front, "quoin", center - 0.74, center + 0.74, 2.93, 3.06, 0, 0.42)
                bars = []
                for index in range(13):
                    t = -1 + index / 6
                    a = center + 0.70 * t
                    depth = 0.15 + 0.27 * (1 - t * t)
                    bars.append((a, depth))
                    box(front, "iron", a - 0.012, a + 0.012, 3.06, 4.48, depth - 0.014, depth + 0.014)
                for (a, d), (b, e) in zip(bars, bars[1:]):
                    for y in (3.14, 3.73, 4.46):
                        mesh["iron"].face([front.p(a, y, d), front.p(b, y, e),
                                           front.p(b, y + 0.025, e), front.p(a, y + 0.025, d)], front.nb)
            # The left-hand gap beside the house contains the exterior stair.
            side, _ = mapping[1]
            for step in range(13):
                left = 3.84 - step * 0.24
                box(side, "stone", left, left + 0.24, 0.0, 0.18 + step * 0.18, 0.0, SIDE_STAIR_CLEAR_DEPTH)
                box(side, "iron", left + 0.04, left + 0.065, 0.17 + step * 0.18,
                    0.91 + step * 0.18, 0.67, 0.70)
            box(side, "stone", 0.26, 0.96, 0, 2.34, 0.0, SIDE_STAIR_CLEAR_DEPTH)
            mesh["iron"].face([side.p(3.91, 0.88, 0.70), side.p(1.00, 3.04, 0.70),
                               side.p(1.00, 3.095, 0.70), side.p(3.91, 0.935, 0.70)], side.nb)
            guard = Bucket("V1_Chapel_1421889462_StairGuardCollision", materials["iron"], 1.8)
            side_stair_guard(side, mesh["iron"], guard)
            guard_obj = guard.build(collection)
            guard_obj["bandra_section"] = "collision"
            guard_obj["bandra_collision"] = True
            made.append(guard_obj)
            wall.face([(x, -z, eave) for x, z in ring], (0, 0, 1))
        else:
            a, b, c, d = ring
            ridge = [(0.5 * (a[0] + d[0]), 0.5 * (a[1] + d[1])),
                     (0.5 * (b[0] + c[0]), 0.5 * (b[1] + c[1]))]
            tip = eave + 1.24
            pos = lambda p, h: (p[0], -p[1], h)
            for left, right in ((a, b), (d, c)):
                mesh["tile"].face([pos(left, eave), pos(right, eave), pos(ridge[1], tip), pos(ridge[0], tip)], (0, 0, 1))
            for triangle, index in (((a, d, ridge[0]), 3), ((b, c, ridge[1]), 1)):
                gable = mapping[index][0]
                wall.face([pos(p, tip if i == 2 else eave) for i, p in enumerate(triangle)], gable.nb)
            span = math.dist(*ridge)
            def lerp(start, end, portion):
                return tuple(a + (b - a) * portion for a, b in zip(start, end))
            for index in range(1, math.ceil(span / 0.39)):
                alpha = index / math.ceil(span / 0.39)
                for left, right in ((a, b), (d, c)):
                    eave_points = [pos(lerp(left, right, alpha + delta), eave + 0.014) for delta in (0.0, 0.003)]
                    roof_points = [pos(lerp(*ridge, alpha + delta), tip + 0.014) for delta in (0.0, 0.003)]
                    mesh["seam"].face([eave_points[0], roof_points[0], roof_points[1], eave_points[1]], (0, 0, 1))

        for bucket in mesh.values():
            if not bucket.f:
                continue
            obj = bucket.build(collection)
            obj["vaidya_section"] = "architecture"
            if bucket is wall:
                obj["osm_way"] = way
            if bucket is wall or bucket in (mesh["stone"], mesh["glass"], mesh["timber"]):
                obj["vaidya_collision"] = True
            made.append(obj)
    return made
