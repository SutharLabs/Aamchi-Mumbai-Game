"""Link the photographed market frontages on both sides of St. Peter’s Road."""

import math

import numpy as np

from st_peters_waroda_market_signs import write_market_label


MARKET_SCREEN = ((115.62, -485.25), (121.28, -484.30), (132.52, -483.57),
                 (141.92, -483.31), (149.36, -483.63))
COURT_SHED_FACE = ((115.92, -472.82), (120.99, -472.62))


def frontage(start, end, towards_road):
    from L2_facades import Frame

    length = math.dist(start, end)
    dx, dz = ((b - a) / length for a, b in zip(start, end, strict=True))
    return Frame(start, (dx, dz), (-towards_road * dz, towards_road * dx)), length


def stock_face_mask(points, material):
    if material not in {"mat_L2_wall_off_white", "mat_L2_iron", "mat_L2_concrete_light",
                        "mat_L2_glass", "mat_L2_shop_fascia", "mat_L2_facade_lod1_card",
                        "mat_V1_mat_bandra_plinth_dark"}:
        return np.zeros(len(points), dtype=bool)
    # This is the shutter beside the registered stair mouth at x=123.61.
    # Keep the host wall, doorway, roof and all of Jim-Me’s geometry.
    low = points.min(axis=1)
    high = points.max(axis=1)
    return ((low >= (121.10, .31, -473.41)) & (high <= (122.98, 3.14, -472.58))).all(axis=1)


def panel(frame, body, lip, a, b, lo, hi, depth):
    frame.box(body, a, b, lo, hi, depth - .054, depth)
    for y in (lo + .018, hi - .045):
        frame.quad(lip, a + .02, b - .02, y, y + .025, depth + .003)


def roll_shutter(frame, models, a, b, bottom, top, depth):
    frame.quad(models['shutter'], a, b, bottom, top, depth)
    for y in np.arange(bottom + .069, top - .025, .076):
        frame.box(models['shutter_rib'], a + .023, b - .023, y, y + .016, depth, depth + .014, faces='FT')
    for x in (a, b):
        frame.box(models['black'], x - .03, x + .03, bottom, top, depth - .02, depth + .026)


def awning(frame, models, a, b, height, reach):
    for i in range(math.ceil((b - a) / .167)):
        low, high = a + i * .167, min(b, a + (i + 1) * .167)
        y = height + (.021 if i % 3 else 0.0)
        p = frame.p
        mat = models['awning' if i % 5 else 'roof_dark']
        mat.face([p(low, y, .018), p(high, y, .018), p(high, y - .12, reach), p(low, y - .12, reach)], (0, 0, 1))
    frame.box(models['roof_dark'], a, b, height - .151, height - .113, reach - .019, reach + .02, faces='FBT')


def meraki(models, jimme_edge):
    from bandra_studio import write_sign

    frame, _ = frontage(*jimme_edge, -1)
    roll_shutter(frame, models, .19, 1.82, .14, 2.24, .155)
    frame.box(models['cream'], .12, 1.90, .10, .23, -.045, .169)
    # Its fascia runs above the open stair bay. Keep the trim off the door.
    panel(frame, models['black'], models['shutter_rib'], .055, 3.58, 2.41, 3.25, .195)
    write_sign(frame, models['white'], 'MERAKI', 1.385, 2.799, .205, 1.99, .271)
    write_market_label(frame, models['white'], 'meraki', 2.925, 2.820, .205, 1.05, .207)
    write_sign(frame, models['cream'], 'Satisfy your', 1.44, 2.591, .206, .95, .102)
    write_sign(frame, models['red'], 'Zing!', .77, 2.591, .206, .42, .116)
    awning(frame, models, .023, 3.58, 3.337, .58)
    frame.quad(models['cream'], .075, 3.54, 3.372, 5.93, .016)
    for center in (.91, 2.76):
        frame.box(models['stone'], center - .41, center + .41, 3.82, 5.10, .018, .052, faces='F')
        frame.quad(models['shutter'], center - .34, center + .34, 3.90, 5.036, .063)
        _window(frame, models, center, 3.879, .75, .98)


