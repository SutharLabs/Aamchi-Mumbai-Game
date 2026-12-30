"""Reference frontage and curbside fittings between the court and St. Peter's KG."""

import math
import random

import numpy as np


WALL_OFFSET = -4.54
KG_STATION = 91.1
KG_HALF_OPENING = 1.83
SERVICE_STATION = 76.7
SERVICE_HALF_OPENING = 1.28
GRADE = .15


def street_frame(keep_out, station, offset):
    from L2_facades import Frame

    path = np.asarray(keep_out.roads[1])
    index = min(max(np.searchsorted(path[:, 0], station) - 1, 0), len(path) - 2)
    start, end = path[index:index + 2]
    tangent = (end - start) / np.linalg.norm(end - start)
    across = np.array((-tangent[1], tangent[0]))
    center = np.array((station, np.interp(station, path[:, 0], path[:, 1])))
    origin = center + offset * across
    return Frame(origin, tangent, across if offset < 0 else -across)


def wall_segment(frame, models, solids, start, end, screen):
    from st_peters_retail_frontage import bar

    span = end - start
    count = max(1, math.ceil(span / .37))
    step = span / count
    frame.box(models['mortar'], start, end, .02, 1.115, -.16, .08)
    frame.box(solids, start, end, .02, 1.115, -.16, .08, 'FKLRTB')
    frame.box(models['cap'], start - .027, end + .027, 1.09, 1.225, -.192, .11)
    rng = random.Random(round(frame.o[0] * 1000))
    stone_colors = ('stone_light', 'stone', 'stone_dark')
    for row in range(4):
        for i in range(count):
            left = start + i * step + rng.uniform(.010, .043)
            right = start + (i + 1) * step - rng.uniform(.010, .034)
            bottom = .105 + .239 * row + rng.uniform(-.021, .027)
            top = bottom + rng.uniform(.151, .201)
            bevel = min(.071, .23 * (right - left))
            outline = ((left, bottom + .038), (left + bevel, bottom), (right - bevel, bottom + .014),
                       (right, bottom + .078), (right - .022, top - .02), (left + bevel * .85, top))
            frame.prism(models[stone_colors[rng.randrange(3)]], outline, .079, .095)
    if not screen:
        return
    bottom, top = 1.229, 2.30
    for height in (bottom, bottom + .35, top):
        frame.box(models['grille'], start, end, height, height + .025, -.016, .010)
    for t in np.arange(start + .01, end, 1.56):
        frame.box(models['grille_dark'], t, t + .033, bottom, top + .04, -.026, .023)
    for row in range(4):
        low = bottom + row * .257
        for pos in np.arange(start + (row % 2) * .11, end - .20, .215):
            bar(frame, models['grille'], pos, low, pos + .20, low + .248, .013, .023)
            bar(frame, models['grille'], pos + .198, low, pos, low + .248, .013, .023)


def gate_leaf(frame, models, solids, hinge, direction):
    from L2_facades import Frame
    from st_peters_retail_frontage import bar

    point = frame.p(hinge, 0., .02)
    origin = (point[0], -point[1])
    angle = math.radians(56)
    tangent = np.array((frame.tb[0], -frame.tb[1]))
    outward = np.array((frame.nb[0], -frame.nb[1]))
    along = tangent * math.cos(angle) * direction - outward * math.sin(angle)
    leaf = Frame(origin, along, (-along[1], along[0]))
    length = 1.70
    leaf.box(solids, .00, length, GRADE + .035, .98, -.031, .031, 'FKLRTB')
    leaf.box(models['gate'], .00, length, GRADE + .035, .89, -.034, .035)
    for a in (.00, length - .043):
        leaf.box(models['gate_dark'], a, a + .044, GRADE + .03, 2.15, -.038, .041)
    for h in (.19, .89, 2.10):
        leaf.box(models['gate_dark'], .01, length -.01, h, h + .042, -.035, .044)
    for a in np.arange(.12, length -.09, .17):
        bar(leaf, models['gate_dark'], .09, .89, a, 2.11, .007, .026)
    for a in np.arange(.50, length -.1, .235):
        bar(leaf, models['gate_dark'], .09, .90, length -.035, a + .58, .009, .024)
    leaf.quad(models['cloth'], .44, 1.23, .94, 1.41, .050)


