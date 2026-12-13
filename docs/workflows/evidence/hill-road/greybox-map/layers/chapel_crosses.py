"""Grounded replacements for the Chapel Road blockout crosses."""

import json
import math

from vaidya_frontages import PAVEMENT_LEVEL, PLAN
from vaidya_roads import source


# Replace the seven identical blockout monuments and their detached decoration.
# The separate authored Waroda Road landmark remains in the gameplay foundation.
LEGACY_FIXTURES = frozenset(
    name for index in range(2, 9)
    for name in (f"shrine_{index:02d}_wayside_cross", f"L3_garland_{index:02d}")
)

# (OSM node, adjacent OSM road, setback, shift along roadside, model)
# These five sites were seen in February 2026 Street View. The Bazaar, Chapel
# and Waroda junction oratory is also described in the Bandra heritage record.
SITES = (
    (13067345291, 411094964, 0.32, 0.0, "Stepped"),
    (14316627006, 411094964, 1.45, 0.0, "Sheltered"),
    (13067345266, 411094964, 0.22, 0.0, "Canopied"),
    (13067345316, 31152970, 0.0, 0.0, "Waroda"),
    # The widened Waroda carriageway and Chapel road separate in this wedge.
    (13067345320, 411094964, 0.56, 3.10, "Junction"),
)


