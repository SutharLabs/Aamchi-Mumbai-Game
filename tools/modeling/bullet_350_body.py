"""Pressed bodywork and frame for the 346 cc Bullet 350 Standard Black."""
import math

from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

from bullet_350_geometry import interpolate_sections


TAIL_LAMP_HEIGHT = .650
TAIL_LAMP_SETBACK = .0248
REAR_SIGNAL_HEIGHT = .614
SHOCK_TOP = (-.594, .116, .662)
TANK_SECTIONS = (
    (-.200, .758, .793, .020),
    (-.177, .736, .825, .070),
    (-.117, .720, .878, .105),
    (-.035, .715, .918, .131),
    (.054, .713, .936, .150),
    (.117, .715, .940, .153),
    (.182, .722, .933, .143),
    (.237, .738, .913, .115),
    (.271, .760, .884, .079),
    (.284, .785, .860, .048),
    (.290, .816, .839, .014),
)
SEAT_SECTIONS = (
    (-.886, .740, .799, .014),
    (-.858, .738, .850, .083),
    (-.801, .737, .872, .130),
    (-.677, .739, .870, .149),
    (-.548, .746, .856, .151),
    (-.474, .744, .823, .138),
    (-.390, .736, .805, .126),
    (-.309, .739, .806, .106),
    (-.230, .750, .820, .075),
    (-.192, .762, .798, .010),
)


def spline(points, closed=False, steps=12):
    points = list(map(Vector, points))
    count = len(points)
    for index in range(count if closed else count - 1):
        a = points[(index - 1) % count] if closed else points[max(0, index - 1)]
        b, c = points[index], points[(index + 1) % count]
        d = points[(index + 2) % count] if closed else points[min(index + 2, count - 1)]
        for step in range(steps):
            t = step / steps
            yield (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2
                   + (-a + 3 * b - 3 * c + d) * t ** 3) / 2
    if not closed:
        yield points[-1]


def surface_shell(api, name, profile, material, exponent=1, sides=64, tunnel=False):
    vertices = []
    for x, bottom, top, width in profile:
        for j in range(sides):
            angle = math.tau * j / sides
            lateral, vertical = math.cos(angle), math.sin(angle)
            y = width * math.copysign(abs(lateral) ** exponent, lateral)
            z = ((bottom + top) / 2
                 + (top - bottom) / 2 * math.copysign(abs(vertical) ** exponent, vertical))
            if tunnel and vertical < 0:
                # The lower pressing folds up around the backbone. Keep the
                # painted side skirts and the tunnel mouth in the same mesh.
                channel = min(1, max(0, (.046 - abs(y)) / .017))
                channel = channel * channel * (3 - 2 * channel)
                rise = min(.088, max(0, top - .012 - z))
                z += rise * channel * abs(vertical) ** 3
            vertices.append((x, y, z))
    faces = []
    for i in range(len(profile) - 1):
        start, next_start = i * sides, (i + 1) * sides
        for j in range(sides):
            neighbor = (j + 1) % sides
            faces.append((start + j, start + neighbor, next_start + neighbor, next_start + j))
    faces.extend((tuple(reversed(range(sides))), tuple(range(len(vertices) - sides, len(vertices)))))
    return api.mesh(name, vertices, faces, material)


def at_x(profile, x):
    for i in range(1, len(profile)):
        start, end = profile[i - 1], profile[i]
        if x <= end[0]:
            alpha = min(max((x - start[0]) / (end[0] - start[0]), 0), 1)
            return tuple(a + alpha * (b - a) for a, b in zip(start[1:], end[1:]))
    return profile[-1][1:]


def tank_side(profile, x, z):
    bottom, top, width = at_x(profile, x)
    zn = (2 * z - bottom - top) / (top - bottom)
    return width * math.sqrt(max(1 - zn * zn, .00001))


def wrap_tank_lettering(api, profile, side, name, words, x, z, size, finish, relief=.0033):
    # Letter geometry follows the tank in both directions and keeps its shallow relief.
    basis = Matrix(((-side, 0, 0), (0, 0, side), (0, 1, 0)))
    text = api.letters(name, words, (x, 0, z), size, finish, basis)
    from_world = text.matrix_world.inverted()
    for vertex in text.data.vertices:
        point = text.matrix_world @ vertex.co
        point.y = side * (tank_side(profile, point.x, point.z) + relief + abs(point.y))
        vertex.co = from_world @ point


def tank_badge_surface(profile, side, outline, relief):
    vertices, faces, indices = [], [], {}
    steps = 10
    flat = [Vector((x, z, 0)) for x, z in outline]
    for first, second, third in tessellate_polygon((flat,)):
        grid = {}
        for i in range(steps + 1):
            for j in range(steps - i + 1):
                point = (flat[first] * (steps - i - j) + flat[second] * i + flat[third] * j) / steps
                x, z = round(point.x, 7), round(point.y, 7)
                key = (x, z)
                if key not in indices:
                    indices[key] = len(vertices)
                    vertices.append((x, side * (tank_side(profile, x, z) + relief), z))
                grid[i, j] = indices[key]
        for i in range(steps):
            for j in range(steps - i):
                faces.append((grid[i, j], grid[i + 1, j], grid[i, j + 1]))
                if j < steps - i - 1:
                    faces.append((grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]))
    return vertices, faces


