"""Convent-side footway and street fixtures at Hill Road and St. Peter's Road."""

import math

import numpy as np

from L2_facades import Bucket, Frame, M, WEA
from ranwar_v1_trees import plant_tree


GRADE = 0.144
UP = (0.0, 0.0, 1.0)
TANGENT = (0.081, 0.9967)
OUTWARD = (0.9967, -0.081)

STREET_TREES = ((-11.96, -478.3), (-13.35, -490.65))
STALLS = ((-16.98, -497.25), (-17.10, -501.12), (-17.25, -504.45))
CABINETS = (-17.33, -508.4)


def footway(bucket):
    # Marry the new apron to the existing pavers, which finish at +0.15 m.
    # The back edge follows the convent boundary before it turns away from Hill Road.
    stations = (
        (-513.0, -12.37, -16.8, 0.07),
        (-511.0, -12.38, -18.0, GRADE),
        (-501.0, -11.88, -18.4, GRADE),
        (-487.0, -10.88, -19.67, GRADE),
        (-480.0, -10.34, -18.6, GRADE),
        (-475.0, -9.91, -17.4, GRADE),
        (-473.0, -9.73, -16.0, 0.07),
    )
    for first, last in zip(stations, stations[1:]):
        z0, front0, back0, h0 = first
        z1, front1, back1, h1 = last
        a, b, c, d = (front0, -z0, h0), (front1, -z1, h1), (back1, -z1, h1), (back0, -z0, h0)
        bucket.face([a, b, c], UP)
        bucket.face([a, c, d], UP)
        bucket.face([c, d, (back0, -z0, 0.022), (back1, -z1, 0.022)], (-1.0, 0.0, 0.0))


def kiosk(frame, palette, solids, kind, width):
    half = width * 0.5
    roof = 2.46 if kind == 'clothes' else 2.38
    face = 0.43

    def box(material, a0, a1, low, high, d0, d1, *, solid=False):
        frame.box(palette[material], a0, a1, GRADE + low, GRADE + high, d0, d1, faces='FKLRTB')
        if solid:
            frame.box(solids, a0, a1, GRADE + low, GRADE + high, d0, d1, faces='FKLRTB')

    box('concrete', -half, half, -0.018, 0.08, -0.9, face, solid=True)
    box('backboard', -half, half, 0.08, roof, -0.90, -0.82, solid=True)
    for x in (-half, half - 0.058):
        if kind == 'shutter':
            box('iron', x, x + 0.058, 0.07, roof, -0.83, 0.43, solid=True)
        else:
            for depth in (-0.81, 0.34):
                box('iron', x, x + 0.058, 0.07, roof, depth, depth + 0.058, solid=True)
    box('iron', -half - 0.04, half + 0.04, roof - 0.04, roof + 0.015, 0.32, 0.42)

    if kind == 'shutter':
        box('red', -half + 0.08, half - 0.08, 0.082, 1.99, 0.35, 0.403, solid=True)
        for row in range(36):
            lower = 0.094 + row * 0.051
            box('red_edge', -half + 0.09, half - 0.09, lower, lower + 0.014, 0.401, 0.420)
        box('yellow', -half - 0.03, half + 0.03, 2.01, 2.32, 0.36, 0.45)
        for x in (-half + 0.06, half - 0.11):
            box('cream', x, x + 0.052, 0.07, 2.02, 0.39, 0.445)
    elif kind == 'food':
        box('red', -half + 0.43, half - 0.12, 0.09, 1.04, -0.09, 0.31, solid=True)
        box('cream', -half + 0.39, half - 0.09, 1.03, 1.087, -0.12, 0.34)
        box('yellow', -half + 0.07, -half + 0.28, 0.22, 1.91, 0.19, 0.228)
        for row in range(6):
            low = 0.32 + 0.24 * row
            box('red', -half + 0.10, -half + 0.25, low, low + 0.070, 0.228, 0.231)
        box('yellow', -half + 0.12, half - 0.13, 1.98, 2.17, 0.14, 0.21)
    else:
        box('iron', -half + 0.11, half - 0.11, 1.58, 1.615, 0.084, 0.115)
        for index, hue in enumerate(('pink', 'bronze', 'blue_dark', 'cream', 'red', 'tan', 'pink')):
            x = -half + 0.20 + index * (width - 0.37) / 7
            box(hue, x, x + 0.27, 0.66 + 0.07 * (index % 3), 1.59, 0.078, 0.113)

    # Each canopy is tied to the kiosk's ridge and leading beam. Vary the blue
    # cloth at the tie points and use narrow color bands on the striped canopy.
    strips = 16 if kind == 'food' else 12
    for index in range(strips):
        def point(column, fraction):
            waviness = 0.034 * math.cos(column * 2.05) if kind == 'clothes' else 0.012
            along = -half - 0.11 + (width + 0.22) * column / strips
            height = GRADE + roof + (0.36 if kind == 'clothes' else 0.22) * (1 - fraction)
            height += (waviness - 0.015) * math.sin(math.pi * fraction)
            return frame.p(along, height, -0.92 + 1.44 * fraction)

        if kind == 'clothes':
            material = 'blue_dark' if index in (1, 4, 8, 11) else 'blue'
        elif kind == 'food':
            material = 'cream' if index % 2 else 'red'
        else:
            material = 'red_edge'
        for back, front in ((0.0, 0.45), (0.45, 0.79), (0.79, 1.0)):
            palette[material].face([point(index, back), point(index + 1, back),
                                    point(index + 1, front), point(index, front)], UP)
        a, b = point(index, 1), point(index + 1, 1)
        drop = 0.32 if kind == 'clothes' else 0.125
        skirt = ('tan', 'bronze', 'tan', 'backboard')[index % 4] if kind == 'clothes' else material
        palette[skirt].face([a, b, (b[0], b[1], b[2] - drop), (a[0], a[1], a[2] - drop)], frame.nb)


