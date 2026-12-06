"""Veronica's at the former Jude Bakery, facing the Waroda Road junction.

Street View and listing photos show the short gabled end, glazed customer bay,
red panel and blue-and-yellow shutter. The architect describes an open public
room with a tiled service counter and timber seating. Its dimensions are
estimated within the mapped building. The meshes and painted signs are original.
"""

from math import cos, pi, sin

import bpy
import numpy as np
from mathutils import Matrix

from L2_facades import Bucket, M
from hill113_frontage import wall_frame
from wanton_house_interior import lathe


WAY_ID = 1019698315
WAY_IDS = frozenset({WAY_ID})
FOOTPRINT = ((69.42, -74.08), (83.42, -72.65), (82.75, -66.06), (68.46, -67.24))
EAVE = 5.17
RIDGE = 6.06
ENTRY = (3.78, 4.96)
ENTRY_HEIGHT = 2.44
DISPLAY = (5.04, 6.68)
DISPLAY_SILL = 0.20
ROOM_LEFT = 0.74
ROOM_RIGHT = 6.70
ROOM_BACK = -10.60
FLOOR_HEIGHT = 0.037
CEILING = 2.83
ALL_FACES = "FLRTBK"
PAINT_UVS = ((1, 0), (0, 0), (0, 1), (1, 1))
MATERIALS = {
    "lime": ((0.79, 0.754, 0.65), 0.92),
    "plinth": ((0.49, 0.46, 0.36), 0.91),
    "wood": ((0.36, 0.25, 0.19), 0.79),
    "glass": ((0.32, 0.39, 0.35), 0.40),
    "dark": ((0.17, 0.178, 0.166), 0.78),
    "mint": ((0.54, 0.69, 0.57), 0.86),
    "yellow": ((0.87, 0.62, 0.20), 0.85),
    "orange": ((0.84, 0.372, 0.17), 0.85),
    "red": ((0.76, 0.244, 0.229), 0.85),
    "blue": ((0.25, 0.38, 0.63), 0.87),
    "pink": ((0.86, 0.54, 0.61), 0.88),
    "ivory": ((0.94, 0.876, 0.701), 0.84),
    "gable": ((0.29, 0.135, 0.112), 0.94),
    "roof": ((0.50, 0.53, 0.50), 0.88),
}


def facade_mask(vertices_xz, heights):
    """Remove only the generic frontage detail on the replaced OSM shell."""
    center = vertices_xz.mean(axis=1)
    outline = np.asarray(FOOTPRINT)
    selected = np.flatnonzero(
        np.all((center >= outline.min(axis=0) - 1.0) & (center <= outline.max(axis=0) + 1.0), axis=1)
        & (heights.min(axis=1) <= 7.1)
    )
    result = np.zeros(len(center), dtype=bool)
    for i, (a, b) in enumerate(zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0]))):
        frame, length = wall_frame(a, b)
        relative = center[selected] - a
        along, depth = relative @ frame.t, relative @ frame.n
        # This rear wall is close to the next OSM house, so limit its mask.
        forward_limit = 0.23 if i == 2 else 0.87
        result[selected[(along >= -0.045) & (along <= length + 0.045)
                        & (depth >= -0.11) & (depth <= forward_limit)]] = True
    return result