def tank_badge(api, profile, side, label):
    api.material("Badge red enamel", (.34, .022, .023), .12, .30)
    shield = ((.124, .855), (.177, .858), (.195, .845), (.196, .813),
              (.179, .793), (.157, .789), (.131, .798), (.111, .815), (.110, .842))
    wing = ((.127, .847), (-.082, .856), (-.068, .839), (-.027, .832),
            (-.023, .820), (.031, .816), (.041, .806), (.129, .803))
    for name, outline, offset, finish in (
        ("wing casting", wing, .0017, "chrome"),
        ("shield casting", shield, .0022, "chrome"),
        ("gold shield enamel", tuple((.153 + (x - .153) * .78, .826 + (z - .826) * .77)
                                     for x, z in shield), .0030, "gold"),
    ):
        vertices, faces = tank_badge_surface(profile, side, outline, offset)
        piece = api.mesh(f"{label} fuel tank {name}", vertices, faces, finish)
        for face in piece.data.polygons:
            if side * face.normal.y < 0:
                face.flip()
        lamina = piece.modifiers.new("Raised badge edge", "SOLIDIFY")
        lamina.thickness = .0011
        lamina.offset = -1
    for i in range(3):
        coords = [(-.069 + .029 * i, .850 - .011 * i), (-.018, .845 - .011 * i),
                  (.057, .840 - .010 * i), (.120, .836 - .008 * i)]
        api.tube(f"{label} machined wing flute", [(x, side * (tank_side(profile, x, z) + .0025), z)
                 for x, z in coords], .0007, "chrome", sides=8)
    wrap_tank_lettering(api, profile, side, f"{label} upper badge legend", "ROYAL",
                        .154, .832, .0142, "Badge red enamel")
    wrap_tank_lettering(api, profile, side, f"{label} lower badge legend", "ENFIELD",
                        .154, .819, .0131, "Badge red enamel")


def tank(api):
    profile = tuple(interpolate_sections(TANK_SECTIONS, 12))
    surface_shell(api, "Pressed 866152 fuel tank with backbone tunnel", profile, "paint",
                  sides=96, tunnel=True)
    cap = (.100, 0, .938)
    api.cylinder("Fuel filler neck gasket", cap, (.100, 0, .944), .038, "black")
    api.cylinder("Chrome filler cap", (.100, 0, .943), (.100, 0, .953), .033, "chrome")
    api.box("Fuel cap key cover", (.100, 0, .954), (.024, .012, .003), "steel", .0012)
    stripe1 = [(-.162, .774), (-.132, .750), (-.066, .741), (.057, .742),
               (.171, .750), (.237, .778), (.253, .819), (.228, .866),
               (.164, .895), (.066, .895), (-.034, .871), (-.116, .825)]
    centre = Vector((.055, .813))
    stripe2 = [centre + .912 * (Vector(point) - centre) for point in stripe1]
    for sign, side in ((1, "Left"), (-1, "Right")):
        for label, line, radius in (("outer", stripe1, .00113), ("inner", stripe2, .00062)):
            axis_points = [(p.x, sign * (tank_side(profile, p.x, p.y) + .0005), p.y)
                           for p in spline(line, closed=True)]
            api.tube(f"{side} tank {label} hand-painted gold pinstripe", axis_points,
                     radius, "gold", cyclic=True, sides=7)
        tank_badge(api, profile, sign, side)
        api.cylinder(f"{side} front rubber puck on backbone", (.210, sign * .017, .805),
                     (.210, sign * .061, .805), .017, "rubber")
        api.box(f"{side} rear tank tab gusset", (-.199, sign * .024, .753),
                (.078, .015, .016), "paint", .004)
    for offset, radius in ((0, .00123), (.010, .00075)):
        line = [(-.188, .029 + offset), (-.125, .045 + offset), (-.042, .062 + offset),
                (.046, .076 + offset), (.131, .078 + offset), (.201 - offset, .064 + offset),
                (.239 - offset, .039), (.252 - offset, 0)]
        line += [(x, -y) for x, y in reversed(line[:-1])]
        coords = []
        for point in spline(line, steps=12):
            bottom, top, width = at_x(profile, point.x)
            z = (bottom + top) / 2 + (top - bottom) / 2 * math.sqrt(1 - (point.y / width) ** 2)
            coords.append((point.x, point.y, z + .0005))
        api.tube("Hand-painted gold tank crown coach line", coords, radius, "gold", sides=9)
    api.box("Tank rear mounting tongue", (-.208, 0, .749), (.073, .055, .010), "frame", .004)
    api.box("Upper backbone rear tank mount", (-.231, 0, .740), (.038, .047, .019), "frame", .004)
    api.cylinder("Tank rear mounting tongue fastener", (-.236, 0, .742), (-.236, 0, .761),
                 .0075, "steel", 12, .0007)
    api.cylinder("Tank underside auxiliary port", (-.020, .061, .728), (-.020, .061, .719),
                 .0094, "steel", 24, .001)


