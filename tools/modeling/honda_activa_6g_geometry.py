"""Bodywork and fittings for the 2020 Indian Activa 6G DLX.

Profiles are authored in vehicle metres, with +X forward and +Y rider right.
The launch-model owner manual and period Autocar and BikeWale road-test
photographs establish the panel breaks and visible hardware.
"""

import math

import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

from honda_activa_6g_cockpit_paint import DIAL_PRINT_DEPTH, FUEL_ARC, NEEDLE_DEPTH, ODOMETER, SPEED_ARC
from honda_activa_6g_cockpit_paint import dial, dial_origin, dial_uv
from honda_activa_6g_controls import build_handle_controls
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


def _closed_loft(v, name, sections, finish, *, reverse=False, cap_last=True, cyclic=False):
    """Bridge closed section loops, orienting both end caps with the sides."""
    width = len(sections[0])
    faces = [] if cyclic else [tuple(reversed(range(width)))]
    for index in range(len(sections) if cyclic else len(sections) - 1):
        following = (index + 1) % len(sections)
        for column in range(width):
            here = index * width + column
            next_column = index * width + (column + 1) % width
            faces.append((here, next_column, following * width + (column + 1) % width,
                          following * width + column))
    if cap_last and not cyclic:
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


def _front_mark(v, mark, center, size, finish, tilt, *, rear=False):
    label = v.label(mark, center, (-1 if rear else 1, 0, 0), size, finish)
    orientation = Matrix.Rotation(tilt, 4, "Y") @ label.matrix_world.to_3x3().to_4x4()
    orientation.translation = label.location
    label.matrix_world = orientation


def _steering_collar(v, name, stations, finish, *, bore_radius=None):
    """Form a boot around the shared steering axis in its transverse planes."""
    caster = math.radians(27.5)
    sine, cosine = math.sin(caster), math.cos(caster)
    rings = []
    bore = []
    for height, forward, half_depth, half_width in _samples(stations, 3):
        center_x = .702 - height * math.tan(caster)
        points = []
        for index in range(32):
            angle = index * math.tau / 32
            depth = forward + half_depth * math.cos(angle)
            points.append((center_x + depth * cosine, half_width * math.sin(angle),
                           height + depth * sine))
        rings.append(points)
        if bore_radius is not None:
            bore.append([(center_x + bore_radius * cosine * math.cos(index * math.tau / 32),
                          bore_radius * math.sin(index * math.tau / 32),
                          height + bore_radius * sine * math.cos(index * math.tau / 32))
                         for index in range(32)])
    if bore:
        # Return through the bore to give both ends a real annular wall.
        return _closed_loft(v, name, [*rings, *reversed(bore)], finish, cyclic=True)
    return _closed_loft(v, name, rings, finish)


def _rider_cover_x(height):
    """Shared neutral-steer datum for the moving rear case and fixed inner shield."""
    return .202 - .58 * (height - .873)


def _inner_leg_shield(v, edge_rows):
    # The lower cover sweeps forward to the knee recess, then returns under
    # the ignition. The edges wrap into the apron and taper under the bars.
    profile = (
        (.283, .240, .155, .025),
        (.312, .252, .155, .027),
        (.388, .260, .150, .031),
        (.472, .277, .149, .034),
        (.554, .295, .149, .036),
        (.629, .310, .151, .040),
        (.692, .302, .147, .042),
        (.743, .281, .139, .041),
        (.787, _rider_cover_x(.787), .130, .031),
        (.827, _rider_cover_x(.827), .108, .028),
        (.860, _rider_cover_x(.860), .081, .025),
        (.873, _rider_cover_x(.873), .061, .022),
    )
    widths = (-1, -.94, -.83, -.70, -.54, -.36, -.18, 0, .18, .36, .54, .70, .83, .94, 1)
    sections = _samples(profile, 3)
    back = [[_knee_point(z, x, width, turned, t) for t in widths]
            for z, x, width, turned in sections]
    # Extend the shared rider-facing slope across the collar, ending at
    # the stationary half of the articulation seam.
    upper_lip = [[(_rider_cover_x(z) + .012 * abs(t) ** 3 - setback, width * t, z)
                  for t in widths]
                 for z, width, setback in ((.882, .060, .001), (.891, .059, .003), (.899, .059, .004))]
    grid(v, "Apron | rider-facing molded leg shield", [*back, *upper_lip], "plastic")
    for side, column in ((-1, 0), (1, -1)):
        outer = [(point[2], point[0], point[1]) for point in [row[column] for row in edge_rows]]
        end = [row[column] for row in back]
        front = [(x, y, z) for height in (row[2] for row in end)
                 for z, x, y in [_section_at(outer, height)]]
        center = [(mix(a, b, .64)[0], side * (abs(a[1]) * .32 + abs(b[1]) * .68 - .010), a[2])
                  for a, b in zip(end, front)]
        grid(v, "Apron | molded inner leg shield side return", [end, center, front],
             "plastic", reverse=side > 0)
    return sections


def _knee_point(z, x, width, turned, span):
    # Shallow side recesses flank the central spine of the molded cover.
    relief = _smoothstep((z - .285) / .065) * (1 - _smoothstep((z - .604) / .156))
    side = abs(span)
    channel = .017 * math.exp(-((side - .53) / .24) ** 2)
    fork_recess = .030 * _smoothstep((z - .52) / .11) * (1 - _smoothstep((z - .695) / .098))
    fork_recess *= _smoothstep((side - .10) / .15) * (1 - _smoothstep((side - .57) / .15))
    ignition_recess = .024 * math.exp(-((z - .841) / .043) ** 2 - ((span - .66) / .32) ** 2)
    return (x + turned * span ** 4 + channel * relief - fork_recess + ignition_recess, width * span, z)


def _knee_fitting(sections, y, height, offset=0.0):
    _, x, width, turned = _section_at(sections, height)
    face_x, _, _ = _knee_point(height, x, width, turned, y / width)
    return (face_x + offset, y, height)


_GARNISH_SECTIONS = ((.636, .049, .053), (.655, .055, .079), (.685, .066, .105),
                     (.715, .079, .122), (.750, .097, .140), (.786, .121, .150),
                     (.820, .145, .151))


def _front_garnish(v, side, shell_at):
    """Fit the recessed garnish base, molded vanes and separate bright cap."""
    label = "LH" if side < 0 else "RH"

    sections = _samples(_GARNISH_SECTIONS, 2)

    def band(spans, depths):
        return [[shell_at(side * (low + (high - low) * span), height, depth)
                 for span, depth in zip(spans, depths)] for height, low, high in sections]

    base = band((0, .22, .5, .78, 1), (.0012, .0032, .0038, .0035, .0012))
    grid(v, f"Apron | {label} charcoal garnish pocket", base, "trim", reverse=side < 0)
    perimeter = [row[0] for row in base] + [row[-1] for row in reversed(base)]
    v.tube(f"Apron | {label} recessed garnish seal", perimeter,
           "black_satin", .00065, closed=True, smooth=False)
    grid(v, f"Apron | {label} clipped bright garnish cap",
         band((.17, .25, .34, .42), (.0038, .0051, .0051, .0040)),
         "chrome", reverse=side < 0)
    for index, offset in enumerate((.52, .72), start=1):
        grid(v, f"Apron | {label} molded garnish vane {index}",
             band((offset, offset + .075, offset + .15), (.0040, .0051, .0040)),
             "black_satin", reverse=side < 0)


def _inner_shield_hardware(v, knee):
    def fit(points, offset):
        return [_knee_fitting(knee, y, z, offset) for y, z in points]

    bezel = ((.037, .828), (.043, .822), (.072, .822), (.079, .828),
             (.077, .853), (.072, .859), (.045, .859), (.038, .853))
    inset = [(.058 + (y - .058) * .83, .841 + (z - .841) * .84) for y, z in bezel]
    outer = _panel(v, "Inner shield | recessed ignition bezel", fit(bezel, -.0018),
                   "plastic", outward=-1, bulge=.0006, roundness=1)
    v.tube("Inner shield | ignition bezel shut line", outer, "trim", .0007, closed=True, smooth=False)
    _panel(v, "Inner shield | key and twin release switch plate", fit(inset, -.004),
           "black_satin", outward=-1, bulge=.0012, roundness=1)

    key_y, key_z = .054, .846
    for label, height, radius in (("key cylinder", key_z, .0051), ("security shutter", .833, .0058)):
        ring = [(key_y + radius * math.cos(i * math.tau / 20),
                 height + radius * math.sin(i * math.tau / 20)) for i in range(20)]
        _panel(v, f"Inner shield | flush {label} face", fit(ring, -.0057),
               "steel", outward=-1, bulge=.0006, roundness=0)
    v.tube("Inner shield | dark key slot", fit(((key_y - .0025, key_z), (key_y + .0025, key_z)), -.007),
           "black_satin", .0007, smooth=False)
    rocker = ((.062, .828), (.072, .828), (.074, .852), (.062, .853))
    _panel(v, "Inner shield | two-way fuel lid and seat rocker", fit(rocker, -.0061),
           "black_satin", outward=-1, bulge=.0008, roundness=1)

    hook_pocket = ((-.018, .695), (-.021, .722), (-.011, .738), (.011, .738),
                   (.021, .722), (.018, .695), (0, .687))
    _panel(v, "Inner shield | molded luggage-hook recess", fit(hook_pocket, -.0008),
           "black_satin", outward=-1, bulge=.0016)
    v.tube("Inner shield | fold-out luggage hook",
           fit(((0, .727), (0, .714), (.002, .702), (.002, .709)), -.007),
           "trim", .0042, smooth=False)

    lid = ((-.028, .343), (.028, .343), (.034, .353), (.031, .440),
           (.024, .452), (-.024, .452), (-.031, .440), (-.034, .353))
    lid_edge = _panel(v, "Inner shield | frame-number access lid", fit(lid, -.001),
                      "plastic", outward=-1, bulge=.0013, roundness=1)
    v.tube("Inner shield | access-lid shut line", lid_edge, "trim", .0008, closed=True, smooth=False)
    for side in (-1, 1):
        for y, z in ((.112, .751), (.127, .593), (.132, .419)):
            v.ring("Inner shield | recessed cover fixing", _knee_fitting(knee, side * y, z, -.002),
                   [(-.001, .0032), (.001, .0035)], "black_satin", axis="front", segments=10)


