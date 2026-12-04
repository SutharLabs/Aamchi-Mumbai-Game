"""Reference-based Tata Ace Gold Diesel low-deck exterior and wiper fit."""

import math
import random

import bpy
from mathutils import Vector

from mumbai_street_vehicles import (
    Vehicle, badge, cabin, cap, face_window, front_skin, grid, material,
    mix, plate_at, station_at, surround, windshield,
)


CAB_PROFILE = (
    (.454, .678, .423, 1.223), (.51, .707, .387, 1.228), (.625, .732, .352, 1.233),
    (.84, .748, .355, 1.222), (1.036, .750, .351, 1.198), (1.33, .744, .352, 1.151),
    (1.58, .731, .352, 1.095), (1.706, .715, .365, 1.085), (1.798, .694, .399, 1.102),
)
FRONT_AXLE = .920
REAR_AXLE = -1.180
WHEEL_OPENING = .349
NOSE = (
    (1.878, .731, .606, .108), (1.877, .738, .683, .103),
    (1.865, .742, .833, .103), (1.842, .733, .970, .096),
    (1.817, .714, 1.065, .083), (1.794, .690, 1.144, .054),
)
BUMPER = (
    (1.836, .638, .271, .073), (1.876, .687, .291, .085),
    (1.883, .725, .341, .105), (1.891, .736, .474, .110),
    (1.900, .740, .509, .111), (1.892, .740, .536, .111), (1.878, .731, .606, .108),
)


def round_corners(coordinates, size, steps=5):
    """Round individual corners while retaining their flat runs and proportions."""
    points = [Vector(p) for p in coordinates]
    result = []
    for index, corner in enumerate(points):
        previous = points[index - 1]
        next_point = points[(index + 1) % len(points)]
        extent = min(size, .43 * (previous - corner).length, .43 * (next_point - corner).length)
        start = corner + (previous - corner).normalized() * extent
        end = corner + (next_point - corner).normalized() * extent
        for step in range(steps + 1):
            u = step / steps
            result.append(tuple((1 - u) ** 2 * start + 2 * u * (1 - u) * corner + u * u * end))
    return result


def press_texture(finish, seed, variation, tiles_per_metre):
    """Pack an original mottled material image with the editable material."""
    rng = random.Random(seed)
    base = finish.diffuse_color
    side = 64
    pixels = []
    for y in range(side):
        for x in range(side):
            low_frequency = math.sin(x * math.tau / 32) * math.cos(y * math.tau / 32)
            noise = .85 * rng.uniform(-1., 1.) + .15 * low_frequency
            colour = (min(1., max(0., value * (1 + variation * noise))) for value in base[:3])
            pixels.extend((*[12.92 * c if c < .0031308 else 1.055 * c ** (1 / 2.4) - .055
                             for c in colour], 1.))
    image = bpy.data.images.new(finish.name + " grain", width=side, height=side, alpha=False)
    image.pixels.foreach_set(pixels)
    image.pack()
    nodes = finish.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    finish.node_tree.links.new(texture.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])
    finish["mumbai_uv_scale"] = tiles_per_metre


def rocker_height(v, x):
    base = station_at(CAB_PROFILE, x)[1]
    arc = WHEEL_OPENING ** 2 - (x - FRONT_AXLE) ** 2
    return max(base, v.radius + math.sqrt(arc)) if arc > 0 else base


def skin_width(x, z):
    width, bottom, top = station_at(CAB_PROFILE, x)
    fraction = (z - bottom) / (top - bottom)
    curvature = .057 * max(0., fraction - .74) + .024 * max(0., .29 - fraction)
    # The pressed horizontal swage falls toward the headlamps.
    swage = swage_height(x)
    nose_gain = max(0., min(1., (1.590 - x) / .240))
    crease = .008 * nose_gain * max(0., 1. - abs(z - swage) / .024)
    return width - curvature - crease


def swage_height(x):
    return 1.063 - .078 * (x - .65)


