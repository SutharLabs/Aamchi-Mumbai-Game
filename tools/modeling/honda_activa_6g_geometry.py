"""Bodywork and fittings for the 2020 Indian Activa 6G DLX.

Profiles are authored in vehicle metres, with +X forward and +Y rider right.
The launch-model owner manual and period Autocar and BikeWale road-test
photographs establish the panel breaks and visible hardware.
"""

import math

from mathutils import Matrix

from mumbai_street_vehicles import curve, grid, mix


def _samples(stations, steps=3):
    """Interpolate section tables without overshooting their envelope."""
    rows = []
    for pair, (first, last) in enumerate(zip(stations, stations[1:])):
        before = stations[max(0, pair - 1)]
        after = stations[min(pair + 2, len(stations) - 1)]
        for substep in range(steps):
            position = substep / steps
            span = last[0] - first[0]
            amount = position * position * (3 - 2 * position)
            row = [first[0] + position * span]
            for a, b, c, d in zip(before[1:], first[1:], last[1:], after[1:]):
                delta = c - b
                in_slope = 0.0 if (b - a) * delta <= 0 else (
                    (c - a) * span / (last[0] - before[0]))
                out_slope = 0.0 if (d - c) * delta <= 0 else (
                    (d - b) * span / (after[0] - first[0]))
                value = b + amount * delta + position * (1 - position) * (
                    (1 - position) * in_slope - position * out_slope)
                row.append(max(min(b, c), min(max(b, c), value)))
            rows.append(tuple(row))
    rows.append(stations[-1])
    return rows


def _ribbon(v, name, first, last, finish, *, reverse=False, steps=4):
    rows = [[mix(a, b, i / steps) for a, b in zip(first, last)]
            for i in range(steps + 1)]
    return grid(v, name, rows, finish, reverse=reverse)


def _closed_loft(v, name, sections, finish, *, reverse=False, cap_last=True):
    """Bridge closed section loops, orienting both end caps with the sides."""
    width = len(sections[0])
    faces = [tuple(reversed(range(width)))]
    for index in range(len(sections) - 1):
        for column in range(width):
            here = index * width + column
            next_column = index * width + (column + 1) % width
            faces.append((here, next_column, next_column + width, here + width))
    if cap_last:
        faces.append(tuple(range((len(sections) - 1) * width, len(sections) * width)))
    if reverse:
        faces = [tuple(reversed(face)) for face in faces]
    return v.mesh(name, [point for row in sections for point in row], faces, finish, smooth=True)


def _panel(v, name, outline, finish, *, outward=1, axis=0, bulge=0.0, roundness=1):
    """Fill a wrapped outline with a shallow crown along the viewing axis."""
    edge = curve(outline, roundness)
    count = len(edge)
    center = tuple(sum(p[axis] for p in edge) / count for axis in range(3))
    peak = tuple(value + bulge * outward if index == axis else value
                 for index, value in enumerate(center))
    shoulder = [mix(peak, p, .72) for p in edge]
    faces = []
    for index in range(count):
        neighbor = (index + 1) % count
        faces.extend(((index, neighbor, count + neighbor, count + index),
                      (count + index, count + neighbor, count * 2)))
    horizontal, vertical = (axis + 1) % 3, (axis + 2) % 3
    winding = sum(a[horizontal] * b[vertical] - b[horizontal] * a[vertical]
                  for a, b in zip(edge, edge[1:] + edge[:1]))
    if winding * outward < 0:
        faces = [tuple(reversed(face)) for face in faces]
    v.mesh(name, [*edge, *shoulder, peak], faces, finish, smooth=True)
    return edge


def _shift_x(points, distance):
    return [(x + distance, y, z) for x, y, z in points]


def _section_at(rows, coordinate):
    for a, b in zip(rows, rows[1:]):
        if coordinate <= b[0]:
            return mix(a, b, (coordinate - a[0]) / (b[0] - a[0]))
    return rows[-1]


def _smoothstep(value):
    fraction = max(0.0, min(1.0, value))
    return fraction * fraction * (3.0 - 2.0 * fraction)


def _front_mark(v, mark, center, size, finish, tilt):
    label = v.label(mark, center, (1, 0, 0), size, finish)
    orientation = Matrix.Rotation(tilt, 4, "Y") @ label.matrix_world.to_3x3().to_4x4()
    orientation.translation = label.location
    label.matrix_world = orientation


def _steering_collar(v, name, stations, finish):
    """Form a boot around the shared steering axis in its transverse planes."""
    caster = math.radians(27.5)
    sine, cosine = math.sin(caster), math.cos(caster)
    rings = []
    for height, forward, half_depth, half_width in _samples(stations, 3):
        center_x = .702 - height * math.tan(caster)
        points = []
        for index in range(32):
            angle = index * math.tau / 32
            depth = forward + half_depth * math.cos(angle)
            points.append((center_x + depth * cosine, half_width * math.sin(angle),
                           height + depth * sine))
        rings.append(points)
    return _closed_loft(v, name, rings, finish)


def _inner_leg_shield(v, edge_rows):
    # This fixed rear-facing mold wraps behind the fork and joins the tread
    # deck, leaving the fork and its brake cable in the front wheelhouse.
    profile = (
        (.279, .327, .149, .022),
        (.313, .322, .153, .021),
        (.387, .301, .150, .026),
        (.471, .280, .153, .033),
        (.553, .257, .159, .038),
        (.639, .234, .164, .044),
        (.720, .215, .154, .044),
        (.782, .206, .134, .041),
        (.827, .205, .108, .034),
        (.860, .205, .077, .028),
        (.873, .209, .058, .024),
    )
    widths = (-1, -.94, -.84, -.69, -.46, -.22, 0, .22, .46, .69, .84, .94, 1)
    back = [[(x + turned * t ** 4, width * t, z)
             for t in widths] for z, x, width, turned in _samples(profile, 4)]
    grid(v, "Apron | rider-facing molded leg shield", back, "plastic")
    for side, column in ((-1, 0), (1, -1)):
        outer = [(point[2], point[0], point[1]) for point in [row[column] for row in edge_rows]]
        end = [row[column] for row in back]
        front = [(x, y, z) for height in (row[2] for row in end)
                 for z, x, y in [_section_at(outer, height)]]
        center = [(mix(a, b, .62)[0], side * (abs(a[1]) * .35 + abs(b[1]) * .65 - .006), a[2])
                  for a, b in zip(end, front)]
        grid(v, "Apron | molded inner leg shield side return", [end, center, front],
             "plastic", reverse=side > 0)
        curve_points = [(x - .005, y * .77, z) for x, y, z in end if .327 < z < .778]
        v.tube("Apron | recessed inner plastic stiffener", curve_points, "trim", .0022)
    return _samples(profile, 4)


