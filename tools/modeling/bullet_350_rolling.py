"""Original Royal Enfield Bullet 350 UCE wheels and steering assembly."""

from math import acos, atan2, cos, hypot, pi, radians, sin, tau

from mathutils import Matrix, Vector

from bullet_350_body import spline


FRONT = (.6975, 0, .325)
REAR = (-.6975, 0, .325)
Y_AXIS = (0, 1, 0)
FORK = "Fork"
NACELLE_SHIFT = Vector((-.052, 0, -.052))
SPEEDOMETER = Vector((.379, 0, 1.070))
SPEEDOMETER_UP = Vector((cos(radians(14)), 0, sin(radians(14))))
SPEEDOMETER_NORMAL = Vector((0, -1, 0)).cross(SPEEDOMETER_UP)
SPEEDOMETER_NEEDLE = "SpeedometerNeedle"
SPEEDOMETER_MAX_KPH = 160.0
SPEEDOMETER_START_DEGREES = 188.0
SPEEDOMETER_SWEEP_DEGREES = 211.0
ODOMETER_NUMERALS = "OdometerNumerals"
ODOMETER_ROW = .0101
ODOMETER_DIGIT_SPACING = .00478
ODOMETER_GLYPH_HEIGHT = .0046
ODOMETER_DISPLAY = SPEEDOMETER + ODOMETER_ROW * SPEEDOMETER_UP + .0010 * SPEEDOMETER_NORMAL
FUEL_LAMP_MATERIAL = "BulletFuelWarning"
IGNITION_SWITCH = Vector((.340, .066, 1.052))
WARNING_INSTRUMENT = Vector((.343, -.064, 1.053))
BEAM_ORIGIN = Vector((.531, 0, 1.012)) + NACELLE_SHIFT
FRONT_INDICATOR_STEM = (.437, .102, .817)


def grip_endpoints(side):
    return Vector((.184, side * .280, 1.082)), Vector((.092, side * .396, 1.067))


def switch_pod(side):
    return (.197, side * .264, 1.084)


BRAKE_MASTER = (.222, -.237, 1.093)
CLUTCH_FERRULE = (.221, .255, 1.082)


def wheel_point(center, radius, lateral, angle):
    return center[0] + radius * cos(angle), lateral, center[2] + radius * sin(angle)


def indexed_arc(profile, center, steps, start=0.0, stop=tau, closed=True):
    count = steps if closed else steps + 1
    vertices = [
        wheel_point(center, radius, side, start + (stop - start) * index / steps)
        for index in range(count)
        for radius, side in profile
    ]
    size = len(profile)
    faces = []
    for index in range(steps):
        before, after = index * size, ((index + 1) % count) * size
        for side in range(size):
            next_side = (side + 1) % size
            faces.append((before + side, before + next_side, after + next_side, after + side))
    if not closed:
        faces.append(tuple(reversed(range(size))))
        faces.append(tuple(range(len(vertices) - size, len(vertices))))
    return vertices, faces


def lathe(api, name, center, profile, material, group, steps=160):
    vertices, faces = indexed_arc(profile, center, steps)
    return api.mesh(name, vertices, faces, material, group)


def rods(api, name, lines, material, group, sides=8):
    vertices, faces = [], []
    for start, finish, thickness in lines:
        start, finish = Vector(start), Vector(finish)
        axis = (finish - start).normalized()
        normal = axis.cross(Vector((0, 0, 1)))
        if normal.length < .05:
            normal = axis.cross(Vector(Y_AXIS))
        normal.normalize()
        lateral = axis.cross(normal)
        base = len(vertices)
        for end in (start, finish):
            vertices.extend(tuple(end + thickness * (cos(theta) * normal + sin(theta) * lateral))
                            for theta in (tau * i / sides for i in range(sides)))
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((base + i, base + j, base + sides + j, base + sides + i))
        faces.append(tuple(base + i for i in range(sides - 1, -1, -1)))
        faces.append(tuple(base + sides + i for i in range(sides)))
    return api.mesh(name, vertices, faces, material, group)


def road_tire(api, center, group):
    # 19-inch bead, 3.25-inch nominal width and an 81 mm loaded crown.
    # Circumferential deflection cuts the grooves in the tread itself.
    section = (
        (.236, -.022), (.2413, -.024), (.251, -.031), (.267, -.038),
        (.283, -.0413), (.297, -.0407), (.309, -.036), (.317, -.030),
        (.322, -.020), (.3242, -.010), (.325, 0),
        (.3242, .010), (.322, .020), (.317, .030), (.309, .036),
        (.297, .0407), (.283, .0413), (.267, .038), (.251, .031),
        (.2413, .024), (.236, .022),
    )
    count = len(section)
    steps = 560
    vertices, faces = [], []
    for index in range(steps):
        angle = tau * index / steps
        for radius, side in section:
            crown = max(0.0, min(1.0, (radius - .304) / .014))
            zigzag = abs(abs(side) - (.006 + .0028 * sin(angle * 42)))
            center_cut = max(0.0, 1 - zigzag / .0025) * .001
            phase = angle * 56 / tau - abs(side) * 19.0 + (.41 if side < 0 else 0.0)
            splay = min(phase % 1, 1 - phase % 1)
            branch = max(0.0, 1 - splay / .12) * (.0026 if abs(side) > .008 else .0003)
            vertices.append(wheel_point(center, radius - crown * max(center_cut, branch), side, angle))
        for side in range(count):
            following = (side + 1) % count
            before, after = index * count, ((index + 1) % steps) * count
            faces.append((before + side, before + following, after + following, after + side))
    api.mesh(f"{group} molded chevron tread and sidewall", vertices, faces, "rubber", group)
    for sign in (-1, 1):
        for radius, y, thickness in ((.261, .037, .0007), (.291, .0410, .0007)):
            api.torus(f"{group} raised sidewall molding", (center[0], sign * y, center[2]),
                      radius, thickness, "rubber", axis=Y_AXIS, group=group, steps=140, sides=8)


