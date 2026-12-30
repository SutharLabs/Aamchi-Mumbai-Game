"""Curved blue-glass Landmark Building frontage at 136 Hill Road."""

import math

import numpy as np


LANDMARK_WAY = 545621118
CURVE = (
    (-13.81, -403.51), (-11.93, -403.48), (-9.77, -403.13),
    (-8.41, -402.90), (-7.36, -402.51), (-6.23, -401.79),
    (-5.45, -401.08), (-4.59, -400.16), (-3.80, -399.13),
    (-3.11, -397.88), (-2.90, -396.85),
)
REAR = ((-3.11, -393.42), (-14.15, -393.71))
ROOF = 17.96


def stock_face_mask(points, material):
    """Retire the old two-storey render shell and its trim at this footprint only."""
    if not material.startswith(('mat_L2_', 'mat_L3_', 'mat_V1_mat_shop3d_', 'mat_V1_mat_bandra_')):
        return np.zeros(len(points), dtype=bool)
    from shapely import contains_xy
    from shapely.geometry import Polygon

    footprint = Polygon((*CURVE, *REAR)).buffer(0.45)
    mid = points.mean(axis=1)
    local = ((mid[:, 0] > -14.65) & (mid[:, 0] < -2.4) & (mid[:, 2] > -404.0) & (mid[:, 2] < -392.9)
             & (points[:, :, 1].max(axis=1) > 0.20) & (points[:, :, 1].max(axis=1) < 10.0))
    selected = np.flatnonzero(local)
    local[selected] &= contains_xy(footprint, mid[selected, 0], mid[selected, 2])
    return local


