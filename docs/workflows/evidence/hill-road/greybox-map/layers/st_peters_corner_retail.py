"""La'Braco, Cell City and Utsav on the Sarkar Plaza street corner."""

import math

import numpy as np


PLAZA = 356446067
HILL_EDGE = ((11.49, -536.20), (11.05, -512.02))
SIDE_EDGE = ((11.05, -512.02), (24.74, -511.78))
HILL_START = 8.10
RETURN_END = 11.40
HILL_CELL_START = 19.02
RETURN_CELL_END = 4.66
FITTED_CORNER = (4.86, -509.57)
HILL_SHOP_START = (3.85, -526.72)
SIDE_SHOP_END = (13.70, -507.52)
HILL_SHOP_DEPTH = 5.45
SIDE_SHOP_DEPTH = 3.80
FOOTPATH_HEIGHT = .152
PAVER_BACK = ((3.52, -526.72), (4.56, -509.54), (13.70, -507.33))

STOCK_FITTINGS = {
    "mat_L2_facade_lod1_card", "mat_L2_shop_fascia", "mat_L2_shutter_metal",
    "mat_L2_glass", "mat_L2_iron", "mat_L2_concrete_light", "mat_L2_wall_off_white",
    "mat_V1_mat_bandra_cornice_cream", "mat_V1_mat_bandra_shutter",
}
STOCK_SHOP_PREFIXES = ("mat_V1_mat_shop3d_alum", "mat_V1_mat_shop3d_shutter",
                       "mat_V1_mat_shop3d_sign_", "mat_V1_mat_shop3d_lamp")


def edge_axes(edge):
    start, end = edge
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    return length, tangent, (-tangent[1], tangent[0])


def fit_shop_roof(models, collision):
    from L2_facades import Frame

    _, hill_axis, hill_out = edge_axes((HILL_SHOP_START, FITTED_CORNER))
    _, side_axis, side_out = edge_axes((FITTED_CORNER, SIDE_SHOP_END))
    corner = np.array(FITTED_CORNER)
    hill_inner = corner - HILL_SHOP_DEPTH * np.array(hill_out)
    side_inner = corner - SIDE_SHOP_DEPTH * np.array(side_out)
    miter, _ = np.linalg.solve(np.column_stack((hill_axis, -np.array(side_axis))), side_inner - hill_inner)
    joint = hill_inner + miter * np.array(hill_axis)
    rear_hill = np.array(HILL_SHOP_START) - HILL_SHOP_DEPTH * np.array(hill_out)
    rear_side = np.array(SIDE_SHOP_END) - SIDE_SHOP_DEPTH * np.array(side_out)
    roof_xz = (HILL_SHOP_START, FITTED_CORNER, SIDE_SHOP_END, rear_side, joint, rear_hill)
    for start,end in zip(roof_xz, (*roof_xz[1:], roof_xz[0]), strict=True):
        width, axis, outward = edge_axes((start, end))
        frame = Frame(start, axis, outward)
        frame.box(models['charcoal'], 0, width, 4.65, 4.77, -.052, .018, faces='FLR')
    for start,end in ((SIDE_SHOP_END, rear_side), (rear_side, joint), (joint, rear_hill),
                      (rear_hill, HILL_SHOP_START)):
        width, axis, outward = edge_axes((start, end))
        frame = Frame(start, axis, outward)
        frame.box(models['tan'], 0, width, .14, 4.66, -.12, 0, faces='FKLRTB')
        frame.box(collision, 0, width, .14, 4.66, -.10, -.011, faces='FKLRTB')
    return roof_xz


def check_travel_clearance(keep_out, models):
    # The feet of this row use the back of the surveyed sidewalk. The wider
    # scenery reserve includes that sidewalk, so use the playable road widths.
    samples = np.asarray([(x, -y) for bucket in models for x, y, h in bucket.v if h < 4.5])
    for name, (path, _), half in zip(keep_out.path_names, keep_out.paths, keep_out.path_half_widths, strict=True):
        if not name.startswith(('Hill Road', "St Peter's Road")):
            continue
        for start, end in zip(path, path[1:]):
            indices = keep_out.segment_mask(samples, start, end, half)
            if len(indices):
                raise ValueError(f'The fitted shopfront enters {name} at {samples[indices[0]]}.')


