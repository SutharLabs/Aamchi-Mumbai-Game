"""Apostolic Carmel's Gate No. 1 and the adjacent Hill Road classroom wing."""

import math

from bandra_studio import write_sign
from carmel_roadside_cabinet import build as build_roadside_cabinet
from L2_facades import Bucket, Frame, M
from shams_carmel_frontage import gate_frontage_frame


SCHOOL_WAY = 255362148
SCHOOL_FOOTPRINT = ((-13.61, -10.81), (-15.84, 2.12), (-47.14, -3.28), (-44.91, -16.22))
SOURCE_HEIGHT = 21.30
SCHOOL_HEIGHT = 14.10
CREST_END = -6.87
CREST_DEPTH = .024


def edge(start, end, outward=1):
    span = math.dist(start, end)
    dx, dz = ((b - a) / span for a, b in zip(start, end))
    return Frame(start, (dx, dz), (outward * dz, -outward * dx)), span


def buckets_for(title):
    palette = {
        "cream": ((0.79, 0.745, 0.635), 0.89, {"tex": "weathered_paint.jpg"}),
        "masonry": ((0.475, 0.425, 0.355), 0.91, {"tex": "weathered_paint.jpg"}),
        "clay": ((0.445, 0.290, 0.235), 0.89, {}),
        "dark": ((0.155, 0.157, 0.139), 0.81, {}),
        "green": ((0.101, 0.184, 0.151), 0.57, {"metal": 0.26}),
        "window_frame": ((0.63, 0.587, 0.486), 0.79, {}),
        "glass": ((0.271, 0.292, 0.252), 0.31, {"metal": 0.14}),
        "pane_shadow": ((0.096, 0.110, 0.083), 0.80, {}),
        "sign": ((0.85, 0.856, 0.79), 0.79, {}),
        "granite": ((0.185, 0.193, 0.176), 0.49, {"tex": "weathered_paint.jpg"}),
        "slat": ((0.68, 0.707, 0.664), 0.78, {"tex": "weathered_paint.jpg"}),
        "blue": ((0.115, 0.298, 0.530), 0.79, {"metal": 0.15}),
    }
    return {part: Bucket(f"{title}_{part}", M(f"carmel_{part}", color, roughness, **finish))
            for part, (color, roughness, finish) in palette.items()}


def finish(collection, title, buckets, collision_parts, source_way=None):
    objects = []
    for part, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{title}_{part}"
            if part in collision_parts:
                if source_way is None:
                    obj["carmel_collision"] = True
                else:
                    obj["osm_way"] = source_way
            objects.append(obj)
    return objects