def _window(frame, models, center, bottom, width, height):
    a, b = center - width*.5, center + width*.5
    frame.quad(models['glass'], a + .046, b - .046, bottom + .048, bottom + height - .039, .074)
    for x in (a, center, b):
        frame.box(models['wood'], x - .023, x + .023, bottom, bottom + height, .067, .098, faces='FLR')
    for y in (bottom, bottom + height * .54, bottom + height):
        frame.box(models['wood'], a, b, y - .022, y + .022, .066, .097, faces='FTB')
    frame.box(models['stone'], a - .06, b + .06, bottom - .073, bottom - .023, -.013, .126, faces='FTB')


def linked_market_shops(models, jimme_edge, chemist_west_face):
    from bandra_studio import write_sign

    join, span = frontage(jimme_edge[1], chemist_west_face[0], -1)
    # The awning and beam bridge the storefront line at the parcel seam.
    # Leave the path beneath the join open where the side recess is obscured.
    awning(join, models, -.035, span + .035, 3.113, .31)
    join.box(models['stone'], .02, span - .019, 2.79, 3.061, -.235, .036)
    for x in (.087, span - .092):
        join.box(models['wood'], x - .021, x + .021, 2.605, 3.05, -.018, .169)

    frame, length = frontage(*chemist_west_face, -1)
    frame.quad(models['wall_old'], .07, length - .09, 3.363, 5.665, .028)
    for center in (1.51, 4.46, 7.05, 9.83):
        _window(frame, models, center, 4.12, .96, 1.19)
    for y in (3.91, 5.57):
        frame.box(models['stone'], .05, length - .09, y, y + .097, -.014, .176, faces='FTB')

    # The blank return next to Jim-Me’s reads as narrow hardware and grocery bays.
    for i, (a, b) in enumerate(((.12, 2.27), (2.45, 5.11), (5.25, 6.27))):
        frame.box(models['black'], a, b, .18, 2.73, -.017, .039)
        frame.box(models['wood'], a, a + .074, .13, 2.65, .04, .14)
        frame.box(models['wood'], b - .075, b, .13, 2.65, .04, .14)
        for y in (.38, .91, 1.35, 1.83):
            frame.box(models['wood'], a + .089, b - .089, y, y + .075, .05, .21)
            for j, x in enumerate(np.arange(a + .13, b - .15, .20)):
                finish = ('cream', 'blue', 'mustard', 'red')[(j + i) % 4]
                frame.box(models[finish], x, x + .105, y + .075, y + .225, .076, .187)
        awning(frame, models, a - .046, b + .071, 3.09 + i * .052, .34)

    tea_a, tea_b = 6.38, 8.89
    panel(frame, models['black'], models['wood'], tea_a, tea_b, 2.36, 2.98, .155)
    write_market_label(frame, models['mustard'], 'nagori', (tea_a + tea_b) * .5, 2.575, .164, 2.29, .337)
    write_sign(frame, models['cream'], 'NAGORI TEA CENTRE', 7.075, 2.414, .167, 1.12, .083)
    frame.quad(models['black'], tea_a + .073, tea_b - .07, .14, 2.35, .038)
    for x in (tea_a, tea_b - .113):
        frame.box(models['white'], x, x + .113, .095, 2.39, .036, .164)
    frame.box(models['stone'], tea_a + .20, tea_b - .164, .77, .881, .09, .35)
    for i, x in enumerate((6.78, 7.09, 7.37)):
        frame.box(models['glass'], x, x + .137, .881, 1.062 + i * .018, .151, .255)
        frame.box(models['red'], x - .003, x + .139, 1.062 + i * .018, 1.088 + i * .018, .141, .266)
    awning(frame, models, 6.30, 8.96, 3.24, .37)

    # Tarp-covered counter by the bend, short of the pharmacy’s separate frontage.
    frame.quad(models['cream'], 9.01, length - .407, .08, 1.10, .083)
    frame.quad(models['black'], 9.01, length - .407, 1.10, 2.21, .057)
    frame.box(models['stone'], 8.97, length - .41, 1.081, 1.18, .018, .275)
    awning(frame, models, 8.91, length - .366, 2.458, .36)
    drape(frame, models['blue_dark'], 9.12, length - .33, 3.28, 5.73, .16)


def drape(frame, cloth, a, b, bottom, top, depth):
    def p(u, v):
        roll = (math.sin(u * 25 + 2.4 * v) * .047 + math.sin(u * 58 - v * 5) * .016) * math.sin(math.pi * u)
        slack = .18 * math.sin(math.pi * u) * (1 - v) - .10 * math.sin(math.pi * u) * v
        return frame.p(a + (b - a) * u, bottom + (top - bottom) * v + slack, depth + roll)

    for i in range(18):
        lo, hi = i / 18, (i + 1) / 18
        for j in range(4):
            v, w = j / 4, (j + 1) / 4
            cloth.face([p(lo, v), p(hi, v), p(hi, w), p(lo, w)], frame.nb)