def saddle(api):
    api.material("piping", (.051, .043, .033), 0, .75)
    api.material("seat_thread", (.069, .061, .051), 0, .85)
    profile = tuple(interpolate_sections(SEAT_SECTIONS, 8))
    surface_shell(api, "Continuous ribbed saddle with pillion step", profile, "leather", .59)
    pan = tuple((x, bottom - .008, bottom + .010, .95 * width) for x, bottom, _, width in profile)
    surface_shell(api, "Pressed black steel seat pan", pan, "frame", .56)
    for sign, label in ((1, "Left"), (-1, "Right")):
        piping = [(x, sign * width * .985, bottom + .25 * (top - bottom))
                  for x, bottom, top, width in profile]
        api.tube(f"{label} vinyl seat piping", piping, .0027, "piping", sides=9)
    for row in range(25):
        x = -.831 + row * .0238
        bottom, top, width = at_x(profile, x)
        points = []
        for step in range(27):
            y = width * .90 * (2 * step / 26 - 1)
            arc = math.sqrt(max(0, 1 - abs(y / width) ** (2 / .59))) ** .59
            z = (top + bottom) / 2 + (top - bottom) / 2 * arc
            points.append((x, y, z + .0008))
        api.tube(f"Saddle transverse stitched rib {row + 1:02d}", points, .00145,
                 "seat_thread", sides=7)
    api.tube("Rear black rising pillion grab rail", tuple(spline(
        [(-.647, -.129, .751), (-.814, -.133, .755), (-.905, -.128, .798),
         (-.917, -.096, .894), (-.918, 0, .920), (-.917, .096, .894),
         (-.905, .128, .798), (-.814, .133, .755), (-.647, .129, .751)])),
        .009, "frame", sides=20)
    for sign in (-1, 1):
        api.cylinder("Grab rail retaining collar", (-.650, sign * .111, .751),
                     (-.650, sign * .147, .751), .012, "steel", 12)
        api.box("Grab rail flange at the pillion seat mount", (-.650, sign * .112, .730),
                (.045, .016, .048), "frame", .005)
        api.cylinder("Grab rail mount flange bolt", (-.650, sign * .114, .724),
                     (-.650, sign * .124, .724), .006, "steel", 6)

    api.box("Seat nose locating tongue", (-.244, 0, .744), (.075, .041, .008),
            "frame", .003)
    api.box("Seat tongue socket on backbone", (-.280, 0, .733), (.027, .052, .016),
            "frame", .003)
    for x, y, z, support_z in ((-.429, .084, .738, .705), (-.746, .084, .735, .711)):
        for sign in (-1, 1):
            api.box("Rubber seat pan buffer", (x, sign * y, z - .007),
                    (.037, .030, .016), "rubber", .003)
            api.box("Seat frame outrigger pad", (x, sign * y, (z + support_z) / 2 - .008),
                    (.036, .024, z - support_z + .009), "frame", .004)