def _knee_fitting(sections, y, height, offset=0.0):
    _, x, width, turned = _section_at(sections, height)
    return (x + turned * (y / width) ** 4 + offset, y, height)


def _front_garnish(v, side, shell_at):
    """Fit the blind black garnish, two raised vanes, and hooked chrome edge."""
    label = "LH" if side < 0 else "RH"

    def fit(points, offset):
        fitted = []
        for y, z in points:
            lift = _smoothstep((z - .619) / .168)
            fitted.append(shell_at(side * (y + .006 * lift), z + .052 * lift, offset))
        return fitted

    border = ((.046, .609), (.059, .651), (.085, .703), (.111, .747), (.146, .787),
              (.143, .756), (.133, .720), (.113, .675), (.085, .639))
    _panel(v, f"Apron | {label} charcoal garnish pocket", fit(border, .0048), "trim", bulge=.003)
    vane_one = ((.052, .619), (.064, .644), (.088, .675), (.111, .711), (.136, .756))
    vane_two = ((.064, .632), (.085, .656), (.106, .686), (.124, .720), (.138, .750))
    for index, outline in enumerate((vane_one, vane_two), start=1):
        v.tube(f"Apron | {label} black garnish vane {index}", fit(outline, .0073),
               "black_satin", .0020, smooth=False)

    chrome = ((.052, .626), (.062, .661), (.084, .705), (.109, .746), (.140, .778),
              (.126, .751), (.107, .728), (.093, .704), (.080, .674), (.068, .648))
    _panel(v, f"Apron | {label} chrome garnish eyebrow", fit(chrome, .0078), "chrome",
           bulge=.002, roundness=0)