def _apron(v):
    # Z, leading crest, shoulder width, setback, wheelhouse depth and width.
    stations = (
        (.253, .466, .155, .037, .084, .151),
        (.300, .495, .161, .045, .094, .159),
        (.390, .540, .168, .063, .110, .165),
        (.480, .579, .167, .082, .138, .161),
        (.555, .609, .174, .093, .148, .164),
        (.602, .624, .187, .097, .156, .166),
        (.655, .632, .196, .101, .162, .168),
        (.713, .620, .201, .094, .154, .168),
        (.763, .587, .199, .080, .147, .164),
        (.808, .552, .193, .063, .131, .153),
        (.850, .523, .190, .053, .132, .153),
        (.881, .492, .178, .046, .131, .148),
        (.903, .461, .158, .039, .109, .135),
        (.921, .435, .140, .031, .090, .117),
        (.932, .414, .120, .023, .079, .101),
        (.937, .390, .103, .017, .060, .088),
    )
    sections = _samples(stations, 5)
    # Side photos scaled to Honda's wheelbase put the painted crest behind
    # the former envelope. The wheelhouse liner keeps its own clearance shape.
    painted_recess = _samples(((.253, 0.0), (.480, .003), (.555, .013),
                               (.602, .037), (.655, .048), (.713, .057),
                               (.763, .060), (.808, .063), (.850, .062),
                               (.881, .051), (.903, .041), (.921, .023),
                               (.937, 0.0)))
    # The steel shoulders roll rearwards around the charcoal shield. Set
    # the visible shut line from the registered right-side launch photo.
    painted_wrap = _samples(((.253, .033), (.312, .060), (.400, .092),
                             (.470, .110), (.550, .109), (.625, .092),
                             (.655, .082), (.713, .090), (.763, .099),
                             (.830, .103), (.881, .102), (.921, .068),
                             (.937, .046)))

    def shell_at(y, height, offset=0.0):
        _, crown, half, setback, *_ = _section_at(sections, height)
        span = min(1.0, abs(y) / half)
        # Shallow crease sweeps below each garnish into its stamped shoulder.
        crease = math.exp(-((span - .68) / .14) ** 2 - ((height - .605) / .063) ** 2)
        spine = .21 * span + .26 * span ** 2 + .53 * span ** 6
        tuck = .078 * _smoothstep((.511 - height) / .258) * _smoothstep((span - .70) / .30)
        _, recess = _section_at(painted_recess, height)
        # Keep the wrapped shoulder clear of the liner while reducing the nose.
        recess *= 1.0 - .27 * span ** 4
        _, wrap = _section_at(painted_wrap, height)
        rolled_shoulder = _smoothstep((span - .50) / .50)
        seam_sweep = .017 * _smoothstep((height - .290) / .160)
        seam_sweep *= 1 - _smoothstep((height - .850) / .075)
        shoulder_return = (wrap + seam_sweep) * rolled_shoulder
        ridge_center = .24 + .57 * _smoothstep((height - .615) / .28)
        ridge_distance = (span - ridge_center) / .115
        ridge_fade = _smoothstep((height - .568) / .105) * (1 - _smoothstep((height - .873) / .058))
        shoulder_pressing = ridge_fade * (.0105 * math.exp(-ridge_distance ** 2)
                                        - .0115 * math.exp(-((ridge_distance + 1.19) / .84) ** 2))
        _, inside, outside = _section_at(_GARNISH_SECTIONS, height)
        pocket_span = (abs(y) - inside) / max(outside - inside, .003)
        pocket_depth = _smoothstep(pocket_span / .30) * _smoothstep((1 - pocket_span) / .30)
        pocket_depth *= _smoothstep((height - .638) / .040) * _smoothstep((.820 - height) / .043)
        # The upper stamping breaks diagonally from the strong shoulder into
        # the central panel. The return to the garnish stays a broad radius.
        upper_press = _smoothstep((height - .716) / .062) * _smoothstep((.916 - height) / .061)
        diagonal = .35 + .41 * _smoothstep((height - .722) / .171)
        across_valley = (span - diagonal) / .115
        upper_valley = upper_press * (.0038 * math.exp(-((across_valley + 1.20) / 1.22) ** 2)
                                     - .008 * math.exp(-across_valley ** 2))
        x = (crown - recess - setback * spine - .017 * crease - tuck
             - shoulder_return + shoulder_pressing + upper_valley - .005 * pocket_depth + offset)
        crest_lift = .022 * _smoothstep((height - .869) / .066) * _smoothstep((x - .338) / .064)
        return (x, y, height + crest_lift)

    def surface(station, span, liner=False, offset=0.0):
        # Match the higher steel fender with a broader arch crown. The fixed
        # liner steps above the painted hem and both shoulders wrap down.
        arch_top = .639 if liner else .633
        shoulder_drop = _smoothstep((abs(span) - .64) / .35) ** 1.30
        arch = arch_top - (arch_top - .253) * shoulder_drop
        # The forward nose can sit closer to the crown than the shoulders,
        # where the fender swings past the fixed panel at either lock.
        arch -= (.018 if liner else .007) * (1 - _smoothstep((abs(span) - .18) / .44))
        level = station
        if station < .710:
            level = arch + (.710 - arch) * (station - .253) / (.710 - .253)
        z, crown, half, _, depth, inner_half = _section_at(sections, level)
        height = z - .006 * span * span * _smoothstep((z - .26) / .16)
        # The center rises into the cowl silhouette. The outer wings roll
        # down sooner and the rear return stays in front of the steering boot.
        side_drop = .012 * span * span * _smoothstep((z - .850) / .087)
        if liner:
            relief = .050 * _smoothstep((.678 - height) / .115) * (
                1 - _smoothstep((abs(span) - .47) / .40))
            upper_wrap = .038 * _smoothstep((height - .706) / .164) * abs(span) ** 6
            x = crown - depth + relief + .017 * span * span - upper_wrap
            y = inner_half * span
            z = height - side_drop
            liner_clearance = _smoothstep((x - .293) / .013) * (1 - _smoothstep((x - .320) / .014))
            liner_clearance *= _smoothstep((abs(y) - .066) / .014) * (1 - _smoothstep((abs(y) - .094) / .010))
            liner_clearance *= _smoothstep((z - .902) / .012) * (1 - _smoothstep((z - .925) / .009))
            return (x + .006 * liner_clearance, y, z)
        x, y, z = shell_at(half * span, height, offset)
        return (x, y, z - side_drop)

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
    samples = [index / 16 for index in range(17)]
    for side, label, column in ((-1, "LH", 0), (1, "RH", -1)):
        shoulder = [[surface(z, side * (joint(z) + .008 + (1.0 - joint(z) - .008) * t))
                     for t in samples] for z in rows]
        grid(v, f"Apron | {label} stamped steel shoulder", shoulder, "paint", reverse=side > 0)
        v.tube(f"Apron | {label} center-cover blind shut line",
               [mix(a[column], b[0], .49) for a, b in zip(inset, shoulder)], "trim", .0015)
        bottom = [surface(.253, side * t) for t in samples]
        bottom_inside = [surface(.253, side * t, liner=True) for t in samples]
        lip = [mix(a, b, .23) for a, b in zip(bottom, bottom_inside)]
        bead = [mix(a, b, .37) for a, b in zip(bottom, lip)]
        grid(v, f"Apron | {label} rolled painted arch hem", [bottom, bead, lip], "paint",
             reverse=side > 0)
        grid(v, f"Apron | {label} molded inner arch return", [lip, bottom_inside], "plastic",
             reverse=side > 0)
        outside_edge = [row[-1] for row in shoulder]
        inside_edge = [row[column] for row in inner]
        rolled_edge = []
        for outer, inside in zip(outside_edge, inside_edge):
            height = outer[2]
            paint_return = .12 + .48 * _smoothstep((height - .292) / .120)
            paint_return -= .48 * _smoothstep((height - .726) / .185)
            rolled_edge.append(mix(outer, inside, paint_return))
        grid(v, f"Apron | {label} painted rear edge flange", [outside_edge, rolled_edge], "paint",
             reverse=side < 0)
        grid(v, f"Apron | {label} dark shoulder return", [rolled_edge, inside_edge], "plastic",
             reverse=side < 0)
        v.tube(f"Apron | {label} liner seam", inside_edge, "trim", .0015)
        _front_garnish(v, side, shell_at)

    top_outer = [surface(rows[-1], span) for span in cross_spans]
    top_return = [top_outer]
    for depth in (.37, .66, .86, 1.0):
        row = []
        for outer, inside in zip(top_outer, inner[-1]):
            x, y, z = mix(outer, inside, depth)
            tuck = (1 - _smoothstep((x - .344) / .018)) * (1 - _smoothstep((abs(y) - .024) / .041))
            row.append((x, y, z - .009 * tuck))
        top_return.append(row)
    grid(v, "Apron | fixed molded upper return", top_return, "paint", reverse=True)

    knee = _inner_leg_shield(v, inner)
    _inner_shield_hardware(v, knee)
    _steering_collar(v, "Apron | tapered fixed steering-head collar",
                     ((.831, .012, .064, .076), (.851, .016, .070, .077),
                      (.872, .015, .064, .065), (.892, .008, .057, .059)),
                     "trim", bore_radius=.044)
    neck_width = (-.058, -.043, -.031, .031, .043, .058)
    inner_top = [(y, x, z) for x, y, z in inner[-1]]
    neck_front = [(x, y, z) for offset in neck_width
                  for y, x, z in [_section_at(inner_top, offset)]]
    neck_cap = [[_knee_fitting(knee, y, .872) for y in neck_width],
                [(.270, y, .881) for y in neck_width],
                [(.307, y, .884) for y in neck_width], neck_front]
    for start in (0, 3):
        grid(v, "Apron | stationary steering-head shoulder cover",
             [row[start:start + 3] for row in neck_cap], "plastic")
    for side, column in ((-1, 0), (1, -1)):
        edge = [(row[column][2], row[column][0], row[column][1]) for row in inner]
        rim = [(x, y, z) for height in (.872, .885, .904, .925)
               for z, x, y in [_section_at(edge, height)]]
        cap = [row[column] for row in neck_cap]
        if side > 0:
            # The front brake cable sweeps through this side of the pocket.
            # Bring both edges into view while leaving a passage for the cable.
            inset = list(cap)
            x, y, z = inset[-2]
            inset[-2] = (x - .003, y, z - .003)
            x, y, z = inset[-1]
            inset[-1] = (x - .012, y, z - .036)
            closure = [mix(a, b, .37) for a, b in zip(inset, rim)]
            closure = [(x - .004, y, z - .011) for x, y, z in closure]
            x, y, z = closure[-1]
            closure[-1] = (x - .006, y, z - .008)
            rim_lip = [mix(b, a, .23) for a, b in zip(cap, rim)]
            rim_lip = [(x, y, z - .008) for x, y, z in rim_lip]
            grid(v, "Apron | fixed steering pocket return inset", [inset, closure], "plastic")
            grid(v, "Apron | fixed steering pocket return rim lip", [rim_lip, rim], "plastic")
            continue
        shoulder = [mix(a, b, .48) for a, b in zip(cap, rim)]
        shoulder = [(x, y, z - .005) for x, y, z in shoulder]
        grid(v, "Apron | fixed steering pocket return", [cap, shoulder, rim],
             "plastic", reverse=side < 0)

    # The fixed apron curls inwards behind its top edge. This insert reads
    # as a dark lip behind the moving cover when viewed from either side.
    upper_inset = _samples(((.878, .300, .039, .006, .007),
                            (.880, .313, .072, .006, .008),
                            (.891, .326, .089, .007, .010),
                            (.923, .342, .108, .009, .011)), 2)
    grid(v, "Apron | recessed upper steering opening lip",
         [[(x + lead * span * span, width * span, height - drop * span * span)
           for span in (-1, -.75, -.5, -.25, 0, .25, .5, .75, 1)]
          for height, x, width, lead, drop in upper_inset], "black_satin")
    # A short central web behind the apron crest masks the neck through the
    # joint. Its crown sits below the swept underside of the moving cover.
    pocket_web = ((.292, .884, .916, .008), (.311, .891, .924, .010),
                  (.331, .904, .939, .010), (.343, .912, .952, .013),
                  (.354, .920, .960, .014), (.366, .925, .960, .012),
                  (.379, .930, .956, .010), (.390, .933, .947, .009))
    _closed_loft(v, "Apron | central wall inside the steering recess",
                 [[(x, -width, floor), (x, width, floor),
                   (x, width, crown), (x, -width, crown)]
                  for x, floor, crown, width in pocket_web], "black_satin")

    plate_height = .884
    plate_x, _, _ = shell_at(0, plate_height, .012)
    for y in (-.074, .074):
        v.tube("Apron | front registration plate support",
               [shell_at(y, plate_height, -.001), (plate_x, y, plate_height)], "trim", .005)
    v.box("Apron | front registration plate holder", (plate_x, 0, plate_height),
          (.010, .222, .039), "trim", .004, tilt=-.39)
    v.box("Apron | private Maharashtra front plate", (plate_x + .006, 0, plate_height + .002),
          (.005, .218, .035), "plate", .003, tilt=-.39)
    for side in (-1, 1):
        v.ring("Apron | front plate retainer screw", (plate_x + .008, side * .091, plate_height + .003),
               [(-.001, .0043), (.001, .0038)], "steel", axis="front", segments=12)
    _front_mark(v, "MH 02 EG 6482", (plate_x + .010, 0, plate_height + .002), .022, "trim", -.39)
    _front_mark(v, "HONDA", shell_at(0, .915, .007), .015, "ink", -.72)