def cab_doors(v):
    """Make the sill, door skins and front wings separate pressed panels."""
    stations = set(row[0] for row in CAB_PROFILE)
    stations.update(FRONT_AXLE + WHEEL_OPENING * math.cos(n * math.pi / 40) for n in range(41))
    stations.update(.454 + (1.798 - .454) * n / 55 for n in range(56))
    rear, front = .621, 1.610
    half_gap = .004
    for side in (-1, 1):
        def section(label, start, end, lower, upper, finish="paint", *, stamp=False):
            xs = sorted({start, end, *(x for x in stations if start < x < end)})
            rows = []
            for x in xs:
                low, high = lower(x), upper(x)
                if stamp:
                    stamp_z = max(low + .025, min(high - .025, swage_height(x)))
                    zs = [low + (stamp_z - .024 - low) * n / 6 for n in range(7)]
                    zs.extend(stamp_z + n for n in (-.013, -.004, 0., .004, .013))
                    zs.extend(stamp_z + .024 + (high - stamp_z - .024) * n / 6 for n in range(7))
                else:
                    zs = [low + (high - low) * n / 14 for n in range(15)]
                nodes = []
                for z in zs:
                    fade_x = max(0., 1 - abs(x - rear) / .174)
                    kick = max(0., 1 - abs((z - .675) / .172))
                    offset = .057 * fade_x * kick ** 2
                    nodes.append((x + offset, side * (skin_width(x, z) - (.003 if finish == "door_gap" else 0.)), z))
                rows.append(nodes)
            return grid(v, label, rows, finish, reverse=side > 0)

        def base(x):
            return rocker_height(v, x)

        def top(x):
            return station_at(CAB_PROFILE, x)[2]

        def reveal(x):
            distance = abs(x - FRONT_AXLE)
            fade = max(0., min(1., (WHEEL_OPENING + .12 - distance) / .15))
            return base(x) + .021 + .016 * fade * fade * (3. - 2. * fade)

        section("Cab rear quarter below the B-pillar", .454, rear - half_gap, base, top)
        section("Inset rear door reveal", rear - half_gap, rear + half_gap, base, top, "door_gap")
        section("Rolled sill and lower wheel-opening flange", rear + half_gap, front - half_gap,
                base, lambda x: reveal(x) - .006)
        section("Inset door-bottom reveal", rear + half_gap, front - half_gap,
                lambda x: reveal(x) - .006, reveal, "door_gap")
        section("Pressed independent door skin", rear + half_gap, front - half_gap, reveal, top, stamp=True)
        section("Inset front door reveal", front - half_gap, front + half_gap, base, top, "door_gap")
        section("Cab front wing", front + half_gap, 1.685, base, top)
        # Dark inner wheelhouse matches the visible space between tread and rolled paint.
        arch = [(x, z) for x in sorted(stations) if abs(x - FRONT_AXLE) < WHEEL_OPENING
                and (z := base(x)) > .375]
        grid(v, "Front wheelhouse return",
             [[(x, side * (skin_width(x, z) - .002), z),
               (x, side * (skin_width(x, z) - .094), z - .014)] for x, z in arch],
             "bumper", reverse=side < 0)
        v.box("Recessed black exterior door pull", (.727, side * (skin_width(.727, 1.123) + .004), 1.123),
              (.126, .019, .043), "bumper", .013)
        v.box("Black handle pull lever", (.728, side * (skin_width(.728, 1.126) + .012), 1.126),
              (.105, .013, .018), "trim", .007)
        v.ring("Door key cylinder", (.725, side * (skin_width(.725, 1.066) + .004), 1.066),
               [(-.002, .010), (.002, .010)], "steel", segments=16)
        v.box("Small amber cab marker", (.521, side * (skin_width(.521, .959) + .008), .959),
              (.031, .015, .050), "orange", .006)


def nose_returns(v):
    """Turn the cab's stamped metal and moulded bumper around the front corners."""
    for sign in (-1, 1):
        def span(side_x, side_y, front_x, front_y, z):
            return [(side_x + (front_x - side_x) * t,
                     sign * (side_y + (front_y - side_y) * t * t + .004 * math.sin(t * math.pi)), z)
                    for t in (0., .16, .34, .53, .71, .88, 1.)]

        bumper_rows = [span(1.685, skin_width(1.685, z) + .003, x - setback, half, z)
                       for x, half, z, setback in BUMPER]
        grid(v, "Moulded dark side bumper wrap", bumper_rows, "bumper", reverse=sign < 0)
        metal_rows = [span(1.685, skin_width(1.685, z) - .002, x - setback, half, z)
                      for x, half, z, setback in NOSE]
        grid(v, "Cab wing to headlamp corner transition", metal_rows, "paint", reverse=sign < 0)
        v.panel("Painted closure below end of windscreen gasket", (
            (1.664, sign * .701, 1.084), (1.754, sign * .692, 1.108),
            (1.741, sign * .692, 1.146), (1.683, sign * .705, 1.163),
        ), "paint")
        edge = [(.458, .659, 1.765), (.510, .668, 1.782), (.648, .680, 1.791),
                (1.076, .678, 1.790), (1.254, .673, 1.789), (1.332, .668, 1.779)]
        grid(v, "Narrow pressed cab roof shoulder", [
            [(x, sign * (half - .016), z + .009), (x, sign * half, z),
             (x, sign * (half + .001), z - .019)] for x, half, z in edge
        ], "paint", reverse=sign < 0)