def _apron(v):
    # Z, leading crest, shoulder width, setback, wheelhouse depth and width.
    stations = (
        (.253, .466, .155, .037, .084, .151),
        (.300, .495, .161, .045, .094, .159),
        (.390, .540, .168, .063, .110, .165),
        (.480, .579, .171, .076, .128, .171),
        (.555, .614, .171, .086, .151, .173),
        (.602, .634, .174, .091, .161, .177),
        (.655, .642, .178, .097, .170, .177),
        (.713, .624, .179, .091, .162, .175),
        (.763, .587, .173, .080, .147, .164),
        (.808, .552, .167, .063, .131, .153),
        (.850, .523, .166, .053, .132, .153),
        (.881, .492, .163, .046, .131, .148),
        (.903, .461, .155, .039, .109, .135),
        (.921, .435, .138, .031, .090, .117),
        (.932, .414, .120, .023, .079, .101),
        (.937, .390, .103, .017, .060, .088),
    )
    sections = _samples(stations, 5)

    def shell_at(y, height, offset=0.0):
        _, crown, half, setback, *_ = _section_at(sections, height)
        span = min(1.0, abs(y) / half)
        # Shallow crease sweeps below each garnish into its stamped shoulder.
        crease = math.exp(-((span - .68) / .14) ** 2 - ((height - .605) / .063) ** 2)
        spine = .21 * span + .26 * span ** 2 + .53 * span ** 6
        tuck = .078 * _smoothstep((.511 - height) / .258) * _smoothstep((span - .70) / .30)
        return (crown - setback * spine - .017 * crease - tuck + offset, y, height)

    def surface(station, span, liner=False, offset=0.0):
        arch = .556 - .303 * _smoothstep((abs(span) - .55) / .44)
        level = station
        if station < .613:
            level = arch + (.613 - arch) * (station - .253) / (.613 - .253)
        z, crown, half, _, depth, inner_half = _section_at(sections, level)
        height = z - .006 * span * span * _smoothstep((z - .26) / .16)
        # The center rises into the cowl silhouette. The outer wings roll
        # down sooner and the rear return stays in front of the steering boot.
        side_drop = .012 * span * span * _smoothstep((z - .850) / .087)
        if liner:
            relief = .050 * _smoothstep((.678 - height) / .115) * (
                1 - _smoothstep((abs(span) - .47) / .40))
            return (crown - depth + relief + .017 * span * span, inner_half * span, height - side_drop)
        x, y, _ = shell_at(half * span, height, offset)
        return (x, y, height - side_drop)

    def joint(height):
        return .18 + .70 * _smoothstep((height - .48) / .36)

    cross_spans = (-1, -.96, -.91, -.85, -.78, -.70, -.63, -.55, -.47,
                   -.36, -.24, -.12, 0, .12, .24, .36, .47, .55, .63,
                   .70, .78, .85, .91, .96, 1)
    center_spans = (-1, -.92, -.77, -.57, -.37, -.19, 0, .19, .37, .57, .77, .92, 1)
    rows = [station for station, *_ in sections]
    inner = [[surface(z, span, liner=True) for span in cross_spans] for z in rows]
    inset = [[surface(z, t * (joint(z) - .009), offset=.0028) for t in center_spans] for z in rows]
    grid(v, "Apron | center nose molded cover", inset, "paint", reverse=True)
    grid(v, "Apron | recessed dark front wheelhouse liner", inner, "plastic")
    samples = [index / 20 for index in range(21)]
    for side, label, column in ((-1, "LH", 0), (1, "RH", -1)):
        shoulder = [[surface(z, side * (joint(z) + .008 + (1.0 - joint(z) - .008) * t))
                     for t in samples] for z in rows]
        grid(v, f"Apron | {label} stamped steel shoulder", shoulder, "paint", reverse=side > 0)
        v.tube(f"Apron | {label} center-cover blind shut line",
               [mix(a[column], b[0], .49) for a, b in zip(inset, shoulder)], "trim", .0015)
        bottom = [surface(.253, side * t) for t in samples]
        bottom_inside = [surface(.253, side * t, liner=True) for t in samples]
        lip = [mix(a, b, .21) for a, b in zip(bottom, bottom_inside)]
        grid(v, f"Apron | {label} rolled painted arch hem", [bottom, lip], "paint",
             reverse=side > 0)
        grid(v, f"Apron | {label} molded inner arch return", [lip, bottom_inside], "plastic",
             reverse=side > 0)
        outside_edge = [row[-1] for row in shoulder]
        inside_edge = [row[column] for row in inner]
        rolled_edge = [mix(a, b, .12) for a, b in zip(outside_edge, inside_edge)]
        grid(v, f"Apron | {label} painted rear edge flange", [outside_edge, rolled_edge], "paint",
             reverse=side < 0)
        grid(v, f"Apron | {label} dark shoulder return", [rolled_edge, inside_edge], "plastic",
             reverse=side < 0)
        v.tube(f"Apron | {label} liner seam", inside_edge, "trim", .0015)
        _front_garnish(v, side, shell_at)

    top_outer = [surface(rows[-1], span) for span in cross_spans]
    grid(v, "Apron | fixed molded upper return", [top_outer, inner[-1]], "paint", reverse=True)

    knee = _inner_leg_shield(v, inner)
    v.box("Ignition surround on inner knee shield", _knee_fitting(knee, .064, .793, -.008),
          (.018, .068, .058), "trim", .008, tilt=-.16)
    v.ring("Combination ignition lock escutcheon", _knee_fitting(knee, .065, .795, -.019),
           [(-.004, .015), (.002, .016)], "steel", axis="front", segments=24)
    v.box("Key slot", _knee_fitting(knee, .065, .795, -.024), (.005, .012, .003), "trim", .001)
    v.tube("Fold-out inner utility hook",
           [_knee_fitting(knee, 0, .691), _knee_fitting(knee, 0, .673, -.011),
            _knee_fitting(knee, 0, .666, -.023), _knee_fitting(knee, 0, .673, -.032)],
           "trim", .0055)
    _steering_collar(v, "Apron | tapered fixed steering-head collar",
                     ((.831, .012, .061, .076), (.851, .016, .067, .077),
                      (.872, .020, .064, .065), (.892, .015, .045, .053)),
                     "plastic")
    neck_width = (-.058, -.043, -.023, 0, .023, .043, .058)
    inner_top = [(y, x, z) for x, y, z in inner[-1]]
    neck_front = [(x, y, z) for offset in neck_width
                  for y, x, z in [_section_at(inner_top, offset)]]
    grid(v, "Apron | stationary steering-head shoulder cover",
         [[_knee_fitting(knee, y, .872) for y in neck_width],
          [(.270, y, .881) for y in neck_width],
          [(.307, y, .884) for y in neck_width], neck_front], "plastic")

    plate_height = .884
    plate_x, _, _ = shell_at(0, plate_height, .012)
    for y in (-.074, .074):
        v.tube("Apron | front registration plate support",
               [shell_at(y, plate_height, -.001), (plate_x, y, plate_height)], "trim", .005)
    v.box("Apron | front registration plate holder", (plate_x, 0, plate_height),
          (.010, .222, .039), "trim", .004, tilt=-.39)
    v.box("Apron | private Maharashtra front plate", (plate_x + .006, 0, plate_height + .002),
          (.005, .218, .035), "plate", .003, tilt=-.39)
    _front_mark(v, "MH 02 EG 6482", (plate_x + .010, 0, plate_height + .002), .022, "trim", -.39)
    _front_mark(v, "HONDA", shell_at(0, .915, .007), .015, "ink", -.72)


def build_front_mudguard(v, center):
    """Build the pressed front fender on the same moving fork as its strut."""
    wheel_x, _, wheel_z = center
    # Fore/aft position from axle, crown and hem heights from axle, and half-width.
    stations = (
        (-.132, .239, .135, .058), (-.113, .250, .122, .071),
        (-.073, .259, .124, .079), (-.021, .268, .128, .081),
        (.038, .261, .132, .078), (.094, .241, .134, .073),
        (.145, .214, .135, .067), (.182, .176, .135, .061),
        (.203, .147, .134, .053), (.218, .126, .126, .037),
    )
    spans = (-1, -.98, -.93, -.86, -.77, -.67, -.54, -.39, -.21, 0,
             .21, .39, .54, .67, .77, .86, .93, .98, 1)
    outer = []
    for x, crown, hem, half in _samples(stations, 5):
        row = []
        for fraction in spans:
            side = abs(fraction)
            shoulder = .24 * side ** 2 + .76 * _smoothstep((side - .53) / .47)
            inset = .013 * side ** 2 * _smoothstep((x - .145) / .073)
            row.append((wheel_x + x - inset, half * fraction,
                        wheel_z + crown + (hem - crown) * shoulder))
        outer.append(row)
    panel = grid(v, "Mudguard | pressed front fender", outer, "paint", reverse=True)
    thickness = panel.modifiers.new("Rolled steel shell thickness", "SOLIDIFY")
    thickness.thickness = .0031
    for side, column in ((-1, 0), (1, -1)):
        edge = [row[column] for row in outer[3:-2]]
        v.tube("Mudguard | folded edge lip", [(x, y * .94, z + .001) for x, y, z in edge],
               "paint", .0015, smooth=False)
        v.ring("Mudguard | front fork fastener", (wheel_x - .055, side * .0785, wheel_z + .141),
               [(-.0008, .0037), (.001, .0037)], "steel", segments=12)