def build_front_mudguard(v, center):
    """Assemble the two fenders, stamped stay and fixings on the moving fork."""
    wheel_x, _, wheel_z = center
    # Wheelbase-scaled launch profile. The short beak meets the long, almost
    # level side hem. The tall rear crown is partially hidden by the apron.
    # Stations are X from the hub, crown and hem above the hub, and half-width.
    stations = (
        (-.143, .276, .194, .062), (-.121, .332, .203, .081),
        (-.092, .360, .207, .095), (-.072, .366, .207, .099),
        (-.042, .355, .205, .100), (-.008, .340, .199, .099),
        (.030, .321, .194, .095), (.065, .299, .191, .091),
        (.101, .270, .192, .084), (.133, .242, .193, .076),
        (.157, .222, .195, .068), (.175, .205, .197, .058),
        (.188, .199, .197, .050),
    )
    spans = (-1, -.98, -.93, -.86, -.78, -.72, -.68, -.64, -.60, -.56,
             -.52, -.48, -.43, -.35, -.21, 0,
             .21, .35, .43, .48, .52, .56, .60, .64, .68, .72, .78, .86, .93, .98, 1)
    fitted_crown = _samples(((-.092, .360), (-.072, .370), (-.042, .372),
                             (-.008, .361), (.030, .345), (.065, .331),
                             (.101, .311), (.133, .285), (.157, .258),
                             (.175, .236), (.188, .2135)), 5)

    def pressed_surface(station, span):
        x, crown, hem, half = station
        side = abs(span)
        shoulder = .27 * side ** 2 + .73 * _smoothstep((side - .36) / .64)
        # The narrow shoulder break sweeps towards the centreline as it runs
        # forward. Fade it before the rolled nose and rear fork pockets.
        crest_span = .69 - .22 * _smoothstep((x + .030) / .198)
        from_crease = (side - crest_span) / .064
        shoulder_ridge = .0044 * math.exp(-from_crease ** 2)
        shoulder_ridge -= .0021 * math.exp(-((from_crease - 1.05) / .89) ** 2)
        shoulder_ridge *= _smoothstep((x + .033) / .067) * (1 - _smoothstep((x - .133) / .044))
        swept_tip = .012 * side ** 2 * _smoothstep((x - .124) / .064)
        swept_tail = .015 * side ** 2 * (1 - _smoothstep((x + .143) / .042))
        y = half * span
        height = wheel_z + crown + (hem - crown) * shoulder + shoulder_ridge
        depth = wheel_x + x + swept_tail - swept_tip
        # At the rear edge, the pressing turns forward around each lower
        # fork casting. Leave the crown and the outside beak on their contours.
        fork_band = 1 - _smoothstep((abs(abs(y) - .069) - .024) / .013)
        sleeve = .016 + .015 * (1 - _smoothstep((height - .476) / .019))
        fork_front = wheel_x + .110 - height * math.tan(math.radians(27.5)) + sleeve
        retreat = fork_front - depth
        depth += fork_band * (retreat + math.sqrt(retreat * retreat + .003 ** 2)) * .5
        # The wheelbase-aligned side trace covers the exposed crown. Shape the
        # lower fold separately and keep its change forward of the hardware.
        tip_lift = .0145 * _smoothstep((x - .112) / .076)
        tip_lift *= 1 - .42 * _smoothstep((side - .40) / .60)
        hem_lift = .012 * _smoothstep((x - .004) / .060) * (1 - _smoothstep((x - .108) / .075))
        revised_crown = _section_at(fitted_crown, x)[1] if x > fitted_crown[0][0] else crown
        crown_lift = (revised_crown - crown) * (1 - shoulder) * _smoothstep((x + .070) / .025)
        # Preserve the concealed rear sweep and the seated screw flange.
        screw_relief = 1 - _smoothstep((abs(x + .046) - .010) / .016)
        screw_relief *= 1 - _smoothstep((abs(side - .805) - .080) / .055)
        flank_fold = .0036 * _smoothstep((side - .73) / .27) * (1 - screw_relief)
        flank_fold *= _smoothstep((x - .006) / .061) * (1 - _smoothstep((x - .143) / .045))
        hem_weight = _smoothstep((x - .003) / .035)
        hem_weight *= (1 - _smoothstep((x - .161) / .027)) * _smoothstep((side - .61) / .39)
        level_hem = .2115 - .003 * _smoothstep((x - .130) / .055)
        lip_adjustment = (level_hem - hem - tip_lift - hem_lift - flank_fold) * hem_weight
        height += (crown_lift * (1 - screw_relief) + lip_adjustment
                   + (tip_lift + hem_lift) * shoulder + flank_fold)
        return (depth, y, height)

    outer = [[pressed_surface(section, fraction) for fraction in spans]
             for section in _samples(stations, 5)]
    panel = grid(v, "Mudguard | pressed front fender", outer, "paint")
    shell = panel.modifiers.new("Pressed shell with inward thickness", "SOLIDIFY")
    shell.thickness = .0018
    rim = ([row[0] for row in outer] + outer[-1][1:]
           + [row[-1] for row in reversed(outer[:-1])] + list(reversed(outer[0][1:-1])))
    v.tube("Mudguard | folded edge lip", [(x, .990 * y, z - .0007) for x, y, z in rim],
           "paint", .00125, closed=True, smooth=False)

    # The black rear catch is the separate Honda Fender B. Its inside surface
    # follows the tyre with a real air gap rather than touching the rear tread.
    liner_stations = ((112, .309, .048), (123, .287, .051), (135, .266, .054),
                      (147, .257, .057), (156, .254, .049), (162, .252, .037))
    liner_rows = []
    for degrees, radius, half in _samples(liner_stations, 3):
        angle = math.radians(degrees)
        liner_rows.append([(wheel_x + math.cos(angle) * (radius - .008 * span * span),
                            half * span,
                            wheel_z + math.sin(angle) * (radius - .008 * span * span))
                           for span in (-1, -.83, -.58, -.29, 0, .29, .58, .83, 1)])
    liner = grid(v, "Mudguard | separate black rear splash fender", liner_rows, "plastic", reverse=True)
    liner.modifiers.new("Molded rear splash plate thickness", "SOLIDIFY").thickness = .0025

    # Pressed fork bridge and outward-facing M6 hardware from the F-11 stack.
    bridge = []
    for y in (-.074, -.064, -.051, -.032, 0, .032, .051, .064, .074):
        height = wheel_z + .289 - .062 * (abs(y) / .074) ** 3
        x = wheel_x - .119 + .028 * (abs(y) / .074) ** 2
        bridge.append([(x - .013, y, height - .002), (x + .012, y, height - .002),
                       (x + .014, y, height + .002), (x - .013, y, height + .002)])
    _closed_loft(v, "Mudguard | pressed steel fork stay", bridge, "steel", reverse=True)

    mount = _section_at(stations, -.046)
    for side in (-1, 1):
        screw_x, screw_y, screw_z = pressed_surface(mount, side * .805)
        lug_end = abs(screw_y) - .004
        lug = []
        for y, x, z, half in ((.066, wheel_x - .090, wheel_z + .227, .012),
                              ((.066 + lug_end) * .5, wheel_x - .072, wheel_z + .231, .026),
                              (lug_end, screw_x - .002, screw_z - .003, .010)):
            lug.append([(x - half, side * y, z - .002), (x + half, side * y, z - .002),
                        (x + half, side * y, z + .002), (x - half, side * y, z + .002)])
        _closed_loft(v, "Mudguard | concealed stay mounting lug", lug, "steel", reverse=side > 0)
        v.ring("Mudguard | front fender mounting collar", (screw_x, screw_y, screw_z),
               sorted((side * depth, radius) for depth, radius in ((-.008, .0034), (-.001, .0047))),
               "black_satin", segments=12)
        v.ring("Mudguard | front fender bolt washer", (screw_x, screw_y, screw_z),
               sorted((side * depth, .0053) for depth in (.001, .0025)), "steel", segments=16)
        v.ring("Mudguard | front fork fastener", (screw_x, screw_y, screw_z),
               sorted((side * depth, radius) for depth, radius in ((.002, .0039), (.005, .0039), (.0056, .0034))),
               "chrome", segments=6)
        v.ring("Mudguard | stay flange nut", (screw_x, screw_y, screw_z),
               sorted((side * depth, radius) for depth, radius in ((-.013, .0048), (-.012, .0049), (-.009, .0040))),
               "steel", segments=6)

    for x, height, finish in ((-.124, .287, "black_satin"), (-.117, .291, "steel")):
        # The third collar and its flange fastener sit above the centre of the
        # hidden fork bridge, inside the painted pressing.
        v.box("Mudguard | upper stay collar" if finish == "black_satin" else "Mudguard | upper stay flange fastener",
              (wheel_x + x, 0, wheel_z + height), (.010, .010, .005), finish, .0016)


def _floorboard(v):
    # Separate the thin body-colour step sides from the tread and black under-cover.
    stations = (
        (-.331, .107, .238, .215),
        (-.258, .139, .264, .223),
        (-.179, .167, .284, .225),
        (-.093, .183, .287, .229),
        (.010, .190, .286, .225),
        (.130, .190, .285, .225),
        (.235, .185, .286, .230),
        (.323, .177, .297, .244),
        (.416, .161, .307, .264),
    )

    def nose_recess(point):
        x, y, z = point
        pull = .116 * _smoothstep((x - .237) / .179)
        centre = 1 - _smoothstep((abs(y) - .112) / .046)
        return (x - pull * centre, y, z)

    loop, mat = [], []
    for x, half, upper, lower in _samples(stations, 3):
        ring = [(x, -half * .83, lower), (x, -half * .98, lower + .006),
                (x, -half, upper - .014), (x, -half * .965, upper - .004),
                (x, -half * .85, upper)]
        ring += [(x, half * t, upper) for t in (-.70, -.55, -.33, 0, .33, .55, .70)]
        ring += [(x, half * .85, upper), (x, half * .965, upper - .004),
                 (x, half, upper - .014), (x, half * .98, lower + .006), (x, half * .83, lower)]
        ring += [(x, half * t, lower) for t in (.70, .55, .33, 0, -.33, -.55, -.70)]
        loop.append([nose_recess(point) for point in ring])
        mat.append([nose_recess((x, half * t, upper + .003 - .007 * t ** 4))
                    for t in (-.94, -.83, -.70, -.55, -.33, 0, .33, .55, .70, .83, .94)])
    _closed_loft(v, "Floorboard | bound painted sill shell", loop, "paint",
                 reverse=True, cap_last=False)
    nose = loop[-1]
    bottom_indices = (0, 23, 22, 21, 20, 19, 18, 17, 16)
    grid(v, "Floorboard | recessed wheel-facing closeout",
         [nose[4:13], [nose[index] for index in bottom_indices]], "plastic")
    for edge in (nose[:5], nose[12:17]):
        v.panel("Floorboard | painted forward wing closeout", list(reversed(edge)), "paint")
    grid(v, "Floorboard | fitted molded rubber mat", mat, "floor")
    for side in (-1, 1):
        v.tube("Floorboard | moulded raised outer edge",
               [row[0 if side < 0 else -1] for row in mat], "trim", .00135)

    undertray = []
    for x, half, bottom, top in _samples(((-.297, .070, .216, .237), (-.224, .093, .207, .237),
                                         (-.138, .103, .201, .241), (.060, .106, .201, .237),
                                         (.183, .105, .207, .242), (.261, .097, .224, .255),
                                         (.301, .085, .244, .274)), 2):
        undertray.append([(x, -half * .80, bottom), (x, -half, bottom + .015),
                          (x, -half, top - .006), (x, -half * .85, top),
                          (x, half * .85, top), (x, half, top - .006),
                          (x, half, bottom + .015), (x, half * .80, bottom)])
    _closed_loft(v, "Floorboard | recessed black lower cover", undertray, "plastic", reverse=True)


def _tail_panels(v):
    # X, lower hem, upper deck, and maximum width.
    stations = (
        (-.902, .553, .646, .096),
        (-.866, .534, .685, .155),
        (-.807, .512, .721, .197),
        (-.720, .483, .742, .216),
        (-.643, .464, .743, .221),
        (-.607, .457, .735, .221),
        (-.470, .418, .696, .215),
        (-.332, .364, .658, .196),
        (-.216, .327, .635, .173),
        (-.111, .296, .615, .148),
        (-.096, .294, .612, .141),
        (-.058, .292, .610, .124),
        (-.032, .306, .616, .115),
    )
    # The swept shoulder has a short upper facet and broad lower draw.
    contour = ((0, .63), (.10, .79), (.24, .91), (.41, .971), (.57, 1),
               (.68, .986), (.73, .969), (.78, .940), (.90, .865), (1, .790))
    ends = _samples(stations, 4)

    def forward_rake(x, fraction):
        portion = max(0, (x + .416) / .384)
        lower_setback = .113 * portion - .072 * _smoothstep((x + .345) / .313)
        nose = _smoothstep((x + .255) / .223)
        upper_setback = .186 * nose * _smoothstep((fraction - .10) / .90)
        return x - lower_setback * (1 - fraction) ** .80 - upper_setback

    def hem_return(x):
        return .032 * _smoothstep((x + .462) / .103) * (1 - _smoothstep((x + .258) / .115))

    def side_profile(x, lower, upper, width, side):
        lower += hem_return(x)
        # Reserve close cross-section samples for the tapered stamp line
        # instead of densifying the entire panel.
        reach = _smoothstep((x + .86) / .11) * _smoothstep((-.19 - x) / .15)
        center = .25 + .29 * _smoothstep((-.18 - x) / .53)
        fractions = (0, .11, center - .094, center - .048, center - .015, center + .016,
                     center + .053, center + .105, .87, 1)
        valley = _smoothstep((x + .392) / .065) * _smoothstep((-.151 - x) / .074)
        profile = []
        for fraction in fractions:
            distance = fraction - center
            trough = 1 - _smoothstep(abs(distance) / .083)
            shoulder = 1 - _smoothstep(abs(distance - .088) / .078)
            recess = valley * math.exp(-((distance + .008) / .030) ** 2)
            radius = width * _section_at(contour, fraction)[1] + reach * (.0055 * shoulder - .0035 * trough)
            radius -= .010 * recess
            lift = .013 * math.sin(math.pi * fraction) * _smoothstep((-.42 - x) / .45)
            profile.append((forward_rake(x, fraction), side * radius,
                            lower + (upper - lower) * fraction + lift))
        return profile

    pan = []
    for side in (-1, 1):
        outside = [side_profile(*row, side) for row in ends]
        grid(v, "Tail | flowing pressed steel service panel", outside, "paint",
             reverse=side > 0)
        rim = [row[0] for row in outside]
        v.tube("Tail | rolled lower seam", rim, "trim", .0022)
        _ribbon(v, "Tail | lower molded side return", rim,
                [(x, y * .72, z - .017) for x, y, z in rim], "plastic", reverse=side > 0)
    def deck_edge(x, width, upper, y):
        t = y / (width * .790)
        side_join = _smoothstep((abs(t) - .67) / .33)
        deck_x = x + (forward_rake(x, 1) - x) * side_join
        return (deck_x, y, upper + .009 * (1 - t * t))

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
            finish = "plastic" if name == "saddle nose deck" else "paint"
            grid(v, "Tail | " + name, profile, finish, reverse=side < 0)

    for x, lower, _, width in ends:
        pan.append([(forward_rake(x, 0), width * .425 * t, lower + hem_return(x) - .017)
                    for t in (-1, 0, 1)])
    grid(v, "Tail | belly return", pan, "plastic", reverse=True)

    x, lower, upper, width = stations[0]
    rear_fascia = [[(x - (.006 + .032 * math.sin(math.pi * frac)) * (1 - t * t), width * amount * t,
                     lower + (upper - lower) * frac) for t in (-1, -.75, -.40, 0, .40, .75, 1)]
                   for frac, amount in contour]
    grid(v, "Tail | body-colored lower lamp carrier", rear_fascia, "paint")

    # The body-colour panels end at the black underseat front console.
    x, bottom, top, width = stations[-1]
    rows = []
    for frac, amount in contour:
        edge_x = forward_rake(x, frac)
        waist = _section_at(((0, -.041), (.22, -.101), (.50, -.152),
                             (.68, -.143), (.85, -.089), (1, -.025)), frac)[1]
        rows.append([(waist + (edge_x - waist) * abs(t) ** 2.6,
                      t * width * amount * (1 - .13 * math.sin(math.pi * frac)),
                      bottom + (top + .017 * (1 - t * t) - bottom) * frac)
                     for t in (-1, -.89, -.70, -.45, 0, .45, .70, .89, 1)])
    grid(v, "Underseat | black rider-facing closeout", rows, "plastic", reverse=True)
    foot = [(nose_x + .009 * (1 - (y / .10) ** 2), y, .286 + .003 * abs(y) / .10)
            for nose_x, y, _ in rows[0]]
    grid(v, "Underseat | molded toe skirt", [foot, rows[0]], "plastic", reverse=True)
    v.tube("Underseat | molded footwell joint",
           [(nose_x, y, z + .001) for nose_x, y, z in foot], "trim", .0022)
    def place_emblem(label, x, z, side, size, half_span, finish):
        def radius_at(px, pz):
            profile = side_profile(*_section_at(ends, px), side)
            height_to_width = [(height, abs(y)) for _, y, height in profile]
            return _section_at(height_to_width, pz)[1]

        center = radius_at(x, z)
        pitch = .013
        slope_x = (radius_at(x + pitch, z) - radius_at(x - pitch, z)) / (2 * pitch)
        slope_z = (radius_at(x, z + pitch) - radius_at(x, z - pitch)) / (2 * pitch)
        curvature = max(radius_at(x + along, z + rise) - center - slope_x * along - slope_z * rise
                        for along in (-half_span, -half_span * .5, 0, half_span * .5, half_span)
                        for rise in (-size * .27, 0, size * .27))
        return v.label(label, (x, side * (center + curvature + .0018), z),
                       (-slope_x, side, -slope_z), size, finish)

    for side in (-1, 1):
        badge = place_emblem("ACTIVA", -.565, .644, side, .038, .078, "chrome")
        badge.data.shear = .43
        badge.data.extrude = .00055
        generation = place_emblem("6G", -.565 + side * .094, .643, side, .014, .014, "gold_badge")
        generation.data.shear = .33
        generation.data.extrude = .0004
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
        flap.append([deck_edge(x, width, z + .0008, half_width * t)
                     for t in (-1, -.76, -.48, 0, .48, .76, 1)])
    return [*lips[-1], *reversed(lips[1])], flap