def side_glazing(v):
    # The upper run and rear drop are straight, with a rising lower belt and a
    # short-radius nose. The side elevation follows the OEM cab in profile.
    outline = ((.659, 1.746), (.984, 1.746), (1.138, 1.724), (1.267, 1.658),
               (1.444, 1.475), (1.595, 1.298), (1.621, 1.177), (1.516, 1.162),
               (1.221, 1.263), (.974, 1.313), (.659, 1.315))
    frame = ((.458, 1.767), (.749, 1.791), (1.136, 1.791), (1.332, 1.778),
             (1.517, 1.530), (1.672, 1.357), (1.776, 1.144), (1.706, 1.084),
             (1.339, 1.150), (.864, 1.219), (.454, 1.224))
    for side in (-1, 1):
        def width(x, z):
            blend = max(0., min(1., (z - station_at(CAB_PROFILE, x)[2]) / .58))
            return mix((skin_width(x, station_at(CAB_PROFILE, x)[2]),), (.666,), blend)[0]

        def mapped(profile):
            return [(x, side * width(x, z), z) for x, z in profile]

        cut = mapped(round_corners(outline, .028))
        seal = [(x, y - side * .006, z) for x, y, z in cut]
        surround(v, "Pressed side door and squared window aperture", cut, mapped(round_corners(frame, .013)))
        v.glass("Clear Ace Gold cab door glass", seal, border=.007)
        v.tube("B-pillar exterior door shut line", [
            (x, side * (width(x, z) + .001), z)
            for x, z in ((.635, 1.224), (.627, 1.375), (.627, 1.638), (.628, 1.752), (.648, 1.781))
        ], "door_gap", .0038)

    outside = round_corners([(.454, -.678, .423), (.454, .678, .423),
                             (.471, .669, 1.771), (.471, -.669, 1.771)], .033)
    glass = round_corners([(.451, -.299, 1.402), (.451, .299, 1.402),
                           (.451, .294, 1.711), (.451, -.294, 1.711)], .094)
    surround(v, "Cab rear firewall with pressed glass opening", glass, outside)
    v.glass("High recessed cab backlight", glass, border=.012)
    for side in (-1, 1):
        v.panel("Pressed outer cab rear rib", round_corners([
            (.432, side * .41, 1.405), (.432, side * .49, 1.45),
            (.429, side * .49, 1.691), (.429, side * .40, 1.685),
        ], .022), "paint", smooth=True)
    v.box("Cab rear lower pressed cross rib", (.425, 0, 1.220), (.054, 1.09, .090), "paint", .032)
    for y in (-.45, -.30, -.15, 0., .15, .30, .38):
        v.box("Vertical rear firewall panel draw stiffener", (.442, y, 1.169),
              (.025, .080, .137), "paint", .011)
    v.box("Cab intake head", (.397, .505, 1.674), (.133, .219, .169), "bumper", .051)
    v.box("Right cab rear intake duct", (.409, .539, 1.299), (.094, .143, .693),
           "bumper", .029, tilt=-.055)
    for z in (1.146, 1.395, 1.626):
        v.ring("Right intake duct fastener", (.366, .585, z), [(-.002, .008), (.002, .007)],
               "steel", axis="front", segments=12)


def front_lights(v):
    def surface(y, z, lift):
        # The lensed faces follow the stamped two-axis bend in the front panel.
        x, width, setback = station_at(tuple((row[2], row[0], row[1], row[3]) for row in NOSE), z)
        return x - setback * (abs(y) / width) ** 4 + lift, y, z

    outline = ((.369, .594), (.412, .744), (.468, .811), (.670, .870),
               (.720, .868), (.712, .727), (.686, .650), (.627, .620))
    lens = ((.379, .603), (.421, .739), (.475, .802), (.667, .861),
            (.713, .860), (.704, .730), (.678, .658), (.625, .628))
    amber = ((.428, .739), (.444, .769), (.480, .799), (.674, .854),
             (.708, .853), (.704, .794), (.671, .790), (.467, .752))
    v.group = "Moulded headlamp optics"
    for sign in (-1, 1):
        def map_light(profile, lift):
            return [surface(sign * y, z, lift) for y, z in round_corners(profile, .012)]

        bezel = map_light(outline, .009)
        interior = map_light(lens, .013)
        surround(v, "Narrow silver headlamp seating flange", interior, bezel, colour="lamp_bright")
        def polygon_fan(label, path, lift, finish):
            ring = round_corners(path, .012)
            center = tuple(sum(vertex[i] for vertex in ring) / len(ring) for i in (0, 1))
            slices = [[surface(sign * mix(center, vertex, t)[0], mix(center, vertex, t)[1], lift)
                       for vertex in ring] for t in (.22, .49, .73, 1.)]
            grid(v, label, [row + row[:1] for row in slices], finish, reverse=sign > 0)
            v.panel(label + " center", slices[0], finish, smooth=True)

        polygon_fan("Silver pressed reflector behind the main optic", lens, .014, "lamp_lens")
        polygon_fan("Separate amber indicator lens segment", amber, .029, "orange")
        for i in range(13):
            fraction = i / 12
            y = .414 + fraction * .268
            top = .727 + .067 * fraction
            bottom = .618 + .032 * max(0., fraction - .48) * 1.92
            if i > 9:
                top -= (i - 9) * .012
            v.tube("Moulded clear headlamp prism", [surface(sign * y, bottom, .016),
                   surface(sign * (y + .003), (bottom + top) * .5, .019),
                   surface(sign * (y + .006), top, .017)], "lamp_bright", .00105, smooth=False)
        for index, fraction in enumerate((0., .18, .37, .55, .72, .88)):
            # Progressive horizontal bands produce the bright, stepped reflector
            # seen across the real headlamp rather than a flat patterned panel.
            path = []
            for i in range(11):
                t = i / 10
                y = .441 + .234 * t
                z = .628 + fraction * (.098 + .044 * t) + .009 * t * t
                path.append(surface(sign * y, z, .0216 + .0018 * math.sin(t*math.pi)))
            if index < 5:
                v.tube("Reflector stepped optical facet", path, "lamp_bright", .0020, smooth=False)
            else:
                v.tube("Reflector upper cutoff partition", path, "lamp_lens", .0020, smooth=False)
        v.box("Recessed central bulb highlight", surface(sign*.554, .691, .0225),
              (.006, .021, .012), "lamp_bright", .004)
        polygon_fan("Clear cover in front of reflector flutes", lens, .025, "optic_cover")
    v.group = "Bodywork"


