"""Build the fitted junction chemist and the yellow grille kiosk."""

import math

import numpy as np

from L2_facades import Bucket, Frame, M, PLA, WEA
from bandra_studio import write_sign
from chapel_junction_lane_tony import ACROSS, ALONG, FRONT_CENTER
from chapel_tarp_mesh import cloth_patch, smooth_cloth
from solid_architecture import footprint_volume, roof_volume
from waroda_neighbor_alignment import FITTED_CHEMIST_SIDE, west_frontage_x


WAY = 545339676
WAY_IDS = {WAY}
# Keep the mapped rear and extend the two road-facing edges to the marked corner.
FOOTPRINT = ((133.487, -461.952), *FITTED_CHEMIST_SIDE, (west_frontage_x(-462.700), -462.700))
EAVES = 5.68
RIDGE = 6.82
STAIR_COUNT = 16
TREAD_DEPTH = 0.272
STAIR_MOUTH = (0.18, 1.52)
STAIR_SETBACK = 0.22
STAIR_LANDING_DEPTH = 1.07
STAIR_FOOT_HEIGHT = 0.045
STAIR_LANDING_HEIGHT = 2.88
STAIR_OUTWARD = (1.0, 0.0)


# Use Tony's frontage line and leave room inside the Waroda half for the display.
KIOSK_LEFT, KIOSK_RIGHT, KIOSK_DEPTH = -2.235, -0.735, 1.80
CORNER_HOUSE = tuple(tuple(o + a * t + d * n for o, t, n in zip(FRONT_CENTER, ALONG, ACROSS, strict=True))
                     for a, d in ((KIOSK_LEFT, 0.0), (KIOSK_RIGHT, 0.0),
                                  (KIOSK_RIGHT, -KIOSK_DEPTH), (KIOSK_LEFT, -KIOSK_DEPTH)))


def frames(footprint=FOOTPRINT):
    for start, end in zip(footprint, (*footprint[1:], footprint[0])):
        length = math.dist(start, end)
        tangent = tuple((b - a) / length for a, b in zip(start, end))
        yield Frame(start, tangent, (tangent[1], -tangent[0])), length


def facade_mask(vertices_xz, heights):
    """Retire cosmetic faces of the old model without touching neighbouring lots."""
    centers = vertices_xz.mean(axis=1)
    outline = np.asarray(FOOTPRINT)
    nearby = np.flatnonzero(
        np.all((centers >= outline.min(axis=0) - 0.3) & (centers <= outline.max(axis=0) + 0.7), axis=1)
        & (heights.min(axis=1) <= RIDGE)
    )
    masked = np.zeros(len(centers), dtype=bool)
    for frame, length in frames():
        delta = centers[nearby] - frame.o
        along, outward = delta @ frame.t, delta @ frame.n
        masked[nearby[(along > -0.08) & (along < length + 0.08) & (outward > -0.22) & (outward < 0.64)]] = True
    return masked


def brick_strip(frame, materials, start, end, low, high):
    # Raised faces leave a little of the mortar-colored wall visible at each joint.
    for row in range(math.ceil((high - low) / 0.16)):
        sill, crown = low + row * 0.16 + 0.011, min(high, low + (row + 1) * 0.16) - 0.008
        if crown <= sill:
            continue
        offset = -0.18 if row % 2 else 0.0
        for col in range(math.ceil((end - start - offset) / 0.36)):
            a = max(start, start + offset + col * 0.36) + 0.010
            b = min(end, start + offset + (col + 1) * 0.36) - 0.009
            if b > a:
                frame.quad(materials["brick_dark" if (row * 11 + col * 7) % 9 < 3 else "brick"], a, b, sill, crown, 0.012)


def paint_chemist_sign(front, a, b, materials):
    span = b - a
    cream, red, blue, green = (materials[key] for key in ("fascia", "paint_red", "paint_blue", "pharmacy_green"))
    front.box(cream, a, b, 2.50, 3.035, 0.072, 0.132)
    front.quad(red, a + 0.10, b - 0.10, 2.525, 2.549, 0.139)

    for x in (a + 0.24, b - 0.24):
        front.quad(green, x - 0.096, x + 0.096, 2.752, 2.806, 0.143)
        front.quad(green, x - 0.029, x + 0.029, 2.681, 2.877, 0.144)
    center = (a + b) * 0.5
    write_sign(front, red, "CARE-N-CURE", center, 2.786, 0.144, span * 0.80, 0.155)
    write_sign(front, blue, "MEDICAL & GENERAL STORES", center, 2.625, 0.144, span * 0.81, 0.110)


