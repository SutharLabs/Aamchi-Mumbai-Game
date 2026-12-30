"""Rebuild the visible background elevations on the Chapel Road junction approaches."""

import math
import random

import numpy as np

from L2_facades import Bucket, Frame, M, PLA, WEA, area, ring_of
from bandra_studio import write_sign
from solid_architecture import footprint_volume, roof_volume
from waroda_junction_frontage import CORNER_HOUSE, frames, window_cage
from waroda_shop_alignment import JUICE_START, SHOP_APRON, WARODA_ALONG, WARODA_OUT


MARKET_ROW = 792086692
MARKET_NEIGHBOR = 356425952
WARODA_BACKDROP = 357472313
BAZAR_WORKSITE_ROOF = 1422164506
JUNCTION = np.array((155.78, -476.95))
BOX = "FKLRTB"
JUICE_WIDTH, JUICE_DEPTH = 4.06, 2.0
WHITE_ROSE_WIDTH, WHITE_ROSE_DEPTH = 6.35, 2.20
WHITE_ROSE_RIDGE = 8.55
JUICE_FRONT = Frame(JUICE_START, WARODA_ALONG, WARODA_OUT)


def white_rose_footprint():
    # The near end starts at the juice counter's end wall. Leave the old
    # grocer approach farther up Waroda Road free of the new building.
    end = JUICE_WIDTH + WHITE_ROSE_WIDTH
    corners = ((end, 0), (JUICE_WIDTH, 0), (JUICE_WIDTH, -WHITE_ROSE_DEPTH), (end, -WHITE_ROSE_DEPTH))
    return [(x, -y) for x, y, _ in (JUICE_FRONT.p(a, 0, d) for a, d in corners)]


def public_edges(building):
    ring = ring_of(building)
    if area(ring) < 0:
        ring.reverse()
    edges = tuple(frames(ring))

    def alignment(edge):
        frame, length = edge
        delta = JUNCTION - (np.asarray(frame.o) + np.asarray(frame.t) * length * 0.5)
        return float(delta @ frame.n) / max(1.0, np.linalg.norm(delta))

    main = max(edges, key=alignment)
    # The west side along the road and the return toward the junction are both visible.
    street = min(edges, key=lambda edge: edge[0].n[0])
    return ring, edges, (main,) if street == main else (main, street)


def facade_mask(buildings):
    """Retire stock eaves and window furniture on the upper faces we dress."""
    spans = [edge for b in buildings if b["way"] in (MARKET_ROW, WARODA_BACKDROP) for edge in public_edges(b)[2]]
    worksite = next((b for b in buildings if b["way"] == BAZAR_WORKSITE_ROOF), None)
    if worksite:
        spans.append(max(public_edges(worksite)[1], key=lambda edge: edge[0].n[0]))
    neighbor = next((b for b in buildings if b["way"] == MARKET_NEIGHBOR), None)
    neighbor_street = min(public_edges(neighbor)[1], key=lambda edge: edge[0].n[0]) if neighbor else None

    def mask(vertices_xz, heights):
        centers = vertices_xz.mean(axis=1)
        mid = heights.mean(axis=1)
        masked = np.zeros(len(centers), dtype=bool)
        for frame, length in spans:
            delta = centers - frame.o
            along = delta @ frame.t
            offset = delta @ frame.n
            masked |= ((mid >= 3.03) & (mid < 7.25) & (along > -0.04) & (along < length + 0.04)
                       & (offset > -0.18) & (offset < 0.88))
        if neighbor_street:
            frame, length = neighbor_street
            delta = centers - frame.o
            along, offset = delta @ frame.t, delta @ frame.n
            masked |= ((mid > 3.06) & (mid < 9.34) & (along > -0.04) & (along < length * 0.71)
                       & (offset > -0.15) & (offset < 0.92))
        return masked

    return mask


def tarp(frame, cloth, seam, left, right, sill, crown, stand_off=0.17):
    def point(u, v):
        sag = 0.14 * math.sin(math.pi * u) - 0.045 * math.sin(5 * math.pi * u)
        depth = stand_off + (0.08 * math.sin(11 * math.pi * u + v) + 0.06) * (1.0 - v)
        return frame.p(left + (right - left) * u, sill + (crown - sill) * v - sag * (1.0 - v), depth)

    for i in range(17):
        a, b = i / 17, (i + 1) / 17
        for j in range(4):
            low, high = j / 4, (j + 1) / 4
            (seam if i in (3, 9, 13) else cloth).face(
                [point(a, low), point(b, low), point(b, high), point(a, high)], frame.nb)