def wiper_fit(v):
    # The crew sees a leftward sweep on both arms. The arm geometry stays in
    # the slope of the windscreen while the spring-loaded rubbers follow its curve.
    pitch = .432 / .613
    def glass_plane(y, z, lift=0.):
        height_fraction = max(0., min(1., (z - 1.144) / .613))
        half_width = .650 - .052 * height_fraction
        bow = (.038 - .012 * pitch) * (y / half_width) ** 2
        return 1.789 - (z - 1.144) * pitch - bow + lift, y, z

    v.wipers = {}
    for name, y, length, sweep, spindle_height, cross_tilt, pitch_tilt in (
        ("Left", .025, .275, -83., .010, .006, -.055),
        ("Right", .431, .285, -85., .020, .060, -.050),
    ):
        z = 1.144
        pivot = glass_plane(y, z, spindle_height)
        axis = tuple(Vector((1., cross_tilt, pitch + pitch_tilt)).normalized())
        v.ring("Fixed wiper spindle cap " + name, pivot, [(-.018, .017), (.002, .017), (.007, .014)],
               "bumper", axis="front", segments=28)
        v.group = "WiperFront" + name
        reach, height = y - length, z + .071
        arm = [glass_plane(y, z, .018), glass_plane(y - .106, z + .027, .025),
               glass_plane(y - length * .72, height - .012, .024), glass_plane(reach, height, .018)]
        rubber_bends = ((reach + .149, height - .027), (reach, height), (reach - .201, height + .032))
        blade_path = [mix(a, b, n / 4) for a, b in zip(rubber_bends, rubber_bends[1:]) for n in range(4)]
        blade_path.append(rubber_bends[-1])
        rubber = [glass_plane(by, bz, .0057) for by, bz in blade_path]
        blade = [glass_plane(by, bz, .012) for by, bz in blade_path]
        parts = [
            v.tube("Wiper articulated steel arm " + name, arm, "trim", .0062),
            v.tube("Wiper pressed blade frame " + name, blade, "bumper", .0050),
            v.tube("Wiper flexible rubber squeegee " + name, rubber, "tire", .0024),
            v.box("Wiper hooked arm-to-blade fitting " + name, glass_plane(reach, height, .022),
                  (.015, .026, .014), "trim", .004),
        ]
        v.wipers["WiperFront" + name] = {"pivot": pivot, "axis": axis, "sweep_degrees": sweep,
                                         "position": "front", "parts": parts}
    v.group = "Bodywork"


def face_on(profile, y, z, lift):
    x, half, turn = station_at(tuple((r[2], r[0], r[1], r[3]) for r in profile), z)
    return x - turn * (abs(y) / half) ** 4 + lift, y, z


def conformed_panel(v, name, outline, surface, finish):
    """Seat trim patches on the underlying curves at every mesh vertex."""
    profile = round_corners(outline, .012)
    center = tuple(sum(p[i] for p in profile) / len(profile) for i in (0, 1))
    rings = [[surface(*mix(center, p, factor)) for p in profile]
             for factor in (.12, .30, .52, .76, 1.)]
    grid(v, name, [r + r[:1] for r in rings], finish)
    v.panel(name + " center", rings[0], finish)
    return rings[-1]