def rim_and_spokes(api, center, group, rear):
    def shaft(name, y0, y1, radius, finish, sides=48):
        return api.cylinder(name, (center[0], y0, center[2]), (center[0], y1, center[2]),
                            radius, finish, sides=sides, group=group)

    road_tire(api, center, group)
    rim = (
        (.233, -.027), (.239, -.027), (.244, -.025), (.244, -.023), (.240, -.021),
        (.229, -.017), (.225, -.010), (.225, .010), (.229, .017), (.240, .021),
        (.244, .023), (.244, .025), (.239, .027), (.233, .027), (.226, .020),
        (.219, .011), (.219, -.011), (.226, -.020),
    )
    lathe(api, f"{group} rolled 19-inch chrome rim", center, rim, "chrome", group)
    for sign in (-1, 1):
        api.torus(f"{group} rim edge reflection band", (center[0], sign * .026, center[2]),
                  .237, .0007, "chrome", axis=Y_AXIS, group=group, sides=8)
    shaft(f"{group} turned hub barrel", -.048, .050, .048 if rear else .039, "alloy")
    spoke, nipple = [], []
    flange = .061 if rear else .056
    spoke_finish = api.material("spoke_zinc", (.39, .42, .44), .82, .29)
    nipple_finish = api.material("spoke_nipple", (.47, .38, .25), .76, .37)
    for sign in (-1, 1):
        shaft(f"{group} cast spoke flange", sign * .032, sign * .046, flange, "alloy")
        for index in range(18):
            direction = -1 if (index % 2 == 0) else 1
            theta = tau * (index + (.50 if sign > 0 else 0)) / 18
            root = wheel_point(center, flange - .002, sign * (.041 + direction * .003), theta)
            outer = wheel_point(center, .220, sign * .009, theta + direction * .42)
            cap = Vector(outer).lerp(Vector(root), .045)
            spoke.append((root, cap, .00165))
            nipple.append((cap, outer, .0031))
    rods(api, f"{group} 36 cross-laced zinc spokes", spoke, spoke_finish, group)
    rods(api, f"{group} individual rim nipples", nipple, nipple_finish, group)
    angle = 1.15
    stem = wheel_point(center, .223, 0, angle)
    tail = wheel_point(center, .210, .004, angle)
    cap = wheel_point(center, .205, .005, angle)
    api.cylinder(f"{group} fitted valve stem", stem, tail, .004, "rubber", sides=16, group=group)
    api.cylinder(f"{group} valve cap", tail, cap, .0033, "black", sides=16, group=group)
    for sign in (-1, 1):
        shaft(f"{group} bearing spacer", sign * .046, sign * .074, .014, "steel", sides=24)


def windowed_ring(api, name, center, outer, inner, y, thickness, hole_rows, group, material,
                  steps=288, bands=18):
    # Use a sampled annular plate and bridge every exposed opening edge. Both
    # the drilled rotor and the ABS cage therefore retain visible cut-through holes.
    cells = set()
    for i in range(steps):
        angle = tau * (i + .5) / steps
        for band in range(bands):
            radius = inner + (outer - inner) * (band + .5) / bands
            for count, row_radius, halfwidth, halfdepth, phase in hole_rows:
                angular_offset = (((angle - phase) * count / tau + .5) % 1 - .5) * tau / count
                delta_tangent = angular_offset * row_radius
                if hypot(delta_tangent / halfwidth, (radius - row_radius) / halfdepth) < 1:
                    break
            else:
                cells.add((i, band))
    vertices, faces = [], []
    ring_size = bands + 1
    layer_size = steps * ring_size
    for side in (-1, 1):
        for i in range(steps):
            theta = tau * i / steps
            for band in range(ring_size):
                radius = inner + (outer - inner) * band / bands
                vertices.append(wheel_point(center, radius, y + side * thickness / 2, theta))
    for i, band in sorted(cells):
        next_i = (i + 1) % steps
        a, b = i * ring_size + band, next_i * ring_size + band
        corners = (a, b, b + 1, a + 1)
        faces.append(corners)
        faces.append(tuple(k + layer_size for k in reversed(corners)))
        adjacent = ((i, band - 1), (next_i, band), (i, band + 1), ((i - 1) % steps, band))
        for edge, neighbor in enumerate(adjacent):
            if neighbor in cells:
                continue
            v1, v2 = corners[edge], corners[(edge + 1) % 4]
            faces.append((v2, v1, v1 + layer_size, v2 + layer_size))
    return api.mesh(name, vertices, faces, material, group, smooth=False)


