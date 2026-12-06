"""The photographed dining room behind Wanton House's street entrance.

The August 2026 shelf view and September 2024 aisle view guide the seating,
recesses and woodwork. All drawings and materials are original meshes or reuse
the project's credited textures. Room dimensions are inferred within the
existing building footprint.
"""

import math

from L2_facades import Bucket, Frame, M, clip_rect


LEFT = 3.92
RIGHT = 8.28
FRONT = -0.43
BACK = -9.71
FLOOR = 0.045
CEILING = 2.88
CROSS_BEAMS = (-2.68, -5.46, -8.13)
SCONCE_STATIONS = (-1.90, -4.18, -6.67, -8.55)
MATERIALS = {
    "plaster": ((0.91, 0.84, 0.71), 0.92, {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png",
                                             "normal_strength": 0.82}),
    "brick_light": ((0.78, 0.685, 0.549), 0.94, {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png",
                                                 "normal_strength": 0.54}),
    "brick_warm": ((0.673, 0.545, 0.412), 0.92, {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png",
                                                 "normal_strength": 0.52}),
    "mortar": ((0.483, 0.405, 0.323), 0.95, {}),
    "timber": ((0.44, 0.291, 0.176), 0.57, {"tex": "timber.jpg"}),
    "timber_dark": ((0.298, 0.201, 0.129), 0.78, {"tex": "timber.jpg"}),
    "timber_red": ((0.57, 0.343, 0.194), 0.54, {"tex": "timber.jpg"}),
    "black": ((0.105, 0.09, 0.075), 0.71, {}),
    "ivory": ((0.866, 0.823, 0.698), 0.73, {"tex": "gen_L2_plaster_soft.png"}),
    "chair_fabric": ((0.643, 0.566, 0.445), 0.9, {}),
    "chestnut": ((0.58, 0.342, 0.236), 0.81, {}),
    "rust_fabric": ((0.638, 0.405, 0.271), 0.83, {}),
    "floor_light": ((0.673, 0.631, 0.554), 0.79, {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png",
                                                  "normal_strength": 0.17}),
    "floor_dark": ((0.58, 0.453, 0.359), 0.81, {"tex": "gen_L2_plaster_soft.png", "normal": "plaster_normal.png",
                                                "normal_strength": 0.17}),
    "brass": ((0.55, 0.381, 0.181), 0.56, {"metal": 0.48}),
    "lamp": ((0.98, 0.69, 0.27), 0.45, {"emit": (1.0, 0.59, 0.22), "emit_strength": 2.7}),
    "light_pin": ((0.895, 0.839, 0.68), 0.48, {"emit": (0.98, 0.90, 0.73), "emit_strength": 1.6}),
    "glassware": ((0.86, 0.89, 0.85), 0.15, {"alpha": 0.20}),
    "cutlery": ((0.64, 0.62, 0.55), 0.32, {"metal": 0.68}),
    "tv": ((0.112, 0.153, 0.196), 0.20, {"metal": 0.32}),
    "art_blue": ((0.192, 0.286, 0.386), 0.73, {}),
    "art_paper": ((0.782, 0.703, 0.541), 0.8, {}),
    "art_green": ((0.358, 0.433, 0.293), 0.73, {}),
}


def along_wall(frontage, at, toward_room):
    x, neg_z, _ = frontage.p(at, 0.0, 0.0)
    return Frame((x, -neg_z), tuple(-v for v in frontage.n),
                 tuple(toward_room * v for v in frontage.t))


def floor(frontage, buckets):
    cuts = (LEFT, RIGHT, BACK, 0.19)
    frontage.box(buckets["mortar"], LEFT, RIGHT, 0.010, FLOOR, BACK, 0.19, "FLRTBK")
    step = 0.278
    half_gap = 0.004
    for i in range(-20, 25):
        for j in range(-20, 25):
            a, d = 6.07 + step * (i - j), -4.48 + step * (i + j)
            reach = step - half_gap
            shape = clip_rect([(a - reach, d), (a, d - reach), (a + reach, d), (a, d + reach)], *cuts)
            if shape:
                material = buckets["floor_light" if (i + j) % 2 else "floor_dark"]
                material.face([frontage.p(x, FLOOR + 0.004, z) for x, z in shape], (0, 0, 1))