def _saddle(v, tub_outline):
    # The upper ride surface and hinge are the datums for the vinyl wrap.
    stations = (
        (-.704, .036, .749, .797),
        (-.682, .087, .746, .817),
        (-.635, .134, .743, .826),
        (-.548, .156, .722, .823),
        (-.430, .163, .692, .807),
        (-.316, .157, .653, .789),
        (-.212, .148, .631, .775),
        (-.131, .136, .615, .775),
        (-.072, .121, .605, .779),
        (-.025, .093, .624, .769),
        (-.012, .052, .663, .748),
    )
    upholstery, seat_piping = [], {-1: [], 1: []}
    for x, width, lower, upper in _samples(stations, 4):
        ring = []
        for step in range(36):
            theta = step * math.tau / 36
            sine, cosine = math.sin(theta), math.cos(theta)
            y = width * math.copysign(abs(cosine) ** .70, cosine)
            z = (lower + upper) / 2 + (upper - lower) / 2 * math.copysign(abs(sine) ** .72, sine)
            nose = _smoothstep((x + .128) / .116)
            lower_bulge = math.exp(-((z - .686) / .029) ** 2)
            crown_return = _smoothstep((z - .730) / .047)
            depth = x + nose * (.014 * lower_bulge - .010 * crown_return)
            ring.append((depth, y, z))
        upholstery.append(ring)
        for side in (-1, 1):
            seat_piping[side].append((x, side * width * .944, lower + (upper - lower) * .28))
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
    rail_path = curve([(-.464, -.176, .748), (-.525, -.180, .756),
                       (-.666, -.184, .775), (-.751, -.166, .796),
                       (-.822, -.105, .828), (-.838, 0, .831),
                       (-.822, .105, .828), (-.751, .166, .796),
                       (-.666, .184, .775), (-.525, .180, .756),
                       (-.464, .176, .748)], 3, closed=False)
    for index, (x, y, z) in enumerate(rail_path):
        first, last = rail_path[max(0, index - 1)], rail_path[min(len(rail_path) - 1, index + 1)]
        along_x, along_y = last[0] - first[0], last[1] - first[1]
        magnitude = math.hypot(along_x, along_y)
        rear = _smoothstep(1 - abs(y) / .155)
        blade = _smoothstep((-.459 - x) / .26)
        width = .012 + .006 * blade + .006 * rear
        half_height = .010 + .008 * blade - .004 * rear
        section = []
        for step in range(16):
            angle = step * math.tau / 16
            across = math.copysign(abs(math.cos(angle)) ** .41, math.cos(angle))
            rise = math.copysign(abs(math.sin(angle)) ** .37, math.sin(angle))
            section.append((x - along_y * width * across / magnitude,
                            y + along_x * width * across / magnitude,
                            z + half_height * rise))
        rail_sections.append(section)
    _closed_loft(v, "Tail | cast aluminum pillion grab loop", rail_sections, "steel")
    for side in (-1, 1):
        v.box("Tail | covered grab-loop anchor shoe", (-.486, side * .175, .744),
              (.063, .025, .020), "steel", .010, tilt=.19)
    v.box("Tail | charcoal inset between cast grab-rail handles", (-.855, 0, .828),
          (.018, .141, .022), "plastic", .008, tilt=-.11)
    grab_mark = v.label("HONDA", (-.865, 0, .829), (-1, 0, 0), .019, "ink")
    grab_mark.data.extrude = .0004

    # One continuous curved backing locates both optical colors. Each row
    # gives lateral position, lower and upper heights, and their X positions.
    half = ((0, .598, .662, -.946, -.941, 0.0),
            (.052, .601, .664, -.944, -.932, 0.0),
            (.088, .603, .668, -.932, -.917, .08),
            (.110, .607, .671, -.919, -.902, .46),
            (.138, .615, .675, -.905, -.884, .63),
            (.164, .630, .679, -.881, -.859, .72),
            (.181, .645, .680, -.858, -.845, .70),
            (.192, .659, .676, -.836, -.833, .63),
            (.198, .668, .672, -.828, -.827, .57))
    positive = _samples(half, 2)
    rows = [(-row[0], *row[1:]) for row in reversed(positive[1:])] + positive

    def lens_at(row, fraction, depth=0):
        y, bottom, top, lower_x, upper_x, _ = row
        return (lower_x + fraction * (upper_x - lower_x) - .004 * math.sin(math.pi * fraction) + depth,
                y, bottom + fraction * (top - bottom))

    grid(v, "Tail lamp | optically recessed shared black housing",
         [[lens_at(row, frac, .005) for frac in (0, .50, 1)] for row in rows],
         "black_satin")
    border = [*(lens_at(row, 0, .002) for row in rows),
              *(lens_at(row, 1, .002) for row in reversed(rows))]
    v.tube("Tail lamp | compressed perimeter join", border, "trim", .0013, closed=True, smooth=False)
    grid(v, "Tail lamp | broad ruby lens with red outer upper flares",
         [[lens_at(row, row[-1] + (1 - row[-1]) * amount,
                   -.0011 - .00045 * (index % 2) * math.sin(math.pi * amount))
           for amount in (.006, .18, .41, .65, .85, .96)] for index, row in enumerate(rows)],
         "red")
    for side in (-1, 1):
        clear_rows = [(side * row[0], *row[1:]) for row in positive if row[-1] > .02]
        grid(v, "Tail lamp | integrated diagonal indicator wedge",
             [[lens_at(row, .015 + (row[-1] - .015) * amount,
                       -.00115 - .00065 * (index % 2) * math.sin(math.pi * amount))
               for amount in (0, .23, .48, .74, .998)] for index, row in enumerate(clear_rows)],
             "clear", reverse=side < 0)
        for slit in (.20, .43, .66, .87):
            v.tube("Tail lamp | clear indicator cut prism",
                   [lens_at(row, row[-1] * slit, -.00202) for row in clear_rows[1:-1]],
                   "chrome", .00038, smooth=False)
        for rib in (.23, .42, .60):
            tinted = clear_rows[3:8]
            v.tube("Tail lamp | tinted internal prism under the clear lens",
                   [lens_at(row, row[-1] * rib, -.0021) for row in tinted],
                   "orange", .00055, smooth=False)

    mudflap = [[(x + .014 * t * t, width * t, z)
                for t in (-1, -.78, -.43, 0, .43, .78, 1)]
               for x, width, z in ((-.821, .095, .546), (-.859, .089, .523),
                                   (-.890, .083, .498), (-.914, .083, .471),
                                   (-.947, .081, .399), (-.9696, .068, .345))]
    grid(v, "Rear mudguard | dropped plate carrier and molded lower flap", mudflap,
         "plastic", reverse=True)
    v.box("Rear rectangular red reflector", (-.907, 0, .488), (.019, .073, .028), "red", .005)
    v.box("Rear private registration holder", (-.936, 0, .407),
          (.014, .181, .090), "trim", .005, tilt=.31)
    v.box("Rear private Maharashtra plate", (-.947, 0, .404),
          (.010, .174, .083), "plate", .004, tilt=.31)
    _front_mark(v, "MH 02\nEG 6482", (-.953, 0, .404), .025, "trim", .31, rear=True)


HEADLAMP_WIDTH_SCALE = .92
HANDLEBAR_GRIP_ROOT = (.183, .219, 1.063)
HANDLEBAR_GRIP_TIP = (.122, .338, 1.060)
COWL_SHOULDER_WIDTH_ADD = .017


def _headlamp_profiles():
    # Front edge of the replaceable LED module. The optical face swells in
    # the middle, then turns back into the lower edge of the painted case.
    half = [(.437, 0, 1.091), (.436, .040, 1.096), (.433, .066, 1.103),
            (.427, .084, 1.107), (.423, .097, 1.104), (.428, .102, 1.090),
            (.442, .101, 1.047), (.437, .075, .983), (.431, .053, .975),
            (.428, 0, .969)]
    half = [(x, y * HEADLAMP_WIDTH_SCALE, z) for x, y, z in half]
    center = curve([*((x, -y, z) for x, y, z in reversed(half[1:-1])), *half], 2)
    signal = [(.422, .079, .985), (.435, .092, 1.016),
              (.429, .101, 1.059), (.399, .144, 1.061),
              (.364, .174, 1.071), (.347, .188, 1.074),
              (.354, .184, 1.042), (.373, .172, 1.018),
              (.398, .140, 1.002), (.414, .109, .989)]
    return center, signal


def _indicator_outline(profile, side):
    return curve([(x, side * y, z) for x, y, z in profile], 1)


def _stitch_cover_edge(faces, start, end, inserted):
    """Subdivide a front or sill face along the shared side edge."""
    for i, face in enumerate(faces):
        for j, first in enumerate(face):
            second = face[(j + 1) % len(face)]
            if {first, second} != {start, end}:
                continue
            oriented = face[j:] + face[:j]
            edge = [first, *(inserted if first == start else reversed(inserted)), second]
            split = [(a, b, oriented[2]) for a, b in zip(edge, edge[1:])]
            if len(oriented) == 4:
                split.append((first, oriented[2], oriented[3]))
            faces[i:i + 1] = split
            return
    raise ValueError("Activa painted side return has no adjoining cover face")