def window_cage(front, steel, left, right, low, high):
    front.box(steel, left - 0.021, left + 0.021, low, high, -0.028, 0.221)
    front.box(steel, right - 0.021, right + 0.021, low, high, -0.028, 0.221)
    for y in (low, high - 0.045):
        front.box(steel, left, right, y, y + 0.045, -0.018, 0.226)
    columns = math.ceil((right - left) / 0.18)
    for index in range(1, columns):
        x = left + (right - left) * index / columns
        front.box(steel, x - 0.008, x + 0.008, low, high, 0.198, 0.214)
    for index in range(1, 7):
        y = low + (high - low) * index / 7
        front.box(steel, left, right, y - 0.007, y + 0.007, 0.205, 0.219)


def chemist(front, width, materials):
    wall, trim = materials["wall"], materials["fascia"]
    timber, interior = materials["timber"], materials["interior"]
    stair_left, stair_right = STAIR_MOUTH
    a, b = stair_right + 0.17, width * 0.945
    for start, end, low in ((0.0, stair_left, 0.0), (stair_right, a, 0.0),
                            (b, width, 0.0), (a, b, 2.49)):
        front.box(wall, start, end, low, 3.06, -.14, 0.0, faces="FKLRTB")
    front.box(trim, a - 0.15, b + 0.13, 2.47, 2.99, -0.055, 0.11)
    paint_chemist_sign(front, a - 0.13, b + 0.13, materials)
    front.box(materials["concrete"], a - 0.02, b + 0.02, 0.0, 0.16, -0.27, 0.09)
    front.box(materials["concrete"], a, b, 0.0, 0.085, -0.03, 0.22)
    front.box(materials["concrete"], a, b, 0.0, 0.17, -2.30, -0.08)
    front.box(interior, a, b, 0.17, 2.50, -2.44, -2.30, faces="FKLRTB")
    front.box(interior, a - 0.09, a, 0.17, 2.50, -2.30, 0.01, faces="RT")
    front.box(interior, b, b + 0.09, 0.17, 2.50, -2.30, 0.01, faces="LT")
    front.box(interior, a, b, 2.42, 2.51, -2.30, -0.07, faces="B")
    for jamb in (a, b):
        front.box(timber, jamb - 0.052, jamb + 0.052, 0.16, 2.49, -0.06, 0.035)
    front.box(timber, a + 0.37, b - 0.54, 0.17, 1.01, -1.36, -0.86, faces="FKLRT")
    # Keep the entrance bay between the red display jamb and the glass cooler.
    entry = a + (b - a) * 0.55
    front.box(materials["paint_red"], a + 0.06, a + 0.37, 0.17, 2.39, -0.095, 0.016)
    for h in (0.40, 0.71, 1.02, 1.34, 1.66, 1.95):
        front.quad(materials["fascia"], a + 0.11, a + 0.31, h, h + 0.016, 0.018)
    for x in (entry - 0.42, entry + 0.51):
        front.box(timber, x - 0.021, x + 0.021, 0.17, 2.42, -0.14, 0.015)
    cooler_left = b - 0.91
    front.box(materials["steel"], cooler_left, b - 0.13, 0.17, 2.01, -0.47, -0.12, faces="FKLRT")
    front.quad(materials["glass"], cooler_left + 0.055, b - 0.18, 0.28, 1.82, -0.115)
    for y in (0.56, 0.87, 1.18, 1.49):
        front.quad(materials["stock"], cooler_left + 0.09, b - 0.22, y, y + 0.061, -0.107)
    front.quad(materials["paint_blue"], cooler_left + 0.05, b - 0.18, 1.84, 1.97, -0.111)

    for level in range(4):
        y = 0.57 + level * 0.46
        front.box(timber, a + 0.24, b - 0.24, y - 0.048, y, -2.25, -1.99, faces="FLRT")
        for stock in range(10):
            x = a + 0.30 + stock * (b - a - 0.62) / 10
            front.box(materials["stock" if (stock + level) % 3 else "fascia"], x, x + 0.14,
                      y, y + 0.12 + 0.025 * ((stock + level) % 3), -2.17, -2.04, faces="FLRT")
    front.box(materials["concrete"], 0.0, width, 2.98, 3.12, -0.03, 0.095)