def _floorboard(v):
    stations = (
        (-.331, .107, .235, .209),
        (-.235, .142, .270, .200),
        (-.137, .172, .291, .181),
        (-.060, .185, .294, .171),
        (.100, .186, .285, .172),
        (.242, .186, .283, .181),
        (.336, .179, .292, .196),
        (.419, .169, .311, .220),
        (.475, .161, .305, .248),
    )

    def nose_recess(point):
        x, y, z = point
        pull = .136 * max(0.0, (x - .299) / (.475 - .299))
        centre = 1 - _smoothstep((abs(y) - .110) / .049)
        return (x - pull * centre, y, z)

    loop, mat = [], []
    for x, half, upper, lower in _samples(stations, 4):
        # Dedicated transverse stations carry the concave nose through both
        # upper and belly skins rather than bridging it with a flat end cap.
        ring = [(x, -half * .82, lower), (x, -half * .97, lower + .018),
                (x, -half, upper - .028), (x, -half * .96, upper - .010),
                (x, -half * .82, upper)]
        ring += [(x, half * t, upper) for t in (-.70, -.55, -.33, 0, .33, .55, .70)]
        ring += [(x, half * .82, upper), (x, half * .96, upper - .010),
                 (x, half, upper - .028), (x, half * .97, lower + .018), (x, half * .82, lower)]
        ring += [(x, half * t, lower) for t in (.70, .55, .33, 0, -.33, -.55, -.70)]
        loop.append([nose_recess(point) for point in ring])
        mat.append([nose_recess((x, half * t, upper + .004 - .006 * t * t))
                    for t in (-.94, -.83, -.70, -.55, -.33, 0, .33, .55, .70, .83, .94)])
    _closed_loft(v, "Floorboard | bound painted sill shell", loop, "paint",
                 reverse=True, cap_last=False)
    nose = loop[-1]
    bottom_indices = (0, 23, 22, 21, 20, 19, 18, 17, 16)
    grid(v, "Floorboard | recessed wheel-facing closeout",
         [nose[4:13], [nose[index] for index in bottom_indices]], "plastic")
    for edge in (nose[:5], nose[12:17]):
        v.panel("Floorboard | painted forward wing closeout", list(reversed(edge)), "paint")
    grid(v, "Floorboard | black molded rider tread", mat, "floor")
    for side in (-1, 1):
        v.tube("Floorboard | moulded raised outer edge",
               [row[0 if side < 0 else -1] for row in mat], "trim", .003)
        for index in range(11):
            x = -.079 + index * .034
            z = .295 - .012 * min(1, (x + .08) / .19)
            v.tube("Floorboard | raised transverse tread",
                   [(x, side * .045, z + .004), (x - .011, side * .109, z + .005),
                    (x - .014, side * .151, z + .003)], "plastic", .0018, smooth=False)


def _tail_panels(v):
    # X, lower hem, upper deck, and maximum width.
    stations = (
        (-.902, .553, .646, .096),
        (-.866, .534, .685, .155),
        (-.807, .512, .721, .197),
        (-.720, .483, .742, .216),
        (-.643, .464, .743, .221),
        (-.607, .457, .743, .221),
        (-.470, .418, .737, .215),
        (-.332, .364, .720, .196),
        (-.216, .327, .711, .173),
        (-.111, .296, .701, .148),
        (-.096, .294, .700, .141),
        (-.058, .292, .694, .124),
        (-.032, .306, .683, .115),
    )
    # The swept shoulder has a short upper facet and broad lower draw.
    contour = ((0, .60), (.10, .76), (.24, .89), (.41, .974), (.57, 1),
               (.68, .988), (.73, .982), (.78, .942), (.90, .870), (1, .790))
    ends = _samples(stations, 4)

    def forward_rake(x, fraction):
        return x - .113 * max(0, (x + .416) / .384) * (1 - fraction) ** .80

    pan = []
    for side in (-1, 1):
        outside = [[(forward_rake(x, frac), side * width * amount,
                     lower + (upper - lower) * frac + .016 * math.sin(math.pi * frac) *
                     _smoothstep((-.42 - x) / .45))
                    for frac, amount in contour]
                   for x, lower, upper, width in ends]
        grid(v, "Tail | flowing pressed steel service panel", outside, "paint",
             reverse=side > 0)
        rim = [row[0] for row in outside]
        v.tube("Tail | rolled lower seam", rim, "trim", .0022)
        _ribbon(v, "Tail | lower molded side return", rim,
                [(x, y * .72, z - .017) for x, y, z in rim], "plastic", reverse=side > 0)
    def deck_edge(x, width, upper, y):
        t = y / (width * .790)
        return (x, y, upper + .009 * (1 - t * t))

    tub_stations = _samples(((-.643, .070), (-.583, .126), (-.411, .124),
                             (-.223, .105), (-.134, .073), (-.096, .042)), 4)
    lips = {-1: [], 1: []}
    for side in (-1, 1):
        deck_sections = [[], [], []]
        for x, _, upper, width in ends:
            inside = -.643 <= x <= -.096
            opening = _section_at(tub_stations, x)[1] if inside else 0.0
            inner = deck_edge(x, width, upper, side * opening)
            outer = deck_edge(x, width, upper, side * width * .790)
            lip = [mix(inner, outer, amount) for amount in (0, .33, .66, 1)]
            if inside:
                deck_sections[1].append(lip)
                lips[side].append(inner)
            if x <= -.643:
                deck_sections[0].append([mix(deck_edge(x, width, upper, 0), outer, amount)
                                         for amount in (0, .33, .66, 1)])
            if x >= -.096:
                deck_sections[2].append([mix(deck_edge(x, width, upper, 0), outer, amount)
                                         for amount in (0, .33, .66, 1)])
        for name, profile in zip(("rear deck", "saddle opening flange", "saddle nose deck"),
                                 deck_sections):
            grid(v, "Tail | " + name, profile, "paint", reverse=side < 0)

    for x, lower, _, width in ends:
        pan.append([(forward_rake(x, 0), width * .425 * t, lower - .017) for t in (-1, 0, 1)])
    grid(v, "Tail | belly return", pan, "plastic", reverse=True)

    x, lower, upper, width = stations[0]
    rear_fascia = [[(x - .006 * (1 - t * t), width * amount * t,
                     lower + (upper - lower) * frac) for t in (-1, -.75, -.40, 0, .40, .75, 1)]
                   for frac, amount in contour]
    grid(v, "Tail | body-colored lower lamp carrier", rear_fascia, "paint")

    # The body-colour panels end at the black underseat front console.
    x, bottom, top, width = stations[-1]
    rows = []
    for frac, amount in contour:
        rows.append([(forward_rake(x, frac) + .046 * (1 - t * t) *
                      math.sin(math.pi * (.24 + frac * .38)),
                      t * width * amount, bottom + (top + .017 * (1 - t * t) - bottom) * frac)
                     for t in (-1, -.89, -.70, -.45, 0, .45, .70, .89, 1)])
    grid(v, "Underseat | black rider-facing closeout", rows, "plastic", reverse=True)
    for side in (-1, 1):
        badge = v.label("ACTIVA 6G", (-.592, side * .221, .668),
                        (.02, side, .14), .035, "chrome")
        badge.data.shear = .19
        badge.data.extrude = .00055
        v.box("Pillion footrest | recessed mounting pocket", (-.223, side * .152, .322),
              (.125, .034, .036), "plastic", .010, tilt=-.20)
        v.box("Pillion footrest | folded cast pad", (-.230, side * .178, .323),
              (.104, .024, .023), "steel", .006, tilt=-.20)
        v.ring("Pillion footrest | hinge fastener", (-.272, side * .188, .315),
               [(-.003, .005), (.003, .005)], "steel", segments=10)
    flap = []
    for x, half_width in _samples(((-.883, .045), (-.877, .069), (-.847, .082),
                                   (-.806, .084), (-.776, .074), (-.761, .053)), 3):
        _, _, z, width = _section_at(ends, x)
        flap.append([deck_edge(x, width, z + .0028, half_width * t)
                     for t in (-1, -.76, -.48, 0, .48, .76, 1)])
    return [*lips[-1], *reversed(lips[1])], flap