def stock_face_mask(points, style):
    """Limit stock fitting retirement to the lower two modeled storefront strips."""
    # A targeted tile refresh can start with the older fitted row still in place.
    if style.startswith('mat_L2_st_peters_corner_'):
        return np.ones(len(points), dtype=bool)
    retired = np.zeros(len(points), dtype=bool)
    if style not in STOCK_FITTINGS and not style.startswith(STOCK_SHOP_PREFIXES):
        return retired
    heights = points[:, :, 1]
    ground_floor = (heights.min(axis=1) > .09) & (heights.max(axis=1) < 4.86)
    for edge, along_min, along_max in ((HILL_EDGE, HILL_START, math.dist(*HILL_EDGE)),
                                       (SIDE_EDGE, 0, RETURN_END)):
        _, tangent, normal = edge_axes(edge)
        local = points[:, :, [0, 2]] - edge[0]
        along, depth = local @ tangent, local @ normal
        retired |= ((along.min(axis=1) > along_min - .035) & (along.max(axis=1) < along_max + .035)
                    & (depth.min(axis=1) > -.065) & (depth.max(axis=1) < 1.32) & ground_floor)
    return retired


def materials():
    from L2_facades import Bucket, M, PLA, WEA

    colors = {
        "charcoal": (.283, .302, .294), "recess": (.13, .153, .144),
        "silver": (.56, .59, .555), "white": (.88, .894, .856),
        "seam": (.77, .80, .771), "cream": (.86, .815, .707),
        "glass": (.30, .407, .384), "glass_dark": (.197, .28, .261),
        "tan": (.61, .555, .477), "red": (.61, .211, .176),
        "orange": (.802, .326, .160), "ink": (.185, .178, .144),
        "brown": (.347, .249, .205), "yellow": (.85, .687, .247),
        "blue": (.286, .429, .572), "leaf": (.345, .49, .345),
        "pink": (.692, .349, .402), "light": (.93, .866, .688),
    }
    result = {}
    for name, color in colors.items():
        texture = PLA if name in {"charcoal", "white", "cream", "tan", "brown"} else {}
        if name in {"silver", "red", "orange"}:
            texture = WEA
        roughness = .22 if name.startswith("glass") else .78
        result[name] = Bucket(f"V1_StPetersCorner_{name}", M(f"st_peters_corner_{name}", color,
                                                           roughness, **texture))
    return result


def striped_awning(frame, mats, a, b, top, light="white", dark="silver", pole_clearance=()):
    count = max(2, math.ceil((b - a) / .147))
    p = frame.p
    for index in range(count):
        left = a + (b - a) * index / count
        right = a + (b - a) * (index + 1) / count
        midpoint = (left + right) / 2
        end = .70 + .012 * math.sin(index * .60)
        for station, depth in pole_clearance:
            if left < station + .14 and right > station - .14:
                end = min(end, depth)
        shade = mats[light if index % 2 == 0 else dark]
        shade.face([p(left, top, .109), p(right, top, .109),
                    p(right, top - .177, end), p(left, top - .177, end)], (0, 0, 1))
        shade.face([p(left, top - .177, end), p(right, top - .177, end),
                    p(right, top - .260, end), p(midpoint, top - .288, end + .008),
                    p(left, top - .260, end)], frame.nb)
    frame.box(mats[dark], a, b, top - .022, top + .042, .056, .139)