def market_gate(frame, models, a, b):
    from bandra_studio import write_sign

    panel(frame, models['white'], models['roof_dark'], a, b, 1.116, 2.015, .163)
    mid = (a + b) * .5
    width = b - a - .17
    write_sign(frame, models['red'], 'BANDRA', mid, 1.69, .173, width, .242)
    write_sign(frame, models['red'], 'FRESH PORK MARKET', mid, 1.432, .173, width, .162)
    write_sign(frame, models['black'], 'FRESH TENDER PORK AVAILABLE HERE', mid, 1.243, .173, width, .089)


def market_screen(models, solids):
    for section, (start, end) in enumerate(zip(MARKET_SCREEN, MARKET_SCREEN[1:])):
        frame, size = frontage(start, end, 1)
        full_height = 2.10 if section < 3 else 1.93
        frame.box(solids, .005, size - .005, .008, full_height, -.112, .02, faces='FKLRTB')
        rhythm = .178
        for col in range(math.ceil(size / rhythm)):
            left, right = col * rhythm, min(size, (col + 1) * rhythm)
            top = full_height + .052 * math.sin(1.59 * col + 3.17 * section)
            name = 'blue' if section < 3 else ('blue' if col % 8 < 5 else 'cream')
            for f, g, d0, d1 in ((0.00, .23, .020, .056), (.23, .72, .056, .056), (.72, 1.0, .056, .020)):
                a, b = left + (right - left) * f, left + (right - left) * g
                p = frame.p
                models[name].face([p(a, .018, d0), p(b, .018, d1), p(b, top, d1), p(a, top, d0)], frame.nb)
            if col % 5 in (0, 2):
                bottom = .057 if col % 5 == 2 else top - .40
                height = .31 + .10 * math.sin(col * 3.29)
                frame.quad(models['rust'], left + .045, min(right - .011, left + .062), bottom, bottom + height, .058)

        if section == 0:
            drape(frame, models['fabric'], .12, min(2.72, size - .04), .31, 2.09, .115)
            market_gate(frame, models, 3.17, min(size - .04, 5.46))
        elif section == 1:
            drape(frame, models['fabric'], .24, 4.83, .55, 1.92, .138)
            panel(frame, models['white'], models['blue_dark'], 5.62, 6.96, 1.142, 1.772, .144)
            write_market_label(frame, models['red'], 'pork', 6.29, 1.489, .155, 1.20, .219)
            write_market_label(frame, models['red'], 'market', 6.29, 1.239, .155, .91, .211)
            drape(frame, models['blue_dark'], 5.52, 7.10, 1.91, 2.69, -.024)


def tiled_market_shed(models):
    # The eaves sit behind the opaque market screen and overlap its shop roofs in the reference.
    a, b = (119.72, -485.40), (128.45, -484.45)
    frame, span = frontage(a, b, 1)
    frame.quad(models['wall_old'], .11, span - .11, 1.00, 2.63, -.037)
    for center in (1.17, 4.17, 7.02):
        frame.quad(models['black'], center - .57, center + .57, 2.05, 2.63, -.025)
    frame.box(models['wood'], -.101, span + .107, 2.545, 2.655, -.117, .306, faces='FLRTB')
    eave, ridge = 2.651, 4.161
    frame.box(models['wall_old'], .10, span - .10, .07, 2.625, -4.91, -4.76, faces='KLR')
    for lo, hi, y0, y1 in ((.29, -2.39, eave, ridge), (-2.39, -5.12, ridge, eave)):
        p = frame.p
        models['clay'].face([p(-.13, y0, lo), p(span + .13, y0, lo), p(span + .13, y1, hi), p(-.13, y1, hi)], (0, 0, 1))
        for j in range(13):
            u = (j + .17) / 13
            y = y0 + (y1 - y0) * u + .016
            d = lo + (hi - lo) * u
            frame.box(models['roof_dark'], -.13, span + .13, y - .027, y + .015, d - .023, d + .033, faces='FT')