def _painted_lamp_surround(v, roof, lip, chin, lower, rear, center, signal, finish):
    """Build the F-9 painted cover as one skin around the service openings."""
    brow = roof[0]
    wings = [_indicator_outline(signal, side) for side in (-1, 1)]
    outer = [*brow, *reversed(lip)]
    points = []
    loops = []
    for contour in (outer, center, *wings):
        first = len(points)
        depth = 0 if contour is outer else .0007
        points.extend((x - depth, y, z) for x, y, z in contour)
        loops.append(list(range(first, len(points))))

    # Triangulate the shell as seen from the front. Use the same three
    # aperture perimeters as the lenses, including their corner radii.
    projected = [Vector((y, z)) for _, y, z in points]
    for loop in loops:
        following = [*loop[1:], loop[0]]
        if sum(projected[a].cross(projected[b]) for a, b in zip(loop, following)) < 0:
            loop.reverse()
    # A controlled crease between the glazing rim and sill keeps the painted
    # return from spanning the narrow lower optical flank as a flat wedge.
    for x, y, z in lip:
        across = abs(y)
        if not .035 < across < .181:
            continue
        crossings = []
        for aperture in (center, *wings):
            for left, right in zip(aperture, aperture[1:] + aperture[:1]):
                if min(left[1], right[1]) <= y < max(left[1], right[1]):
                    crossings.append(mix(left, right, (y - left[1]) / (right[1] - left[1])))
        if not crossings:
            continue
        rim_x, _, rim_z = min(crossings, key=lambda point: point[2])
        gap = rim_z - z
        if gap <= .004:
            continue
        crease_z = z + .43 * gap
        crease_x = x + .43 * (rim_x - x) - .0105 * _smoothstep(gap / .012)
        points.append((crease_x, y, crease_z))
        projected.append(Vector((y, crease_z)))

    coords, _, faces, vertex_ids, _, face_ids = delaunay_2d_cdt(projected, [], loops, 0, .000001)
    if any(len(ids) != 1 for ids in vertex_ids) or len(coords) != len(points):
        raise ValueError("Activa painted headlamp apertures overlap")
    shell = [tuple(vertex_ids[index][0] for index in face)
             for face, ids in zip(faces, face_ids, strict=True) if ids == [0]]
    if len({i for face in shell for i in face}) != len(points):
        raise ValueError("Activa painted headlamp surround lost an aperture edge")
    # Join the roof and lower return to the aperture panel at shared vertices.
    # Separate edge normals previously left a bright line around the painted brow.
    columns = len(brow)
    edge = list(range(columns))
    roof_edges = [edge]
    for row in roof[1:]:
        next_edge = list(range(len(points), len(points) + columns))
        points.extend(row)
        for index in range(columns - 1):
            shell.append((edge[index], edge[index + 1], next_edge[index + 1], next_edge[index]))
        edge = next_edge
        roof_edges.append(edge)

    edge = list(reversed(range(columns, 2 * columns)))
    sill_start = len(points)
    points.extend(chin)
    for index in range(columns - 1):
        shell.append((edge[index + 1], edge[index], sill_start + index, sill_start + index + 1))

    # Bridge the roof, nose and sill with one painted side surface. Pull the
    # free rear edge forward around the handle, leaving the two molded lobes.
    for side, column in ((-1, 0), (1, -1)):
        upper = [row[column] for row in roof_edges]
        nose_bottom = edge[column]
        chin_corner = sill_start + column % columns
        steps = len(roof) - 4
        sill_insert = list(range(len(points), len(points) + steps - 1))
        points.extend(mix(lip[column], chin[column], i / steps) for i in range(1, steps))
        last_x, last_y, last_z = rear[column]
        last = len(points)
        points.extend((mix(chin[column], lower[column], .50), lower[column],
                       (last_x - .013, last_y + side * .021, last_z + .006)))
        bottom_ids = [nose_bottom, *sill_insert, chin_corner, last, last + 1, last + 2]
        bottom = [points[i] for i in bottom_ids]
        _stitch_cover_edge(shell, nose_bottom, chin_corner, sill_insert)
        nose_insert = []
        for height in (.12, .25, .40, .55, .70, .84, .94, 1):
            if height == 1:
                current = bottom_ids
            else:
                first = len(points)
                front_x = mix(roof[0][column], bottom[0], height)[0]
                back_x = mix(roof[-1][column], bottom[-1], height)[0]
                span = front_x - back_x
                recess = math.sin(math.pi * height) ** 2
                for roof_row, lower_edge in zip(roof, bottom, strict=True):
                    x, y, z = mix(roof_row[column], lower_edge, height)
                    amount = (front_x - x) / span
                    front_roll = (1 - amount) ** 2
                    x += recess * (.73 * (front_x - x) + .007 * front_roll)
                    y += side * recess * (.004 * front_roll - .009 * amount)
                    points.append((x, y, z))
                nose_insert.append(first)
                current = list(range(first, first + len(upper)))
            for i in range(len(upper) - 1):
                face = (upper[i], current[i], current[i + 1], upper[i + 1])
                shell.append(tuple(reversed(face)) if side < 0 else face)
            upper = current
        _stitch_cover_edge(shell, roof_edges[0][column], nose_bottom, nose_insert)
    cover = v.mesh("Handlebar | molded front cover and lamp apertures 53205-K0P-D00ZC",
                   points, shell, finish, smooth=True)
    aperture_vertices = {index for loop in loops[1:] for index in loop}
    return cover, roof_edges, aperture_vertices


def _cowl_shell(v, center, signal):
    # Rise over the tall lens shoulders and lower the brow toward the centre.
    # The steep transition outside the main optic meets the lower indicators.
    stations = (
        (0, .442, 1.090, .341, 1.142, .434, .965),
        (.027, .442, 1.094, .340, 1.141, .433, .967),
        (.060, .437, 1.102, .337, 1.134, .429, .974),
        (.084, .429, 1.108, .334, 1.122, .425, .983),
        (.100, .421, 1.100, .331, 1.114, .417, .990),
        (.107, .416, 1.087, .328, 1.110, .412, .990),
        (.114, .412, 1.065, .326, 1.105, .408, .990),
        (.134, .400, 1.055, .321, 1.089, .394, .994),
        (.154, .382, 1.055, .317, 1.083, .367, .998),
        (.176, .362, 1.059, .313, 1.078, .345, 1.000),
        (.189, .345, 1.060, .312, 1.075, .334, 1.004),
        (.195, .334, 1.051, .312, 1.063, .327, 1.007),
    )
    positive = _samples(stations, 2)
    sections = [(-y, *values) for y, *values in reversed(positive[1:])] + positive
    # Keep a full paint margin immediately around the molded window faces.
    brow = [(fx, y, fz + .008 + .018 * _smoothstep((abs(y) - .085) / .075)
             - .0055 * _smoothstep((abs(y) - .177) / .018))
            for y, fx, fz, *_ in sections]
    # In side profile the crown starts behind the highest part of the glass.
    # Carry the sweep across the broad center and hold the mirror shoulders.
    crown_width = _samples(((0, 0), (.041, .002), (.072, .010),
                            (.100, .017), (.118, .019), (.131, .015), (.143, .004),
                            (.151, 0), (.170, 0), (.184, .004), (.195, .002)), 2)
    crest = [(cx - .014 * (1 - (abs(y) / .195) ** 1.6)
              - .038 * (1 - _smoothstep((abs(y) - .042) / .110))
              - .021 * _smoothstep((.145 - abs(y)) / .081),
              y * .96, cz + .0385 * (1 - (abs(y) / .195) ** 1.80)
              + _section_at(crown_width, abs(y))[1])
             for y, _, _, cx, cz, *_ in sections]
    lip = [(kx - .009 * (1 - abs(y) / .195)
            - .030 * (1 - _smoothstep((abs(y) - .058) / .123))
            - .0035 * _smoothstep((abs(y) - .066) / .050) * _smoothstep((.184 - abs(y)) / .039)
            - .012 * _smoothstep((abs(y) - .100) / .045) * (1 - _smoothstep((abs(y) - .170) / .025)),
            y, kz - .006 + .009 * _smoothstep((abs(y) - .128) / .055))
           for y, *_, kx, kz in sections]
    paint = "cowl_paint" if "cowl_paint" in v.finish else "paint"
    roof = []
    for t in (.12, .29, .48, .67, .84):
        # Delay the rise at the brow and spread the swept leading face over
        # more of the roof. The seated lens rim and crest remain the endpoints.
        blend = t * (.43 + t * (1.98 - 1.41 * t))
        sweep = .023 * math.sin(math.pi * t) ** 2
        row = []
        for a, b in zip(brow, crest):
            x, y, _ = mix(a, b, t)
            central = 1 - _smoothstep((abs(y) - .090) / .092)
            row.append((x - sweep * central, y, a[2] + (b[2] - a[2]) * blend))
        roof.append(row)
    aft = []
    for y, *_ in sections:
        across = abs(y)
        span = across / .195
        shoulder = _smoothstep((across - .065) / .081)
        shoulder *= 1 - _smoothstep((across - .147) / .065)
        peak_weight = 1 - _smoothstep((across - .045) / .102)
        outer_lobe = _smoothstep((across - .146) / .049)
        aft.append((.246 + .027 * span ** 2 - .048 * shoulder - .011 * peak_weight - .029 * outer_lobe,
                    y * (.87 + .106 * outer_lobe),
                    1.103 - .034 * span ** 1.45 + .026 * shoulder + .016 * peak_weight))
    # Keep the proven underside envelope and wrap the rider-facing shroud
    # into it. The meter surround reclines at the top of the continuous slope.
    lower = [(.221 + .088 * (abs(y) / .195) ** 1.6, y * (.72 + .10 * abs(y) / .195),
              .991 + .017 * (abs(y) / .195)) for y, *_ in sections]
    chin = [(.312 - .006 * (abs(y) / .195), y * .97,
             .969 + .029 * (abs(y) / .195) ** 1.32
             + .004 * _smoothstep((abs(y) - .128) / .055)) for y, *_ in sections]
    aft_roof = []
    for t in (.22, .47, .72, .88):
        # Ease the crown into the rear case about the mirror socket row.
        blend = _smoothstep(t) - .85 * t * (1 - t) * (t - .47)
        aft_roof.append([(x, y, a[2] + (b[2] - a[2]) * blend)
                         for a, b in zip(crest, aft) for x, y, _ in [mix(a, b, t)]])
    underside = [[mix(a, b, .33) for a, b in zip(lower, chin)]]
    for travel, drop, lead in ((.64, .016, .009), (.91, .024, .032)):
        row = []
        for rear, edge in zip(lower, chin):
            x, y, z = mix(rear, edge, travel)
            coverage = 1.0 - _smoothstep((abs(y) - .052) / .058)
            row.append((x + lead * coverage, y, z - drop * coverage))
        underside.append(row)
    grid(v, "Handlebar | tucked black underside", [lower, *underside, chin], "plastic", reverse=True)
    # Continue the inner shield's rake up to the lower meter rim. Across
    # the scooter, the same molding wraps into the switchgear shoulders.
    shroud = ((.915, .051, .016, .003, .226),
              (.933, .059, .021, .004, .267),
              (.959, .067, .037, .005, .306),
              (.986, .080, .066, .005, .323),
              (1.019, .112, .114, -.004, .321),
              (1.047, .160, .169, -.036, .318))
    spans = (-1, -.96, -.84, -.70, -.50, -.28, -.12, 0, .12, .28, .50, .70, .84, .96, 1)

    def rear_row(station, samples):
        height, width, wrap, shoulder_drop, _ = station
        upper = _smoothstep((height - .973) / .074)
        retreat = .012 * _smoothstep((height - .910) / .027)
        retreat *= 1 - _smoothstep((height - .970) / .060)
        points = []
        for span in samples:
            lateral = abs(span)
            shoulder_z = height + shoulder_drop * lateral ** 2
            side_break = _smoothstep((lateral - .44) / .34) * (1 - _smoothstep((lateral - .81) / .19))
            # These paired valleys form the molded web below the instrument.
            valley = math.exp(-((lateral - .51) / .17) ** 2)
            valley *= _smoothstep((height - .943) / .069)
            x = (_rider_cover_x(shoulder_z) + wrap * lateral ** 2.4 - retreat
                 + (.012 * valley - .005 * side_break) * upper)
            center_drop = .018 * upper * (1 - _smoothstep(lateral / .72))
            points.append((x, span * width, shoulder_z - center_drop))
        return points

    shroud_ribs = []
    for station in _samples(shroud):
        height, width, _, shoulder_drop, front = station
        rear = rear_row(station, spans)
        edge_x, _, edge_z = rear[-1]
        sides = [(edge_x + (front - edge_x) * .53, width * .83, edge_z + .003),
                 (front - .004, width * .47, height + shoulder_drop * .35 + .007),
                 (front, 0, height + .004)]
        shroud_ribs.append([*rear, *sides, *((x, -y, z) for x, y, z in reversed(sides[:-1]))])
    _closed_loft(v, "Handlebar | continuous rear steering cover 53250-K0P-D00ZA",
                 shroud_ribs, "plastic", cap_last=False)

    # Wrap the moving aft cover around its sidewalls, keeping the separate
    # forward opening under the lamp and the mount at the bottom.
    skirt = ((.900, .054, -.009, .012, 0.0),
             (.916, .0556, -.0066, .012, 0.0),
             (.925, .059, -.007, .012, .016),
             (.936, .064, -.009, .011, .024),
             (.952, .065, -.002, .010, .025))
    skirt_ribs = []
    for height, width, setback, edge_rake, wrap in skirt:
        rear = [(_rider_cover_x(height) + setback + edge_rake * fraction ** 2,
                 width * fraction, height) for fraction in spans]
        front = [(x + .0018 + wrap * abs(y / width) ** 1.35, y,
                  z + .007 * _smoothstep((z - .916) / .024) * abs(y / width))
                 for x, y, z in reversed(rear)]
        skirt_ribs.append([*rear, *front])
    _closed_loft(v, "Handlebar | moving lower rear cover skirt", skirt_ribs, "plastic")

    meter_edge = rear_row(shroud[-1], [y / .195 for y, *_ in sections])
    _, meter_outline = _instrument_outline()
    meter_lip = [dial(u * 1.052, w * 1.052, .007) for u, w in meter_outline]
    fascia_edge = []
    fascia_widths = [u * 1.43 for u, _ in meter_outline]
    rear_fascia = rear_row(shroud[-1], [y / shroud[-1][1] for y in fascia_widths])
    for (u, w), lower_edge in zip(meter_outline, rear_fascia):
        span = min(1.0, abs(u) / .105)
        crown = _smoothstep((w + .006) / .046)
        upper_edge = (.280 + .013 * span * span, lower_edge[1], 1.120 - .027 * span * span)
        x, y, z = mix(lower_edge, upper_edge, crown)
        # The lower fascia turns into the same web. Put the overlap inside the
        # top row of the rear cover so the upper and lower surfaces read as one.
        fascia_edge.append((x + .0028 * (1 - crown), y, z - .0035 * (1 - crown)))
    count = len(meter_lip)
    formed_lip = []
    for (u, w), inset, outside in zip(meter_outline, meter_lip, fascia_edge):
        brow_weight = _smoothstep((w - .002) / .034)
        x, y, z = mix(inset, outside, .42 + .08 * brow_weight)
        lower_web = _smoothstep((-.008 - w) / .033)
        formed_lip.append((x - .0018 * brow_weight + .006 * lower_web,
                           y, z + .002 * brow_weight + .001 * lower_web))
    rows = [meter_lip, formed_lip, fascia_edge]
    faces = [(r * count + i, (r + 1) * count + i, (r + 1) * count + (i + 1) % count,
              r * count + (i + 1) % count) for r in range(len(rows) - 1) for i in range(count)]

    # The black fascia and its forward turn form one molding against the painted shell.
    hood_by_width = [(y, x, z) for x, y, z in aft]
    forward_columns = [i for i, (_, w) in enumerate(meter_outline) if w >= .003]
    vertices = [point for row in rows for point in row]
    hood_vertices = {}
    for column in forward_columns:
        _, width, _ = fascia_edge[column]
        y, x, z = _section_at(hood_by_width, width)
        hood_vertices[column] = len(vertices)
        vertices.append((x, y, z))
    for column, hood_index in hood_vertices.items():
        following = (column + 1) % count
        if following in hood_vertices:
            faces.append((2 * count + column, hood_index, hood_vertices[following], 2 * count + following))
    v.mesh("Handlebar | continuous meter fascia", vertices, faces, "plastic", smooth=True)
    cheek = (((.145, .097, 1.012), (.166, .116, 1.032), (.192, .132, 1.061), (.224, .145, 1.077)),
             ((.166, .142, 1.019), (.172, .151, 1.041), (.191, .159, 1.064), (.231, .168, 1.081)),
             ((.185, .176, 1.026), (.184, .180, 1.043), (.193, .185, 1.064), (.232, .181, 1.079)),
             ((.215, .184, 1.027), (.226, .191, 1.041), (.245, .194, 1.064), (.256, .183, 1.075)),
             ((.252, .176, 1.020), (.264, .187, 1.037), (.275, .189, 1.061), (.273, .176, 1.073)))
    for sign in (-1, 1):
        grid(v, "Handlebar | molded return toward switch housing",
             [[(x, sign * y, z) for x, y, z in row] for row in cheek],
             "plastic", reverse=sign > 0)
    for column in (0, -1):
        v.tube("Handlebar | rear cover returns into painted cheek",
               [meter_edge[column], aft[column]], "trim", .00105, smooth=False)
    _handle_cover_fasteners(v)
    _steering_collar(v, "Handlebar | concealed steering stem boot",
                     ((.910, .024, .019, .029), (.932, .044, .030, .041),
                      (.950, .053, .032, .044), (.974, .061, .023, .035)),
                     "plastic")
    # The moving underside laps over the stationary pocket web in side view.
    # Keep the lower rear section above the head tube and cable passage.
    neck_return = ((.222, .924, .954, .026), (.238, .918, .957, .036),
                   (.256, .918, .956, .040), (.273, .921, .954, .039),
                   (.290, .930, .955, .031), (.307, .937, .955, .024),
                   (.325, .945, .959, .017), (.340, .951, .959, .011))
    _closed_loft(v, "Handlebar | overlapping underside of the steering neck",
                 [[(x, -width, foot), (x, width, foot),
                   (x, width, crown), (x, -width, crown)]
                  for x, foot, crown, width in neck_return], "plastic")
    _steering_collar(v, "Handlebar | recessed moving neck seal",
                     ((.893, 0, .037, .037), (.899, 0, .038, .038),
                      (.902, .004, .039, .041), (.906, .017, .044, .053)),
                     "trim", bore_radius=.030)
    cover, roof_edges, aperture_vertices = _painted_lamp_surround(
        v, [brow, *roof, crest, *aft_roof, aft],
        lip, chin, lower, meter_edge, center, signal, paint)
    _panel(v, "Handlebar | recessed optics mounting tray",
           [*_shift_x(lip, -.014), *reversed(_shift_x(brow, -.014))], "trim", bulge=.001)
    mounting_tray = v.parts[-1]

    # Take the mirror socket from the same skin that supports its rubber boot.
    mirror_span = .145
    shoulder_stations = [[(y, x, z) for x, y, z in row] for row in (aft, aft_roof[1])]
    foot_rows = [(x, y, z) for row in shoulder_stations
                 for y, x, z in [_section_at(row, mirror_span)]]
    return (cover, mounting_tray), mix(*foot_rows, .48), roof_edges, len(roof) + 1, aperture_vertices