def letters(frame, collection, label, material, at, size, limit):
    curve = bpy.data.curves.new("Jude Bakery sign lettering", type="FONT")
    curve.body = label
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    helper = bpy.data.objects.new("Jude Bakery temporary lettering", curve)
    collection.objects.link(helper)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(helper.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(helper, do_unlink=True)
    bpy.data.curves.remove(curve)
    mesh.materials.append(material)
    obj = bpy.data.objects.new("V1_JudeBakery_" + label.replace(" ", "_"), mesh)
    collection.objects.link(obj)
    width = max(v.co.x for v in mesh.vertices) - min(v.co.x for v in mesh.vertices)
    scale = min(1.0, limit / width)
    direction = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
    x, y, z = frame.p(*at)
    obj.matrix_world = Matrix(((direction * frame.tb[0] * scale, 0, frame.nb[0], x),
                               (direction * frame.tb[1] * scale, 0, frame.nb[1], y),
                               (0, scale, 0, z),
                               (0, 0, 0, 1)))
    return obj


def window(frame, mats, left, right, low, high):
    frame.quad(mats["dark"], left - 0.05, right + 0.05, low - 0.05, high + 0.06, 0.037)
    frame.quad(mats["glass"], left, right, low, high, 0.097)
    center = (left + right) * 0.5
    for pole in (left, center, right):
        frame.box(mats["wood"], pole - 0.036, pole + 0.036, low, high, 0.045, 0.13)
    frame.box(mats["wood"], left - 0.08, right + 0.08, low - 0.09, low + 0.027, 0.02, 0.166)
    frame.box(mats["ivory"], left - 0.12, right + 0.12, high + 0.01, high + 0.10, 0.024, 0.182)


def shopfront(frame, width, mats, collection):
    entry_left, entry_right = ENTRY
    window_left, window_right = DISPLAY
    gold = mats["yellow"]
    for a, b in ((0.13, entry_left), (entry_right, window_left), (window_right, width - 0.11)):
        frame.box(gold, a, b, 0.07, 2.61, 0.018, 0.067, "FLRT")
    for a, b in (ENTRY, DISPLAY):
        frame.box(gold, a - 0.036, a, 0.07, ENTRY_HEIGHT, 0.030, 0.114, ALL_FACES)
        frame.box(gold, b, b + 0.036, 0.07, ENTRY_HEIGHT, 0.030, 0.114, ALL_FACES)
        frame.box(gold, a, b, ENTRY_HEIGHT, ENTRY_HEIGHT + 0.05, 0.029, 0.126, ALL_FACES)
    frame.box(gold, window_left, window_right, 0.116, DISPLAY_SILL, 0.031, 0.126, ALL_FACES)
    frame.quad(mats["display_glass"], window_left, window_right, DISPLAY_SILL, ENTRY_HEIGHT, 0.083)

    frame.quad(mats["red_panel_paint"], 2.42, 3.64, 0.14, 2.54, 0.091, uv=PAINT_UVS)
    frame.quad(mats["shutter_paint"], 0.24, 2.32, 0.13, 2.51, 0.121, uv=PAINT_UVS)
    for index in range(42):
        height = 0.16 + index * 0.055
        finish = gold if height < 1.27 else mats["blue"]
        frame.box(finish, 0.27, 2.30, height, height + 0.020, 0.097, 0.118, "FT")
    frame.box(gold, 0.07, width - 0.06, 2.58, 2.75, 0.025, 0.175)
    return [letters(frame, collection, label, mats[ink].mat, at, size, limit)
            for label, ink, at, size, limit in (
                ("OPEN FOR ALL", "ivory", (5.86, 1.76, 0.131), 0.19, 1.32),
            )]


def front_wall(frame, width, mats):
    wall, plinth = mats["lime"], mats["plinth"]
    entry_left, entry_right = ENTRY
    window_left, window_right = DISPLAY
    for a, b in ((0.0, entry_left), (entry_right, window_left), (window_right, width)):
        frame.box(wall, a, b, 0.01, ENTRY_HEIGHT, -0.17, 0.0, ALL_FACES)
        frame.box(plinth, a, b, 0.01, 0.095, -0.025, 0.055, "FLRT")
    frame.box(wall, window_left, window_right, 0.01, DISPLAY_SILL, -0.17, 0.0, ALL_FACES)
    frame.box(wall, 0.0, width, ENTRY_HEIGHT, EAVE, -0.17, 0.0, ALL_FACES)


def public_room(frame, collection):
    finishes = {
        "plaster": ((0.83, 0.80, 0.72), 0.87, {"tex": "gen_L2_plaster_soft.png"}),
        "dado": ((0.46, 0.61, 0.52), 0.55, {}),
        "floor": ((0.55, 0.55, 0.54), 0.86, {"tex": "gen_L2_plaster_soft.png"}),
        "timber": ((0.54, 0.37, 0.25), 0.70, {"tex": "timber.jpg"}),
        "dark_timber": ((0.28, 0.20, 0.15), 0.69, {"tex": "timber.jpg"}),
        "counter": ((0.92, 0.71, 0.32), 0.48, {}),
        "counter_seams": ((0.66, 0.49, 0.24), 0.67, {}),
        "paper": ((0.87, 0.78, 0.65), 0.84, {}),
        "steel": ((0.56, 0.56, 0.54), 0.34, {"metal": 0.75}),
        "black": ((0.12, 0.10, 0.096), 0.60, {}),
        "brick_red": ((0.56, 0.26, 0.21), 0.89, {}),
        "case_glass": ((0.77, 0.78, 0.72), 0.16, {"alpha": 0.20}),
        "fixture": ((0.98, 0.87, 0.65), 0.42, {"emit": (1.0, 0.82, 0.55), "emit_strength": 2.4}),
    }
    buckets = {name: Bucket(f"V1_JudeBakery_Interior_{name}",
                            M(f"jude_bakery_interior_{name}", color, roughness, **options))
               for name, (color, roughness, options) in finishes.items()}
    buckets["case_glass"].mat.surface_render_method = "BLENDED"
    buckets["case_glass"].mat.use_backface_culling = False
    plaster, floor = buckets["plaster"], buckets["floor"]
    frame.box(floor, ROOM_LEFT, ROOM_RIGHT, 0.015, FLOOR_HEIGHT, ROOM_BACK, 0.023, ALL_FACES)
    frame.box(plaster, ROOM_LEFT, ROOM_RIGHT, CEILING, CEILING + 0.10, ROOM_BACK, -0.03, "BKLR")
    for a, b in ((ROOM_LEFT - 0.09, ROOM_LEFT), (ROOM_RIGHT, ROOM_RIGHT + 0.09)):
        frame.box(plaster, a, b, FLOOR_HEIGHT, CEILING, ROOM_BACK, -0.22, ALL_FACES)
        frame.box(buckets["dado"], a - 0.012, b + 0.012, 0.17, 1.05, ROOM_BACK, -0.23, ALL_FACES)
    frame.box(plaster, ROOM_LEFT, ROOM_RIGHT, FLOOR_HEIGHT, CEILING, ROOM_BACK, ROOM_BACK + 0.12, ALL_FACES)
    service_counter(frame, buckets)
    seating(frame, buckets)
    for a, depth in ((2.62, -2.82), (4.88, -4.30), (5.10, -6.47), (5.09, -8.80)):
        lathe(frame, buckets["black"], a, depth, ((2.62, 0.079), (2.78, 0.079), (CEILING, 0.060)), sides=12)
        lathe(frame, buckets["fixture"], a, depth, ((2.609, 0.065), (2.625, 0.065)), sides=12)
    frame.box(buckets["timber"], 0.82, 4.66, 2.64, CEILING, -5.18, -3.24, ALL_FACES)

    lettering = letters(frame, collection, "VERONICA'S", buckets["black"].mat,
                        (2.43, 0.57, -3.548), 0.27, 2.20)
    lettering.name = "V1_JudeBakery_Interior_CounterLettering"
    objects = [lettering]
    solid = {"plaster", "floor", "timber", "dark_timber", "counter", "brick_red"}
    for name, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            if name in solid:
                obj["osm_way"] = WAY_ID
            objects.append(obj)
    return objects


def service_counter(frame, buckets):
    tiled, seam = buckets["counter"], buckets["counter_seams"]
    timber, dark = buckets["timber"], buckets["dark_timber"]
    for a, b, top in ((1.10, 3.72, 1.04), (3.72, 4.45, 0.78)):
        frame.box(tiled, a, b, FLOOR_HEIGHT, top, -4.20, -3.55, ALL_FACES)
        frame.box(dark, a - 0.02, b + 0.02, top, top + 0.045, -4.22, -3.53, ALL_FACES)
        for index in range(1, int((b - a) / 0.19) + 1):
            x = a + index * 0.19
            frame.quad(seam, x - 0.002, x + 0.002, FLOOR_HEIGHT, top, -3.549)
        for index in range(1, int(top / 0.19) + 1):
            y = index * 0.19
            frame.quad(seam, a, b, y - 0.002, y + 0.002, -3.5485)
    frame.box(buckets["case_glass"], 3.77, 4.41, 0.83, 1.22, -4.11, -3.63, ALL_FACES)
    for y in (0.825, 1.005, 1.21):
        frame.box(buckets["steel"], 3.77, 4.41, y, y + 0.021, -4.11, -3.63, ALL_FACES)
    for a in (3.88, 4.04, 4.20, 4.35):
        for y in (0.856, 1.036):
            lathe(frame, tiled, a, -3.85, ((y, 0.058), (y + 0.04, 0.047)), sides=8)
    frame.box(buckets["steel"], 2.12, 3.14, 1.085, 1.51, -4.09, -3.67, ALL_FACES)
    frame.box(buckets["black"], 2.17, 3.08, 1.30, 1.47, -3.681, -3.661, ALL_FACES)
    for a in (1.35, 1.70, 3.40, 3.57):
        lathe(frame, buckets["black"], a, -3.92, ((1.085, 0.099), (1.48, 0.081)), sides=10)

    frame.box(buckets["plaster"], ROOM_LEFT, 3.75, FLOOR_HEIGHT, CEILING, -6.22, -6.10, ALL_FACES)
    frame.box(buckets["plaster"], 3.62, 3.75, FLOOR_HEIGHT, CEILING, ROOM_BACK, -6.10, ALL_FACES)
    frame.box(timber, 0.88, 3.60, 0.94, 2.51, -6.09, -6.00, ALL_FACES)
    for a in (1.12, 1.99, 2.86):
        frame.box(buckets["paper"], a, a + 0.72, 1.65, 2.25, -6.00, -5.983, "FLRT")
        for line in range(6):
            y = 1.72 + line * 0.079
            frame.quad(dark, a + 0.09, a + (0.58 if line % 3 else 0.48), y, y + 0.013, -5.980)


def seating(frame, buckets):
    timber, dark, cushion = buckets["timber"], buckets["dark_timber"], buckets["brick_red"]
    frame.box(timber, 1.06, 2.84, 0.71, 0.78, -2.66, -1.66, ALL_FACES)
    for a in (1.17, 2.66):
        for d in (-2.56, -1.86):
            frame.box(dark, a, a + 0.068, FLOOR_HEIGHT, 0.71, d, d + 0.07, ALL_FACES)
    for d in (-3.11, -1.52):
        frame.box(timber, 1.11, 2.77, 0.45, 0.54, d, d + 0.33, ALL_FACES)
        for a in (1.25, 2.59):
            frame.box(dark, a, a + 0.08, FLOOR_HEIGHT, 0.45, d + 0.10, d + 0.19, ALL_FACES)
    frame.box(dark, 6.04, 6.62, FLOOR_HEIGHT, 0.43, -10.20, -6.51, ALL_FACES)
    frame.box(cushion, 6.03, 6.62, 0.425, 0.53, -10.20, -6.51, ALL_FACES)
    frame.box(cushion, 6.43, 6.63, 0.53, 0.92, -10.20, -6.51, ALL_FACES)
    for d in (-9.60, -8.46, -7.33):
        frame.box(timber, 5.45, 6.02, 0.73, 0.79, d - 0.35, d + 0.35, ALL_FACES)
        frame.box(dark, 5.68, 5.77, FLOOR_HEIGHT, 0.73, d - 0.049, d + 0.049, ALL_FACES)


def painted_facade(frame, width, mats):
    frame.quad(mats["gable_mural"], 0.13, width - 0.14, 2.80, 5.09, 0.052, uv=PAINT_UVS)


def gabled_roof(collection, perimeter, mats):
    front, front_width = perimeter[3]
    rear, rear_width = perimeter[1]
    spans = []
    for frame, width, overhang in ((front, front_width, 0.32), (rear, rear_width, 0.20)):
        peak = width * 0.5
        mats["gable"].face([frame.p(0.0, EAVE, 0.006), frame.p(width, EAVE, 0.006),
                            frame.p(peak, RIDGE, 0.006)], frame.nb)
        spans.append([frame.p(-0.14, EAVE - 0.033, overhang), frame.p(peak, RIDGE + 0.095, overhang),
                      frame.p(width + 0.14, EAVE - 0.033, overhang)])
    left, right = spans
    for i in range(2):
        mats["roof"].face([left[i], left[i + 1], right[1 - i], right[2 - i]], (0, 0, 1))
    peak = front_width * 0.5
    for i in range(2, int((front_width - 0.16) / 0.11)):
        at = i * 0.11
        height = EAVE + (RIDGE - EAVE) * (1.0 - abs(at - peak) / peak)
        front.box(mats["red"], at - 0.012, at + 0.012, EAVE + 0.012, height - 0.020,
                  0.010, 0.034, "FLR")
    for portion in (0.12, 0.49, 0.88):
        at, height, radius = front_width * portion, EAVE - 0.02, 0.16
        rings = [[front.p(at + radius * cos(i * pi / 6), height + radius * sin(i * pi / 6), depth)
                  for i in range(12)] for depth in (0.046, 0.22)]
        for i in range(12):
            j = (i + 1) % 12
            normal = (front.tb[0] * cos((i + 0.5) * pi / 6), front.tb[1] * cos((i + 0.5) * pi / 6),
                      sin((i + 0.5) * pi / 6))
            mats["roof"].face([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], normal)
        mats["dark"].face(rings[1], front.nb)
    return letters(front, collection, "JUDEE", mats["yellow"].mat,
                   (front_width * 0.5, EAVE + 0.30, 0.055), 0.38, front_width * 0.56)


def build(collection):
    mats = {part: Bucket(f"JudeBakery_{part}", M(f"jude_bakery_{part}", *finish))
            for part, finish in MATERIALS.items()}
    glass = M("jude_bakery_display_glass", (0.66, 0.73, 0.67), 0.17, alpha=0.27)
    glass.surface_render_method = "BLENDED"
    glass.use_backface_culling = False
    mats["display_glass"] = Bucket("JudeBakery_display_glass", glass)
    for part in ("gable_mural", "red_panel_paint", "shutter_paint"):
        name = f"veronicas_{part}"
        mats[part] = Bucket(f"JudeBakery_{part}", M(name, (1, 1, 1), 0.92, tex=f"{name}.png"))
    perimeter = [wall_frame(a, b) for a, b in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0]))]
    front, width = perimeter[3]
    objects = []
    for i, (frame, length) in enumerate(perimeter):
        if i == 3:
            front_wall(frame, length, mats)
            continue
        wall = mats["lime"]
        frame.quad(wall, 0, length, 0.01, EAVE, 0.0)
        frame.box(mats["plinth"], 0.03, length - 0.03, 0.01, 0.36, -0.045, 0.071)
        if i in (0, 2):
            frame.box(mats["roof"], 0.03, length - 0.03, EAVE - 0.04, EAVE + 0.06, 0.007, 0.135, "FLRTB")
        if i == 0:
            for at in (2.74, 5.14, 7.54, 9.94, 12.34):
                window(frame, mats, at - 0.55, at + 0.55, 0.68, 2.75)
                window(frame, mats, at - 0.59, at + 0.59, 3.38, 4.71)
            for at in (0.16, 2.39, 4.51, 6.61, 8.98, 11.33, 13.72):
                frame.box(mats["wood"], at - 0.062, at + 0.062, 0.32, 5.04, 0.022, 0.102)
        elif i == 1:
            window(frame, mats, 0.88, 2.21, 0.95, 2.49)
    objects.append(gabled_roof(collection, perimeter, mats))
    objects.extend(shopfront(front, width, mats, collection))
    painted_facade(front, width, mats)
    objects.extend(public_room(front, collection))
    for part, bucket in mats.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_JudeBakery_{part}"
            if part in {"lime", "display_glass"}:
                obj["osm_way"] = WAY_ID
            objects.append(obj)
    return objects