def build(collection, scene, keep_out):
    from bandra_studio import write_sign
    from L2_facades import Bucket, Frame, M, WEA

    mapped = next(row['fp'] for row in scene['buildings'] if row['way'] == LANDMARK_WAY)
    if {tuple(point) for point in mapped} != set((*CURVE, *REAR)):
        raise ValueError('The footprint at 136 Hill Road has changed.')
    palette = {
        'mortar': ((0.69, 0.64, 0.54), 0.92, WEA), 'cornice': ((0.84, 0.77, 0.61), 0.83, WEA),
        'black': ((0.19, 0.19, 0.18), 0.79, WEA), 'mullion': ((0.14, 0.22, 0.25), 0.66, {}),
        'shutter': ((0.36, 0.34, 0.30), 0.84, WEA), 'slat': ((0.48, 0.45, 0.39), 0.88, WEA),
        'glass_a': ((0.214, 0.39, 0.49), 0.27, {}), 'glass_b': ((0.173, 0.34, 0.46), 0.25, {}),
        'glass_c': ((0.24, 0.42, 0.53), 0.29, {}), 'spandrel': ((0.175, 0.27, 0.31), 0.42, {}),
        'green': ((0.30, 0.53, 0.46), 0.81, WEA), 'pink_card': ((0.68, 0.46, 0.56), 0.84, WEA),
        'yellow_card': ((0.72, 0.65, 0.40), 0.82, WEA), 'ink': ((0.87, 0.86, 0.77), 0.73, {}),
        'roof': ((0.36, 0.34, 0.31), 0.88, WEA),
    }
    m = {key: Bucket(f'Landmark_{key}', M(f'hill_landmark_{key}', color, roughness, **maps), uv=2.6)
         for key, (color, roughness, maps) in palette.items()}

    def world(point, height):
        return point[0], -point[1], height

    def frame_for(first, last):
        length = math.dist(first, last)
        direction = tuple((b - a) / length for a, b in zip(first, last, strict=True))
        return Frame(first, direction, (direction[1], -direction[0])), length

    centroid = np.mean((*CURVE, *REAR), axis=0)
    lip = [tuple(point + (point - centroid) * 0.018) for point in map(np.asarray, (*CURVE, *REAR))]
    for index, (first, last) in enumerate(zip(lip, (*lip[1:], lip[0]))):
        f, length = frame_for(first, last)
        f.quad(m['roof'], 0.0, length, 17.52, ROOF, 0.0)
        if index < len(CURVE)-1:
            f.box(m['black'], 0.0, length, 0.13, 3.41, -0.018, 0.008)
            f.quad(m['shutter'], 0.065, length-0.065, 0.24, 2.67, 0.023)
            for row in range(29):
                y = 0.25 + row * 0.082
                f.box(m['slat'], 0.065, length-0.065, y, y+0.023, 0.022, 0.045, faces='FTB')
            f.box(m['black'], 0.0, length, 2.68, 3.29, 0.012, 0.095)
            # The name is split only at a change in angle. The first and last strips remain attached.
            if index in (1, 8):
                write_sign(f, m['ink'], 'SAMSUNG', length / 2.0, 2.855, 0.099, length * 0.87, 0.225)
            for row in range(12):
                floor = 3.48 + row * 1.17
                top = floor + 1.17
                material = ('glass_a', 'glass_b', 'glass_a', 'glass_c')[(2 * row + index * 3 + row * index) % 4]
                if row in (1, 5, 9):
                    material = 'spandrel'
                f.quad(m[material], 0.0, length, floor, top, 0.013)
                f.box(m['mullion'], 0.0, length, floor, floor+0.045, 0.012, 0.035, faces='FTB')
            f.box(m['mullion'], 0.0, 0.041, 3.40, 17.54, 0.011, 0.047)
            if index == len(CURVE)-2:
                f.box(m['cornice'], length-0.09, length, 3.38, 17.68, 0.012, 0.066)
            if 1 <= index <= 8:
                f.quad(m['green'], 0.015, length-0.017, 6.26, 7.55, 0.039)
                if index in (2, 6):
                    write_sign(f, m['ink'], 'GEOJIT', length / 2.0, 6.70, 0.047, length * 0.84, 0.28)
            if 3 <= index <= 7:
                f.quad(m['pink_card' if index < 6 else 'yellow_card'], 0.064, length-0.046, 3.91, 4.87, 0.042)
                write_sign(f, m['black'], 'ACQUA'[index-3], length / 2, 4.18, 0.044, length * 0.45, 0.43)
        else:
            f.quad(m['mortar'], 0.0, length, 0.05, 17.62, 0.0)
            windows = max(1, int(length / 2.45))
            for index in range(windows):
                start = length * (index + 0.14) / windows
                end = length * (index + 0.83) / windows
                for floor in (3.74, 6.44, 9.14, 11.84, 14.54):
                    f.box(m['cornice'], start-0.065, end+0.065, floor-0.10, floor+1.72, 0.006, 0.032)
                    f.quad(m['glass_b'], start, end, floor, floor+1.58, 0.036)
                    middle = (start+end) / 2.0
                    f.box(m['mullion'], middle-0.015, middle+0.015, floor, floor+1.58, 0.036, 0.051)

    # Continuous projecting rails follow the bend without open joints between the glazed bays.
    for y, height, projection in ((3.30, 0.17, 0.028), (10.78, 0.155, 0.022), (16.12, 0.18, 0.024),
                                  (17.56, 0.33, 0.016)):
        outer = [tuple(point + (point - centroid) * projection) for point in map(np.asarray, lip)]
        for i, j in zip(range(len(lip)), (*range(1, len(lip)), 0), strict=True):
            frame, _ = frame_for(outer[i], outer[j])
            m['cornice'].face([world(outer[i], y), world(outer[j], y),
                              world(outer[j], y+height), world(outer[i], y+height)], frame.nb)
            m['cornice'].face([world(lip[i], y+height), world(outer[i], y+height),
                              world(outer[j], y+height), world(lip[j], y+height)], (0, 0, 1))
            m['cornice'].face([world(lip[i], y), world(outer[i], y),
                              world(outer[j], y), world(lip[j], y)], (0, 0, -1))
    m['roof'].face([world(point, ROOF) for point in lip], (0, 0, 1))

    for name, bucket in m.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj.name = f'V1_HillLandmark_{name}'
        obj['bandra_section'] = 'architecture'
        obj['clip_to_frontage'] = True
        obj['frontage_overhang_clearance_m'] = 4.5
        yield obj
