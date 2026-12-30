"""Photograph-fitted Balaji and Mota's façades beside the Hill Road junction."""

import math

import numpy as np


BALAJI_WAY = 255363746
MOTA_WAY = 255363765
BALAJI_HILL = ((1.95, -495.04), (3.90, -482.89))
BALAJI_RETURN = ((15.10, -497.15), (1.95, -495.04))
# The engine clips the Hill-side shell to clear the playable carriageway.
# These corners are fitted to horizontal rays against that accepted mesh.
BALAJI_FITTED_HILL = ((3.85, -495.35), (4.50, -482.986))
BALAJI_FITTED_RETURN = (BALAJI_RETURN[0], BALAJI_FITTED_HILL[0])
BALAJI_RECESS_X = (6.75, 10.2)
MOTA_HILL = ((6.64, -481.88), (8.31, -469.43))
HILL_SAMPLE = (-4.0, -485.0)
BALAJI_HILL_DOOR = (3.55, -485.05)
BALAJI_RETURN_DOOR = (4.27, -495.41)
MOTA_DOOR = (8.01, -471.64)


def balaji_wall_setback(points_xz, heights):
    """Recess the painted frontage backing while retaining its two corner seams."""
    x, z = np.moveaxis(points_xz, -1, 0)
    on_plane = np.abs(x - (3.8672 + .05254 * (z + 495.0))) < .012
    on_edge = (np.abs(heights) < .006) | (np.abs(heights - 6.10) < .006)
    end_blend = np.clip(np.minimum(z + 495.344, -482.985 - z) / .3987, 0.0, 1.0)
    return .18 * end_blend * on_plane * on_edge


def replaces_stock_finish(name):
    """Limit the photo replacement to exterior fixtures and facing materials."""
    return name in {
        "mat_L2_facade_lod1_card", "mat_L2_shop_fascia", "mat_L2_shutter_metal",
        "mat_L2_iron", "mat_L2_glass", "mat_L2_concrete_light", "mat_L2_wall_off_white",
        "mat_V1_mat_balcony_door_brass", "mat_V1_mat_bandra_cornice_cream",
    } or name.startswith(("mat_V1_mat_shop3d_alum", "mat_V1_mat_shop3d_shutter",
                          "mat_V1_mat_shop3d_sign_", "mat_V1_mat_shop3d_lamp"))


def facade_mask(vertices_xz, heights):
    """Select old near/far shop dressing without removing the fitted entrances."""
    centers = vertices_xz.mean(axis=1)
    y = heights.mean(axis=1)
    result = np.zeros(len(centers), dtype=bool)
    for edge, door, reach, is_return in ((BALAJI_HILL, BALAJI_HILL_DOOR, 1.26, False),
                                        (BALAJI_FITTED_HILL, BALAJI_HILL_DOOR, 1.26, False),
                                        (BALAJI_RETURN, BALAJI_RETURN_DOOR, 1.07, True),
                                        (MOTA_HILL, MOTA_DOOR, 1.06, False)):
        start, end = np.asarray(edge)
        length = np.linalg.norm(end - start)
        tangent = (end - start) / length
        normal = np.asarray((-tangent[1], tangent[0]))
        along, depth = (centers - start) @ tangent, (centers - start) @ normal
        door_at = (np.asarray(door) - start) @ tangent
        protected = (np.abs(along - door_at) < .73) & (y < 2.48)
        if is_return:
            protected |= ((centers[:, 0] > BALAJI_RECESS_X[0]) & (centers[:, 0] < BALAJI_RECESS_X[1])
                          & (y < 2.48))
        result |= ((along > -.04) & (along < length + .04) & (depth > -.15) & (depth < reach)
                   & (y > .25) & (y < 9.4) & ~protected)
    return result