def caged_bay(frame, models, a, b, y, depth, floor, index):
    """Build the shallow concrete sill and full steel basket above the shops."""
    top = y + 1.54
    middle = (a + b) * 0.5
    trim, iron = models["market_render"], models["iron"]
    frame.box(models["shade"], a + 0.03, b - 0.03, y + 0.035, top - 0.04, 0.018, 0.025, faces="F")
    frame.quad(models["market_glass"], a + 0.094, b - 0.094, y + 0.15, top - 0.19, 0.031)
    for x in (a + 0.062, middle, b - 0.062):
        frame.box(models["market_aluminum"], x - 0.023, x + 0.023, y + 0.13, top - 0.15, 0.026, 0.070)
    frame.box(models["market_aluminum"], a + 0.065, b - 0.065, top - 0.51, top - 0.473, 0.026, 0.071)
    frame.box(trim, a - 0.07, b + 0.07, y - 0.18, y - 0.035, -0.04, depth + 0.045, faces="FTBLR")
    frame.box(trim, a - 0.024, b + 0.024, y - 0.24, y - 0.18, -0.04, depth - 0.02, faces="FBLR")
    frame.box(models["market_sheet"], a - 0.09, b + 0.09, top, top + 0.043,
              -0.025, depth + 0.09, faces="FKLRTB")
    for x in (a, b):
        frame.box(iron, x - 0.013, x + 0.013, y - 0.035, top + 0.014, -0.012, depth + 0.012, faces="FLRTB")
        for depth_in_cage in (depth / 3, depth * 2 / 3):
            frame.box(iron, x - 0.009, x + 0.009, y - 0.017, top, depth_in_cage - 0.009, depth_in_cage + 0.009)
    for level in range(10):
        h = y + 0.016 + level * (top - y - 0.032) / 9
        frame.box(iron, a, b, h - 0.008, h + 0.008, depth - 0.008, depth + 0.008)
        for x in (a, b):
            frame.box(iron, x - 0.006, x + 0.006, h - 0.007, h + 0.007, 0.034, depth)
    columns = math.ceil((b - a) / 0.15)
    for column in range(1, columns):
        x = a + (b - a) * column / columns
        frame.box(iron, x - 0.006, x + 0.006, y, top, depth - 0.007, depth + 0.007)
        if column % 2:
            frame.box(iron, x - 0.008, x + 0.008, y - 0.022, y - 0.006, 0.035, depth)

    # Keep residential detail inside the steel cage and vary which bays carry it.
    if (floor + index) % 3 == 1:
        frame.box(models["market_pot"], a + 0.20, a + 0.54, y + 0.01, y + 0.17, 0.18, depth - 0.08)
        for i, x in enumerate((a + 0.23, a + 0.32, a + 0.43, a + 0.51)):
            h = y + (0.34 + 0.10 * (i % 2))
            models["market_leaf"].face([frame.p(x - 0.11, h - 0.13, depth - 0.10),
                                        frame.p(x + 0.09, h - 0.08, depth - 0.10),
                                        frame.p(x + 0.04, h + 0.12, depth - 0.18)], frame.nb)
    elif floor == 2:
        frame.quad(models["market_laundry"], a + 0.10, a + 0.51, y + 0.15, y + 0.70, depth - 0.018)


def air_conditioner(frame, models, center, y):
    skin, vent = models["market_aluminum"], models["market_sheet"]
    frame.box(skin, center - 0.34, center + 0.34, y, y + 0.46, 0.046, 0.36, faces="FKLRTB")
    frame.box(vent, center - 0.32, center + 0.32, y - 0.045, y, 0.035, 0.43, faces="FLRTB")
    for x in (center - 0.26, center + 0.25):
        frame.prism(vent, ((x - 0.02, y - 0.30), (x + 0.025, y - 0.06),
                            (x - 0.02, y - 0.06)), 0.02, 0.15)
    for i in range(8):
        offset = (i - 3.5) * 0.036
        half = math.sqrt(0.17 ** 2 - offset ** 2)
        frame.quad(vent, center - 0.08 - half, center - 0.08 + half,
                   y + 0.224 + offset, y + 0.231 + offset, 0.364)
    for i in range(4):
        x = center + 0.144 + 0.032 * i
        frame.quad(vent, x, x + 0.008, y + 0.11, y + 0.36, 0.364)


def market_frontage(frame, width, models):
    # The two cage stacks sit above the smaller shop bays. A broad pink wall and
    # uninterrupted grey bands run toward the junction-side corner.
    rose = models["rose"]
    frame.quad(rose, 0.015, width - 0.015, 2.94, 10.30, 0.017)
    for y in (3.14, 5.57, 7.94):
        frame.box(models["market_belt"], 0.012, width - 0.012, y, y + 0.20, 0.015, 0.068, faces="FLRTB")
    for floor, height in enumerate((3.66, 6.06, 8.42)):
        for i, (fraction, cage_width) in enumerate(((0.57, 1.77), (0.85, 1.44))):
            center = width * fraction
            caged_bay(frame, models, center - cage_width * 0.5, center + cage_width * 0.5,
                      height, 0.48 if i else 0.58, floor, i)
    air_conditioner(frame, models, width * 0.83, 2.99)


def market_neighbor_frontage(building, models):
    # The next parcel down the lane is the best fit for the shallower, blue-tarp
    # eaves in the reverse Bazar view. Keep the busy ground floor and entry mesh.
    frame, width = min(public_edges(building)[1], key=lambda edge: edge[0].n[0])
    span = width * 0.70
    frame.quad(models["market_cream"], 0.014, span, 3.10, 8.99, 0.018)
    for i, center in enumerate((1.30, 3.68, 6.25)):
        for floor, y in enumerate((3.63, 6.18)):
            caged_bay(frame, models, center - 0.79, center + 0.79, y,
                      0.40 if i == 2 else 0.48, floor, i + 1)
    # Corrugation runs down the eave slope, with a dark continuous fascia below.
    frame.box(models["market_sheet"], 0.015, span, 8.79, 8.93, 0.04, 0.57, faces="FLRTB")
    for i in range(78):
        a, b = span * i / 78, span * (i + 1) / 78
        y0 = 8.95 + (0.022 if i % 2 == 0 else 0.0)
        y1 = 8.95 + (0.022 if i % 2 else 0.0)
        models["market_sheet"].face([frame.p(a, y0, -0.015), frame.p(b, y1, -0.015),
                                     frame.p(b, y1 - 0.095, 0.67), frame.p(a, y0 - 0.095, 0.67)], (0, 0, 1))
    tarp(frame, models["blue"], models["blue_shadow"], 0.08, 4.92, 7.38, 8.88, stand_off=0.583)
    tarp(frame, models["blue"], models["blue_shadow"], 5.36, span - 0.07, 7.67, 8.87, stand_off=0.565)


