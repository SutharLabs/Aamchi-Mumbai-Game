"""Place the photographed Balaji curb fixtures and Mota lamp notice."""

import math

import numpy as np


OLD_SIGN = (4.28, -496.07)
OLD_BICYCLE = (4.66, -496.70)
SIGN = (4.118, -490.90)
BICYCLE = (4.085, -491.76)
MOTA_LAMP = (5.52, -470.0)

OLD_FINISHES = frozenset(f'mat_L2_hill_crossing_{key}' for key in ('cabinet', 'iron', 'red_edge', 'cream'))


def _within(points, lower, upper):
    return ((points >= lower) & (points <= upper)).all(axis=(1, 2))


def stock_face_mask(points, material):
    """Select only the earlier Balaji return bicycle and sign materials."""
    if material not in OLD_FINISHES:
        return np.zeros(len(points), dtype=bool)
    return _within(points, (4.215, .116, -497.513), (4.916, 2.446, -495.855))


def collision_face_mask(points):
    # The former post is a 42 mm box. The adjacent bicycle is display geometry.
    return _within(points, (4.250, .116, -496.099), (4.310, 2.24, -496.041))


def shift_fixture(bucket):
    for face in bucket.f:
        sign = sum(bucket.v[index][0] for index in face) / len(face) < 4.385
        before, after = (OLD_SIGN, SIGN) if sign else (OLD_BICYCLE, BICYCLE)
        dx, dz = after[0] - before[0], after[1] - before[1]
        for index in face:
            x, y, height = bucket.v[index]
            bucket.v[index] = (x + dx, y - dz, height - .12)


def lamp_notice(frame, palette):
    # The reference shows a small white board on the single-arm lamp. The
    # native lamp supplies the physical pole, lens and time-controlled emitter.
    frame.box(palette['cabinet'], -.102, .097, 1.586, 1.958, .060, .081)
    frame.box(palette['cream'], -.092, .087, 1.598, 1.945, .079, .089)
    for tone, radius, depth in (('red_edge', .059, .091), ('cream', .045, .093)):
        disk = [(math.cos(i * math.tau / 16) * radius, 1.832 + math.sin(i * math.tau / 16) * radius)
                for i in range(16)]
        frame.prism(palette[tone], disk, depth - .001, depth)
    frame.prism(palette['red_edge'], ((-.036, 1.795), (-.049, 1.807), (.036, 1.870), (.047, 1.857)),
                .093, .095)
    frame.quad(palette['iron'], -.047, .045, 1.671, 1.685, .092)
    frame.quad(palette['iron'], -.053, .053, 1.700, 1.712, .092)


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame, M, WEA
    from hill_crossing_street_props import OUTWARD, TANGENT, balaji_kerb

    tones = {'iron': (.22, .20, .17), 'red_edge': (.65, .23, .22),
             'cream': (.77, .69, .49), 'cabinet': (.48, .47, .42)}
    palette = {key: Bucket(f'V1_WarodaShopReference_{key}',
                           M(f'hill_crossing_{key}', color, .90, **WEA), uv=2.4)
               for key, color in tones.items()}
    collision = Bucket('V1_WarodaShopReference_collision', palette['cabinet'].mat)
    balaji_kerb(palette, collision)
    for bucket in (*palette.values(), collision):
        shift_fixture(bucket)
    lamp_notice(Frame(MOTA_LAMP, TANGENT, (-OUTWARD[0], -OUTWARD[1])), palette)

    pole = np.array([(x, -y) for x, y, _ in collision.v])
    if keep_out.mask(pole).any():
        raise ValueError('The moved Balaji signpost overlaps a protected road.')
    for bucket in (*palette.values(), collision):
        obj = bucket.build(collection)
        obj.name = bucket.name
        obj['bandra_section'] = 'collision' if bucket is collision else 'props'
        obj['bandra_collision'] = bucket is collision
        yield obj
