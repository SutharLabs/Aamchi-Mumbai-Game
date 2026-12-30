"""The Cheap Jack shop row between Mota's and the green Hill Road hall."""

import math

import numpy as np


FRONT = ((8.38, -469.12), (9.47, -451.90))
DEPTH = 7.85
PLINTH = 0.16
FIRST_FLOOR = 3.25
EAVE = 5.74
RIDGE = 7.08


def collision_face_mask(points):
    """Identify the old fence drawn across the photo-visible storefronts."""
    x, y, z = np.moveaxis(points, -1, 0)
    offset = x - (7.445 + .086 * (z + 464.0))
    bounded = (offset > -.06) & (offset < .68) & (z > -468.95) & (z < -451.10)
    return bounded.all(axis=1) & (y.max(axis=1) > .20) & (y.max(axis=1) < 2.05)


def stock_face_mask(points, style):
    if style in {"mat_L2_iron", "mat_L2_wall_cream"}:
        return collision_face_mask(points)
    return np.zeros(len(points), dtype=bool)


def palette():
    from L2_facades import Bucket, M, WEA

    colors = {
        "wall": (.38, .228, .186), "mahogany": (.30, .175, .147), "wood": (.47, .282, .215),
        "fillet": (.69, .493, .295), "gold": (.81, .66, .42), "roof": (.34, .365, .385),
        "roof_dark": (.27, .299, .312), "blue": (.17, .32, .53), "glass": (.21, .265, .272),
        "poster": (.81, .76, .67), "yellow": (.77, .61, .25), "maroon": (.50, .196, .167),
        "shutter": (.43, .42, .39), "rib": (.52, .505, .467), "shadow": (.19, .144, .128),
        "white": (.88, .82, .72), "ink": (.29, .20, .177), "ink_blue": (.235, .29, .43),
        "teal": (.34, .48, .40), "red": (.68, .34, .26), "stone": (.57, .517, .445),
    }
    return {key: Bucket(f"V1_CheapJack_{key}", M(f"cheap_jack_{key}", tint, .84, **WEA))
            for key, tint in colors.items()}


def shutter(frame, mats, a, b):
    frame.box(mats["shutter"], a, b, PLINTH + .025, 2.64, -.025, .019)
    for index in range(28):
        y = PLINTH + .070 + .085 * index
        frame.box(mats["rib"], a + .045, b - .045, y, y + .018, .017, .041, faces="FT")
    frame.box(mats["roof_dark"], a + .07, b - .07, PLINTH + .052, PLINTH + .086, .036, .049)


def shop_shelves(frame, mats, a, b, floor, count, glass=False):
    # Shapes and colors suggest the crockery and boxed goods visible through the display.
    depth = .045 if glass else -.71
    frame.box(mats["shadow"], a, b, floor, floor + 1.30, depth - .30, depth)
    for row in range(3):
        y = floor + .06 + .39 * row
        frame.box(mats["wood"], a + .045, b - .045, y, y + .036, depth, depth + .08)
        for index in range(count):
            width = (b - a - .19) / count
            x = a + .085 + index * width
            tone = ("white", "yellow", "red", "teal", "poster", "blue")[(index * 2 + row) % 6]
            height = .095 + .026 * ((index + 2 * row) % 5)
            frame.box(mats[tone], x, x + width * .61, y + .038, y + .038 + height,
                      depth + .005, depth + .067)


def signboard(frame, mats, a, b, y, background, ink, label):
    from bandra_studio import write_sign

    frame.box(mats["mahogany"], a - .025, b + .025, y - .025, y + .525, .018, .105)
    frame.box(mats[background], a, b, y, y + .49, .096, .117)
    write_sign(frame, mats[ink], label, .5 * (a + b), y + .138, .124, b - a - .20, .21)