def cabinet(frame, mats, a, b, bottom, top, rows, products, front=.305):
    """Original glass recess silhouettes and individually modeled displayed wares."""
    frame.box(mats["glass_dark"], a, b, bottom, top, .017, .086)
    frame.box(mats["charcoal"], a, b, bottom, bottom + .094, .064, front)
    for x, y0, y1 in ((a, bottom, top), (b - .038, bottom, top)):
        frame.box(mats["silver"], x, x + .038, y0, y1, .083, front + .005)
    step = (top - bottom - .135) / rows
    for row in range(rows):
        y = bottom + .102 + row * step
        frame.box(mats["silver"], a + .038, b - .038, y, y + .024, .078, front)
        count = max(1, round((b - a - .12) / (.155 if products == "boxes" else .25)))
        width = (b - a - .12) / count
        shades = ("blue", "leaf", "pink", "yellow", "cream", "orange", "white")
        for index in range(count):
            x = a + .06 + index * width
            tint = shades[(index + row * 3) % len(shades)]
            h = .095 + .052 * ((index * 3 + row * 5) % 4)
            if products == "cake":
                tint = ("light", "cream", "orange", "tan")[(index + row) % 4]
                h *= .67
            frame.box(mats[tint], x, x + width * .66, y + .026, y + .026 + h, .126, front - .019)
            frame.quad(mats["white"], x + .014, x + width * .52, y + .038, y + .063, front - .017)


def framed_opening(frame, mats, a, b, top, jamb="charcoal", depth=.277):
    frame.box(mats["recess"], a, b, .165, top, -.015, .064)
    for left, right in ((a, a + .112), (b - .112, b)):
        frame.box(mats[jamb], left, right, .145, top, .052, depth)
    frame.box(mats[jamb], a, b, top - .09, top, .043, depth)
    frame.box(mats["tan"], a, b, .042, .171, .002, depth + .07)


def bakery(frame, mats, a, b):
    from bandra_studio import write_sign
    from st_peters_corner_signs import write_corner_label

    framed_opening(frame, mats, a, b, 2.87, "tan", .37)
    frame.box(mats["seam"], a, b, 2.81, 4.62, .02, .27)
    frame.box(mats["white"], a + .025, b - .025, 2.85, 4.58, .258, .285)
    for x in np.arange(a + .065, b - .035, .135):
        frame.box(mats["seam"], x, x + .012, 2.873, 4.561, .284, .291, "FLR")
    span = b - a
    local_title, english_title = a + span * .255, a + span * .754
    write_corner_label(frame, mats["ink"], "bakery", local_title, 3.65, .310, span * .458, .66)
    write_sign(frame, mats["ink"], "La'Braco", english_title, 3.65, .310, span * .409, .66)
    for centerline in (local_title, english_title):
        half = span * .166
        frame.box(mats["red"], centerline - half, centerline + half, 3.44, 3.575, .286, .307)
        write_sign(frame, mats["white"], "The taste of celebrations!", centerline, 3.463, .315,
                   span * .30, .078)
    write_sign(frame, mats["ink"], "CAKES AND DESSERTS", english_title, 3.216, .300, span * .38, .122)
    center = (a + b) / 2
    cabinet(frame, mats, a + .26, center - .78, .42, 1.82, 4, "cake", .35)
    cabinet(frame, mats, center + .66, b - .21, .42, 1.53, 3, "cake", .35)
    for x in (a + .27, center - .76, center + .65, b - .23):
        frame.box(mats["silver"], x, x + .044, .185, 2.77, .327, .373)
    frame.box(mats["glass"], center - .66, center + .57, .32, 2.72, .08, .106)
    frame.box(mats["silver"], center + .39, center + .425, .89, 1.21, .145, .186)
    for x in np.arange(a + .62, b - .43, .82):
        frame.box(mats["light"], x, x + .17, 2.744, 2.767, .187, .295)


