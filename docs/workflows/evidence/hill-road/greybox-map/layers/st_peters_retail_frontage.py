"""Photo-fitted shop bays and sheltered stalls along St Peter's Road."""

import math

import numpy as np


WONDER_PARCEL = 356446067  # Sarkar Plaza, behind the small clothing kiosk.
RETAIL_PARCEL = 356425982  # Shree Baba Nagar, behind the Muthaji / Twinkle front bays.
# The playable street protects a wider corridor than the raw street centerline.
# Fit the kiosks between that corridor and the neighboring shop awnings.
WONDER_XZ = (14.52, -509.48)
RETAIL_XZ = (32.50, -509.67)
RETAIL_EDGE_END = (52.52, -504.54)
RET_TANGENT = (0.9687, 0.2482)
RET_OUTWARD = (-0.2482, 0.9687)
SARKAR_RETURN = ((11.05, -512.02), (24.74, -511.78))
CLOTHING_XZ = (29.15, -506.58)


def stock_face_mask(points, material):
    """Retire the generic fittings behind the fitted shop and apartment faces."""
    heights = points[:, :, 1]
    if material in ("mat_L2_balcony_glass", "mat_L2_balcony_edge_metal", "mat_L2_glass", "mat_L2_iron",
                    "mat_L2_wall_off_white", "mat_V1_mat_balcony_door_teal", "mat_L2_concrete_light"):
        x, z = np.moveaxis(points[:, :, [0, 2]], -1, 0)
        wall_z = SARKAR_RETURN[0][1] + (x - SARKAR_RETURN[0][0]) * (.24 / 13.69)
        depth = z - wall_z
        sarkar = ((x.min(axis=1) > 19.58) & (x.max(axis=1) < 24.79) & (depth.min(axis=1) > -.08)
                  & (depth.max(axis=1) < 1.26) & (heights.min(axis=1) > 4.40) & (heights.max(axis=1) < 8.34))
    else:
        sarkar = np.zeros(len(points), dtype=bool)
    fittings = ("mat_L2_glass", "mat_L2_iron", "mat_L2_concrete_light", "mat_L2_shutter_metal", "mat_L2_shop_fascia",
                "mat_L2_facade_lod1_card", "mat_V1_mat_balcony_door_brass", "mat_V1_mat_bandra_cornice_cream")
    if material not in fittings and not material.startswith(("mat_V1_mat_shop3d_shutter", "mat_V1_mat_shop3d_sign_",
                                                            "mat_V1_mat_shop3d_alum", "mat_V1_mat_shop3d_lamp")):
        return sarkar
    local = points[:, :, [0, 2]] - RETAIL_XZ
    along = local @ RET_TANGENT
    depth = local @ RET_OUTWARD
    shree_baba = ((along.min(axis=1) > -.13) & (along.max(axis=1) < 19.57) & (depth.min(axis=1) > -.12)
                  & (depth.max(axis=1) < 1.20) & (heights.min(axis=1) > .26) & (heights.max(axis=1) < 9.51))
    return sarkar | shree_baba


def bar(frame, bucket, a0, h0, a1, h1, d, width=.020):
    length = math.hypot(a1 - a0, h1 - h0)
    px, py = (h1 - h0) * .5 * width / length, (a0 - a1) * .5 * width / length
    frame.prism(bucket, [(a0 - px, h0 - py), (a1 - px, h1 - py),
                         (a1 + px, h1 + py), (a0 + px, h0 + py)], d - .008, d + .008)


def corrugated_awning(frame, bucket, left, right, y, back, front):
    count = math.ceil((right - left) / .147)
    step = (right - left) / count
    up = ((0, 0), (.31, 0), (.45, .021), (.75, .021), (1, 0))
    for index in range(count):
        a = left + index * step
        for (u, h), (v, i) in zip(up, up[1:]):
            bucket.face([frame.p(a + u * step, y + h, back), frame.p(a + v * step, y + i, back),
                         frame.p(a + v * step, y + i - .118, front), frame.p(a + u * step, y + h - .118, front)],
                        (0, 0, 1))