def _saddle(v, tub_outline):
    # 692 mm from the rounded rider nose to the pillion rear edge.
    stations = (
        (-.704, .036, .752, .797),
        (-.682, .087, .751, .817),
        (-.635, .134, .757, .826),
        (-.548, .156, .755, .823),
        (-.430, .163, .750, .809),
        (-.316, .157, .739, .793),
        (-.212, .148, .728, .778),
        (-.131, .136, .719, .775),
        (-.072, .121, .709, .779),
        (-.025, .093, .704, .769),
        (-.012, .052, .701, .748),
    )
    upholstery, seat_piping = [], {-1: [], 1: []}
    for x, width, lower, upper in _samples(stations, 4):
        ring = []
        for step in range(36):
            theta = step * math.tau / 36
            sine, cosine = math.sin(theta), math.cos(theta)
            y = width * math.copysign(abs(cosine) ** .70, cosine)
            z = (lower + upper) / 2 + (upper - lower) / 2 * math.copysign(abs(sine) ** .72, sine)
            ring.append((x, y, z))
        upholstery.append(ring)
        for side in (-1, 1):
            seat_piping[side].append((x, side * width * .984, lower + (upper - lower) * .34))
    v.group = "Seat"
    _closed_loft(v, "Saddle | sculpted black vinyl over foam", upholstery, "cloth")
    for side in (-1, 1):
        v.tube("Saddle | piping along bound upholstery edge", seat_piping[side], "trim", .0012)
    carrier = [[(x, t * width * .82, lower - .001 + .010 * t * t)
                for t in (-1, -.82, -.50, 0, .50, .82, 1)]
               for x, width, lower, _ in _samples(stations, 3)]
    grid(v, "Saddle | injection-molded underside carrier", carrier, "plastic", reverse=True)
    for x, width, lower in ((-.60, .108, .756), (-.51, .128, .751), (-.39, .136, .744),
                            (-.26, .130, .730), (-.15, .112, .718)):
        v.tube("Saddle carrier | molded transverse brace",
               [(x, -width, lower + .010), (x, 0, lower), (x, width, lower + .010)],
               "plastic", .0043)
    for side in (-1, 1):
        for x, y, z in ((-.52, .105, .754), (-.20, .095, .729)):
            v.box("Saddle carrier | rubber bump stop", (x, side * y, z),
                  (.023, .019, .012), "trim", .004)
    v.box("Saddle | front steel hinge plate", (-.032, 0, .689), (.090, .075, .010),
          "steel", .005)
    v.tube("Saddle | aft latch striker", [(-.665, -.014, .752), (-.665, -.014, .746),
                                          (-.665, .014, .746), (-.665, .014, .752)],
           "steel", .0037)

    v.group = "Body"
    v.tube("Body | front saddle hinge spindle", [(.006, -.050, .705), (.006, .050, .705)],
           "plastic", .007)
    # Form the helmet bin with one wrapped rim and a shared floor boundary.
    # An explicit cyclic index preserves one edge at the closing seam.
    tub_bottom = [(-.350 + (x + .350) * .79, y * .69, .545 + .022 * abs(x + .36) / .29)
                  for x, y, _ in tub_outline]
    ring_width = len(tub_outline)
    levels = (tub_outline, [mix(a, b, .17) for a, b in zip(tub_outline, tub_bottom)],
              [mix(a, b, .82) for a, b in zip(tub_outline, tub_bottom)], tub_bottom)
    faces = [(band * ring_width + j, (band + 1) * ring_width + j,
              (band + 1) * ring_width + (j + 1) % ring_width,
              band * ring_width + (j + 1) % ring_width)
             for band in range(len(levels) - 1) for j in range(ring_width)]
    faces.append(tuple(reversed(range((len(levels) - 1) * ring_width,
                                      len(levels) * ring_width))))
    v.mesh("Underseat | one-piece molded helmet bin", [p for ring in levels for p in ring],
           faces, "plastic", smooth=True)
    v.tube("Underseat | molded storage tub upper flange", tub_outline, "trim", .0038, closed=True)
    v.box("Underseat | rear latch reinforcement", (-.645, 0, .744),
          (.047, .058, .009), "plastic", .004)
    v.box("Underseat | rear latch aperture", (-.645, 0, .750),
          (.018, .024, .003), "black_satin", .002)