def front_brake(api):
    group = "FrontWheel"
    turned_steel = api.material("brake_sweep", (.35, .36, .37), .84, .37)
    windowed_ring(api, "280 mm front brake disc with radial cross-drilling", FRONT,
                  .140, .101, .064, .0049,
                  ((24, .113, .0031, .0032, 0), (24, .121, .0031, .0032, .032),
                   (24, .130, .0031, .0032, .064)), group, turned_steel)
    windowed_ring(api, "Slotted ABS tone ring", FRONT, .087, .067, .069, .0019,
                  ((48, .079, .0022, .0038, .01),), group, "iron", bands=12)
    api.cylinder("Front hub rotor mounting flange", (.6975, .042, .325),
                 (.6975, .065, .325), .063, "alloy", 64, .001, group)
    for index in range(6):
        theta = tau * index / 6
        a = wheel_point(FRONT, .054, .064, theta + .13)
        b = wheel_point(FRONT, .107, .064, theta + .13)
        center = (Vector(a) + Vector(b)) / 2
        api.box("Front rotor cast carrier spoke", center, (.059, .005, .017), "iron",
                bevel=.002, group=group, rotation=(0, -theta - .13, 0))
        x, _, z = wheel_point(FRONT, .061, .070, theta + .13)
        api.cylinder("Rotor mounting fastener", (x, .067, z), (x, .075, z), .005,
                     "steel", sides=6, bevel=.0006, group=group)
        x, _, z = wheel_point(FRONT, .067, .066, theta + .13)
        api.cylinder("ABS tone ring rotor carrier boss", (x, .063, z), (x, .071, z),
                     .0045, "iron", 16, .0004, group)
    for radius in (.136, .138):
        api.torus("Turned brake surface witness line", (FRONT[0], .0664, FRONT[2]),
                  radius, .00014, "steel", axis=Y_AXIS, group=group, steps=144, sides=6)


def rear_brake(api):
    group = "RearWheel"
    api.cylinder("153 mm left rear cast brake drum", (-.6975, .036, .325),
                 (-.6975, .066, .325), .0765, "iron", group=group)
    api.torus("Rear drum outer turned lip", (-.6975, .064, .325),
              .074, .0025, "alloy", axis=Y_AXIS, group=group)
    drive_sprocket(api, "Rear final-drive toothed sprocket", REAR, .100, 38, group)


def drive_sprocket(api, name, center, pitch_radius, teeth, group):
    sprocket = []
    steps = 4 * teeth
    for i in range(steps):
        r = pitch_radius + (.002 if i % 4 in (1, 2) else -.004)
        sprocket.append(wheel_point(center, r, .066, tau * i / steps))
    vertices = sprocket + [(x, .073, z) for x, _, z in sprocket]
    faces = [(i, (i + 1) % steps, (i + 1) % steps + steps, i + steps) for i in range(steps)]
    faces.extend((tuple(reversed(range(steps))), tuple(range(steps, steps * 2))))
    api.mesh(name, vertices, faces, "iron", group, smooth=False)