def road_edge(point, line):
    x, z = point
    projections = []
    for a, b in zip(line, line[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        square = dx * dx + dz * dz
        if square < 1e-10:
            continue
        frac = ((x - a[0]) * dx + (z - a[1]) * dz) / square
        t = min(1.0, max(0.0, frac))
        projections.append((a[0] + dx * t, a[1] + dz * t))
    edge_x, edge_z = min(projections, key=lambda target: math.dist(point, target))
    length = math.dist(point, (edge_x, edge_z))
    return (edge_x - x) / length, (edge_z - z) / length


def covered(point, triangles):
    x, z = point
    for tri in triangles:
        sides = [(b[0] - a[0]) * (z - a[1]) - (b[1] - a[1]) * (x - a[0])
                 for a, b in zip(tri, tri[1:] + tri[:1])]
        if min(sides) >= 0 or max(sides) <= 0:
            return True
    return False


def placements():
    points, ways = source()
    walk = json.loads(PLAN.read_text(encoding="utf-8"))["walk"]
    for node, way, setback, along, model in SITES:
        x, z = points[node]
        nx, nz = road_edge(points[node], [points[ref] for ref in ways[way][0]])
        anchor = (x - nx * setback - nz * along, z - nz * setback + nx * along)
        yield node, model, anchor, (nx, nz), PAVEMENT_LEVEL if covered(anchor, walk) else 0.0


def build(collection):
    from L2_facades import Bucket, Frame, M

    marble = M("chapel_cross_white_stone", (0.71, 0.70, 0.64), 0.77)
    plaster = M("chapel_cross_cream_render", (0.74, 0.68, 0.56), 0.85)
    aged_stone = M("chapel_cross_dark_stone", (0.43, 0.42, 0.38), 0.87)
    warm_stone = M("chapel_cross_tan_stone", (0.56, 0.43, 0.30), 0.89)
    tile = M("chapel_cross_terracotta", (0.43, 0.22, 0.13), 0.91)
    iron = M("chapel_cross_aged_iron", (0.24, 0.17, 0.12), 0.79, metal=0.26)
    corrugated = M("chapel_cross_corrugated_steel", (0.40, 0.38, 0.34), 0.76, metal=0.35)
    covers = {
        "Sheltered": (0.76, 0.64, 1.68, 0.16, tile),
        "Canopied": (0.90, 0.67, 1.72, 0.16, corrugated),
        "Waroda": (1.02, 0.72, 1.87, 0.13, corrugated),
        "Junction": (1.56, 0.92, 1.99, 0.16, corrugated),
    }
    made = []

    for node, model, anchor, (nx, nz), ground in placements():
        frame = Frame(anchor, (-nz, nx), (nx, nz))
        name = f"V1_Chapel_Cross_{model}_{node}"
        base = Bucket(f"{name}_Base", {"Stepped": aged_stone, "Waroda": warm_stone}.get(model, plaster), 0.60)
        cross = Bucket(f"{name}_Cross", marble if model == "Stepped" else plaster, 0.60)

        def box(bucket, x, width, bottom, top, depth):
            half = width * 0.5
            frame.box(bucket, x - half, x + half, ground + bottom, ground + top,
                      -depth * 0.5, depth * 0.5, "FKLRTB")

        def finish(bucket, collision):
            obj = bucket.build(collection)
            obj["vaidya_section"] = "props"
            obj["osm_node"] = str(node)
            if collision:
                obj["vaidya_collision"] = True
            made.append(obj)

        def cruciform(width, bottom, top, arm_top, stem):
            box(cross, 0, stem, bottom, top, stem)
            arm_width = (width - stem) * 0.5
            for side in (-1, 1):
                box(cross, side * (arm_width + stem) * 0.5, arm_width, arm_top - stem, arm_top, stem)

        if model == "Stepped":
            box(base, 0, 0.78, -0.025, 0.12, 0.52)
            box(base, 0, 0.63, 0.12, 0.24, 0.40)
            box(base, 0, 0.39, 0.24, 0.43, 0.30)
            cruciform(0.62, 0.43, 1.74, 1.41, 0.105)
        elif model == "Sheltered":
            box(base, 0, 0.64, -0.025, 0.24, 0.44)
            box(base, 0, 0.38, 0.24, 0.43, 0.29)
            cruciform(0.50, 0.43, 1.43, 1.20, 0.09)
        elif model == "Canopied":
            box(base, 0, 0.67, -0.025, 0.19, 0.51)
            box(base, 0, 0.41, 0.19, 0.42, 0.33)
            cruciform(0.54, 0.42, 1.46, 1.24, 0.095)
        elif model == "Waroda":
            box(base, 0, 0.75, -0.025, 0.12, 0.59)
            frame.prism(base, [(-0.30, ground + 0.12), (0.30, ground + 0.12),
                               (0.19, ground + 0.74), (-0.19, ground + 0.74)], -0.22, 0.22)
            cruciform(0.56, 0.74, 1.52, 1.32, 0.10)
        else:  # Bazaar, Chapel and Waroda junction oratory
            box(base, 0, 1.27, -0.025, 0.12, 0.76)
            box(base, 0, 0.61, 0.12, 0.33, 0.40)
            box(base, 0, 0.38, 0.33, 0.53, 0.31)
            cruciform(0.56, 0.53, 1.48, 1.24, 0.10)

        if model in covers:
            cover_width, depth, height, rise, material = covers[model]
            roof = Bucket(f"{name}_Roof", material, 0.32)
            frame_metal = Bucket(f"{name}_Frame", iron, 0.32)
            half, d_half = (cover_width * 0.5, depth * 0.5)

            def roof_y(d):
                slope = abs(d / d_half) if model == "Canopied" else d / depth
                return ground + height - rise * slope

            # An edge hem gives the sloped roof a visible underside and supports.
            for d0, d1 in ((-d_half, 0), (0, d_half)):
                y0, y1 = roof_y(d0), roof_y(d1)
                upper = [frame.p(-half, y0, d0), frame.p(half, y0, d0),
                         frame.p(half, y1, d1), frame.p(-half, y1, d1)]
                lower = [(x, y, z - 0.036) for x, y, z in upper]
                roof.face(upper, (0.0, 0.0, 1.0))
                roof.face(lower, (0.0, 0.0, -1.0))
                for i in range(4):
                    j = (i + 1) % 4
                    normal = ((-nx, nz), (-nz, -nx), (nx, -nz), (nz, nx))[i]
                    roof.face([upper[i], upper[j], lower[j], lower[i]], (*normal, 0.0))
                if material != tile:
                    count = round(cover_width / 0.11)
                    for index in range(1, count):
                        edge = -half + cover_width * index / count
                        roof.face([frame.p(edge - 0.006, y0, d0), frame.p(edge + 0.006, y0 + 0.008, d0),
                                   frame.p(edge + 0.006, y1 + 0.008, d1), frame.p(edge - 0.006, y1, d1)],
                                  (0.0, 0.0, 1.0))
            for sign in (-1, 1):
                x = sign * (half - 0.075)
                for d in (-d_half + 0.075, d_half - 0.075):
                    frame.box(frame_metal, x - 0.022, x + 0.022, ground - 0.035,
                              roof_y(d) - 0.024, d - 0.022, d + 0.022, "FKLRTB")
            if model in ("Canopied", "Junction"):
                # A sparse iron screen keeps the devotional fixture visible.
                mesh_half = half - 0.075
                d = d_half - 0.075
                screen_bottom = ground + 0.13
                screen_top = roof_y(d) - 0.12
                for i in range(1, math.ceil(2 * mesh_half / 0.14)):
                    x = -mesh_half + i * 0.14
                    frame.box(frame_metal, x - 0.009, x + 0.009, screen_bottom,
                              screen_top, d - 0.009, d + 0.009, "FKLRTB")
                for i in range(4):
                    y = screen_bottom + (screen_top - screen_bottom) * i / 3
                    frame.box(frame_metal, -mesh_half, mesh_half, y, y + 0.022,
                              d - 0.014, d + 0.014, "FKLRTB")
            finish(frame_metal, True)
            finish(roof, False)
        finish(base, True)
        finish(cross, True)
    return made