def _handle_cover_fasteners(v):
    """F-9 case joins and anti-rattle locators beneath the separate covers."""
    for side in (-1, 1):
        for x, y, z in ((.269, .112, 1.073), (.293, .143, 1.030), (.218, .060, .979)):
            y *= side
            v.ring("Handlebar | rear cover molded screw boss", (x, y, z),
                   [(-.001, .0049), (.011, .0047), (.013, .0039)], "plastic",
                   axis="front", segments=10)
            v.ring("Handlebar | rear cover tapping screw 93903-34480", (x, y, z),
                   [(-.002, .0032), (0, .0032), (.014, .0017)], "black_satin",
                   axis="front", segments=10)
        x, y, z = .317, side * .091, .995
        v.ring("Handlebar | front cover screw washer 93891-05016-07", (x, y, z),
               [(-.003, .004), (-.001, .004), (.013, .00235)], "steel",
               axis="front", segments=10)
        lip = [(.279, side * .150, 1.045), (.299, side * .148, 1.051),
               (.310, side * .144, 1.049)]
        v.tube("Handlebar | blunted cover locating tab", lip, "plastic", .002,
               closed=False, smooth=False)
    v.ring("Handlebar | lower rear cover anti-rattle bumper", (_rider_cover_x(.946) - .001, 0, .946),
           [(-.0006, .0025), (.0012, .0027)], "black_satin", axis="front", segments=10)


def _molded_headlamp_lens(v, edge):
    """Form a continuous compound lens surface pinned to its case flange."""
    count = len(edge)
    center_x, center_y, center_z = (sum(p[i] for p in edge) / count for i in range(3))
    half_width = max(abs(y - center_y) for _, y, _ in edge)
    half_height = max(abs(z - center_z) for _, _, z in edge)

    def crown_at(y, z):
        horizontal = (y - center_y) / half_width
        vertical = (z - center_z) / half_height
        return (center_x - .11 * (z - center_z)
                + .0072 * (1 - horizontal ** 2) + .0033 * (1 - vertical ** 2))

    fractions = (1.0, .88, .74, .56, .37, .19)
    vertices = [*edge]
    for radius in fractions[1:]:
        for rim_x, rim_y, rim_z in edge:
            y = center_y + radius * (rim_y - center_y)
            z = center_z + radius * (rim_z - center_z)
            flange = rim_x - crown_at(rim_y, rim_z)
            vertices.append((crown_at(y, z) + flange * radius ** 3, y, z))
    hub = len(vertices)
    vertices.append((crown_at(center_y, center_z), center_y, center_z))
    faces = []
    for row in range(len(fractions) - 1):
        outer, inner = row * count, (row + 1) * count
        for col in range(count):
            following = (col + 1) % count
            faces.append((outer + col, outer + following, inner + following, inner + col))
    for col in range(count):
        faces.append((hub - count + col, hub - count + (col + 1) % count, hub))
    winding = sum(a[1] * b[2] - b[1] * a[2] for a, b in zip(edge, edge[1:] + edge[:1]))
    if winding < 0:
        faces = [tuple(reversed(face)) for face in faces]
    v.mesh("Headlamp | single tall raked center lens", vertices, faces, "lamp", smooth=True)


def _lamp_optics(v, lens, signal):
    _panel(v, "Headlamp | inner reflector carrier plate", _shift_x(lens, -.011),
           "black_satin", outward=-1, bulge=.003, roundness=0)
    _molded_headlamp_lens(v, lens)
    glazing = v.parts[-1].data
    glass_profile = _lens_surface(glazing)
    v.tube("Headlamp | compressed perimeter lens gasket", _shift_x(lens, -.00022),
           "black_satin", .00106, closed=True, smooth=False)
    _headlamp_mounts(v, lens)
    signals = []
    for side in (-1, 1):
        wing = [(x, side * y, z) for x, y, z in signal]
        rim = _panel(v, "Handlebar | clear swept indicator lens", _indicator_outline(signal, side), "clear",
                     bulge=.005, roundness=0)
        lens_mesh = v.parts[-1].data
        signals.append((side, wing, lens_mesh, _lens_surface(lens_mesh)))
        v.tube("Handlebar | compressed indicator seal", _shift_x(rim, -.00030), "black_satin", .00062,
               closed=True, smooth=False)
    return glazing, glass_profile, signals


def _indicator_reflectors(v, signals):
    rearward = Vector((-1, 0, 0))
    for side, wing, lens_mesh, authored in signals:
        fitted = _lens_surface(lens_mesh)

        def indicator_point(span, height, relief):
            inner = mix(wing[1], wing[2], height)
            outer = mix(wing[7], wing[4], height)
            _, y, z = mix(inner, outer, span)
            location, _, _, _ = authored.ray_cast(Vector((.53, -y, z)), rearward, .21)
            if location is not None:
                _fit_handlebar_point(location)
                interior = lens_mesh.vertices[-1].co
                for inset in (0, .06, .13, .23, .40):
                    sample = location.lerp(interior, inset)
                    hit, _, _, _ = fitted.ray_cast(Vector((.53, sample.y, sample.z)), rearward, .21)
                    if hit is not None:
                        return (hit.x + relief, -hit.y, hit.z)
            raise ValueError(f"Activa indicator optic misses the glazing at ({y:.4f}, {z:.4f})")

        columns = tuple(.23 + .66 * index / 16 for index in range(17))
        rows = ((.17, 0), (.22, .38), (.29, .55), (.37, .87), (.46, 1),
                (.55, .94), (.63, .82), (.71, .65), (.79, .42), (.85, 0))
        grid(v, "Handlebar | recessed amber signal optics",
             [[indicator_point(span, height, .00105 + .00022 * spread) for span in columns]
              for height, spread in rows], "orange", reverse=side > 0)
        for height in (.21, .34, .47, .60, .73, .84):
            v.tube("Handlebar | continuous clear indicator flute",
                   [indicator_point(.09 + .80 * index / 10, height, .00155) for index in range(11)],
                   "clear", .00029, smooth=False)


def _headlamp_mounts(v, edge):
    """Model the replaceable SCV110 II ID lamp's F-1-2 mounting stack."""
    _closed_loft(v, "Headlamp | molded rear shell and welded lens flange", [
        [(x - depth, y * scale, 1.031 + (z - 1.031) * scale) for x, y, z in edge]
        for depth, scale in ((.006, 1.00), (.030, .86), (.0275, .83), (.008, .97))
    ], "black_satin", cyclic=True)
    for side in (-1, 1):
        y = side * .076
        v.box("Headlamp | upper locating ear under the front case",
              (.401, y, 1.101), (.023, .017, .009), "black_satin", .0014)
        clip = [(.410, y, 1.105), (.403, y, 1.109), (.392, y, 1.109), (.389, y, 1.103)]
        v.tube("Headlamp | upper spring retaining clip 53209-GAH-000", clip,
               "steel", .0025, smooth=False)
        v.box("Headlamp | molded signal connector socket", (.369, side * .089, 1.034),
              (.018, .020, .013), "black_satin", .0014)
        v.box("Headlamp | keyed detachable signal plug", (.357, side * .089, 1.034),
              (.014, .014, .010), "trim", .0012)
        v.tube("Headlamp | short signal lead toward rear cover", [
            (.354, side * .089, 1.034), (.334, side * .084, 1.030), (.320, side * .055, 1.022),
        ], "trim", .0019, smooth=False)
    v.box("Headlamp | center LED connector with molded latch", (.383, 0, 1.042),
          (.020, .028, .019), "black_satin", .002)
    v.box("Headlamp | detachable main LED plug", (.366, 0, 1.042),
          (.022, .020, .015), "trim", .0016)
    v.tube("Headlamp | main LED lead toward the handlebar loom", [
        (.357, 0, 1.043), (.337, -.005, 1.041), (.321, -.024, 1.030),
    ], "trim", .0029, smooth=False)

    # Leave underside tool access while seating the bolt behind the painted return.
    adjust_x, adjust_z = .352, .969
    v.box("Headlamp | molded lower aim-adjuster mounting foot", (adjust_x, 0, adjust_z + .009),
          (.023, .028, .011), "black_satin", .0014)
    v.box("Headlamp | captive adjuster nut 33128-K0P-D01", (adjust_x, 0, adjust_z + .011),
          (.009, .010, .004), "steel", .0007)
    v.tube("Headlamp | vertical aim adjust bolt 90103-KVH-900", [
        (adjust_x, 0, adjust_z), (adjust_x, 0, adjust_z + .014),
    ], "steel", .0023, smooth=False)
    v.box("Headlamp | adjuster bolt drive head", (adjust_x, 0, adjust_z),
          (.007, .007, .003), "chrome", .0007)
    washer = [[(adjust_x + radius * math.cos(turn * math.tau / 12),
                radius * math.sin(turn * math.tau / 12), adjust_z + offset)
               for turn in range(12)]
              for radius, offset in ((.0028, .001), (.0046, .001), (.0046, .003), (.0028, .003))]
    _closed_loft(v, "Headlamp | below-case lock washer 90307-GW3-980", washer, "steel", cyclic=True)