def primary_chain(api):
    # Exterior tangent path wrapped around the two pitch circles. Batch the
    # plate links as one solid mesh and their transverse pins as another.
    drive = (-.205, .070, .330)
    lane = .070
    dx, dz = drive[0] - REAR[0], drive[2] - REAR[2]
    radius_rear, radius_front = .100, .044
    api.cylinder("Gearbox final-drive output shaft", (-.205, .049, .330),
                 (-.205, .079, .330), .017, "steel", 32)
    drive_sprocket(api, "Gearbox countershaft drive sprocket", drive, radius_front, 15, "Body")
    turn = atan2(dz, dx)
    normal = acos((radius_rear - radius_front) / hypot(dx, dz))
    upper, lower = turn + normal, turn - normal
    left_arc = [Vector(wheel_point(REAR, radius_rear, lane,
                                 upper + (lower + tau - upper) * j / 96)) for j in range(97)]
    right_arc = [Vector(wheel_point(drive, radius_front, lane,
                                  lower + (upper - lower) * j / 48)) for j in range(49)]
    path = left_arc + right_arc + left_arc[:1]
    lengths = [0.0]
    for first, second in zip(path, path[1:]):
        lengths.append(lengths[-1] + (second - first).length)
    bites = []
    cursor = 0
    count = 100
    for index in range(count):
        at = lengths[-1] * index / count
        while lengths[cursor + 1] < at:
            cursor += 1
        progress = (at - lengths[cursor]) / (lengths[cursor + 1] - lengths[cursor])
        bites.append(path[cursor].lerp(path[cursor + 1], progress))
    vertices, faces, pins = [], [], []
    for index, start in enumerate(bites):
        finish = bites[(index + 1) % count]
        delta = finish - start
        direction = delta.normalized()
        vertical = Vector((-direction.z, 0, direction.x))
        link = ((-.0014, -.0030), (.001, -.0054), (delta.length - .001, -.0054),
                (delta.length + .0014, -.0030), (delta.length + .0014, .0030),
                (delta.length - .001, .0054), (.001, .0054), (-.0014, .0030))
        for sign in (-1, 1):
            origin = len(vertices)
            shoulder = sign * (.0081 if index % 2 else .0061)
            for face_side in (shoulder - .0008, shoulder + .0008):
                vertices.extend(tuple(start + t * direction + w * vertical + Vector((0, face_side, 0)))
                                for t, w in link)
            for i in range(8):
                j = (i + 1) % 8
                faces.append((origin + i, origin + j, origin + j + 8, origin + i + 8))
            faces.append(tuple(origin + i for i in range(7, -1, -1)))
            faces.append(tuple(origin + 8 + i for i in range(8)))
        pins.append((start - Vector((0, .0102, 0)), start + Vector((0, .0102, 0)), .0031))
    chain = api.material("oiled_chain", (.097, .105, .110), .70, .46)
    api.mesh("Final drive articulated plate profile", vertices, faces, chain, smooth=False)
    rods(api, "Final drive pins and rollers", pins, "iron", "Body", sides=8)
    for name, loc, size in (
        ("Press-formed chain cover top", (-.486, .070, .421), (.421, .040, .008)),
        ("Chain cover rolled outside face", (-.486, .088, .4114), (.419, .006, .022)),
    ):
        api.box(name, loc, size, "paint", bevel=.003, rotation=(0, .109, 0))
    for x in (-.670, -.348):
        top = .421 - .109 * (x + .486)
        api.tube("Chain cover mounting tab", ((x, .086, .328), (x, .094, top - .014)),
                 .0042, "frame", sides=8)
        api.cylinder("Chain cover mounting screw", (x, .093, top - .013),
                     (x, .100, top - .013), .0047, "steel", sides=6)


def front_mudguard(api):
    profile = (
        (.341, -.054), (.347, -.053), (.355, -.044), (.362, -.028),
        (.365, 0), (.362, .028), (.355, .044), (.347, .053),
        (.341, .054), (.342, .047), (.350, .036), (.358, .023),
        (.361, 0), (.358, -.023), (.350, -.036), (.342, -.047),
    )
    start, stop = .90, 3.59
    vertices, faces = indexed_arc(profile, FRONT, 132, start, stop, closed=False)
    api.mesh("Deep pressed steel front mudguard", vertices, faces, "paint", FORK)
    for sign in (-1, 1):
        edge = [wheel_point(FRONT, .345, sign * .0535, start + (stop - start) * i / 132)
                for i in range(133)]
        api.tube("Formed front mudguard rolled edge", edge, .002, "paint", FORK)
        stay_foot = (.682, sign * .116, .351)
        api.box("Front mudguard stay tab at the slider", (.679, sign * .109, .353),
                (.042, .022, .032), "alloy", .005, group=FORK)
        api.cylinder("Front mudguard stay lower shoulder screw", (.682, sign * .106, .351),
                     (.682, sign * .122, .351), .0066, "steel", 18, .0007, group=FORK)
        for angle in (1.08, 3.18):
            anchor = wheel_point(FRONT, .348, sign * .055, angle)
            api.tube("Painted front mudguard side stay",
                     (stay_foot, (.680, sign * .104, .408), anchor),
                     .0041, "frame", FORK)
            api.cylinder("Front mudguard domed stay pin", anchor,
                         (anchor[0], sign * .059, anchor[2]), .005, "chrome",
                         sides=18, bevel=.0006, group=FORK)