def kg_gate(frame, models, solids):
    from bandra_studio import write_sign

    half = KG_HALF_OPENING
    for a in (-half - .145, half + .006):
        frame.box(models['mortar'], a - .085, a + .225, .05, 1.64, -.198, .187)
        frame.box(solids, a - .085, a + .225, .05, 1.64, -.198, .187, 'FKLRTB')
        frame.box(models['cap'], a - .110, a + .254, 1.609, 1.770, -.23, .22)
    for a in (-half + .011, half - .075):
        frame.box(models['gate_dark'], a, a + .064, .15, 3.24, -.052, .044)
    frame.box(models['board'], -half - .05, half + .05, 2.83, 3.28, -.045, .063)
    write_sign(frame, models['gate_dark'], "ST. PETER'S KG", 0, 2.921, .069, 3.37, .250)
    gate_leaf(frame, models, solids, -half + .09, 1)
    gate_leaf(frame, models, solids, half - .09, -1)
    ramp = [frame.p(-half + .10, .152, .21), frame.p(half - .10, .152, .21),
            frame.p(half - .10, .028, -1.18), frame.p(-half + .10, .028, -1.18)]
    for model in (models['cap'], solids):
        model.face(ramp, (0., 0., 1.))
    frame.box(models['biscuit'], half + .71, half + 1.31, 1.46, 1.77, .029, .051)
    write_sign(frame, models['gate_dark'], 'New Life Group', half + 1.01, 1.55, .055, .51, .083)
    frame.box(models['board'], -half - 2.10, -half - 1.27, 1.36, 1.58, .030, .052)
    write_sign(frame, models['red'], 'NO PARKING', -half - 1.685, 1.41, .055, .67, .102)
    center = half + 1.59
    plaque = tuple((center + math.cos(i * math.tau / 8) * .143, 1.62 + math.sin(i * math.tau / 8) * .129)
                   for i in range(8))
    frame.prism(models['red'], plaque, .033, .053)
    write_sign(frame, models['board'], 'CCTV', center, 1.577, .058, .219, .073)


def service_leaves(frame, models, solids):
    half = SERVICE_HALF_OPENING
    frame.box(models['service'], -half, half, GRADE, 1.735, -.035, .06)
    frame.box(solids, -half, half, GRADE, 1.735, -.036, .060, 'FKLRTB')
    for x in np.arange(-half + .054, half -.037, .139):
        frame.box(models['service_rib'], x, x + .027, GRADE + .07, 1.672, .062, .086)
    frame.box(models['grille_dark'], -.026, .026, .175, 1.714, .061, .093)


def court_props(keep_out, models, solids):
    from bandra_studio import write_sign

    marker = street_frame(keep_out, 84.9, 5.68)
    marker.box(models['grille_dark'], -.030, .030, .15, 2.37, -.031, .031)
    marker.box(solids, -.028, .028, .15, 2.37, -.030, .030, 'FKLRTB')
    for mat, radius, depth in (('grille_dark', .208, .034), ('red', .196, .041), ('board', .151, .047)):
        disk = tuple((math.cos(i * math.tau / 32) * radius, 2.18 + math.sin(i * math.tau / 32) * radius)
                     for i in range(32))
        marker.prism(models[mat], disk, depth, depth + .004)
    write_sign(marker, models['grille_dark'], 'P', 0, 2.058, .055, .128, .186)
    marker.prism(models['red'], ((-.138, 2.062), (-.115, 2.041), (.141, 2.302), (.119, 2.323)), .060, .064)

    box = street_frame(keep_out, 86.15, 6.20)
    box.box(models['grille_dark'], -.052, .052, .02, 2.034, -.050, .050)
    box.box(solids, -.049, .049, .02, 2.034, -.048, .048, 'FKLRTB')
    box.box(models['board'], -.128, .128, .665, 1.015, .021, .149)
    box.box(models['cap'], -.145, .145, .997, 1.031, .011, .155)
    box.box(models['grille_dark'], -.012, .012, .16, .668, .054, .075)
    box.box(models['red'], .04, .069, .493, .667, .055, .074)

    drain = street_frame(keep_out, 83.35, 5.38)
    slab = [(drain.p(a, .154, d)) for a, d in ((-.260, -.159), (.260, -.159), (.260, .159), (-.260, .159))]
    models['grille_dark'].face(slab, (0., 0., 1.))
    for a in np.arange(-.232, .235, .052):
        models['cap'].face([drain.p(a, .157, -.159), drain.p(a + .015, .157, -.159),
                            drain.p(a + .015, .157, .159), drain.p(a, .157, .159)], (0., 0., 1.))