def rear_wing(api):
    center_x, center_z = -.6975, .325
    radius = .349
    steps, slices = 112, 28
    vertices = []
    edges = []
    for step in range(steps + 1):
        angle = .38 + 2.96 * step / steps
        width = .064 * (1 - .28 * (step / steps) ** 9)
        row = []
        for j in range(slices + 1):
            across = 2 * j / slices - 1
            rolled = radius + .032 * (1 - across ** 2) - .003 * across ** 16
            row.append((center_x + rolled * math.cos(angle), width * across,
                        center_z + rolled * math.sin(angle)))
        vertices.extend(row)
        edges.append((row[0], row[-1]))
    faces = []
    for step in range(steps):
        for j in range(slices):
            i = step * (slices + 1) + j
            faces.append((i, i + 1, i + slices + 2, i + slices + 1))
    wing = api.mesh("Rear full-length rolled-edge steel mudguard", vertices, faces, "paint")
    thickness = wing.modifiers.new("Pressed metal thickness", "SOLIDIFY")
    thickness.thickness = .002
    thickness.offset = -1
    for side, label in enumerate(("Right", "Left")):
        api.tube(f"{label} rear mudguard rolled lip", [edge[side] for edge in edges],
                 .0037, "paint", sides=12)
        api.tube(f"{label} rear wing gold coach line", [
            vertices[step * (slices + 1) + (3 if side == 0 else slices - 3)]
            for step in range(8, steps - 8)
        ], .00075, "gold", sides=7)
    rear_carrier(api)
    api.box("Rear period lamp pressed support", (-1.049 - TAIL_LAMP_SETBACK, 0, .632),
            (.111, .110, .065), "frame", .012, rotation=(0, -.11, 0))
    for sign in (-1, 1):
        api.tube("Raised tail lamp support to mudguard", spline([
            (-.916, sign * .045, .614), (-.961, sign * .049, .633),
            (-1.010, sign * .050, .635), (-1.067, sign * .047, .635)]), .0082, "frame", sides=14)
    api.box("Tail-lamp plated base rim", (-1.095 - TAIL_LAMP_SETBACK, 0, TAIL_LAMP_HEIGHT),
            (.021, .121, .074), "chrome", .013)
    api.box("Rounded rectangular tail-lamp lens", (-1.110 - TAIL_LAMP_SETBACK, 0, TAIL_LAMP_HEIGHT),
            (.024, .118, .066), "red_lens", .011)
    for row in range(5):
        z = TAIL_LAMP_HEIGHT - .022 + row * .010
        ends = [(-1.122 - TAIL_LAMP_SETBACK, y, z) for y in (-.049, -.026, 0, .026, .049)]
        api.tube("Tail-lamp molded optics", ends, .0008, "red_lens", sides=8)
    api.box("Tail lamp and number plate stay", (-1.065, 0, .570), (.060, .068, .117),
            "frame", .005, rotation=(0, -.11, 0))
    api.box("Rear number plate carrier", (-1.067 - TAIL_LAMP_SETBACK, 0, .525), (.011, .185, .076),
            "frame", .006, rotation=(0, -.12, 0))
    api.box("Rear white registration plate", (-1.075 - TAIL_LAMP_SETBACK, 0, .526), (.005, .175, .061),
            "white", .0027, rotation=(0, -.12, 0))
    plate_basis = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))
    api.letters("Original Mumbai registration placeholder", "MH 02  •  B 350",
                (-1.079 - TAIL_LAMP_SETBACK, 0, .529), .019, "black", plate_basis, depth=.00021)
    for sign, label in ((1, "Left"), (-1, "Right")):
        api.cylinder(f"{label} rear indicator stem", (-.987, sign * .059, REAR_SIGNAL_HEIGHT),
                     (-.991, sign * .137, REAR_SIGNAL_HEIGHT), .0087, "black", 30)
        api.sphere(f"{label} rear indicator housing", (-.988, sign * .159, REAR_SIGNAL_HEIGHT + .003),
                   (.037, .034, .031), "chrome")
        api.torus(f"{label} rear indicator rim", (-1.011, sign * .158, REAR_SIGNAL_HEIGHT + .003),
                  .0249, .0024, "chrome", axis=(1, 0, 0), steps=60)
        api.sphere(f"{label} rear amber molded lens", (-1.015, sign * .158, REAR_SIGNAL_HEIGHT + .003),
                   (.015, .026, .025), "amber")