def _rear_fittings(v, flap):
    # Painted fill flap opens above the lamp and below the grab handle.
    grid(v, "External fuel service lid", flap, "paint")
    outline = [*flap[0][:-1], *(row[-1] for row in flap[:-1]), *reversed(flap[-1][1:]),
               *(row[0] for row in reversed(flap[1:]))]
    v.tube("External fuel service lid | narrow perimeter shut line",
           [(x, y, z - .0013) for x, y, z in outline], "trim", .0012, closed=True)
    # A one-piece cast loop including the two integral mounting pads.
    rail_sections = []
    rail_path = curve([(-.464, -.179, .754), (-.519, -.183, .762),
                       (-.656, -.186, .789), (-.750, -.159, .814),
                       (-.817, -.092, .832), (-.834, 0, .834),
                       (-.817, .092, .832), (-.750, .159, .814),
                       (-.656, .186, .789), (-.519, .183, .762),
                       (-.464, .179, .754)], 3, closed=False)
    for index, (x, y, z) in enumerate(rail_path):
        first, last = rail_path[max(0, index - 1)], rail_path[min(len(rail_path) - 1, index + 1)]
        along_x, along_y = last[0] - first[0], last[1] - first[1]
        magnitude = math.hypot(along_x, along_y)
        rear = _smoothstep(1 - abs(y) / .155)
        width = .0125 + .0125 * rear
        section = []
        for step in range(16):
            angle = step * math.tau / 16
            across = math.copysign(abs(math.cos(angle)) ** .72, math.cos(angle))
            rise = math.copysign(abs(math.sin(angle)) ** .68, math.sin(angle))
            section.append((x - along_y * width * across / magnitude,
                            y + along_x * width * across / magnitude,
                            z + (.008 + .008 * rear) * rise))
        rail_sections.append(section)
    _closed_loft(v, "Tail | cast aluminum pillion grab loop", rail_sections, "steel")
    for side in (-1, 1):
        v.box("Tail | covered grab-loop anchor shoe", (-.486, side * .175, .744),
              (.063, .025, .020), "steel", .010, tilt=.19)
    grab_mark = v.label("HONDA", (-.861, 0, .835), (-1, 0, 0), .024, "black_satin")
    grab_mark.data.extrude = .0004

    lamp = [
        (-.909, -.079, .605), (-.888, -.130, .605), (-.838, -.175, .621),
        (-.792, -.191, .658), (-.832, -.165, .674), (-.885, -.100, .682),
        (-.913, 0, .685), (-.885, .100, .682), (-.832, .165, .674),
        (-.792, .191, .658), (-.838, .175, .621), (-.888, .130, .605),
        (-.909, .079, .605), (-.912, 0, .603),
    ]
    housing = [(x - .006, y * 1.045, z) for x, y, z in lamp]
    bezel = _panel(v, "Tail lamp | shared wraparound housing", housing, "black_satin",
                   outward=-1, bulge=.003, roundness=2)
    v.tube("Tail lamp | narrow perimeter gasket", _shift_x(bezel, .002),
           "trim", .002, closed=True)
    red = [(-.913, -.090, .610), (-.899, -.126, .623), (-.891, -.128, .667),
           (-.908, -.074, .679), (-.918, 0, .681), (-.908, .074, .679),
           (-.891, .128, .667), (-.899, .126, .623), (-.913, .090, .610),
           (-.918, 0, .608)]
    _panel(v, "Tail lamp | broad ruby stop and position lens", _shift_x(red, -.010),
           "red", outward=-1, bulge=.008, roundness=2)
    for side in (-1, 1):
        wing = [(-.902, side * .103, .609), (-.890, side * .133, .631),
                (-.885, side * .133, .672), (-.836, side * .166, .670),
                (-.801, side * .187, .657), (-.843, side * .175, .625),
                (-.884, side * .130, .609)]
        wing = [(x - .014, y + side * .010 * _smoothstep((abs(y) - .10) / .08), z)
                for x, y, z in wing]
        _panel(v, "Tail lamp | clear integrated turn lens", wing, "clear", outward=-1,
               bulge=.0015, roundness=2)
        # Small internal amber capsule and molded flutes continue to the wing.
        capsule = [mix(wing[2], wing[6], .20), mix(wing[3], wing[5], .22),
                   mix(wing[3], wing[5], .54), mix(wing[2], wing[6], .53)]
        _panel(v, "Tail lamp | amber turn-signal capsule",
               _shift_x(capsule, -.002), "orange", outward=-1, bulge=.0005)
        for index in range(1, 6):
            fraction = index / 7
            low = mix(wing[6], wing[5], fraction)
            high = mix(wing[2], wing[4], fraction)
            v.tube("Tail lamp | fine indicator optical flute",
                   _shift_x([mix(low, high, .18), mix(low, high, .78)], -.0018),
                   "chrome", .00045, smooth=False)
    mudflap = [[(x + .014 * t * t, width * t, z)
                for t in (-1, -.78, -.43, 0, .43, .78, 1)]
               for x, width, z in ((-.785, .095, .546), (-.820, .089, .523),
                                   (-.850, .083, .498), (-.857, .083, .471),
                                   (-.866, .081, .399), (-.861, .068, .345))]
    grid(v, "Rear mudguard | molded plate carrier and lower flap", mudflap, "plastic", reverse=True)
    v.box("Rear rectangular red reflector", (-.866, 0, .499), (.019, .073, .028), "red", .005)
    v.box("Rear private registration holder", (-.864, 0, .421),
          (.014, .181, .090), "trim", .005)
    v.box("Rear private Maharashtra plate", (-.875, 0, .421),
          (.010, .174, .083), "plate", .004)
    v.label("MH 02\nEG 6482", (-.881, 0, .421), (-1, 0, 0), .025, "trim")