def ground_front(frame, span, mats, solid):
    offsets = [(span * a, span * b) for a, b in ((.015, .18), (.19, .37), (.38, .53), (.54, .73), (.74, .985))]
    labels = (("maroon", "white", "CHEAP JACK"), ("yellow", "ink", "CHEAP JACK"),
              ("poster", "ink_blue", "ANGELO OPTICIANS"), ("poster", "ink", "HIDDEN TREASURE"),
              ("maroon", "white", "SOMETHING SPECIAL"))
    for index, ((a, b), (panel, ink, name)) in enumerate(zip(offsets, labels, strict=True)):
        frame.box(mats["mahogany"], a - .09, a + .06, PLINTH, FIRST_FLOOR, -.10, .105)
        frame.box(solid, a - .09, a + .06, 0, FIRST_FLOOR, -.18, .038)
        signboard(frame, mats, a + .02, b - .02, 2.70, panel, ink, name)
        if index in (1, 2):
            shutter(frame, mats, a + .10, b - .095)
            frame.box(solid, a + .06, b - .053, PLINTH, 2.68, -.14, .02)
            continue
        depth = -1.02 if index == 0 else -1.41
        frame.box(mats["shadow"], a + .065, b - .045, PLINTH, 2.68, depth - .09, depth)
        frame.box(solid, a + .05, b - .040, PLINTH, 2.68, depth - .09, depth)
        frame.box(mats["wall"], a + .06, a + .14, PLINTH, 2.68, depth, .023)
        frame.box(mats["wall"], b - .14, b - .06, PLINTH, 2.68, depth, .023)
        left = b - min(1.30, (b - a) * .53)
        shop_shelves(frame, mats, left, b - .16, PLINTH + .23, 5)
        frame.box(solid, left, b - .16, PLINTH, PLINTH + 1.58, -.97, -.60)
    for a in (.08, span - .18):
        frame.box(mats["wall"], a, a + .11, PLINTH, FIRST_FLOOR, -.20, .079)
        frame.box(solid, a, a + .11, 0, FIRST_FLOOR, -.20, .065)
    frame.box(mats["mahogany"], .02, span - .02, 3.222, 3.33, -.09, .31)