def cloth(frame, bucket, a, y, d, width, length, dress=False):
    shoulder = width * .29
    waist = width * (.24 if dress else .28)
    hem = width * (.50 if dress else .32)
    p = frame.p
    bucket.face([p(a - shoulder, y, d), p(a + shoulder, y, d), p(a + waist, y - length * .48, d + .018),
                 p(a - waist, y - length * .48, d + .018)], frame.nb)
    bucket.face([p(a - waist, y - length * .48, d + .018), p(a + waist, y - length * .48, d + .018),
                 p(a + hem, y - length, d + .048), p(a - hem, y - length * .94, d + .032)], frame.nb)
    for direction in (-1, 1):
        side = a + shoulder * direction
        bucket.face([p(side, y, d), p(a + .50 * width * direction, y - .21 * length, d + .047),
                     p(a + .36 * width * direction, y - .30 * length, d + .038),
                     p(side, y - .23 * length, d + .009)], frame.nb)


def clothing_kiosk(frame, m, sign_text, dress):
    from bandra_studio import write_sign

    width = 5.18 if dress else 3.72
    front = 1.15 if dress else 1.04
    frame.box(m['masonry'], 0, width, .055, 2.38, -1.20, -.32, 'FKLRTB')
    frame.box(m['dark'], .07, width - .07, .12, 2.38, -.32, .12, 'FKLRTB')
    for a in (.055, width - .13):
        frame.box(m['steel'], a, a + .064, .06, 2.60, front - .09, front - .027, 'FKLRTB')
    frame.box(m['steel'], .075, width - .07, 2.05, 2.104, front - .085, front - .024, 'FKLRTB')
    frame.box(m['cream'], -.07, width + .05, 2.30, 2.88, front - .36, front - .265, 'FKLTB')
    frame.box(m['blue'], -.035, width + .018, 2.81, 2.86, front - .264, front - .243)
    write_sign(frame, m['rose'], sign_text, width / 2, 2.48, front - .237, width - .32, .26)
    corrugated_awning(frame, m['awning'], -.15, width + .15, 2.90, -.32, front + .032)
    darks = ('rose', 'brick', 'navy', 'cream', 'plum', 'blue') if dress else ('navy', 'cream', 'brick', 'blue', 'plum')
    for i, key in enumerate(darks):
        a = .42 + i * (width - .81) / (len(darks) - 1)
        bar(frame, m['steel'], a - .14, 1.96, a, 2.05, front - .10, .015)
        bar(frame, m['steel'], a + .14, 1.96, a, 2.05, front - .10, .015)
        cloth(frame, m[key], a, 1.97, front - .085, .62 if dress else .58, 1.36 if dress else 1.09, dress)


def louver_shutter(frame, m, left, right, bottom, top, d, lattice=False):
    frame.box(m['dark'], left, right, bottom, top, d - .041, d, 'FLRTB')
    if lattice:
        from hill_road_school_frontage import security_mesh
        security_mesh(frame, m['silver'], left + .04, right - .04, bottom + .034, top - .034, d + .042)
        for a in np.arange(left + .055, right, .28):
            frame.box(m['steel'], a, min(a + .020, right), bottom, top, d + .020, d + .038)
    else:
        for height in np.arange(bottom + .05, top - .03, .082):
            frame.box(m['shutter'], left + .02, right - .02, height, height + .039, d - .015, d + .023)
    for a in (left - .012, right - .028):
        frame.box(m['silver'] if lattice else m['shutter'], a, a + .039, bottom, top + .04, d, d + .065)


def display(frame, m, a0, a1):
    frame.box(m['dark'], a0, a1, .185, 2.64, -.02, .046, 'FLRTB')
    frame.box(m['cream'], a0 + .13, a1 - .13, .20, .40, .065, .22, 'FLRTB')
    for height in (.43, .81, 1.20, 1.58, 1.97, 2.34):
        frame.box(m['steel'], a0 + .11, a1 - .11, height, height + .041, .033, .235, 'FLRTB')
        for index, x in enumerate(np.arange(a0 + .21, a1 - .19, .19)):
            dye = ('rose', 'plum', 'navy', 'blue', 'cream', 'leaf', 'brick')[(index + round(height * 17)) % 7]
            top = height + .14 + .047 * (index % 3)
            frame.box(m[dye], x, x + .098, height + .045, top, .13, .21)
            frame.quad(m['cream'], x + .018, x + .081, height + .084, top - .034, .211)


