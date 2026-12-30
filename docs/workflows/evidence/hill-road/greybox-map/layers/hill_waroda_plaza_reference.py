"""Grounded frontage fixtures confirmed in the Cell City crossing views."""

import math

import numpy as np


FOREGROUND_TREE = (8.17, -515.18)
COURT_MAST = (35.02, -489.87)
CABINET = (4.43, -512.05)
STREETLIGHT = (4.40, -511.15)
CCTV_POLE = (4.36, -510.42)
OLD_CABINET = (8.20, -512.15)
OLD_POLE = (8.31, -510.31)
TANGENT = (0.0588, 0.99827)
OUTWARD = (-TANGENT[1], TANGENT[0])
GRADE = 0.15


def stock_face_mask(points, material):
    midpoint = points[:, :, [0, 2]].mean(axis=1)
    if material in {'mat_V1_ranwar_broadleaf_bark', 'mat_V1_tree_canopy', 'mat_V1_ranwar_palm_bark'}:
        return np.linalg.norm(midpoint - FOREGROUND_TREE, axis=1) < 7.1
    if material in {'mat_L3_lamp_metal', 'mat_L3_lamp_housing', 'mat_L3_lamp_lens', 'mat_L3_concrete'}:
        return np.linalg.norm(midpoint - COURT_MAST, axis=1) < 1.85
    if material.startswith('mat_L2_hill_waroda_reference_'):
        # The local refresh may start with the earlier cabinet and combined pole.
        return ((np.linalg.norm(midpoint - OLD_CABINET, axis=1) < .46)
                | (np.linalg.norm(midpoint - OLD_POLE, axis=1) < .40))
    return np.zeros(len(points), dtype=bool)


def collision_face_mask(points):
    height = points[:, :, 1]
    xy = points[:, :, [0, 2]]
    has_wall = (np.ptp(height, axis=1) > .035) & (height.max(axis=1) <= 2.58)
    old_cabinet = ((points >= (7.98, .149, -512.50))
                   & (points <= (8.42, 1.271, -511.80))).all(axis=(1, 2))
    old_pole = ((points >= (8.252, .149, -510.371))
               & (points <= (8.368, 2.541, -510.249))).all(axis=(1, 2))
    return (old_cabinet | old_pole
            | (has_wall & ((np.linalg.norm(xy - FOREGROUND_TREE, axis=2).max(axis=1) < .61)
                           | (np.linalg.norm(xy - COURT_MAST, axis=2).max(axis=1) < .62))))


def streetlight(frame, parts, solid):
    from hill_waroda_convent_reference import _pole

    # The round silver pole has a short outreach above the shop sign.
    for low, high, widths in ((GRADE, .26, (.102, .083)), (.245, 2.2, (.083, .064)),
                              (2.2, 5.86, (.064, .041)), (5.86, 6.18, (.041, .035))):
        _pole(frame, parts['galvanised'], (0, low, 0), (0, high, 0), widths, sides=12)
    for a, b, widths in (((0, 6.09, 0), (-.03, 6.29, .18), (.036, .032)),
                          ((-.03, 6.29, .18), (-.08, 6.37, .46), (.032, .027)),
                          ((-.08, 6.37, .46), (-.08, 6.37, 1.06), (.027, .021))):
        _pole(frame, parts['galvanised'], a, b, widths, sides=10)
    frame.box(parts['conduit'], -.186, .026, 6.328, 6.435, .955, 1.435)
    frame.box(parts['light_lens'], -.161, .001, 6.317, 6.334, 1.056, 1.404)
    frame.box(solid, -.082, .082, GRADE, 2.58, -.080, .080)

    # Two pale control boxes and their dark flex are visible on the shaft.
    for y, width, height in ((.94, .29, .33), (1.75, .33, .37)):
        frame.box(parts['control_box'], -width / 2, width / 2, y, y + height, .026, .142)
        frame.box(parts['conduit'], -.016, .006, y - .28, y, .070, .085)
        frame.box(parts['conduit'], .07, .10, y + height * .49, y + height * .53, .141, .147)
        frame.box(parts['pole'], -width / 2, width / 2, y + height, y + height + .018, .022, .149)