def cabinets(frame, palette, solids):
    for index, (a, width, height) in enumerate(((-0.98, 0.67, 1.37), (-0.20, 0.54, 1.10), (0.44, 0.50, 1.48))):
        b = a + width
        for material in (palette['cabinet'], solids):
            frame.box(material, a, b, GRADE - 0.012, GRADE + height, -0.30, 0.28, faces='FKLRTB')
        frame.box(palette['iron'], a - 0.016, b + 0.016, GRADE + height, GRADE + height + 0.054, -0.32, 0.31)
        frame.box(palette['bronze'], a + 0.026, b - 0.025, GRADE + 0.18, GRADE + height - 0.052, 0.28, 0.296)
        frame.quad(palette['yellow'], a + 0.083, b - 0.11, GRADE + height - 0.47, GRADE + height - 0.22, 0.299)
        frame.box(palette['iron'], b - 0.10, b - 0.080, GRADE + height * 0.50, GRADE + height * 0.63, 0.292, 0.327)
        for row in range(4):
            y = GRADE + 0.24 + 0.04 * row + 0.12 * index
            frame.quad(palette['cream'], a + 0.07, b - 0.07, y, y + 0.012, 0.299)


def convent_boundary(palette):
    # The original collision wall is the backing for the photographed plaster and fence.
    frame = Frame((-21.22, -497.6), (0.1492, 0.9888), (0.9888, -0.1492))
    span = 24.0
    frame.box(palette['boundary_cap'], 0.0, span, 1.78, 1.87, -0.13, 0.065, faces='FKLRTB')
    frame.box(palette['boundary_cap'], 0.0, span, 0.70, 0.77, 0.002, 0.033, faces='FKLRTB')
    for index in range(10):
        a = index * 2.4
        b = a + 2.4
        tone = 'boundary_light' if index % 3 == 1 else 'boundary'
        frame.quad(palette[tone], a, b, 0.08, 1.78, 0.015)
        frame.box(palette['boundary_cap'], a, a + 0.085, 0.08, 1.80, 0.009, 0.058, faces='FKLRTB')
        frame.box(palette['iron'], a + 0.029, a + 0.068, 1.83, 2.59, -0.025, 0.025, faces='FKLRTB')
        for picket in range(14):
            x = a + 0.14 + picket * 0.158
            frame.box(palette['iron'], x, x + 0.018, 1.84, 2.51, -0.013, 0.007, faces='FKLRTB')
            spear = ((x - 0.006, 2.49), (x + 0.024, 2.49), (x + 0.009, 2.564))
            frame.prism(palette['iron'], spear, -0.01, 0.008)
    for y in (1.99, 2.46):
        frame.box(palette['iron'], 0.065, span - 0.07, y, y + 0.034, -0.032, 0.013, faces='FKLRTB')