def lathe(frame, material, a, d, profile, sides=10):
    spokes = [(math.cos(i * math.tau / sides), math.sin(i * math.tau / sides))
              for i in range(sides)]
    rings = [[frame.p(a + x * radius, y, d + z * radius) for x, z in spokes] for y, radius in profile]
    material.face(rings[0], (0, 0, -1))
    material.face(rings[-1], (0, 0, 1))
    for lower, upper in zip(rings, rings[1:]):
        for i, (x, z) in enumerate(spokes):
            j = (i + 1) % sides
            normal = tuple(x * tangent + z * outward for tangent, outward in zip(frame.tb, frame.nb))
            material.face([lower[i], lower[j], upper[j], upper[i]], normal)


def picture(frame, buckets, at, height, width, depth, index):
    tall = width * (0.73 if index % 2 else 0.86)
    a, b = at - width / 2, at + width / 2
    frame.box(buckets["timber_dark"], a, b, height, height + tall, depth - 0.02, depth + 0.025, "FLRTBK")
    frame.quad(buckets["art_paper"], a + 0.018, b - 0.018, height + 0.017, height + tall - 0.017, depth + 0.026)
    print_finish = buckets[("art_blue", "art_green", "timber_red")[index % 3]]
    frame.quad(print_finish, a + 0.039, b - 0.039, height + 0.039, height + tall - 0.039, depth + 0.027)
    for offset in (-0.18, 0.05, 0.22):
        x = at + width * offset
        h = height + tall * (0.36 + 0.16 * abs(offset))
        frame.prism(buckets["art_paper"], [(x - 0.032, height + 0.046), (x + 0.044, height + 0.046),
                                          (x + 0.012, h)], depth + 0.026, depth + 0.030)


def carved_window_panel(frame, buckets, at):
    timber, trim = buckets["timber_dark"], buckets["timber"]
    low, spring = 1.11, 2.03
    crown = [(at + .49 * math.cos(step * math.pi / 12), spring + .399 * math.sin(step * math.pi / 12))
             for step in range(13)]
    frame.prism(timber, [(at - .49, low), (at + .49, low), *crown], .017, .059)
    frame.box(trim, at - .49, at + .49, low - .015, low + .052, .045, .101, "FLRTBK")
    frame.box(trim, at - .47, at + .47, spring - .021, spring + .026, .046, .096, "FLRTBK")
    for column in (-.25, 0.0, .25):
        x = at + column
        frame.box(trim, x - .016, x + .017, low + .053, spring - .025, .054, .082, "FLRTBK")
    for offset in (.28, .70, 1.05, 1.56, 2.11, 2.44, 2.86):
        x, y = at + .455 * math.cos(offset), spring + .370 * math.sin(offset)
        frame.prism(trim, [(at - .013, spring), (at + .015, spring), (x + .015, y), (x - .014, y)],
                    .060, .081)


def arch(frame, buckets, at, recess_width, began, spring, rise, wall):
    half = recess_width / 2
    start, end = at - half, at + half
    plaster = buckets["plaster"]
    frame.box(plaster, start, end, FLOOR, began, -0.29, 0.0, "FLRTBK")
    frame.box(plaster, wall[0], start, FLOOR, CEILING, -0.29, 0.0, "FLRTBK")
    frame.box(plaster, end, wall[1], FLOOR, CEILING, -0.29, 0.0, "FLRTBK")
    frame.box(plaster, start, end, began, spring + rise, -0.30, -0.273, "FLRTBK")
    crown = [(at + half * math.cos(math.pi * step / 14), spring + rise * math.sin(math.pi * step / 14))
             for step in range(15)]
    for (a, y), (b, z) in zip(crown, crown[1:]):
        plaster.face([frame.p(b, z, 0.0), frame.p(a, y, 0.0), frame.p(a, CEILING, 0.0),
                      frame.p(b, CEILING, 0.0)], frame.nb)
        plaster.face([frame.p(a, y, 0.0), frame.p(b, z, 0.0), frame.p(b, z, -0.273),
                      frame.p(a, y, -0.273)], (0, 0, -1))
    for h, trim in ((began + 0.06, 0.025), (1.60, 0.035), (2.01, 0.045)):
        frame.box(buckets["timber"], start + trim, end - trim, h - 0.037, h,
                  -0.273, 0.025, "FLRTBK")
        for index, bias in enumerate((-0.49, 0.0, 0.46)):
            picture(frame, buckets, at + bias, h, 0.22 + 0.03 * index, -0.166, index + int(h * 3))