def upper_front(front, width, materials):
    a, b, c, d = (width * fraction for fraction in (0.24, 0.47, 0.67, 0.89))
    stair_left, stair_right = STAIR_MOUTH
    for start, end, low, high in (
        (stair_right, width, 3.12, 3.72), (0.0, width, 5.32, EAVES),
        (stair_right, a, 3.72, 5.13), (b, c, 3.72, 5.13), (d, width, 3.72, 5.13),
        (stair_right, width, 5.13, 5.32),
    ):
        front.box(materials["wall"], start, end, low, high, -.14, 0.0, faces="FKLRTB")
        brick_strip(front, materials, start, end, low, high)
    # Exposed concrete pier at the tiled corner and shelf over the shop.
    for center, thickness in ((0.10, 0.16), (stair_right + 0.08, 0.16), (0.96 * width, 0.18)):
        front.box(materials["concrete"], center - thickness * 0.5, center + thickness * 0.5,
                  3.12, EAVES, -0.02, 0.075)
    for start, end in ((a, b), (c, d)):
        front.box(materials["concrete"], start - 0.08, end + 0.08, 3.66, 3.76, -0.05, 0.14)
        front.quad(materials["glass"], start, end, 3.74, 5.12, -0.13)
        for x in (start, (start + end) * 0.5, end):
            front.box(materials["timber"], x - 0.028, x + 0.028, 3.75, 5.11, -0.091, 0.019)
        for h in (3.78, 4.42, 5.04):
            front.box(materials["timber"], start - 0.04, end + 0.04, h, h + 0.056, -0.063, 0.011)
        window_cage(front, materials["steel"], start - 0.018, end + 0.018, 3.75, 5.13)
    front.quad(materials["stair_shade"], stair_left, stair_right, 3.12, 5.32, -0.37)
    window_cage(front, materials["steel"], stair_left, stair_right, 3.12, 5.32)


def stairway(front, materials):
    # The bottom tread faces the same pavement as the shop. The flight climbs
    # into the building, down the narrow bay at the end of the shop sign.
    left, right = STAIR_MOUTH
    start = STAIR_SETBACK
    landing = start + STAIR_COUNT * TREAD_DEPTH
    back = landing + STAIR_LANDING_DEPTH
    low, high = STAIR_FOOT_HEIGHT, STAIR_LANDING_HEIGHT
    concrete, wall = materials["concrete"], materials["stair_wall"]
    front.box(wall, left - 0.10, left, 0.0, EAVES, -back, 0.012, faces="FRT")
    front.box(wall, right, right + 0.12, 0.0, EAVES, -back, 0.012, faces="FLT")
    front.box(wall, left, right, EAVES - 0.13, EAVES, -back, -0.08, faces="FB")
    front.box(concrete, left, right, 0.0, low, -start, 0.05, faces="FT")
    front.box(concrete, left, right, high - 0.18, high, -back, -landing, faces="FTB")
    front.quad(wall, left, right, high, EAVES, -back)
    front.box(materials["stair_door"], left + 0.25, right - 0.15, high, high + 2.04,
              -back, -back + 0.028, faces="F")

    rise = (high - low) / STAIR_COUNT
    for index in range(STAIR_COUNT):
        depth = start + index * TREAD_DEPTH
        lower = low if index == 0 else low + (index - 0.5) * rise
        height = low + (index + 0.5) * rise
        front.box(materials["stair_treads"], left, right, lower, height, -depth - TREAD_DEPTH, -depth, faces="FT")
        front.box(materials["stair_nosing"], left + 0.003, right - 0.003, height - 0.023,
                  height + 0.004, -depth - 0.043, -depth + 0.012, faces="FT")
    # One continuous collision plane passes through the tread centers.
    materials["stair_collision"].face([front.p(left, low, -start), front.p(right, low, -start),
                                      front.p(right, high, -landing), front.p(left, high, -landing)], (0, 0, 1))

    # The security grille folds against the shop jamb, outside the clear flight.
    for x in (right - 0.079, right - 0.041, right - 0.016):
        front.box(materials["steel"], x - 0.006, x + 0.006, 0.08, 2.55, -0.14, 0.015)
    for y in (0.23, 0.92, 1.62, 2.32):
        front.box(materials["steel"], right - 0.091, right - 0.009, y, y + 0.022, -0.145, 0.022)

    # The wall-mounted handrail is continuous and follows the same stair pitch.
    handrail = materials["handrail"]
    def rail_point(t, edge, lift):
        return front.p(left + edge, 0.88 + low + (high - low) * t + lift, -start - (landing - start) * t)

    handrail.face([rail_point(0, 0.048, 0.026), rail_point(1, 0.048, 0.026),
                   rail_point(1, 0.087, 0.026), rail_point(0, 0.087, 0.026)], (0, 0, 1))
    handrail.face([rail_point(0, 0.087, 0.0), rail_point(1, 0.087, 0.0),
                   rail_point(1, 0.087, 0.026), rail_point(0, 0.087, 0.026)], front.tb)
    for t in (0.08, 0.37, 0.67, 0.95):
        depth = start + (landing - start) * t
        h = 0.87 + low + (high - low) * t
        front.box(handrail, left, left + 0.086, h - 0.032, h, -depth - 0.012, -depth + 0.012)