def cell_city(frame, mats, a, b, orange, pole_clearance=()):
    from bandra_studio import write_sign
    from st_peters_corner_signs import write_corner_label

    framed_opening(frame, mats, a, b, 2.67, depth=.35)
    fascia = .32 if orange else .254
    frame.box(mats["charcoal"], a, b, 2.63, 4.22, .01, fascia)
    span = b - a
    if orange:
        english = a + span * .27
        write_sign(frame, mats["ink"], "CELL CITY", english - .016, 3.187, .324, span * .46, .45)
        write_sign(frame, mats["red"], "CELL CITY", english, 3.211, .352, span * .46, .45)
    local = a + span * (.765 if orange else .50)
    width = span * (.416 if orange else .87)
    bottom = 3.037 if orange else 3.087
    height = .43 if orange else .59
    write_corner_label(frame, mats["ink"], "cell_city", local - .016, bottom - .024, fascia + .004, width, height)
    write_corner_label(frame, mats["red"], "cell_city", local, bottom, fascia + .026, width, height)
    header = "orange" if orange else "recess"
    header_front = .477 if orange else .255
    frame.box(mats[header], a, b, 4.14, 4.62, .13, header_front)
    write_corner_label(frame, mats["white"], "xiaomi" if orange else "samsung", a + span * .24,
                       4.274, header_front + .003, span * .365, .192)
    if orange:
        badge = a + span * .807
        frame.box(mats["white"], badge - .125, badge + .125, 4.258, 4.466, .477, .490)
        write_sign(frame, mats["orange"], "mi", badge, 4.297, .494, .177, .121)
    else:
        write_sign(frame, mats["white"], "SAMSUNG", a + span * .754, 4.274, header_front + .003, span * .39, .186)
    for x in np.arange(a + .24, b - .10, .56):
        frame.box(mats["light"], x, x + .11, 4.134, 4.145, header_front-.117, header_front-.044)
    striped_awning(frame, mats, a + .04, b - .04, 2.77, pole_clearance=pole_clearance)
    cabinet(frame, mats, a + .18, a + (b - a) * .41, .31, 2.29, 6, "boxes")
    frame.box(mats["glass"], b - .97, b - .14, .58, 2.46, .094, .216)
    frame.box(mats["white"], b - .97, b - .15, .32, .67, .099, .222)
    frame.box(mats["silver"], b - .99, b - .95, .216, 2.51, .084, .259)


def utsav(frame, mats, a, b):
    from bandra_studio import write_sign
    from st_peters_corner_signs import write_corner_label

    framed_opening(frame, mats, a, b, 2.69, "brown")
    frame.box(mats["brown"], a, b, 2.59, 3.91, .025, .302)
    center = (a + b) / 2
    span = b - a
    write_sign(frame, mats["orange"], "Utsav", a + span * .435, 3.273, .311, span * .55, .46)
    frame.box(mats["cream"], b - span * .284, b - span * .04, 3.45, 3.82, .301, .314)
    write_corner_label(frame, mats["red"], "utsav", b - span * .162, 3.493, .321, span * .207, .277)
    write_sign(frame, mats["cream"], "DRY FRUITS  SWEETS  SNACKS", center, 2.937, .313, b - a - .26, .145)
    frame.box(mats["white"], center - 1.23, center + 1.23, 2.53, 2.85, .185, .315)
    write_sign(frame, mats["red"], "MULCHAND'S KASHMIRI CHILLIES", center, 2.641, .322, 2.31, .109)
    striped_awning(frame, mats, a - .035, b + .035, 3.99, "cream", "tan")
    cabinet(frame, mats, a + .17, center - .65, .32, 2.40, 7, "boxes")
    cabinet(frame, mats, center + .65, b - .15, .32, 2.40, 7, "boxes")
    frame.box(mats["yellow"], center - .45, center + .21, .37, 1.43, .29, .36)
    write_sign(frame, mats["red"], "WE ARE", center - .12, 1.076, .365, .55, .171)
    write_sign(frame, mats["red"], "OPEN", center - .12, .823, .365, .49, .168)