def _lens_surface(glazing):
    return BVHTree.FromPolygons([vertex.co for vertex in glazing.vertices],
                                [face.vertices for face in glazing.polygons])


def _headlamp_reflectors(v, glazing, authored_profile):
    """Fit the visible two-tier optic to the inside of the raked lens."""
    # Represent the optics as opaque fitted layers to keep the front cover
    # readable in both engines without a second translucent screen pass.
    surface = _lens_surface(glazing)
    rearward = Vector((-1, 0, 0))

    def lens_point(y, z, relief):
        original, _, _, _ = authored_profile.ray_cast(
            Vector((.52, -y * HEADLAMP_WIDTH_SCALE, z)), rearward, .20)
        if original is None:
            raise ValueError(f"Activa headlamp insert lies outside the lens at ({y:.4f}, {z:.4f})")
        _fit_handlebar_point(original)
        hit, _, _, _ = surface.ray_cast(Vector((.52, original.y, original.z)), rearward, .20)
        if hit is None:
            raise ValueError(f"Activa headlamp insert misses the raked glazing at ({y:.4f}, {z:.4f})")
        return (hit.x + relief, -hit.y, hit.z)

    def divider(y):
        return 1.048 + .031 * (abs(y) / .094) ** 1.65

    def upper_rim(y):
        return 1.083 + .020 * (abs(y) / .094) ** 1.20

    def lower_rim(y):
        return .975 + .011 * (abs(y) / .073) ** 2

    stations = [index * .00375 for index in range(-24, 25)]
    grid(v, "Headlamp | broad upper clear prism with fine vertical reeds", [
        [lens_point(y, divider(y) + (upper_rim(y) - divider(y)) * height,
                    .0010 + (index % 2) * .00020 * math.sin(math.pi * height) + .0002 * height)
         for index, y in enumerate(stations)]
        for height in (0, .16, .50, .84, 1)
    ], "lamp", reverse=True, smooth=False)
    grid(v, "Headlamp | shallow transition between optical fields", [
        [lens_point(y, divider(y) + lift, depth) for y in stations]
        for lift, depth in ((-.00235, .00178), (-.00085, .00190), (.00060, .00178))
    ], "black_satin", reverse=True)
    for side in (-1, 1):
        wedge = []
        for height, base_depth in ((0, .00105), (.32, .00125), (1, .00115)):
            points = []
            for index in range(13):
                span = index / 12
                y = side * (.021 + .067 * span)
                thickness = .003 + .012 * math.sin(math.pi * span * .82)
                z = divider(y) - .002 - (1 - height) * thickness
                points.append(lens_point(y, z, base_depth + .00018 * (index % 2)))
            wedge.append(points)
        grid(v, "Headlamp | stepped triangular intermediate reflector", wedge, "chrome",
             reverse=side > 0, smooth=False)
        rows = []
        for height in (0, .18, .48, .78, 1):
            row = []
            for facet in range(6):
                # Alternating slopes make pressed reflector facets rather than
                # raised parallel tubes. The outer facets sweep into the glass.
                for fraction, lip in ((0, 0), (.36, .00048), (.79, .00018)):
                    span = (facet + fraction) / 6
                    y = side * (.003 + (.068 + .018 * height) * span)
                    base = lower_rim(y) + .003
                    top = divider(y) - .002 - .003 * math.sin(math.pi * span * .82)
                    z = base + (top - base) * height
                    bowl = .00076 * math.sin(math.pi * span) + .00023 * (facet % 3)
                    row.append(lens_point(y, z, .0010 + (bowl + lip) * math.sin(math.pi * height)))
            y = side * (.071 + .018 * height)
            base = lower_rim(y) + .003
            top = divider(y) - .002 - .003 * math.sin(math.pi * .82)
            row.append(lens_point(y, base + (top - base) * height, .0010))
            rows.append(row)
        grid(v, "Headlamp | pressed lower LED reflector facets", rows, "chrome",
             reverse=side > 0, smooth=False)

    root_flutes = [index * .003 for index in range(-23, 24)]
    grid(v, "Headlamp | scalloped lower clear diffuser", [
        [lens_point(y, lower_rim(y) + lift, depth + .0006 * (column % 2))
         for column, y in enumerate(root_flutes)]
        for lift, depth in ((0, .0014), (.004, .0025), (.009, .0018))
    ], "clear", reverse=True, smooth=False)
    v.tube("Headlamp | central fold between the reflector bowls", [
        lens_point(0, z, .002) for z in (.985, 1.003, 1.027, 1.047)
    ], "chrome", .00044, smooth=False)


def _mirror(v, side, mount):
    base = Vector((mount.x, side * mount.y, mount.z))
    seat_shift = base - Vector((.316, side * .163, 1.091))
    upper_datum = Vector((.313, side * .171, 1.108))
    head_shift = Vector((-.035, 0, -.005))
    rake = math.radians(12)
    sine, cosine = math.sin(rake), math.cos(rake)

    def rake_upper(point):
        x, y, z = point
        fore, rise = x - upper_datum.x, z - upper_datum.z
        return Vector((upper_datum.x + cosine * fore - sine * rise,
                       y, upper_datum.z + sine * fore + cosine * rise)) + head_shift

    lower_bend = upper_datum + seat_shift
    mid_stalk = rake_upper((.303, side * .193, 1.143)) + (seat_shift - head_shift) * .54
    v.tube("Mirror | black stalk with a formed outer bend",
           [base, lower_bend, mid_stalk, rake_upper((.290, side * .258, 1.202))],
           "black_satin", .0051)
    # Honda's handle-cover sequence exposes the separate adapter and locknut
    # with the rubber sleeve raised. Nest them below the outer sleeve.
    axis = (lower_bend - base).normalized()
    radial = axis.orthogonal().normalized()
    transverse = axis.cross(radial)
    for name, radii, facets in (
            ("Mirror | screw-in stalk adapter", ((-.008, .0042), (-.003, .0058), (.003, .0058)), 10),
            ("Mirror | adapter locknut beneath the boot", ((.003, .0064), (.006, .0064)), 6)):
        sections = [[base + axial * axis + radius * (math.cos(turn * math.tau / facets) * radial
                     + math.sin(turn * math.tau / facets) * transverse)
                     for turn in range(facets)] for axial, radius in radii]
        _closed_loft(v, name, sections, "steel")
    boot = ((.316, .163, 1.091, .0078), (.315, .165, 1.098, .0075),
            (.313, .171, 1.108, .0058))
    _closed_loft(v, "Mirror | tapered rubber seating boot",
                 [[Vector((x + radius * math.cos(index * math.tau / 16),
                           side * span + radius * math.sin(index * math.tau / 16), height))
                   + seat_shift for index in range(16)] for x, span, height, radius in boot], "trim")
    silhouette = [
        (.288, side * .248, 1.202), (.284, side * .250, 1.235),
        (.279, side * .278, 1.261), (.276, side * .333, 1.266),
        (.275, side * .360, 1.247), (.272, side * .351, 1.218),
        (.275, side * .326, 1.198), (.282, side * .270, 1.188),
    ]
    outline = curve(silhouette, 2)
    middle = tuple(sum(point[axis] for point in outline) / len(outline) for axis in range(3))
    rings = [[rake_upper(point) for point in _shift_x([mix(middle, p, scale) for p in outline], depth)]
             for scale, depth in ((.94, -.009), (1, -.006), (.985, .002), (.82, .010), (.46, .014))]
    _closed_loft(v, "Mirror | angular ABS shell and formed retention lip", rings, "plastic",
                 reverse=side > 0)
    silver = [rake_upper(point) for point in _shift_x([mix(middle, p, .92) for p in outline], -.011)]
    frame = _panel(v, "Mirror | inset reflective glass", silver, "chrome", outward=-1, bulge=.0015,
                   roundness=0)
    v.tube("Mirror | black glass retaining seam", frame, "black_satin", .0016, closed=True)
    v.tube("Mirror | molded rear strengthening crease",
           [rake_upper(point) for point in ((.299, side * .264, 1.206), (.298, side * .302, 1.211),
                                             (.290, side * .345, 1.227))],
           "black_satin", .0016)


def _fit_handlebar_point(coord):
    """Rake the optical opening and adjoining painted cheeks together."""
    width = _smoothstep((abs(coord.y) - .068) / .127)
    below_crown = 1 - .75 * _smoothstep((coord.z - 1.113) / .052)
    forward = below_crown * _smoothstep((coord.x - .346) / .098)
    outer_width = _smoothstep((abs(coord.y) - .112) / .081)
    coord.y += math.copysign(.013 * width + COWL_SHOULDER_WIDTH_ADD * outer_width, coord.y)
    coord.x -= .052 * forward
    coord.z += .019 * forward * (1 - _smoothstep((coord.z - .984) / .078))
    lens_blend = below_crown * _smoothstep((coord.x - .329) / .064)
    lens_height = min(.045, max(-.028, coord.z - 1.019))
    taper = 1 - .45 * _smoothstep((abs(coord.y) - .040) / .060)
    wing = _smoothstep((abs(coord.y) - .084) / .105) * _smoothstep((coord.x - .285) / .086)
    wing *= _smoothstep((coord.z - 1.008) / .044) * (1 - _smoothstep((coord.z - 1.080) / .055))
    lift = .018 - .011 * _smoothstep((coord.z - 1.005) / .052)
    coord.x -= .50 * lens_height * lens_blend * taper + .034 * wing
    outer_crest = _smoothstep((abs(coord.y) - .148) / .052)
    outer_crest *= _smoothstep((coord.z - 1.047) / .026)
    coord.z += lift * lens_blend + (.021 - .010 * outer_crest) * wing

    # Carry the same convex side transition across the glass and the bezel.
    # The upper brow and tucked lower return taper back into the cowl.
    face = _smoothstep((coord.x - .347) / .037)
    bow = _smoothstep((coord.z - .984) / .048) * (1 - _smoothstep((coord.z - 1.062) / .043))
    center = 1 - _smoothstep((abs(coord.y) - .060) / .103)
    coord.x += .014 * face * bow * center


def _smooth_headlight_taper(cover, mounting_tray, roof_edges, crest_row, aperture_vertices):
    """Fair the painted longitudinal sections after the shared optics fit."""
    vertices = cover.data.vertices
    for column, crest_id in enumerate(roof_edges[crest_row]):
        crest = vertices[crest_id].co
        strength = 1.0 - _smoothstep((abs(crest.y) - .086) / .061)
        if not strength:
            continue
        brow = vertices[roof_edges[0][column]].co
        span = brow.x - crest.x
        if span <= .015 or crest.z - brow.z <= .020:
            continue
        crest.z -= .014 * strength
        rise = crest.z - brow.z
        # Set height from the actual fitted run. This gives a rounded crest
        # and a progressively steeper slope as the cover tapers to the lamp.
        for row in roof_edges[1:crest_row]:
            point = vertices[row[column]].co
            travel = max(0.0, min(1.0, (point.x - crest.x) / span))
            root = 2.0 * travel / (.56 + math.sqrt(.56 ** 2 + 4 * .44 * travel))
            drop = root * root
            point.z += strength * (crest.z - rise * drop - point.z)

        # Soften the bend just behind the crest. Feather the edit out before
        # the outboard mirror bosses and the joint around the meter surround.
        rear = vertices[roof_edges[crest_row + 3][column]].co
        rear_span = crest.x - rear.x
        if rear_span <= .012:
            continue
        for row in roof_edges[crest_row + 1:crest_row + 3]:
            point = vertices[row[column]].co
            travel = (crest.x - point.x) / rear_span
            target = crest.z + (rear.z - crest.z) * travel * travel
            point.z += strength * (target - point.z)

    # The side silhouette comes from several sections near the lamp corners.
    # Fair their upper painted faces to a common contour, including the
    # exterior brow. The actual optical aperture vertices stay pinned.
    middle = len(roof_edges[0]) // 2
    peak = vertices[roof_edges[crest_row][middle]].co.copy()
    center_brow_id = roof_edges[0][middle]
    center_brow = vertices[center_brow_id].co.copy()
    lower_z = center_brow.z - .004
    protected = aperture_vertices | {center_brow_id}
    for part, fixed, setback in ((cover, protected, 0.0), (mounting_tray, set(), .004)):
        for vertex in part.data.vertices:
            point = vertex.co
            if vertex.index in fixed or point.z <= lower_z or point.x <= peak.x:
                continue
            width = 1 - _smoothstep((abs(point.y) - .105) / .044)
            edge_blend = _smoothstep((point.z - lower_z) / .011)
            drop = max(0.0, (peak.z - point.z) / (peak.z - lower_z))
            forward = peak.x + (center_brow.x - peak.x) * (.56 * math.sqrt(drop) + .44 * drop)
            point.x -= width * edge_blend * max(0.0, point.x - forward + setback)
        part.data.update()