def roof_and_canopy(collection, front, width, gable, gable_width, other, other_width, back, back_width, materials):
    ridge_start = other.p(other_width * 0.50, RIDGE, 0.0)
    ridge_end = gable.p(gable_width * 0.50, RIDGE, 0.0)
    roof_surfaces = (
        (front.p(-0.14, EAVES - 0.04, 0.21), front.p(width + 0.13, EAVES - 0.04, 0.21), ridge_end, ridge_start),
        (back.p(0.0, EAVES, 0.0), back.p(back_width, EAVES, 0.0), ridge_start, ridge_end),
    )

    # The street-facing cloth follows the roof slope, with a loose scalloped lower hem.
    def canopy(u, v):
        sag = 0.075 + 0.23 * math.sin(u * math.pi) ** 2 + 0.044 * math.sin(u * math.tau * 2.25) ** 2
        low = front.p(width * u, EAVES - sag, 0.245)
        high = tuple(a + (b - a) * u for a, b in zip(ridge_start, ridge_end))
        rise = v * (0.69 + 0.11 * math.sin(math.pi * u))
        x, y, z = (a + (b - a) * rise for a, b in zip(low, high))
        wrinkle = (0.028 * math.sin(27 * u + 1.6 * v) + 0.012 * math.sin(58 * u - v)) * (1 - v)
        # Maintain a small offset above the corresponding roof slope where the
        # cloth rises over the eave. The lower hem remains free to drape.
        z += wrinkle + 0.24 * math.sin(math.pi * v * 0.83)
        slope_height = EAVES + (RIDGE - EAVES) * rise
        if v > 0.20:
            z = max(z, slope_height - 0.14 * max(0.0, 1.0 - v * 2.4) + 0.027)
        return (x, y, z)

    for column in range(36):
        a, b = column / 36, (column + 1) / 36
        for row in range(5):
            lo, hi = row / 5, (row + 1) / 5
            key = "cloth_shadow" if column in (4, 16, 31) else "cloth"
            materials[key].face([canopy(a, lo), canopy(b, lo), canopy(b, hi), canopy(a, hi)], (0, 0, 1))
        a0, b0 = canopy(a, 0), canopy(b, 0)
        materials["cloth_shadow"].face(
            [a0, b0, (b0[0], b0[1], b0[2] - 0.029), (a0[0], a0[1], a0[2] - 0.029)], front.nb,
        )
    return roof_volume(collection, "V1_WarodaChemist_ClosedRoof", roof_surfaces, .115, materials["roof"].mat)