def rear_carrier(api):
    # The upper curved rail and lower diagonal join behind the wheel on the fixed carrier.
    for sign, label in ((1, "Left"), (-1, "Right")):
        upper = [(-.485, sign * .106, .688), (-.641, sign * .103, .723),
                 (-.804, sign * .091, .730), (-.918, sign * .083, .684),
                 (-.990, sign * .076, .614), (-1.023, sign * .070, .527)]
        lower = [(-.520, sign * .108, .414), (-.703, sign * .108, .450),
                 (-.905, sign * .088, .505), (-1.023, sign * .070, .527)]
        api.tube(f"{label} curved upper rear mudguard carrier", spline(upper, steps=10),
                 .0091, "frame", sides=18)
        api.tube(f"{label} lower diagonal mudguard carrier", spline(lower, steps=8),
                 .0080, "frame", sides=18)
        for x, z in ((-.485, .688), (-.520, .414)):
            api.cylinder(f"{label} carrier welded mounting eye", (x, sign * .092, z),
                         (x, sign * .119, z), .013, "frame", 26, .0011)
            api.cylinder(f"{label} carrier washer and flanged bolt", (x, sign * .118, z),
                         (x, sign * .123, z), .0075, "steel", 6, .0005)

        api.tube(f"{label} mudguard carrier pressed side tab", (
            (-.852, sign * .089, .720), (-.853, sign * .073, .687),
            (-.853, sign * .052, .651)), .007, "frame", sides=12)
        api.cylinder(f"{label} upper mudguard mounting washer and screw",
                     (-.853, sign * .054, .651), (-.853, sign * .066, .651),
                     .007, "steel", 18, .0007)
        api.tube(f"{label} rear indicator carrier tab", (
            (-.981, sign * .079, REAR_SIGNAL_HEIGHT + .014), (-.987, sign * .071, REAR_SIGNAL_HEIGHT),
            (-.987, sign * .053, REAR_SIGNAL_HEIGHT)), .0075, "frame", sides=12)
        api.cylinder(f"{label} rear indicator mount nut", (-.987, sign * .069, REAR_SIGNAL_HEIGHT),
                     (-.987, sign * .081, REAR_SIGNAL_HEIGHT), .010, "iron", 6, .0007)

    api.tube("Pressed rear carrier lower bridge", (
        (-1.023, -.073, .527), (-1.032, -.056, .512), (-1.033, 0, .511),
        (-1.032, .056, .512), (-1.023, .073, .527)), .009, "frame", sides=16)
    api.cylinder("Rear carrier bridge mounting screw", (-1.033, 0, .542),
                 (-1.033, 0, .501), .006, "steel", 6, .0008)
    api.tube("Rear carrier upper bridge at tail lamp", (
        (-.987, -.074, REAR_SIGNAL_HEIGHT), (-1.003, -.051, .625), (-1.023, 0, .628),
        (-1.003, .051, .625), (-.987, .074, REAR_SIGNAL_HEIGHT)), .008, "frame", sides=16)

    # The Indian-market Standard has a left-side wheel guard carried by the same mounting points.
    perimeter = [(-.531, .112, .431), (-.564, .141, .569), (-.626, .143, .664),
                 (-.787, .149, .683), (-.918, .140, .624), (-.975, .127, .555),
                 (-.970, .145, .421), (-.920, .155, .287), (-.878, .158, .267),
                 (-.690, .160, .266), (-.620, .152, .283), (-.574, .143, .359)]
    api.tube("Left welded saree guard perimeter", spline(perimeter, closed=True, steps=9),
             .0064, "frame", sides=14, cyclic=True)
    for front, back in (
        ((-.571, .142, .579), (-.960, .132, .576)),
        ((-.541, .122, .464), (-.974, .139, .470)),
        ((-.574, .143, .359), (-.948, .153, .359)),
    ):
        api.tube("Left saree guard diagonal lattice", (front, back), .0035, "frame", sides=12)
    api.tube("Left saree guard inner foot rail", ((-.620, .152, .283),
             (-.656, .119, .285), (-.885, .119, .285), (-.920, .155, .287)),
             .0048, "frame", sides=14)
    for x in (-.681, -.735, -.790, -.845):
        api.tube("Left saree guard lower foot bars", ((x, .119, .285), (x, .158, .270)),
                 .0043, "frame", sides=12)
    api.tube("Left saree guard upper mounting tab", ((-.626, .143, .664),
             (-.622, .111, .716)), .006, "frame", sides=14)
    api.tube("Left saree guard rear mounting tab", ((-.975, .127, .555),
             (-1.019, .071, .534)), .006, "frame", sides=14)
    api.tube("Left saree guard front mounting tab", ((-.531, .112, .431),
             (-.520, .108, .414)), .006, "frame", sides=14)
    for x, y, z in ((-.622, .113, .716), (-1.019, .075, .534), (-.520, .115, .414)):
        api.cylinder("Left saree guard carrier bolt", (x, y - .006, z), (x, y + .007, z),
                     .006, "steel", 6, .0006)


def frame_plate(api, name, sign, y, thickness, outline):
    lower, upper = sorted((sign * (y - thickness / 2), sign * (y + thickness / 2)))
    vertices = [(x, side, z) for side in (lower, upper) for x, z in outline]
    count = len(outline)
    faces = [tuple(range(count)), tuple(reversed(range(count, 2 * count)))]
    for i in range(count):
        following = (i + 1) % count
        faces.append((i, i + count, following + count, following))
    plate = api.mesh(name, vertices, faces, "frame", smooth=False)
    modifier = plate.modifiers.new("Formed plate edge radius", "BEVEL")
    modifier.width = .0016
    modifier.segments = 3