def court_finish(models):
    from L2_facades import Frame

    # The existing wall collision supplies this measured road-facing plane.
    start = np.array((75.50, -481.38))
    end = np.array((105.30, -474.60))
    width = float(np.linalg.norm(end - start))
    tangent = (end - start) / width
    panel = Frame(start, tangent, (tangent[1], -tangent[0]))
    panel.quad(models['court_yellow'], .00, width, .091, 1.27, .008)
    for index, a in enumerate(np.arange(.75, width - 1.0, 1.85)):
        height = .61 + .14 * (index % 4)
        half = .21 + .09 * (index % 3)
        tower = [(a - half, .095), (a + half, .095), (a + half, height - .15),
                 (a + half * .58, height - .15), (a + half * .56, height),
                 (a - half * .61, height), (a - half * .62, height - .15), (a - half, height - .15)]
        models['court_paint'].face([panel.p(x, y, .011) for x, y in tower], panel.nb)
        for j in range(2):
            left = a -.098 + j * .105
            panel.quad(models['court_yellow'], left, left + .034, .42, .53, .013)
    rng = random.Random(80456)
    for a in np.arange(.20, width - .16, .53):
        streak = rng.uniform(.07, .13)
        panel.quad(models['court_hem'], a, a + streak, .095, rng.uniform(.16, .42), .015)


def deposits(keep_out, models):
    rng = random.Random(83159)
    for x, offset, spread in ((78.2, -4.27, 1.10), (87.2, -4.32, .69), (94.65, -4.27, .69),
                               (81.4, 5.55, .95), (87.4, 5.58, .83), (97.5, 5.55, 1.20)):
        frame = street_frame(keep_out, x, offset)
        for i in range(13):
            a = rng.uniform(-spread, spread)
            d = rng.uniform(-.14, .14)
            size = rng.uniform(.010, .032)
            model = models['leaf'] if i % 3 else models['grit']
            model.face([frame.p(a - size, .154 + i * .00009, d + .02),
                        frame.p(a, .155 + i * .00009, d - size),
                        frame.p(a + size * 1.2, .154 + i * .00009, d + .013)], (0., 0., 1.))


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M, WEA
    from hill_waroda_plaza_reference import physical_road_overlap

    palette = {
        'mortar': (.250, .273, .273), 'cap': (.403, .405, .389),
        'stone': (.552, .566, .529), 'stone_light': (.706, .716, .679), 'stone_dark': (.455, .470, .438),
        'grille': (.659, .589, .388), 'grille_dark': (.249, .268, .226),
        'gate': (.313, .432, .353), 'gate_dark': (.187, .294, .216),
        'service': (.253, .403, .404), 'service_rib': (.277, .437, .426),
        'board': (.844, .840, .762), 'biscuit': (.738, .651, .367), 'red': (.724, .234, .218),
        'cloth': (.156, .141, .151), 'leaf': (.514, .371, .199), 'grit': (.554, .502, .396),
        'court_yellow': (.747, .611, .258), 'court_paint': (.256, .248, .209), 'court_hem': (.503, .460, .324),
    }
    models = {name: Bucket(name, M(f'st_peters_waroda_{name}', color, .88,
                                    **(WEA if name in {'mortar', 'cap', 'stone', 'stone_light',
                                                        'stone_dark', 'court_yellow', 'court_hem'} else {})),
                           uv=.78) for name, color in palette.items()}
    solid = Bucket('solid', models['mortar'].mat)
    frame = street_frame(keep_out, SERVICE_STATION, WALL_OFFSET)
    kg = street_frame(keep_out, KG_STATION, WALL_OFFSET)
    middle = (np.asarray(kg.o) - np.asarray(frame.o)) @ np.asarray(frame.t)
    for a, b, screen in ((-4.5, -SERVICE_HALF_OPENING, False), (SERVICE_HALF_OPENING, 4.20, False),
                         (4.20, middle - KG_HALF_OPENING - .10, True),
                         (middle + KG_HALF_OPENING + .06, middle + 9.8, True)):
        wall_segment(frame, models, solid, a, b, screen)
    kg_gate(kg, models, solid)
    service_leaves(frame, models, solid)
    court_props(keep_out, models, solid)
    court_finish(models)
    deposits(keep_out, models)

    for name, material in (*models.items(), ('collision', solid)):
        if not material.v:
            continue
        points = np.asarray(material.v)
        ground = points[points[:, 2] < 2.55][:, :2] * (1, -1)
        if len(ground) and physical_road_overlap(ground, keep_out):
            raise ValueError(f'St Peter’s Road {name} reaches the protected travel lane.')
        obj = material.build(collection)
        obj.name = f'V1_StPetersWarodaProps_{name}'
        obj['bandra_section'] = 'collision' if name == 'collision' else 'architecture'
        obj['bandra_collision'] = name == 'collision'
        yield obj
