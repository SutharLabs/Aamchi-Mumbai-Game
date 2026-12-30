"""Photo-fitted details for the green St Peter's hall on Hill Road."""

import math

import numpy as np


TANGENT = (-0.09531, -0.99545)
OUTWARD = (-0.99545, 0.09531)
LONG_FACE = (13.2437475, -412.4440125)
GABLE_FACE = (10.665085, -439.321855)
LONG_WIDTH = 27.0
GABLE_WIDTH = 12.0
OLD_WINDOW_MATERIALS = frozenset(("mat_L2_wall_cream", "mat_L2_glass"))


def replaces_stock_finish(name):
    return name in OLD_WINDOW_MATERIALS


def stock_face_mask(points, material):
    if not replaces_stock_finish(material):
        return np.zeros(len(points), dtype=bool)
    return facade_mask(points[:, :, [0, 2]], points[:, :, 1])


def facade_mask(vertices_xz, heights):
    """Select original cream backing and pane overlays on the two hall fronts."""
    result = np.zeros(len(heights), dtype=bool)
    for start, width, windows in (
        (LONG_FACE, LONG_WIDTH, [(a, 1.0, 3.6) for a in np.linspace(2.0, 25.0, 10)]),
        (GABLE_FACE, GABLE_WIDTH, [(a, y, y + 2.4) for a in (2.5, 9.5) for y in (1.0, 4.4)]),
    ):
        points = vertices_xz - start
        along, depth = points @ TANGENT, points @ OUTWARD
        shell = (depth.min(axis=1) > -.046) & (depth.max(axis=1) < .185)
        shell &= (along.min(axis=1) > 0) & (along.max(axis=1) < width)
        for a, bottom, top in windows:
            result |= shell & (np.abs(along - a).max(axis=1) < .82) & (
                (heights.min(axis=1) > bottom - .045) & (heights.max(axis=1) < top + .045)
            )
    return result


def frame_border(frame, bucket, left, right, lower, upper, width, near, face):
    frame.box(bucket, left, left + width, lower, upper, near, face)
    frame.box(bucket, right - width, right, lower, upper, near, face)
    frame.box(bucket, left + width, right - width, lower, lower + width, near, face)
    frame.box(bucket, left + width, right - width, upper - width, upper, near, face)


def sloping_bar(frame, material, a0, h0, a1, h1, depth):
    slope = math.hypot(a1 - a0, h1 - h0)
    half = .0075
    dx, dy = (h1 - h0) * half / slope, (a0 - a1) * half / slope
    material.face([frame.p(a0 - dx, h0 - dy, depth), frame.p(a1 - dx, h1 - dy, depth),
                   frame.p(a1 + dx, h1 + dy, depth), frame.p(a0 + dx, h0 + dy, depth)], frame.nb)


def security_mesh(frame, bucket, left, right, lower, upper, depth):
    width, height = right - left, upper - lower
    step = .15
    for direction in (-1, 1):
        for index in range(-math.ceil(height / step), math.ceil(width / step) + 1):
            start = index * step
            low, high = max(0, -start), min(height, width - start)
            if high - low < .021:
                continue
            a0, a1 = start + low, start + high
            if direction < 0:
                a0, a1 = width - a0, width - a1
            sloping_bar(frame, bucket, left + a0, lower + low, left + a1, lower + high, depth)


def hall_window(frame, m, station, index):
    left, right, bottom, top = station - .64, station + .64, .95, 3.92
    frame.quad(m['recess'], left, right, bottom, top, .043)
    frame_border(frame, m['cream'], left - .097, right + .097, bottom - .028, top + .105, .111, .013, .092)
    frame.box(m['cap'], left - .151, right + .151, top + .065, top + .154, .03, .146)
    frame.box(m['cream'], left - .101, right + .101, bottom - .044, bottom + .02, .028, .155)
    frame_border(frame, m['wood'], left + .037, right - .037, bottom + .09, top - .028, .052, .058, .086)
    sash_bottom, sash_top = bottom + .155, 2.55
    lite = m['glass_shade'] if index % 4 in (0, 2) else m['glass_lit']
    frame.quad(lite, left + .09, right - .09, sash_bottom, sash_top, .053)
    frame.box(m['wood'], station - .024, station + .024, sash_bottom, sash_top, .055, .088)
    for h in (1.66, 2.10, sash_top):
        frame.box(m['wood'], left + .09, right - .09, h - .018, h + .018, .055, .09)
    frame.quad(m['olive'], left + .092, right - .092, 2.61, 3.24, .062)
    for h in np.arange(3.27, top - .09, .087):
        frame.prism(m['louver'], [(float(left + .091), float(h)), (float(right - .091), float(h)),
                                  (float(right - .091), float(h + .031)), (float(left + .091), float(h + .031))],
                    .063, .094)
    if index % 4 != 1:
        security_mesh(frame, m['iron'], left + .10, right - .10, sash_bottom + .015, 2.54, .11)