def awning_rail(frame, m, left, right, d, y, post_top=1.05):
    for a in (left, right):
        frame.box(m['cream'], a - .115, a + .115, y, y + post_top, d - .10, d + .10, 'FKLRTB')
        frame.box(m['masonry'], a - .134, a + .134, y + post_top, y + post_top + .063, d - .12, d + .12, 'FKLRTB')
    for h in (y + .21, y + post_top - .09):
        frame.box(m['steel'], left + .1, right - .1, h, h + .023, d - .006, d + .022, 'FKLRTB')
    for a in np.arange(left + .15, right - .12, .127):
        frame.box(m['steel'], a, a + .019, y + .205, y + post_top - .052, d - .010, d + .018)


def market_row(frame, m):
    from bandra_studio import write_sign

    frame.quad(m['masonry'], .015, 19.45, .122, 9.53, .035)
    for a in (.10, 3.70, 7.47, 9.31, 13.7, 16.2, 19.4):
        frame.box(m['cream'], a - .096, a + .096, .11, 3.37, .03, .16, 'FLRTB')
    louver_shutter(frame, m, .24, 3.59, .18, 2.70, .123)
    louver_shutter(frame, m, 3.83, 7.31, .17, 2.73, .132, lattice=True)
    frame.box(m['cream'], 3.69, 7.46, 2.79, 3.39, .095, .227, 'FLRTB')
    write_sign(frame, m['brick'], 'MUTHAJI & SONS', 5.58, 2.982, .232, 3.44, .23)
    frame.box(m['charcoal'], 7.58, 9.21, .14, 10.14, .032, .204, 'FLRTB')
    for a in (7.61, 9.12):
        frame.box(m['brick'], a, a + .10, .15, 10.13, .127, .225, 'FLRTB')
    for lower in (1.20, 3.61, 6.78, 9.37):
        frame.box(m['dark'], 8.13, 8.65, lower, lower + .61, .195, .213)
    display(frame, m, 9.43, 13.60)
    frame.box(m['cream'], 9.39, 13.64, 2.78, 3.31, .105, .254, 'FLRTB')
    write_sign(frame, m['rose'], 'TWINKLE', 11.53, 2.982, .261, 3.74, .261)
    louver_shutter(frame, m, 13.82, 16.01, .17, 2.62, .118, lattice=True)
    display(frame, m, 16.25, 19.34)
    for a in (3.68, 9.38, 13.72):
        frame.box(m['steel'], a, a + .04, .07, 3.26, .94, .984, 'FKLRTB')
    corrugated_awning(frame, m['awning'], 9.27, 19.45, 3.42, .18, 1.06)
    frame.box(m['awning'], -.05, 3.70, 2.78, 3.24, .034, .484, 'FLRTB')
    awning_rail(frame, m, .11, 7.46, 1.37, .061)
    for a in (9.30, 12.75):
        frame.box(m['charcoal'], a, a + .045, .061, 2.01, 1.33, 1.40, 'FKLRTB')
    for a in np.arange(9.36, 12.72, .117):
        frame.box(m['charcoal'], a, a + .016, .13, 1.99, 1.347, 1.367, 'FLRTB')
    for height in (.31, 1.88):
        frame.box(m['charcoal'], 9.32, 12.75, height, height + .032, 1.334, 1.382, 'FLRTB')
    for floor_y in (3.69, 6.75):
        for left, right in ((.20, 7.44), (9.34, 19.32)):
            frame.box(m['dark'], left, right, floor_y + .22, floor_y + 2.28, .041, .066, 'FLRTB')
            frame.box(m['charcoal'], left, right, floor_y, floor_y + .32, .031, .57, 'FLRTB')
            frame.box(m['masonry'], left, right, floor_y + .32, floor_y + .83, .534, .589, 'FLRTB')
            frame.box(m['silver'], left, right, floor_y + .86, floor_y + .90, .536, .591, 'FLRTB')
            for a in np.arange(left + .56, right - .18, 2.17):
                frame.box(m['cream'], a, a + .155, floor_y + .34, floor_y + 2.23, .085, .532, 'FLRTB')
                frame.box(m['steel'], a + .19, min(a + 1.15, right), floor_y + .46, floor_y + 2.11, .068, .098)
                frame.quad(m['glass'], a + .24, min(a + 1.10, right), floor_y + .51, floor_y + 2.06, .101)
                frame.box(m['steel'], a + .58, a + .625, floor_y + .51, floor_y + 2.06, .102, .123)
        for a in (6.82, 11.78, 16.54):
            frame.box(m['cream'], a, a + .57, floor_y + 1.07, floor_y + 1.49, .072, .382, 'FLRTB')
            for index in range(5):
                h = floor_y + 1.124 + .059 * index
                frame.quad(m['dark'], a + .049, a + .526, h, h + .018, .383)