def upper_front(frame, span, mats):
    from bandra_studio import write_sign

    fascia = span * .168
    frame.box(mats["mahogany"], .012, fascia + .055, 3.30, EAVE - .06, -.025, .095)
    frame.box(mats["maroon"], .23, fascia - .20, 4.00, 5.54, .085, .132)
    write_sign(frame, mats["white"], "CHEAP JACK", fascia * .50, 4.93, .139, fascia - .55, .32)
    write_sign(frame, mats["gold"], "GIFT COLLECTION", fascia * .50, 4.47, .139, fascia - .49, .18)
    pitch = (span - fascia - .18) / 9
    for index in range(9):
        a = fascia + index * pitch
        b = a + pitch
        frame.box(mats["mahogany"], a, a + .115, 3.33, EAVE - .13, -.035, .122)
        for row in range(13):
            y = 3.44 + row * .155
            x = a + .041 + .024 * (row % 2)
            frame.prism(mats["fillet"], ((x, y + .037), (x + .031, y + .077),
                                        (x + .063, y + .037), (x + .031, y)), .121, .142)
        if index in (0, 2, 4, 6, 8):
            paper = "yellow" if index == 4 else "poster"
            frame.box(mats["wood"], a + .13, b - .025, 3.56, 5.45, .025, .119)
            frame.quad(mats[paper], a + .20, b - .10, 3.64, 5.38, .122)
            label = ("NEW ARRIVALS", "PARTY GIFTS", "HOMEWARE", "GIFT IDEAS", "SMALL GIFTS")[index // 2]
            write_sign(frame, mats["ink"], label, .5 * (a + b) + .035, 4.99, .130, pitch - .30, .145)
            for row in range(4):
                y = 3.84 + .242 * row
                for column in range(3):
                    x = a + .28 + column * (pitch - .43) / 3
                    tint = ("teal", "red", "maroon", "blue", "gold")[(index + row + column) % 5]
                    frame.quad(mats[tint], x, x + .13 + .025 * (column % 2), y, y + .095, .125)
        else:
            shop_shelves(frame, mats, a + .13, b - .032, 3.68, 5, glass=True)
            for level in (3.58, 4.37, 5.44):
                frame.box(mats["wood"], a + .11, b - .02, level, level + .051, .114, .139)
            for u in (.15, .51, .91):
                x = a + u * pitch
                frame.box(mats["wood"], x, x + .033, 3.58, 5.49, .118, .147)
    for y, height, front in ((3.38, .07, .16), (3.46, .032, .123), (5.50, .065, .155), (5.60, .079, .22)):
        frame.box(mats["wood"], .015, span - .02, y, y + height, -.065, front)


def roof(frame, span, mats):
    a0, a1 = .015, span - .025
    p = frame.p
    front, ridge, back = .32, -3.43, -DEPTH - .13
    mats["roof_dark"].face((p(a0, EAVE, front), p(a1, EAVE, front), p(a1, RIDGE, ridge), p(a0, RIDGE, ridge)), (0, 0, 1))
    mats["roof"].face((p(a0, RIDGE, ridge), p(a1, RIDGE, ridge), p(a1, EAVE, back), p(a0, EAVE, back)), (0, 0, 1))
    rows = 12
    for row in range(rows):
        f0, f1 = row / rows, (row + 1.09) / rows
        z0, z1 = front + (ridge - front) * f0, front + (ridge - front) * f1
        y0, y1 = EAVE + (RIDGE - EAVE) * f0, EAVE + (RIDGE - EAVE) * f1
        mat = mats["roof" if row % 6 else "roof_dark"]
        for tile in range(36):
            a = a0 + (a1 - a0) * tile / 36
            b = a0 + (a1 - a0) * (tile + .985) / 36
            mat.face((p(a, y0 + .028, z0), p(b, y0 + .028, z0),
                      p(b, y1 + .013, z1), p(a, y1 + .013, z1)), (0, 0, 1))
    frame.box(mats["mahogany"], a0, a1, EAVE - .095, EAVE + .035, .285, .348)
    frame.box(mats["roof_dark"], .03, span - .035, RIDGE - .029, RIDGE + .065, ridge - .083, ridge + .083)
    # A small secured sheet at the eastern gable covers the wrinkled roof corner.
    mats["blue"].face((p(.12, EAVE + .065, .36), p(2.60, EAVE + .07, .35),
                       p(2.53, 6.09, -.68), p(.18, 6.23, -1.19)), (0, 0, 1))


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame

    start, end = FRONT
    span = math.dist(start, end)
    tangent = tuple((b - a) / span for a, b in zip(start, end, strict=True))
    frame = Frame(start, tangent, (-tangent[1], tangent[0]))
    mats = palette()
    solid = Bucket("V1_CheapJack_collision", mats["wall"].mat)
    frame.box(mats["stone"], 0, span, .015, PLINTH, -DEPTH, .035)
    frame.box(solid, 0, span, .015, PLINTH, -DEPTH, .035)
    frame.box(mats["wall"], 0, span, PLINTH, EAVE, -DEPTH, -DEPTH + .13, faces="FKLRTB")
    frame.box(solid, 0, span, PLINTH, EAVE, -DEPTH, -DEPTH + .13)
    for a, b in ((0, .16), (span - .16, span)):
        frame.box(mats["wall"], a, b, PLINTH, EAVE, -DEPTH, 0, faces="FKLRTB")
        frame.box(solid, a, b, PLINTH, EAVE, -DEPTH, 0)
    frame.box(mats["wall"], 0, span, FIRST_FLOOR, EAVE, -.42, -.032, faces="FKLRTB")
    frame.box(solid, 0, span, FIRST_FLOOR, EAVE, -.42, -.032)
    ground_front(frame, span, mats, solid)
    upper_front(frame, span, mats)
    roof(frame, span, mats)

    probe = np.array([[x, -y] for x, y, height in solid.v if height < 4.5])
    if keep_out.mask(probe).any():
        raise ValueError("Cheap Jack collision intersects the Hill Road travel lane.")
    targets = []
    for bucket in (*mats.values(), solid):
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            obj["bandra_section"] = "collision" if bucket is solid else "architecture"
            obj["bandra_collision"] = bucket is solid
            targets.append(obj)
    return targets