def frame(api):
    for sign, label in ((1, "Left"), (-1, "Right")):
        subframe = [(-.200, 0, .746), (-.313, sign * .086, .711),
                    (-.490, sign * .103, .697), (-.674, sign * .099, .700),
                    (-.862, sign * .075, .663)]
        api.tube(f"{label} upper rear loop", tuple(spline(subframe)), .0124, "frame", sides=18)
        api.tube(f"{label} rear subframe upright", tuple(spline(
            [(-.288, sign * .082, .325), (-.402, sign * .088, .513),
             (-.569, sign * .103, .691)], steps=11)), .0125, "frame", sides=16)
        api.tube(f"{label} rectangular swing arm", tuple(spline(
            [(-.283, sign * .079, .328), (-.364, sign * .091, .320),
             (-.657, sign * .083, .323), (-.725, sign * .080, .325)], steps=9)),
            .019, "frame", sides=8)
        api.box(f"{label} rear axle adjuster plate", (-.704, sign * .090, .325),
                (.084, .016, .034), "iron", .005)
        api.cylinder(f"{label} axle adjusting threaded stem", (-.724, sign * .090, .325),
                     (-.755, sign * .090, .325), .0042, "iron", 22)
        api.cylinder(f"{label} axle adjusting locknut", (-.743, sign * .090, .325),
                     (-.754, sign * .090, .325), .0078, "steel", 6, .0008)
        api.cylinder(f"{label} rear axle washer", (-.6975, sign * .096, .325),
                     (-.6975, sign * .102, .325), .015, "steel", 40, .0008)
        api.cylinder(f"{label} rear axle hex", (-.6975, sign * .101, .325),
                     (-.6975, sign * .116, .325), .012, "alloy", 6, .0012)
        frame_plate(api, f"{label} lower swingarm damper eye bracket", sign, .090, .020, (
            (-.731, .327), (-.661, .327), (-.668, .376), (-.686, .398),
            (-.709, .398), (-.723, .382)))
        frame_plate(api, f"{label} upper welded damper eye bracket", sign, .107, .023, (
            (-.622, .649), (-.581, .643), (-.559, .671), (-.556, .701),
            (-.619, .710), (-.637, .690)))
        shock(api, label, sign)

    api.cylinder("Rear axle through swingarm and wheel shoulders", (-.6975, -.103, .325),
                 (-.6975, .103, .325), .010, "steel", 40)
    api.tube("Upper frame backbone", tuple(spline([(.374, 0, .872), (.253, 0, .816),
             (.04, 0, .739), (-.289, 0, .727), (-.460, 0, .703)], steps=12)),
             .0185, "frame", sides=24)
    api.tube("Single down-tube and forward engine cradle", tuple(spline(
             [(.375, 0, .888), (.349, 0, .805), (.317, 0, .713), (.281, 0, .610),
              (.250, 0, .521), (.222, 0, .406), (.197, 0, .298), (.191, 0, .244),
              (.166, 0, .222)], steps=13)),
             .016, "frame", sides=24)
    api.cylinder("Forward cradle welded cross tube", (.192, -.068, .240),
                 (.192, .068, .240), .0165, "frame", 32)
    horn = Vector((.274, .066, .511))
    horn_axis = Vector((.57, .82, 0)).normalized()
    api.tube("Single round horn mounting strap", ((.252, .006, .530),
             (.266, .037, .519), horn), .008, "frame", sides=16)
    api.cylinder("Round horn pressed steel body", horn - .008 * horn_axis, horn + .008 * horn_axis,
                 .029, "frame", 48, .003)
    api.torus("Round horn rolled lip", horn + .009 * horn_axis, .0255, .0018,
              "steel", axis=horn_axis, steps=48)
    api.cylinder("Round horn diaphragm face", horn + .007 * horn_axis, horn + .010 * horn_axis,
                 .0245, "iron", 48, .001)
    api.cylinder("Horn diaphragm center fastener", horn + .010 * horn_axis, horn + .016 * horn_axis,
                 .006, "steel", 12, .0008)
    api.tube("Horn feed along the engine cradle", spline([(horn.x, .062, horn.z + .024),
             (.249, .019, .558), (.271, .020, .630), (.304, .025, .733),
             (.336, .027, .828), (.302, .036, .859)]),
             .00235, "rubber", sides=10)
    api.cylinder("Rear motor hanger cross tube", (-.268, -.066, .292),
                 (-.268, .066, .292), .0118, "frame", 30)
    api.cylinder("Headstock weldment", (.414, 0, .834), (.360, 0, .933), .036, "frame")
    api.cylinder("Swingarm through pivot", (-.285, -.134, .326), (-.285, .134, .326),
                 .015, "iron", 40)
    for sign in (-1, 1):
        # The fastener centers coincide with the matching through-bolts on the crankcase.
        frame_plate(api, "Front engine cradle pressed mounting cheek", sign, .062, .015, (
            (.141, .240), (.157, .216), (.207, .208), (.236, .225),
            (.233, .262), (.214, .292), (.177, .284), (.155, .277)))
        frame_plate(api, "Rear engine hanger pressed mounting cheek", sign, .062, .015, (
            (-.296, .323), (-.287, .273), (-.262, .237), (-.214, .237),
            (-.212, .279), (-.246, .301), (-.271, .330)))
        for x, z in ((.171, .256), (-.236, .262)):
            api.cylinder("Engine cradle flanged spacer", (x, sign * .065, z),
                         (x, sign * .084, z), .013, "iron", 30, .001)
            api.cylinder("Engine cradle bolt head", (x, sign * .084, z),
                         (x, sign * .092, z), .010, "alloy", 6, .0009)
        api.cylinder("Swingarm pivot hex", (-.285, sign * .132, .326),
                     (-.285, sign * .143, .326), .0124, "alloy", 12)
        api.tube("Frame engine rear hanger", tuple(spline(
            [(-.268, sign * .046, .286), (-.286, sign * .053, .388),
             (-.334, sign * .052, .566), (-.354, sign * .051, .697)])), .0115,
            "frame", sides=16)
        api.box("Rear engine hanger gusset at upper frame rail", (-.355, sign * .069, .699),
                (.030, .046, .022), "frame", .005)
        api.tube("Pillion peg support triangle", tuple(spline(
            [(-.421, sign * .091, .541), (-.508, sign * .114, .412),
             (-.540, sign * .113, .384), (-.585, sign * .100, .692)])),
            .0087, "frame", sides=12)
        api.cylinder("Rubber pillion folding footpeg", (-.528, sign * .115, .398),
                     (-.532, sign * .189, .395), .014, "rubber", 28, .002)
        for rib in range(8):
            y = sign * (.124 + rib * .0078)
            api.torus("Pillion peg rib", (-.530, y, .397), .013, .0018, "rubber",
                      axis=(0, 1, 0), steps=28, sides=6)
    api.tube("Right exhaust hanger to pillion frame lug", ((-.541, -.115, .384),
             (-.541, -.134, .370), (-.542, -.159, .347)), .009, "frame", sides=16)
    folded_stands(api)