def _cowl_shell(v):
    # Half sections from the launch-model cowl and headlamp close-ups. The
    # central brow dips over the LED lens and the mirror shoulders fall away.
    stations = (
        (0, .455, 1.055, .341, 1.142, .442, .970),
        (.027, .453, 1.057, .340, 1.141, .440, .971),
        (.060, .445, 1.062, .337, 1.134, .436, .976),
        (.084, .434, 1.071, .334, 1.122, .428, .982),
        (.100, .424, 1.072, .331, 1.114, .418, .988),
        (.114, .412, 1.061, .326, 1.105, .408, .990),
        (.134, .400, 1.055, .321, 1.089, .394, .994),
        (.154, .382, 1.055, .317, 1.083, .367, .998),
        (.176, .362, 1.059, .313, 1.078, .345, 1.000),
        (.189, .345, 1.060, .312, 1.075, .334, 1.004),
        (.195, .334, 1.051, .312, 1.063, .327, 1.007),
    )
    positive = _samples(stations, 2)
    sections = [(-y, *values) for y, *values in reversed(positive[1:])] + positive
    brow = [(fx, y, fz) for y, fx, fz, *_ in sections]
    crest = [(cx, y * .93, cz) for y, _, _, cx, cz, *_ in sections]
    lip = [(kx, y, kz) for y, *_, kx, kz in sections]
    paint = "cowl_paint" if "cowl_paint" in v.finish else "paint"
    roof = [[(x + lift, y, z + height)
             for x, y, z in [mix(a, b, t) for a, b in zip(brow, crest)]]
            for t, lift, height in ((.11, .002, .004), (.43, .003, .007), (.72, 0, .005))]
    aft = [(.261 + .038 * (abs(y) / .195) ** 2, y * .87,
            1.098 - .036 * (abs(y) / .195) ** 1.45) for y, *_ in sections]
    lower = [(.229 + .080 * (abs(y) / .195) ** 1.6, y * .82,
              .991 + .016 * (abs(y) / .195)) for y, *_ in sections]
    chin = [(.327 - .013 * (abs(y) / .195), y * .95,
             .961 + .037 * (abs(y) / .195) ** 1.4) for y, *_ in sections]
    grid(v, "Handlebar | main molded hood with dipped LED brow", [brow, *roof, crest, aft],
         paint, reverse=True)
    grid(v, "Handlebar | painted lower lens sill", [chin, lip], paint, reverse=True)
    _ribbon(v, "Handlebar | rear black cockpit case", lower, aft, "plastic")
    _ribbon(v, "Handlebar | tucked black underside", lower, chin, "plastic", reverse=True)
    _steering_collar(v, "Handlebar | short steering neck boot",
                     ((.900, .017, .044, .053), (.917, .028, .050, .059),
                      (.940, .038, .060, .075), (.958, .050, .061, .089),
                      (.972, .060, .055, .100)), "plastic")
    for side, column in ((-1, 0), (1, -1)):
        _panel(v, "Handlebar | closed painted wing return",
               [chin[column], lip[column], brow[column], *[row[column] for row in roof],
                crest[column], aft[column], lower[column]],
               paint, outward=side, axis=1, bulge=.003)
    _panel(v, "Handlebar | deep optics mounting tray",
           [*_shift_x(lip, -.004), *reversed(_shift_x(brow, -.004))], "trim", bulge=.001)


def _lamp_optics(v):
    half = [(.451, 0, 1.053), (.444, .044, 1.054), (.436, .068, 1.059),
            (.427, .089, 1.066), (.423, .100, 1.062), (.426, .101, 1.047),
            (.436, .077, .980), (.443, .055, .977), (.448, 0, .973)]
    lens = [(x, -y, z) for x, y, z in reversed(half[1:-1])] + half
    edge = _panel(v, "Headlamp | integral center lens and optical reflector", lens, "lamp", bulge=.006)
    v.tube("Headlamp | narrow dark lens surround", _shift_x(edge, -.0006), "black_satin", .0021,
           closed=True)
    eyebrow = [(.451, -.093, 1.053), (.453, -.061, 1.048), (.457, 0, 1.043),
               (.453, .061, 1.048), (.451, .093, 1.053), (.452, .077, 1.031),
               (.459, .046, 1.022), (.462, 0, 1.019), (.459, -.046, 1.022), (.452, -.077, 1.031)]
    _panel(v, "Headlamp | smoked eyebrow dividing the LED chambers", eyebrow, "black_satin", bulge=.0014)
    led_bar = [(.441, -.083, 1.059), (.450, -.050, 1.052), (.454, 0, 1.049),
               (.450, .050, 1.052), (.441, .083, 1.059)]
    v.tube("Headlamp | clear upper running-light prism", curve(led_bar, 2, closed=False),
           "clear", .0027)
    for side in (-1, 1):
        cell = [(.455, side * .026, .984), (.454, side * .057, .984),
                (.453, side * .078, 1.030), (.462, side * .031, 1.022)]
        _panel(v, "Headlamp | paired silver lower reflector chambers", cell, "chrome", bulge=.002)
        for index in range(6):
            t = (index + .4) / 6.0
            a = mix(cell[0], cell[1], t)
            b = mix(cell[3], cell[2], t)
            v.tube("Headlamp | engraved clear reflector fluting", _shift_x([a, b], .003),
                   "clear", .00065, smooth=False)

        wing = [(.439, side * .082, .981), (.431, side * .100, 1.017),
                (.416, side * .119, 1.045), (.370, side * .169, 1.051),
                (.350, side * .189, 1.057), (.354, side * .188, 1.039),
                (.366, side * .179, 1.020), (.390, side * .151, 1.006),
                (.412, side * .117, .990)]
        rim = _panel(v, "Handlebar | clear swept indicator lens", wing, "clear", bulge=.004)
        v.tube("Handlebar | compressed indicator seal", _shift_x(rim, -.001), "black_satin", .0015,
               closed=True)
        facets = [(.424, side * .102, .998), (.416, side * .125, 1.036),
                  (.372, side * .169, 1.043), (.376, side * .165, 1.022)]
        _panel(v, "Handlebar | amber reflector behind clear signal lens", facets, "orange", bulge=.003)
        for t in (.16, .34, .52, .70, .88):
            a = mix(facets[0], facets[1], t)
            b = mix(facets[3], facets[2], t)
            v.tube("Handlebar | horizontal clear indicator prism", _shift_x([a, b], .003),
                   "chrome", .00082, smooth=False)


