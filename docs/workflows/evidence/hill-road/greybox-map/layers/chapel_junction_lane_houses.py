"""Street-facing Chapel Road houses and thresholds from reference views CJ13–40."""

from dataclasses import dataclass
import json
import math
from pathlib import Path
import random


LANE = ((155.7812, -476.9534), (165.7533, -465.4299), (176.69, -448.74), (183.08, -426.88))
WIDTH = 3.25
CHANA_SIGN = {"name": "कॉर्नर चना", "and": "एण्ड", "type": "भेल पुरी शॉप", "street": "चॅपल रोड"}
CHANA_OUTLINES = Path(__file__).with_name("chapel_junction_lane_houses.json")


@dataclass(frozen=True)
class Front:
    name: str
    segment: int
    start: float
    width: float
    side: int
    setback: float


# Distances are along the indicated segment in the existing game frame.
# A positive side is left when walking into Chapel from the junction.
PINK_WALL = Front("pink_wall", 1, 1.7, 12.8, 1, 2.15)
PINK_WALL_CORNER = (12.2, 1.78)  # Chapel segment 0 station and setback in metres.
CROSS_PORCH = Front("cross_porch", 1, 7.0, 4.25, -1, 3.09)
# Hinge in local (along, height, depth), leaf width/height, inward swing in degrees.
CROSS_GATE_FIT = ((2.61, 0.175, 1.14), 1.03, 1.00, 90.0)
GOLD_GALLERY = Front("gold_gallery", 1, 11.29, 5.35, -1, 2.28)
ELECTRONICS = Front("electronics", 1, 18.26, 1.63, -1, 2.42)
RED_HOUSE = Front("red_house", 2, 0.6, 7.25, 1, 3.39)
ARCH_HOUSE = Front("arch_house", 2, 0.8, 3.65, -1, 2.10)
YELLOW_HOUSE = Front("yellow_house", 2, 4.48, 4.05, -1, 2.20)
CHANA = Front("chana", 2, 7.85, 5.18, 1, 2.31)
MEDIA = Front("media", 2, 8.55, 3.72, -1, 2.47)
FRONTS = (PINK_WALL, CROSS_PORCH, GOLD_GALLERY, ELECTRONICS, RED_HOUSE,
          YELLOW_HOUSE, CHANA, MEDIA)
CHANA_DOOR_FIT = ((0.255, 0.05, 0.018), 0.91, 2.24, 88.0)
# The neighboring roof and the lane-facing side are visible in the references.
# Its individual cadastral outline is absent. Keep the fitted rear mass
# behind the yellow house in its existing frontage position.
YELLOW_HOUSE_PLOT = ((180.059, -445.057), (181.195, -441.170),
                    (187.20, -442.83), (185.95, -446.59))
MEDIA_FRONT = ((183.49, -431.94), (185.50, -425.41))

# Only these Chapel rears have a confirmed link between the photographed
# frontage and an individual mapped footprint. Limit each return to that span.
MAPPED_REARS = {
    RED_HOUSE.name: (636625097, (1.94, 7.18)),
    CHANA.name: (913464144, (2.84, 5.10)),
}

PALETTE = {
    "pink": ((0.99, 0.97, 0.94), "waroda_bazar_pink_cement", 2.1),
    "pink_band": ((0.98, 0.87, 0.83), "waroda_bazar_salmon_trim", 1.6),
    "damp": ((0.85, 0.84, 0.81), "waroda_island_enclosure_cement", 1.7),
    "cream": ((1.0, 0.98, 0.91), "waroda_shop_limewash", 2.4),
    "cement": ((0.98, 0.93, 0.87), "waroda_shop_worn_cement", 1.8),
    "gold": ((1.0, 1.0, 0.98), "waroda_island_worn_ochre", 1.7),
    "red": ((1.0, 0.78, 0.65), "waroda_bazar_salmon_trim", 1.6),
    "green": ((0.88, 0.97, 0.91), "waroda_island_green_wood", 1.6),
    "wood": ((0.16, 0.103, 0.065), None, 2.0),
    "ivory_joinery": ((0.88, 0.83, 0.68), None, 1.65),
    "ochre_joinery": ((0.76, 0.59, 0.33), None, 1.65),
    "brown_joinery": ((0.47, 0.33, 0.22), None, 1.6),
    "joinery_recess": ((0.23, 0.16, 0.10), None, 1.6),
    "compound_white": ((0.88, 0.87, 0.82), None, 2.0),
    "iron": ((0.082, 0.065, 0.049), None, 2.0),
    "rust": ((0.26, 0.128, 0.071), None, 2.0),
    "shadow": ((0.031, 0.027, 0.021), None, 2.0),
    "glass": ((0.061, 0.10, 0.095), None, 2.0),
    "blue_glass": ((0.075, 0.115, 0.20), None, 2.0),
    "white": ((0.78, 0.75, 0.64), None, 2.0),
    "snack_wrapper": ((0.37, 0.28, 0.50), None, 1.0),
    "snack_cloth": ((0.61, 0.41, 0.34), "waroda_shop_canvas", 1.1),
    "fascia": ((0.044, 0.227, 0.235), None, 2.0),
    "ink": ((0.91, 0.68, 0.31), None, 2.0),
    "roof": ((0.39, 0.26, 0.19), None, 2.0),
    "sheet": ((0.37, 0.36, 0.31), None, 2.0),
    "leaves": ((0.18, 0.24, 0.055), None, 2.0),
    "leaf_tips": ((0.38, 0.43, 0.17), None, 2.0),
    "vine": ((0.19, 0.30, 0.115), None, 2.0),
}


def lane_frame(segment, station, side, setback):
    a, b = LANE[segment:segment + 2]
    distance = math.dist(a, b)
    tangent = ((b[0] - a[0]) / distance, (b[1] - a[1]) / distance)
    outward = (side * tangent[1], -side * tangent[0])
    origin = (a[0] + station * tangent[0] - setback * outward[0],
              a[1] + station * tangent[1] - setback * outward[1])
    return origin, tangent, outward


def front_frame(front):
    if front in (YELLOW_HOUSE, MEDIA):
        left, right = YELLOW_HOUSE_PLOT[:2] if front == YELLOW_HOUSE else MEDIA_FRONT
        length = math.dist(left, right)
        tangent = tuple((b - a) / length for a, b in zip(left, right, strict=True))
        outward = (-tangent[1], tangent[0])
        origin = left if front == YELLOW_HOUSE else tuple(
            left[i] + tangent[i] * 1.45 - outward[i] * .16 for i in (0, 1))
        return origin, tangent, outward
    return lane_frame(front.segment, front.start, front.side, front.setback)



def stock_face_mask(points, material):
    """Retire the old juice sign and its lights on the red-trim house."""
    import numpy as np

    limits = {
        "mat_V1_mat_shop3d_sign_32": ((2.28, 8.79), (2.55, 3.15), (-0.17, 0.13)),
        "mat_L2_shop_fascia": ((3.69, 8.97), (2.51, 3.25), (-0.31, -0.06)),
    }.get(material)
    sign_frame = "mat_V1_mat_shop3d_alum"
    sign_light = "mat_V1_mat_shop3d_lamp"
    if limits is None and material not in (sign_frame, sign_light):
        return np.zeros(len(points), dtype=bool)
    origin, tangent, outward = front_frame(RED_HOUSE)
    offset = points[:, :, [0, 2]] - origin
    local = np.stack((offset @ tangent, points[:, :, 1], offset @ outward), axis=-1)
    if limits is not None:
        bounds = np.asarray(limits)
        return ((local >= bounds[:, 0]) & (local <= bounds[:, 1])).all(axis=(1, 2))

    span, height, depth = local.mean(axis=1).T
    bulb_station = ((3.76 < span) & (span < 4.07)) | ((7.04 < span) & (span < 7.35))
    bulbs = bulb_station & (2.867 < height) & (height < 3.052) & (0.415 < depth) & (depth < 0.74)
    if material == sign_light:
        return bulbs
    frame = (2.23 < span) & (span < 8.83) & (2.51 < height) & (height < 3.19)
    return bulbs | (frame & (-0.28 < depth) & (depth < 0.17))


def member(frame, bucket, a, b, depth, thickness):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    radius = thickness * 0.5 / length
    tx, ty = -dy * radius, dx * radius
    frame.prism(bucket, [(a[0] - tx, a[1] - ty), (b[0] - tx, b[1] - ty),
                         (b[0] + tx, b[1] + ty), (a[0] + tx, a[1] + ty)],
                depth, depth + thickness)