def brickwork(frame, buckets, start, end, bottom, top, salt):
    row_height, unit_width = 0.081, 0.225
    for row in range(math.floor((top - bottom) / row_height)):
        lower = bottom + row * row_height
        amount = int((end - start) / unit_width)
        for column in range(-1, amount + 1):
            mark = (row * 11 + column * 13 + salt) % 31
            if mark < 3 or ((row < 2 or row > 8) and mark < 12):
                continue
            a0 = start + (column + (0.5 if row % 2 else 0.0)) * unit_width
            lo, hi = max(start, a0 + 0.006), min(end, a0 + unit_width - 0.006)
            if hi - lo >= 0.034:
                bucket = buckets["brick_warm" if mark % 5 == 0 else "brick_light"]
                frame.box(bucket, lo, hi, lower + 0.004, lower + row_height - 0.006,
                          0.0005, 0.012 + (mark % 3) * 0.004, "FLRT")


def turned_chair(frame, buckets, a, d):
    ivory = buckets["ivory"]
    # Seats run beside the aisle with the decorated backs facing the door.
    for x in (a - 0.16, a + 0.16):
        neck = ((0.050, 0.018), (0.080, 0.022), (0.14, 0.015), (0.26, 0.020), (0.33, 0.016),
                (0.355, 0.025), (0.382, 0.019), (0.405, 0.026), (0.48, 0.019))
        lathe(frame, ivory, x, d - 0.156, neck, 8)
        crown = (*neck, (0.55, 0.022), (0.59, 0.031), (0.63, 0.022), (0.90, 0.024),
                 (0.93, 0.035), (0.96, 0.022), (0.981, 0.036), (1.015, 0.031), (1.033, 0.008))
        lathe(frame, ivory, x, d + 0.157, crown, 8)
    frame.box(ivory, a - 0.168, a + 0.168, 0.455, 0.506, d - 0.16, d + 0.16, "FLRTBK")
    frame.box(buckets["chair_fabric"], a - 0.16, a + 0.16, 0.504, 0.540,
              d - 0.157, d + 0.157, "FLRTBK")
    for y in (0.56, 0.88):
        frame.box(ivory, a - 0.16, a + 0.16, y, y + 0.042, d + 0.147, d + 0.175, "FLRTBK")
    frame.box(buckets["chair_fabric"], a - 0.14, a + 0.14, 0.600, 0.881,
              d + 0.148, d + 0.164, "FLRTBK")