def compose_elevation(building, models):
    ring, edges, public = public_edges(building)
    market = building["way"] == MARKET_ROW
    shell = models["rose" if market else "grey"]
    cornice, shadow = models["trim"], models["shade"]
    height = 10.30 if market else 8.23
    for frame, length in edges:
        frame.quad(shell, 0.0, length, building["h"] - 0.04, height, 0.0)
        frame.box(cornice, 0.02, length - 0.02, height - 0.20, height - 0.04, -0.03, 0.14, faces="FTB")

    models["roof"].face([(x, -z, height) for x, z in ring], (0, 0, 1))
    for edge_index, (frame, length) in enumerate(public):
        if market and frame.n[0] < -0.75:
            market_frontage(frame, length, models)
            continue
        # The original ground-floor shops and doors remain playable on this parcel.
        frame.quad(shell, 0.02, length - 0.02, 3.04, building["h"] + 0.02, 0.016)
        bays = 3 if length > 7.15 else 2
        bay = length / bays
        floor_heights = (3.92, 6.27, 8.52) if market else (3.82, 6.04)
        frame.box(shadow, 0.09, 0.15, 3.08, height - 0.21, 0.045, 0.095)
        for floor, y in enumerate(floor_heights):
            frame.box(cornice, 0.03, length - 0.03, y - 0.29, y - 0.20, -0.02, 0.14, faces="FTB")
            for index in range(bays):
                center = (index + 0.5) * bay
                wide = min(bay * 0.34, 0.96) if market else min(bay * 0.34, 0.84)
                a, b = center - wide, center + wide
                if market and (index + edge_index) % 3 == 0:
                    frame.box(shadow, a, b, y - 0.02, y + 1.33, -0.01, 0.12, faces="FLRTB")
                    window_cage(frame, models["iron"], a + 0.018, b - 0.018, y, y + 1.28)
                    frame.box(cornice, a - 0.08, b + 0.08, y + 1.32, y + 1.40, -0.02, 0.26, faces="FLRTB")
                else:
                    frame.box(shadow, a, b, y + 0.14, y + 1.16, 0.01, 0.047, faces="F")
                    frame.quad(models["glass"], a + 0.055, b - 0.055, y + 0.19, y + 1.11, 0.052)
                    frame.box(cornice, a - 0.07, b + 0.07, y + 0.07, y + 0.17, 0.01, 0.13, faces="FT")
                    frame.box(shadow, center - 0.018, center + 0.018, y + 0.16, y + 1.16, 0.051, 0.063)
                if market and floor == 0:
                    frame.box(shadow, a + 0.09, a + 0.37, y - 0.21, y + 0.08, 0.025, 0.18, faces="FLRTB")

        if not market and edge_index == 0:
            tarp(frame, models["blue"], models["blue_shadow"], length * 0.30, length * 0.79, 4.24, 5.90)


def wash_house_windows(frame, width, models, *, corner=False):
    wall, trim, shade = (models[name] for name in ("limewash", "concrete", "weather"))
    glass, frames = models["old_glass"], models["pale_timber"]
    layouts = (
        (3.68, 4.92, ((0.07, 0.44), (0.54, 0.91))),
        (6.44, 7.45, ((0.09, 0.38), (0.56, 0.88)) if corner else ((0.06, 0.26), (0.40, 0.61), (0.73, 0.93))),
    )
    previous = 3.02
    for low, top, bays in layouts:
        frame.quad(wall, 0.0, width, previous, low, 0.045)
        start = 0.0
        for index, (left, right) in enumerate(bays):
            a, b = left * width, right * width
            frame.quad(wall, start, a, low, top, 0.045)
            frame.quad(shade, a, b, low, top, 0.014)
            frame.box(shade, a, b, low, top, 0.010, 0.047, "LRTB")
            frame.quad(glass, a + 0.04, b - 0.04, low + 0.058, top - 0.054, 0.021)
            for x in (a + 0.032, a + (b - a) / 3, a + (b - a) * 2 / 3, b - 0.032):
                frame.box(frames, x - 0.016, x + 0.016, low + 0.039, top - 0.029, 0.015, 0.047, "FRT")
            for y in (low + 0.05, top - 0.07):
                frame.box(frames, a + 0.025, b - 0.025, y, y + 0.028, 0.014, 0.054, "FT")
            projection = 0.47 if low < 4.0 and index == 0 else 0.27
            frame.box(trim, a - 0.11, b + 0.11, top + 0.035, top + 0.105, 0.035, projection, "FLRTB")
            frame.box(trim, a - 0.06, b + 0.06, low - 0.057, low + 0.007, 0.031, 0.16, "FRT")
            if low < 4.0 and index == 0 and not corner:
                for x in (a - 0.065, b):
                    frame.box(trim, x, x + 0.065, low, top + 0.045, 0.043, projection, "FLR")
            start = b
        frame.quad(wall, start, width, low, top, 0.045)
        previous = top
    frame.quad(wall, 0.0, width, previous, 8.02, 0.045)
    frame.box(trim, 0.0, width, 5.96, 6.034, 0.042, 0.087, "FTB")


def water_marks(frame, width, models, seed):
    rng = random.Random(seed)
    for high in (5.945, 7.965):
        for i in range(9):
            x = width * (i + 0.5) / 9 + rng.uniform(-.075, .075)
            span = rng.uniform(.016, .057)
            length = rng.uniform(.11, .51)
            frame.quad(models["water_streak"], x - span, x + span, high - length, high, .047)