def _materials():
    from L2_facades import Bucket, M, PLA, WEA

    finishes = {
        "slate": ((.425, .454, .468), .88, PLA),
        "cream": ((.848, .810, .733), .88, WEA),
        "wood": ((.410, .302, .253), .92, WEA),
        "glass": ((.183, .220, .219), .55, {}),
        "shadow": ((.132, .119, .108), .94, {}),
        "clay": ((.552, .293, .207), .90, {"tex": "clay_tile.jpg"}),
        "iron": ((.266, .239, .223), .73, {}),
        "fascia": ((.805, .674, .484), .92, PLA),
        "letter": ((.263, .221, .399), .79, {}),
        "maroon": ((.445, .168, .154), .88, WEA),
        "gold": ((.875, .575, .214), .81, {}),
        "shade": ((.608, .592, .478), .94, WEA),
        "magenta": ((.643, .169, .316), .86, WEA),
        "magenta_light": ((.690, .213, .356), .86, WEA),
        "flax": ((.712, .736, .694), .92, PLA),
        "tarp": ((.136, .400, .632), .84, WEA),
        "tarp_seam": ((.210, .493, .673), .87, WEA),
    }
    return {key: Bucket(f"V1_HillCrossingShop_{key}", M(f"hill_crossing_shop_{key}", color, roughness, **maps))
            for key, (color, roughness, maps) in finishes.items()}


def _door_station(frame, position):
    return sum((point - origin) * axis for point, origin, axis in zip(position, frame.o, frame.t, strict=True))


def _outside_door(a, b, door, additional_openings=()):
    for left, right in sorted(((door - .67, door + .67), *additional_openings)):
        if right <= a or left >= b:
            continue
        if left - a > .11:
            yield a, left
        a = max(a, right)
    if b - a > .11:
        yield a, b


def _fitted_frame(edge):
    from L2_facades import Frame

    start, end = edge
    span = math.dist(start, end)
    tx, tz = ((b - a) / span for a, b in zip(start, end, strict=True))
    return Frame(start, (tx, tz), (-tz, tx)), span


def _shallow_frame(frame, setback, scale):
    from L2_facades import Frame

    origin = tuple(p - setback * n for p, n in zip(frame.o, frame.n, strict=True))
    return Frame(origin, frame.t, tuple(scale * n for n in frame.n))


def _arched_pane(f, m, a, b, bottom, spring, height):
    radius = (b - a) * .5
    center = (a + b) * .5
    samples = [math.pi * i / 12 for i in range(13)]
    inner = [(center + radius * math.cos(a), spring + height * math.sin(a)) for a in samples]
    outer = [(center + (radius + .085) * math.cos(a), spring + (height + .085) * math.sin(a))
             for a in samples]
    m["glass"].face([f.p(x, y, .043) for x, y in [(a, bottom), (b, bottom), *inner]], f.nb)
    for first, second, third, fourth in zip(inner, inner[1:], outer[1:], outer):
        m["cream"].face([f.p(x, y, .120) for x, y in (first, second, third, fourth)], f.nb)
    for x in (a, b):
        f.box(m["cream"], x - .037, x + .037, bottom, spring + .005, .026, .118)
    f.box(m["cream"], center - .023, center + .023, bottom, spring + height - .025, .045, .075)
    f.box(m["cream"], a - .09, b + .09, bottom - .091, bottom + .035, .018, .205)


def _first_floor_sash(f, m, a, b, y):
    mid = (a + b) * .5
    _arched_pane(f, m, a, b, y, y + 1.80, .17)
    f.box(m["cream"], a + .023, b - .023, y + .022, y + .59, .046, .071)
    f.box(m["cream"], a, b, y + 1.53, y + 1.595, .047, .085)
    for x in (a, mid):
        f.quad(m["wood"], x + .083, x + (b - a) / 2 - .083, y + .142, y + .475, .073)


def _pilaster(f, m, x, y, top):
    f.box(m["cream"], x - .132, x + .132, y, top, .010, .122)
    for xoff in (-.071, 0.0, .071):
        f.box(m["cream"], x + xoff - .012, x + xoff + .012, y + .245, top - .18, .119, .145)
    for level in (y, y + .15, top - .17, top - .055):
        f.box(m["cream"], x - .168, x + .168, level, level + .062, .012, .173)


def _awning(f, m, a, b, y, depth):
    m["shade"].face((f.p(a, y, .032), f.p(b, y, .032), f.p(b, y - .13, depth),
                      f.p(a, y - .13, depth)), (0.0, 0.0, 1.0))
    m["wood"].face((f.p(a, y - .026, .035), f.p(b, y - .026, .035), f.p(b, y - .153, depth),
                     f.p(a, y - .153, depth)), (0.0, 0.0, -1.0))
    f.box(m["cream"], a, b, y - .181, y - .139, depth - .036, depth)