def nose_hardware(v):
    v.group = "Front radiator and bumper"
    grille = ((-.372, .597), (-.399, .763), (-.386, .775), (.386, .775),
              (.399, .763), (.372, .597), (.326, .569), (-.326, .569))
    def radiator(y, z, lift):
        return face_on(NOSE if z >= .606 else BUMPER, y, z, lift)

    grille_edge = conformed_panel(v, "Concave shaped radiator grille backing", grille,
                                  lambda y, z: radiator(y, z, .0065), "grille_black")
    v.tube("Radiator frame narrow molded edge", grille_edge, "grille", .0042, closed=True)
    for row in range(6):
        z = .587 + row * .031
        width = .344 + (z - .59) * .204
        for column in range(-13, 14):
            y = (column + .5 * (row % 2)) * .0265
            if .085 < abs(y) < width:
                nodes = [radiator(y + .0134 * math.cos(i * math.tau / 6),
                                  z + .014 * math.sin(i * math.tau / 6), .011)
                         for i in range(6)]
                v.tube("Dark molded grille honeycomb", nodes, "grille", .00165, closed=True, smooth=False)
    v.box("Broad radiator center divider", face_on(NOSE, 0., .670, .016),
          (.006, .742, .028), "grille", .007)
    v.panel("Curved center badge pedestal", [
        face_on(NOSE, y, z, .019)
        for y, z in round_corners(((-.077, .769), (-.103, .697), (-.083, .619), (0., .574),
                                  (.083, .619), (.103, .697), (.077, .769)), .015)
    ], "grille")
    badge(v, 1.8962, .667, truck=True)
    v.label("ACE", face_on(NOSE, .278, .823, .007), (1, 0, 0), .045, "chrome")
    v.label("GOLD", face_on(NOSE, -.294, .821, .007), (1, 0, 0), .046, "gold_badge")

    lower = ((-.361, .413), (-.407, .442), (.407, .442), (.361, .413),
             (.306, .325), (-.306, .325))
    lower_edge = conformed_panel(v, "Wide recessed lower cooling aperture", lower,
                                 lambda y, z: face_on(BUMPER, y, z, .005), "grille_black")
    v.tube("Lower bumper grille rim", lower_edge, "grille", .004, closed=True)
    for row in range(4):
        for column in range(-11, 12):
            y = (column + .5 * (row % 2)) * .028
            z = .344 + row * .023
            if abs(y) < .310 + row * .019:
                cells = [face_on(BUMPER, y + .014 * math.cos(i * math.tau / 6),
                                 z + .011 * math.sin(i * math.tau / 6), .0075)
                         for i in range(6)]
                v.tube("Black lower grille mesh", cells, "grille", .0016, closed=True, smooth=False)
    for side in (-1, 1):
        y, z = side * .580, .363
        lens = [(y + .044 * math.cos(i * math.tau / 28), z + .046 * math.sin(i * math.tau / 28))
                for i in range(28)]
        outside = ((y-side*.058,.411),(y+side*.069,.404),(y+side*.091,.345),(y+side*.050,.317),
                   (y-side*.073,.319),(y-side*.091,.353))
        conformed_panel(v, "Pressed fog blank pocket recessed surround", outside,
                        lambda py, pz: face_on(BUMPER, py, pz, .0085), "grille_black")
        v.panel("Matte inset fog-lamp blank", [face_on(BUMPER, py, pz, .015) for py, pz in lens],
                 "bumper", smooth=True)
        v.tube("Molded circular blank pocket surround",
               [face_on(BUMPER, py, pz, .016) for py, pz in lens],
               "grille", .0028, closed=True)
        strip = [[face_on(BUMPER, side * y, .474 + .011*(y/.724)**4 + rise, lift)
                  for y in [.175 + (.724-.175)*i/24 for i in range(25)]]
                 for rise, lift in ((-.008,.003),(-.005,.006),(.005,.006),(.008,.003))]
        grid(v, "Twin bright bumper reflector welt alongside plate", strip, "lamp_lens", reverse=side>0)
    plate_at(v, "MH 02 AB 4106", (1.8845, 0., .460), 1)
    v.group = "Bodywork"


def door_mirrors(v):
    for side in (-1, 1):
        v.box("Tall door-mounted mirror foot", (1.597, side*.704, 1.203),
              (.069,.033,.113), "bumper", .018, tilt=-.15)
        v.tube("Curved mirror support with vertical stalk end", [(1.602,side*.707,1.183),
               (1.594,side*.746,1.233),(1.576,side*.820,1.261),(1.564,side*.828,1.326)],
               "trim", .0115)
        body = ((.765,1.319),(.772,1.435),(.796,1.456),(.868,1.452),
                (.884,1.428),(.878,1.306),(.849,1.292),(.782,1.303))
        rim = [(1.546, side*y, z) for y,z in round_corners(body,.016)]
        v.panel("Rounded rectangular molded mirror housing", [(1.599, y, z) for _,y,z in rim], "bumper")
        surround(v, "Soft graphite mirror shell sidewalls", rim,
                 [(1.599, side*(abs(y)-.010), 1.373+(z-1.373)*.91) for _,y,z in rim], colour="bumper")
        reflection = [(1.544,side*(.824+(abs(y)-.824)*.86),1.374+(z-1.374)*.875) for _,y,z in rim]
        surround(v, "Molded rubber mirror edge", reflection, rim, colour="trim")
        v.panel("Neutral silver mirror glass surface", reflection if side>0 else list(reversed(reflection)), "steel")