def crown(frame, bucket, at, base, top):
    rings = [[frame.p(at + sign_a * width, y, -.275 + sign_d * width)
              for sign_a, sign_d in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
             for y, width in (base, top)]
    outward = [tuple(-n for n in frame.nb), frame.tb, frame.nb, tuple(-t for t in frame.tb)]
    for i, normal in enumerate(outward):
        j = (i + 1) % 4
        bucket.face([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], normal)
    bucket.face(rings[1], (0, 0, 1))


def pier(frame, buckets, at):
    granite, plaster, clay = (buckets[name] for name in ("granite", "cream", "clay"))
    frame.box(granite, at - .30, at + .30, .012, 2.50, -.58, .025, "FLRTBK")
    frame.box(granite, at - .319, at + .319, .012, .105, -.608, .044, "FLRTBK")
    for height in (.64, 1.21, 1.83, 2.41):
        frame.box(buckets["dark"], at - .299, at + .299, height, height + .009, .025, .028, "F")
    for y, width in ((2.44, .338), (2.53, .353), (2.646, .409), (2.77, .418), (2.89, .394)):
        frame.box(clay, at - width, at + width, y, y + .092, -.275 - width, -.275 + width, "FLRTBK")
    for y in (2.643, 2.777):
        for column in range(8):
            a = at + .10 * (column - 3.5)
            frame.prism(plaster, [(a - .046, y + .043), (a, y), (a + .046, y + .043), (a, y + .088)],
                        .142, .153)
    for low, top in (((2.965, .393), (3.065, .258)), ((3.065, .258), (3.224, .164)),
                     ((3.224, .164), (3.276, .108))):
        crown(frame, clay, at, low, top)
    frame.box(clay, at - .121, at + .121, 3.276, 3.32, -.396, -.154, "FLRTBK")


def slatted_leaf(frame, buckets, hinge, swing, angle, width, plate=False):
    radians = math.radians(angle)
    tangent = tuple(swing * math.cos(radians) * t - math.sin(radians) * n for t, n in zip(frame.t, frame.n))
    sign = math.copysign(1.0, tangent[1])
    x, negative_z, _ = frame.p(hinge, 0., -.185)
    leaf = Frame((x, -negative_z), tangent, (sign * tangent[1], -sign * tangent[0]))
    rail, slat = (buckets[name] for name in ("green", "slat"))
    for y in (.103, 2.107):
        leaf.box(rail, 0.006, width, y, y + .072, -.038, .044, "FLRTBK")
    for at in (.032, width - .044):
        leaf.box(rail, at - .030, at + .030, .11, 2.12, -.047, .05, "FLRTBK")
    # A vertical opening beside the numbered panel stays open through both faces.
    inside = .663 if plate else .066
    if plate:
        leaf.box(rail, inside - .031, inside + .028, .11, 2.12, -.039, .045, "FLRTBK")
    leaf.box(slat, inside + .024, width - .069, .176, .74, -.011, .017, "FLRTBK")
    for i in range(7):
        y = .766 + .191 * i
        leaf.box(slat, inside + .015, width - .069, y + .013, y + .178, -.012, .026, "FLRTBK")
        leaf.box(rail, inside, width - .041, y - .011, y + .034, -.035, .052, "FLRTBK")
    for y in (.52, 1.72):
        frame.box(rail, hinge - .06, hinge + .06, y - .04, y + .04, -.25, -.133, "FLRTBK")
    if plate:
        a = width - .47
        leaf.box(rail, a - .256, a + .256, 1.627, 2.011, .047, .082, "FLRTBK")
        leaf.box(buckets["sign"], a - .226, a + .226, 1.649, 1.987, .084, .098, "FLRTBK")
        write_sign(leaf, rail, "GATE NO.", a, 1.879, .101, .38, .080)
        write_sign(leaf, rail, "1", a, 1.682, .101, .16, .162)


def crest_return(frame, buckets):
    a0, a1 = CREST_END, -4.106
    cream, joints, clay = (buckets[name] for name in ("cream", "masonry", "clay"))
    frame.box(cream, a0, a1, 0.0, 2.066, -.47, CREST_DEPTH, "FLRTBK")
    frame.box(joints, a0, a1, .013, .105, -.483, .037, "FLRTBK")
    for sign in (-1, 1):
        for index in range(-9, 15):
            base = a0 + .238 * index
            low, high = sorted(((a0 + .028 - base) / sign, (a1 - .03 - base) / sign))
            low, high = max(.11, low), min(2.01, high)
            if high - low > .036:
                left, right = base + sign * low, base + sign * high
                frame.prism(joints, [(left - .011, low), (left + .011, low), (right + .011, high),
                                     (right - .011, high)], .024, .034)
    center, height = (a0 + a1) * .5 + .15, 1.16
    for radius, d, finish in ((.362, .056, joints), (.304, .075, buckets["dark"]), (.258, .092, joints)):
        rim = [(center + radius * math.cos(theta), height + radius * math.sin(theta))
               for theta in (math.tau * i / 28 for i in range(28))]
        frame.prism(finish, rim, d - .019, d)
    frame.prism(buckets["dark"], [(center - .112, 1.074), (center + .112, 1.074), (center + .063, 1.193),
                                  (center, 1.239), (center - .063, 1.193)], .092, .108)
    for offset in (-.115, 0., .115):
        frame.box(buckets["dark"], center + offset - .018, center + offset + .018,
                  1.276, 1.310, .091, .108, "FLRTBK")

    for i in range(38):
        a, b = a0 + (a1 - a0) * i / 38, a0 + (a1 - a0) * (i + 1) / 38
        peak = (a + b) / 2
        clay.face([frame.p(a, 2.063, .115), frame.p(peak, 2.083, .115),
                   frame.p(peak, 2.226, -.52), frame.p(a, 2.206, -.52)], (0, 0, 1))
        clay.face([frame.p(peak, 2.083, .115), frame.p(b, 2.063, .115),
                   frame.p(b, 2.206, -.52), frame.p(peak, 2.226, -.52)], (0, 0, 1))
def site_screen(frame, bucket):
    # This construction panel is on the pavilion side of the inward divider.
    # It has no continuation across either service entrance.
    x, z, _ = frame.p(1.02, .04, -8.09)
    screen = Frame((x, -z), frame.t, frame.n)
    width = 2.48
    steps = 38
    for i in range(steps):
        a, b = width * i / steps, width * (i + 1) / steps
        peak = (a + b) / 2
        bucket.face([screen.p(a, .04, 0), screen.p(peak, .04, .018), screen.p(peak, 3.19, .018),
                     screen.p(a, 3.19, 0)], screen.nb)
        bucket.face([screen.p(peak, .04, .018), screen.p(b, .04, 0), screen.p(b, 3.19, 0),
                     screen.p(peak, 3.19, .018)], screen.nb)
    for a in (.07, width - .07):
        screen.box(bucket, a - .022, a + .022, .012, 3.211, -.068, -.011, "FLRTBK")


def build_gate_one(collection):
    buckets = buckets_for("Carmel_Gate_One")
    partition = gate_frontage_frame()
    for at in (.15, -3.83):
        pier(partition, buckets, at)
    # Each leaf stays clear of its neighboring wall while preserving the center passage.
    slatted_leaf(partition, buckets, -.145, -1, 77.0, 1.73, plate=True)
    slatted_leaf(partition, buckets, -3.535, 1, 41.0, 1.72)
    crest_return(partition, buckets)
    site_screen(partition, buckets["blue"])
    return (finish(collection, "Carmel_Gate_One", buckets,
                   {"cream", "masonry", "dark", "green", "granite", "slat", "blue"})
            + build_roadside_cabinet(collection, partition))


def classroom_window(frame, buckets, at, width, floor, storey, index):
    left, right = at - width / 2, at + width / 2
    low, high = floor + .84, floor + 2.52
    jamb, glass, shadow = (buckets[key] for key in ("window_frame", "glass", "pane_shadow"))
    frame.box(shadow, left - .040, right + .040, low - .057, high + .065, .008, .028, "FLRTBK")
    frame.quad(glass, left, right, low, high - .26, .030)
    if (index + 2 * storey) % 4 != 1:
        frame.quad(glass, left, right, high - .25, high, .030)
    frame.box(jamb, left - .07, right + .07, low - .077, low + .012, .015, .176, "FLRTBK")
    frame.box(jamb, left - .05, right + .05, high - .002, high + .059, .013, .127, "FLRTBK")
    for column in range(5):
        a = left + (right - left) * column / 4
        frame.box(jamb, a - .018, a + .018, low, high, .022, .072, "FLRK")
    for fraction in (.215, .436, .656, .845):
        y = low + fraction * (high - low)
        frame.box(jamb, left, right, y - .016, y + .017, .021, .077, "FTB")
    if (index + storey) % 6 == 2:
        frame.box(buckets["masonry"], right - .61, right + .021, low -.219, low -.024, -.013, .284, "FLRTBK")


def school_ground_floor(edges, buckets, ceiling):
    """Model the recessed ground-floor corner visible beyond Gate No. 1."""
    road, road_width = edges[0]
    alley, _ = edges[1]
    setback = 1.10
    split = road_width - 4.60
    alley_trim = setback / -sum(a * b for a, b in zip(road.n, alley.t))
    outer_split = road.p(split, 0.0, 0.0)
    inner_split = road.p(split, 0.0, -setback)
    new_corner = alley.p(alley_trim, 0.0, 0.0)
    x, neg_z, _ = road.p(0.0, 0.0, -setback)
    recessed_road = Frame((x, -neg_z), road.t, road.n)
    recessed_end = sum((p - o) * v for p, o, v in zip((new_corner[0], -new_corner[1]), recessed_road.o, road.t))

    outline = (SCHOOL_FOOTPRINT[0], *((p[0], -p[1]) for p in (outer_split, inner_split, new_corner)),
               SCHOOL_FOOTPRINT[2])
    for start, end in zip(outline, outline[1:]):
        ground_wall, length = edge(start, end)
        ground_wall.quad(buckets["cream"], 0.0, length, 0.0, ceiling, 0.0)
        ground_wall.box(buckets["masonry"], 0.0, length, 0.0, .49, -.023, .115, "FLRTBK")

    # Close the underside of the upper wing and pave the ground exposed beneath it.
    corner_x, corner_z = SCHOOL_FOOTPRINT[1]
    overhang = (outer_split, (corner_x, -corner_z, 0.0), new_corner, inner_split)
    buckets["cream"].face([(x, z, ceiling) for x, z, _ in overhang], (0, 0, -1))
    buckets["masonry"].face([(x, z, .012) for x, z, _ in overhang], (0, 0, 1))
    recessed_road.box(buckets["masonry"], split + .08, recessed_end - .08, 2.645, 2.758, -.025, .47, "FLRTBK")
    recessed_road.box(buckets["cream"], split + .08, recessed_end - .08, 2.742, 2.784, -.025, .50, "FLRTBK")
    return recessed_road, split, alley_trim


def build_school_wing(collection):
    buckets = buckets_for("Carmel_Classroom_Wing")
    plaster, trim, roof = (buckets[key] for key in ("cream", "masonry", "dark"))
    edges = [edge(a, b) for a, b in zip(SCHOOL_FOOTPRINT, (*SCHOOL_FOOTPRINT[1:], SCHOOL_FOOTPRINT[0]))]
    upper_base = 2.95
    floors = (3.29, 6.58, 9.87)
    recessed_road, split, alley_trim = school_ground_floor(edges, buckets, upper_base)
    for side, (frame, length) in enumerate(edges):
        if side < 2:
            frame.quad(plaster, 0, length, upper_base, SCHOOL_HEIGHT, 0.0)
        else:
            frame.quad(plaster, 0, length, 0.0, SCHOOL_HEIGHT, 0.0)
            frame.box(trim, 0, length, 0, .49, -.023, .115, "FLRTBK")
        frame.box(trim, 0, length, SCHOOL_HEIGHT - .29, SCHOOL_HEIGHT - .20, -.022, .18, "FLRTBK")
        for level in floors:
            frame.box(trim, 0, length, level -.18, level -.074, .005, .157, "FLRTBK")
        pairs = round(length / (3.05 if side == 1 else 3.25))
        width = 1.94 if side in (0, 1) else 1.66
        for index in range(pairs):
            at = (index + .5) * length / pairs
            for storey, floor in enumerate(floors, 1):
                classroom_window(frame, buckets, at, width, floor, storey, index)
            if side == 0 and at + width / 2 > split:
                classroom_window(recessed_road, buckets, max(at, split + .99), 1.62, 0.0, 0, index)
            else:
                ground_at = max(at, alley_trim + width / 2 + .18) if side == 1 else at
                classroom_window(frame, buckets, ground_at, width, 0.0, 0, index)
        if side in (0, 1):
            for corner, at in enumerate((.32, length - .33)):
                # Keep the mapped corner plane free of projecting trim at gate height.
                base = floors[0] if side == 1 or corner == 1 else .49
                frame.box(plaster, at - .076, at + .076, base, SCHOOL_HEIGHT - .18, .007, .166, "FLRTBK")
    roof.face([(x, -z, SCHOOL_HEIGHT - .36) for x, z in SCHOOL_FOOTPRINT], (0.0, 0.0, 1.0))
    return finish(collection, "Carmel_Classroom_Wing", buckets, {"cream", "masonry", "dark"}, SCHOOL_WAY)