def _balaji_ground(f, span, door, m, main):
    from bandra_studio import write_sign

    store = (0.18, span * .55) if main else (span * .56, span - .13)
    additional = ()
    if not main:
        additional = (tuple(sorted((x - f.o[0]) / f.t[0] for x in BALAJI_RECESS_X)),)
    for a, b in _outside_door(.11, span - .11, door, additional):
        f.quad(m["shadow"], a, b, .18, 2.36, .041)
    for x in (store[0], sum(store) * .5, store[1]):
        if abs(x - door) > .76 and all(not left - .17 < x < right + .17 for left, right in additional):
            f.box(m["cream"], x - .146, x + .146, .16, 2.62, -.04, .093)
    f.box(m["fascia"], store[0], store[1], 2.39, 3.03, .023, .211)
    write_sign(f, m["letter"], "BALAJI", sum(store) * .5, 2.55, .219, (store[1] - store[0]) * .59, .31)
    for x in (store[0] + .50, store[1] - .50):
        emblem = [(x + .173 * math.cos(math.tau * i / 12), 2.695 + .173 * math.sin(math.tau * i / 12))
                  for i in range(12)]
        m["cream"].face([f.p(x, y, .223) for x, y in emblem], f.nb)
        f.box(m["letter"], x - .117, x + .117, 2.646, 2.719, .218, .227)
    _awning(f, m, store[0] - .05, store[1] + .05, 3.093, .44 if main else .43)
    count = round((store[1] - store[0]) / .11)
    if main:
        for i in range(count + 1):
            x = store[0] + (store[1] - store[0]) * i / count
            y = 2.355 - .110 * abs(math.sin(math.pi * i / 7))
            f.box(m["gold" if i % 3 else "maroon"], x - .026, x + .026, y, y + .036, .190, .235)
        bay_left, bay_right = store[1] + .22, span - .18
        f.box(m["fascia"], bay_left, bay_right, 2.45, 2.96, .028, .193)
        f.prism(m["shade"], [(bay_left, 2.95), (bay_right, 2.95), ((bay_left + bay_right) / 2, 3.22)], .042, .263)
        for a, b in _outside_door(bay_left + .1, bay_right - .1, door):
            f.quad(m["maroon"], a, b, .16, 2.40, .064)
    else:
        f.box(m["maroon"], .19, store[0] - .04, 2.39, 2.91, .030, .159)
        _awning(f, m, .19, store[0], 3.027, .44)


def _gallery(f, span, m, y):
    depth = .96
    f.box(m["cream"], .09, span - .09, y - .16, y + .08, -.03, depth)
    f.box(m["wood"], .10, span - .10, y - .27, y - .15, .06, depth - .07)
    bays = 4
    pitch = (span - .46) / bays
    for i in range(bays + 1):
        x = .23 + i * pitch
        f.box(m["cream"], x - .047, x + .047, y + .04, 8.60, depth - .108, depth - .021)
        f.prism(m["wood"], [(x - .17, y - .55), (x + .16, y - .144), (x - .17, y - .144)], .10, .61)
        if i == bays:
            continue
        for j in range(1, 11):
            bar = x + pitch * j / 11
            f.box(m["iron"], bar - .010, bar + .010, y + .13, y + 1.10, depth - .069, depth - .046)
        for level in (y + .39, y + .65, y + .90):
            f.box(m["iron"], x + .049, x + pitch - .047, level, level + .018, depth - .072, depth - .044)
        f.box(m["cream"], x, x + pitch, y + 1.11, y + 1.177, depth - .098, depth)
        _arched_pane(f, m, x + .65, x + pitch - .58, y + .13, y + 1.77, .16)
    for x in (.23, span - .23):
        f.box(m["cream"], x - .047, x + .047, y + 1.11, y + 1.177, .029, depth - .098, "FKLRTB")
        for level in (y + .39, y + .65, y + .90):
            f.box(m["iron"], x - .012, x + .012, level, level + .018, .029, depth - .057, "FKLRTB")
        for along_depth in (.125, .25, .375, .50, .625, .75):
            f.box(m["iron"], x - .012, x + .012, y + .07, y + 1.11,
                  along_depth - .011, along_depth + .011, "FKLRTB")