def build_blue_tarp(collection):
    """Build the visual-only sheet hanging at the upper corner of Care-N-Cure."""
    _, (gable, gable_width), _, _ = frames()
    start = gable_width - 0.76

    def corner_sheet(u, v):
        loose = 1.0 - v
        # Fixed top corners become broader diagonal folds toward the free hem.
        along = start + 0.67 * u + loose * (0.031 * math.sin(math.tau * u + 0.7) + 0.018)
        hem = 4.02 + 0.095 * math.sin(math.pi * u) + 0.021 * math.sin(2 * math.tau * u + 0.4)
        height = (1.0 - v) * hem + v * (EAVES + 0.025 - 0.041 * math.sin(math.pi * u))
        depth = 0.049 + 0.022 * math.sin(math.pi * v)
        depth += loose * (0.023 * math.sin(3.2 * math.tau * u - 1.6 * v)
                          + 0.011 * math.sin(6.1 * math.tau * u + 0.9 * v))
        depth += 0.027 * math.exp(-((v - 0.045) / 0.09) ** 2)
        return gable.p(along, height, depth)

    tarp = Bucket("Waroda_CornerTarp", M("waroda_chemist_tarp", (0.109, 0.280, 0.547), 0.83,
                                       normal="waroda_shop_canvas_junction_normal.png",
                                       roughness_texture="waroda_shop_canvas_junction_roughness.png",
                                       normal_strength=0.22))
    cloth_patch(tarp, corner_sheet, 26, 22, gable.nb, uv_repeat=(1.0, 2.3))
    obj = tarp.build(collection)
    smooth_cloth(obj)
    obj.name = "V1_WarodaChemist_tarp"
    obj["bandra_section"] = "architecture"
    return [obj]


def kiosk_grille(frame, trim, iron, reveal, a, b):
    bottom, top, depth = 0.86, 2.30, 0.083
    frame.quad(reveal, a + 0.025, b - 0.025, bottom, top, 0.028)
    for x in (a, b):
        frame.box(trim, x - 0.029, x + 0.033, bottom - 0.045, top + 0.037, 0.025, depth + 0.020)
    for y in (bottom, top):
        frame.box(trim, a, b, y - 0.028, y + 0.031, 0.025, depth + 0.024)
    columns = math.ceil((b - a) / 0.108)
    for index in range(1, columns):
        x = a + index * (b - a) / columns
        size = 0.011 if index % 4 == 0 else 0.007
        frame.box(iron, x - size, x + size, bottom + 0.025, top - 0.025, depth - 0.014, depth)
    for index in range(1, 13):
        y = bottom + index * (top - bottom) / 13
        size = 0.010 if index % 4 == 0 else 0.006
        frame.box(iron, a + 0.034, b - 0.034, y - size, y + size, depth - 0.012, depth + 0.003)


def kiosk_counter(frame, materials):
    white, dark, glass, gold, leaf, paper = materials
    a, b = 0.31, 1.25
    frame.box(white, a, b, 0.12, 0.83, 0.029, 0.261, "FKLRTB")
    frame.box(dark, a + 0.041, b - 0.042, 0.31, 0.787, 0.259, 0.272)
    for y in (0.322, 0.481, 0.640):
        frame.box(white, a + 0.045, b - 0.045, y, y + 0.021, 0.270, 0.323)
        for index in range(6):
            x = a + 0.115 + index * 0.142
            r = 0.047 + 0.005 * ((index + int(y * 100)) % 3)
            outline = [(x + r * math.cos(i * math.tau / 10), y + 0.025 + r * (1 + math.sin(i * math.tau / 10)))
                       for i in range(10)]
            frame.prism(gold if index % 3 else leaf, outline, 0.275, 0.319)
    frame.box(glass, a + 0.041, b - 0.042, 0.312, 0.787, 0.325, 0.328)
    frame.box(white, a - 0.006, b + 0.006, 0.788, 0.828, 0.258, 0.337)
    for x, tint in ((0.50, paper), (0.72, leaf), (0.97, paper)):
        frame.prism(tint, [(x, 0.828), (x + 0.16, 0.828), (x + 0.138, 0.911), (x + 0.026, 0.915)], 0.18, 0.218)


def kiosk_visors(frame, length, steel, rust, reach):
    count = math.ceil(length / 0.105)
    width = length / count
    relief = ((0.0, 0.0), (0.20, 0.012), (0.48, 0.018), (0.74, 0.006), (1.0, 0.0))
    for index in range(count):
        for (left, y0), (right, y1) in zip(relief, relief[1:]):
            a, b = (index + left) * width, (index + right) * width
            steel.face((frame.p(a, 2.48 + y0, 0.061), frame.p(b, 2.48 + y1, 0.061),
                        frame.p(b, 2.255 + y1, reach), frame.p(a, 2.255 + y0, reach)), (0, 0, 1))
            rust.face((frame.p(a, 2.255 + y0, reach), frame.p(b, 2.255 + y1, reach),
                       frame.p(b, 2.243 + y1, reach), frame.p(a, 2.243 + y0, reach)), frame.nb)
    for a in (0.14, length - 0.14):
        frame.box(rust, a - 0.022, a + 0.022, 2.233, 2.257, 0.061, reach - 0.008)