def _roll_headlamp_brow(point, recess=0.0):
    """Ease the short upper lamp seat into the painted roof taper."""
    band = _smoothstep((point.z - 1.092) / .021)
    band *= 1 - _smoothstep((point.z - 1.118) / .022)
    lateral = 1 - _smoothstep((abs(point.y) - .098) / .035)
    front = _smoothstep((point.x - .345) / .021)
    point.x -= band * lateral * (.0105 * front + recess)


def _mirror_painted_cowl(cover):
    """Use the same molded surface and triangle diagonals on both sides."""
    mesh = bmesh.new()
    mesh.from_mesh(cover.data)
    bmesh.ops.triangulate(mesh, faces=list(mesh.faces))
    bmesh.ops.symmetrize(mesh, input=[*mesh.verts, *mesh.edges, *mesh.faces],
                        direction="-Y", dist=.000001)
    mesh.to_mesh(cover.data)
    mesh.free()
    cover.data.update()


def _handlebar(v):
    v.group = "Steer"
    start = len(v.parts)
    center, signal = _headlamp_profiles()
    (cover, mounting_tray), mount, roof_edges, crest_row, aperture_vertices = _cowl_shell(v, center, signal)
    mirror_mount = Vector(mount)
    _fit_handlebar_point(mirror_mount)
    glazing, authored_profile, signals = _lamp_optics(v, center, signal)
    # Retain the frame and grips as datums while moving the painted cheeks,
    # lenses, and their seals together to preserve the optical assembly fit.
    for part in v.parts[start:]:
        if part.name.startswith(("Handlebar | concealed steering stem", "Handlebar | recessed moving neck")):
            continue
        points = part.data.vertices if part.type == "MESH" else part.data.splines[0].points
        for vertex in points:
            _fit_handlebar_point(vertex.co)
    _smooth_headlight_taper(cover, mounting_tray, roof_edges, crest_row, aperture_vertices)
    # Roll the painted lip, lens flange and seal together. The reflectors
    # are ray-fitted to the revised lens after the seat has been shaped.
    for part in v.parts[start:]:
        if part in (cover, mounting_tray) or part.name.startswith("Headlamp |"):
            points = part.data.vertices if part.type == "MESH" else part.data.splines[0].points
            # The carrier sits behind the more strongly raked upper glazing.
            recess = .0014 if part.name.startswith("Headlamp | inner reflector carrier plate") else 0.0
            for vertex in points:
                _roll_headlamp_brow(vertex.co, recess)
    _mirror_painted_cowl(cover)
    _headlamp_reflectors(v, glazing, authored_profile)
    _indicator_reflectors(v, signals)
    build_handle_controls(v, HANDLEBAR_GRIP_ROOT, HANDLEBAR_GRIP_TIP)
    for side in (-1, 1):
        _mirror(v, side, mirror_mount)
    _instrument_panel(v)


def _meter_plate(v, name, outline, crown_depth, lip_depth, thickness, finish):
    center = [(u * .64, w * .73) for u, w in outline]
    rings = (center, outline, outline, center)
    depths = (crown_depth, lip_depth, lip_depth - thickness, crown_depth - thickness)
    part = _closed_loft(v, name,
                        [[dial(u, w, depth) for u, w in edge]
                         for edge, depth in zip(rings, depths, strict=True)], finish, reverse=True)
    mesh = part.data
    uv = mesh.uv_layers.new(name="UVMap")
    count = len(outline)
    for face in mesh.polygons:
        for loop_index in face.loop_indices:
            index = mesh.loops[loop_index].vertex_index
            ring, column = divmod(index, count)
            if count < face.index <= 2 * count:
                # The lip is hidden in the perimeter gasket. Map the edge to
                # a narrow valid strip instead of projecting it edge-on.
                across = int(column != (face.index - 1) % count)
                uv.data[loop_index].uv = (.014 + .003 * across, .012 + .006 * (ring - 1))
            else:
                uv.data[loop_index].uv = dial_uv(*rings[ring][column])


def _meter_service_parts(v, perimeter):
    """Build the Nippon Seiki K0P lower case, insert, and removable fittings."""
    first = len(v.parts)
    white = "plate" if "plate" in v.finish else "plastic"
    shell_rows = ((.997, .008), (1.006, .002), (.967, -.018), (.872, -.033),
                  (.803, -.039), (.766, -.035), (.816, -.030), (.919, -.014), (.950, .008))
    _closed_loft(v, "Instruments | Nippon Seiki off-white lower case wall",
                 [[dial(u * scale, w * scale, depth) for u, w in perimeter]
                  for scale, depth in shell_rows], white, cyclic=True, reverse=True)
    _closed_loft(v, "Instruments | Nippon Seiki molded back floor",
                 [[dial(u * .806, w * .806, depth) for u, w in perimeter] for depth in (-.038, -.040)],
                 white, reverse=True)
    _closed_loft(v, "Instruments | removable speed and fuel movement carrier",
                 [[dial(u * .887, w * .864, depth) for u, w in perimeter] for depth in (.006, -.003)],
                 "black_satin", reverse=True)
    center = dial_origin(SPEED_ARC, -.043)
    v.ring("Instruments | round rear speedometer movement cover", center,
           [(-.0008, .014), (.002, .021), (.006, .021)], white, axis="front", segments=28)

    # The back case photo shows opposed molded ears and a separate lower
    # mount; the three fastener sizes come from the 6G F-2-1 parts fiche.
    external_mounts = ((-.107, .010), (.107, .010), (0, -.050))
    # The case mounts on the inside of the molded handlebar cover.
    recess = .015
    for u, w in external_mounts:
        ear = [[dial(u + dx, w + dz, depth) for dx, dz in ((-.009, -.007), (.009, -.007),
                                                          (.009, .007), (-.009, .007))]
               for depth in (-.004 - recess, -.008 - recess)]
        _closed_loft(v, "Instruments | lower case cowl mounting ear", ear, white, reverse=True)
        axis = dial(u, w, -.007 - recess)
        v.ring("Instruments | M5×16 cowl mounting screw", axis,
               [(-.0018, .004), (0, .004), (.016, .00235)], "steel", axis="front", segments=12)
    for u, w in ((-.064, .018), (.064, .018)):
        v.ring("Instruments | M4×10 movement screw-washer", dial(u, w, -.016),
               [(-.002, .0034), (0, .0034), (.010, .0018)], "steel", axis="front", segments=10)
    for u, w in ((-.043, .022), (.043, .022), (.019, -.026)):
        v.ring("Instruments | M3×22 lower case screw-washer", dial(u, w, -.042),
               [(-.022, .0015), (-.001, .0015), (0, .00275), (.0015, .00275)],
               "steel", axis="front", segments=10)

    for index, (u, w) in enumerate(((-.061, .011), (-.039, -.009), (-.053, -.022), (.045, .019), (.062, -.006))):
        socket = dial(u, w, -.040)
        v.ring("Instruments | removable rubber lamp socket", socket,
               [(-.001, .0061), (.001, .0061), (.0032, .0049)], "trim", axis="front", segments=12)
        v.ring("Instruments | backlight wedge" if index < 3 else "Instruments | indicator pilot wedge",
               dial(u, w, -.032), [(-.0015, .0026), (.004, .0026), (.0058, .0014)],
               "clear", axis="front", segments=10)
        relay = [dial(u, w, -.0435), dial(u * .85, w * .82, -.051), dial(u * .44, -.003, -.055),
                 dial(.029, -.013, -.053), dial(.043, -.022, -.045)]
        v.tube("Instruments | lower-case loom branch", curve(relay, 2, closed=False), "trim", .00115, smooth=False)
    connector = dial(.051, -.022, -.047)
    v.box("Instruments | offset removable meter connector", connector, (.011, .016, .010), "meter_connector", .0012)
    for u in (.048, .054):
        v.box("Instruments | harness connector terminal", dial(u, -.022, -.054),
              (.004, .0022, .0025), "steel", .0003)
    for sign in (-1, 1):
        for u in (.027, .058, .078):
            rib = [[dial(sign * (u + a + shift), w, depth + b)
                    for a, b in ((-.0014, -.002), (.0014, -.002), (.0014, .002), (-.0014, .002))]
                   for w, depth, shift in ((-.020, -.032, 0), (.004, -.043, 0), (.026, -.031, .009))]
            _closed_loft(v, "Instruments | molded white case stiffening rib", rib, white, reverse=sign < 0)
        for u, w in ((.081, .024), (.060, -.020)):
            v.box("Instruments | clear-cover locking tongue seat", dial(sign * u, w, -.005),
                  (.007, .008, .005), white, 0)

    drum = dial_origin(ODOMETER, .006)
    v.tube("Instruments | mechanical odometer spindle", [(drum[0], -.017, drum[2]),
                                                           (drum[0], .017, drum[2])], "steel", .0014, smooth=False)
    for index in range(6):
        center = (drum[0], (index - 2.5) * .0048, drum[2])
        v.ring("Instruments | odometer tenths drum" if index == 5 else "Instruments | odometer whole-kilometre drum",
               center, [(-.0020, .0043), (.0020, .0043)], white if index == 5 else "black_satin",
               segments=16)

    drive = dial_origin(SPEED_ARC, -.047)
    v.ring("Instruments | threaded speedometer cable union", drive,
           [(-.001, .0057), (.0025, .0057), (.009, .0044)], "steel", axis="front", segments=12)
    seal = dial_origin(SPEED_ARC, -.052)
    v.tube("Instruments | mechanical drive cable O-ring",
           [(seal[0], seal[1] + .005 * math.cos(i * math.tau / 16),
             seal[2] + .005 * math.sin(i * math.tau / 16)) for i in range(16)],
           "trim", .00075, closed=True, smooth=False)
    v.tube("Instruments | service-loop end of mechanical speedometer cable",
           curve([dial_origin(SPEED_ARC, -.057), (.335, -.008, 1.065), (.329, -.038, 1.027),
                  (.300, -.046, .998)], 2, closed=False), "trim", .0031, smooth=False)

    # Both solid plastics have a simple normal-aligned UV for exchange.
    for obj in v.parts[first:]:
        if obj.data.materials[0] not in {v.finish[white], v.finish["meter_connector"]}:
            continue
        mesh = obj.data
        uv = mesh.uv_layers.new(name="UVMap")
        bounds = [(min(vertex.co[i] for vertex in mesh.vertices), max(vertex.co[i] for vertex in mesh.vertices))
                  for i in range(3)]
        for face in mesh.polygons:
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            texture_axes = ((1, 2), (0, 2), (0, 1))[axis]
            for loop_index in face.loop_indices:
                vertex = mesh.vertices[mesh.loops[loop_index].vertex_index].co
                uv.data[loop_index].uv = tuple((vertex[i] - bounds[i][0]) / max(.001, bounds[i][1] - bounds[i][0])
                                              for i in texture_axes)


def _instrument_outline():
    upper_edge = [(-.101, .008), (-.096, .020), (-.076, .032), (-.052, .041),
                  (-.027, .046), (0, .048), (.027, .046), (.052, .041),
                  (.076, .032), (.096, .020), (.101, .008)]
    outline = upper_edge + [(.088, -.002), (.065, -.015), (.040, -.026),
                            (.032, -.036), (.025, -.043), (-.025, -.043),
                            (-.032, -.036), (-.040, -.026), (-.065, -.015), (-.088, -.002)]
    return upper_edge, curve(outline, 1)


def _instrument_panel(v):
    _, perimeter = _instrument_outline()

    # The exterior crest shares its contour with the fascia's meter opening.
    bezel = [[dial(u * scale, w * scale, depth) for u, w in perimeter]
             for scale, depth in ((1.057, -.004), (1.052, .007), (1.024, .0105),
                                  (.974, .0118), (.949, .0076), (.963, -.001))]
    _closed_loft(v, "Instruments | open-center molded meter bezel", bezel,
                 "black_satin", cyclic=True, reverse=True)
    v.tube("Instruments | black meter-cover gasket",
           [dial(u * .973, w * .973, .012) for u, w in perimeter], "trim", .00085,
           closed=True, smooth=False)

    face_outline = [(u * .968, w * .968) for u, w in perimeter]
    _meter_plate(v, "Instruments | original painted analog dial artwork", face_outline,
                 DIAL_PRINT_DEPTH, DIAL_PRINT_DEPTH, .0012, "cluster_dial")
    _meter_plate(v, "Instruments | removable molded clear meter lens", face_outline,
                 .0215, .0148, .00135, "meter_lens")
    _meter_service_parts(v, perimeter)

    for arc in (SPEED_ARC, FUEL_ARC):
        radius = .0052 if arc == SPEED_ARC else .0042
        center = dial_origin(arc, NEEDLE_DEPTH - .0005)
        v.ring("Instruments | press-fit needle hub", center,
               [(-.00065, .88 * radius), (0, radius), (.0015, radius)],
               "black_satin", axis="front", segments=18)

    badge = [(-.014, -.054), (.014, -.054), (.010, -.070), (-.009, -.070)]
    _panel(v, "Instruments | recessed badge below the fuel gauge",
           [dial(u, w, .008) for u, w in badge], "black_satin", outward=-1, bulge=.001)
    _front_mark(v, "HONDA", dial(0, -.060, .0105), .0058, "chrome", .44, rear=True)
    v.parts[-1].name = "Instruments | small Honda meter badge"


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