def scuttle(v):
    rows = [[face_on(NOSE, half * t, z, .009) for t in (-1., -.90, -.78, -.63, -.44, -.22,
                                                                0., .22, .44, .63, .78, .90, 1.)]
            for z, half in ((1.020, .578), (1.028, .613), (1.044, .640), (1.069, .653),
                            (1.093, .661), (1.115, .656), (1.136, .650), (1.140, .650))]
    grid(v, "Broad molded windshield scuttle", rows, "cowl")
    for side in (-1, 1):
        vents = [(y * side, z) for y, z in ((.493, 1.034), (.605, 1.042),
                                           (.636, 1.115), (.498, 1.115))]
        conformed_panel(v, "Scuttle outer ventilation pocket", vents,
                        lambda y, z: face_on(NOSE, y, z, .014), "grille_black")
        for n in range(4):
            z = 1.043 + n * .018
            v.tube("Outer scuttle louvre bar", [
                face_on(NOSE, side * y, z, .019)
                for y in (.505, .532, .559, .586 + n * .009)
            ], "grille", .0034)


def cargo_deck(v):
    """Net 2.140 x 1.430 x .300 m low-deck box, rear hardware from FleetVerse."""
    v.group = "Low-deck cargo body"
    rear, front = -1.900, .300
    floor = .640
    center = (rear + front) * .5
    v.box("Folded low-deck platform", (center, 0, floor - .035),
          (front - rear, 1.500, .070), "paint", .009)
    v.box("Steel bed wear sheet 2140 by 1430", (-.800, 0, floor + .001),
          (2.140, 1.430, .009), "steel", .004)
    for i in range(-6, 7):
        v.box("Pressed longitudinal floor rib", (-.800, i * .109, floor + .010),
              (2.109, .042, .012), "steel", .005)
    for side in (-1, 1):
        y = side * .7295
        v.box("Rolled-over dropside panel", (center, y, floor + .150),
              (front - rear, .029, .300), "paint", .006)
        for z in (.674, .707, .755, .850, .910):
            v.box("Long narrow stamped dropside ridge", (center, side * .746, z),
                  (2.071, .008, .019), "paint", .003)
        for x in (rear + .018, front - .020):
            v.box("Dropside folded corner rail", (x, y, .778), (.036, .032, .312), "paint", .008)
        for x in (-1.691, -1.218, -.583, -.132):
            v.tube("Black cargo rope cleat", [(x - .020, y, .938), (x - .019, side * .744, .947),
                                            (x + .015, side * .744, .947), (x + .022, y, .934)],
                   "grille", .003)
        for x in (-1.601, -.862, -.126):
            v.box("Concealed low-deck side hinge", (x, y + side * .006, .633),
                  (.092, .019, .047), "paint", .006)
    v.box("Mounted pressed front box header", (.286, 0, floor + .147),
          (.032, 1.490, .294), "paint", .008)
    for n in range(4):
        v.box("Headboard loaded-side stiffener rib", (.267, 0, .674 + n * .062),
              (.010, 1.413, .023), "paint", .006)
    v.box("Single rear tailgate", (-1.884, 0, .774), (.021, 1.481, .326), "paint", .007)
    for z in (.680, .715, .881, .915):
        v.box("Rear tailgate pressed rail", (-1.896, 0, z), (.007, 1.433, .012), "paint", .003)
    v.label("TATA", (-1.899, 0, .744), (-1, 0, 0), .078, "paint")
    v.box("Full-width red reflective rear tape", (-1.898, 0, .655), (.004, 1.386, .024), "red", .003)
    for side in (-1, 1):
        y = side * .668
        v.box("Black tailgate latching boss", (-1.888, y, .860), (.020, .042, .051), "grille", .005)
        v.tube("Side-hinged rear tailgate latch", [
            (-1.894, y - side * .100, .864), (-1.894, y, .865), (-1.889, side * .726, .859),
            (-1.856, side * .735, .845),
        ], "grille", .006)
    for y in (-.622, 0., .622):
        v.box("Three rear tailgate hinge pair plates", (-1.891, y, .610),
              (.015, .083, .030), "paint", .004)
        v.tube("Rear tailgate hinge pin", [(-1.8935, y - .045, .605), (-1.8935, y + .045, .605)],
               "steel", .0065)
    v.box("Pressed rear cross member below tailgate", (-1.811, 0., .552),
          (.087, 1.466, .112), "paint", .019)
    for y in (-.591, -.475, .475, .591):
        v.ring("Rear rail pressed fastener recess", (-1.856, y, .557),
               [(-.008, .017), (.001, .016)], "grille", axis="front", segments=18)
    for sign in (-1, 1):
        y = sign * .641
        v.box("Rear red-amber lamp case", (-1.792, y, .491),
              (.082, .207, .097), "grille", .012)
        for off, finish, width in ((-.024, "red", .128), (.065, "orange", .042)):
            v.box("Separate rear prismatic light segment", (-1.840, y + sign * off, .492),
                  (.016, width, .069), finish, .009)
        for offset in (-.071, -.041, -.011, .015, .046, .065):
            v.box("Raised rear lamp lens prismatic rib", (-1.849, y + sign * offset, .493),
                  (.003, .0035, .052), "red" if offset < .046 else "orange", .001)
        v.box("Rear panel apron behind each tail lamp", (-1.757, y, .345),
              (.015, .213, .233), "bumper", .013)
    v.box("Rear offset reverse lamp housing", (-1.851, -.306, .553),
          (.021, .099, .051), "grille", .010)
    v.box("Separate driver's-left reverse lens", (-1.864, -.306, .553),
          (.015, .074, .036), "clear", .006)
    plate_at(v, "MH 02 AB 4106", (-1.841, 0., .529), -1)

    spare = [(z, radius) for z, radius in ((.174, .183), (.173, .247), (.186, .276), (.205, .292),
             (.244, .292), (.267, .279), (.277, .251), (.277, .175), (.174, .175))]
    rows = [[(-1.521 + radius * math.cos(i * math.tau / 52),
              radius * math.sin(i * math.tau / 52), z) for i in range(53)] for z, radius in spare]
    grid(v, "Visible horizontal spare under the rear bed", rows, "tire")
    for side in (-1, 1):
        v.tube("Steel rear spare carrier rung", [(-1.779, side * .228, .316),
                                                (-1.788, side * .230, .177),
                                                (-1.552, side * .201, .161),
                                                (-1.299, side * .192, .176)],
               "steel", .009)
    v.box("Round rear bumper crossbar", (-1.706, 0., .400),
          (.074, 1.172, .065), "paint", .026)
    v.group = "Bodywork"


