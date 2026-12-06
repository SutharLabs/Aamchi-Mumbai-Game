"""J. Hearsch & Co. customer bay, based on the January and March 2026 photographs.

The pinned OSM bungalow and courtyard approach stay in place. The customer
vestibule is modeled to the visible counter and queue rail. The wall behind
the display closes access to the service rooms, whose layout is unknown.
"""

from pathlib import Path


WAY_ID = 255363751
PREFIX = "V1_Hearsch_"
FOOTPRINT = ((-53.97, -112.70), (-40.48, -112.33), (-40.70, -104.38),
             (-40.77, -101.67), (-54.27, -102.03))
FRONT = (FOOTPRINT[1], FOOTPRINT[3])
BAY = (3.48, 9.76)
OPENING = (6.11, 9.39)
CEILING = 2.62
ROOM_DEPTH = 2.23
SIGN = "hearsch-fascia.png"
NOTICES = "hearsch-notices.png"
ALL = "FLRTBK"
MATERIALS = {
    "shell": ((0.80, 0.767, 0.704), 0.91,
              {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png"}),
    "roof": ((0.50, 0.47, 0.43), 0.88, {"bump_noise": 0.014}),
    "galvanized": ((0.56, 0.56, 0.53), 0.65, {"metal": 0.48, "bump_noise": 0.013}),
    "wood": ((0.41, 0.31, 0.25), 0.84, {"bump_noise": 0.012}),
    "metal": ((0.31, 0.31, 0.28), 0.51, {"metal": 0.62}),
    "aluminum": ((0.72, 0.72, 0.68), 0.43, {"metal": 0.57}),
    "case": ((0.19, 0.206, 0.19), 0.48, {"metal": 0.48}),
    "glass": ((0.74, 0.85, 0.78), 0.19, {"alpha": 0.16}),
    "tile": ((0.27, 0.286, 0.28), 0.78, {"bump_noise": 0.014}),
    "tile_inset": ((0.68, 0.645, 0.52), 0.72, {}),
    "inside": ((0.60, 0.565, 0.47), 0.94, {"emit": (0.55, 0.47, 0.32), "emit_strength": 0.18}),
    "packed_green": ((0.54, 0.61, 0.33), 0.78, {"emit": (0.42, 0.48, 0.27), "emit_strength": 0.12}),
    "packed_red": ((0.77, 0.36, 0.22), 0.77, {"emit": (0.55, 0.27, 0.16), "emit_strength": 0.12}),
    "paper": ((0.75, 0.69, 0.52), 0.88, {"emit": (0.65, 0.56, 0.38), "emit_strength": 0.14}),
    "food": ((0.89, 0.655, 0.32), 0.78, {"emit": (0.77, 0.47, 0.14), "emit_strength": 0.12}),
    "food_dark": ((0.62, 0.345, 0.15), 0.79, {"emit": (0.69, 0.38, 0.16), "emit_strength": 0.12}),
    "lamp": ((1.0, 0.86, 0.56), 0.45, {"emit": (1.0, 0.76, 0.41), "emit_strength": 2.2}),
    "fascia": ((1.0, 1.0, 1.0), 0.58, {"tex": SIGN}),
    "notices": ((1.0, 1.0, 1.0), 0.88, {"tex": NOTICES}),
}


def facade_mask(vertices_xz, heights):
    """Hide only the old details surrounding the replacement doorway."""
    import numpy as np
    from hill113_frontage import wall_frame

    frame, _ = wall_frame(*FRONT)
    center = vertices_xz.mean(axis=1) - np.asarray(FRONT[0])
    along, depth = center @ frame.t, center @ frame.n
    return ((3.25 <= along) & (along <= 9.94) & (-0.09 <= depth) & (depth <= 0.76)
            & (heights.max(axis=1) <= 3.41))


def shell_and_room(frame, width, layers):
    from hill113_frontage import wall_frame

    shell = layers["shell"]
    for a, b in ((FOOTPRINT[0], FOOTPRINT[1]), (FOOTPRINT[3], FOOTPRINT[4]),
                 (FOOTPRINT[4], FOOTPRINT[0])):
        side, length = wall_frame(a, b)
        side.box(shell, 0, length, 0, 6.10, -0.18, 0, ALL)
    left, right = OPENING
    for a, b in ((0, left), (right, width)):
        frame.box(shell, a, b, 0, CEILING, -0.19, 0, ALL)
    frame.box(shell, 0, width, CEILING, 6.10, -0.19, 0, ALL)
    roof = [(x, -z, 6.10) for x, z in FOOTPRINT]
    layers["roof"].face(roof, (0, 0, 1))
    frame.box(layers["tile"], left, right, 0.008, 0.054, -ROOM_DEPTH, 0.19, ALL)
    for board in (left, right):
        lo, hi = board - 0.085, board + 0.085
        frame.box(layers["inside"], lo, hi, 0.054, CEILING, -ROOM_DEPTH, 0.026, ALL)
    frame.box(layers["inside"], left, right, 0.054, CEILING, -ROOM_DEPTH - 0.10, -ROOM_DEPTH, ALL)
    frame.box(layers["inside"], left, right, CEILING - 0.055, CEILING, -ROOM_DEPTH, 0, "B")

    for row in range(5):
        for column in range(7):
            a, d = left + 0.25 + 0.46 * column, -0.28 - 0.42 * row
            radius = 0.062
            diamond = [(a - radius, d), (a, d - radius), (a + radius, d), (a, d + radius)]
            layers["tile_inset"].face([frame.p(x, 0.055, z) for x, z in diamond], (0, 0, 1))
    frame.box(layers["aluminum"], left, right, 0.055, 0.082, 0.021, 0.079, "FT")

    # Shelves are visible beyond the counter. The side walls and closed rear
    # finish bound the visitable alcove entirely within the mapped parcel.
    for floor in (1.10, 1.44, 1.77, 2.09):
        frame.box(layers["wood"], left + 0.08, right - 0.14, floor - 0.034, floor, -ROOM_DEPTH, -ROOM_DEPTH + 0.29, ALL)
        for index in range(12):
            a = left + 0.14 + index * 0.244
            height = 0.105 + ((index * 23) % 7) * 0.018
            pack = ("paper", "packed_green", "packed_red")[index % 3]
            frame.box(layers[pack], a, a + 0.125, floor, floor + height, -ROOM_DEPTH + 0.07, -ROOM_DEPTH + 0.24, ALL)
    frame.box(layers["aluminum"], left + 0.80, right - 0.62, 2.47, 2.53, -1.91, -1.72, ALL)
    frame.box(layers["lamp"], left + 0.86, right - 0.68, 2.463, 2.474, -1.87, -1.76, "FB")


def curved_case(frame, layers):
    left, right = 6.21, 7.86
    frame.box(layers["case"], left, right, 0.056, 0.599, -1.11, -0.27, ALL)
    curve = ((0.613, -0.265), (0.793, -0.269), (0.954, -0.315), (1.112, -0.405),
             (1.231, -0.527), (1.317, -0.688), (1.373, -0.865), (1.389, -1.09))
    for (lower, depth0), (upper, depth1) in zip(curve, curve[1:]):
        polygon = [frame.p(left, lower, depth0), frame.p(right, lower, depth0),
                   frame.p(right, upper, depth1), frame.p(left, upper, depth1)]
        layers["glass"].face(polygon, frame.nb)
        for a in (left, (left + right) / 2, right):
            strip = [frame.p(a - 0.026, lower, depth0 + 0.008), frame.p(a + 0.026, lower, depth0 + 0.008),
                     frame.p(a + 0.026, upper, depth1 + 0.008), frame.p(a - 0.026, upper, depth1 + 0.008)]
            layers["case"].face(strip, frame.nb)
    for height, front_depth in ((0.628, -0.289), (0.84, -0.310), (1.075, -0.411), (1.244, -0.574)):
        frame.box(layers["aluminum"], left, right, height - 0.021, height, -1.08, front_depth, ALL)
        frame.box(layers["lamp"], left + 0.036, right - 0.036, height + 0.126, height + 0.145,
                  -0.995, -0.979, "FB")
        for col in range(8):
            a = left + 0.13 + col * 0.185
            rise = 0.079 + ((col * 3) % 4) * 0.011
            cross = ((a - 0.066, height), (a + 0.060, height), (a + 0.044, height + rise),
                     (a - 0.008, height + rise * 1.14), (a - 0.054, height + rise * 0.58))
            material = layers["food" if col % 3 else "food_dark"]
            frame.prism(material, cross, -0.94 + 0.015 * (col % 2), front_depth - 0.13)
    for depth in (-0.37, -1.64):
        frame.box(layers["metal"], 8.02, 8.063, 0.058, 1.02, depth - 0.022, depth + 0.022, ALL)
    for height in (0.68, 1.00):
        frame.box(layers["metal"], 8.02, 8.063, height, height + 0.035, -1.64, -0.37, ALL)


def sign_and_forecourt(frame, layers):
    left, right = OPENING
    fascia = (left - 0.17, right + 0.20)
    frame.box(layers["aluminum"], *fascia, 2.66, 3.26, 0.045, 0.188, ALL)
    frame.quad(layers["fascia"], fascia[0] + 0.027, fascia[1] - 0.027, 2.691, 3.229, 0.189,
               uv=((1, 0), (0, 0), (0, 1), (1, 1)))
    for a in (fascia[0] + 0.041, fascia[1] - 0.041):
        for y in (2.68, 3.241):
            frame.box(layers["metal"], a - 0.009, a + 0.009, y - 0.009, y + 0.009, 0.19, 0.20, "F")
    frame.box(layers["aluminum"], left - 0.08, right + 0.08, 2.47, 2.653, 0.011, 0.135, ALL)
    frame.box(layers["wood"], BAY[0], BAY[1] + 0.26, 3.38, 3.58, -0.014, 0.793, ALL)
    p, end = BAY[0], BAY[1] + 0.26
    for y, flip in ((3.59, 1), (3.559, -1)):
        roof = [frame.p(p, y + 0.07, -0.05), frame.p(end, y + 0.07, -0.05),
                frame.p(end, y, 0.83), frame.p(p, y, 0.83)]
        layers["roof"].face(roof, (0, 0, flip))

    # Adjacent closed galvanized doors, distinct from the customer opening.
    for a, b in ((BAY[0], 4.72), (4.75, left - 0.14)):
        pitch = (b - a) / 14
        for index in range(14):
            start = a + pitch * index
            for u, v, d1, d2 in ((0, .24, .024, .075), (.24, .67, .075, .078), (.67, 1, .078, .024)):
                rail = [(start + u * pitch, d1), (start + v * pitch, d2)]
                panel = [frame.p(rail[0][0], 0.063, rail[0][1]), frame.p(rail[1][0], 0.063, rail[1][1]),
                         frame.p(rail[1][0], 2.54, rail[1][1]), frame.p(rail[0][0], 2.54, rail[0][1])]
                layers["galvanized"].face(panel, frame.nb)
        frame.box(layers["metal"], b - 0.04, b, 0.055, 2.57, 0.014, 0.115, ALL)
    for a in (4.67, 4.79):
        frame.box(layers["metal"], a - 0.022, a + 0.022, 1.06, 1.14, 0.076, 0.14, ALL)

    for a, b, y0, y1, split in ((9.43, 9.88, 0.81, 1.89, 0), (6.15, 6.51, 1.80, 2.21, 1)):
        u0, u1 = (0.006, 0.492) if split == 0 else (0.508, 0.991)
        frame.quad(layers["notices"], a, b, y0, y1, 0.019,
                   uv=((u1, 0.01), (u0, 0.01), (u0, 0.99), (u1, 0.99)))
    for a in (BAY[0] + 0.23, right + 0.22):
        frame.box(layers["wood"], a, a + 0.07, 3.27, 3.39, -0.011, 0.58, ALL)


def build(collection):
    from L2_facades import Bucket, M
    from hill113_frontage import wall_frame

    frame, width = wall_frame(*FRONT)
    layers = {key: Bucket("hearsch_" + key, M("hearsch_" + key, color, rough, **options))
              for key, (color, rough, options) in MATERIALS.items()}
    shell_and_room(frame, width, layers)
    curved_case(frame, layers)
    sign_and_forecourt(frame, layers)
    collision = {"shell", "inside", "tile", "case", "metal"}
    objects = []
    for key, bucket in layers.items():
        obj = bucket.build(collection)
        obj.name = PREFIX + key
        if key in collision:
            obj["osm_way"] = WAY_ID
        else:
            obj["lod"] = 0
        objects.append(obj)
    return objects


def paint_sign():
    """Paint the two photographed wordmark lines and simplified notices."""
    from PIL import Image, ImageDraw
    from marathi_sign_art import DEVANAGARI_FONT, paint_label

    layers = Path(__file__).resolve().parent
    font_path = DEVANAGARI_FONT
    bold_path = Path("C:/Windows/Fonts/arialbd.ttf")
    latin = bold_path if bold_path.is_file() else font_path

    sign = Image.new("RGB", (1280, 220), "#a5111a")
    draw = ImageDraw.Draw(sign)
    draw.rectangle((7, 7, 1272, 212), outline="#cbcbc1", width=3)
    paint_label(sign, "जे. हर्ष आणि क.", (79, 26), (1122, 110), font_path, "mr", "#eeeccf")
    paint_label(sign, "J. HEARSCH & CO.", (296, 148), (688, 53), latin, "en", "#f2ecd6")
    sign.save(layers / "tex" / SIGN)

    notices = Image.new("RGB", (768, 744), "#b5a27c")
    draw = ImageDraw.Draw(notices)
    draw.rectangle((22, 21, 366, 323), fill="#b1a17e", outline="#75654c", width=6)
    draw.rectangle((29, 345, 357, 565), fill="#e3e0cd", outline="#807764", width=4)
    draw.rectangle((399, 15, 745, 726), fill="#dedbcb", outline="#6c6658", width=4)
    dark = "#2d2720"
    for text, at, extent, family, language in (
        ("जे. हर्ष आणि क.", (52, 66), (273, 62), font_path, "mr"),
        ("९० ए, हिल मार्ग", (63, 152), (263, 67), font_path, "mr"),
        ("वांद्रे (प), मुंबई - ५०", (65, 235), (247, 59), font_path, "mr"),
        ("NEW TIMINGS", (65, 362), (249, 35), latin, "en"),
        ("9:00 AM – 9:00 PM", (48, 426), (285, 34), latin, "en"),
        ("TUESDAY CLOSED", (57, 489), (270, 32), latin, "en"),
        ("मंगळवार बंद", (58, 614), (259, 79), font_path, "mr"),
        ("EATING IN THE", (432, 120), (270, 43), latin, "en"),
        ("BAKERY", (477, 213), (183, 48), latin, "en"),
        ("COMPOUND IS", (433, 317), (267, 44), latin, "en"),
        ("NOT ALLOWED", (426, 428), (280, 55), latin, "en"),
    ):
        paint_label(notices, text, at, extent, family, language, dark)
    notices.save(layers / "tex" / NOTICES)


if __name__ == "__main__":
    paint_sign()

