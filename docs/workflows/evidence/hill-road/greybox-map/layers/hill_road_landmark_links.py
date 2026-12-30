"""Join the pinned curved building to its photographed street context."""

import numpy as np


# The map pins the glass footprint and the next two blocks. These infill massing
# limits follow the joins visible in the three shared views at the same station.
HILL_RETURN = ((-3.28, -393.38), (-3.80, -387.02), (-4.09, -379.72))
TOWER_FACE = (-25.95, -404.16)
TOWER_WIDTH = 11.86
TOWER_RIGHT = -14.09
STREET_EDGE_Z = -411.95


def frame_between(start, end, outward):
    from L2_facades import Frame

    delta = np.array(end) - start
    length = float(np.linalg.norm(delta))
    return Frame(start, tuple(delta / length), outward), length


def glass_opening(frame, parts, start, end, low, high, depth):
    frame.box(parts['reveal'], start - .06, end + .06, low - .05, high + .065, depth - .05, depth)
    frame.quad(parts['glass'], start, end, low, high, depth + .006)
    middle = (start + end) * .5
    frame.box(parts['frame'], middle - .027, middle + .027, low, high, depth + .006, depth + .046)
    frame.box(parts['ledge'], start - .10, end + .10, low - .095, low, depth - .04, depth + .18)


def shutters(frame, parts, start, end, bottom, top, depth):
    frame.quad(parts['graphite'], start, end, bottom, top, depth)
    for y in np.arange(bottom+.045, top-.028, .092):
        frame.box(parts['shutter'], start+.026, end-.026, y, y+.025, depth, depth+.034, faces='FTB')


def build_hill_return(parts, solids):
    for side, (start, end) in enumerate(zip(HILL_RETURN, HILL_RETURN[1:])):
        delta = np.asarray(end) - start
        outward = tuple((delta / np.linalg.norm(delta))[[1, 0]] * (1, -1))
        frame, length = frame_between(start, end, outward)
        roof = 6.85 if side == 0 else 5.60
        frame.box(parts['white' if side == 0 else 'stone'], 0, length, 0, roof, -6.9, 0, faces='FKLRTB')
        frame.box(solids, .28, length-.28, .13, 3.40, -6.6, -.10, faces='FKLRTB')
        frame.box(parts['ledge'], -.035, length+.04, roof-.165, roof+.06, -7.04, .145)
        frame.box(parts['facing'], -.028, length+.026, 2.62, 3.26, -.08, .16)
        frame.box(parts['ledge'], 0, length, 3.26, 3.36, -.04, .32)
        for bay in range(3):
            start = length * (bay+.08) / 3
            end = length * (bay+.89) / 3
            shutters(frame, parts, start, end, .16, 2.63, .016)
            glass_opening(frame, parts, start+.18, end-.18, 3.81, 5.18 if side else 5.75, .027)
        for bay in (0, 1, 3):
            column = length * bay / 3
            frame.box(parts['white'], column-.074, column+.074, .09, 2.62, -.03, .13)


def build_beige_wing(parts, solids):
    from L2_facades import Frame

    front = Frame(TOWER_FACE, (1.0, 0.0), (0.0, -1.0))
    side = Frame((TOWER_RIGHT, -404.16), (0.0, 1.0), (1.0, 0.0))
    roof = 24.7
    front.box(parts['sand'], 0, TOWER_WIDTH, 0, roof, -10.60, 0, faces='FKLRTB')
    front.box(solids, .19, TOWER_WIDTH-.17, .12, 3.45, -10.50, -.06, faces='FKLRTB')
    front.box(parts['ledge'], -.12, TOWER_WIDTH+.05, roof-.16, roof+.10, -10.70, .195)
    front.box(parts['plinth'], 0, TOWER_WIDTH, .14, 1.15, 0, .07)
    # Piers frame a deep central service bay in the reference. The dark centre
    # is stepped back visually, with slabs returning from both balcony stacks.
    front.box(parts['reveal'], 3.74, 8.39, 3.40, 15.92, .019, .09)
    for x in (.09, 3.49, 8.39, 11.54):
        front.box(parts['ledge'], x, x+.30, 3.21, roof-.25, .03, .52)
    for level in range(7):
        floor = 3.42 + level * 2.89
        for a, b in ((.44, 3.45), (8.72, 11.50)):
            start, end = a+.12, b-.13
            front.box(parts['ledge'], a-.04, b+.04, floor, floor+.16, -.07, .92)
            glass_opening(front, parts, start, end, floor+.29, floor+2.18, .038)
            front.box(parts['railing'], a, b, floor+.23, floor+.90, .80, .84, faces='FK')
            front.box(parts['frame'], a-.06, b+.06, floor+.89, floor+.945, .80, .90)
            front.box(parts['white'], b-.71, b-.20, floor+.36, floor+.72, .08, .34)
            front.quad(parts['graphite'], b-.62, b-.27, floor+.409, floor+.664, .345)
        if level >= 4:
            for a, b in ((4.00, 5.39), (5.58, 7.05), (7.24, 8.17)):
                glass_opening(front, parts, a, b, floor+.29, floor+2.18, .039)
            front.box(parts['ledge'], 3.79, 8.40, floor, floor+.14, -.02, .49)
        else:
            front.quad(parts['shadow'], 4.08, 4.49, floor+.45, floor+2.28, .096)
            front.quad(parts['shadow'], 7.49, 7.91, floor+.50, floor+2.23, .096)
        for a, b in ((.58, 2.71), (5.01, 7.03), (7.80, 9.78)):
            glass_opening(side, parts, a, b, floor+.33, floor+2.24, .025)
            side.box(parts['ledge'], a-.067, b+.067, floor+.17, floor+.30, -.02, .27)
    # The return at the glass wing is a single seam with a narrow vertical trim.
    side.box(parts['sand'], .36, 5.35, .06, 17.91, -.03, .26, faces='FKLRTB')
    side.box(parts['ledge'], .36, .87, 3.17, 17.9, -.03, .28)