def gable_windows(frame, m):
    for station in (2.5, 9.5):
        left, right = station - .85, station + .85
        frame.quad(m['recess'], left, right, .16, 3.34, .049)
        frame_border(frame, m['cream'], left - .115, right + .115, .147, 3.46, .138, .014, .116)
        frame.box(m['wood'], left + .09, right - .09, .16, 1.66, .056, .092)
        frame.box(m['olive'], left + .17, right - .17, .25, 1.55, .091, .103)
        frame.box(m['iron'], right - .234, right - .15, 1.37, 1.422, .103, .126)
        frame.box(m['wood'], left + .073, right - .073, 2.91, 3.026, .068, .106)
        security_mesh(frame, m['iron'], left + .08, right - .08, 1.77, 2.90, .101)
        frame.quad(m['glass_shade'], left, right, 4.53, 6.62, .048)
        frame_border(frame, m['cream'], left - .14, right + .14, 4.40, 6.77, .15, .013, .117)
        frame_border(frame, m['wood'], left + .04, right - .04, 4.56, 6.57, .055, .046, .087)
        frame.box(m['wood'], station - .052, station + .052, 4.57, 6.566, .067, .095)
        frame.box(m['wood'], left + .072, right - .072, 5.55, 5.622, .067, .094)
        frame.box(m['cream'], left - .17, right + .17, 4.384, 4.448, .033, .168)


def corrugated_slope(frame, bucket, width):
    # Wrap the visible slope of the existing hipped roof with folded sheet ribs.
    eave, ridge_height, overhang, half_depth = 4.60, 6.60, .70, 4.45
    folds = math.ceil((width + 2 * overhang) / .176)
    pitch = (width + 2 * overhang) / folds
    profile = ((0, 0), (.29, 0), (.43, .039), (.69, .039), (.82, 0), (1, 0))

    def roof_point(a, height, fraction):
        inward = min(a + overhang, width + overhang - a, half_depth) * fraction
        elevation = eave + (ridge_height - eave) * inward / half_depth + .027 + height
        return frame.p(a, elevation, overhang - inward)

    for fold in range(folds):
        a = -overhang + fold * pitch
        for (u0, h0), (u1, h1) in zip(profile, profile[1:]):
            lo, hi = a + u0 * pitch, a + u1 * pitch
            bucket.face([roof_point(lo, h0, 0), roof_point(hi, h1, 0), roof_point(hi, h1, 1),
                         roof_point(lo, h0, 1)], (0, 0, 1))


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame, M, WEA

    colors = {
        'wall': (.36, .405, .35), 'base': (.285, .309, .267), 'cream': (.802, .716, .546),
        'cap': (.722, .634, .49), 'recess': (.127, .141, .124), 'wood': (.239, .304, .239),
        'olive': (.309, .378, .276), 'louver': (.263, .306, .247), 'iron': (.225, .254, .220),
        'glass_shade': (.192, .226, .196), 'glass_lit': (.249, .284, .251),
        'roof': (.423, .377, .320), 'eave': (.269, .246, .210),
    }
    m = {key: Bucket(f'HillRoadGreenHall_{key}', M(f'hill_road_green_hall_{key}', color, .85,
                                                  **(WEA if key not in ('recess', 'iron') else {})), uv=.72)
         for key, color in colors.items()}
    long, end = Frame(LONG_FACE, TANGENT, OUTWARD), Frame(GABLE_FACE, TANGENT, OUTWARD)
    for frame, length, eave in ((long, LONG_WIDTH, 4.60), (end, GABLE_WIDTH, 7.60)):
        frame.quad(m['wall'], .005, length - .005, .05, eave, .034)
        frame.quad(m['base'], .005, length - .005, .07, .895, .039)
        frame.box(m['cream'], .01, length - .01, .865, .922, .039, .105)
        frame.box(m['cream'], .025, length - .025, .123, .183, .039, .083)
        for a in (.03, length - .148):
            frame.box(m['cream'], a, a + .118, .16, eave, .032, .113)
    for index, station in enumerate(np.linspace(1.47, 25.60, 10)):
        hall_window(long, m, float(station), index)
        if index:
            a = float(station - 1.346)
            frame_width = .063
            long.box(m['cream'], a - frame_width, a + frame_width, .17, .87, .046, .089)
    gable_windows(end, m)
    for a in (1.35, 3.60, 8.43, 10.65):
        end.box(m['cream'], a - .046, a + .046, .16, .87, .04, .089)
    end.box(m['cream'], .0, GABLE_WIDTH, 7.42, 7.56, .023, .143)
    end.box(m['eave'], -.10, GABLE_WIDTH + .10, 7.54, 7.61, .120, .179)
    corrugated_slope(long, m['roof'], LONG_WIDTH)
    long.box(m['eave'], -.70, LONG_WIDTH + .70, 4.53, 4.64, .651, .727)
    result = []
    for bucket in m.values():
        if not bucket.v:
            continue
        low_vertices = np.asarray([(x, -y) for x, y, height in bucket.v if height < 4.5])
        if len(low_vertices) and keep_out.mask(low_vertices).any():
            raise ValueError(f'{bucket.name} reaches the protected Hill Road carriageway.')
        obj = bucket.build(collection)
        obj.name = bucket.name
        obj['bandra_section'] = 'architecture'
        result.append(obj)
    return result
