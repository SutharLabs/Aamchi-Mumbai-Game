"""The corner of the first public room at Yacht, interpreted from listing photos."""

import math

from bandra_studio import write_sign
from L2_facades import Bucket, M


ROOM_LIMITS = (18.23, 21.81, -3.30, 0.665)
ROOM_FLOOR = 0.324
THRESHOLD_SEAM = 0.68


def build_room(frame):
    a, b, rear, threshold = ROOM_LIMITS
    floor, ceiling = ROOM_FLOOR, 2.53
    colors = {
        "room_shell": ((0.68, 0.60, 0.46), 0.93),
        "wainscot": ((0.59, 0.535, 0.44), 0.55),
        "dark_metal": ((0.15, 0.139, 0.124), 0.48),
        "silver_rail": ((0.47, 0.455, 0.41), 0.39),
        "gold_vinyl": ((0.79, 0.61, 0.19), 0.63),
        "blue_vinyl": ((0.14, 0.18, 0.24), 0.61),
        "table_edges": ((0.35, 0.275, 0.211), 0.67),
        "cold_blue": ((0.094, 0.27, 0.46), 0.49),
        "cooler_glass": ((0.194, 0.343, 0.39), 0.37),
        "cream": ((0.87, 0.83, 0.70), 0.78),
        "entry_dark": ((0.14, 0.158, 0.158), 0.67),
        "entry_pale": ((0.405, 0.422, 0.405), 0.62),
        "entry_mat": ((0.157, 0.236, 0.125), 0.97),
    }
    buckets = {part: Bucket(f"YachtInterior_{part}", M(f"yacht_interior_{part}", *finish))
               for part, finish in colors.items()}
    buckets["laminate"] = Bucket("YachtInterior_Tabletops",
                                 M("yacht_interior_laminate", (.66, .57, .46), 0.53,
                                   tex="timber.jpg"), uv=0.96)
    buckets["plaster"] = Bucket("YachtInterior_Plaster",
                                M("yacht_interior_plaster", (.72, .664, .58), .92,
                                  tex="weathered_paint.jpg", normal="plaster_normal.png",
                                  normal_strength=.16), uv=1.45)
    for index, shade in enumerate((0.42, 0.47, 0.52)):
        buckets[f"timber_{index}"] = Bucket(f"YachtInterior_Timber_{index}",
                                            M(f"yacht_interior_timber_{index}", (shade, shade * .79, shade * .58), 0.71,
                                              tex="timber.jpg"), uv=1.65)
    glow = Bucket("YachtInterior_Lights", M("yacht_interior_glow", (0.86, 0.79, 0.55), 0.6,
                                           emit=(1.0, 0.87, 0.66), emit_strength=2.8))
    buckets["fixtures"] = glow

    # Continuous collidable slab, side returns, ceiling and concealed backing.
    shell, trim = buckets["room_shell"], buckets["wainscot"]
    frame.box(shell, a, b, floor - 0.12, floor, rear, THRESHOLD_SEAM, "FLRTBK")
    frame.box(shell, a, b, floor, ceiling, rear - 0.13, rear, "FLRTBK")
    frame.box(shell, a, b, ceiling, ceiling + 0.12, rear, threshold, "FLRTBK")
    frame.box(shell, a - 0.095, a, floor, ceiling, rear, threshold, "FLRTBK")
    frame.box(shell, b, b + 0.085, floor, ceiling, rear, threshold, "FLRTBK")
    plaster = buckets["plaster"]
    frame.quad(plaster, a + .004, b - .004, 1.12, ceiling, rear + .004)
    frame.box(plaster, a + .002, a + .004, 1.12, ceiling, rear, threshold, "R")
    frame.box(plaster, b - .004, b - .002, 1.12, ceiling, rear, threshold, "L")
    frame.box(trim, a + 0.003, b - 0.003, floor, 1.10, rear + 0.004, rear + 0.044, "FLRTBK")
    frame.box(trim, a, a + 0.043, floor, 1.10, rear, threshold, "FLRTBK")
    frame.box(trim, b - 0.043, b, floor, 1.10, rear, threshold, "FLRTBK")
    frame.box(buckets["cream"], a + 0.02, b - 0.02, 1.10, 1.137, rear, rear + 0.048, "FLRTB")
    for x in (a, b - 0.045):
        frame.box(buckets["cream"], x, x + 0.045, 1.10, 1.137, rear, threshold, "FLRTB")
    for y in (0.53, 0.81):
        frame.quad(plaster, a + .044, b - .044, y, y + .004, rear + .045)
        frame.box(plaster, a + .043, a + .046, y, y + .004, rear + .045, threshold, "R")
        frame.box(plaster, b - .046, b - .043, y, y + .004, rear + .045, threshold, "L")

    # A small checker-tile vestibule gives way to the warm floor and wood ceiling.
    for i in range(12):
        x0 = a + i * (b - a) / 12
        x1 = a + (i + 1) * (b - a) / 12
        for j in range(3):
            low = -0.18 + j * 0.28
            frame.box(buckets["entry_pale" if (i + j) % 2 else "entry_dark"],
                      x0 + 0.002, x1 - 0.002, floor, floor + 0.004, low, low + .277, "T")
        for j in range(5):
            low = rear + j * (3.12 / 5)
            frame.box(buckets[f"timber_{(i + j) % 3}"], x0 + 0.002, x1 - 0.002,
                      floor, floor + 0.004, low + .004, low + 3.12 / 5 - 0.002, "T")
        frame.box(buckets[f"timber_{i % 3}"], x0 + .004, x1 - .004, ceiling - 0.021, ceiling,
                  rear, threshold, "B")
    frame.box(buckets["entry_mat"], 20.16, 21.27, floor + .005, floor + .011, .16, .584, "FLRTBK")
    for d in (-0.68, -2.02):
        frame.box(buckets["cream"], 19.58, 19.86, ceiling - 0.058, ceiling - 0.015, d - .13, d + .13, "FLRTBK")
        frame.box(glow, 19.63, 19.81, ceiling - 0.065, ceiling - 0.055, d - .085, d + .085, "B")

    # Two close-set tables and brass-capped dark rails match the visible seats.
    metal, cap = buckets["dark_metal"], buckets["silver_rail"]
    for table, d in enumerate((-1.15, -2.37)):
        frame.box(buckets["table_edges"], 18.51, 19.68, 1.046, 1.091, d - .30, d + .30, "FLRTBK")
        frame.box(buckets["laminate"], 18.513, 19.677, 1.087, 1.094, d - .297, d + .297, "FLRTBK")
        frame.box(metal, 19.04, 19.10, floor, 1.046, d - .027, d + .027, "FLRTBK")
        frame.box(metal, 18.78, 19.36, floor, floor + .032, d - .030, d + .030, "FLRTB")
        frame.box(buckets["cream"], 18.91, 19.01, 1.095, 1.168, d - .059, d + .047, "FLRTBK")
        for side, seat in ((-1, d - .49), (1, d + .49)):
            back = seat + side * 0.18
            vinyl = buckets["gold_vinyl" if (table + side) % 2 else "blue_vinyl"]
            frame.box(metal, 18.44, 19.63, floor + .391, floor + .443, seat - .194, seat + .195, "FLRTBK")
            frame.box(vinyl, 18.486, 19.59, floor + .44, floor + .496, seat - .153, seat + .153, "FLRTBK")
            frame.box(vinyl, 18.49, 19.59, floor + .547, floor + .860, back - .030, back + .032, "FLRTBK")
            frame.box(cap, 18.461, 19.62, floor + .872, floor + .923, back - .031, back + .033, "FLRTBK")
            for x in (18.45, 19.606):
                frame.box(metal, x, x + .028, floor, floor + .895, back - .027, back + .029, "FLRTBK")
                frame.box(metal, x, x + .028, floor, floor + .465, seat - side * .16 - .014,
                          seat - side * .16 + .014, "FLRTBK")

    # The public window views look into a blue upright drinks refrigerator.
    frame.box(buckets["cold_blue"], 20.91, 21.52, floor, 2.18, rear + .075, rear + .53, "FLRTBK")
    frame.quad(buckets["cooler_glass"], 20.973, 21.461, .63, 1.88, rear + .534)
    frame.quad(glow, 21.414, 21.432, .70, 1.81, rear + .538)
    write_sign(frame, buckets["cream"], "PEPSI", 21.20, 1.98, rear + .537, .42, .10)
    for row in range(4):
        y = .682 + row * .265
        frame.quad(cap, 20.992, 21.42, y - .03, y, rear + .538)
        for j in range(7):
            x = 21.0 + j * .058
            color = (buckets["cold_blue"], buckets["cream"], buckets["gold_vinyl"])[(row * 2 + j) % 3]
            frame.quad(color, x, x + .025, y, y + .113, rear + .539)
    frame.box(cap, 21.435, 21.459, 1.13, 1.38, rear + .533, rear + .565, "FLRTBK")

    fan_x, fan_y, fan_d = 20.22, 2.075, rear + .205
    fan = lambda r, theta: frame.p(fan_x + r * math.cos(theta), fan_y + r * math.sin(theta), fan_d)
    for i in range(24):
        start, end = i * math.tau / 24, (i + 1) * math.tau / 24
        metal.face([fan(.176, start), fan(.176, end), fan(.191, end), fan(.191, start)], frame.nb)
        if i % 2 == 0:
            cap.face([fan(.025, start), fan(.177, start), fan(.177, start + .025), fan(.025, start + .025)], frame.nb)
        if i % 8 == 0:
            metal.face([fan(.019, start), fan(.129, start + .24), fan(.148, start + .51), fan(.052, start + .85)], frame.nb)
    return buckets