def forks_and_caliper(api):
    api.cylinder("Front through axle spindle", (.6975, -.113, .325),
                 (.6975, .113, .325), .0095, "steel", 40, .0006, FORK)
    for sign in (-1, 1):
        y = sign * .094
        api.cylinder("35 mm polished fork stanchion", (.564, y, .574), (.365, y, .932),
                     .0175, "chrome", group=FORK)
        api.cylinder("Turned telescopic fork slider", (.687, y, .337), (.562, y, .565),
                     .028, "alloy", group=FORK)
        api.cylinder("Fork slider dust seal collar", (.570, y, .549), (.551, y, .581),
                     .027, "black", group=FORK)
        api.cylinder("Painted nacelle fork shroud", (.482, y, .719), (.362, y, .938),
                     .031, "paint", group=FORK)
        api.cylinder("Fork bottom axle casting", (.6975, y - .019, .325), (.6975, y + .019, .325),
                     .027, "alloy", group=FORK)
        api.cylinder("Axle hex nut", (.6975, y, .325), (.6975, y + sign * .028, .325),
                     .014, "chrome", sides=6, bevel=.0009, group=FORK)
        api.cylinder("Fork top nut", (.363, y, .925), (.355, y, .945),
                     .020, "chrome", sides=6, group=FORK)
        label = "Left" if sign > 0 else "Right"
        api.box(f"{label} fork reflector saddle", (.624, sign * .119, .452),
                (.021, .010, .069), "black", .004, group=FORK, rotation=(0, -.50, 0))
        api.box(f"{label} rectangular amber fork reflector", (.624, sign * .125, .452),
                (.016, .006, .060), "amber", .0025, group=FORK, rotation=(0, -.50, 0))
    api.box("Lower cast triple clamp", (.497, 0, .718), (.068, .227, .035), "paint",
            bevel=.011, group=FORK, rotation=(0, .52, 0))
    api.box("Upper polished triple clamp", (.360, 0, .941), (.077, .226, .025), "alloy",
            bevel=.010, group=FORK, rotation=(0, .36, 0))
    caliper = api.material("caliper_cast", (.055, .059, .061), .47, .52)
    api.box("Front caliper outer piston jaw", (.595, .089, .414),
            (.069, .036, .048), caliper, bevel=.006, group=FORK, rotation=(0, -.74, 0))
    api.box("Front caliper inner pad jaw", (.595, .048, .414),
            (.069, .018, .047), caliper, bevel=.004, group=FORK, rotation=(0, -.74, 0))
    api.box("Caliper bridge above the rotor rim", (.575, .071, .436),
            (.072, .060, .018), caliper, bevel=.004, group=FORK, rotation=(0, -.74, 0))
    for name, y, width in (("inboard", .0588, .0042), ("outboard", .0690, .0040)):
        api.box(f"Front brake {name} pad", (.604, y, .407), (.052, width, .023),
                "iron", bevel=.0007, group=FORK, rotation=(0, -.74, 0))
    for x, z in ((.580, .400), (.612, .422)):
        api.cylinder("Cast front caliper piston cap", (x, .096, z), (x, .111, z), .015,
                     caliper, bevel=.0015, group=FORK)
        api.cylinder("Caliper flush hex bolt", (x, .111, z), (x, .116, z), .006,
                     "steel", sides=6, bevel=.0007, group=FORK)
    for x, z in ((.638, .390), (.616, .431)):
        api.box("Slider to caliper cast mounting lug", (x, .098, z),
                (.050, .018, .019), "alloy", bevel=.004, group=FORK, rotation=(0, -.42, 0))
        api.cylinder("Caliper bracket shoulder screw", (x - .016, .092, z),
                     (x - .016, .113, z), .0064, "steel", sides=12, group=FORK)
    api.box("Front ABS pickup", (.643, .080, .381), (.013, .017, .014), "black",
            bevel=.003, group=FORK)


def lens(api, name, x, y, z, radius, depth, material, ribs=0):
    # The shallow convex shape carries subtle vertical prisms like the halogen lens.
    rings, perimeter = 20, 144
    vertices = [(x + depth, y, z)]
    for ring in range(1, rings + 1):
        radial = ring / rings
        for index in range(perimeter):
            theta = tau * index / perimeter
            across, height = radial * cos(theta), radial * sin(theta)
            prism = .0010 * (cos(across * ribs * pi) ** 12) if ribs else 0.0
            vertices.append((x + (depth + prism) * (1 - radial * radial),
                             y + radius * across, z + radius * height))
    faces = [(0, 1 + i, 1 + (i + 1) % perimeter) for i in range(perimeter)]
    for ring in range(rings - 1):
        a, b = 1 + ring * perimeter, 1 + (ring + 1) * perimeter
        faces.extend((a + i, b + i, b + (i + 1) % perimeter, a + (i + 1) % perimeter)
                     for i in range(perimeter))
    faces.append(tuple(reversed(range(len(vertices) - perimeter, len(vertices)))))
    return api.mesh(name, vertices, faces, material, FORK)