def roadside_display(frame, m):
    for index, a in enumerate((.12, .72, 1.34, 2.00)):
        hue = ('leaf', 'blue', 'cream', 'navy')[index]
        frame.box(m[hue], a, a + .58, .062, .22, .77, 1.09, 'FKLRTB')
        for stripe in range(4):
            height = .092 + stripe * .029
            frame.quad(m['steel'], a + .062, a + .523, height, height + .013, 1.091)
        for row in range(3):
            for column in range(4):
                x = a + .081 + column * .139
                d = .824 + row * .079
                produce = m[('leaf', 'rose', 'cream', 'brick')[(index + row) % 4]]
                produce.face([frame.p(x - .047, .224, d), frame.p(x, .259, d + .049),
                              frame.p(x + .047, .227, d), frame.p(x, .231, d - .043)], (0, 0, 1))


def apartment_return(frame, m):
    """Model the cream apartment return and the bowed bay alongside Wonder Girl."""
    frame.box(m['cream'], 8.60, 13.69, 4.44, 8.24, -.026, .061, 'FLRTB')
    for height in (4.51, 7.96):
        frame.box(m['masonry'], 8.61, 13.69, height, height + .115, .053, .174, 'FLRTB')
    for left in (8.91, 10.29):
        frame.box(m['masonry'], left - .125, left + .885, 5.30, 5.39, .055, .194, 'FLRTB')
        frame.box(m['shutter'], left, left + .77, 5.40, 7.44, .064, .104)
        for height in np.arange(5.44, 7.42, .19):
            frame.quad(m['dark'], left + .034, left + .735, height, height + .015, .107)
    curve = ((11.48, .085), (11.76, .43), (12.18, .69), (12.70, .75), (13.18, .65), (13.69, .30))
    for index, ((a, d), (b, e)) in enumerate(zip(curve, curve[1:])):
        for low, high, material in ((4.64, 5.38, 'cream'), (5.38, 7.26, 'shutter'), (7.26, 7.88, 'cream')):
            m[material].face([frame.p(a, low, d), frame.p(b, low, e), frame.p(b, high, e), frame.p(a, high, d)], frame.nb)
        for height in (4.61, 7.83):
            m['masonry'].face([frame.p(a, height, d + .13), frame.p(b, height, e + .13),
                               frame.p(b, height + .09, e + .13), frame.p(a, height + .09, d + .13)], frame.nb)
            m['cream'].face([frame.p(a, height + .09, .064), frame.p(b, height + .09, .064),
                             frame.p(b, height + .09, e + .13), frame.p(a, height + .09, d + .13)], (0, 0, 1))
        if index:
            frame.box(m['cream'], a - .028, a + .028, 5.37, 7.27, d - .039, d + .032)
    a, d = curve[-1]
    m['cream'].face([frame.p(a, 4.63, d), frame.p(a, 4.63, .054), frame.p(a, 7.89, .054),
                     frame.p(a, 7.89, d)], frame.tb)