def cctv(mast, parts, solid):
    from bandra_studio import write_sign

    mast.box(parts['pole'], -.092, .092, GRADE, 4.9, -.081, .081)
    mast.box(solid, -.092, .092, GRADE, 2.58, -.081, .081)
    for height in (2.64, 4.0):
        mast.box(parts['galvanised'], -.102, .106, height, height + .045, -.090, .090)
    mast.box(parts['conduit'], -.025, .025, 4.04, 4.093, .043, .53)
    mast.box(parts['conduit'], -.045, .046, 4.064, 4.179, .47, .53)
    mast.box(parts['control_box'], -.079, .078, 4.126, 4.277, .377, .648)
    mast.box(parts['control_box'], -.093, .091, 4.264, 4.30, .423, .681)
    mast.box(parts['conduit'], -.065, .064, 4.146, 4.249, .648, .656)
    disc = [(math.cos(i * math.tau / 18) * .039, 4.197 + math.sin(i * math.tau / 18) * .039)
            for i in range(18)]
    mast.prism(parts['camera_lens'], disc, .654, .660)

    # Reproduce the readable no-parking board outside the electrical boxes.
    mast.box(parts['control_box'], -.205, .205, 2.40, 2.765, .076, .094)
    mast.quad(parts['sign_yellow'], -.186, .186, 2.473, 2.744, .096)
    mast.quad(parts['sign_red'], -.186, .186, 2.421, 2.492, .098)
    for color, radius, depth in (('sign_red', .103, .098), ('control_box', .078, .102)):
        disc = [(math.cos(i * math.tau / 32) * radius, 2.613 + math.sin(i * math.tau / 32) * radius)
                for i in range(32)]
        mast.prism(parts[color], disc, depth, depth + .002)
    write_sign(mast, parts['conduit'], 'P', 0, 2.55, .108, .13, .115)
    mast.prism(parts['sign_red'], ((-.079, 2.551), (-.065, 2.533), (.079, 2.673), (.065, 2.691)), .111, .113)
    write_sign(mast, parts['control_box'], 'NO PARKING', 0, 2.436, .105, .339, .042)


def physical_road_overlap(points, keep_out):
    # The normal model setback reserves the whole footpath at this junction.
    # These surveyed fixtures sit in the narrower strip outside the actual lane.
    for (path, _), half in zip(keep_out.paths, keep_out.path_half_widths, strict=True):
        for a, b in zip(path, path[1:]):
            if len(keep_out.segment_mask(points, a, b, half)):
                return True
    return False


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame, M, WEA

    palette = {
        'cabinet': (.82, .265, .112), 'cabinet_edge': (.48, .157, .068),
        'pole': (.409, .426, .405), 'conduit': (.166, .185, .169),
        'paper': (.69, .64, .455), 'sign_red': (.64, .106, .102),
        'galvanised': (.57, .615, .628), 'control_box': (.72, .73, .68),
        'light_lens': (.83, .867, .874), 'camera_lens': (.125, .159, .18),
        'sign_yellow': (.847, .662, .22),
    }
    models = {name: Bucket(name, M(f'hill_waroda_reference_{name}', color, .86,
                                    **(WEA if name == 'pole' else {})))
              for name, color in palette.items()}
    solid = Bucket('solid', models['pole'].mat)
    cabinet = Frame(CABINET, TANGENT, OUTWARD)
    for part in (models['cabinet'], solid):
        cabinet.box(part, -.34, .34, GRADE, 1.27, -.169, .155)
    cabinet.box(models['cabinet_edge'], -.36, .36, 1.26, 1.322, -.186, .174)
    cabinet.box(models['pole'], -.35, .35, GRADE, .27, -.174, .164)
    cabinet.box(models['cabinet_edge'], -.011, .008, .293, 1.253, .157, .167)
    for x, y, dw, dh in ((-.232, .63, .15, .23), (.057, .48, .20, .28), (.10, .96, .16, .145)):
        cabinet.quad(models['paper'], x, x + dw, y, y + dh, .160)
    streetlight(Frame(STREETLIGHT, TANGENT, OUTWARD), models, solid)
    cctv(Frame(CCTV_POLE, TANGENT, OUTWARD), models, solid)

    for name, model in (*models.items(), ('collision', solid)):
        points = np.asarray(model.v)
        ground = points[points[:, 2] < 2.6][:, :2] * (1, -1)
        if len(ground) and physical_road_overlap(ground, keep_out):
            raise ValueError(f'The Cell City {name} fixture enters a protected carriageway.')
        obj = model.build(collection)
        obj.name = f'V1_HillWarodaReference_{name}'
        obj['bandra_section'] = 'collision' if name == 'collision' else 'props'
        obj['bandra_collision'] = name == 'collision'
        yield obj