def _mirror(v, side):
    v.tube("Mirror | black stalk with a formed outer bend",
           [(.326, side * .163, 1.066), (.315, side * .170, 1.102),
            (.303, side * .193, 1.143), (.290, side * .258, 1.202)], "black_satin", .0051)
    v.tube("Mirror | rubber seating collar",
           [(.326, side * .163, 1.065), (.319, side * .168, 1.085)], "trim", .010)
    silhouette = [
        (.288, side * .248, 1.202), (.284, side * .252, 1.229),
        (.279, side * .279, 1.260), (.276, side * .335, 1.266),
        (.275, side * .360, 1.248), (.272, side * .352, 1.224),
        (.275, side * .325, 1.199), (.282, side * .278, 1.188),
    ]
    outline = curve(silhouette, 2)
    middle = tuple(sum(point[axis] for point in outline) / len(outline) for axis in range(3))
    rings = [_shift_x([mix(middle, point, scale) for point in outline], depth)
             for scale, depth in ((.94, -.009), (1, -.006), (.985, .002), (.82, .010), (.46, .014))]
    _closed_loft(v, "Mirror | angular ABS shell and formed retention lip", rings, "plastic",
                 reverse=side > 0)
    silver = _shift_x([mix(middle, point, .92) for point in outline], -.011)
    frame = _panel(v, "Mirror | inset reflective glass", silver, "chrome", outward=-1, bulge=.0015,
                   roundness=0)
    v.tube("Mirror | black glass retaining seam", frame, "black_satin", .0016, closed=True)
    v.tube("Mirror | molded rear strengthening crease",
           [(.299, side * .264, 1.206), (.298, side * .302, 1.211), (.290, side * .345, 1.227)],
           "black_satin", .0016)


def _handlebar(v):
    v.group = "Steer"
    _cowl_shell(v)
    _lamp_optics(v)
    for side in (-1, 1):
        v.tube("Handlebar | steel end beneath switchgear",
               [(.334, side * .125, 1.029), (.301, side * .230, 1.028),
                (.277, side * .334, 1.026)], "steel", .010)
        v.box("Handlebar | textured switchgear", (.302, side * .193, 1.024),
              (.056, .051, .058), "plastic", .010, tilt=.14)
        v.box("Handlebar | beam or starter thumb switch", (.266, side * .197, 1.035),
              (.018, .019, .017), "trim", .004)
        v.tube("Handlebar | molded rubber hand grip", [(.298, side * .219, 1.028),
                                                     (.278, side * .338, 1.026)],
               "tire", .017)
        for index in range(8):
            frac = (index + 1) / 9
            x, y, z = mix((.298, side * .219, 1.028), (.278, side * .338, 1.026), frac)
            grip_ring = [(x + .017 * math.cos(turn * math.tau / 20),
                          y + side * .003 * math.cos(turn * math.tau / 20),
                          z + .017 * math.sin(turn * math.tau / 20)) for turn in range(20)]
            v.tube("Handlebar | grip reinforcement rib", grip_ring, "trim", .0009,
                   closed=True, smooth=False)
        v.tube("Handlebar | sculpted brake lever",
               curve([(.340, side * .199, 1.013), (.359, side * .237, 1.010),
                      (.346, side * .294, 1.001), (.317, side * .339, .999)],
                     2, closed=False), "black_satin" if "black_satin" in v.finish else "trim", .0048)
        v.ring("Handlebar | brake lever rounded end", (.317, side * .339, .999),
               [(-.006, .003), (0, .007), (.006, .003)], "trim", segments=12)
        _mirror(v, side)
    _instrument_panel(v)


def _instrument_panel(v):
    def dial(u, w, depth=0):
        shoulder_wrap = .024 * (abs(u) / .097) ** 1.75
        return (.245 + .30 * w + shoulder_wrap - depth, u, 1.052 + w)

    outline = [(-.097, .012), (-.094, .024), (-.077, .031), (-.052, .041),
               (-.020, .046), (.020, .046), (.052, .041), (.077, .031),
               (.094, .024), (.097, .012), (.085, -.004), (.067, -.014),
               (.036, -.030), (.026, -.039), (-.026, -.039), (-.036, -.030),
               (-.067, -.014), (-.085, -.004)]
    ring = _panel(v, "Instruments | molded rim around the analog speedometer and fuel dial",
                  [dial(u, w, .004) for u, w in outline], "plastic", outward=-1, bulge=.002)
    v.tube("Instruments | black meter-cover gasket", ring, "trim", .0024, closed=True)
    face = [dial(u * .95, (w - .003) * .90, .008) for u, w in outline]
    finish = "cluster_dial" if "cluster_dial" in v.finish else "black_satin"
    _panel(v, "Instruments | original painted analog dial artwork", face, finish, outward=-1)
    data = v.parts[-1].data
    for vertex in data.vertices:
        _, y, height = vertex.co
        vertex.co.x = dial(-y, height - 1.052, .008)[0]
    data.update()
    uv = data.uv_layers.new(name="UVMap")
    for loop in data.loops:
        _, y, height = data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (.5 - y / .185, (height - 1.052 + .043) / .094)

    v.tube("Instruments | resting speedometer needle", [dial(-.061, 0, .012),
                                                      dial(.001, -.003, .012)],
           "ink", .0016)
    v.tube("Instruments | fuel-gauge needle", [dial(.000, -.031, .012), dial(.008, -.021, .012)],
           "ink", .0013)
    for center in (dial(.001, -.003, .012), dial(0, -.030, .012)):
        v.ring("Instruments | press-fit needle hub", center,
               [(-.0008, .003), (.0002, .003)], "black_satin", axis="front", segments=14)


def build(v):
    """Build static body, opening saddle and steering-mounted cowl."""
    v.group = "Body"
    _apron(v)
    _floorboard(v)
    tub_outline, flap = _tail_panels(v)
    _saddle(v, tub_outline)
    _rear_fittings(v, flap)
    _handlebar(v)
    v.group = "Body"
    return v