def banquet_table(frontage, buckets, a, d, width, depth):
    surface = buckets["timber_red"]
    black = buckets["black"]
    lathe(frontage, black, a, d, ((0.050, .19), (0.083, .19), (0.115, .093), (0.23, .067),
                                  (0.30, .083), (0.57, .061), (0.70, .089), (0.752, .135)), 12)
    x, z, chamfer = width / 2, depth / 2, 0.068
    rim = [(a - x, d - z + chamfer), (a - x + chamfer, d - z), (a + x - chamfer, d - z),
           (a + x, d - z + chamfer), (a + x, d + z - chamfer), (a + x - chamfer, d + z),
           (a - x + chamfer, d + z), (a - x, d + z - chamfer)]
    surface.face([frontage.p(i, .783, j) for i, j in rim], (0, 0, 1))
    for (i, j), (k, m) in zip(rim, rim[1:] + rim[:1]):
        du, dv = k - i, m - j
        normal = tuple(du * n - dv * t for n, t in zip(frontage.nb, frontage.tb))
        surface.face([frontage.p(i, .738, j), frontage.p(k, .738, m), frontage.p(k, .783, m),
                      frontage.p(i, .783, j)], normal)
    for z_offset in (-depth * 0.25, depth * 0.25):
        lathe(frontage, black, a + .13, d + z_offset, ((.784, .075), (.798, .105), (.811, .113)), 12)
        cup_a, cup_d = a - .16, d + z_offset
        glass = buckets["glassware"]
        lathe(frontage, glass, cup_a, cup_d,
              ((.785, .023), (.792, .025), (.839, .028), (.880, .034), (.885, .034)), 16)
        lathe(frontage, glass, cup_a, cup_d, ((.881, .031), (.885, .032)), 16)
        spoon_a = a + .245
        flatware = buckets["cutlery"]
        frontage.box(flatware, spoon_a - .005, spoon_a + .005, .785, .789,
                     cup_d - .078, cup_d + .030, "FLRTBK")
        lathe(frontage, flatware, spoon_a, cup_d + .041,
              ((.785, .011), (.791, .017), (.792, .014)), 10)
    frontage.box(black, a - .075, a + .075, .785, .859, d - .08, d + .08, "FLRTBK")
    hand = buckets["art_paper"]
    for index in range(4):
        fold = d - .051 + .026 * index
        frontage.box(hand, a - .054, a + .047, .84, .909 + .012 * (index % 2),
                     fold, fold + .012, "FLRTBK")


def booth(frame, buckets, low, high, d, toward):
    start, end = sorted((d, d + toward * .48))
    frame.box(buckets["timber_dark"], low, high, 0.052, 0.36, start, end, "FLRTBK")
    frame.box(buckets["chestnut"], low - .012, high + .012, .341, .465, start, end, "FLRTBK")
    frame.box(buckets["rust_fabric"], low + .018, high - .018, .425, .483, start + .021, end - .026, "FLRTBK")
    rear, forward = sorted((d - toward * .08, d + toward * .13))
    frame.box(buckets["chestnut"], low, high, .43, 1.09, rear, forward, "FLRTBK")
    frame.box(buckets["rust_fabric"], low + .023, high - .023, 1.066, 1.117, rear + .013,
              forward - .012, "FLRTBK")


def seating(frontage, buckets):
    for d in (-2.60, -4.78, -6.96):
        booth(frontage, buckets, 6.75, RIGHT - .055, d - .79, 1)
        booth(frontage, buckets, 6.75, RIGHT - .055, d + .79, -1)
        banquet_table(frontage, buckets, 7.45, d, 1.14, .62)
    # A long wall bench opposite the three separate booth pairs.
    for d in (-2.18, -4.31, -6.45, -7.55):
        lo, hi = d - .51, d + .51
        frontage.box(buckets["timber_dark"], LEFT + .018, LEFT + .59, .053, .355, lo, hi, "FLRTBK")
        frontage.box(buckets["rust_fabric"], LEFT + .018, LEFT + .62, .340, .472, lo, hi, "FLRTBK")
        frontage.box(buckets["chestnut"], LEFT + .015, LEFT + .185, .438, 1.02, lo, hi, "FLRTBK")
    for d in (-2.18, -4.31, -6.45):
        banquet_table(frontage, buckets, 4.90, d, .69, .91)
        turned_chair(frontage, buckets, 5.39, d - .238)
        turned_chair(frontage, buckets, 5.39, d + .235)