def kiosk_tile_courses(tiles, low_left, low_right, ridge):
    """Lap moulded tiles onto each slope of the compact hip roof."""
    start, end = np.asarray(low_left), np.asarray(low_right)
    ridge_left, ridge_right = np.asarray(ridge[-1]), np.asarray(ridge[0])
    across_count = math.ceil(np.linalg.norm(end - start) / .17)
    slope_length = np.linalg.norm((ridge_left + ridge_right - start - end) * .5)
    course_count = max(3, math.ceil(slope_length / .205))

    def point(across, upslope, relief):
        eave = start + across * (end - start)
        peak = ridge_left + across * (ridge_right - ridge_left)
        return eave + upslope * (peak - eave) + (0.0, 0.0, relief)

    rib = ((0.0, .004), (.23, .023), (.48, .030), (.70, .012), (1.0, .003))
    for row in range(course_count):
        toe = row / course_count
        head = min(.985, (row + 1.18) / course_count)
        for column in range(across_count):
            clay = tiles[1] if (row * 11 + column * 7) % 9 in (1, 5) else tiles[0]
            for (u0, rise0), (u1, rise1) in zip(rib, rib[1:]):
                a, b = (column + u0) / across_count, (column + u1) / across_count
                lower_a, lower_b = point(a, toe, rise0 + .025), point(b, toe, rise1 + .025)
                clay.face((lower_a, lower_b, point(b, head, rise1 + .007), point(a, head, rise0 + .007)),
                          (0, 0, 1))
                clay.face((point(a, toe, .002), point(b, toe, .002), lower_b, lower_a), (0, 0, 1))


def kiosk_roof_tarp(frame, cover, mid, eaves, peak, roof_half_span):
    for sign in (-1, 1):
        def drape(u, v):
            span = .49 + .047 * math.sin(math.tau * u + sign) + .018 * math.sin(4 * math.pi * u)
            shoulder = span * v
            d = -.44 - .88 * u + v * .045 * math.sin(3 * math.pi * u + sign)
            folds = math.sin(37 * u + 4 * v + sign) * math.sin(math.pi * v)
            y = peak - (peak - eaves) * shoulder / roof_half_span + .064 + .016 * folds
            return frame.p(mid + sign * shoulder, y, d)

        cloth_patch(cover, drape, 18, 6, (0, 0, 1), (1.15, .58))


def kiosk_finish(name):
    return dict(tex=f"{name}.png", normal=f"{name}_junction_normal.png",
                roughness_texture=f"{name}_junction_roughness.png", normal_strength=.56)