def crossing_island(palette, solids, keep_out):
    carriageways = [sorted(keep_out.hill_layout[key], key=lambda p: p[1]) for key in ('westbound', 'eastbound')]

    def centre(z):
        return float(np.mean([np.interp(z, [p[1] for p in line], [p[0] for p in line]) for line in carriageways]))

    for row in range(26):
        z = -512.1 - (row + 0.5) * 0.86
        width = 0.14 if row in (0, 25) else 0.29
        height = 0.25 if row in (0, 25) else 0.31
        frame = Frame((centre(z), z), (0.056, 0.9984), (0.9984, -0.056))
        for model in (palette['yellow' if row % 2 else 'iron'], solids):
            frame.box(model, -0.431, 0.431, 0.024, height, -width, width, faces='FKLRTB')
        if row in (0, 25):
            continue
        frame.box(palette['tan'], -0.42, 0.42, height, height + 0.007, -0.22, 0.22)
        for leaf in range(8):
            side = -1 if leaf % 2 else 1
            base = -0.36 + leaf * 0.098
            tip = base + 0.10 * math.sin(row * 1.25 + leaf)
            y = height + 0.085 + 0.10 * (1 + math.cos(leaf * 1.77 + row))
            blade = [frame.p(base - 0.018, height, 0), frame.p(tip, y, side * 0.17),
                     frame.p(base + 0.027, height, side * 0.02)]
            palette['plant'].face(blade, frame.nb)

    frame = Frame((centre(-512.85), -512.85), (1.0, 0.0), (0.0, 1.0))
    for model in (palette['cabinet'], solids):
        frame.box(model, -0.023, 0.023, 0.30, 1.04, -0.019, 0.019, faces='FKLRTB')
    disc = [(math.cos(turn * math.tau / 24) * 0.196, 1.04 + math.sin(turn * math.tau / 24) * 0.196)
            for turn in range(24)]
    frame.prism(palette['blue_dark'], disc, 0.016, 0.029)
    arrow = ((0.070, 1.145), (-0.083, 0.982), (-0.049, 0.953), (0.103, 1.113))
    palette['cream'].face([frame.p(a, y, 0.031) for a, y in arrow], frame.nb)
    arrow_head = ((-0.10, 0.936), (0.016, 0.967), (-0.084, 1.054))
    palette['cream'].face([frame.p(a, y, 0.032) for a, y in arrow_head], frame.nb)


def balaji_kerb(palette, solids):
    # The bicycle and pole sit in the short paved return next to the corner shop.
    ground = 0.15
    frame = Frame((4.66, -496.70), TANGENT, (-OUTWARD[0], -OUTWARD[1]))

    def front_line(model, start, end, thickness, depth):
        da, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(da, dy)
        na, ny = -dy * thickness / length, da * thickness / length
        poly = [(start[0] + na, start[1] + ny), (end[0] + na, end[1] + ny),
                (end[0] - na, end[1] - ny), (start[0] - na, start[1] - ny)]
        frame.prism(model, poly, depth - thickness, depth + thickness)

    for centre in (-0.49, 0.52):
        y = ground + 0.315
        for index in range(28):
            angle = index * math.tau / 28
            next_angle = (index + 1) * math.tau / 28
            for material, outer, inner in (('iron', 0.315, 0.288), ('cabinet', 0.289, 0.277)):
                wheel = [(centre + radius * math.cos(bearing), y + radius * math.sin(bearing))
                         for radius, bearing in ((outer, angle), (outer, next_angle), (inner, next_angle), (inner, angle))]
                frame.prism(palette[material], wheel, -0.013, 0.013)
            if index % 2 == 0:
                point = (centre + 0.279 * math.cos(angle), y + 0.279 * math.sin(angle))
                front_line(palette['cabinet'], (centre, y), point, 0.0027, 0.0)
    bottom = (0.0, ground + 0.28)
    seat = (-0.18, ground + 0.71)
    steering = (0.36, ground + 0.72)
    rear = (-0.49, ground + 0.315)
    front = (0.52, ground + 0.315)
    handle = (0.30, ground + 0.91)
    for a, b in ((bottom, seat), (seat, steering), (steering, bottom), (bottom, rear), (rear, seat)):
        front_line(palette['red_edge'], a, b, 0.016, 0.0)
    for a, b in ((front, steering), (steering, handle), ((-0.32, ground + 0.75), (-0.105, ground + 0.75))):
        front_line(palette['iron'], a, b, 0.019, 0.0)
    frame.box(palette['iron'], 0.27, 0.31, ground + 0.887, ground + 0.925, -0.22, 0.22, faces='FKLRTB')

    sign = Frame((4.28, -496.07), TANGENT, (-OUTWARD[0], -OUTWARD[1]))
    for model in (palette['cabinet'], solids):
        sign.box(model, -0.021, 0.021, ground - 0.025, ground + 2.08, -0.021, 0.021, faces='FKLRTB')
    for material, radius, near, far in (('red_edge', 0.204, 0.012, 0.034), ('cream', 0.168, 0.032, 0.039)):
        disc = [(radius * math.cos(i * math.tau / 24), ground + 2.08 + radius * math.sin(i * math.tau / 24))
                for i in range(24)]
        sign.prism(palette[material], disc, near, far)
    for a0, a1, h0, h1 in ((-0.062, -0.034, 1.98, 2.19), (-0.036, 0.057, 2.163, 2.19),
                           (0.038, 0.066, 2.08, 2.172), (-0.034, 0.057, 2.08, 2.108)):
        sign.quad(palette['iron'], a0, a1, ground + h0, ground + h1, 0.041)
    slash = ((-0.132, 2.187), (0.107, 1.948), (0.133, 1.974), (-0.106, 2.213))
    palette['red_edge'].face([sign.p(a, ground + y, 0.046) for a, y in slash], sign.nb)


