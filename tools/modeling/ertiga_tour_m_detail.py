"""Close-view Ertiga Tour M bodywork and windshield equipment."""

import math
import random

import bpy
from mathutils import Vector


def surface_textures(v):
    palettes = (
        ("paint", "Pearl enamel", (.909, .920, .934), .019, 8.0, False),
        ("bumper", "Moulded bumper polypropylene", (.204, .215, .225), .039, 6.5, False),
        ("cloth", "Seat fabric weave", (.316, .288, .247), .070, 9.0, True),
        ("insert", "Seat cushion face weave", (.409, .369, .316), .075, 9.0, True),
    )
    rng = random.Random(64485)
    size = 128
    for role, label, colour, amplitude, tiles, weave in palettes:
        finish = v.finish[role]
        image = bpy.data.images.new(f"Ertiga {label}", width=size, height=size, alpha=False)
        pixels = []
        for row in range(size):
            for column in range(size):
                noise = rng.uniform(-.55, .55)
                if weave:
                    noise += (-1.0 if (row // 2 + column // 2) % 2 else 1.0) * .48
                pixels.extend([max(0, min(1, component + noise * amplitude)) for component in colour])
                pixels.append(1.0)
        image.pixels.foreach_set(pixels)
        image.pack()
        finish["mumbai_uv_scale"] = tiles
        node = finish.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        finish.node_tree.links.new(node.outputs["Color"],
                                   finish.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])


def rounded_outline(corners, radii):
    """Round local corners without replacing a pane's straight stamp edges."""
    points = []
    for i, center in enumerate(corners):
        here = Vector(center)
        previous = Vector(corners[i - 1])
        following = Vector(corners[(i + 1) % len(corners)])
        radius = min(radii[i], (previous - here).length * .25, (following - here).length * .25)
        start = here + (previous - here).normalized() * radius
        stop = here + (following - here).normalized() * radius
        for j in range(5):
            t = j / 4
            points.append(tuple(start * (1 - t) ** 2 + here * (2 * t * (1 - t)) + stop * t ** 2))
    return points


def projected_patch(v, label, outline, radii, surface, finish, *, reverse=False):
    border = rounded_outline([(0., y, z) for y, z in outline], radii)
    cy = sum(y for _, y, _ in border) / len(border)
    cz = sum(z for _, _, z in border) / len(border)
    points = [(surface(cy, cz), cy, cz)]
    for i in range(1, 6):
        t = i / 5
        ring = [(cy + (y - cy) * t, cz + (z - cz) * t) for _, y, z in border]
        points.extend((surface(y, z), y, z) for y, z in ring)
    n = len(border)
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for ring in range(4):
        a, b = 1 + ring * n, 1 + (ring + 1) * n
        faces.extend((a + i, b + i, b + (i + 1) % n, a + (i + 1) % n) for i in range(n))
    if reverse:
        faces = [tuple(reversed(face)) for face in faces]
    return v.mesh(label, points, faces, finish, smooth=True)


FRONT_DOOR_OUTER = (
    (1.024, .781, 1.059), (.863, .772, 1.245), (.701, .753, 1.443), (.534, .726, 1.542),
    (.481, .713, 1.590), (.423, .696, 1.619), (.374, .683, 1.634),
    (.300, .695, 1.654), (.237, .720, 1.651), (.163, .726, 1.650),
    (.069, .730, 1.650), (-.049, .732, 1.643), (-.119, .733, 1.638),
    (-.110, .742, 1.565), (-.100, .821, 1.229), (-.091, .847, 1.106),
    (.206, .852, 1.090), (.693, .838, 1.065), (1.024, .781, 1.059),
)
FRONT_DOOR_GLASS = (
    (.926, .784, 1.104), (.804, .773, 1.250), (.653, .755, 1.424), (.495, .731, 1.518),
    (.447, .720, 1.559), (.397, .706, 1.587), (.349, .697, 1.601),
    (.283, .705, 1.622), (.224, .723, 1.622), (.159, .731, 1.620),
    (.077, .732, 1.619), (-.068, .735, 1.620), (-.074, .738, 1.601),
    (-.080, .749, 1.570), (-.058, .816, 1.237), (-.060, .834, 1.128),
    (.226, .837, 1.118), (.753, .823, 1.094), (.926, .784, 1.104),
)
DOOR_CURVE_STEPS = 12


def front_door_curve(controls, side):
    """Sample the stamped gaps and inner opening at corresponding curve parameters."""
    outline = []
    for index in range(0, len(controls) - 1, 3):
        a, b, c, d = (Vector(p) for p in controls[index:index + 4])
        for step in range(DOOR_CURVE_STEPS):
            t = step / DOOR_CURVE_STEPS
            s = 1 - t
            x, y, z = a * s ** 3 + b * (3 * s * s * t) + c * (3 * s * t * t) + d * t ** 3
            outline.append((x, side * y, z))
    return outline


def upper_glass_roll(height, across, corner_width, corner_height):
    u = max(0., (abs(across) - (1 - corner_width)) / corner_width)
    v = max(0., (height - (1 - corner_height)) / corner_height)
    across = math.copysign(
        abs(across) - corner_width * u * (1 - math.sqrt(1 - .5 * v * v)), across)
    height -= corner_height * v * (1 - math.sqrt(1 - .5 * u * u))
    return height, across


def windscreen_point(height, across):
    # The wider fillet follows the upper turn visible in the front photo.
    # Limit the extra taper to the upper screen, clear of the lower wiping area.
    height, across = upper_glass_roll(height, across, .147, .157)

    taper = min(1., max(0., (height - .38) / .62))
    taper = taper*taper*(3 - 2*taper)
    width = .737 - .081 * height + .008 * math.sin(math.pi * height) - .061*taper
    square = across * across
    upper = max(0., (height - .65) / .35)
    upper = upper * upper * (3 - 2 * upper)
    base = .559 * height + (.008 * (1 - height) ** 5 - .034 * height ** 6 * (1 - upper)) * square ** 4
    x = 1.027 - (.565 / .535) * base - .038 * square - upper * (.015 + .009 * square)
    # Two photo views support a shallower centre rise while keeping the side
    # edge and the glass-to-pillar fillets at their fitted positions.
    z = 1.072 + base + .012 * square + upper * (.021 - .032 * square - .008 * (1 - square) ** 2)
    return x, width * across, z


def windscreen_outline(rows):
    return [*rows[0], *(row[-1] for row in rows[1:]), *reversed(rows[-1][:-1]),
            *(row[0] for row in reversed(rows[1:-1]))]


def front_windscreen(v, grid):
    """Form the bowed pane and its painted frame from the same rounded outline."""
    side_steps = 2 * DOOR_CURVE_STEPS
    lateral_steps = 56
    across = [2 * i / lateral_steps - 1 for i in range(lateral_steps + 1)]
    door = front_door_curve(FRONT_DOOR_OUTER, 1)
    low = door[0][2]
    high = door[side_steps][2]
    # Pair glass and door stations by height to keep the pressed shoulder untwisted.
    heights = [(p[2] - low) / (high - low) for p in door[:side_steps + 1]]
    outer_pane = [[windscreen_point(height, u) for u in across] for height in heights]
    clear_pane = [[windscreen_point(.027 + .947 * height, u * .973) for u in across] for height in heights]
    grid(v, "Compound-curved bonded windshield", clear_pane, "glass", reverse=True)
    border = list(zip(windscreen_outline(outer_pane), windscreen_outline(clear_pane), strict=True))
    # The ceramic border and glass occupy adjacent faces on one curved surface.
    grid(v, "Flush bonded windshield black ceramic border", [*border, border[0]], "trim")

    x, width, z = door[side_steps]
    # Leave real longitudinal room for the crown ahead of the roof shoulder.
    # On centerline the old roof edge sat directly above the glass and shaded
    # like a short vertical wall at the glass-to-metal transition.
    roof_front = [(x + .016 * (1 - u * u), width * u, z + .045 * (1 - u * u)) for u in across]
    pane = [*(row[0] for row in outer_pane[:-1]), *outer_pane[-1],
            *(row[-1] for row in reversed(outer_pane[:-1]))]
    outline = [*((x, -y, z) for x, y, z in door[:side_steps]), *roof_front,
               *reversed(door[:side_steps])]
    frame = []
    for (px, py, pz), outer in zip(pane, outline, strict=True):
        inside = Vector((px, py, pz))
        outer = Vector(outer)
        upper = min(1., max(0., (pz - 1.43) / .17))
        crown = (.025 - .006 * (py / .737) ** 2) * (1 - .76 * upper * upper * (3 - 2 * upper))
        roll = Vector((.72, .25 * py / .737, .69))
        frame.append([tuple(inside.lerp(outer, u) + roll * (crown * math.sin(math.pi * u)))
                      for u in (0., .11, .24, .39, .55, .71, .86, 1.)])
    grid(v, "Continuous rolled windshield header and steel A-pillars", frame, "paint")

    front_roof = [roof_front]
    for x, width, z in door[side_steps + 1:4 * DOOR_CURVE_STEPS + 1]:
        rise = min(1.690 - z, .045 + .019 * min(1., (.374 - x) / .496))
        front_roof.append([(x + .016 * (1 - u * u), width * u, z + rise * (1 - u * u)) for u in across])
    aft_roof = [
        (-1.849, .662, 1.562, .052), (-1.634, .711, 1.593, .062),
        (-1.262, .723, 1.614, .064), (-.687, .737, 1.624, .066), (-.396, .736, 1.631, .063),
    ]
    aft_rows = [[(x, width * u, z + min(rise, 1.690 - z) * (1 - u * u)) for u in across]
                for x, width, z, rise in aft_roof]
    # Keep the nominal 1.690 m roof height and roll the shoulders in toward the glass.
    grid(v, "Pressed roof sharing the windshield header edge", [*aft_rows, *reversed(front_roof)], "paint")

    for side in (-1, 1):
        shaped = frame[:side_steps + 1] if side < 0 else list(reversed(frame[-side_steps - 1:]))
        grid(v, "Moulded inner A-pillar closeout", [
            [(x - .009, y - side * .010, z), (xx - .013, yy - side * .025, zz - .012)]
            for (x, y, z), *_, (xx, yy, zz) in shaped
        ], "plastic", reverse=side < 0)
        foot = shaped[0]
        glass_corner = outer_pane[0][0 if side < 0 else -1]
        return_rows = []
        for t in COWL_SECTIONS:
            cowl_delta = Vector(cowl_point(glass_corner, side, t)) - Vector(foot[0])
            wing_delta = Vector((.033 * t, side * .051 * t, -.028 * t + .008 * math.sin(math.pi * t)))
            return_rows.append([tuple(Vector(p) + cowl_delta.lerp(wing_delta, i / (len(foot) - 1)))
                                for i, p in enumerate(foot)])
        grid(v, "Rolled A-pillar foot meeting the bonnet and mirror sail", return_rows, "paint",
             reverse=side < 0)
        grid(v, "Folded painted scuttle end under the pillar and fixed wing", [
            [(.999, side * .753, 1.013), (1.018, side * .806, 1.015), (1.017, side * .846, 1.027)],
            [(1.027, side * .753, 1.039), (1.040, side * .806, 1.038), (1.057, side * .846, 1.033)],
        ], "paint", reverse=side > 0)
    return outer_pane


def window_group(v, side, surround, grid):
    outer = front_door_curve(FRONT_DOOR_OUTER, side)
    opening = front_door_curve(FRONT_DOOR_GLASS, side)
    front_header_end = 4 * DOOR_CURVE_STEPS
    belt_start = 5 * DOOR_CURVE_STEPS
    frame = list(zip([*outer, outer[0]], [*opening, opening[0]], strict=True))
    brow = frame[:front_header_end + 1]
    grid(v, "Painted door brow and swept opening", brow, "paint", reverse=side > 0)
    grid(v, "Dark inner door-header trim", [
        [(x - .002, y - side * .010, z) for x, y, z in row] for row in brow
    ], "plastic", reverse=side < 0)
    grid(v, "Satin door-side B-pillar", frame[front_header_end:belt_start + 1], "satin", reverse=side > 0)
    grid(v, "Front door belt below the glass", frame[belt_start:], "paint", reverse=side > 0)
    v.glass("Raked front door glass", opening if side < 0 else list(reversed(opening)), border=.0037)
    v.tube("Fine front door shutline", [(x, y + side * .001, z + .0005) for x, y, z in outer[:belt_start + 1]],
           "seam", .0014, smooth=False)

    inner = (
        [(-.153, .834, 1.138), (-.151, .731, 1.607), (-1.010, .720, 1.587),
         (-1.112, .831, 1.192)],
        [(-1.312, .815, 1.215), (-1.213, .710, 1.548), (-1.554, .694, 1.537),
         (-1.717, .685, 1.493), (-1.641, .751, 1.385), (-1.504, .805, 1.236)],
    )
    boundary = (
        [(-.091, .847, 1.106), (-.119, .733, 1.638), (-1.071, .727, 1.620),
         (-1.222, .844, 1.182)],
        [(-1.222, .844, 1.182), (-1.071, .727, 1.620), (-1.556, .710, 1.598),
         (-1.849, .664, 1.561), (-2.055, .766, 1.118), (-1.479, .826, 1.174)],
    )
    radii = ((.016, .019, .024, .019), (.021, .025, .047, .066, .038, .062))
    titles = ("Rectilinear rear door glass", "Tapered quarter glass")
    for i, name in enumerate(titles):
        aperture = rounded_outline([(x, side * y, z) for x, y, z in inner[i]], radii[i])
        outside = rounded_outline([(x, side * y, z) for x, y, z in boundary[i]], (.0001,) * len(radii[i]))
        if i == 1:
            # Two adjoining bands leave a painted D-pillar after the blacked-out quarter pane.
            quarter_border = [(-1.223, side * .844, 1.187), (-1.072, side * .729, 1.617),
                              (-1.567, side * .708, 1.595), (-1.843, side * .668, 1.550),
                              (-1.685, side * .767, 1.371), (-1.548, side * .823, 1.183)]
            dark = rounded_outline(quarter_border, (.020, .014, .039, .072, .070, .075))
            surround(v, "Painted D-pillar return around quarter light", dark, outside, colour="paint")
            surround(v, "Blackout frit sweeping into rear quarter", aperture, dark, colour="trim")
        else:
            surround(v, name + " structural surround", aperture, outside, colour="trim")
        v.glass(name, aperture if side > 0 else list(reversed(aperture)), border=.0042)
    v.tube("Rear door upper shut edge", [(-.119, side * .734, 1.638),
           (-.593, side * .731, 1.630), (-1.071, side * .728, 1.620)], "seam", .0015)


def door_skins(v, stations, station_at, grid):
    axles, arch_radius = (-1.390, 1.350), .366
    profile = ((0., -.023), (.075, -.016), (.17, -.008), (.26, -.014), (.39, -.017),
               (.56, -.018), (.72, -.015), (.795, -.008), (.85, -.002),
               (.895, 0.), (.947, -.007), (1., -.020))
    # The outer panels end at the bumper shut joints instead of extending into
    # the sculpted nose and tail. Both bumper skins use these same terminal edges.
    first, last = -2.075, 1.985

    def side_at(x, f, side):
        width, bottom, top = station_at(stations, x)
        toe = max(0., min(1., (x - 1.743) / .155))
        bottom += max(0., .394 - bottom) * toe*toe*(3. - 2.*toe)
        wheel_floor = max((v.radius + math.sqrt(max(0, arch_radius ** 2 - (x - axle) ** 2))
                           for axle in axles if abs(x - axle) <= arch_radius), default=bottom)
        base = max(bottom, wheel_floor)
        # The wheel opening lifts only the lower panel. The belt shoulders stay at their
        # straight full-car stamping heights through the front and rear wheel bay.
        shoulder = bottom + (top - bottom) * .66
        z = base + max(.001, shoulder - base) * f / .66 if f < .66 else bottom + (top - bottom) * f
        section = (z - bottom) / (top - bottom)
        for (a, inset_a), (b, inset_b) in zip(profile, profile[1:]):
            if section <= b + 1e-8:
                inset = inset_a + (inset_b - inset_a) * (section - a) / (b - a)
                break
        return x, side * (width + inset), z

    def front_limit(f):
        # The front wing curves back under the outboard tip of the projector.
        t = max(0., min(1., (f - .54) / .46))
        toe = max(0., 1. - f / .37)
        return last - .151*t*t*(3. - 2.*t) - .085*toe*toe

    def seam_x(index, f):
        return (first, -.944 - .278 * (1 - (1 - f) ** 3), -.104 + .013 * f - .013 * math.sin(2 * math.pi * f),
                .827 + .174 * f - .044 * math.sin(math.pi * f) + .023 * f ** 4, front_limit(f))[index]

    def strip(v, name, side, lo, hi, levels, finish="paint", *, steps=43, inset=0.0):
        rows = []
        for i in range(steps + 1):
            t = i / steps
            row = []
            for f in levels:
                x = lo(f) + t * (hi(f) - lo(f))
                xx, yy, z = side_at(x, f, side)
                row.append((xx, yy - side * inset, z))
            rows.append(row)
        grid(v, name, rows, finish, reverse=side > 0)

    sections = [fraction for fraction, _ in profile if fraction >= .17]
    for side in (-1, 1):
        for panel, name in enumerate(("Pressed rear quarter", "Stamped rear passenger door",
                                      "Stamped front door", "Sculpted front wing")):
            low = lambda f, i=panel: seam_x(i, f) + (.0036 if i > 0 else 0.0)
            high = lambda f, i=panel + 1: seam_x(i, f) - (.0036 if i < 4 else 0.0)
            foot = .123 if panel in (1, 2) else .116
            strip(v, name, side, low, high, [foot, .14, *sections])
            strip(v, "Formed sill beneath " + name, side,
                  lambda f, i=panel: seam_x(i, f), lambda f, i=panel + 1: seam_x(i, f),
                  (0., .048, .075, .116))
            if panel in (1, 2):
                strip(v, "Recessed lower door seal", side,
                      lambda f, i=panel: seam_x(i, f) - .004,
                      lambda f, i=panel + 1: seam_x(i, f) + .004, (.111, .129), "seam", inset=.006)
        for seam in (1, 2, 3):
            fore = lambda f, i=seam: seam_x(i, f) + .0036
            aft = lambda f, i=seam: seam_x(i, f) - .0036
            steps = (.114, .123, .14, *sections)
            strip(v, "Recessed vertical door seal", side, aft, fore, steps, "seam", steps=1, inset=.006)
            for edge in (aft, fore):
                lip = [side_at(edge(f), f, side) for f in steps]
                grid(v, "Folded edge flange", [[(x, y, z), (x, y - .007 * side, z)] for x, y, z in lip],
                     "paint", reverse=(edge == fore) == (side > 0))
        for axle in axles:
            arch = [side_at(axle + arch_radius * math.cos(math.pi * k / 44), 0., side)
                    for k in range(45)]
            v.tube("Tapered wheel arch hem", arch, "paint", .006, smooth=False)
            grid(v, "Dark inner wheel arch liner",
                 [[(x, y, z), (x, y - side * .097, z - .019)] for x, y, z in arch],
                 "bumper", reverse=side < 0)
        front = front_door_curve(FRONT_DOOR_OUTER, 1)
        glazing_sill = [(-2.055, .766, 1.118), (-1.479, .826, 1.174), (-1.222, .844, 1.182),
                        *front[-DOOR_CURVE_STEPS:], front[0]]
        samples = []
        for (ax, ay, az), (bx, by, bz) in zip(glazing_sill, glazing_sill[1:]):
            steps = max(2, math.ceil((bx - ax) / .06))
            for i in range(steps):
                t = i / steps
                samples.append((ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t))
        rows = [[side_at(x, 1., side), (x, side * (y + .012), z - .012), (x, side * y, z)]
                for x, y, z in [*samples, glazing_sill[-1]]]
        grid(v, "Pressed shoulder returning into window sill", rows, "paint", reverse=side > 0)
        for x in (.061, -1.034):
            outer = side_at(x, .925, side)
            pocket = [(x - .069, outer[1] + .002 * side, outer[2]),
                      (x - .035, outer[1] + .002 * side, outer[2] + .040),
                      (x + .051, outer[1] + .002 * side, outer[2] + .036),
                      (x + .076, outer[1] + .002 * side, outer[2] - .001),
                      (x + .038, outer[1] + .002 * side, outer[2] - .032),
                      (x - .041, outer[1] + .002 * side, outer[2] - .032)]
            v.panel("Body-painted pull-handle cup", rounded_outline(pocket, (.016, .018, .017, .014, .014, .014)),
                    "handle", smooth=True)
            y = min(.851, abs(outer[1]) - .006)
            v.box("Body-painted pull handle", (x + .004, side * y, outer[2] + .004),
                  (.163, .033, .035), "paint", .012)
        if side < 0:
            x = -1.660
            point = side_at(x, .690, side)
            flap = [(x + dx, side * (min(abs(point[1]) + .003, .863)), point[2] + dz)
                    for dx, dz in ((-.093, -.080), (.093, -.080), (.093, .079), (-.093, .079))]
            v.tube("Fuel door perimeter", rounded_outline(flap, (.024, .024, .024, .024)),
                   "seam", .00165, closed=True, smooth=False)

    def terminal_edge(front, side, z, *, inset=0.):
        sample = lambda f: side_at((front_limit(f) - inset) if front else (first + inset), f, side)
        lower, upper = 0., 1.
        for _ in range(15):
            mid = (lower+upper)*.5
            if sample(mid)[2] < z:
                lower = mid
            else:
                upper = mid
        return sample((lower+upper)*.5)

    return terminal_edge


def lamp_depth(y, z):
    return 2.179 - .285 * (max(0., y - .438) / .400) ** 1.40 + .039 * (z - .84)


def bonnet_rear_edge(u):
    return 1.088 - .054 * u * u, .809 * u, 1.050 - .036 * u * u


COWL_SECTIONS = (0., .25, .52, .72, 1.)


def cowl_point(glass, lateral, fraction):
    x, y, z = glass
    xx, yy, zz = bonnet_rear_edge(lateral)
    return (x + (xx - .003 - x) * fraction, y + (yy - y) * fraction,
            z + (zz - .003 - z) * fraction - .006 * math.sin(math.pi * fraction))


def bonnet(v, grid, stations, station_at):
    half = (
        (0., 2.172, .857), (.106, 2.172, .856), (.224, 2.171, .854), (.336, 2.168, .851),
        (.434, 2.165, .856), (.502, 2.140, .876), (.613, 2.080, .908),
        (.718, 1.997, .931), (.800, 1.917, .942), (.834, 1.882, .935),
    )
    contour = [(-y, x, z) for y, x, z in reversed(half[1:])] + list(half)
    def hood_point(u, end_y, end_x, end_z):
        lateral = end_y / .834
        start_x, start_y, start_z = bonnet_rear_edge(lateral)
        z = start_z + (end_z - start_z) * u + .022 * math.sin(u * math.pi) * (1. - .75 * lateral ** 2)
        # The two pressed stiffening lines run from the cowl toward the swept lamps.
        shoulder = math.exp(-((abs(lateral) - (.54 + .13 * u)) / .147) ** 2)
        z += .020 * math.sin(u * math.pi) * shoulder
        z -= .005 * math.sin(u * math.pi) * math.exp(-((abs(lateral) - .36) / .15) ** 2)
        return start_x + (end_x - start_x) * u, start_y + (end_y - start_y) * u, z

    rows = [[hood_point(u, *point) for point in contour] for u in (0., .12, .26, .40, .55, .68, .79, .88, .94, 1.)]
    grid(v, "Crowned bonnet shaped around the lamp housings", rows, "paint")
    for side in (-1, 1):
        flange = []
        for index in range(24):
            u = index / 23
            x, y, z = hood_point(u, side * .834, 1.882, .935)
            width, _, shoulder_z = station_at(stations, x)
            flange.append([(x, side * (width - .020), shoulder_z), (x, y + side * .0038, z - .0025)])
        grid(v, "Formed front wing shoulder beside the bonnet shut gap", flange, "paint", reverse=side > 0)


def cowl(v, rows, grid):
    # A machined low grille bridges the glass-lower edge and the bonnet. It sits
    # beneath the fixed spindles, leaving the two wiper arms and blade hooks visible.
    glass = rows[0]
    coordinates = [2 * i / (len(glass) - 1) - 1 for i in range(len(glass))]
    sill = [[cowl_point(p, u, f) for p, u in zip(glass, coordinates, strict=True)] for f in COWL_SECTIONS]
    grid(v, "Recessed scuttle following the lower glass and bonnet shut line", sill, "trim")
    for x, y, z in sill[3][3:-3]:
        v.tube("Cowl drainage vent", [(x, y - .011, z + .0011), (x, y + .010, z + .0011)],
               "satin", .0017, smooth=False)


def fitted_dash(v, grid):
    removed = ("Rounded dashboard upper moulding", "Horizontal central vent strip", "Centre adjustable louvers",
               "Simple Tour M radio fascia", "Radio display", "Raised instrument pod", "Recessed instrument panel",
               "Gauge plated ring", "Gauge face", "Dial graduation", "Gauge needle")
    for obj in list(v.parts):
        if obj.name.startswith(removed):
            v.parts.remove(obj)
            bpy.data.objects.remove(obj, do_unlink=True)
    widths = (-1., -.91, -.74, -.47, -.18, 0., .18, .29, .39, .48, .61, .72, .84, .91, 1.)
    rows = []
    for x, z, width, crown in ((.650, 1.090, .742, .009), (.674, 1.124, .766, .016),
                                (.739, 1.132, .758, .017), (.814, 1.127, .748, .014),
                                (.878, 1.111, .730, .011), (.927, 1.087, .718, .008),
                                (.982, 1.072, .699, .004)):
        row = []
        for t in widths:
            y = width*t
            eyebrow = max(0., 1. - ((y - .37) / .189) ** 6)
            recess = .101 * eyebrow * max(0., (.781 - x) / .131)
            row.append((x - .022*t*t + recess, y, z + crown * (1-t*t)))
        rows.append(row)
    grid(v, "Textured dashboard top fitted behind raked glass", rows, "plastic")
    grid(v, "Dashboard front return", [[(x, y, z - .057) for x, y, z in rows[0]], rows[0]],
         "plastic", reverse=True)
    for y in (-.49, -.18, .18, .49):
        v.box("Recessed screen defroster outlet", (.892, y, 1.109), (.019, .107, .004), "trim", .0015)
    for y, width in ((-.487,.336),(-.171,.208),(.168,.206),(.680,.105)):
        v.box("Black horizontal vent-bank casing", (.640, y, 1.074), (.026, width, .069), "satin", .007)
        for i in range(4):
            v.box("Continuous fascia vent rib", (.624, y, 1.052 + .013*i),
                  (.006,width-.016,.0033), "trim", .001)
        v.box("Chrome vent direction thumb tab", (.620, y + width*.16, 1.069), (.009,.019,.006), "chrome", .0015)
    v.box("Rounded sun shield over twin gauges", (.786, .37, 1.149), (.108, .302, .119), "plastic", .039)
    for y, values in ((.304, (0, 2, 4, 6, 8)), (.436, (0, 30, 60, 90, 120, 150, 180))):
        v.ring("Recessed analogue instrument face", (.693, y, 1.157),
               [(-.003, .033), (.003, .033)], "trim", axis="front", segments=48)
        outline = [(.691, y + .032 * math.cos(i*math.tau/38), 1.157 + .032 * math.sin(i*math.tau/38))
                   for i in range(38)]
        v.tube("Fine blue accent on analogue dial", outline, "instrument", .0022, closed=True, smooth=False)
        subdivisions = 3 * (len(values) - 1)
        for index in range(subdivisions + 1):
            angle = math.radians(217.3 - 250 * index / subdivisions)
            major = index % 3 == 0
            def dial_point(radius):
                return (.688, y + radius * math.cos(angle), 1.157 + radius * math.sin(angle))
            v.tube("Analogue scale graduation", [dial_point(.030), dial_point(.026 if major else .028)],
                   "ink", .00039 if major else .00023, smooth=False)
            if major:
                v.label(str(values[index // 3]), dial_point(.020), (-1, 0, 0), .0038, "ink")
        v.ring("Analogue dial center hub", (.688, y, 1.157), [(-.001, .0036), (.001, .0036)],
               "satin", axis="front", segments=16)
    v.box("Central TFT driver information display", (.692, .37, 1.145), (.005, .038, .035), "instrument", .004)
    v.box("Dashboard audio display surround", (.609, 0, 1.068), (.048, .235, .154), "satin", .015, tilt=.11)
    v.box("Inset audio LCD", (.580, 0, 1.071), (.004,.147,.053), "instrument", .004, tilt=.11)
    v.label("FM  93.5", (.576, 0, 1.070), (-1,0,0), .012, "ink")
    for i in range(6):
        y = (i - 2.5) * .027
        v.box("Audio touch key", (.582, y, 1.022), (.004,.016,.005), "chrome", .0015)
    for y in (-.101,.101):
        for z in (1.057,1.077,1.097):
            v.box("Audio selector", (.579, y, z), (.003,.009,.005), "chrome", .0012)
    for side in (-1,1):
        grid(v, "Closed carpeted side of footwell", [
            [(.08,side*.652,.346),(.08,side*.721,.427),(.08,side*.745,.773)],
            [(.48,side*.664,.348),(.48,side*.724,.427),(.48,side*.747,.788)],
            [(.77,side*.667,.357),(.77,side*.727,.449),(.77,side*.737,.806)],
        ], "floor", reverse=side > 0)


def steering_finish(v, center, angle):
    # Keep the original rim, wheel centre and pitch used by the driver's hands.
    obsolete = ("Horn and centre pad", "Centre badge")
    for obj in list(v.parts):
        if obj.name.startswith(obsolete):
            v.parts.remove(obj)
            bpy.data.objects.remove(obj, do_unlink=True)
        elif obj.name.startswith("Steering wheel moulded grip"):
            obj.data.materials.clear()
            obj.data.materials.append(v.finish["wheel_leather"])
    x, y, z = center
    sin, cos = math.sin(angle), math.cos(angle)

    def face(lateral, height, depth):
        return x + sin*height + cos*depth, y + lateral, z + cos*height - sin*depth

    round_pad = [face(.067*math.cos(i*math.tau/48), .064*math.sin(i*math.tau/48), -.025) for i in range(48)]
    v.panel("Round leather horn and airbag pad", list(reversed(round_pad)), "wheel_leather", smooth=True)
    v.tube("Rounded edge of padded horn", round_pad, "wheel_leather", .0071, closed=True)
    chrome = [face(.052*math.cos(i*math.tau/45), .049*math.sin(i*math.tau/45), -.030) for i in range(45)]
    v.tube("Bright horn-pad bezel", chrome, "chrome", .0022, closed=True, smooth=False)
    emblem = [(-.026,.004),(.013,.025),(.026,.013),(-.008,.000),(.023,-.016),(-.013,-.028),
              (-.024,-.019),(.008,-.007)]
    v.panel("Steering wheel Suzuki emblem", [face(yy, zz,-.032) for yy,zz in emblem], "chrome")
    for side in (-1,1):
        pts = [face(side*.074,.012,-.025),face(side*.107,.025,-.018),face(side*.134,.037,-.014),
               face(side*.149,.016,-.014),face(side*.132,-.005,-.014),face(side*.076,-.009,-.025)]
        v.panel("Gloss and chrome spoke control face", pts, "satin", smooth=True)
        v.tube("Thin steering spoke silver lip", pts, "chrome", .0015, closed=True, smooth=False)
    for zsmall in (.005,.016):
        v.box("Raised steering-mounted audio control", face(-.109,zsmall,-.032),
              (.005,.023,.007), "wheel_leather", .0015)


def shaped_mirrors(v):
    for side in (-1, 1):
        mount = [(1.025, side * .799, 1.066), (.718, side * .809, 1.085),
                 (.714, side * .783, 1.222), (.842, side * .778, 1.164)]
        mount = rounded_outline(mount, (.017, .017, .023, .017))
        v.panel("Long tapered satin door-mirror sail", mount if side > 0 else list(reversed(mount)), "trim", smooth=True)
        v.tube("Short mirror hinge saddle", [(.785, side * .798, 1.128),
               (.782, side * .832, 1.127), (.765, side * .858, 1.139)], "satin", .016, smooth=False)
        sections = ((.821, .762, 1.151, .013, .012), (.839, .769, 1.164, .056, .037),
                    (.862, .769, 1.168, .071, .048), (.901, .759, 1.169, .079, .051),
                    (.934, .748, 1.168, .076, .049), (.959, .736, 1.164, .060, .038),
                    (.974, .727, 1.159, .034, .025), (.979, .725, 1.157, .012, .015))
        verts = []
        faces = []
        n = 28
        for lateral, x, z, half_x, half_z in sections:
            for k in range(n):
                angle = math.tau * k / n
                verts.append((x + half_x * math.cos(angle), side * lateral, z + half_z * math.sin(angle)))
        for i in range(len(sections)-1):
            for k in range(n):
                p = (k+1) % n
                faces.append((n*i+k, n*(i+1)+k, n*(i+1)+p, n*i+p))
        faces.extend((tuple(range(n)), tuple(range(len(verts) - 1, len(verts) - n - 1, -1))))
        if side < 0:
            faces = [tuple(reversed(face)) for face in faces]
        v.mesh("Closed flattened door-mirror housing", verts, faces, "paint", smooth=True)
        back = [(.681, side * .848, 1.155), (.680, side * .867, 1.201),
                (.665, side * .938, 1.199), (.667, side * .964, 1.159),
                (.667, side * .937, 1.134), (.675, side * .859, 1.137)]
        mirror = rounded_outline(back, (.012, .017, .017, .014, .015, .014))
        v.panel("Rounded door mirror glass", mirror if side > 0 else list(reversed(mirror)), "chrome")
        v.tube("Mirror glass gasket", mirror, "trim", .0031, closed=True, smooth=False)
        v.tube("Slim horizontal mirror turn-signal strip", [(.833, side * .852, 1.153),
               (.838, side * .888, 1.153), (.825, side * .924, 1.153), (.799, side * .954, 1.154)],
               "clear", .0032, smooth=False)


def bumper_return(outer, inner, approach, depart):
    """Match the cross-car shoulder and the adjacent wheel wing at the join."""
    first, end = Vector(outer), Vector(inner)
    handle = min(.050, (end - first).length * .28)
    a = first + (first - Vector(approach)).normalized() * handle
    b = end - (Vector(depart) - end).normalized() * handle
    points = []
    for t in (0., .20, .40, .60, .80, 1.):
        s = 1 - t
        points.append(tuple(first*s**3 + a*3*s*s*t + b*3*s*t*t + end*t**3))
    return points


def front_fascia(v, grid, badge, plate_at, surround, terminal_edge):
    def grille_x(y):
        return 2.191 - .024 * (y / .52) ** 2

    # The upper lip of the bumper stops at the lamp and grille apertures.
    rail = [(0., .649), (.305, .649), (.368, .664), (.410, .702), (.448, .778),
            (.483, .792), (.548, .770), (.606, .769), (.718, .783), (.775, .792),
            (.803, .826), (.831, .866), (.852, .894)]
    body_levels = ((.00, 2.146, .236), (.12, 2.199, .234), (.28, 2.204, .221),
                   (.47, 2.206, .219), (.64, 2.2175, .215), (.81, 2.197, .208))

    def at_extent(y, values):
        for (a, za), (b, zb) in zip(values, values[1:]):
            if a <= y <= b:
                return za + (zb - za) * (y - a) / (b - a)
        return values[-1][1]

    def bumper_rows(y):
        half = abs(y)
        top = at_extent(half, rail)
        bottom = .335 + .059 * (half / .852) ** 2
        points = []
        for u, x, setback in body_levels:
            z = bottom + (top - bottom)*u
            nose = x - setback * (half/.852)**4
            # The stamped skin falls behind the swept lamp, leaving the clear lens
            # fully exposed at the shoulder even in an oblique front view.
            fade = max(0., (z-.694) / max(.001, top-.694))**2
            if half > .700 and z > .694:
                nose -= fade*max(0., nose - lamp_depth(half, top) + .011)
            points.append((nose,y,z))
        top_x = (grille_x(y) - .005 if half <= .448 else lamp_depth(half, top) - .008)
        return [*points, (top_x, y, top)]

    steps = sorted({.852 * i / 30 for i in range(31)} | {y for y, _ in rail})
    columns = [-y for y in reversed(steps[1:])] + steps
    by_column = [bumper_rows(y) for y in columns]
    grid(v, "Bumper wrapping down from grille and lamp openings",
         [list(row) for row in zip(*by_column)], "paint", reverse=True)
    for side in (-1,1):
        rim = bumper_rows(side * .852)
        approach = bumper_rows(side * .836)
        return_rows = []
        for outer, previous in zip(rim, approach, strict=True):
            z = outer[2]
            end = terminal_edge(True, side, z)
            depart = terminal_edge(True, side, z, inset=.028)
            return_rows.append(bumper_return(outer, end, previous, depart))
        grid(v, "Soft side return bridging bumper to front wheel wing", return_rows, "paint", reverse=side > 0)

    def bumper_x(y, z):
        # Interpolate the exact cross-section used by the bumper mesh.
        row = bumper_rows(y)
        return at_extent(z, [(zz, xx) for xx, _, zz in row])

    def fascia_patch(label, outline, finish, offset, radii):
        return projected_patch(v, label, outline, radii,
                               lambda y, z: min(2.2168, bumper_x(y, z) + offset), finish)

    for side in (-1, 1):
        # A single return follows the photographed C around the painted lip.
        # Split the molding at shared edges so its concave shape stays open.
        upper = ((.555,.552),(.639,.585),(.782,.632),(.815,.620),(.810,.549),
                 (.786,.505),(.714,.514),(.615,.546))
        return_profile = ((.815,.620),(.832,.586),(.831,.474),(.813,.424),(.784,.408),
                          (.752,.421),(.773,.459),(.786,.505),(.810,.549))
        lower = ((.784,.408),(.708,.386),(.494,.374),(.419,.382),(.421,.458),
                 (.517,.456),(.651,.430),(.752,.421))
        for name, coords in (("Upper fog pocket", upper), ("Outer fog pocket return", return_profile),
                             ("Lower fog pocket return", lower)):
            profile = [(side * y, z) for y, z in coords]
            fascia_patch(name, profile, "satin", .010, (.008,) * len(profile))
        y, z = side * .721, .548
        v.ring("Factory fog blank seated in the upper pocket", (bumper_x(y, z) + .014, y, z),
               [(-.003, .036), (.004, .037), (.006, .032)], "bumper", axis="front", segments=28)

    profile = [(-.469, .833), (-.282, .837), (0, .834), (.282, .837), (.469, .833),
               (.454, .772), (.410, .727), (.386, .676), (.326, .650),
               (-.326, .650), (-.386, .676), (-.410, .727), (-.454, .772)]
    edge = rounded_outline([(grille_x(y), y, z) for y, z in profile],
                           (.013, .011, .011, .011, .013, .012, .017, .022, .020,
                            .020, .022, .017, .012))
    lower = [(grille_x(y) - .006, y * .976, .748 + (z - .748) * .934) for _, y, z in edge]
    surround(v, "Thin chrome wing-grille surround", lower, edge, colour="chrome")
    v.panel("Dark mesh backing behind upper grille", lower, "satin")
    bonnet_edge = [(2.172, y, .868 - .018 * (y / .47) ** 2) for y in (-.459, -.39, -.22, 0, .22, .39, .459)]
    grid(v, "Painted bridge from bonnet into grille lip",
         [[(grille_x(y) - .009, y, .838) for _, y, _ in bonnet_edge], bonnet_edge], "paint", reverse=True)
    for row, (z, width, count) in enumerate(((.684, .350, 4), (.733, .382, 5), (.784, .421, 5))):
        v.tube("Deep horizontal grille slat", [(grille_x(y) + .002, y, z - .008) for y in
               (-width, -width*.7, -width*.3, 0., width*.3, width*.7, width)], "satin", .011, smooth=False)
        for side in (-1, 1):
            step = width / count
            offset = .006 if row == 1 else 0.
            for j in range(count):
                center = side * (step * (.55 + j) + offset)
                start = center - side * step * .385
                inner = center + side * step * .095
                tip = center + side * step * .401
                path = [(start, z + .012), (inner, z + .012), (center + side * step * .215, z + .008),
                        (tip, z - .011), (tip + side * .007, z - .017)]
                cross_section = []
                for k, (y, qz) in enumerate(path):
                    projection = .006 + (.003 if k in (2, 3) else 0.)
                    cross_section.append([(grille_x(y) + projection, y, qz - .005),
                                          (grille_x(y) + projection + .002, y - side * .005, qz + .006)])
                grid(v, "Slanted folded chrome grille wing", cross_section, "reflector", reverse=side < 0)
    badge(v, 2.209, .741, truck=False)
    fascia_patch("Long lower bumper intake", [(-.431, .471), (.431, .471), (.378, .387), (-.378, .387)],
                 "trim", .010, (.012, .012, .015, .015))
    for i in range(3):
        z = .403 + i * .025
        v.tube("Lower bumper horizontal vent slat",
               [(min(bumper_x(y, z) + .014, 2.2148), y, z) for y in (-.370, -.250, 0., .250, .370)],
               "bumper", .0026, smooth=False)
    plate_at(v, "MH 01 CT 5207", (2.2015, 0, .563), 1)


def rear_skin(y, z):
    profile = ((.299, -2.145, .046), (.344, -2.2175, .087), (.409, -2.209, .064),
               (.489, -2.188, .059), (.558, -2.160, .041), (.702, -2.172, .033),
               (.887, -2.169, .030), (1.017, -2.144, .041), (1.125, -2.066, .040),
               (1.557, -1.832, .040))
    for (z0, x0, bow0), (z1, x1, bow1) in zip(profile, profile[1:]):
        if z <= z1:
            f = (z - z0) / (z1 - z0)
            return x0 + (x1 - x0) * f + (bow0 + (bow1 - bow0) * f) * (y / .8) ** 4
    return profile[-1][1]


def spoiler(v, grid):
    offsets = (-1., -.93, -.80, -.65, -.44, -.21, 0., .21, .44, .65, .80, .93, 1.)
    rows = []
    for rear_x, span, height, arch in ((-1.835,.671,1.569,.051),(-1.890,.680,1.574,.044),
                                      (-1.953,.680,1.565,.035),(-2.009,.655,1.554,.024),
                                      (-2.013,.644,1.530,.023),(-1.963,.644,1.521,.023)):
        rows.append([(rear_x + .022*t*t, span*t, height + arch * (1-t*t)) for t in offsets])
    grid(v, "Curved tapered roof spoiler", rows, "paint", reverse=True)
    roof_lip = [(-1.848 + .018*t*t, .665*t, 1.553 + .044*(1-t*t)) for t in offsets]
    grid(v, "Closed painted spoiler root at rear header", [roof_lip, rows[1], rows[-1]], "paint")
    for side in (-1,1):
        root = [(-1.847,side*.665,1.562),(-1.905,side*.681,1.563),
                (-1.960,side*.668,1.549),(-1.947,side*.646,1.525),(-1.851,side*.651,1.547)]
        v.panel("Moulded spoiler end return", root if side>0 else list(reversed(root)), "paint", smooth=True)
    v.box("High-mounted stop lamp", (-2.013, 0, 1.558), (.010, .181, .027), "red", .008)
    v.box("Rear glass washer", (-2.015, -.124, 1.553), (.009, .015, .013), "trim", .004)


def liftgate(v, grid, plate_at, terminal_edge):
    def width(z):
        return .742 + .035 * math.sin(math.pi * (z - .299) / .826)

    def body(y, z, offset=0.0):
        return rear_skin(y, z) + offset, y, z

    def hatch_bottom(p):
        return .486 + .116 * abs(p) ** 9

    def hatch_surface(y, z):
        lower = min(1., max(0., (z - .605) / .113))
        upper = min(1., max(0., (.934 - z) / .068))
        boundary = .405 + .053 * lower
        side = min(1., max(0., (boundary - abs(y)) / .105))
        inset = .036 * lower * upper * side*side*(3 - 2*side)
        return body(y, z, inset)

    cols = [i / 20 for i in range(-20, 21)]
    height_rows = (.0, .048, .104, .176, .236, .284, .34, .396, .45, .53, .61, .69, .76, .84, .91, 1.)
    hatch = []
    for u in height_rows:
        hatch.append([hatch_surface(p * (.630 + .054 * u), hatch_bottom(p) + (1.126 - hatch_bottom(p)) * u)
                      for p in cols])
    grid(v, "Pressed rear hatch main panel", hatch, "paint")
    grid(v, "Shut gap below hatch", [[(x + .004, y, z), (x + .005, y, z - .0046)]
              for x, y, z in hatch[0]], "seam", reverse=True)
    bumper = []
    for z in (.299, .344, .409, .449):
        bumper.append([body(p * width(z), z) for p in cols])
    bumper.append([body(p * .747, hatch_bottom(p) - .011) for p in cols])
    grid(v, "Sculpted white rear bumper", bumper, "paint")
    grid(v, "Rear bumper join below hatch opening", [
        [body(p * .747, hatch_bottom(p) - .011) for p in cols],
        [body(p * .630, hatch_bottom(p) - .0046) for p in cols],
    ], "paint")
    for side in (-1, 1):
        for index, name in ((0, "Lower liftgate jamb"), (1, "Outer quarter wrap")):
            rows = []
            for u in height_rows:
                z = .602 + (1.126 - .602) * u
                y = side * (.630 + .054 * u)
                if index == 0:
                    rows.append([body(y, z, .005), body(y + side * .006, z, .005)])
                else:
                    rows.append([body(y + side * .006, z), body(side * width(z), z)])
            grid(v, name, rows, "seam" if index == 0 else "paint", reverse=side < 0)
        corner = []
        corner_edge = [row[0 if side < 0 else -1] for row in bumper]
        for u in height_rows:
            z = .602 + (1.126-.602)*u
            corner_edge.append(body(side*width(z), z))
        for tail in corner_edge:
            z = tail[2]
            flank = terminal_edge(False, side, z)
            approach = body(tail[1] - side*.016, z)
            depart = terminal_edge(False, side, z, inset=.028)
            corner.append(bumper_return(tail, flank, approach, depart))
        grid(v, "Continuous rounded rear bumper corner", corner, "paint", reverse=side < 0)
        for y in (.281, .560):
            v.ring("Flush reversing sensor", body(side * y, .459, -.003),
                   [(-.001, .0072), (.003, .0079)], "steel", axis="front", segments=18)
        profile = [(side * yy, zz) for yy, zz in ((.500, .421), (.664, .442), (.665, .413), (.498, .393))]
        projected_patch(v, "Flush red lower-bumper reflector", profile, (.009, .008, .009, .008),
                        lambda y, z: rear_skin(y, z) - .005, "red", reverse=side > 0)
    plate_x, plate_y, plate_z = hatch_surface(0, .811)
    plate_at(v, "MH 01 CT 5207", (plate_x - .008, plate_y, plate_z), -1)
    for sign, colour in ((-.004, "paint"), (-.007, "chrome")):
        grid(v, "Liftgate trim garnish",
             [[body(.556 * p, z, sign) for p in cols] for z in (.972, .995)], colour)


def rear_windscreen(v, grid, surround):
    def surface(height, across):
        return (-2.061 + .246*height + .038*across*across,
                (.659 - .023*height)*across,
                1.123 + .425*height + .012*across*across)

    def clear_surface(height, across):
        # The visible rear pane is smaller than the dark ceramic area, with
        # rounded top and bottom corners visible on the square rear view.
        if height < .5:
            height, across = upper_glass_roll(1 - height, across, .170, .255)
            height = 1 - height
        else:
            height, across = upper_glass_roll(height, across, .170, .255)
        return surface(.117 + .810*height, .835*across)

    columns = [i / 24 for i in range(-24, 25)]
    heights = [i / 18 for i in range(19)]
    outer = [[surface(height, across) for across in columns] for height in heights]
    clear = [[clear_surface(height, across) for across in columns] for height in heights]
    grid(v, "Tour M rounded rear glass aperture", clear, "glass", reverse=True)
    surround(v, "Continuous ceramic border around the rear aperture", windscreen_outline(clear),
             windscreen_outline(outer), colour="trim")
    return outer, clear


def tail_lamps(v, side, grid):
    lower = [(side*y, z) for y, z in ((.419,.985),(.479,1.033),(.604,1.051),(.685,1.115),
             (.760,1.124),(.795,1.078),(.789,1.000),(.742,.967),(.544,.953),(.472,.957))]
    lower_radii = (.012, .009, .011, .014, .01, .012, .018, .015, .012, .013)

    def lens_depth(y,z):
        return rear_skin(y,z)-.025-.012*max(0.,(abs(y)-.584)/.210)

    projected_patch(v, "Close-fitting dark tail lens mounting seam", lower, lower_radii,
                    lambda y,z: lens_depth(y,z) + .004, "seam", reverse=side>0)
    shell = [(y * .986 + side*.011, 1.031 + (z - 1.031) * .96) for y, z in lower]
    projected_patch(v, "Lower origami red tail lens", shell, lower_radii,
                    lens_depth, "tail_ruby", reverse=side>0)
    # The visible wing sweeps onto the outboard quarter past the edge of the rear-facing lens.
    wing = [(lens_depth(side*.777,1.078),side*.777,1.078),(-2.103,side*.789,1.119),
            (-2.003,side*.806,1.105),(-1.935,side*.826,1.059),
            (-1.994,side*.812,1.018),(-2.088,side*.785,.982),
            (lens_depth(side*.774,.996),side*.774,.996)]
    ring = rounded_outline(wing, (.009,.011,.012,.014,.012,.011,.008))
    center = [tuple(sum(p[i] for p in ring)/len(ring) + (side*.013 if i==1 else 0.) for i in range(3))]
    faces=[(0,i+1,(i+1)%len(ring)+1) for i in range(len(ring))]
    v.mesh("Solid ruby lamp wrapping onto rear quarter", center+ring,
           faces if side>0 else [tuple(reversed(f)) for f in faces], "tail_ruby", smooth=True)
    white = [(side*y,z) for y,z in ((.484,.990),(.530,1.004),(.741,1.029),
                                     (.756,1.022),(.731,1.006),(.531,.984))]
    projected_patch(v, "Narrow clear reversing and indicator band", white, (.006,.006,.008,.006,.006,.007),
                    lambda y,z: lens_depth(y,z)-.006, "clear", reverse=side>0)
    points = ((.461,.981),(.488,.967),(.634,.976),(.759,.991),(.771,1.042),(.751,1.099))
    v.tube("Continuous internal ruby tail-light guide", [(lens_depth(side*y,z)-.004,side*y,z)
           for y,z in points], "red", .0048, smooth=False)
    for i in range(12):
        y = .533 + i*.017
        z = 1.000 + (y - .530) * .126
        v.tube("Clear retroreflector prism in lower tail lamp", [
            (lens_depth(side*y,z+off)-.007, side*y, z+off) for off in (-.005,.005)
        ], "reflector", .0013, smooth=False)
    strip = [(side*y,z) for y,z in ((.678,1.109),(.745,1.117),(.721,1.446),(.668,1.475))]
    projected_patch(v, "Red upper lamp following the rear pillar", strip, (.011, .012, .019, .009),
                    lambda y, z: rear_skin(y, z) - .014, "tail_ruby", reverse=side > 0)
    v.tube("Faceted red tail light guide", [(rear_skin(side * y, z) - .013, side * y, z)
           for y, z in ((.709, 1.122), (.703, 1.283), (.686, 1.444))], "red", .004)
    rows = []
    for i in range(15):
        u = i / 14
        z = 1.126 + (1.553 - 1.126) * u
        y = .765 - .100 * u
        rows.append([(rear_skin(side * (y - .04), z) + .004, side * (y - .04), z),
                     (rear_skin(side * y, z), side * y, z),
                     (-2.055 + u * .212, side * (y + .010), z - .008)])
    grid(v, "Painted rear pillar return carrying upper tail lamp", rows, "paint", reverse=side < 0)


def turbine_wheel_cover(v, name, center):
    obsolete = ("Wheel vent", "Bearing hub", "Wheel lug", "Pressed wheel edge")
    x, y, z = center
    side = math.copysign(1., y)
    for obj in list(v.groups[name].objects):
        if obj.name.startswith(obsolete):
            v.parts.remove(obj)
            bpy.data.objects.remove(obj, do_unlink=True)
        elif " steel rim" in obj.name:
            # In Blender coordinates positive Y points toward the left side of the vehicle.
            # Offset the enclosed barrel inward so the backing remains visible between spokes.
            obj.location.y += side * .024
    v.group = name
    face_y = y + side * .102
    v.ring("Deep black pressed wheel backplate", (x, face_y, z),
           sorted([(-.013*side, .177), (-.003*side, .187)]), "trim", segments=48)
    v.ring("Full painted cap hub", (x, face_y + side * .010, z),
           [(-.013, .072), (.000, .059), (.012, .053)], "steel", segments=32)
    for group in range(6):
        for slim in (False, True):
            theta = group * math.tau / 6 - (.297 if slim else 0.)
            rows = []
            for r, sweep, half_width, lift in ((.055, .0, .307, .018), (.079, .08, .254, .019),
                                              (.103, .21, .195, .017), (.137, .35, .170, .012),
                                              (.172, .47, .150, .008), (.192, .52, .130, .005)):
                half_width *= .56 if slim else 1.0
                rows.append([(x + r * math.cos(theta + sweep + half_width*t),
                              face_y + side * (lift - abs(t) * .004),
                              z + r * math.sin(theta + sweep + half_width*t)) for t in (-1., 0., 1.)])
            vertices = [p for row in rows for p in row]
            faces = [(3*a+b, 3*a+b+1, 3*(a+1)+b+1, 3*(a+1)+b)
                     for a in range(len(rows)-1) for b in range(2)]
            v.mesh("Paired swept steel wheel-cover spoke", vertices,
                   faces if side > 0 else [tuple(reversed(f)) for f in faces], "steel", smooth=True)
    outer = [(x + .188 * math.cos(math.tau*k/64), face_y + side*.004, z + .188 * math.sin(math.tau*k/64))
             for k in range(64)]
    v.tube("Narrow silver wheel-cover edge", outer, "steel", .0033, closed=True, smooth=False)
    v.group = "Bodywork"


def headlamps(v, grid, surround):
    nose = lamp_depth

    def rings(v, side, name, center, rim_radius, depth, profile, finish, *, open_segment=False):
        y, z = center
        sections = []
        for setback, scale in profile:
            ring = []
            for i in range(32):
                theta = math.tau * i / 32
                yy = y + rim_radius * scale * math.cos(theta)
                zz = z + rim_radius * scale * math.sin(theta)
                ring.append((nose(yy, zz) - depth + setback, side * yy, zz))
            sections.append(ring)
        faces = []
        for a in range(len(sections) - 1):
            for b in range(32):
                if open_segment and (b <= 4 or b >= 28):
                    continue
                following = (b + 1) % 32
                face = (32 * a + b, 32 * a + following,
                        32 * (a + 1) + following, 32 * (a + 1) + b)
                faces.append(face if side < 0 else tuple(reversed(face)))
        v.mesh(name, [p for ring in sections for p in ring], faces, finish, smooth=True)

    def pane(profile, side, setback=0.0):
        return [(nose(y, z) - setback, side * y, z) for y, z in profile]

    outline = [( .434, .796), (.454, .845), (.603, .882), (.755, .923),
               ( .835, .927), (.808, .864), (.780, .800), (.598, .774), (.524, .778),
               ( .494, .798)]
    radii = (.009, .011, .012, .017, .019, .012, .015, .012, .011, .012)
    for side in (-1, 1):
        border = rounded_outline(pane(outline, side), radii)
        top = pane(outline[1:5], side)
        grid(v, "Narrow painted surround over the lamp shoulder", [
            [(x - .005, y, z + .001) for x, y, z in top],
            [(x - (.030 if i < 3 else .069), y + side * .007, z + .014)
             for i, (x, y, z) in enumerate(top)],
        ], "paint", reverse=side < 0)
        inner = [(y + (.634 - y) * .035, z + (.846 - z) * .10) for y, z in outline]
        inside = rounded_outline(pane(inner, side, .003), radii)
        recess = rounded_outline(pane(inner, side, .042), radii)
        surround(v, "Pencil-line headlamp seal", inside, border, colour="seam")
        surround(v, "Reflective internal housing walls", recess, inside, colour="reflector")
        v.panel("Recessed satin projector housing", recess if side < 0 else list(reversed(recess)), "satin")
        # Two optical modules and an inboard moulded indicator sit behind one clear outer lens.
        rings(v, side, "Outer crescent chrome projector carrier", (.725, .854), .055, .023,
              [(-.008, .98), (.002, 1.), (.006, .91), (.002, .80), (-.008, .69)], "reflector", open_segment=True)
        rings(v, side, "Secondary chrome reflector crescent", (.616, .830), .054, .025,
              [(-.009, 1.0), (.003, .98), (.006, .90), (-.001, .78), (-.010, .65)], "reflector", open_segment=True)
        rings(v, side, "Inner fluted high beam reflector", (.610, .833), .036, .021,
              [(-.010, .99), (.002, 1.0), (.004, .89), (-.010, .55), (-.017, .06)], "reflector")
        rings(v, side, "Convex projector glass", (.725, .854), .034, .024,
              [(-.009, 1.0), (.004, .93), (.009, .65), (.011, .05)], "projector")
        indicator = [( .458, .813), (.477, .839), (.526, .844), (.534, .828), (.492, .806)]
        p = rounded_outline(pane(indicator, side, .010), (.006, .006, .006, .006, .006))
        v.panel("Clear fluted corner indicator", p if side < 0 else list(reversed(p)), "clear")
        v.ring("Amber indicator bulb behind the clear prisms", tuple(pane([(.512, .829)], side, .012)[0]),
               [(-.004, .008), (.003, .006)], "signal", axis="front", segments=16)
        for x in range(4):
            y = .474 + .011 * x
            v.tube("Indicator reflector prism", pane([(y, .826), (y + .004, .839)], side, .007),
                   "reflector", .0013, smooth=False)
        v.tube("Thin internal chrome light guide", pane([(.501, .800), (.531, .787), (.596, .781),
               (.750, .799), (.784, .822), (.811, .881)], side, .006), "reflector", .0031)
        v.panel("Clear wraparound headlamp cover", border if side < 0 else list(reversed(border)),
                "lens", smooth=True)


def wipers(v):
    # Bosch Tour M Generation II fitment is 550 mm driver and 375 mm passenger.
    # Each assembly rests toward the left-hand A-pillar and pivots about the raked screen normal.
    bottom_x, bottom_z, rise, run = 1.027, 1.072, .535, .565
    length = math.hypot(rise, run)
    up = Vector((-run / length, 0.0, rise / length))
    outward = Vector((rise / length, 0.0, run / length))
    v.wipers = {}
    old_group = v.group

    def glass_x(y, z):
        # Same projection and cross-car crown as the exported windscreen rows.
        t = (z - bottom_z) / rise
        for _ in range(3):
            lateral = y / (.737 - (.737 - .659) * t)
            t = (z - bottom_z - .012 * lateral * lateral) / rise
        return bottom_x - run * t - .038 * lateral * lateral

    for suffix, pivot_y, base_z, blade_length, center_y, center_h, sweep in (
        ("WiperFrontLeft", -.137, 1.071, .375, -.410, .051, -77.0),
        ("WiperFrontRight", .543, 1.074, .550, .248, .050, -82.0),
    ):
        pivot_x = glass_x(pivot_y, base_z)
        pivot = Vector((pivot_x, pivot_y, base_z)) + outward * .018

        def pos(y, height, lift=0.0):
            z = pivot.z + height * up.z
            return (glass_x(y, z) + (.009 + lift) / outward.x, y, z)

        v.group = "Front wiper motor spindles"
        v.box("Fixed rubber spindle sleeve", tuple(pivot - outward * .005), (.027, .033, .028), "bumper", .008)
        v.group = suffix
        first = len(v.parts)
        v.ring("Wiper spindle cap", tuple(pivot), [(-.008, .010), (.004, .015), (.010, .012)], "satin",
               axis="front", segments=20)
        v.tube("Pressed steel arm at rest", [pos(pivot_y, .0, .007),
               pos(pivot_y - .057, .016, .017), pos(center_y + .063, center_h - .011, .014),
               pos(center_y, center_h, .011)], "satin", .006, smooth=False)
        v.box("Arm-to-blade hook adaptor", pos(center_y, center_h, .010),
              (.017, .037, .021), "satin", .004)
        across = [center_y + blade_length * (i / 8 - .5) for i in range(9)]
        rubber_lift = .0048 if pivot_y < 0 else -.004
        lower = [pos(y, center_h + (y - center_y) * .033, rubber_lift) for y in across]
        upper = [pos(y, center_h + (y - center_y) * .033,
                     .005 + .005 * (1 - (2 * (y - center_y) / blade_length) ** 2)) for y in across]
        v.tube("Thin rubber wiping edge", lower, "tire", .0028, smooth=False)
        v.tube("Flexible steel-backed blade", upper, "satin", .0048, smooth=False)
        v.wipers[suffix] = {"pivot": tuple(pivot), "axis": tuple(outward),
                           "sweep_degrees": sweep, "position": "front", "parts": v.parts[first:]}
    v.group = old_group