def folded_stands(api):
    api.cylinder("Center stand cradle pivot", (-.236, -.106, .242), (-.236, .106, .242),
                 .009, "steel", 28, .001)
    for side in (-1, 1):
        api.tube("Stowed center stand leg", spline([(-.236, side * .092, .242),
                 (-.280, side * .087, .192), (-.340, side * .090, .164),
                 (-.392, side * .095, .150)]), .009, "frame", sides=16)
        api.box("Center stand pressed foot", (-.390, side * .095, .145),
                (.035, .027, .010), "frame", .004)
    api.cylinder("Folded center stand cross stay", (-.331, -.091, .169), (-.331, .091, .169),
                 .0075, "frame", 28)
    api.tube("Center stand rounded left operating tang", spline([(-.303, .090, .182),
             (-.322, .129, .172), (-.352, .157, .166), (-.374, .166, .168)]),
             .007, "frame", sides=15)
    api.cylinder("Left side stand swivel pin", (-.246, .066, .250), (-.246, .102, .250),
                 .009, "steel", 24, .0008)
    api.tube("Stowed left side stand", spline([(-.246, .097, .249), (-.282, .111, .222),
             (-.340, .137, .209), (-.454, .147, .204)]), .009, "frame", sides=17)
    api.box("Left side stand formed foot", (-.454, .147, .205), (.044, .029, .011),
            "frame", .0035)


def shock(api, label, sign):
    low = Vector((-.695, sign * .105, .378))
    high = Vector((SHOCK_TOP[0], sign * SHOCK_TOP[1], SHOCK_TOP[2]))
    vec = high - low
    axis = vec.normalized()
    a = axis.cross(Vector((0, 1, 0))).normalized()
    b = axis.cross(a)
    api.cylinder(f"{label} suspension damper body", low + .07 * vec, low + .59 * vec,
                 .018, "iron", 48)
    api.cylinder(f"{label} shock chrome rod", low + .45 * vec, high - .035 * vec,
                 .0091, "chrome", 36)
    api.cylinder(f"{label} chrome upper shroud", low + .51 * vec, low + .92 * vec,
                 .025, "chrome", 64, .0019)
    api.cylinder(f"{label} lower damper eye weld neck", low, low + .11 * vec,
                 .014, "steel", 36)
    api.cylinder(f"{label} upper damper eye weld neck", high - .11 * vec, high,
                 .013, "steel", 36)
    for where, title in ((.12, "lower stepped preload collar"), (.56, "upper spring seat")):
        point = low + where * vec
        api.cylinder(f"{label} {title}", point - axis * .011, point + axis * .011,
                     .027, "alloy", 48)
    points = []
    for i in range(257):
        progress = i / 256
        point = low + vec * (.13 + .47 * progress)
        angle = math.tau * 8.25 * progress
        points.append(point + .0248 * (math.cos(angle) * a + math.sin(angle) * b))
    api.tube(f"{label} exposed close-wound suspension spring", points, .0038,
             "frame", sides=12)
    for point in (low, high):
        api.cylinder(f"{label} steel damper eye", point - Vector((0, .011, 0)),
                     point + Vector((0, .011, 0)), .021, "iron", 44)
        api.cylinder(f"{label} damper eye rubber bush", point - Vector((0, .012, 0)),
                     point + Vector((0, .012, 0)), .015, "rubber", 36)
        api.cylinder(f"{label} damper shoulder pin", point - Vector((0, .014, 0)),
                     point + Vector((0, .014, 0)), .008, "steel", 30)
        cap = point + Vector((0, sign * .013, 0))
        api.cylinder(f"{label} damper acorn cap", cap, cap + Vector((0, sign * .006, 0)),
                     .0116, "chrome", 12)