def build_corner_house(collection, road_lines, *, render_only=False):
    from shapely.geometry import LineString, Polygon

    outline = Polygon(CORNER_HOUSE)
    for road in road_lines:
        if road["name"] not in {"Waroda Road", "Chapel Road"}:
            continue
        road_edge = LineString(road["xz"]).buffer(road["w"] / 2, cap_style="flat")
        if outline.distance(road_edge) < 0.65:
            raise ValueError(f"The corner house needs more clearance from {road['name']}.")

    wall = Bucket("JunctionKiosk_Limewash", M("waroda_kiosk_worn_limewash", (0.93, 0.91, 0.85), 0.93,
                                             **kiosk_finish("waroda_island_old_limewash")), 1.9)
    base = Bucket("JunctionKiosk_Plinth", M("waroda_kiosk_damp_plinth", (0.87, 0.84, 0.78), 0.94,
                                          **kiosk_finish("waroda_island_damp_stone")), 1.4)
    yellow = Bucket("JunctionKiosk_OchreFrame", M("waroda_kiosk_worn_ochre", (1.0, 0.91, 0.68), 0.82,
                                                 **kiosk_finish("waroda_island_worn_ochre")), .93)
    dark = Bucket("JunctionKiosk_Reveal", M("junction_kiosk_reveal", (0.19, 0.171, 0.139), 0.92))
    iron = Bucket("JunctionKiosk_Grille", M("waroda_kiosk_tarnished_iron", (0.24, 0.224, 0.181), 0.85,
                                          metal=0.16, **kiosk_finish("waroda_shop_awning_steel")), .78)
    roof = Bucket("JunctionKiosk_SheetRoof", M("junction_kiosk_corrugate", (0.71, 0.65, 0.59), 0.91,
                                               tex="waroda_shop_awning_steel.png",
                                               normal="waroda_shop_awning_steel_junction_normal.png"), 1.10)
    visor = Bucket("JunctionKiosk_Visor", roof.mat, 1.10)
    fascia = Bucket("JunctionKiosk_Rust", M("junction_kiosk_rust", (0.40, 0.29, 0.23), 0.90, **WEA))
    cover = Bucket("JunctionKiosk_GreenCover", M("waroda_kiosk_green_tarp", (0.33, 0.56, 0.28), 0.91,
                                                **kiosk_finish("waroda_shop_canvas")))
    tile_a = Bucket("JunctionKiosk_Tile", M("waroda_kiosk_weathered_clay", (0.67, 0.61, 0.52), 0.92,
                                          tex="bandra_clay_tile.png", normal="bandra_clay_tile_normal.png",
                                          normal_strength=.54), 2.8)
    tile_b = Bucket("JunctionKiosk_TileDark", M("waroda_kiosk_darker_clay", (0.49, 0.46, 0.40), 0.94,
                                              tex="bandra_clay_tile.png", normal="bandra_clay_tile_normal.png",
                                              normal_strength=.54), 2.8)
    white = Bucket("JunctionKiosk_Counter", M("junction_kiosk_display_white", (0.89, 0.86, 0.78), 0.83, **WEA))
    glass = Bucket("JunctionKiosk_DisplayGlass", M("junction_kiosk_display_glass", (0.70, 0.76, 0.73), 0.27, alpha=0.27))
    gold = Bucket("JunctionKiosk_FruitGold", M("junction_kiosk_fruit_gold", (0.78, 0.61, 0.34), 0.9))
    leaf = Bucket("JunctionKiosk_FruitLeaf", M("junction_kiosk_fruit_leaf", (0.45, 0.48, 0.27), 0.9))
    paper = Bucket("JunctionKiosk_Cards", M("junction_kiosk_card", (0.85, 0.77, 0.72), 0.93))
    edges = tuple(frames(CORNER_HOUSE))
    eaves = 2.52
    frontage, width = edges[0]
    for frame, length in edges:
        frame.quad(base, 0.0, length, 0.02, 0.33, 0.015)
        frame.quad(wall, 0.0, length, 0.02, eaves, 0.0)
    # Repeat the small grille on the shared frontage, with the display at the Waroda end.
    west, west_width = edges[3]
    kiosk_grille(west, yellow, iron, dark, 0.12, west_width - 0.12)
    kiosk_grille(frontage, yellow, iron, dark, 0.15, width - 0.15)
    kiosk_counter(west, (white, dark, glass, gold, leaf, paper))
    kiosk_visors(west, west_width, visor, fascia, reach=0.375)

    left_eave, right_eave = -0.11, width + 0.026
    front_eave, back_eave = 0.12, -KIOSK_DEPTH - 0.10
    corners = tuple(frontage.p(a, eaves, d) for a, d in ((left_eave, front_eave), (right_eave, front_eave),
                                                        (right_eave, back_eave), (left_eave, back_eave)))
    mid, peak = width * 0.5, 2.99
    ridge_front = frontage.p(mid, peak, -0.38)
    ridge_back = frontage.p(mid, peak, -KIOSK_DEPTH + 0.36)
    roof_peaks = ((ridge_front,), (ridge_back, ridge_front), (ridge_back,), (ridge_front, ridge_back))
    for a, b, ridge in zip(corners, corners[1:] + corners[:1], roof_peaks, strict=True):
        roof.face((a, b, *ridge), (0, 0, 1))
        kiosk_tile_courses((tile_a, tile_b), a, b, ridge)
    for frame, length in frames(tuple((x, -y) for x, y, _ in corners)):
        frame.box(fascia, 0.0, length, eaves - 0.088, eaves, -0.016, 0.015, faces="FKLRTB")
    kiosk_roof_tarp(frontage, cover, mid, eaves, peak, width * .5 + .07)

    objects = []
    for bucket in (wall, base, yellow, dark, iron, roof, visor, fascia, tile_a, tile_b, cover, white, glass,
                   gold, leaf, paper):
        obj = bucket.build(collection)
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "architecture"
        if not render_only and bucket in (wall, base, roof):
            obj["bandra_collision"] = True
        if bucket is cover:
            smooth_cloth(obj)
        objects.append(obj)
    return objects