def accessories(frame, mats, a, b):
    framed_opening(frame, mats, a, b, 2.63, "tan")
    frame.box(mats["white"], a, b, 2.64, 3.53, .018, .25)
    for index in range(5):
        left = a + .06 + (b - a - .12) * index / 5
        right = a + .06 + (b - a - .12) * (index + 1) / 5
        frame.box(mats["charcoal" if index % 2 == 0 else "blue"], left + .028, right - .028,
                  2.74, 3.39, .25, .273)
        frame.box(mats["silver"], left + .24 * (right - left), left + .70 * (right - left),
                  2.83, 3.30, .27, .283)
    striped_awning(frame, mats, a + .014, b - .016, 2.62, "cream", "red")
    cabinet(frame, mats, a + .17, b - .51, .30, 2.39, 7, "boxes")


def build(collection, scene, keep_out):
    from L2_facades import Bucket, Frame
    from common import pbr
    from hill_waroda_plaza_reference import CCTV_POLE, STREETLIGHT
    from solid_architecture import footprint_volume

    parcel = next(building for building in scene["buildings"] if building["way"] == PLAZA)
    ring = [tuple(point) for point in parcel["fp"]]
    if not all(point in ring for point in (*HILL_EDGE, *SIDE_EDGE)):
        raise ValueError("The Sarkar Plaza footprint has moved from its reference frontage.")
    material_buckets = materials()
    hill_length, hill_axis, hill_normal = edge_axes((HILL_SHOP_START, FITTED_CORNER))
    hill = Frame(HILL_SHOP_START, hill_axis, hill_normal)
    original_run = math.dist(*HILL_EDGE) - HILL_START
    bakery_start = hill_length * (11.62 - HILL_START) / original_run
    cell_start = hill_length * (HILL_CELL_START - HILL_START) / original_run
    accessories(hill, material_buckets, 0, bakery_start)
    bakery(hill, material_buckets, bakery_start, cell_start)
    pole_clearance = []
    for position in (STREETLIGHT, CCTV_POLE):
        offset = np.asarray(position) - HILL_SHOP_START
        pole_clearance.append((offset @ hill_axis, offset @ hill_normal - .13))
    cell_city(hill, material_buckets, cell_start, hill_length, orange=False, pole_clearance=pole_clearance)
    side_length, side_axis, side_normal = edge_axes((FITTED_CORNER, SIDE_SHOP_END))
    side = Frame(FITTED_CORNER, side_axis, side_normal)
    cell_end = side_length * RETURN_CELL_END / RETURN_END
    cell_city(side, material_buckets, 0, cell_end, orange=True)
    utsav(side, material_buckets, cell_end, side_length)

    collision = Bucket('V1_StPetersCorner_collision', material_buckets['tan'].mat)
    roof_xz = fit_shop_roof(material_buckets, collision)
    pavers = pbr('L1_pavers', (.95, .92, .90), .82, tex='hill_road_pavers.jpg',
                 normal='hill_road_pavers_normal.png', normal_strength=.7)
    footpath = Bucket('V1_StPetersCornerFootpath', pavers, uv=3)
    shop_edges = (HILL_SHOP_START, FITTED_CORNER, SIDE_SHOP_END)
    # Fill the final few centimetres from the existing pavers to the shop thresholds.
    for i in range(2):
        points = (PAVER_BACK[i], PAVER_BACK[i+1], shop_edges[i+1], shop_edges[i])
        slab = [(x, -z, FOOTPATH_HEIGHT) for x,z in points]
        for part in (footpath, collision):
            part.face(slab, (0, 0, 1))

    check_travel_clearance(keep_out, (*material_buckets.values(), footpath, collision))
    objects = []
    for bucket in material_buckets.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            obj["bandra_section"] = "architecture"
            obj["bandra_collision"] = False
            objects.append(obj)
    paving = footpath.build(collection)
    paving['bandra_section'] = 'architecture'
    paving['bandra_collision'] = False
    objects.append(paving)
    wall = collision.build(collection)
    wall.name = collision.name
    wall['bandra_section'] = 'collision'
    wall['bandra_collision'] = True
    objects.append(wall)
    objects.append(footprint_volume(collection, 'V1_SarkarPlaza_RoofSlab', roof_xz, 4.655, 4.77,
                                    material_buckets['charcoal'].mat))
    return objects