def toolbox(api):
    outline = [(-.324, .574), (-.342, .653), (-.419, .646), (-.501, .611),
               (-.550, .564), (-.561, .520), (-.531, .478), (-.484, .437),
               (-.442, .419), (-.407, .452), (-.371, .503)]
    center = Vector((-.438, .546))
    api.material("toolbox_bead", (.28, .22, .11), .58, .45)
    for sign, label in ((1, "Left"), (-1, "Right")):
        # The period side panels have two distinct pieces: a battery/airbox
        # enclosure directly aft of the barrel, then the triangular toolbox.
        box_x = -.230 if sign > 0 else -.221
        box_z = .585 if sign > 0 else .587
        box_width = .170 if sign > 0 else .190
        cover = "Left battery box" if sign > 0 else "Right airbox"
        api.box(f"{label} side enclosure mounting tray", (box_x, sign * .080, box_z),
                (box_width, .076, .172), "frame", .009)
        api.box(f"{cover} outer cover", (box_x, sign * .115, box_z),
                (box_width, .028, .191), "paint", .008, rotation=(0, -.044, 0))
        api.box(f"{label} enclosure formed upper lid lip", (box_x - .003, sign * .125, box_z + .090),
                (box_width - .014, .012, .0065), "frame", .0022, rotation=(0, -.044, 0))
        for x, z in ((box_x - .061, box_z - .064), (box_x + .064, box_z - .067)):
            api.cylinder(f"{label} enclosure lower rubber grommet", (x, sign * .125, z),
                         (x, sign * .135, z), .007, "rubber", 24, .0005)
            api.cylinder(f"{label} enclosure panel fastener", (x, sign * .132, z),
                         (x, sign * .136, z), .004, "steel", 16, .0005)
        api.tube(f"{label} enclosure upper frame mounting tongue", ((-.304, sign * .080, .709),
                 (-.286, sign * .083, .680), (-.274, sign * .093, .661)), .008, "frame", sides=14)
        api.tube(f"{label} enclosure bottom frame mounting lug", ((-.317, sign * .056, .488),
                 (-.295, sign * .076, .508), (-.271, sign * .089, .518)), .007, "frame", sides=14)
        if sign > 0:
            api.box("Battery cover top latch tongue", (-.265, .123, .679),
                    (.029, .017, .010), "iron", .0028)
            api.cylinder("Left battery cover lock barrel", (-.265, .124, .650),
                         (-.265, .134, .650), .008, "steel", 28, .00065)
            api.box("Left battery cover keyway", (-.265, .1343, .650),
                    (.0025, .0008, .006), "black", .0004)
        else:
            api.box("Right air-filter resonator molded front chamber", (-.111, -.079, .610),
                    (.038, .062, .096), "black", .010)
            api.cylinder("Resonator cap fastener", (-.110, -.110, .635),
                         (-.110, -.114, .635), .005, "steel", 16, .00055)
        api.tube(f"{label} triangular toolbox support tab", ((-.378, sign * .062, .618),
                 (-.383, sign * .089, .601), (-.384, sign * .107, .585)), .010, "frame", sides=14)
        profile = tuple(spline(outline, closed=True, steps=11))
        vertices = []
        for radius, y in ((1, .089), (1, .119), (.95, .131), (.71, .143), (.29, .148)):
            for point in profile:
                p = center + radius * (point - center)
                vertices.append((p.x, sign * y, p.y))
        n = len(profile)
        faces = [(row * n + i, row * n + ((i + 1) % n),
                  (row + 1) * n + ((i + 1) % n), (row + 1) * n + i)
                 for row in range(4) for i in range(n)]
        faces.extend((tuple(reversed(range(n))), tuple(range(4 * n, 5 * n))))
        api.mesh(f"{label} pressed side electrical/tool cover", vertices, faces, "paint")
        api.tube(f"{label} fine gold side cover border",
                 [(p.x, sign * .132, p.y)
                  for p in (center + .93 * (point - center) for point in profile)],
                 .00072, "toolbox_bead", cyclic=True, sides=8)
        basis = Matrix(((-sign, 0, 0), (0, 0, sign), (0, 1, 0)))
        wing = [(-.490, .560), (-.463, .558), (-.450, .566), (-.418, .566), (-.405, .558),
                (-.377, .560), (-.389, .550), (-.413, .545), (-.422, .527), (-.446, .527),
                (-.456, .545), (-.479, .550)]
        badge = api.mesh(f"{label} pressed winged toolbox badge", [(x, sign * .151, z) for x, z in wing],
                         [tuple(range(len(wing))) if sign < 0 else tuple(reversed(range(len(wing))))], "steel")
        badge.modifiers.new("Pressed badge thickness", "SOLIDIFY").thickness = .0012
        api.box(f"{label} black badge face", (-.434, sign * .1522, .548),
                (.042, .0025, .023), "black", .002)
        api.letters(f"{label} toolbox BULLET lettering", "BULLET", (-.434, sign * .154, .552),
                    .0086, "chrome", basis, depth=.00027)
        api.letters(f"{label} toolbox 350 lettering", "350", (-.434, sign * .154, .541),
                    .0082, "chrome", basis, depth=.00027)
        api.cylinder(f"{label} side cover lock", (-.359, sign * .128, .627),
                     (-.359, sign * .145, .627), .0085, "chrome", 30)


def build(api):
    frame(api)
    rear_wing(api)
    toolbox(api)
    saddle(api)
    tank(api)