def _roof(f, span, back_edge, m):
    eave = 8.63
    ridge = 9.93
    # The broad gallery-side eave continues over the exposed historic end wall.
    near = 1.15
    outer = [f.p(-.21, eave, near), f.p(span + .21, eave, near)]
    for (x, z), extension in zip(back_edge, (.21, -.21), strict=True):
        outer.append((x + f.t[0] * extension - f.n[0] * .29,
                      -(z + f.t[1] * extension - f.n[1] * .29), eave))
    left_end = ((outer[0][0] + outer[3][0]) * .5, (outer[0][1] + outer[3][1]) * .5)
    right_end = ((outer[1][0] + outer[2][0]) * .5, (outer[1][1] + outer[2][1]) * .5)
    left = (left_end[0] + f.tb[0] * 2.61, left_end[1] + f.tb[1] * 2.61, ridge)
    right = (right_end[0] - f.tb[0] * 2.61, right_end[1] - f.tb[1] * 2.61, ridge)
    surfaces = ((outer[0], outer[1], right, left), (outer[2], outer[3], left, right),
                (outer[3], outer[0], left), (outer[1], outer[2], right))
    for i in range(round(span / .22)):
        x = i * .22 + .08
        f.prism(m["cream"], [(x, eave - .054), (x + .095, eave - .151),
                              (x + .192, eave - .054), (x + .192, eave + .018), (x, eave + .018)],
                near - .027, near + .017)
    f.box(m["cream"], -.19, span + .19, eave - .045, eave + .014, near - .034, near + .034)
    return surfaces


def _mota(f, span, door, m):
    from bandra_studio import write_sign

    f.quad(m["flax"], .075, span * .79, 2.95, 6.06, .049)
    f.quad(m["slate"], span * .79, span - .064, 2.90, 7.06, .055)
    f.box(m["magenta"], .13, span * .78, 5.63, 6.10, .065, .11)
    write_sign(f, m["cream"], "MOTA'S PARTY KINGDOM", span * .447, 5.769, .114, span * .64, .197)
    for t in (.18, .388, .600):
        center = span * t
        f.box(m["cream"], center - .48, center + .48, 3.12, 5.19, .053, .124)
        f.quad(m["glass"], center - .425, center + .425, 3.18, 5.11, .130)
    right = span * .875
    _first_floor_sash(f, m, right - .47, right + .47, 3.01)
    f.box(m["wood"], .055, span - .076, 6.052, 6.159, .013, .259)
    f.quad(m["shadow"], .142, span - .17, 6.14, 7.22, .087)
    for i in range(51):
        x = .157 + (span - .34) * i / 50
        f.box(m["cream"], x - .009, x + .009, 6.19, 7.20, .106, .126)
    for y in (6.25, 6.67, 7.14):
        f.box(m["cream"], .12, span - .17, y, y + .024, .108, .149)
    _awning(f, m, 0.02, span - .04, 7.28, .38)
    for a, b in ((.12, span * .43), (span * .48, span * .78)):
        for left, right in _outside_door(a, b, door):
            f.box(m["magenta"], left, right, .17, 2.46, .028, .089)
            for i in range(30):
                y = .203 + .074 * i
                f.box(m["magenta_light"], left + .025, right - .025, y, y + .011, .088, .100, faces="FT")
            write_sign(f, m["cream"], "MOTA'S", (left + right) / 2, 1.15, .103, right - left - .08, .256)
    f.box(m["magenta"], .12, span * .78, 2.43, 3.02, .026, .202)
    write_sign(f, m["cream"], "MOTA'S", span * .273, 2.60, .207, span * .25, .292)
    write_sign(f, m["cream"], "PARTY KINGDOM", span * .615, 2.62, .207, span * .249, .220)
    for x in (.165, span * .454, span * .779):
        f.box(m["flax"], x - .108, x + .108, .16, 2.48, .008, .103)
    for a, b in _outside_door(span * .787, span - .11, door):
        f.quad(m["shadow"], a, b, .16, 2.42, .034)
    _awning(f, m, span * .775, span - .075, 2.91, .28)
    # Blue sheet on the rooftop addition and small returns along the lower canopy.
    for a, b, base, top in ((.22, span * .58, 7.25, 8.59), (.075, span * .17, 2.89, 3.15)):
        segments = 12
        for i in range(segments):
            x1, x2 = a + (b - a) * i / segments, a + (b - a) * (i + 1) / segments
            low1 = base + .062 * math.sin(i * 1.81)
            low2 = base + .062 * math.sin((i + 1) * 1.81)
            depth = .12 + .036 * (i % 2)
            m["tarp_seam" if i in (1, 5, 9) else "tarp"].face(
                [f.p(x1, low1, depth), f.p(x2, low2, depth), f.p(x2, top, .104), f.p(x1, top, .104)], f.nb)
    _awning(f, m, .16, span * .605, 8.66, .272)