def front_lamps(api):
    original_parts = set(api.groups[FORK].objects)
    face = api.material("lamp_prismatic", (.57, .61, .62), .42, .21)
    through_x = (1, 0, 0)
    api.sphere("Painted Bullet casquette and headlamp shell", (.407, 0, 1.011),
               (.111, .105, .100), "paint", FORK, segments=80, rings=48)
    api.cylinder("Halogen headlamp bright pressed ring", (.474, 0, 1.012), (.512, 0, 1.012),
                 .0915, "chrome", sides=96, bevel=.003, group=FORK)
    api.torus("Halogen lamp perimeter rolled lip", (.517, 0, 1.012), .086, .004,
              "chrome", axis=through_x, group=FORK)
    lens(api, "Molded fluted HSI optical face", .514, 0, 1.012, .084, .012, face, ribs=49)
    lenses = ((-.089, "Right"), (.089, "Left"))
    for y, label in lenses:
        api.sphere(f"{label} pilot lamp painted wing casting", (.441, y, 1.055),
                   (.070, .022, .025), "paint", FORK)
        api.torus(f"{label} pilot light chrome surround", (.500, y, 1.052), .012, .0025,
                  "chrome", axis=through_x, group=FORK, steps=56)
        lens(api, f"{label} clear pilot lamp bulb optic", .499, y, 1.052, .010, .002, face, ribs=9)
    api.box("Front number plate pressed carrier", (.486, 0, .911), (.011, .235, .056),
            "frame", bevel=.005, group=FORK)
    api.box("Front white registration plate", (.493, 0, .911), (.005, .227, .049),
            "white", bevel=.0027, group=FORK)
    plate_basis = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))
    api.letters("Front Mumbai registration", "MH 02  •  B 350", (.496, 0, .912), .020,
                "black", plate_basis, group=FORK, depth=.00022)
    for y in (-.097, .097):
        api.cylinder("Front plate flush fastener", (.495, y, .911), (.498, y, .911),
                     .0031, "steel", sides=16, bevel=.0004, group=FORK)
    for item in api.groups[FORK].objects:
        if item not in original_parts:
            item.location += NACELLE_SHIFT
    stem_x, stem_y, stem_z = FRONT_INDICATOR_STEM
    for side, label in ((1, "Left"), (-1, "Right")):
        api.box(f"{label} front indicator shroud bracket", (.434, side * .100, .820),
                (.029, .030, .025), "frame", bevel=.0045, group=FORK)
        api.cylinder(f"{label} indicator metal stalk", (stem_x, side * stem_y, stem_z),
                     (.455, side * .195, .814), .0065, "chrome", group=FORK)
        api.sphere(f"{label} front indicator chrome cup", (.468, side * .195, .814),
                   (.033, .027, .027), "chrome", FORK)
        api.torus(f"{label} front indicator lens gasket", (.489, side * .195, .814),
                  .023, .0023, "black", axis=through_x, group=FORK, steps=56)
        lens(api, f"{label} front indicator amber fluted lens",
             .491, side * .195, .814, .0225, .005, "amber", ribs=25)


def dashboard(api):
    face = api.material("instrument_charcoal", (.026, .028, .031), .04, .46)
    marker = api.material("instrument_ink", (.82, .83, .81), .0, .5)
    red_ink = api.material("instrument_red_ink", (.51, .019, .022), .0, .58)
    fuel_lens = api.material("fuel_lamp", (.30, .092, .008), .08, .24)
    fuel_lens.name = FUEL_LAMP_MATERIAL
    right = Vector((0, -1, 0))
    up, normal = SPEEDOMETER_UP, SPEEDOMETER_NORMAL
    basis = Matrix((right, up, normal)).transposed()
    rotation = basis.to_euler()

    def position(u=0, v=0, depth=0, center=SPEEDOMETER):
        return center + u * right + v * up + depth * normal

    def print_text(name, value, u, v, size, ink=marker, depth=.00015, center=SPEEDOMETER, group=FORK):
        api.letters(name, value, position(u, v, depth, center), size, ink, basis, group,
                    depth=.00001)

    # The instrument can sits in the shell. Only the pressed black shoulder
    # and rolled chrome bezel rise above the original casquette.
    api.cylinder("Recessed speedometer can", position(depth=-.044), position(depth=-.011),
                 .0395, "iron", sides=80, bevel=.001, group=FORK)
    api.cylinder("Pressed speedometer shoulder", position(depth=-.023), position(depth=-.0017),
                 .044, "paint", sides=96, bevel=.004, group=FORK)
    api.cylinder("Charcoal analog speedometer dial", position(depth=-.001), position(),
                 .0396, face, sides=96, bevel=.0002, group=FORK)
    api.torus("Rolled speedometer chrome bezel", position(depth=.0014), .0411, .00165,
              "chrome", axis=normal, group=FORK)
    api.torus("Speedometer glass gasket", position(depth=.001), .0391, .00068,
              "black", axis=normal, group=FORK)
    api.torus("Printed speed scale inner rule", position(depth=.00011), .0255, .00027,
              marker, axis=normal, group=FORK)

    graduations = []
    for step in range(33):
        angle = radians(SPEEDOMETER_START_DEGREES - SPEEDOMETER_SWEEP_DEGREES * step / 32)
        u, v = cos(angle), sin(angle)
        major = step % 4 == 0
        inner = .0341 if major else .0358
        graduations.append((position(inner * u, inner * v, .00019),
                            position(.0375 * u, .0375 * v, .00019),
                            .00035 if major else .00017))
        if major:
            print_text(f"Speedometer {step * 5} km/h numeral", str(step * 5),
                       .0303 * u, .0303 * v, .0046)
    rods(api, "White printed speed graduations", graduations, marker, FORK, sides=6)
    print_text("Speedometer km/h legend", "km/h", 0, .018, .0035)
    print_text("Royal speedometer maker mark", "ROYAL", 0, -.0129, .0042, red_ink)
    print_text("Enfield speedometer maker mark", "ENFIELD", 0, -.0166, .0042, red_ink)
    print_text("Neutral indicator on main gauge", "N", -.015, -.0180, .0039, marker)

    api.box("Mechanical odometer black aperture", position(0, ODOMETER_ROW, .00024),
            (.0306, .0062, .0006), "black", .00022, FORK, rotation)
    for index in range(6):
        u = (index - 2.5) * ODOMETER_DIGIT_SPACING
        api.box(f"Mechanical odometer drum {index + 1}", position(u, ODOMETER_ROW, .00062),
                (.00453, .0048, .00047), "white", .00018, FORK, rotation)
        print_text(f"Mechanical odometer numeral {index + 1}", "0", u, ODOMETER_ROW, ODOMETER_GLYPH_HEIGHT,
                   "black", depth=.00089, group=ODOMETER_NUMERALS)

    needle_outline = ((-.0320, -.0045), (-.0016, -.0006), (.0086, -.0006),
                      (.0086, .0019), (-.0016, .0019))
    needle = [position(u, v, depth) for depth in (.0012, .00156) for u, v in needle_outline]
    count = len(needle_outline)
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces.extend((i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count))
    api.mesh("White tapered speedometer needle and counterweight", needle,
             faces, marker, SPEEDOMETER_NEEDLE, smooth=False)
    api.cylinder("Black speedometer needle hub", position(depth=.0013),
                 position(depth=.0028), .0035, "black", sides=28, bevel=.00045, group=FORK)

    api.cylinder("Left ignition switch plated surround", position(depth=-.012, center=IGNITION_SWITCH),
                 position(depth=.001, center=IGNITION_SWITCH), .020, "chrome", sides=64,
                 bevel=.0012, group=FORK)
    api.cylinder("Set-in left ignition barrel", position(depth=.0007, center=IGNITION_SWITCH),
                 position(depth=.0038, center=IGNITION_SWITCH), .0095, "steel", sides=48,
                 bevel=.00075, group=FORK)
    api.box("Ignition key slot", position(depth=.004, center=IGNITION_SWITCH),
            (.007, .0021, .0007), "black", .00025, FORK, rotation)

    stem_cap = Vector((.321, 0, 1.055))
    api.cylinder("Steering stem recessed cap between the instruments",
                 position(depth=-.006, center=stem_cap), position(depth=.001, center=stem_cap),
                 .0145, "paint", sides=48, bevel=.002, group=FORK)
    api.torus("Steering stem cap plated edging", position(depth=.001, center=stem_cap),
              .0134, .00115, "chrome", axis=normal, group=FORK)

    api.cylinder("Separate right EFI and ABS warning instrument",
                 position(depth=-.017, center=WARNING_INSTRUMENT),
                 position(depth=.0006, center=WARNING_INSTRUMENT), .0227, face, sides=64,
                 bevel=.0014, group=FORK)
    api.torus("Right warning pod chrome bezel", position(depth=.0011, center=WARNING_INSTRUMENT),
              .0218, .00105, "chrome", axis=normal, group=FORK)
    for u, code in ((-.011, "FUEL"), (0, "MIL"), (.011, "ABS")):
        api.cylinder(f"{code} warning lamp lens", position(u, .004, .00055, WARNING_INSTRUMENT),
                     position(u, .004, .00105, WARNING_INSTRUMENT), .0022,
                     fuel_lens if code == "FUEL" else "amber",
                     sides=20, bevel=.00022, group=FORK)
        print_text(f"{code} warning pod legend", code, u, -.004, .00305, depth=.00082,
                   center=WARNING_INSTRUMENT)


