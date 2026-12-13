"""The photographed red cabinet beside Carmel's Hill Road compound wall."""

import random

from mathutils import Matrix

from L2_facades import Bucket, Frame, M
from bandra_studio import write_sign


STATION = -7.43
PLINTH_WIDTH = 1.08
PLINTH_DEPTH = (0.052, 0.414)
PAVING_HEIGHT = 0.012
DESIGN_FOOTING_HEIGHT = 0.143
REFERENCE_NUMBER = "09051827"

MATERIALS = {
    "body": ((0.654, 0.063, 0.049), 0.79, {"tex": "weathered_paint.jpg", "metal": 0.12}),
    "door": ((0.704, 0.077, 0.056), 0.74, {"tex": "weathered_paint.jpg", "metal": 0.14}),
    "edge": ((0.442, 0.091, 0.060), 0.71, {"metal": 0.21}),
    "stripe": ((0.939, 0.581, 0.139), 0.73, {}),
    "iron": ((0.184, 0.152, 0.127), 0.55, {"metal": 0.42}),
    "stone": ((0.335, 0.318, 0.270), 0.93, {"tex": "weathered_paint.jpg"}),
    "letter": ((0.893, 0.855, 0.751), 0.72, {}),
    "paper": ((0.661, 0.524, 0.351), 0.87, {}),
}


def roof(frame, bucket, lo, hi, rear, front):
    back_y, face_y, thickness = 2.192, 2.159, 0.048
    rim = [frame.p(lo, back_y, rear), frame.p(hi, back_y, rear),
           frame.p(hi, face_y, front), frame.p(lo, face_y, front)]
    underside = [(x, y, z - thickness) for x, y, z in rim]
    bucket.face(rim, (0, 0, 1))
    bucket.face(underside, (0, 0, -1))
    directions = (tuple(-n for n in frame.nb), frame.tb, frame.nb, tuple(-t for t in frame.tb))
    for i, normal in enumerate(directions):
        j = (i + 1) % 4
        bucket.face([rim[i], rim[j], underside[j], underside[i]], normal)


def rounded_panel(frame, bucket, left, right, low, high, rear, front):
    edge = 0.012
    outline = [(left + edge, low), (right - edge, low), (right, low + edge), (right, high - edge),
               (right - edge, high), (left + edge, high), (left, high - edge), (left, low + edge)]
    frame.prism(bucket, outline, rear, front)


def validate_number(number):
    if not isinstance(number, str) or len(number) != 8 or not number.isascii() or not number.isdecimal():
        raise ValueError("The cabinet number must contain exactly eight ASCII digits.")
    return number


def random_number(seed=None):
    """Generate an eight-digit variant number, including leading zeros."""
    value = random.Random(seed).randrange(99_999_999)
    if value >= int(REFERENCE_NUMBER):
        value += 1
    return f"{value:08d}"