def build(collection, scene, keep_out):
    """Add fitted finishes and overhangs over the existing building collision."""
    from shapely.geometry import Polygon

    from ranwar_junction_shop_signs import street_frame
    from solid_architecture import footprint_volume, roof_volume

    parcels = {row["way"]: row for row in scene["buildings"]}
    building = parcels[BALAJI_WAY]
    hill, hill_span = _fitted_frame(BALAJI_FITTED_HILL)
    cross, return_span = _fitted_frame(BALAJI_FITTED_RETURN)
    mota, mota_span = street_frame(parcels[MOTA_WAY], MOTA_HILL, HILL_SAMPLE)
    m = _materials()

    low_hill = _shallow_frame(hill, .048, .14)
    for f, lower, width in ((hill, low_hill, hill_span), (cross, cross, return_span)):
        lower.quad(m["slate"], .005, width - .005, 3.03, 5.50, .030)
        f.quad(m["slate"], .005, width - .005, 5.50, 8.64, .030)
        f.box(m["cream"], .01, width - .01, 5.50, 5.63, -.028, .207)
    for x in np.linspace(.22, hill_span - .22, 5):
        _pilaster(low_hill, m, x, 3.15, 5.54)
    for x in np.linspace(hill_span / 8, hill_span * 7 / 8, 4):
        _first_floor_sash(low_hill, m, x - .63, x + .63, 3.19)
    for x in (return_span * .175, return_span * .414, return_span * .655, return_span * .884):
        _arched_pane(cross, m, x - .57, x + .57, 3.24, 4.90, .28)
        _arched_pane(cross, m, x - .50, x + .50, 6.13, 7.82, .035)
    for x in np.linspace(.20, return_span - .20, 5):
        _pilaster(cross, m, x, 3.17, 5.53)
        _pilaster(cross, m, x, 5.64, 8.50)
    _gallery(hill, hill_span, m, 5.69)

    # Enclose the upper roof volume at the rear where the generic shell ends.
    back, back_span = street_frame(building, ((17.05, -484.99), (15.10, -497.15)), (29.0, -490.0))
    end, end_span = _fitted_frame((BALAJI_FITTED_HILL[1], (17.05, -484.99)))
    for f, width in ((back, back_span), (end, end_span)):
        f.quad(m["slate"], .0, width, float(building["h"]) - .05, 8.64, .016)
    roof_surfaces = _roof(hill, hill_span, ((17.05, -484.99), (15.10, -497.15)), m)
    _balaji_ground(_shallow_frame(hill, .071, .13), hill_span, _door_station(hill, BALAJI_HILL_DOOR), m, True)
    _balaji_ground(cross, return_span, _door_station(cross, BALAJI_RETURN_DOOR), m, False)
    _mota(mota, mota_span, _door_station(mota, MOTA_DOOR), m)

    objects = []
    for bucket in m.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = bucket.name
            obj["bandra_section"] = "architecture"
            obj["clip_to_frontage"] = True
            obj["frontage_overhang_clearance_m"] = 4.5
            objects.append(obj)
    objects.append(roof_volume(collection, "V1_Balaji_HipRoof", roof_surfaces, 0.12, m["clay"].mat))
    upper = Polygon((*BALAJI_FITTED_HILL, (17.05, -484.99), (15.10, -497.15))).buffer(-.045)
    objects.append(footprint_volume(collection, "V1_Balaji_UpperVolume", upper.exterior.coords[:-1],
                                    float(building["h"]) - 0.035, 8.62, m["slate"].mat, collision_only=True))
    return objects