def mirror_frame(sign):
    center = Vector((.133, sign * .373, 1.235))
    rider_eye = Vector((-.26, 0, 1.51))
    rearward_view = Vector((-cos(radians(9)), sign * sin(radians(9)), 0))
    normal = ((rider_eye - center).normalized() + rearward_view).normalized()
    lateral = normal.cross(Vector((0, 0, 1))).normalized()
    return center, normal, lateral


def mirror(api, sign, side):
    center, normal, lateral = mirror_frame(sign)
    x, y, z = center
    up = lateral.cross(normal)
    tilt = Matrix((-normal, lateral, up)).transposed().to_4x4()
    turn_about_center = Matrix.Translation(center) @ tilt @ Matrix.Translation(-center)
    stem = api.tube(f"{side} bent chrome mirror stem",
                    ((.201, sign * .269, 1.093), (.195, sign * .275, 1.149),
                     (.169, sign * .312, 1.200), (.149, y, z)),
                    .0044, "chrome", FORK)
    housing = api.sphere(f"{side} round chrome mirror housing", (x + .017, y, z),
                         (.015, .050, .047), "chrome", FORK)
    # A single rear-facing convex lens keeps the reflection off the chrome cup.
    # Positive Y maps to positive U to mirror a rear-facing camera horizontally.
    rings, perimeter = 12, 96
    vertices = [(x, y, z)]
    for ring in range(1, rings + 1):
        t = ring / rings
        for edge in range(perimeter):
            angle = tau * edge / perimeter
            vertices.append((x + .004 * t * t, y + .046 * t * cos(angle),
                             z + .043 * t * sin(angle)))
    faces = [(0, 1 + (edge + 1) % perimeter, 1 + edge) for edge in range(perimeter)]
    for ring in range(rings - 1):
        inner, outer = 1 + ring * perimeter, 1 + (ring + 1) * perimeter
        for edge in range(perimeter):
            following = (edge + 1) % perimeter
            faces.append((inner + edge, inner + following, outer + following, outer + edge))
    slot_name = f"MirrorGlass{side}"
    face_material = api.material(slot_name, (.58, .66, .70), .98, .12)
    face_material.name = slot_name
    glass = api.mesh(f"{side} silvered convex mirror", vertices, faces, face_material, FORK)
    for face in glass.data.polygons:
        if face.normal.x > 0:
            face.flip()
    surface = glass.data.uv_layers.active
    for index, loop in enumerate(glass.data.loops):
        vertex = glass.data.vertices[loop.vertex_index].co
        surface.data[index].uv = (.5 + (vertex.y - y) / .092, .5 + (vertex.z - z) / .086)
    rim = [(x + .004, y + .047 * cos(tau * index / perimeter), z + .044 * sin(tau * index / perimeter))
           for index in range(perimeter)]
    bezel = api.tube(f"{side} mirror rolled chrome bezel", rim, .0026, "chrome", FORK,
                     cyclic=True, sides=12)
    housing.location = turn_about_center @ housing.location
    housing.rotation_euler = tilt.to_euler()
    for item in (glass, bezel):
        item.data.transform(turn_about_center)
    for item in (stem, housing, glass, bezel):
        item["mirror_assembly"] = True