def digital_cluster(v, x, y, z, *, truck):
    v.box("Molded digital instrument hood", (x + .013, y, z + .014),
          (.101, .258, .120), "plastic", .041, tilt=.12)
    v.box("Black digital meter bezel", (x - .040, y, z + .003),
          (.014, .229, .088), "grille", .019)
    v.box("Red LED speed display", (x - .049, y + .028, z + .012),
          (.004, .102, .052), "grille_black", .004)
    v.label("0", (x - .053, y + .036, z + .015), (-1, 0, 0), .038, "led")
    v.label("km/h", (x - .053, y - .018, z + .003), (-1, 0, 0), .010, "ink")
    v.box("LCD trip and odometer display", (x - .048, y - .033, z - .028),
          (.004, .129, .021), "cluster_lcd", .003)
    v.label("TRIP A   0.0", (x - .051, y - .033, z - .027), (-1, 0, 0), .011, "ink")
    for i in range(7):
        v.box("Digital cluster pictogram telltale", (x - .050, y + (i - 3) * .025, z + .045),
              (.003, .008, .005), "led" if i in (1, 5) else "ink", .001)


def pressed_wheel(v, name, x, y):
    v.group = name
    radius, half = v.radius, .071
    side = math.copysign(1., y)
    z = radius
    profile = [(-half, radius * .57), (-half, radius * .75), (-.066, radius * .88),
               (-.052, radius * .976), (-.035, radius), (.035, radius), (.052, radius * .976),
               (.066, radius * .88), (half, radius * .75), (half, radius * .57)]
    rubber = [[(x + r * math.cos(i * math.tau / 64), y + dy, z + r * math.sin(i * math.tau / 64))
               for i in range(65)] for dy, r in profile + profile[:1]]
    grid(v, "145 R12 LT radial rubber with open bead seats", rubber, "tire")
    v._tire_sipes((x, y, z), radius, half * 2)
    v.ring("Brake visible through the rim apertures", (x, y + side * .032, z),
           [(-.008, .152), (.008, .152)], "grille", segments=52)
    # Each pierced slot is cut in the stamped, conical disc, leaving the brake behind.
    radii = ((.047, .052), (.073, .043), (.094, .045), (.109, .047),
             (.126, .052), (.142, .059), (.154, .068), (.167, .073), (.172, .071))
    count = 72
    coords = [(x + r * math.cos(i * math.tau / count), y + side * dy, z + r * math.sin(i * math.tau / count))
              for r, dy in radii for i in range(count)]
    faces = []
    for step in range(len(radii) - 1):
        for i in range(count):
            if step in (2, 3) and i % 12 in range(3, 8):
                continue
            following = (i + 1) % count
            indices = (step * count + i, (step + 1) * count + i,
                       (step + 1) * count + following, step * count + following)
            faces.append(indices if side < 0 else tuple(reversed(indices)))
    v.mesh("Black pressed steel rim with six open ventilation slots", coords, faces, "wheel_steel", smooth=True)
    v.ring("Stamped steel central hub cup", (x, y + side * .051, z),
           [(-.014, .053), (.008, .052), (.019, .039)], "wheel_steel", segments=40)
    for i in range(4):
        phi = i * math.tau / 4 + .22
        v.ring("Four fixings on the 12-inch steel wheel",
               (x + .051 * math.cos(phi), y + side * .065, z + .051 * math.sin(phi)),
               [(-.005, .008), (.005, .007)], "steel", segments=8)
    v.ring("Visible metal rim valve stem", (x + .130, y + side * .064, z + .02),
           [(-.004, .005), (.009, .003)], "steel", segments=12)
    v.group = "Bodywork"