def court_shed(models):
    frame, size = frontage(*COURT_SHED_FACE, -1)
    frame.box(models['blue_dark'], .06, size - .028, .08, 2.32, -3.41, .00, faces='FKLR')
    for x in np.arange(.13, size - .09, .216):
        frame.quad(models['blue'], x, min(size, x + .142), .139, 2.256, .008)
    for a, b, low, hi, finish in ((.79, 3.45, .19, 1.84, 'cream'), (.79, 2.02, .26, 1.00, 'blue'),
                                   (3.21, 3.8, .27, 1.90, 'red'), (3.69, 4.37, .89, 1.57, 'blue_dark')):
        frame.quad(models[finish], a, b, low, hi, .011 + hi * .002)
    for lo, hi, h0, h1 in ((.218, -1.68, 2.30, 3.35), (-1.68, -3.63, 3.35, 2.32)):
        p = frame.p
        models['red_roof'].face([p(-.118, h0, lo), p(size + .14, h0, lo), p(size + .14, h1, hi), p(-.118, h1, hi)], (0, 0, 1))
        for a in np.arange(-.07, size + .08, .187):
            models['roof_dark'].face([p(a, h0 + .014, lo), p(a + .013, h0 + .015, lo),
                                     p(a + .013, h1 + .014, hi), p(a, h1 + .015, hi)], (0, 0, 1))


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M, PLA, WEA
    from ranwar_east_retail_frontages import JIMME_EDGE, JIMME_WAY
    from waroda_junction_frontage import WAY
    from waroda_neighbor_alignment import SOURCE_CHEMIST_SIDE

    # The final exchange stretches this return with the fitted pharmacy wall.
    chemist_west_face = SOURCE_CHEMIST_SIDE
    parcels = {item['way']: item['fp'] for item in scene['buildings']}
    for way, edge in ((JIMME_WAY, JIMME_EDGE), (WAY, chemist_west_face)):
        if not all(min(math.dist(point, v) for v in parcels[way]) < .021 for point in edge):
            raise ValueError(f'The market storefront edge moved away from parcel {way}')

    materials = {
        'black': ((.124, .136, .128), WEA), 'shutter': ((.245, .248, .205), WEA),
        'shutter_rib': ((.335, .322, .259), {}), 'white': ((.893, .878, .797), {}),
        'wall_old': ((.581, .532, .424), PLA), 'cream': ((.749, .691, .547), WEA),
        'stone': ((.545, .513, .456), PLA), 'red': ((.641, .243, .191), {}),
        'wood': ((.298, .255, .204), WEA), 'glass': ((.292, .330, .337), {}),
        'awning': ((.405, .386, .336), WEA), 'mustard': ((.870, .705, .266), {}),
        'blue': ((.223, .461, .581), WEA), 'blue_dark': ((.174, .322, .462), WEA),
        'fabric': ((.702, .682, .585), PLA), 'rust': ((.48, .265, .157), WEA),
        'clay': ((.487, .394, .302), dict(tex='clay_tile.jpg')),
        'red_roof': ((.592, .395, .336), WEA), 'roof_dark': ((.311, .248, .191), WEA),
    }
    models = {name: Bucket(name, M(f'st_peters_waroda_market_{name}', color, .87, **maps), uv=1.4)
              for name, (color, maps) in materials.items()}
    solids = Bucket('screen_collision', models['blue'].mat)
    meraki(models, JIMME_EDGE)
    linked_market_shops(models, JIMME_EDGE, chemist_west_face)
    market_screen(models, solids)
    tiled_market_shed(models)
    court_shed(models)

    for name, bucket in (*models.items(), ('collision', solids)):
        samples = np.array([(x, -y) for x, y, z in bucket.v if z < 4.5]).reshape(-1, 2)
        # The existing shop thresholds lie inside the wider visual inset. Protect
        # each actual traffic lane, using the conservative inset for the new fence.
        for (path, _), half in zip(keep_out.paths, keep_out.path_half_widths, strict=True):
            for a, b in zip(path, path[1:]):
                if keep_out.segment_mask(samples, a, b, half + .025).size:
                    raise ValueError(f'{name} enters a protected St. Peter’s or Waroda carriageway')
        if bucket is solids and keep_out.mask(samples).any():
            raise ValueError('The market screen enters a protected footway')
        obj = bucket.build(collection)
        obj.name = f'V1_StPetersWarodaMarket_{name}'
        obj['bandra_section'] = 'collision' if bucket is solids else 'architecture'
        obj['bandra_collision'] = bucket is solids
        yield obj