def cockpit(api):
    start, end = grip_endpoints(1)
    right_half = [(end.x, end.y, end.z), (start.x, start.y, start.z), switch_pod(1),
                  (.240, .221, 1.082), (.286, .173, 1.071), (.310, .127, 1.044),
                  (.310, .086, 1.033)]
    bar = tuple((x, -y, z) for x, y, z in right_half) + tuple(reversed(right_half))
    bar_radius = .0111
    api.tube("Swept 22 mm chrome handlebar", tuple(spline(bar, steps=7)),
             bar_radius, "chrome", FORK, sides=18)
    for sign, label in ((-1, "Right"), (1, "Left")):
        y = sign * .078
        api.cylinder(f"{label} riser rubber isolation bush", (.348, y, .949), (.346, y, .969),
                     .016, "rubber", 32, .0015, FORK)
        api.cylinder(f"{label} mounted handlebar riser", (.346, y, .963), (.311, y, 1.032),
                     .0125, "alloy", 40, .002, FORK)
        api.box(f"{label} handlebar clamp saddle", (.311, y, 1.034),
                (.035, .035, .027), "alloy", bevel=.006, group=FORK)
        for x in (.299, .322):
            api.cylinder(f"{label} bar-clamp fastener", (x, y, 1.044), (x, y, 1.050),
                         .0045, "steel", sides=6, bevel=.0005, group=FORK)
        start, end = grip_endpoints(sign)
        direction = (end - start).normalized()
        api.cylinder(f"{label} molded rider grip", start, end, .0147, "rubber", group=FORK)
        for i in range(17):
            point = start.lerp(end, .05 + i * .053)
            api.torus(f"{label} factory grip molding bead", point, .0141, .00083, "rubber",
                      axis=direction, group=FORK, steps=32, sides=8)
        api.cylinder(f"{label} chrome handlebar end", end, end + direction * .0008,
                     .0133, "chrome", sides=32, bevel=.001, group=FORK)
        api.box(f"{label} cast switch pod", switch_pod(sign), (.039, .034, .0315),
                "black", bevel=.005, group=FORK, rotation=(0, 0, sign * .56))
        pivot = (.221, sign * .259, 1.083)
        api.cylinder(f"{label} lever pivot pin", (pivot[0], pivot[1], pivot[2] - .007),
                     (pivot[0], pivot[1], pivot[2] + .012), .0048, "chrome",
                     sides=12, bevel=.00065, group=FORK)
        lever = (pivot, (.221, sign * .282, 1.082),
                 (.198, sign * .323, 1.078), (.159, sign * .361, 1.071),
                 (.131, sign * .387, 1.065))
        api.tube(f"{label} hand lever satin casting", lever,
                 (.0058, .0056, .0044, .0037, .0040), "alloy", FORK, sides=12)
        api.sphere(f"{label} hand-lever domed tip", lever[-1],
                   (.0060, .0055, .0046), "alloy", FORK, segments=20, rings=10)
        button_finish = "red_lens" if sign < 0 else "white"
        api.box(f"{label} color-coded control selector", (.194, sign * .265, 1.101),
                (.012, .012, .005), button_finish, bevel=.0018, group=FORK)
        mirror(api, sign, label)
    api.box("Right hydraulic brake master cylinder", BRAKE_MASTER, (.040, .035, .034),
            "black", bevel=.004, group=FORK)
    api.box("Right front master cylinder lid", (.222, -.237, 1.110), (.034, .031, .0045),
            "iron", bevel=.002, group=FORK)


def build(api):
    rim_and_spokes(api, FRONT, "FrontWheel", rear=False)
    rim_and_spokes(api, REAR, "RearWheel", rear=True)
    front_brake(api)
    rear_brake(api)
    primary_chain(api)
    front_mudguard(api)
    forks_and_caliper(api)
    front_lamps(api)
    dashboard(api)
    cockpit(api)