def build_ace():
    v = Vehicle((.67, .56, .405))
    v.radius = .292
    v.finish["door_gap"] = material("Recessed warm grey shut line", (.127, .109, .085, 1), .68)
    v.finish["lamp_bright"] = material("Natural silver headlamp reflector", (.77, .82, .83, 1), .19, .67)
    v.finish["lamp_lens"] = material("Clear prismatic silver headlamp", (.59, .67, .71, 1), .24, .41)
    v.finish["optic_cover"] = material("Transparent headlamp polycarbonate cover", (.71, .78, .82, .19), .11)
    v.finish["grille"] = material("Dark grille and underbody inserts", (.024, .029, .034, 1), .63)
    v.finish["grille_black"] = material("Deep dark grille aperture", (.009, .012, .015, 1), .72)
    v.finish["gold_badge"] = material("Gold cast hood badge", (.56, .400, .118, 1), .27, .68)
    v.finish["cowl"] = material("Graphite windshield scuttle", (.037, .046, .060, 1), .54)
    v.finish["led"] = material("Red LED speedometer figures", (.82, .079, .017, 1), .34)
    v.finish["cluster_lcd"] = material("Digital trip display", (.091, .123, .126, 1), .42)
    v.finish["wheel_steel"] = material("Dark grey painted commercial wheel steel", (.052, .059, .065, 1), .39, .42)
    for i, key, amount, scale in ((1, "paint", .033, 3.), (2, "bumper", .16, 8.),
                                   (3, "cloth", .28, 8.), (4, "insert", .30, 8.),
                                   (5, "floor", .25, 8.)):
        press_texture(v.finish[key], i, amount, scale)

    cab_doors(v)
    front_skin(v, BUMPER, "Wrapped mould-grain truck bumper", "bumper")
    front_skin(v, NOSE, "Stamped cab nose and integrated lamp seats", "paint")
    nose_returns(v)
    front_lights(v)
    nose_hardware(v)
    glass = windshield(v, "Ace broad windscreen", 1.789, .650, 1.144, 1.357, .598, 1.757)
    face_window(v, "Cab windscreen", glass, .060, .034, .031,
                roof_join=(1.332, .665, 1.779, .040),
                pillar=((1.776, .689, 1.144), (1.332, .665, 1.779)))
    scuttle(v)
    wiper_fit(v)
    cap(v, "Rounded steel cab roof", [(.465, .653, 1.750, .021), (.510, .666, 1.782, .043),
                                    (.648, .673, 1.791, .054), (1.076, .675, 1.790, .055),
                                    (1.254, .668, 1.779, .050), (1.332, .665, 1.779, .040)])
    cap(v, "Cab fabric headliner", [(.490, .609, 1.748, .027), (.675, .624, 1.768, .032),
                                   (1.311, .620, 1.746, .031)], "liner")
    side_glazing(v)
    v.group = "Door mirrors"
    door_mirrors(v)
    cargo_deck(v)
    for side in (-1, 1):
        y = side * .584
        v.box("Truck chassis channel", (-.151, y * .63, .325), (3.05, .083, .115), "steel", .017)
        v.box("Cargo platform cross member", (-.814, y * .91, .491), (.12, .078, .119), "bumper", .012)
        fender = [[(REAR_AXLE + .354 * math.cos(phi), side * width, .302 + .318 * math.sin(phi))
                   for width in (.580, .685, .748)] for phi in [i * math.pi / 20 for i in range(21)]]
        grid(v, "Pressed curved black rear mudguard", fender, "bumper", reverse=side > 0)
        v.box("Rear mud flap", (REAR_AXLE - .382, y, .369), (.044, .241, .292), "tire", .019, tilt=-.10)
    v.box("Underbed fuel tank", (-.399, -.518, .412), (.541, .272, .23), "steel", .059)
    v.box("Sealed commercial battery box", (-.21, .492, .376), (.445, .292, .217), "bumper", .042)
    v.tube("Underbed exhaust piping", [(.343, .200, .324), (-.584, .200, .272), (-1.496, .311, .270),
                                       (-1.609, .531, .235)], "steel", .028)
    for x, row, width in [(FRONT_AXLE, "Front", .65), (REAR_AXLE, "Rear", .66)]:
        v.tube(row + " axle tube", [(x, -.636, v.radius), (x, .636, v.radius)], "steel", .034)
        for side, label in [(-1, "Left"), (1, "Right")]:
            pressed_wheel(v, "Wheel" + row + label, x, side * width)
    anchors = ((.92, .35, .80), (1.37, .35, 1.10), .19, 37, (1.61, .35, .55))
    cabin(v, *anchors, truck=True, half_width=.720, truck_front_axle=FRONT_AXLE,
          truck_cab_back=.454, instrument_panel=digital_cluster)
    return v, anchors