def corner_bracket(frontage, buckets, a, d, inward):
    beam_height = 2.64
    curve = [(a + inward * (.062 + .555 * (1 - math.cos(i * math.pi / 20))),
              beam_height - .615 * (1 - math.sin(i * math.pi / 20))) for i in range(11)]
    body = [(a, 2.008), (a, beam_height), (a + inward * .65, beam_height), *reversed(curve)]
    frontage.prism(buckets["timber_dark"], body, d - .062, d + .062)
    trim = buckets["timber_red"]
    for (x, y), (u, v) in zip(curve, curve[1:]):
        frontage.prism(trim, [(x, y), (u, v), (u - .032 * inward, v + .019), (x - .032 * inward, y + .019)],
                        d + .064, d + .071)
    for at, h, r in ((a + inward * .13, 2.41, .073), (a + inward * .29, 2.53, .069),
                     (a + inward * .093, 2.25, .031)):
        for petal in range(6):
            angle = petal * math.tau / 6
            leaf = [(at + dx, h + dy) for dx, dy in ((0, 0),
                     (r * (math.cos(angle) - .18 * math.sin(angle)), r * (math.sin(angle) + .18 * math.cos(angle))),
                     (r * math.cos(angle) * 1.18, r * math.sin(angle) * 1.18),
                     (r * (math.cos(angle) + .18 * math.sin(angle)), r * (math.sin(angle) - .18 * math.cos(angle))))]
            frontage.prism(trim, leaf, d + .068, d + .073)


def ceiling(frontage, buckets):
    frontage.box(buckets["plaster"], LEFT, RIGHT, CEILING - .025, CEILING,
                 BACK, FRONT, "FLRTBK")
    for index in range(25):
        start = LEFT + .077 + .168 * index
        bucket = buckets["timber_red" if index % 6 == 0 else "timber_dark"]
        frontage.box(bucket, start, start + .110, CEILING - .11, CEILING - .02,
                     BACK + .07, FRONT - .045, "FLRTBK")
    for d in CROSS_BEAMS:
        frontage.box(buckets["plaster"], LEFT, RIGHT, 2.63, 2.878, d - .11, d + .11, "FLRTBK")
        for a, inward in ((LEFT + .024, 1), (RIGHT - .028, -1)):
            corner_bracket(frontage, buckets, a, d, inward)
        for a in (4.99, 7.22):
            lathe(frontage, buckets["black"], a, d, ((2.58, .034), (2.64, .042)), 8)
            lathe(frontage, buckets["light_pin"], a, d, ((2.568, .026), (2.58, .026)), 8)


def sconces(frame, buckets):
    bronze = buckets["brass"]
    for d in SCONCE_STATIONS:
        run = -d
        frame.box(bronze, run - .045, run + .045, 1.89, 2.09, .002, .044, "FLRTBK")
        for y in (1.918, 2.04):
            frame.box(bronze, run - .018, run + .018, y, y + .029, .04, .128, "FLRTBK")
        lathe(frame, bronze, run, .153, ((1.827, .026), (1.855, .052), (1.881, .057)), 10)
        lathe(frame, buckets["lamp"], run, .153,
              ((1.873, .028), (1.895, .061), (1.934, .077), (1.989, .073), (2.026, .053),
               (2.047, .023)), 12)


def service_wall(frontage, buckets):
    timber, rich = buckets["timber_dark"], buckets["timber_red"]
    frontage.box(rich, LEFT, RIGHT, 2.30, CEILING - .06, BACK + .115, BACK + .176, "FLRTBK")
    for lo, hi in ((4.12, 5.30), (6.82, 8.06)):
        frontage.box(timber, lo, hi, .047, 2.27, BACK + .116, BACK + .167, "FLRTBK")
        for a in (lo - .045, hi + .012):
            frontage.box(rich, a, a + .064, .047, 2.36, BACK + .154, BACK + .248, "FLRTBK")
        roof = [(lo, 2.09), (lo + .14, 2.23), (lo + .28, 2.30), (hi - .26, 2.30),
                (hi - .11, 2.20), (hi, 2.09)]
        frontage.prism(rich, [*roof, (hi, 2.34), (lo, 2.34)], BACK + .163, BACK + .22)
        for index in range(7):
            a = lo + .13 + .145 * index
            down = 1.24 + .095 * ((index * 3) % 6)
            frontage.box(buckets["brass"], a - .007, a + .007, down, 2.12,
                         BACK + .20, BACK + .212, "FLRTBK")
            lathe(frontage, buckets["brass"], a, BACK + .213, ((down - .08, .010),
                  (down - .05, .032), (down + .012, .022), (down + .049, .005)), 8)
    frontage.box(timber, 4.08, 5.42, .050, 1.01, -9.46, -8.72, "FLRTBK")
    frontage.box(rich, 4.04, 5.46, 1.00, 1.057, -9.46, -8.67, "FLRTBK")
    for a in (4.36, 4.67, 4.97, 5.21):
        lathe(frontage, buckets["brass"], a, -9.11,
              ((1.056, .036), (1.11, .047), (1.31, .045), (1.34, .022)), 10)
    frontage.box(buckets["black"], 5.43, 6.78, 2.18, 2.85, BACK + .184, BACK + .26, "FLRTBK")
    frontage.quad(buckets["tv"], 5.46, 6.75, 2.213, 2.817, BACK + .262)
    frontage.box(buckets["black"], 6.027, 6.080, 2.196, 2.21, BACK + .259, BACK + .269, "FLRTBK")