def paint_sign(frame, mesh, text, center, bottom, depth, width, height):
    import bpy
    curve = bpy.data.curves.new("Chapel sign lettering", "FONT")
    curve.body = text
    font = bpy.data.fonts.get("Chapel sign font")
    if font is None:
        font = bpy.data.fonts.load("C:/Windows/Fonts/calibrib.ttf")
        font.name = "Chapel sign font"
    curve.font = font
    temporary = bpy.data.objects.new("Chapel lettering template", curve)
    bpy.context.scene.collection.objects.link(temporary)
    bpy.context.view_layer.update()
    surface = bpy.data.meshes.new_from_object(temporary.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    xs = [v.co.x for v in surface.vertices]
    ys = [v.co.y for v in surface.vertices]
    factor = min(width / (max(xs) - min(xs)), height / (max(ys) - min(ys)))
    midpoint = (max(xs) + min(xs)) * 0.5
    lowest = min(ys)
    facing = frame.t[0] * frame.n[1] - frame.t[1] * frame.n[0]
    for polygon in surface.polygons:
        coordinates = [surface.vertices[index].co for index in polygon.vertices]
        mesh.face([frame.p(center + (p.x - midpoint) * factor * facing, bottom + (p.y - lowest) * factor, depth)
                   for p in coordinates], frame.nb)
    bpy.data.meshes.remove(surface)
    bpy.data.objects.remove(temporary, do_unlink=True)
    bpy.data.curves.remove(curve)


class Frontage:
    def __init__(self, front):
        from L2_facades import Bucket, Frame, M

        self.frame = Frame(*front_frame(front))
        self.front = front
        self.width = front.width
        self.mesh = {}
        for key, (color, tex, scale) in PALETTE.items():
            finishes = {} if tex is None else dict(tex=tex + ".png", normal=tex + "_junction_normal.png",
                                                   roughness_texture=tex + "_junction_roughness.png", normal_strength=0.63)
            if key in ("ivory_joinery", "ochre_joinery"):
                finishes = dict(tex="weathered_paint.jpg", normal="weathered_paint_normal.png", normal_strength=0.27)
            if key == "brown_joinery":
                finishes = dict(tex="timber.jpg")
            roughness = 0.38 if key in ("glass", "blue_glass") else 0.86
            material = M("chapel_junction_lane_" + key, color, roughness, **finishes)
            self.mesh[key] = Bucket(f"ChapelLane_{front.name}_{key}", material, scale)
        self.collision = Bucket(f"ChapelLane_{front.name}_collision", self.mesh["cement"].mat, 2.0)

    def box(self, key, a, b, y, top, back, front):
        self.frame.box(self.mesh[key], a, b, y, top, back, front, "FKLRTB")

    def line(self, key, a, b, y, top, depth, width=0.022):
        member(self.frame, self.mesh[key], (a, y), (b, top), depth, width)

    def panel(self, key, a, b, y, top, depth):
        self.frame.quad(self.mesh[key], a, b, y, top, depth)

    def wall(self, key, height, openings=(), back=1.42, walk_opening=None):
        from chapel_frontages import wall_with_openings

        wall_with_openings(self.frame, self.mesh[key], self.width, height, openings)
        self.frame.box(self.mesh[key], 0.0, self.width, 0.0, height, -back, 0.0, "KLRT")
        spans = ((0.0, self.width),) if walk_opening is None else ((0.0, walk_opening[0]),
                                                                      (walk_opening[1], self.width))
        thickness = 0.074
        for a, b in spans:
            self.frame.box(self.collision, a, b, 0.014, height - thickness, -thickness, 0.0, "FKLRTB")
        if walk_opening is not None:
            # The Chana shop's gate and neighboring stair retain their playable openings.
            self.frame.box(self.collision, *walk_opening, 3.06, height - thickness, -thickness, 0.0, "FKLRTB")
        self.frame.box(self.collision, 0.0, self.width, 0.014, height - thickness, -back, -back + thickness, "FKLRTB")
        for a, b in ((0.0, thickness), (self.width - thickness, self.width)):
            self.frame.box(self.collision, a, b, 0.014, height - thickness, -back + thickness, -thickness, "FKLRTB")
        self.frame.box(self.collision, 0.0, self.width, height - thickness, height, -back, 0.0, "FKLRTB")

    def surround(self, key, a, b, bottom, top, depth, width=0.065):
        for first, last in ((a - width, a), (b, b + width)):
            self.box(key, first, last, bottom - width, top + width, depth - 0.07, depth)
        for low, high in ((bottom - width, bottom), (top, top + width)):
            self.box(key, a, b, low, high, depth - 0.07, depth)

    def casement(self, a, b, bottom, top, trim="wood", depth=0.024, cage=0):
        self.panel("glass", a, b, bottom, top, -0.12)
        self.surround(trim, a, b, bottom, top, depth)
        middle = (a + b) * 0.5
        self.box(trim, middle - 0.028, middle + 0.028, bottom, top, -0.11, depth)
        self.box(trim, a, b, top - 0.28, top - 0.225, -0.11, depth)
        if cage:
            self.railing(a - 0.04, b + 0.04, bottom, top, cage, "iron", 0.12)
            for x in (a - 0.04, b + 0.04):
                for y in (bottom, top):
                    self.box("iron", x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0.0, cage)

    def timber_leaf(self, frame, a, b, bottom, top, trim, glazing=0.0, hardware=False):
        """Build stiles, rails and recessed wood infill in the leaf's own frame."""
        def box(key, left, right, low, high, depth):
            frame.box(self.mesh[key], left, right, low, high, -0.060, depth, "FKLRTB")

        stile = min(0.052, (b - a) * 0.20)
        rail = min(0.061, (top - bottom) * 0.14)
        lower_top = top - (top - bottom) * glazing
        box(trim, a, a + stile, bottom, top, -0.012)
        box(trim, b - stile, b, bottom, top, -0.012)
        left, right = a + stile, b - stile
        box(trim, left, right, bottom, bottom + rail, -0.012)
        box(trim, left, right, top - rail, top, -0.012)
        if glazing > 0:
            box(trim, left, right, lower_top - rail * 0.5, lower_top + rail * 0.5, -0.012)
            frame.quad(self.mesh["blue_glass"], left, right, lower_top + rail * 0.5, top - rail, -0.042)
            panel_top = lower_top - rail * 0.5
        else:
            panel_top = top - rail
        panel_bottom = bottom + rail
        box("joinery_recess", left, right, panel_bottom, panel_top, -0.046)
        intervals = ((panel_bottom, panel_top),)
        if panel_top - panel_bottom > 0.72:
            middle = panel_bottom + (panel_top - panel_bottom) * 0.48
            box(trim, left, right, middle - rail * 0.5, middle + rail * 0.5, -0.012)
            intervals = ((panel_bottom, middle - rail * 0.5), (middle + rail * 0.5, panel_top))
        edge = min(0.014, (right - left) * 0.12)
        for low, high in intervals:
            box(trim, left + edge, right - edge, low + edge, high - edge, -0.034)
            box(trim, left + edge * 1.7, right - edge * 1.7,
                low + edge * 1.7, high - edge * 1.7, -0.028)
        if hardware:
            handle_y = bottom + (top - bottom) * 0.44
            box("iron", b - 0.072, b - 0.038, handle_y - 0.063, handle_y + 0.058, 0.002)
            box("rust", b - 0.108, b - 0.043, handle_y - 0.009, handle_y + 0.012, 0.020)

    def joinery(self, a, b, bottom, top, trim, *, leaves=2, glazing=0.0, transom=0.0, hardware=False):
        """Keep glazing within individual upper lights and leave the wood relief visible."""
        self.panel("shadow", a, b, bottom, top, -0.107)
        self.surround(trim, a, b, bottom, top, 0.034, 0.050)
        leaf_top = top - transom
        span = (b - a) / leaves
        for index in range(leaves):
            left = a + index * span + 0.004
            right = left + span - 0.008
            self.timber_leaf(self.frame, left, right, bottom + 0.006, leaf_top - 0.008,
                             trim, glazing, hardware and index == 0)
            if transom > 0:
                self.panel("glass", left + 0.026, right - 0.023, leaf_top + 0.042, top - 0.023, -0.040)
                self.box(trim, left - 0.004, left + 0.024, leaf_top, top, -0.081, 0.015)
        if transom > 0:
            self.box(trim, a, b, leaf_top - 0.012, leaf_top + 0.037, -0.082, 0.021)
            self.box(trim, b - 0.024, b, leaf_top, top, -0.081, 0.015)
            self.box(trim, a, b, top - 0.025, top, -0.081, 0.015)

    def open_shutter(self, hinge, bottom, top, width, direction, trim, glazing=0.30):
        from L2_facades import Frame

        angle = math.radians(111)
        tangent, normal = self.frame.t, self.frame.n
        leaf_tangent = tuple(direction * math.cos(angle) * t + math.sin(angle) * n for t, n in zip(tangent, normal))
        leaf_normal = tuple(-direction * math.sin(angle) * t + math.cos(angle) * n for t, n in zip(tangent, normal))
        x, minus_z, _ = self.frame.p(hinge, bottom, 0.045)
        leaf = Frame((x, -minus_z), leaf_tangent, leaf_normal)
        self.timber_leaf(leaf, 0.0, width, bottom, top, trim, glazing)

    def lattice(self, a, b, bottom, top, depth, trim, pitch=0.065, *, frame=None):
        from L2_facades import clip_rect

        frame = self.frame if frame is None else frame
        span, height = b - a, top - bottom
        for direction in (-1, 1):
            for i in range(math.ceil((height + 2 * span) / pitch)):
                y = bottom - span + i * pitch
                poly = [(a, y), (b, y + direction * span),
                        (b, y + direction * span + 0.011), (a, y + 0.011)]
                strip = list(dict.fromkeys(clip_rect(poly, a, b, bottom, top)))
                if len(strip) >= 3:
                    self.mesh[trim].face([frame.p(x, h, depth) for x, h in strip], frame.nb)

    def screened_casement(self, a, b, bottom, top, *, shutters=True):
        """Ivory outer casing, top lights, and the exposed fixed metal grille."""
        trim = "ivory_joinery"
        rail = top - 0.40
        self.panel("shadow", a, b, bottom, top, -0.106)
        self.surround(trim, a, b, bottom, top, 0.035, 0.051)
        self.panel("glass", a + 0.027, b - 0.026, rail + 0.039, top - 0.023, -0.070)
        self.box(trim, a, b, rail - 0.015, rail + 0.037, -0.076, 0.024)
        middle = (a + b) * 0.5
        self.box(trim, middle - 0.018, middle + 0.018, rail + 0.030, top, -0.071, 0.020)
        self.railing(a + 0.038, b - 0.038, bottom + 0.056, rail - 0.040, -0.034, trim, 0.167)
        bars = max(2, round((rail - bottom) / 0.171))
        for i in range(1, bars):
            y = bottom + (rail - bottom) * i / bars
            self.box(trim, a + 0.031, b - 0.031, y, y + 0.019, -0.045, -0.020)
        if shutters:
            width = min((b - a) * 0.41, 0.37)
            self.open_shutter(a + 0.015, bottom + 0.052, rail - 0.026, width, 1, trim)
            self.open_shutter(b - 0.015, bottom + 0.052, rail - 0.026, width, -1, trim)

    def railing(self, a, b, bottom, top, depth, trim, spacing, curls=False):
        for y in (bottom, top):
            self.box(trim, a - 0.018, b + 0.018, y - 0.022, y + 0.022, depth - 0.02, depth + 0.02)
        count = max(1, round((b - a) / spacing))
        for i in range(count + 1):
            x = a + (b - a) * i / count
            self.box(trim, x - 0.012, x + 0.012, bottom, top, depth - 0.012, depth + 0.012)
            if curls and i < count:
                for y, flip in ((bottom + 0.145, 1), (top - 0.14, -1)):
                    points = [(x + 0.060 + 0.049 * math.cos(t * math.pi / 5),
                               y + flip * (0.061 - 0.004 * t) * math.sin(t * math.pi / 5)) for t in range(12)]
                    for m, n in zip(points, points[1:]):
                        self.line(trim, m[0], n[0], m[1], n[1], depth, 0.013)

    def rail_returns(self, a, b, bottom, top, depth, trim, spacing):
        count = max(1, math.ceil(depth / spacing))
        for x in (a, b):
            for y in (bottom, top):
                self.box(trim, x - .020, x + .020, y - .022, y + .022, 0.0, depth)
            for index in range(count):
                distance = index * depth / count
                self.box(trim, x - .013, x + .013, bottom, top, distance - .012, distance + .012)

    def screen(self, a, b, bottom, top, d, trim):
        self.panel("shadow", a, b, bottom, top, d - 0.022)
        self.surround(trim, a, b, bottom, top, d, 0.043)
        for band in range(2):
            low = bottom + band * (top - bottom) / 2
            high = bottom + (band + 1) * (top - bottom) / 2
            self.railing(a + 0.012, b - 0.012, low + 0.03, high - 0.028, d, trim, 0.085)
            self.box(trim, a, b, (low + high) * 0.5 - 0.013, (low + high) * 0.5 + 0.013, d, d + 0.021)
        self.box(trim, (a + b) * 0.5 - 0.025, (a + b) * 0.5 + 0.025, bottom, top, d, d + 0.022)

    def canopy(self, a, b, y, projection, pitch, key="sheet", depth=0.0):
        p = self.frame.p
        step = (b - a) / max(3, round((b - a) / 0.127))
        for i in range(round((b - a) / step)):
            x = a + i * step
            ridge = x + step * 0.37
            for start, end, left_rise, right_rise in ((x, ridge, 0.0, 0.028),
                                                      (ridge, x + step, 0.028, 0.0)):
                self.mesh[key].face([p(start, y + left_rise, depth), p(end, y + right_rise, depth),
                                     p(end, y - pitch + right_rise, depth + projection),
                                     p(start, y - pitch + left_rise, depth + projection)], (0, 0, 1))
                self.mesh[key].face([p(start, y + left_rise - 0.018, depth), p(end, y + right_rise - 0.018, depth),
                                     p(end, y - pitch + right_rise - 0.018, depth + projection),
                                     p(start, y - pitch + left_rise - 0.018, depth + projection)], (0, 0, -1))
        self.box("wood", a, b, y - pitch - 0.075, y - pitch - 0.024,
                 depth + projection - 0.025, depth + projection + 0.006)

    def plant(self, a, height, d, seed, scale=1.0):
        rng = random.Random(seed)
        p = self.frame.p
        half = 0.135 * scale
        self.box("red", a - half, a + half, height, height + 0.29 * scale,
                 d - half, d + half)
        self.box("red", a - half - 0.02, a + half + 0.02, height + 0.25 * scale,
                 height + 0.30 * scale, d - half - 0.02, d + half + 0.02)
        for i in range(11):
            angle = i * 2.39996
            run = (0.15 + 0.18 * rng.random()) * scale
            rise = (0.25 + 0.25 * rng.random()) * scale
            x, z = math.cos(angle) * run, math.sin(angle) * run
            blade = 0.11 * scale
            points = [p(a, height + 0.28 * scale, d),
                      p(a + x * 0.6 - blade, height + rise, d + z * 0.63),
                      p(a + x, height + rise * 0.86, d + z),
                      p(a + x * 0.6 + blade, height + rise, d + z * 0.63)]
            self.mesh["leaf_tips" if i % 3 == 0 else "leaves"].face(points, (0, 0, 1))

    def finish(self, collection):
        result = []
        for bucket in (*self.mesh.values(), self.collision):
            obj = bucket.build(collection)
            if obj is None:
                continue
            obj["vaidya_section"] = "collision" if bucket is self.collision else "architecture"
            if bucket is self.collision:
                obj["vaidya_collision"] = True
            result.append(obj)
        return result


def pink_wall_junction_end(f):
    """Close the projecting doorway-free end beyond Tony's recessed stall."""
    from L2_facades import Frame
    from chapel_frontages import wall_with_openings

    def edge(start, end):
        length = math.dist(start, end)
        tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
        return Frame(start, tangent, (tangent[1], -tangent[0])), length

    station, setback = PINK_WALL_CORNER
    lead, _, normal = lane_frame(0, station, PINK_WALL.side, setback)
    join = f.frame.o
    rear = tuple(value - 2.05 * n for value, n in zip(lead, normal, strict=True))
    back_join = tuple(value - 2.05 * n for value, n in zip(join, f.frame.n, strict=True))
    street, frontage = edge(lead, join)
    side, depth = edge(rear, lead)
    back, length = edge(back_join, rear)
    plaster = f.mesh["pink"]
    crest = 5.43
    street.quad(plaster, 0.0, frontage, 0.0, crest, 0.0)
    back.quad(plaster, 0.0, length, 0.0, crest, 0.0)
    vent = (0.38, 1.53, 0.48, 1.34)
    sash = (0.49, 1.59, 4.50, 5.02)
    wall_with_openings(side, plaster, depth, crest, (vent, sash))
    for frame, span in ((street, frontage), (side, depth), (back, length)):
        frame.quad(f.collision, 0.0, span, 0.0, 3.05, 0.0)
        frame.quad(f.mesh["damp"], 0.0, span, 0.015, 0.39, 0.013)

    street.box(f.mesh["pink_band"], 0.0, frontage, 3.04, 3.31, 0.0, 0.065, "FKLRTB")
    street.box(f.mesh["cement"], 0.0, 0.21, 0.0, 3.31, 0.0, 0.063, "FKLRTB")
    street.box(f.collision, 0.0, 0.21, 0.0, 3.05, 0.0, 0.063)
    for (a, b, bottom, top), fill, trim in ((vent, "shadow", "cement"), (sash, "glass", "white")):
        side.quad(f.mesh[fill], a, b, bottom, top, -0.115)
        side.box(f.mesh[trim], a - 0.036, a + 0.024, bottom, top, -0.115, 0.024)
        side.box(f.mesh[trim], b - 0.024, b + 0.036, bottom, top, -0.115, 0.024)
        side.box(f.mesh[trim], a - 0.036, b + 0.036, bottom - 0.037, bottom + 0.026, -0.115, 0.028)
        side.box(f.mesh[trim], a - 0.036, b + 0.036, top - 0.025, top + 0.033, -0.115, 0.028)
    f.lattice(*vent, 0.027, "rust", pitch=0.084, frame=side)
    side.box(f.mesh["white"], 1.018, 1.057, sash[2], sash[3], -0.110, 0.022)
    for run, drop, cross_height, gauge in ((0.24, 1.75, 1.82, 0.058), (0.31, 1.63, 1.57, 0.034)):
        pipe = f.mesh["cement"]
        for a, b in (((run, 2.62), (run, cross_height + 0.13)),
                     ((run, cross_height + 0.13), (run + 0.13, cross_height)),
                     ((run + 0.13, cross_height), (drop - 0.11, cross_height)),
                     ((drop - 0.11, cross_height), (drop, cross_height - 0.11)),
                     ((drop, cross_height - 0.11), (drop, 0.12))):
            member(side, pipe, a, b, 0.039, gauge)

    outer = (street.p(-0.08, 5.34, 0.43), f.frame.p(0.02, 5.34, 0.43))
    inner = (street.p(0.0, 5.65, -0.05), f.frame.p(0.02, 5.65, -0.05))
    f.mesh["roof"].face([outer[0], outer[1], inner[1], inner[0]], (0, 0, 1))
    f.mesh["pink"].face([inner[0], inner[1], back.p(0.0, crest, 0.0), back.p(length, crest, 0.0)],
                          (0, 0, 1))
    for i in range(1, math.ceil(frontage / 0.46)):
        a = i * 0.46
        street.box(f.mesh["wood"], a, a + 0.053, 5.34, 5.48, -0.10, 0.37)


def pink_wall(f):
    openings = ((0.73, 1.77, 0.075, 2.23), (5.38, 6.49, 0.89, 2.25),
                (9.80, 10.73, 0.075, 2.18), (1.45, 2.99, 4.57, 5.19), (7.86, 9.26, 4.55, 5.13))
    f.wall("pink", 5.43, openings, back=2.05)
    for a, b in ((0.0, 0.71), (1.78, 5.35), (6.52, 9.79), (10.75, f.width)):
        f.box("damp", a, b, 0.025, 0.68, -0.015, 0.018)
    for a in (0.22, 3.64, 7.16, 11.68):
        f.box("pink_band", a, a + 0.19, 0.035, 3.12, -0.034, 0.043)
    f.box("pink_band", 0.0, f.width, 3.04, 3.31, -0.035, 0.085)
    f.joinery(0.73, 1.77, 0.075, 2.23, "brown_joinery", hardware=True)
    f.lattice(0.80, 1.70, 0.83, 2.15, 0.036, "rust", 0.089)
    f.screen(5.38, 6.49, 0.89, 2.25, 0.04, "iron")
    f.joinery(9.80, 10.73, 0.075, 2.18, "ochre_joinery", hardware=True)
    f.box("rust", 9.81, 10.72, 0.078, 0.73, 0.032, 0.044)
    f.box("iron", 10.249, 10.275, 0.08, 0.726, 0.043, 0.047)
    for a, b, y, top in openings[3:]:
        f.casement(a, b, y, top)
    f.canopy(0.0, f.width, 5.65, 0.48, 0.31, "roof", -0.05)
    for i in range(25):
        a = 0.2 + 0.49 * i
        f.box("wood", a, a + 0.053, 5.34, 5.48, -0.10, 0.38)
    for i, sag in enumerate((0.022, 0.051, 0.089)):
        for j in range(9):
            a, b = f.width * j / 9, f.width * (j + 1) / 9
            f.line("iron", a, b, 3.41 - i * 0.108 - sag * math.sin(math.pi * j / 9),
                   3.41 - i * 0.108 - sag * math.sin(math.pi * (j + 1) / 9), 0.066, 0.012)
    pink_wall_junction_end(f)


def cross_porch(f):
    openings = ((0.35, 1.24, 0.44, 2.58), (1.58, 2.63, 0.25, 2.62), (2.97, 3.84, 0.44, 2.60),
                (0.75, 1.72, 3.38, 4.98), (2.17, 3.44, 3.38, 4.98))
    f.wall("cream", 5.66, openings)
    f.screened_casement(*openings[0], shutters=False)
    f.joinery(*openings[1], "ivory_joinery", leaves=2, transom=0.32, hardware=True)
    f.joinery(*openings[2], "ivory_joinery", leaves=2, glazing=0.42, transom=0.31)
    for a, b, bottom, top in openings[3:]:
        f.joinery(a, b, bottom, top, "ivory_joinery", glazing=0.43, transom=0.28)
    f.box("cement", 0.0, f.width, 2.81, 3.16, -0.04, 0.58)
    f.railing(0.09, f.width - 0.09, 3.18, 4.04, 0.51, "cream", 0.22)
    f.rail_returns(0.09, f.width - 0.09, 3.18, 4.04, 0.51, "cream", 0.15)
    for i in range(17):
        a = 0.10 + i * 0.238
        f.line("cream", a, a + 0.30, 3.2, 4.03, 0.515, 0.016)
        f.line("cream", a, a + 0.30, 4.03, 3.2, 0.517, 0.016)
    cross_porch_compound(f)
    f.box("white", 3.00, 3.13, 0.30, 2.50, 0.30, 0.395)
    f.box("white", 2.58, 3.54, 1.69, 1.83, 0.29, 0.411)
    f.box("white", 2.85, 3.27, 2.36, 2.53, 0.31, 0.413)
    paint_sign(f.frame, f.mesh["iron"], "JNRJ", 3.06, 2.392, 0.417, 0.34, 0.094)
    for i in range(12):
        a = 2.62 + 0.075 * i
        y = 1.74 - 0.17 * math.sin(math.pi * i / 11)
        f.box("ink" if i % 2 == 0 else "red", a, a + 0.038, y, y + 0.036, 0.403, 0.426)
    for i, a in enumerate((0.39, 0.91, 3.71, 3.98)):
        f.plant(a, 0.22, 0.35, 40 + i, 0.76)
    f.canopy(0.0, f.width, 5.57, 0.52, 0.21, "roof")


def cross_porch_compound(f):
    # CJ14's white compound grille has a full-height gate just left of the cross.
    # Keep its leaf in the interactive door layer and give the inward sweep a level floor.
    rail_depth = CROSS_GATE_FIT[0][2]
    floor_height = 0.156
    grille = "compound_white"
    f.box("cement", 0.0, f.width, 0.014, floor_height, 0.083, 1.176)
    f.frame.box(f.collision, 0.0, f.width, 0.014, floor_height, 0.083, 1.176, "FT")
    f.box("cement", 0.0, f.width, 0.014, 0.22, -0.01, 0.079)
    f.frame.box(f.collision, 0.0, f.width, 0.014, 0.22, -0.01, 0.079, "FT")

    for left, right in ((0.043, 1.487), (2.718, f.width - 0.043)):
        f.box("cement", left - 0.02, right + 0.02, floor_height, 0.213, 0.96, 1.181)
        f.railing(left, right, 0.23, 1.17, rail_depth, grille, 0.118)
        f.box(grille, left, right, 0.742, 0.754, rail_depth - 0.013, rail_depth + 0.014)
        count = round((right - left) / 0.236)
        for i in range(count):
            a = left + (right - left) * i / count
            b = left + (right - left) * (i + 1) / count
            center = (a + b) * 0.5
            f.line(grille, a, center, 0.245, 0.384, rail_depth + 0.006, 0.011)
            f.line(grille, center, b, 0.384, 0.245, rail_depth + 0.006, 0.011)
        f.frame.box(f.collision, left - 0.020, right + 0.020, floor_height, 1.192,
                    rail_depth - 0.033, rail_depth + 0.031, "FLRTKB")

    for left, right in ((0.010, 0.067), (1.486, 1.541), (2.653, 2.711), (f.width - 0.067, f.width - 0.010)):
        f.box(grille, left, right, floor_height, 1.195, rail_depth - 0.032, rail_depth + 0.032)
        f.box(grille, left - 0.004, right + 0.004, 1.178, 1.204, rail_depth - 0.038, rail_depth + 0.037)
        f.frame.box(f.collision, left, right, floor_height, 1.195,
                    rail_depth - 0.032, rail_depth + 0.032, "FLRTKB")
    f.rail_returns(.043, f.width - .043, .23, 1.17, rail_depth, grille, .118)
    for x in (.043, f.width - .043):
        f.frame.box(f.collision, x - .026, x + .026, floor_height, 1.18, 0.0, rail_depth, "FLRTKB")


def gold_gallery(f):
    openings = ((0.42, 1.82, 0.27, 2.46), (2.05, 3.02, 0.12, 2.47),
                (3.26, 4.86, 0.27, 2.46), (0.52, 2.35, 3.10, 5.18), (2.80, 4.87, 3.10, 5.18))
    f.wall("gold", 5.72, openings, back=1.95)
    for a, b, bottom, top in (openings[0], openings[2]):
        trim = "ochre_joinery"
        f.panel("joinery_recess", a, b, bottom, top, -0.081)
        f.surround(trim, a, b, bottom, top, 0.033, 0.055)
        leaf_left, leaf_right = a + 0.21, b - 0.21
        middle = (a + b) * 0.5
        for x in (leaf_left, middle, leaf_right):
            f.box(trim, x - 0.025, x + 0.025, bottom, top, -0.061, 0.024)
        transom = top - 0.29
        f.box(trim, a, b, transom - 0.029, transom + 0.029, -0.060, 0.024)
        f.box(trim, leaf_left, leaf_right, bottom + 0.90, bottom + 0.97, -0.056, 0.029)
        f.lattice(a + 0.006, b - 0.006, bottom + 0.015, top - 0.015, -0.006, trim, 0.055)
    f.joinery(*openings[1], "brown_joinery", hardware=True)
    for a, b, bottom, top in openings[3:]:
        f.joinery(a, b, bottom, top, "brown_joinery", leaves=3, glazing=0.42, transom=0.24)
    f.box("cream", 0.0, f.width, 2.83, 3.06, -0.035, 0.56)
    f.railing(0.07, f.width - 0.07, 3.06, 4.02, 0.53, "gold", 0.19, curls=True)
    f.rail_returns(0.07, f.width - 0.07, 3.06, 4.02, 0.53, "gold", 0.16)
    for a in (0.13, 2.60, 5.16):
        f.box("cream", a, a + 0.11, 3.03, 5.46, 0.38, 0.53)
    f.canopy(0.0, f.width, 5.70, 0.65, 0.21, "roof")
    f.canopy(0.0, f.width, 2.81, 0.33, 0.095, "sheet")
    for i, a in enumerate((0.52, 1.2, 2.12, 3.2, 4.36, 4.89)):
        f.plant(a, 3.09 if i % 2 else 4.44, 0.36, 90 + i, 0.63)
        if i % 2 == 0:
            for side in (-1, 1):
                f.line("iron", a, a + side * 0.079, 5.47, 4.61, 0.40, 0.009)
    f.plant(5.06, 0.02, 0.22, 101, 1.18)


def madheshwari(f):
    f.wall("pink", 5.38, ((0.12, 1.50, 0.11, 2.25), (0.21, 1.43, 3.04, 4.88)), back=4.25)
    f.panel("shadow", 0.13, 1.49, 0.11, 2.25, -0.10)
    for i in range(23):
        y = 0.14 + 0.087 * i
        f.box("wood" if i % 4 else "iron", 0.14, 1.48, y, y + 0.070, -0.089, -0.062)
    f.joinery(0.21, 1.43, 3.04, 4.88, "ochre_joinery", leaves=2, glazing=0.28, hardware=True)
    f.box("cream", 0.0, f.width, 2.16, 2.51, -0.02, 0.12)
    f.railing(0.07, 1.54, 2.85, 3.81, 0.36, "iron", 0.15, curls=True)
    f.rail_returns(.07, 1.54, 2.85, 3.81, .36, "iron", .15)
    f.box("fascia", .07, 1.56, 2.23, 2.47, .118, .132)
    paint_sign(f.frame, f.mesh["ink"], "Madheshwari", .815, 2.302, .134, 1.40, .126)
    f.canopy(-.035, f.width + .035, 5.56, 4.69, .12, "sheet", -4.28)
    f.box("wood", 0.0, f.width, 5.35, 5.45, -.11, .015)


def red_house(f):
    openings = ((0.81, 1.91, 0.68, 2.56), (2.65, 3.90, 0.14, 2.62),
                (4.64, 5.74, 0.68, 2.56), (0.99, 1.74, 3.58, 5.03),
                (2.89, 4.30, 3.58, 5.03), (4.92, 6.31, 3.58, 5.03))
    f.wall("cream", 5.76, openings, back=2.10)
    for a, b, y, top in openings:
        f.surround("red", a - 0.051, b + 0.051, y - 0.051, top + 0.051, 0.047, 0.12)
    f.screened_casement(*openings[0])
    f.joinery(*openings[1], "ivory_joinery", leaves=1, glazing=0.43, transom=0.36, hardware=True)
    for x in (3.05, 3.48):
        f.box("ivory_joinery", x - 0.017, x + 0.017, 2.26, 2.62, -0.063, 0.018)
    f.lattice(2.71, 3.84, 1.45, 2.24, 0.013, "ivory_joinery", 0.069)
    f.joinery(*openings[2], "ivory_joinery", glazing=0.37, transom=0.34)
    f.joinery(*openings[3], "ivory_joinery", leaves=1, glazing=0.57, transom=0.24)
    f.screened_casement(*openings[4], shutters=False)
    f.open_shutter(2.92, 3.64, 4.58, 0.35, 1, "ivory_joinery", glazing=0.45)
    f.joinery(*openings[5], "ivory_joinery", leaves=4, glazing=0.49, transom=0.27)
    for y in (2.90, 5.48):
        f.box("cream", 0.0, f.width, y, y + 0.16, -0.05, 0.49)
        f.box("red", 0.0, f.width, y + 0.08, y + 0.19, 0.472, 0.52)
    f.box("white", 0.17, 0.60, 1.25, 1.88, -0.035, 0.14)
    f.box("glass", 0.26, 0.53, 1.62, 1.80, 0.141, 0.157)
    for a in (2.15, 4.43):
        f.box("white", a, a + 0.45, 4.42, 4.76, 0.06, 0.25)
        for i in range(5):
            f.box("sheet", a + 0.045, a + 0.29, 4.49 + i * 0.044, 4.501 + i * 0.044, 0.25, 0.265)
    for a, b in ((0.0, 2.53), (3.78, 7.25)):
        f.box("gold", a, b, 0.025, 0.80, 0.94, 1.10)
        f.box("red", a, b, 0.79, 0.91, 0.92, 1.14)
        f.frame.box(f.collision, a, b, 0.02, 0.91, 0.96, 1.08, "FKLRT")
        x = (a + b) * 0.5
        f.frame.prism(f.mesh["red"], [(x - 0.26, 0.43), (x, 0.74), (x + 0.26, 0.43), (x, 0.16)], 1.10, 1.108)
    for i, a in enumerate((0.24, 1.37, 2.37, 3.93, 5.36, 6.99)):
        f.box("red", a - 0.11, a + 0.11, 0.03, 1.0, 0.90, 1.16)
        f.plant(a, 0.99, 1.015, 124 + i, 1.03)
    f.railing(2.54, 3.76, 0.035, 1.10, 1.052, "iron", 0.17, curls=True)
    for a, b, start, end in ((2.54, 3.15, 1.10, 1.41), (3.15, 3.76, 1.41, 1.10)):
        f.line("iron", a, b, start, end, 1.055, 0.032)
    f.frame.quad(f.collision, 2.53, 3.78, 0.03, 1.23, 1.052)
    f.canopy(0.0, f.width, 5.84, 0.55, 0.18, "roof", -0.35)


def yellow_house(f):
    from chapel_frontages import edges, wall_with_openings

    eave = 5.76
    openings = ((0.21, 1.72, 0.085, 2.21), (2.14, 3.79, 0.085, 2.21),
                (0.54, 3.47, 3.37, 5.18))
    wall_with_openings(f.frame, f.mesh["gold"], f.width, eave, openings)
    f.frame.quad(f.collision, 0.0, f.width, .015, eave, 0.0)
    for a, b, low, high in openings[:2]:
        f.panel("joinery_recess", a, b, low, high, -.052)
        center = (a + b) / 2
        for left, right in ((a + .033, center - .012), (center + .012, b - .033)):
            f.box("brown_joinery", left, right, low + .025, high - .026, -.046, -.012)
            f.box("wood", left + .055, right - .055, low + .11, low + .145, -.016, .005)
        for x in (center - .12, center + .11):
            f.box("iron", x - .019, x + .019, .86, .976, -.011, .021)
        f.box("rust", center - .092, center + .076, .912, .935, .014, .032)
    for a, b in ((.02, .205), (1.738, 2.129), (3.801, f.width - .02)):
        f.box("cream", a, b, .085, 2.28, 0.0, .035)
        for row in range(21):
            y = .123 + row * .10
            for column in range(max(1, int((b - a) / .09))):
                x = a + .046 + column * .09
                f.line("gold", x - .029, x + .029, y, y + .056, .038, .018)
    f.box("cement", .04, f.width - .035, .018, .088, .006, .22)
    f.canopy(.045, f.width - .04, 2.60, .60, .26)

    a, b, low, high = openings[2]
    f.joinery(a, b, low, high, "ivory_joinery", leaves=2, glazing=.47, transom=.27)
    for y in (low-.055, low+.23, low+.64, low+1.08, high+.075):
        f.box("iron", a-.065, b+.065, y-.009, y+.009, .405, .427)
    f.railing(a-.065, b+.065, low-.055, high+.075, .419, "iron", .113)
    f.rail_returns(a-.065, b+.065, low-.055, high+.075, .419, "iron", .117)
    for x in (a+.11, (a+b)/2, b-.11):
        f.line("iron", x-.11, x+.05, low-.47, low-.045, .135, .024)
    f.box("sheet", a-.08, b+.08, high+.071, high+.105, -.021, .468)
    f.box("cream", 1.43, 2.06, 5.30, 5.71, -.02, .24)
    motor = [(1.665 + .138 * math.cos(i * math.tau / 18), 5.505 + .138 * math.sin(i * math.tau / 18))
             for i in range(18)]
    f.frame.prism(f.mesh["sheet"], motor, .24, .248)
    for i in range(11):
        y = 5.382 + .023 * i
        half = math.sqrt(.139 ** 2 - (y - 5.505) ** 2)
        f.box("ivory_joinery", 1.665-half, 1.665+half, y, y+.004, .247, .251)

    f.box("gold", 0.0, f.width, eave, eave+.19, -.15, .007)
    f.railing(.09, f.width-.09, eave+.19, eave+.83, .047, "gold", .33)
    f.rail_returns(.09, f.width-.09, eave+.19, eave+.83, .047, "gold", .18)
    for x in (.085, 1.39, 2.72, f.width-.105):
        for d, y in ((.02, 6.77), (-2.79, 7.02)):
            f.box("wood", x-.04, x+.04, eave, y, d-.037, d+.037)
    f.canopy(.025, f.width-.025, 7.02, 3.13, .255, "sheet", -2.82)

    def xyz(point, height):
        return point[0], -point[1], height

    for index, (start, _, _, normal) in enumerate(edges(YELLOW_HOUSE_PLOT)):
        if not index:
            continue
        end = YELLOW_HOUSE_PLOT[(index + 1) % 4]
        face = (xyz(start, .015), xyz(end, .015), xyz(end, eave), xyz(start, eave))
        outward = normal[0], -normal[1], 0.0
        f.mesh["gold"].face(face, outward)
        f.collision.face(face, outward)
    deck = [xyz(point, eave) for point in YELLOW_HOUSE_PLOT]
    for bucket in (f.mesh["cement"], f.collision):
        bucket.face(deck, (0.0, 0.0, 1.0))


def chana_shop(f):
    (hinge, base, _), width, height, _ = CHANA_DOOR_FIT
    entry_low, entry_high = hinge - 0.025, hinge + width + 0.025
    entry_top = base + height + 0.05
    stairs_low, stairs_high = 3.81, 4.92
    openings = ((entry_low, entry_high, base, entry_top), (1.51, 3.44, 0.53, 2.26),
                (stairs_low, stairs_high, 0.05, 2.34),
                (0.50, 1.47, 3.37, 5.19), (3.43, 4.49, 3.37, 5.19))
    f.wall("cement", 5.95, openings, back=1.70, walk_opening=(entry_low, stairs_high))
    f.frame.quad(f.collision, entry_high, stairs_low, 0.0, 3.05, 0.0)
    for opening in openings[3:]:
        f.joinery(*opening, "brown_joinery", glazing=0.46, transom=0.26)
        a, b, bottom, top = opening
        f.railing(a - 0.035, b + 0.035, bottom, top, 0.29, "iron", 0.125)
        for x in (a - 0.035, b + 0.035):
            for y in (bottom, top):
                f.box("iron", x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0.0, 0.29)

    # The moving grille mounts inside the rightmost frame. Its leaf is supplied by the door sidecar.
    f.surround("wood", entry_low, entry_high, base, entry_top, 0.047, 0.041)
    for jamb in (entry_low, entry_high):
        side = (jamb - 0.057, jamb) if jamb == entry_low else (jamb, jamb + 0.057)
        f.box("cement", *side, base, entry_top, -1.21, 0.0)
        f.frame.box(f.collision, *side, base, entry_top, -1.21, 0.0, "LR")
    f.box("shadow", entry_low, entry_high, base, entry_top, -1.29, -1.21)
    f.frame.quad(f.collision, entry_low, entry_high, base, entry_top, -1.21)
    f.box("cement", entry_low, entry_high, 0.029, base, -1.21, 0.102)
    f.frame.box(f.collision, entry_low, entry_high, 0.029, base, -1.21, 0.102, "T")
    f.panel("shadow", 1.51, 3.44, 0.53, 2.26, -0.43)
    f.box("white", 1.51, 3.44, 0.52, 0.80, -0.30, 0.075)
    f.box("wood", 1.52, 3.43, 0.79, 0.85, -0.33, 0.095)
    f.open_shutter(1.53, 0.61, 2.24, 0.24, 1, "ivory_joinery", glazing=0.0)
    f.open_shutter(3.41, 0.61, 2.24, 0.24, -1, "ivory_joinery", glazing=0.0)
    for row in range(8):
        for col in range(8):
            a = 1.59 + col * 0.223
            y = 0.96 + row * 0.113
            f.box(("ink", "wood", "gold", "roof")[(row + col * 3) % 4], a, a + 0.174, y, y + 0.082,
                  -0.36, -0.30 + 0.045 * ((row * col + 3) % 3))
    f.panel("shadow", 3.81, 4.92, 0.05, 2.34, -1.38)
    for i in range(5):
        y = 0.16 + 0.15 * i
        outer = -0.08 - i * 0.174
        inner = outer - 0.18
        f.box("cement", 3.85, 4.88, y - 0.15, y, inner, outer)
        f.frame.box(f.collision, 3.85, 4.88, y - 0.15, y, inner, outer, "FT")
    f.box("cement", 3.85, 4.88, 0.76, 0.91, -1.38, -0.95)
    f.frame.box(f.collision, 3.85, 4.88, 0.76, 0.91, -1.38, -0.95, "FT")
    f.frame.quad(f.collision, 3.81, 4.92, 0.91, 2.88, -1.38)
    f.surround("wood", 3.81, 4.92, 0.05, 2.34, 0.035)
    f.box("ink", 1.48, 3.48, 2.24, 2.82, 0.00, 0.043)
    f.box("wood", 1.50, 2.20, 2.266, 2.794, 0.042, 0.046)
    f.box("wood", 2.21, 3.48, 2.24, 2.36, 0.042, 0.046)
    rng = random.Random(183)
    for i in range(48):
        x = 1.54 + rng.random() * 0.61
        y = 2.30 + rng.random() * 0.45
        r = 0.014 + 0.015 * rng.random()
        points = [f.frame.p(x + r * math.cos(j * math.pi / 4),
                            y + 0.80 * r * math.sin(j * math.pi / 4), 0.047 + i * 0.00008)
                  for j in range(8)]
        f.mesh[("ink", "gold", "cream", "roof")[i % 4]].face(points, f.frame.nb)
    from ranwar_east_retail_signs import write_outline

    letters = json.loads(CHANA_OUTLINES.read_text(encoding="utf-8"))["signs"]
    for key, y, height in (("name", 2.656, 0.128), ("and", 2.535, 0.093),
                           ("type", 2.411, 0.101), ("street", 2.261, 0.065)):
        if letters[key]["nfc"] != CHANA_SIGN[key]:
            raise ValueError(f"Regenerate the Chapel Road snack-counter lettering for {key}.")
        ink = f.mesh["cream" if key == "street" else "iron"]
        write_outline(f.frame, ink, letters[key], 2.84, y, 0.052, 1.17, height)
    f.canopy(0.0, f.width, 2.94, 0.46, 0.12, "roof")
    chana_counter_details(f)
    f.box("cement", 0, f.width, 5.39, 5.52, -0.04, 0.53)
    for i in range(14):
        a = 0.12 + i * 0.367
        f.box("wood", a, a + 0.065, 5.30, 5.40, 0.0, 0.52)
    f.railing(0.08, f.width - 0.08, 5.53, 6.12, 0.47, "rust", 0.19, curls=True)
    f.canopy(0.0, f.width, 6.78, 0.50, 0.21, "roof")
    f.plant(1.37, 0.055, 0.065, 440)


def chana_counter_details(f):
    """Fit the counter’s hanging packets, cloth and bare lamp from CJ37–38."""
    from chapel_tarp_mesh import cloth_patch

    for station, tilt in ((1.72, -.024), (3.18, .025)):
        f.line("iron", station, station, 2.07, 2.239, -.046, .009)
        for i in range(4):
            a = station + i * tilt
            y = 1.90 - i * .101
            f.box("snack_wrapper", a - .059, a + .065, y, y + .086, -.068, -.035)
            f.box("gold" if i % 2 else "green", a - .047, a + .054, y + .046, y + .062, -.034, -.030)
    station = 3.55
    f.line("iron", station, station, 2.54, 2.85, .235, .010)
    f.box("iron", station - .032, station + .032, 2.50, 2.554, .202, .262)
    f.frame.prism(f.mesh["white"], [(station - .047, 2.475), (station - .047, 2.426),
                                  (station - .024, 2.392), (station + .024, 2.392),
                                  (station + .046, 2.426), (station + .046, 2.475)], .211, .257)

    def curtain(u, v):
        width = .188 * (1.0 - v * .79)
        pleat = math.sin(math.tau * u * 4.0) * (.013 + .012 * v)
        return f.frame.p(3.58 + (u - .5) * width + .044 * v, 2.84 - v * .59, .051 + pleat)

    cloth_patch(f.mesh["snack_cloth"], curtain, 15, 8, f.frame.nb)
    f.box("rust", 3.586, 3.661, 2.239, 2.267, .031, .072)


def chana_neighbor_grille(collection):
    """Infill the neighboring stock green leaf to match the fixed window in CJ37."""
    from L2_facades import Frame

    width = 0.9359939
    detail = Frontage(Front("chana_neighbor_grille", 2, 0.0, width, 1, 0.0))
    detail.frame = Frame((176.75715027, -432.74193901), (0.28105335, 0.95969215),
                         (0.95969215, -0.28105335))
    low, high = -0.026, width + 0.027
    sill, base, top = 0.97, 0.16, 2.275
    detail.box("cement", low, high, base, sill, -0.028, 0.095)
    detail.box("ivory_joinery", low - 0.018, high + 0.017, sill - 0.041, sill + 0.025, -0.018, 0.138)
    detail.panel("glass", low, high, sill, top, 0.009)
    detail.surround("brown_joinery", low + 0.044, high - 0.045, sill + 0.049, top - 0.046, 0.063, 0.044)
    detail.railing(low + 0.063, high - 0.065, sill + 0.09, top - 0.080, 0.104, "iron", 0.11)
    for y in (1.323, 1.691, 2.059):
        detail.box("iron", low + 0.05, high - 0.050, y, y + 0.023, 0.094, 0.118)
    detail.frame.quad(detail.collision, low - 0.016, high + 0.016, 0.03, top + 0.015, 0.032)
    return detail.finish(collection)


def media_shop(f):
    from L2_facades import Bucket, M

    f.wall("cream", 5.68, ((0.29, 3.37, 0.06, 2.33), (0.29, 3.42, 3.35, 5.08)), back=1.34)
    for i in range(26):
        y = 0.07 + i * 0.086
        f.box("sheet" if i % 8 == 0 else "iron", 0.29, 3.37, y, y + 0.073, -0.093, -0.061)
    f.casement(0.29, 3.42, 3.35, 5.08, "wood")
    f.box("white", 0.02, f.width - 0.02, 2.23, 3.02, 0.0, 0.105)
    letters = Bucket("ChapelLane_media_brass_letters", M("chapel_media_brass_letters", (.74, .48, .21), .45, metal=.54))
    f.mesh["brass_letters"] = letters
    paint_sign(f.frame, f.mesh["wood"], "SITE-N-SIGN", 1.87, 2.60, .118, 2.62, .22)
    paint_sign(f.frame, letters, "SITE-N-SIGN", 1.86, 2.61, .138, 2.62, .22)
    paint_sign(f.frame, f.mesh["iron"], "MEDIA NETWORK", 1.86, 2.38, 0.109, 1.86, 0.12)
    f.box("damp", 3.41, 3.71, 1.58, 1.98, .009, .183)
    f.box("cream", 3.43, 3.699, 1.60, 1.956, .176, .196)
    for index in range(8):
        y = 1.66 + .031 * index
        f.box("iron", 3.448, 3.680, y, y + .010, .197, .204)
    f.railing(0.06, f.width - 0.06, 3.16, 4.04, 0.32, "cream", 0.155, curls=True)
    f.rail_returns(.06, f.width - .06, 3.16, 4.04, .32, "cream", .16)
    f.canopy(0.0, f.width, 5.74, 0.49, 0.18, "roof")
    f.box("wood", 0.0, f.width, 5.64, 5.74, -.12, .022)



def mapped_rear(collection, f, footprint, paired_span):
    from shapely.geometry import LineString, Polygon
    from solid_architecture import roof_volume

    origin, along, outward = front_frame(f.front)
    local = []
    for x, z in footprint:
        dx, dz = x - origin[0], z - origin[1]
        local.append((dx * along[0] + dz * along[1], -dx * outward[0] - dz * outward[1]))
    plan = Polygon(local)
    left, right = paired_span
    sections = []
    for station in (left, (left + right) * 0.5, right):
        profile = plan.intersection(LineString(((station, 0.0), (station, 16.0))))
        if profile.is_empty or profile.geom_type != "LineString":
            return None
        _, near_depth, _, rear_depth = profile.bounds
        sections.append((station, near_depth, rear_depth))

    is_red_house = f.front == RED_HOUSE
    start_depth, top = (2.075, 5.768) if is_red_house else (1.675, 5.958)
    join_depth = 3.57 if is_red_house else 3.75
    bucket = f.mesh["cream" if is_red_house else "cement"]
    bridge = f.mesh["sheet" if is_red_house else "roof"]

    def join_height(station):
        # The connected stock roofs are a low terrace and a sloping clay roof.
        return 5.255 if is_red_house else 2.43 + 0.46 * station + 0.075 * (join_depth - 2.40)

    p = f.frame.p
    surfaces = [
        (p(a, top, -start_depth), p(b, top, -start_depth),
         p(b, join_height(b), -join_depth), p(a, join_height(a), -join_depth))
        for (a, _, _), (b, _, _) in zip(sections, sections[1:])
    ]

    for side, (station, near_depth, _) in zip((-1, 1), (sections[0], sections[-1]), strict=True):
        normal = tuple(side * value for value in f.frame.tb)
        end_height = join_height(station)
        if is_red_house:
            bucket.face((p(station, 5.18, -start_depth), p(station, 5.18, -join_depth),
                         p(station, end_height, -join_depth), p(station, top, -start_depth)), normal)
        else:
            edge_height = top + (end_height - top) * (near_depth - start_depth) / (join_depth - start_depth)
            bucket.face((p(station, 0.025, -start_depth), p(station, 0.025, -near_depth),
                         p(station, edge_height, -near_depth), p(station, top, -start_depth)), normal)
            bucket.face((p(station, end_height - 0.25, -near_depth), p(station, end_height - 0.12, -join_depth),
                         p(station, end_height, -join_depth), p(station, edge_height, -near_depth)), normal)

    # The stock bodies already follow the map. Fit an upper finish band to
    # each measured rear line and leave its courtyard open.
    low, high = (5.02, 5.14) if is_red_house else (2.82, 3.04)
    rear_normal = tuple(-value for value in f.frame.nb)
    for (a, _, depth_a), (b, _, depth_b) in zip(sections, sections[1:]):
        bucket.face((p(a, low, -depth_a - 0.012), p(b, low, -depth_b - 0.012),
                     p(b, high, -depth_b - 0.012), p(a, high, -depth_a - 0.012)), rear_normal)
    return roof_volume(collection, f"V1_{f.front.name}_rear_roof_Solid", surfaces, .105, bridge.mat, uv_scale=bridge.uv)


def passage_returns(collection, edge, tangent, outward):
    from L2_facades import Frame

    inward = (-outward[0], -outward[1])
    left = Front("passage_gallery_return", 1, 0.0, 4.32, -1, 0.0)
    gallery = Frontage(left)
    gallery.frame = Frame(edge, inward, tangent)
    gallery.wall("cream", 5.18, ((0.86, 1.82, 2.65, 4.45), (2.70, 3.65, 2.72, 4.50)), back=0.22)
    gallery.box("damp", 0.0, left.width, 0.16, 1.39, -0.018, 0.009)
    for a, b, y, top in ((0.86, 1.82, 2.65, 4.45), (2.70, 3.65, 2.72, 4.50)):
        gallery.joinery(a, b, y, top, "ivory_joinery", glazing=0.42, transom=0.28)
        gallery.surround("cream", a - 0.084, b + 0.084, y, top, 0.045, 0.10)
        gallery.box("cream", a - 0.10, b + 0.11, y - 0.12, y - 0.043, 0.005, 0.11)
    gallery.box("white", 2.14, 2.63, 1.96, 2.28, 0.0, 0.21)
    for i in range(6):
        gallery.box("sheet", 2.18, 2.55, 2.007 + i * 0.034, 2.018 + i * 0.034, 0.209, 0.223)
    gallery.box("roof", 0.27, 3.72, 0.153, 0.27, 0.0, 0.24)
    for i, d in enumerate((0.53, 1.32, 2.13, 2.85, 3.53)):
        gallery.plant(d, 0.269, 0.18, 300 + i, 0.76 if i % 2 else 0.95)
    rng = random.Random(397)
    for i in range(175):
        y = 0.46 + rng.betavariate(1.8, 1.9) * 3.55
        x = 0.16 + rng.random() * (0.45 + 0.54 * math.sin(y * 0.60))
        d = 0.09 + 0.14 * rng.random()
        r = 0.045 + 0.065 * rng.random()
        tilt = 0.55 * (rng.random() - 0.50)
        shape = ((x - r, y - r * tilt, d), (x + r * 0.09, y - r * 0.46, d + 0.035),
                 (x + r, y + r * tilt, d + 0.010), (x - r * 0.14, y + r * 0.53, d))
        leaves = gallery.mesh["leaf_tips" if i % 5 == 0 else "vine"]
        leaves.face([gallery.frame.p(*q) for q in shape], gallery.frame.nb)
        if i % 6 == 0:
            gallery.box("cream", x - 0.017, x + 0.018, y - 0.012, y + 0.016, d + 0.022, d + 0.043)
    gallery.canopy(0.0, left.width, 5.26, 0.30, 0.18, "roof")
    for i in range(10):
        x = 0.2 + i * 0.41
        gallery.box("wood", x, x + 0.056, 5.10, 5.22, -0.065, 0.27)

    far_edge = tuple(edge[i] + 1.62 * tangent[i] for i in (0, 1))
    right = Front("passage_electronics_return", 1, 0.0, 3.79, -1, 0.0)
    workshop = Frontage(right)
    workshop.frame = Frame(far_edge, inward, (-tangent[0], -tangent[1]))
    workshop.wall("pink", 4.78, ((1.25, 2.21, 2.92, 4.05),), back=0.24)
    workshop.casement(1.25, 2.21, 2.92, 4.05, "wood")
    workshop.box("cement", 0.0, right.width, 0.155, 0.79, -0.018, 0.024)
    for d in (1.09, 2.75):
        workshop.box("cream", d, d + 0.16, 0.15, 0.94, -0.03, 0.115)
        workshop.box("red", d - 0.005, d + 0.164, 0.63, 0.78, -0.026, 0.121)
    workshop.canopy(0.0, right.width, 4.92, 0.29, 0.16, "roof")
    workshop.box("pink", right.width - 0.18, right.width, 0.15, 3.47, 0.0, 0.71)
    return gallery.finish(collection) + workshop.finish(collection)

def passage(collection):
    from L2_facades import Bucket, Frame, M

    origin, tangent, outward = front_frame(GOLD_GALLERY)
    edge = tuple(origin[i] + (GOLD_GALLERY.width + 0.05) * tangent[i] for i in (0, 1))
    frame = Frame(edge, tangent, outward)
    rng = random.Random(162)
    mats = [M(f"chapel_junction_lane_passage_paver_{i}", (tone, tone * 0.84, tone * 0.73), 0.91)
            for i, tone in enumerate((0.24, 0.28, 0.32, 0.35))]
    pavers = [Bucket(f"ChapelLane_passage_pavers_{i}", mat, 2.0) for i, mat in enumerate(mats)]
    for row in range(14):
        back = -0.14 * row
        for column in range(9):
            a = column * 0.165 + 0.072 * (row % 2)
            frame.box(rng.choice(pavers), a, a + 0.155, 0.15, 0.158, back - 0.137, back - 0.008, "T")
    support = Bucket("ChapelLane_passage_collision", mats[0], 2.0)
    frame.box(support, 0.0, 1.56, 0.13, 0.154, -1.96, 0.013, "T")
    result = []
    for bucket in (*pavers, support):
        obj = bucket.build(collection)
        obj["vaidya_section"] = "collision" if bucket is support else "architecture"
        if bucket is support:
            obj["vaidya_collision"] = True
        result.append(obj)
    return result


def build(collection, scene, keep_out):
    result = []
    mapped_ways = {item[0] for item in MAPPED_REARS.values()}
    footprints = {item['way']: item['fp'] for item in scene['buildings'] if item.get('way') in mapped_ways and item.get('fp')}
    for spec, construct in zip(FRONTS, (pink_wall, cross_porch, gold_gallery, madheshwari,
                                       red_house, yellow_house, chana_shop, media_shop), strict=True):
        elevation = Frontage(spec)
        construct(elevation)
        if spec.name in MAPPED_REARS:
            way, paired_span = MAPPED_REARS[spec.name]
            if way in footprints:
                roof = mapped_rear(collection, elevation, footprints[way], paired_span)
                if roof is not None:
                    result.append(roof)
        result.extend(elevation.finish(collection))
    result.extend(chana_neighbor_grille(collection))
    result.extend(passage(collection))
    origin, tangent, outward = front_frame(GOLD_GALLERY)
    edge = tuple(origin[i] + (GOLD_GALLERY.width + 0.05) * tangent[i] for i in (0, 1))
    result.extend(passage_returns(collection, edge, tangent, outward))
    return result


if __name__ == "__main__":
    from ranwar_east_retail_signs import bake

    bake(CHANA_SIGN, CHANA_OUTLINES)