def build_manuel_edge(parts, solids):
    from L2_facades import Frame

    frontage = Frame((-9.05, STREET_EDGE_Z), (-1.0, 0.0), (0.0, -1.0))
    for start, end in ((1.15, 10.88), (14.26, 18.20), (23.58, 31.00)):
        frontage.box(parts['stone'], start, end, 0, .71, -.32, 0)
        frontage.box(parts['ledge'], start, end, .69, .78, -.36, .07)
        frontage.box(parts['frame'], start, end, .89, .944, -.17, -.115)
        frontage.box(parts['frame'], start, end, 1.91, 1.96, -.17, -.115)
        for pole in np.arange(start+.10, end-.08, .158):
            frontage.box(parts['frame'], pole, pole+.027, .75, 2.08, -.17, -.135)
        frontage.box(solids, start+.025, end-.025, .11, 1.66, -.31, -.03, faces='FKLRTB')
    for pole in (1.12, 10.94, 14.19, 18.18, 23.57, 31.00):
        frontage.box(parts['sand'], pole-.145, pole+.145, 0, 2.04, -.37, .038, faces='FKLRTB')
        frontage.box(parts['ledge'], pole-.165, pole+.165, 2.03, 2.095, -.43, .07)
    # Two small stalls share an awning behind the sidewalk. The main gate is
    # toward the corner, and a narrower passage ends the stalls farther along.
    for start, end in ((18.62, 20.06), (20.10, 21.82)):
        frontage.box(parts['facing'], start, end, .13, 2.26, -1.38, -.27, faces='FKLRTB')
        shutters(frontage, parts, start+.08, end-.08, .34, 1.99, -.26)
        frontage.box(solids, start, end, .15, 2.095, -1.31, -.28, faces='FKLRTB')
    frontage.box(parts['blue'], 18.51, 21.92, 2.25, 2.38, -1.5, .12)


def build_pedestrian_edges(parts, solids):
    # Knit the newly enclosed parcels to the existing 15 cm sidewalk. The
    # outline stops outside both carriageways and leaves the gates approachable.
    paving = (
        ((-10.74, -411.74), (-39.72, -411.74), (-39.72, -404.20), (-10.74, -404.20)),
        ((-3.31, -393.41), (-1.26, -393.41), (-.58, -379.88), (-4.07, -379.88)),
        ((-20.75, -428.25), (-22.48, -428.25), (-22.55, -429.66), (-20.85, -429.66)),
    )
    for index, outline in enumerate(paving):
        for bucket in (parts['pavers'] if index < 2 else parts['soil'], solids):
            for a, b, c in ((0, 1, 2), (0, 2, 3)):
                triangle = [(outline[vertex][0], -outline[vertex][1], .143) for vertex in (a, b, c)]
                bucket.face(triangle, (0, 0, 1))


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M, WEA
    from ranwar_v1_trees import plant_tree

    palette = {
        'white': (.74, .72, .65), 'sand': (.64, .575, .464), 'stone': (.45, .42, .368),
        'ledge': (.74, .695, .597), 'facing': (.302, .309, .294), 'reveal': (.398, .367, .318),
        'shadow': (.202, .203, .182), 'frame': (.227, .222, .198), 'graphite': (.269, .255, .233),
        'shutter': (.422, .392, .352), 'plinth': (.379, .367, .321), 'blue': (.191, .343, .403),
        'glass': (.228, .284, .297), 'railing': (.365, .417, .428),
        'pavers': (.566, .511, .446), 'soil': (.362, .310, .242),
    }
    parts = {key: Bucket(f'LandmarkLinks_{key}', M(f'hill_landmark_links_{key}', color,
                      .40 if key == 'glass' else .83, **({} if key in ('glass', 'railing') else WEA)), uv=2.8)
             for key, color in palette.items()}
    solids = Bucket('LandmarkLinks_Collision', parts['sand'].mat)
    build_hill_return(parts, solids)
    build_beige_wing(parts, solids)
    build_manuel_edge(parts, solids)
    build_pedestrian_edges(parts, solids)
    for key, bucket in (*parts.items(), ('collision', solids)):
        if not bucket.v:
            continue
        points = np.array(bucket.v)
        low = points[points[:, 2] < 4.5][:, (0, 1)] * (1, -1)
        if len(low) and keep_out.mask(low).any():
            raise ValueError(f'Landmark context {key} overlaps a protected road or access path.')
        obj = bucket.build(collection)
        obj.name = f'V1_HillLandmarkLinks_{key}'
        obj['bandra_section'] = 'collision' if key == 'collision' else 'architecture'
        obj['bandra_collision'] = key == 'collision'
        yield obj

    for index, (xz, style, height, radius, yaw) in enumerate((
        ((-2.42, -389.53), 'airy', 7.95, 3.28, .23), ((-20.91, -409.50), 'spreading', 11.4, 4.88, .72),
        ((-29.70, -409.62), 'upright', 9.80, 4.05, 1.16), ((-21.62, -428.90), 'mature', 12.10, 5.03, .32),
    ), 1):
        if keep_out.mask(np.asarray([xz])).any():
            raise ValueError('A Landmark context tree would obstruct the protected carriageway.')
        tree = plant_tree(collection, f'V1_tree_HillLandmarkLinks_{index}', xz, style, height, radius, yaw, .15)
        tree['bandra_section'] = 'vegetation'
        yield tree