def flanking_bays(frontage, buckets, limits):
    # Shallow waiting niches close the rest of the lower façade around the
    # narrower restaurant. Their partitions stand behind the display windows.
    for start, end in ((limits[0], LEFT), (RIGHT, limits[1])):
        frontage.box(buckets["plaster"], start, end, FLOOR, CEILING, -1.36, -1.25, "FLRTBK")
        frontage.box(buckets["mortar"], start, end, .01, FLOOR, -1.28, -.29, "FLRTBK")
        if end - start >= .27:
            frontage.box(buckets["timber_red"], start + .095, end - .10, .33, .427,
                         -1.23, -.91, "FLRTBK")
            frontage.box(buckets["timber_dark"], start + .12, end - .135, .05, .34,
                         -1.23, -1.009, "FLRTBK")


def build(collection, frontage, way_id, bay_limits=(.43, 10.43)):
    buckets = {name: Bucket(f"V1_Wanton_Interior_{name}", M(f"wanton_interior_{name}", color, roughness, **options),
                            uv=1.25 if name in {"plaster", "brick_light", "brick_warm"} else 1.95)
               for name, (color, roughness, options) in MATERIALS.items()}
    buckets["glassware"].mat.surface_render_method = "BLENDED"
    buckets["glassware"].mat.use_backface_culling = False
    floor(frontage, buckets)
    flanking_bays(frontage, buckets, bay_limits)
    left_wall = along_wall(frontage, LEFT, 1)
    right_wall = along_wall(frontage, RIGHT, -1)
    arch(left_wall, buckets, 4.23, 1.62, 1.095, 1.993, .643, (-FRONT, -BACK))
    plaster = buckets["plaster"]
    right_wall.box(plaster, -FRONT, -BACK, FLOOR, CEILING, -.26, .0, "FLRTBK")
    frontage.box(plaster, LEFT - .015, RIGHT + .015, FLOOR, CEILING,
                 BACK, BACK + .12, "FLRTBK")
    for wall, ranges in ((left_wall, ((1.15, 2.88), (5.17, 6.76), (7.82, 9.14))),
                          (right_wall, ((1.09, 2.46), (4.02, 5.78), (7.36, 8.89)))):
        for index, (a, b) in enumerate(ranges):
            brickwork(wall, buckets, a, b, 1.03 + .11 * index, 2.39 + .04 * index, index * 19)
        sconces(wall, buckets)
    carved_window_panel(right_wall, buckets, 3.38)
    for index, station in enumerate((5.74, 7.63)):
        picture(right_wall, buckets, station, 1.626, .53, .032, index + 6)
    seating(frontage, buckets)
    ceiling(frontage, buckets)
    service_wall(frontage, buckets)
    solids = {"mortar", "plaster", "timber_dark", "chestnut", "rust_fabric", "timber_red", "timber", "ivory", "black"}
    objects = []
    for name, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            if name in solids:
                obj["osm_way"] = way_id
            objects.append(obj)
    return objects