def build(collection, keep_out):
    tones = {
        'footway': (0.44, 0.38, 0.32), 'concrete': (0.52, 0.46, 0.38), 'backboard': (0.27, 0.20, 0.15),
        'iron': (0.22, 0.20, 0.17), 'blue': (0.13, 0.44, 0.61), 'blue_dark': (0.11, 0.32, 0.47),
        'red': (0.52, 0.14, 0.16), 'red_edge': (0.65, 0.23, 0.22), 'cream': (0.77, 0.69, 0.49),
        'yellow': (0.81, 0.61, 0.18), 'tan': (0.46, 0.33, 0.20), 'bronze': (0.43, 0.29, 0.17),
        'pink': (0.67, 0.24, 0.38), 'cabinet': (0.48, 0.47, 0.42), 'plant': (0.36, 0.44, 0.18),
        'boundary': (0.63, 0.51, 0.37), 'boundary_light': (0.67, 0.56, 0.44),
        'boundary_cap': (0.46, 0.33, 0.25),
    }
    palette = {}
    for name, tint in tones.items():
        material = M(f'hill_crossing_{name}', tint, 0.90, **WEA)
        if name in {'blue', 'blue_dark', 'red', 'red_edge', 'tan', 'cream', 'bronze', 'plant'}:
            material.use_backface_culling = False
        palette[name] = Bucket(name, material, uv=2.4)

    solids = Bucket('fixture_collision', palette['footway'].mat)
    footway(palette['footway'])
    for center, kind, width in zip(STALLS, ('clothes', 'food', 'shutter'), (3.26, 2.67, 2.62), strict=True):
        kiosk(Frame(center, TANGENT, OUTWARD), palette, solids, kind, width)
    cabinets(Frame(CABINETS, TANGENT, OUTWARD), palette, solids)
    convent_boundary(palette)
    crossing_island(palette, solids, keep_out)
    balaji_kerb(palette, solids)

    for i, (center, style, height, reach, turn, radius) in enumerate(zip(
        STREET_TREES, ('mature', 'upright'), (9.0, 8.4), (4.85, 3.6), (0.47, 3.02), (0.42, 0.28), strict=True
    )):
        tree = plant_tree(collection, f'V1_tree_HillCrossing_{i}', center, style, height, reach, turn, GRADE - 0.012)
        tree['bandra_section'] = 'vegetation'
        yield tree
        frame = Frame(center, TANGENT, OUTWARD)
        frame.box(solids, -radius, radius, GRADE - 0.02, GRADE + 2.45, -radius, radius, faces='FKLRTB')
        width = radius + 0.18
        for a, b, d0, d1 in ((-width, width, -width, -width + 0.08), (-width, width, width - 0.08, width),
                             (-width, -width + 0.08, -width, width), (width - 0.08, width, -width, width)):
            frame.box(palette['yellow' if i == 0 else 'concrete'], a, b, GRADE, GRADE + 0.070, d0, d1)

    if keep_out.mask(np.array([(x, -y) for x, y, _ in solids.v])).any():
        raise ValueError('Hill Road street fixtures enter a protected travel lane.')
    for name, bucket in (*palette.items(), ('fixture_collision', solids)):
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f'V1_HillCrossing_{name}'
        obj['bandra_section'] = {'footway': 'ground', 'fixture_collision': 'collision'}.get(name, 'props')
        obj['bandra_collision'] = name in {'footway', 'fixture_collision'}
        yield obj