def courtyard_link(plaza, stalls, m):
    """Continue the curb with the yard wall and covered stalls seen across from the court."""
    plaza.box(m['ochre'], 11.50, 13.64, .049, 1.08, .25, .53, 'FLRTB')
    plaza.box(m['cream'], 11.47, 13.68, 1.06, 1.15, .22, .56, 'FLRTB')
    for left, right, depth, rail_bottom in ((11.53, 13.51, .39, 1.14), (13.76, 15.32, .39, .17)):
        for a in np.arange(left, right, .084):
            plaza.box(m['cream'] if rail_bottom > .20 else m['steel'], a, a + .019, rail_bottom, 1.82,
                      depth - .012, depth + .012)
        for h in (rail_bottom + .012, 1.75):
            plaza.box(m['steel'], left - .025, right + .024, h, h + .044, depth - .035, depth + .036)
    for a in (11.48, 13.59, 15.34):
        plaza.box(m['ochre'], a, a + .145, .051, 1.86, .23, .56, 'FLRTB')
        plaza.box(m['masonry'], a - .018, a + .157, 1.85, 1.93, .20, .58, 'FLRTB')

    # Overlapping panels close the weather gap up to the clothing stall roof.
    # Leave the recessed walkway between the stalls and the apartment corner open.
    stalls.box(m['cream'], -4.45, -.15, .051, 2.55, -1.53, -1.33, 'FKLRTB')
    for a, h in ((-4.31, 2.73), (-2.29, 2.77), (-.17, 2.83)):
        stalls.box(m['steel'], a, a + .073, .05, h, .64, .71, 'FKLRTB')
    for left, right, y, material in ((-4.51, -2.89, 2.78, 'awning'), (-2.95, -1.43, 2.85, 'masonry'),
                                      (-1.48, .10, 2.89, 'awning')):
        corrugated_awning(stalls, m[material], left, right, y, -1.56, .97)
    stalls.box(m['shutter'], -4.40, -.10, 2.62, 2.66, .637, .716, 'FKLRTB')
    stalls.box(m['cream'], 3.54, 3.74, .050, 2.41, -.32, .89, 'FKLRTB')
    stalls.box(m['silver'], 3.67, 3.77, 1.94, 2.29, .26, .54, 'FKLRTB')
    stalls.box(m['dark'], 3.772, 3.783, 2.04, 2.21, .34, .48, 'R')


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame, M, WEA

    required = {WONDER_PARCEL, RETAIL_PARCEL}
    known = {int(b['way']) for b in scene['buildings']}
    if required - known:
        raise ValueError('The reviewed St Peter’s Road parcels are missing.')
    palette = {
        'masonry': (.482, .443, .356), 'cream': (.778, .718, .585), 'glass': (.347, .374, .363),
        'steel': (.268, .250, .215), 'charcoal': (.251, .256, .254), 'silver': (.612, .602, .530),
        'dark': (.16, .142, .119), 'shutter': (.378, .303, .231), 'awning': (.483, .456, .396),
        'rose': (.720, .270, .319), 'plum': (.515, .255, .432), 'brick': (.606, .271, .208),
        'navy': (.191, .261, .392), 'blue': (.252, .420, .530), 'leaf': (.388, .482, .287),
        'ochre': (.632, .504, .323),
    }
    m = {key: Bucket(f'StPetersRetail_{key}', M(f'st_peters_retail_{key}', color, .87, **WEA), uv=.66)
         for key, color in palette.items()}
    for hue in ('rose', 'plum', 'navy', 'blue', 'cream', 'brick'):
        m[hue].mat.use_backface_culling = False
    wonder = Frame(WONDER_XZ, RET_TANGENT, tuple(.64 * axis for axis in RET_OUTWARD))
    stock = Frame(RETAIL_XZ, RET_TANGENT, RET_OUTWARD)
    stall = Frame(CLOTHING_XZ, RET_TANGENT, RET_OUTWARD)
    start, end = SARKAR_RETURN
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    plaza = Frame(start, tangent, (-tangent[1], tangent[0]))
    clothing_kiosk(wonder, m, 'WONDER GIRL', True)
    clothing_kiosk(stall, m, 'CLOTHING', False)
    roadside_display(Frame((26.68, -507.24), RET_TANGENT, RET_OUTWARD), m)
    market_row(stock, m)
    apartment_return(plaza, m)
    courtyard_link(plaza, stall, m)
    result = []
    for bucket in m.values():
        probes = np.asarray([(x, -y) for x, y, height in bucket.v if height < 4.5])
        if len(probes) and keep_out.mask(probes).any():
            raise ValueError(f'{bucket.name} reaches the protected St Peter’s Road lane.')
        obj = bucket.build(collection)
        if obj:
            obj.name = bucket.name
            obj['bandra_section'] = 'architecture'
            result.append(obj)
    return result