def build(collection):
    palette = {
        "wall": ((0.63, 0.55, 0.42), 0.90, WEA), "brick": ((0.56, 0.27, 0.178), 0.92, PLA),
        "brick_dark": ((0.454, 0.206, 0.137), 0.95, PLA), "timber": ((0.17, 0.115, 0.078), 0.72, {}),
        "glass": ((0.15, 0.20, 0.19), 0.35, {}), "fascia": ((0.90, 0.848, 0.742), 0.82, WEA),
        "paint_red": ((0.53, 0.082, 0.070), 0.85, {}), "paint_blue": ((0.118, 0.153, 0.35), 0.85, {}),
        "pharmacy_green": ((0.08, 0.46, 0.30), 0.79, {}),
        "interior": ((0.60, 0.544, 0.404), 0.94, {}), "stock": ((0.43, 0.497, 0.411), 0.92, {}),
        "concrete": ((0.59, 0.574, 0.527), 0.93, PLA),
        "stair_wall": ((0.52, 0.449, 0.29), 0.92, WEA),
        "stair_shade": ((0.18, 0.155, 0.12), 0.95, PLA),
        "stair_nosing": ((0.46, 0.419, 0.35), 0.95, PLA),
        "handrail": ((0.18, 0.14, 0.099), 0.83, {}),
        "roof": ((0.38, 0.30, 0.23), 0.91, dict(tex="clay_tile.jpg")),
        "steel": ((0.28, 0.23, 0.17), 0.75, dict(metal=0.20)),
        "cloth": ((0.80, 0.78, 0.71), 0.94, {}), "cloth_shadow": ((0.65, 0.63, 0.57), 0.94, {}),
    }
    materials = {name: Bucket(f"Waroda_{name}", M(f"waroda_chemist_{name}", color, roughness, **maps))
                 for name, (color, roughness, maps) in palette.items()}
    for key, material in (("stair_door", "timber"), ("stair_treads", "concrete"),
                          ("stair_collision", "concrete")):
        materials[key] = Bucket(f"Waroda_{key}", materials[material].mat)
    (back, back_width), (gable, gable_width), (front, width), (other, other_width) = tuple(frames())
    wall = materials["wall"]
    chemist(front, width, materials)
    upper_front(front, width, materials)
    for edge, span in ((back, back_width), (other, other_width), (gable, gable_width)):
        edge.box(wall, 0.0, span, 0.0, EAVES, -.14, 0.0, faces="FKLRTB")
    # Keep the opening on the angled front. Run the flight inward parallel to
    # the long wall so the lower side remains within the new footprint.
    stairway(Frame(front.o, front.t, STAIR_OUTWARD), materials)
    for gable_frame, length in ((gable, gable_width), (other, other_width)):
        wall.face([gable_frame.p(0.0, EAVES, 0.0), gable_frame.p(length, EAVES, 0.0),
                   gable_frame.p(length * 0.5, RIDGE, 0.0)], gable_frame.nb)
    roof = roof_and_canopy(collection, front, width, gable, gable_width, other, other_width, back, back_width, materials)
    foundation = footprint_volume(collection, "V1_WarodaChemist_Foundation", FOOTPRINT, -.12, .0, wall.mat,
                                  collision_only=True)
    objects = [roof, foundation]
    for key, bucket in materials.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f"V1_WarodaChemist_{key}"
        # The reviewed parcel, entrance and stair recess are already laid out
        # against the road. Keep their solid faces through route clearance.
        obj["bandra_section"] = "collision" if key == "stair_collision" else "architecture"
        if key in {"wall", "concrete", "interior", "glass", "roof", "stair_wall", "stair_door", "stair_collision"}:
            obj["bandra_collision"] = True
        objects.append(obj)
    return objects + build_blue_tarp(collection)