def corrugated_cover(frame, models, left, right, back, front, high, low):
    """Give the verge-side sheet roof a continuous ripple across its span."""
    sheet, rust = models["sheet"], models["rust_sheet"]
    runs = max(2, round((right - left) / 0.10))
    for i in range(runs):
        start = left + (right - left) * i / runs
        end = left + (right - left) * (i + 1) / runs
        for j, (h0, h1) in enumerate(((0.0, 0.018), (0.018, 0.018), (0.018, 0.0))):
            a = start + (end - start) * j / 3
            b = start + (end - start) * (j + 1) / 3
            bucket = rust if (i + 7) % 17 == 0 else sheet
            bucket.face([frame.p(a, high + h0, back), frame.p(b, high + h1, back),
                         frame.p(b, low + h1, front), frame.p(a, low + h0, front)], (0, 0, 1))
    frame.box(rust, left, right, low - 0.038, low + 0.013, front - 0.036, front, "FB")


def juice_tin_roofs(collection, frame, models):
    """Build the street awning and its separate, higher back roof in overlapped zinc sheets."""
    pitch = .13
    # Sheet widths share one profile so the lapped edge settles over the adjoining flute.
    profile = ((0, .0), (.19, .0), (.32, .012), (.48, .026), (.62, .026), (.81, .011), (1, .0))
    roof_settings = (
        ("Main", (0.012, JUICE_WIDTH - .018), (-JUICE_DEPTH - .11, .07), (2.92, 2.73)),
        ("Canopy", (-.028, JUICE_WIDTH + .026), (-.10, .49), (2.685, 2.575)),
    )
    roofs = []
    for name, (left, right), (back, front), (high, low) in roof_settings:
        flutes = round((right - left) / pitch)
        width = (right - left) / flutes
        for panel, (begin, finish) in enumerate(zip((0, flutes // 3, flutes * 2 // 3),
                                                     (flutes // 3, flutes * 2 // 3, flutes), strict=True)):
            # One-flute laps have a small height change like stacked thin sheet metal.
            positions = [(left + width * (i + t), h + .009 * (panel % 2))
                         for i in range(max(0, begin - 1), finish) for t, h in profile[:-1]]
            positions.append((left + width * finish, .009 * (panel % 2)))
            faces = []
            for (a, h0), (b, h1) in zip(positions, positions[1:]):
                faces.append((frame.p(a, high + h0, back), frame.p(b, high + h1, back),
                              frame.p(b, low + h1, front), frame.p(a, low + h0, front)))
            skin = models[("tin_zinc", "tin_aged", "tin_dull")[(panel + int(name == "Main")) % 3]].mat
            roofs.append(roof_volume(collection, f"V1_PerfectJuice_{name}_Sheet_{panel + 1}", faces, .012, skin))
    iron = models["canopy_iron"]
    frame.box(iron, -.025, JUICE_WIDTH + .023, 2.54, 2.574, .409, .443, BOX)
    frame.box(iron, .011, JUICE_WIDTH - .011, 2.634, 2.667, -.075, -.033, BOX)
    for a in (.17, 1.99, 3.86):
        frame.box(iron, a - .017, a + .017, 2.57, 2.601, -.07, .435, BOX)
    return roofs


def cleaners_at_street(frame, width, models, solid):
    wall, door, step, plinth, iron = (models[k] for k in ("store_white", "pale_timber", "step", "plinth", "canopy_iron"))
    a, b, c = width - 3.54, width - 1.88, width - 0.045
    frame.box(wall, a, c, 0.013, 3.06, -0.86, -0.64, BOX)
    frame.box(solid, a, c, 0.013, 3.06, -0.86, -0.64, BOX)
    frame.box(wall, b, c, 2.46, 3.05, -0.64, 0.046, "FLRTB")
    for x, end in ((b, b + 0.17), (c - 0.16, c)):
        frame.box(wall, x, end, 0.014, 2.47, -0.64, 0.04, "FLRT")
        frame.box(plinth, x - 0.005, end + 0.005, 0.02, 0.42, -0.61, 0.053, "FLT")
    for index, depth in enumerate((0.043, -0.15, -0.36)):
        y = (index + 1) * 0.132
        frame.box(step, b + 0.105, c - 0.095, 0.018, y, -0.647, depth, "FLRT")
        frame.box(solid, b + 0.105, c - 0.095, 0.018, y, -0.647, depth, "FLRT")
        for j in range(16):
            start = b + 0.13 + (c - b - 0.25) * j / 16
            frame.box(plinth, start, start + 0.013, y + 0.002, y + 0.007, depth - 0.132, depth - 0.035, "FT")
    start, end = b + 0.207, c - 0.203
    frame.box(door, start, end, 0.395, 2.44, -0.646, -0.578, "FLRT")
    center = (start + end) / 2
    for left, right in ((start, center - 0.014), (center + 0.014, end)):
        for y in (0.48, 0.962, 1.444, 1.926):
            frame.box(models["panel_shade"], left + 0.07, right - 0.07, y, y + 0.365, -0.579, -0.565, "FLRT")
            frame.quad(door, left + 0.088, right - 0.088, y + 0.022, y + 0.341, -0.562)
    frame.box(iron, center - 0.12, center + 0.085, 1.20, 1.23, -0.56, -0.51, "FTB")
    frame.box(models["board_blue"], b - 0.03, c + 0.026, 2.56, 3.08, 0.035, 0.185, BOX)
    for y in (2.591, 3.037):
        frame.box(door, b - 0.009, c + 0.006, y, y + 0.018, 0.188, 0.196, "FT")
    write_sign(frame, models["ink_white"], "WHITE ROSE CLEANERS", (b + c) / 2, 2.755, 0.195, c - b - 0.11, 0.19)
    write_sign(frame, models["ink_white"], "3 WARODA ROAD, BANDRA (W)", (b + c) / 2, 2.651, 0.195, c - b - 0.16, 0.075)
    frame.box(models["shutter"], a + 0.06, b - 0.075, 0.045, 2.47, -0.506, -0.455, BOX)
    for i in range(27):
        y = 0.07 + i * 0.088
        frame.box(models["slat_edge"], a + 0.061, b - 0.076, y, y + 0.012, -0.455, -0.444, "FT")
    for x in (a + 0.035, b - 0.087):
        frame.box(iron, x, x + 0.039, 0.046, 2.466, -0.54, -0.426, "FLRT")
    corrugated_cover(frame, models, a - 0.025, b + 0.045, -0.46, 0.44, 2.94, 2.765)
    for y in (2.48, 2.742):
        frame.box(iron, a - 0.035, b + 0.045, y, y + 0.032, 0.386, 0.423, "FLRTB")
    for x in (a - 0.02, a + (b - a) * 0.54, b + 0.021):
        frame.box(iron, x, x + 0.028, 2.49, 2.768, 0.385, 0.415, "FLRT")
        frame.box(iron, x, x + 0.028, 2.74, 2.775, -0.42, 0.43, "FLRT")
        base_x, minus_z, _ = frame.p(x + 0.014, 0.0, 0.0)
        canopy_side = Frame((base_x, -minus_z), frame.n, frame.t)
        canopy_side.prism(iron, ((-0.39, 2.52), (-0.39, 2.55), (0.39, 2.765), (0.39, 2.733)),
                          -0.014, 0.014)
    # The silver shutter roller and its darker bearing blocks sit in the open hood.
    roller_left, roller_right = a + 0.10, b - 0.085
    along_shutter = Frame(frame.o, frame.n, frame.t)
    round_profile = [(-0.335 + 0.027 * math.cos(i * math.tau / 8.0),
                      2.525 + 0.027 * math.sin(i * math.tau / 8.0)) for i in range(8)]
    along_shutter.prism(models["market_aluminum"], round_profile, roller_left, roller_right)
    for x in (roller_left, roller_right):
        frame.box(iron, x - 0.025, x + 0.025, 2.478, 2.57, -0.389, -0.299, BOX)
    frame.box(wall, a - 0.45, a + 0.018, 2.32, 3.052, -0.21, 0.041, BOX)
    air_conditioner(frame, models, a - 0.25, 2.40)

    return_end = a - 0.65
    for bucket in (wall, solid):
        frame.box(bucket, 0.0, return_end, .015, 3.06, -.37, .035, "FKLRT")
        frame.box(bucket, return_end, a, .015, 3.06, -.64, -.37, BOX)
    frame.box(plinth, .006, return_end - .006, .025, .248, .021, .050, "FLRT")
    vent = .52 * return_end
    frame.box(models["weather"], vent - .34, vent + .34, 1.44, 2.04, .034, .076, "FLRT")
    for y in np.arange(1.50, 2.00, .067):
        frame.box(models["panel_shade"], vent - .305, vent + .305, y, y + .021, .071, .093, "FT")


def fruit_model(frame, bucket, center, height, depth, radius, tall):
    def p(i, y, scale):
        angle = i * math.tau / 7
        return frame.p(center + math.cos(angle) * radius * scale, y,
                       depth + math.sin(angle) * radius * scale)

    for i in range(7):
        a, b = i, i + 1
        bucket.face([p(a, height - tall * 0.5, 1.0), p(b, height - tall * 0.5, 1.0),
                     p(b, height + tall * 0.4, 0.76), p(a, height + tall * 0.4, 0.76)],
                    (math.cos((i + 0.5) * math.tau / 7) * frame.tb[0] + math.sin((i + 0.5) * math.tau / 7) * frame.nb[0],
                     math.cos((i + 0.5) * math.tau / 7) * frame.tb[1] + math.sin((i + 0.5) * math.tau / 7) * frame.nb[1], 0))
        bucket.face([p(a, height + tall * 0.4, 0.76), p(b, height + tall * 0.4, 0.76),
                     frame.p(center, height + tall * 0.61, depth)], (0, 0, 1))


def pineapple_crown(frame, leaves, center, y, depth, index):
    for leaf in range(7):
        direction = (leaf + index * 0.35) * math.tau / 7
        across, outward = math.cos(direction), math.sin(direction)
        rise = 0.075 + 0.013 * (leaf % 3)
        spread = 0.044 + 0.010 * (leaf % 3)
        leaves.face((frame.p(center + across * 0.012, y, depth + outward * 0.012),
                     frame.p(center + across * 0.029 - outward * 0.015, y + rise * .66,
                             depth + outward * 0.029 + across * 0.015),
                     frame.p(center + across * spread, y + rise, depth + outward * spread),
                     frame.p(center + across * 0.026 + outward * 0.013, y + rise * .53,
                             depth + outward * 0.026 - across * 0.013)), (0.0, 0.0, 1.0))


def pineapple_eyes(frame, eyes, center, y, depth, radius, tall):
    for sector in range(7):
        start, end = (i * math.tau / 7 for i in (sector, sector + 1))
        angle = (start + end) / 2
        outward = math.cos(angle), math.sin(angle)
        corners = [(math.cos(i), math.sin(i)) for i in (start, end)]
        normal = tuple(outward[0] * frame.tb[i] + outward[1] * frame.nb[i] for i in range(3))
        for row in range(3):
            band = -0.28 + row * 0.27
            middle = 0.38 + 0.24 * (row % 2)
            points = []
            for weight, lift in ((middle - .13, band), (middle, band - .067),
                                 (middle + .13, band), (middle, band + .067)):
                scale = radius * (1.0 - .24 * (lift + .5) / .9)
                a, d = ((left * (1 - weight) + right * weight) * scale + n * .0014
                        for left, right, n in zip(*corners, outward, strict=True))
                points.append(frame.p(center + a, y + tall * lift, depth + d))
            eyes.face(points, normal)


def juice_board_fruit(frame, models):
    """Paint the small fruit and juice illustrations below the shop lettering."""
    depth, y = 0.038, 2.106
    rind, melon, citrus = (models[key] for key in ("produce_green", "produce_red", "produce_gold"))
    for center in (0.39, 1.86, 3.46):
        frame.prism(rind, ((center - .13, y - .063), (center + .12, y - .051),
                           (center - .025, y + .076)), depth, depth + .002)
        frame.prism(melon, ((center - .10, y - .045), (center + .086, y - .036),
                            (center - .021, y + .065)), depth + .002, depth + .004)
    for center in (0.87, 2.51, 3.82):
        for offset, lift, radius in ((-.048, -.022, .052), (.042, .010, .066)):
            rim = [(center + offset + radius * math.cos(i * math.tau / 9),
                    y + lift + radius * math.sin(i * math.tau / 9)) for i in range(9)]
            frame.prism(citrus, rim, depth, depth + .002)
        frame.prism(rind, ((center + .045, y + .067), (center + .102, y + .085),
                           (center + .073, y + .049)), depth, depth + .002)
    for center in (1.40, 3.01):
        frame.prism(models["ink_white"], ((center - .046, y - .065), (center + .046, y - .065),
                                          (center + .067, y + .064), (center - .067, y + .064)), depth, depth + .004)
        frame.prism(citrus, ((center - .038, y - .057), (center + .037, y - .057),
                             (center + .052, y + .019), (center - .052, y + .019)), depth + .004, depth + .006)


def perfect_juice_stall(collection, frame, models, solid):
    start, end = 0.0, JUICE_WIDTH
    wall, shade, iron, crate = (models[k] for k in ("old_stucco", "stall_curtain", "canopy_iron", "crate"))
    for bucket in (wall, solid):
        frame.box(bucket, start, end, 0.015, 2.70, -JUICE_DEPTH, -JUICE_DEPTH + 0.12, BOX)
    for bucket in (models["step"], solid):
        frame.box(bucket, start, end, 0.008, 0.09, -JUICE_DEPTH, SHOP_APRON, BOX)
    for a in (start, end - 0.13):
        for bucket in (wall, solid):
            frame.box(bucket, a, a + 0.13, 0.015, 2.67, -JUICE_DEPTH + 0.11, 0, "FKLRTB")
        frame.box(iron, a + 0.10, a + 0.156, 0.04, 2.64, -0.061, 0.013, "FLRT")
    roofs = juice_tin_roofs(collection, frame, models)

    # Fill the angled meeting with the hut's rear wall. Its Waroda grille
    # and the display in front of it stay open.
    x, y, _ = frame.p(0, 0, -JUICE_DEPTH)
    miter = (frame.o, CORNER_HOUSE[3], CORNER_HOUSE[2], (x, -y))
    for edge, length in frames(miter):
        edge.quad(wall, 0, length, 0.015, 2.48, 0.0)
    roofs.append(footprint_volume(collection, "V1_PerfectJuice_HutJoint_Solid", miter, .015, 2.48,
                                  wall.mat, collision_only=True))
    fold = tuple((x, -z, roof_y) for (x, z), roof_y in zip(miter, (2.70, 2.56, 2.61, 2.89), strict=True))
    roofs.append(roof_volume(collection, "V1_PerfectJuice_HutJoint_Tin", (fold,), .020, models["tin_aged"].mat))
    tarp(frame, shade, models["canopy_iron"], start + 0.19, end - 0.21, 0.31, 1.83, stand_off=-0.40)
    frame.box(models["board_cream"], start + 0.12, end - 0.13, 1.91, 2.51, -0.067, 0.029, BOX)
    write_sign(frame, models["ink_red"], "PERFECT JUICE CENTRE & SNACKS", (start + end) / 2,
               2.237, .036, 3.65, .230)
    frame.quad(models["ink_red"], start + 0.12, end - 0.13, 1.933, 2.012, 0.035)
    write_sign(frame, models["ink_white"], "WARODA ROAD, BANDRA (W)", (start + end) / 2, 1.944, 0.037, 2.50, 0.049)
    juice_board_fruit(frame, models)
    rng = random.Random(357472313)
    colors = ("produce_red", "produce_gold", "produce_green")
    for index, center in enumerate((start + 0.56, start + 1.53, start + 2.79)):
        y = 0.36 if index != 1 else 0.72
        frame.box(crate, center - 0.32, center + 0.32, 0.014, y, -0.62, -0.10, BOX)
        frame.box(solid, center - 0.32, center + 0.32, 0.014, y, -0.62, -0.10, BOX)
        for bar in range(4):
            h = 0.11 + bar * (y - 0.16) / 4
            frame.box(iron, center - 0.31, center + 0.31, h, h + 0.016, -0.102, -0.092, "FT")
        bucket = models[colors[index]]
        for row in range(3):
            for i in range(4):
                a = center - 0.24 + i * 0.148 + rng.uniform(-0.016, 0.016)
                d = -0.20 - row * 0.15
                tall = 0.106 if index != 1 else 0.187
                fruit_y = y + tall * 0.51
                fruit_model(frame, bucket, a, fruit_y, d, 0.061, tall)
                if index == 1:
                    pineapple_crown(frame, models["produce_green"], a, fruit_y + tall * 0.48, d, i + row)
                    pineapple_eyes(frame, crate, a, fruit_y, d, 0.061, tall)
    return roofs


def white_rose_frontage(collection, building, models, solid):
    _, edges, _ = public_edges(building)
    street, width = min(edges, key=lambda edge: edge[0].n[0])
    junction_end = min(edges, key=lambda edge: edge[0].n[1])
    for bucket in (models["step"], solid):
        street.box(bucket, 0, width, .006, .043, -WHITE_ROSE_DEPTH, SHOP_APRON, BOX)
    street.box(solid, .12, width - .12, .043, 8.055, -WHITE_ROSE_DEPTH + .12, -.88, BOX)
    for frame, length in edges:
        if frame is not street:
            frame.quad(models["limewash"], 0, length, 0.012, 3.02, 0.0)
        frame.box(solid, 0, length, 0.012 if frame is not street else 3.02, 8.02, -.13, 0.0, BOX)
        if frame is street or frame is junction_end[0]:
            wash_house_windows(frame, length, models, corner=frame is not street)
            water_marks(frame, length, models, 579 if frame is street else 109)
        else:
            frame.quad(models["limewash"], 0, length, building["h"] - 0.05, 8.02, 0.042)
        frame.box(models["roof_wood"], -0.08, length + 0.08, 7.97, 8.083, -0.055, 0.24, "FLRTB")
        for station in np.arange(0.15, length, 0.54):
            frame.box(models["roof_wood"], station, station + 0.046, 7.91, 8.035, 0.021, 0.235, "FLRTB")
    # Four joined slopes with triangular hips and a closed, matching soffit.
    a, b, c, d = [street.p(x, 8.055, depth)
                  for x, depth in ((-.19, .20), (width + .19, .20),
                                   (width + .19, -WHITE_ROSE_DEPTH - .14), (-.19, -WHITE_ROSE_DEPTH - .14))]
    r0, r1 = [street.p(x, WHITE_ROSE_RIDGE, -WHITE_ROSE_DEPTH * .50) for x in (.87, width - .87)]
    roof = roof_volume(collection, "V1_WhiteRose_ClosedHip",
                       ((a, b, r1, r0), (b, c, r1), (c, d, r0, r1), (d, a, r0)), .085, models["roof_tile"].mat)
    frame, length = junction_end
    tarp(frame, models["blue_tarp"], models["tarp_folds"], length * 0.05, length * 0.55, 3.35, 5.72, stand_off=0.115)
    tarp(frame, models["tarp_folds"], models["blue_tarp"], length * 0.15, length * 0.43, 3.27, 4.47, stand_off=0.148)
    cleaners_at_street(street, width, models, solid)
    return roof


def build_worksite_roof(collection, building, models):
    # The tarped roof is visible above the west-side hoarding. Its base follows
    # the existing parcel, with the height and folds estimated from the photos.
    ring = ring_of(building)
    if area(ring) < 0:
        ring.reverse()
    edges = tuple(frames(ring))
    if len(edges) != 4:
        raise ValueError("Review the four-sided Bazar shed roof against the updated footprint.")
    eave = building["h"] + 0.075
    peaks = [frame.p(length * 0.5, eave + rise, -0.54)
             for (frame, length), rise in zip(edges[::2], (0.95, 1.10), strict=True)]
    corners = [(x, -z, eave - (0.03 if index % 2 else 0.0)) for index, (x, z) in enumerate(ring)]
    surfaces = []
    for index, (frame, length) in enumerate(edges):
        a, b = corners[index], corners[(index + 1) % len(corners)]
        tops = ((peaks[0],), tuple(reversed(peaks)), (peaks[1],), tuple(peaks))[index]
        surfaces.append((a, b, *tops))
        frame.box(models["roof"], 0.0, length, eave - 0.10, eave, -0.06, 0.031, faces="F")

    frame, length = max(edges, key=lambda edge: edge[0].n[0])
    frame.quad(models["market_cream"], 0.01, length - 0.01, 3.11, eave - 0.02, 0.018)
    for i, center in enumerate((length * 0.24, length * 0.65)):
        a, b = center - 0.66, center + 0.66
        y, top = 4.23 + 0.11 * i, 5.69 + 0.11 * i
        frame.quad(models["shade"], a, b, y, top, 0.026)
        frame.box(models["market_render"], a - 0.05, b + 0.06, y - 0.11, y, -0.01, 0.18, faces="FLRTB")
        for j in range(13):
            x = a + (b - a) * j / 12
            frame.box(models["iron"], x - 0.008, x + 0.008, y, top, 0.067, 0.088)
        for h in (y + 0.04, y + 0.63, top - 0.05):
            frame.box(models["iron"], a, b, h, h + 0.022, 0.067, 0.091)
        frame.box(models["market_sheet"], a - 0.17, b + 0.14, top, top + 0.072, -0.025, 0.27, faces="FLRTB")

    frame.box(models["sheet_roof"], 0.0, length, eave - 0.12, eave - 0.035, 0.0, 0.30, faces="FLRTB")
    tarp(frame, models["blue"], models["blue_shadow"], length * 0.12, length * 0.50,
         eave - 0.55, eave - 0.06, stand_off=0.246)
    return roof_volume(collection, "V1_BazarWorksite_ClosedRoof", surfaces, .09, models["sheet_roof"].mat)


def build(collection, scene):
    palette = {
        "rose": ((0.81, 0.680, 0.654), 0.91, PLA), "grey": ((0.64, 0.61, 0.55), 0.94, WEA),
        "trim": ((0.56, 0.525, 0.48), 0.91, PLA), "roof": ((0.40, 0.38, 0.34), 0.94, PLA),
        "shade": ((0.20, 0.184, 0.162), 0.87, WEA), "glass": ((0.126, 0.156, 0.155), 0.49, {}),
        "iron": ((0.157, 0.155, 0.132), 0.77, {}), "blue": ((0.082, 0.21, 0.39), 0.84, WEA),
        "blue_shadow": ((0.064, 0.156, 0.29), 0.85, {}),
        "market_render": ((0.60, 0.54, 0.49), 0.91, PLA), "market_belt": ((0.51, 0.498, 0.473), 0.92, PLA),
        "market_glass": ((0.175, 0.241, 0.285), 0.36, {}), "market_sheet": ((0.27, 0.241, 0.205), 0.81, WEA),
        "market_aluminum": ((0.59, 0.57, 0.49), 0.75, WEA), "market_pot": ((0.50, 0.296, 0.166), 0.90, PLA),
        "market_leaf": ((0.23, 0.32, 0.145), 0.85, {}), "market_laundry": ((0.48, 0.31, 0.335), 0.92, {}),
        "market_cream": ((0.69, 0.636, 0.48), 0.92, WEA),
        "sheet_roof": ((0.48, 0.449, 0.394), 0.89, WEA),
    }
    models = {key: Bucket(f"JunctionContext_{key}", M(f"junction_context_{key}", color, roughness, **maps))
              for key, (color, roughness, maps) in palette.items()}
    result = []
    for building in scene["buildings"]:
        if building["way"] == MARKET_ROW:
            compose_elevation(building, models)
        elif building["way"] == MARKET_NEIGHBOR:
            market_neighbor_frontage(building, models)
        elif building["way"] == BAZAR_WORKSITE_ROOF:
            result.append(build_worksite_roof(collection, building, models))
    for bucket in models.values():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "architecture"
        result.append(obj)
    result.extend(build_waroda_shops(collection, scene))
    return result


def build_waroda_shops(collection, _scene):
    """Build the connected Waroda shopfronts from the back of the hut."""
    building = {"fp": white_rose_footprint(), "h": 3.06}
    palette = {
        "limewash": ((0.84, 0.83, 0.77), .93, WEA), "concrete": ((0.58, 0.59, 0.54), .91, PLA),
        "weather": ((0.49, 0.52, 0.46), .96, WEA), "old_glass": ((0.29, 0.39, 0.39), .53, {}),
        "water_streak": ((0.57, 0.57, 0.53), .95, {"alpha": .38}),
        "pale_timber": ((0.82, 0.80, 0.75), .82, WEA), "roof_wood": ((0.25, 0.28, 0.25), .91, WEA),
        "roof_tile": ((0.52, 0.50, 0.43), .90, WEA), "blue_tarp": ((0.14, 0.30, 0.63), .81, WEA),
        "tarp_folds": ((0.43, 0.49, 0.54), .86, PLA), "store_white": ((0.91, 0.88, 0.87), .89, PLA),
        "step": ((0.51, 0.45, 0.39), .91, WEA), "plinth": ((0.32, 0.21, 0.18), .86, PLA),
        "canopy_iron": ((0.24, 0.30, 0.31), .76, {}), "panel_shade": ((0.70, 0.68, 0.66), .87, PLA),
        "board_blue": ((0.28, 0.54, 0.69), .89, WEA), "ink_white": ((0.96, 0.92, 0.80), .80, {}),
        "shutter": ((0.66, 0.69, 0.70), .69, {"metal": .24}), "slat_edge": ((0.43, 0.47, 0.48), .78, {}),
        "sheet": ((0.49, 0.54, 0.50), .87, WEA), "rust_sheet": ((0.38, 0.29, 0.21), .92, WEA),
        "tin_zinc": ((0.58, 0.59, 0.56), .72, {"metal": .30, **WEA}),
        "tin_aged": ((0.42, 0.43, 0.38), .84, {"metal": .20, **WEA}),
        "tin_dull": ((0.49, 0.53, 0.50), .78, {"metal": .28, **WEA}),
        "old_stucco": ((0.76, 0.72, 0.59), .89, WEA), "stall_curtain": ((0.13, 0.18, 0.17), .96, WEA),
        "crate": ((0.40, 0.25, 0.15), .85, {}), "board_cream": ((0.93, 0.79, 0.55), .86, WEA),
        "ink_red": ((0.66, 0.20, 0.145), .76, {}),
        "produce_red": ((0.67, 0.31, 0.21), .83, {}), "produce_gold": ((0.77, 0.62, 0.29), .84, {}),
        "produce_green": ((0.41, 0.50, 0.20), .89, {}), "market_aluminum": ((0.74, 0.73, 0.68), .84, {}),
        "market_sheet": ((0.43, 0.44, 0.42), .81, {}),
    }
    models = {key: Bucket(f"WarodaShops_{key}", M(f"waroda_reference_shops_{key}", color, roughness, **maps))
              for key, (color, roughness, maps) in palette.items()}
    solid = Bucket("WarodaShops_Collision", models["store_white"].mat)
    result = perfect_juice_stall(collection, JUICE_FRONT, models, solid)
    result.append(white_rose_frontage(collection, building, models, solid))
    for bucket in (*models.values(), solid):
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj["bandra_section"] = "collision" if bucket is solid else "architecture"
        if bucket is solid:
            obj["bandra_collision"] = True
        result.append(obj)
    return result