def build_cabinet(collection, frame, *, station, footing, name, number=REFERENCE_NUMBER):
    if number is not None:
        validate_number(number)
    buckets = {part: Bucket(f"{name}_{part}", M(f"carmel_cabinet_{part}", color, roughness, **options))
               for part, (color, roughness, options) in MATERIALS.items()}
    center = station
    left, right = center - 0.493, center + 0.493
    stone, edge, iron = (buckets[key] for key in ("stone", "edge", "iron"))
    base_left, base_right = center - PLINTH_WIDTH / 2, center + PLINTH_WIDTH / 2
    base_back, base_front = PLINTH_DEPTH
    frame.box(stone, base_left, base_right, DESIGN_FOOTING_HEIGHT, 0.492, base_back, base_front, "FLRTBK")
    frame.box(stone, base_left + 0.018, base_right - 0.018, 0.484, 0.524, base_back + 0.010,
              base_front + 0.004, "FLRTBK")
    frame.box(buckets["body"], left, right, 0.524, 2.147, 0.070, 0.441, "FLRTBK")
    frame.box(edge, left + 0.004, right - 0.004, 0.539, 2.116, 0.440, 0.450, "FLRTBK")
    roof(frame, edge, left - 0.033, right + 0.033, 0.056, 0.491)

    for start, end in ((left + 0.019, center - 0.007), (center + 0.007, right - 0.019)):
        rounded_panel(frame, buckets["door"], start, end, 0.549, 2.071, 0.449, 0.469)
        for y in (0.634, 1.968):
            frame.box(buckets["stripe"], start + 0.009, end - 0.009, y, y + 0.047,
                      0.468, 0.472, "F")
    for y in (0.634, 1.968):
        for at in (left - 0.002, right):
            frame.box(buckets["stripe"], at, at + 0.002, y, y + 0.048, 0.072, 0.440, "LR")
    for at in (left + 0.027, right - 0.027):
        for y in (0.755, 1.801):
            frame.box(edge, at - 0.022, at + 0.022, y, y + 0.101, 0.462, 0.481, "FLRTBK")
            frame.box(iron, at - 0.006, at + 0.006, y + 0.017, y + 0.087, 0.478, 0.487, "FLRTBK")

    for at in (center - 0.088, center + 0.088):
        frame.box(edge, at - 0.023, at + 0.023, 1.075, 1.212, 0.468, 0.478, "FLRTBK")
        for y in (1.093, 1.177):
            frame.box(iron, at - 0.011, at + 0.011, y - 0.009, y + 0.009, 0.477, 0.506, "FLRTBK")
        frame.box(iron, at - 0.009, at + 0.009, 1.093, 1.177, 0.498, 0.513, "FLRTBK")
    frame.box(edge, center - 0.057, center + 0.052, 1.135, 1.155, 0.474, 0.496, "FLRTBK")
    frame.box(iron, center - 0.026, center + 0.014, 1.079, 1.126, 0.493, 0.513, "FLRTBK")

    lettering = buckets["letter"]
    write_sign(frame, lettering, "STICK", center - 0.260, 1.828, 0.473, 0.255, 0.071)
    write_sign(frame, lettering, "NO BILLS", center - 0.260, 1.736, 0.473, 0.294, 0.069)
    if number is not None:
        write_sign(frame, lettering, number, center - 0.253, 2.024, 0.472, 0.306, 0.043)
    frame.prism(lettering, [(center + 0.168, 1.646), (center + 0.346, 1.628),
                           (center + 0.335, 1.834), (center + 0.170, 1.851)], 0.469, 0.474)
    frame.box(buckets["paper"], center + 0.187, center + 0.325, 1.660, 1.743, 0.474, 0.477, "F")

    x, neg_z, _ = frame.p(right + 0.002, 0.0, 0.071)
    side = Frame((x, -neg_z), frame.n, frame.t)
    write_sign(side, lettering, "STICK", 0.207, 1.815, 0.001, 0.246, 0.067)
    write_sign(side, lettering, "NO BILLS", 0.207, 1.734, 0.001, 0.268, 0.064)
    if number is not None:
        write_sign(side, lettering, number, 0.214, 2.025, 0.001, 0.270, 0.041)

    objects = []
    offset = Matrix.Translation((0.0, 0.0, footing - DESIGN_FOOTING_HEIGHT))
    for part, bucket in buckets.items():
        obj = bucket.build(collection)
        obj.name = bucket.name
        obj.data.transform(offset)
        obj["cabinet_part"] = part
        objects.append(obj)
    return objects


def build(collection, frame, *, number=REFERENCE_NUMBER):
    objects = build_cabinet(collection, frame, station=STATION, footing=PAVING_HEIGHT - 0.007,
                            name="V1_Carmel_RoadsideCabinet", number=number)
    for obj in objects:
        if obj["cabinet_part"] in {"body", "stone"}:
            obj["carmel_collision"] = True
    return objects


def build_model(collection, *, number=REFERENCE_NUMBER, name="MumbaiRoadsideRedCabinet"):
    """Build a standalone model centered under the plinth, front toward Blender -Y."""
    center_depth = sum(PLINTH_DEPTH) / 2
    frame = Frame((0.0, -center_depth), (-1.0, 0.0), (0.0, 1.0))
    return build_cabinet(collection, frame, station=0.0, footing=0.0, name=name, number=number)
