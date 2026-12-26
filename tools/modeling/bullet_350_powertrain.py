"""Visible UCE castings, kick start, and exhaust for the Indian BS6 Bullet 350."""
from math import cos, sin, tau

from mathutils import Matrix

from bullet_350_body import REAR_SIGNAL_HEIGHT, TAIL_LAMP_HEIGHT


def _spline(points, steps=7, closed=False):
    """Sample a Catmull-Rom curve with shared endpoints."""
    result = []
    count = len(points)

    def point(index):
        return points[index % count] if closed else points[min(count - 1, max(0, index))]

    for i in range(count if closed else count - 1):
        p0, p1, p2, p3 = (point(i + offset) for offset in (-1, 0, 1, 2))
        for j in range(steps):
            t = j / steps
            result.append(tuple(
                .5 * (2 * b + t * ((c - a) + t * (
                    (2 * a - 5 * b + 4 * c - d) + t * (3 * b - a - 3 * c + d))))
                for a, b, c, d in zip(p0, p1, p2, p3)
            ))
    if not closed:
        result.append(points[-1])
    return result


def _rings(api, name, outline, sections, material):
    """Loft a closed outline through precomputed three-dimensional transforms."""
    verts = [section(a, b) for section in sections for a, b in outline]
    side_count = len(outline)
    faces = [tuple(reversed(range(side_count)))]
    for row in range(len(sections) - 1):
        for index in range(side_count):
            first = row * side_count + index
            next_one = row * side_count + (index + 1) % side_count
            faces.append((first, next_one, next_one + side_count, first + side_count))
    faces.append(tuple(range((len(sections) - 1) * side_count, len(sections) * side_count)))
    return api.mesh(name, verts, faces, material)


def _housing(api, name, outline, center, depth_profile, material):
    """Polished lateral cover with a domed face and a flat mating edge."""
    center_x, center_z = center
    sections = [
        lambda x, z, y=y, scale=scale: (
            center_x + x * scale, y, center_z + z * scale,
        )
        for y, scale in depth_profile
    ]
    return _rings(api, name, _spline(outline, 8, closed=True), sections, material)


def _hex_head(api, name, x, z, side, y, radius=.006):
    api.cylinder(name + " seat", (x, y - side * .003, z), (x, y, z),
                 radius * 1.15, "iron", sides=24, bevel=.00045)
    api.cylinder(name, (x, y, z), (x, y + side * .006, z),
                 radius, "steel", sides=6, bevel=.0006)


def _cooling_castings(api):
    cast_alloy = api.material("uce_cast_alloy", (.35, .36, .36), .78, .43)
    head_polish = api.material("uce_polished_head", (.66, .68, .70), .96, .19)
    fin_black = api.material("uce_barrel_coating", (.031, .037, .039), .43, .43)
    fin_outline = _spline((
        (.96, 0), (.88, .64), (.57, .91), (-.25, .97), (-.77, .78),
        (-1.0, .30), (-1.0, -.30), (-.77, -.78), (-.25, -.97),
        (.57, -.91), (.88, -.64),
    ), 7, closed=True)
    def section(z, sx, sy):
        return lambda x, y: (.080 + x * sx, y * sy, z)

    def fin(name, z, sx, sy, finish):
        profiles = [section(z + rise, sx * scale, sy * scale) for rise, scale in (
            (-.0027, .951), (-.0013, .995), (.0008, 1.0), (.0026, .969))]
        _rings(api, name, fin_outline, profiles, finish)

    _rings(api, "Exposed lower alloy cylinder neck", fin_outline, [
        section(.408, .099, .081), section(.440, .095, .080),
        section(.490, .063, .065), section(.528, .078, .076),
    ], cast_alloy)
    for i in range(4):
        fin(f"Alloy neck cast rib {i + 1}", .442 + .015 * i,
            .096 - .006 * i, .082 - .003 * i, cast_alloy)
    _rings(api, "UCE short black cylinder barrel", fin_outline, [
        section(.505, .078, .072), section(.542, .079, .078), section(.590, .080, .081),
    ], fin_black)
    for i in range(6):
        fin(f"Barrel cooling fin {i + 1:02d}", .515 + .011 * i,
            .094 + .002 * i, .089 + .001 * i, fin_black)

    _rings(api, "Vented cast cylinder head", fin_outline, [
        section(.564, .083, .075), section(.595, .106, .086),
        section(.663, .116, .101), section(.694, .090, .084),
    ], fin_black)
    for i in range(8):
        fin(f"Polished cylinder head cooling fin {i + 1:02d}", .576 + .0126 * i,
            .094 + .005 * i, .089 + .0024 * i, head_polish)
    for x in (.025, .121):
        api.box("Upper rocker cover seam", (x, 0, .684), (.091, .170, .009),
                "iron", bevel=.004)
        api.box("Machined rocker cover lower flange", (x, 0, .689), (.089, .166, .009),
                head_polish, bevel=.004)
        api.sphere("Rounded polished rocker cap", (x, 0, .694),
                   (.0435, .077, .020), head_polish, segments=48, rings=20)
        for side in (-1, 1):
            api.cylinder("Hex rocker-cover cap screw", (x, side * .051, .705),
                         (x, side * .051, .711), .0052, "steel", sides=6, bevel=.0007)
    for x in (.009, .109):
        api.tube("Cast right pushrod gallery web", _spline(((x - .009, -.066, .440),
                 (x, -.071, .482), (x + .005, -.087, .560), (x + .009, -.104, .635))),
                 .007, fin_black, sides=14)
    api.box("EFI-350 cast engine identification plate", (.078, -.085, .470),
            (.074, .010, .047), cast_alloy, bevel=.006)
    badge_basis = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
    api.letters("Stamped EFI-350 engine identification", "EFI-350", (.078, -.091, .471), .013,
                "iron", badge_basis, depth=.00024)
    api.cylinder("Spark plug hex", (.088, .091, .617), (.088, .113, .627),
                 .008, "steel", sides=6)
    api.cylinder("Spark plug porcelain", (.088, .110, .627), (.088, .122, .633),
                 .006, "white", sides=20)
    api.tube("Spark plug boot and ignition lead", _spline((
        (.088, .121, .633), (.087, .137, .645), (.054, .128, .674),
        (-.005, .087, .683), (-.082, .065, .693),
    )), .0055, "rubber", sides=12)
    api.box("Ignition coil under tank", (-.104, .049, .695),
            (.052, .038, .027), "black", .004)
    api.tube("Ignition coil low-voltage feed", _spline(((-.115, .035, .684),
             (-.151, .033, .677), (-.188, .018, .665), (-.224, -.033, .620))),
             .0023, "rubber", sides=12)


def _crankcase(api):
    # The gearbox shares the crankcase with the cylinder. The visible flanges,
    # primary case and timing cover each keep their own seams and contours.
    case_xz = (
        (.187, .370), (.160, .261), (.084, .232), (-.073, .238),
        (-.174, .250), (-.238, .299), (-.224, .377), (-.155, .418),
        (-.078, .433), (-.016, .468), (.083, .472), (.148, .430),
    )
    case_outline = tuple((x + .030, z - .335) for x, z in case_xz)
    _housing(api, "UCE cast crankcase and gearbox", case_outline, (-.030, .335),
             ((-.105, .88), (-.091, .98), (-.075, 1), (.075, 1), (.091, .98), (.106, .89)),
             "alloy")
    _housing(api, "Crankcase horizontal parting gasket", case_outline, (-.030, .335),
             ((-.002, 1.005), (.002, 1.005)), "iron")
    api.box("Wet sump protection casting", (-.025, 0, .221), (.267, .161, .045), "alloy",
            bevel=.017)
    for width in (.033, .055, .072):
        for side in (-1, 1):
            api.tube("Casting web beside oil sump", ((.104, side * width, .228),
                     (-.129, side * width, .228), (-.162, side * width, .250)),
                     .004, "alloy", sides=14)
    api.cylinder("Drain plug recessed hex", (-.010, 0, .202), (-.010, 0, .195),
                 .013, "steel", sides=6, bevel=.001)
    primary_xz = (
        (.158, .366), (.139, .292), (.074, .262), (-.050, .259),
        (-.148, .253), (-.215, .280), (-.233, .349), (-.211, .410),
        (-.153, .433), (-.095, .408), (-.051, .428), (.025, .440), (.116, .411),
    )
    primary_outline = tuple((x + .045, z - .335) for x, z in primary_xz)
    _housing(api, "Left primary pressed gasket", primary_outline, (-.045, .335),
             ((.094, .992), (.113, 1.005)), "iron")
    _housing(api, "Left polished primary drive cover", primary_outline, (-.045, .335),
             ((.109, 1), (.123, 1), (.144, .979), (.164, .913), (.174, .700), (.180, .10)),
             "alloy")
    timing_xz = (
        (.161, .355), (.141, .289), (.089, .257), (.011, .250),
        (-.077, .265), (-.157, .262), (-.209, .292), (-.219, .343),
        (-.192, .389), (-.138, .402), (-.085, .384), (-.047, .421),
        (.038, .447), (.105, .423), (.145, .393),
    )
    timing_outline = tuple((x + .036, z - .333) for x, z in timing_xz)
    _housing(api, "Right timing cover gasket", timing_outline, (-.036, .333),
             ((-.110, 1.0), (-.119, 1.004)), "iron")
    _housing(api, "Right polished timing and gearbox cover", timing_outline, (-.036, .333),
             ((-.115, 1), (-.133, 1), (-.152, .974), (-.170, .92), (-.182, .70), (-.186, .10)),
             "alloy")
    for side, studs in (
        (1, ((.142, .359), (.093, .283), (.016, .275), (-.080, .279),
             (-.170, .274), (-.211, .320), (-.193, .392), (-.104, .395), (.059, .414))),
        (-1, ((.143, .353), (.118, .297), (.053, .268), (-.027, .268),
              (-.093, .281), (-.158, .282), (-.199, .316), (-.186, .359),
              (-.137, .382), (-.061, .385), (.038, .426))),
    ):
        for x, z in studs:
            _hex_head(api, "Crankcase-cover fastener", x, z, side, side * .156, radius=.0048)
    api.sphere("Left deep rounded primary-clutch dome", (-.145, .165, .342),
               (.079, .034, .076), "alloy", segments=72, rings=38)
    api.torus("Left circular primary-clutch register", (-.145, .181, .342), .068, .0017,
              "steel", axis=(0, 1, 0), steps=84)
    api.sphere("Right oval gearbox inspection cap", (-.153, -.172, .325),
               (.052, .016, .033), "alloy", segments=56, rings=28)
    api.cylinder("Right round ignition service cover", (-.013, -.178, .370),
                 (-.013, -.194, .370), .032, "alloy", sides=64, bevel=.004)
    api.torus("Right ignition service cover register", (-.013, -.194, .370), .028,
              .0014, "steel", axis=(0, 1, 0), steps=72)
    for x, side in ((.107, -1), (.083, 1)):
        api.cylinder("Round cast RE monogram boss", (x, side * .172, .365),
                     (x, side * .185, .365), .025, "alloy", sides=64, bevel=.0035)
        api.torus("RE monogram circular casting lip", (x, side * .184, .365), .021,
                  .0012, "alloy", axis=(0, 1, 0), steps=64)
        basis = Matrix(((-side, 0, 0), (0, 0, side), (0, 1, 0)))
        api.letters("Raised RE crankcase casting", "RE", (x, side * .185, .365), .019,
                    "alloy", basis, depth=.0009)
    api.cylinder("Oil fill neck", (-.060, -.093, .386), (-.060, -.106, .417),
                 .0135, "alloy", sides=36)
    api.cylinder("Black knurled oil dipstick", (-.060, -.106, .416),
                 (-.060, -.109, .434), .015, "black", sides=32)
    for i in range(18):
        angle = i * tau / 18
        x, y = -.060 + .014 * cos(angle), -.108 + .014 * sin(angle)
        api.cylinder("Dipstick knurl", (x, y, .420), (x, y, .432),
                     .001, "iron", sides=8, bevel=.00028)
    for x, z in ((.171, .256), (-.236, .262)):
        api.box("Through-bolt engine mount", (x, 0, z), (.048, .127, .041),
                "frame", bevel=.009)
        api.cylinder("Engine cradle through bolt", (x, -.084, z), (x, .084, z),
                     .010, "steel", sides=16, bevel=.0013)


def _fuel_injection(api):
    flange_z = .514
    api.cylinder("Rear cylinder EFI spigot", (-.012, 0, flange_z), (-.104, 0, flange_z),
                 .025, "rubber", sides=42, bevel=.0037)
    api.cylinder("EFI throttle body bore housing", (-.100, 0, flange_z),
                 (-.177, 0, flange_z - .003), .030, "alloy", sides=56, bevel=.004)
    api.cylinder("Airbox intake coupler", (-.172, 0, flange_z - .003),
                 (-.222, 0, .507), .034, "rubber", sides=48, bevel=.0039)
    for x in (-.099, -.177, -.212):
        api.torus("EFI hose clamp band", (x, 0, flange_z - .002), .029, .0018,
                  "steel", axis=(1, 0, 0), steps=64)
    api.cylinder("Fuel injector boss", (-.119, 0, .535), (-.126, -.025, .574),
                 .011, "iron", sides=32)
    api.cylinder("Fuel injector solenoid", (-.125, -.026, .572),
                 (-.129, -.034, .587), .009, "steel", sides=32)
    api.box("Injector plug with lock tab", (-.136, -.042, .582),
            (.022, .018, .021), "black", bevel=.0035)
    # The pressure line uses a distinct barb and elbow. The black connector
    # beside the injector is the solenoid wiring plug.
    api.box("In-tank EFI pump mounting pad", (-.135, -.044, .729),
            (.080, .061, .031), "paint", .006)
    api.box("EFI fuel pump flange and seal", (-.135, -.044, .712),
            (.071, .054, .008), "black", .004)
    for x in (-.162, -.135, -.108):
        for y in (-.063, -.025):
            api.cylinder("Fuel pump flange screw", (x, y, .706), (x, y, .712),
                         .0033, "steel", 12, .0005)
    api.cylinder("Fuel-pump outlet spigot", (-.150, -.052, .710), (-.150, -.052, .695),
                 .0060, "steel", 24)
    api.tube("EFI quick-release elbow", ((-.150, -.052, .697), (-.150, -.054, .691),
             (-.148, -.058, .685), (-.143, -.061, .682)), .0070, "black", sides=18)
    api.cylinder("Injector fuel inlet collar", (-.126, -.032, .585),
                 (-.125, -.049, .594), .0065, "steel", 24)
    api.tube("Tank pump to injector pressure hose", _spline((
             (-.145, -.060, .683), (-.134, -.071, .660), (-.128, -.077, .634),
             (-.125, -.071, .612), (-.124, -.058, .599), (-.125, -.049, .594)), 8),
             .0047, "rubber", sides=14)
    api.cylinder("Injector pressure hose crimp", (-.124, -.055, .597), (-.125, -.048, .594),
                 .0056, "steel", 24, .0005)
    api.box("Fuel-pump electrical socket", (-.111, -.033, .704),
            (.023, .020, .015), "black", .003)
    api.box("Rear harness junction", (-.232, -.042, .607),
            (.036, .027, .032), "black", .005)
    for name, points, diameter in (
        ("Fuel pump power lead", ((-.111, -.033, .702), (-.114, -.025, .671),
                                 (-.152, -.020, .657), (-.192, -.036, .642),
                                 (-.232, -.043, .618)), .0025),
        ("Injector signal lead", ((-.146, -.046, .580), (-.162, -.046, .582),
                                 (-.200, -.045, .603), (-.230, -.045, .606)), .0021),
        ("Crank sensor harness", ((.126, -.138, .367), (.158, -.129, .407),
                                 (.126, -.116, .449), (.034, -.105, .456),
                                 (-.126, -.074, .473), (-.232, -.042, .598)), .0032),
        ("Crankcase breather to intake box", ((-.127, .067, .420), (-.138, .072, .444),
                                             (-.182, .047, .466), (-.217, .031, .490)), .0045),
        ("Main harness to rear deck", ((-.232, -.042, .607), (-.269, -.056, .666),
                                      (-.359, -.090, .701), (-.523, -.108, .694),
                                      (-.706, -.101, .687), (-.817, -.082, .658),
                                      (-.916, -.052, .622), (-.976, -.027, .612),
                                      (-1.040, 0, TAIL_LAMP_HEIGHT - .017)), .0032),
    ):
        api.tube(name, _spline(points, 8), diameter, "rubber", sides=12)
    api.cylinder("Breather spigot at crankcase", (-.127, .057, .416),
                 (-.128, .069, .422), .0058, "iron", 16)
    api.cylinder("Crank sensor case grommet", (.125, -.133, .361),
                 (.131, -.141, .370), .005, "black", 16)
    api.box("EFI air-cleaner case behind intake coupler", (-.253, 0, .520),
            (.098, .130, .105), "black", .014)
    api.box("Airbox service cover and joint", (-.274, .061, .521),
            (.065, .016, .071), "iron", .0045)
    api.box("Rear lamp loom weatherproof connector", (-.983, 0, REAR_SIGNAL_HEIGHT),
            (.040, .030, .023), "black", .004)
    for side in (-1, 1):
        api.tube("Rear indicator wire inside carrier", _spline(((-.983, 0, REAR_SIGNAL_HEIGHT),
                 (-.987, side * .031, REAR_SIGNAL_HEIGHT), (-.987, side * .062, REAR_SIGNAL_HEIGHT))),
                 .0017, "black", sides=10)


def _exhaust(api):
    hot_steel = api.material("exhaust_heat_tinted_chrome", (.59, .525, .43), .88, .29)
    dark_pipe = api.material("exhaust_interior", (.045, .043, .037), .62, .65)
    flange = ((.148, -.050, .598), (.191, -.077, .596))
    api.cylinder("Exhaust port stub and seal", *flange, .034, "iron", sides=60)
    header_controls = (
        (.175, -.067, .597), (.225, -.119, .590), (.269, -.160, .548),
        (.283, -.174, .480), (.276, -.177, .429), (.247, -.179, .315), (.210, -.183, .258),
        (.146, -.184, .242), (.037, -.186, .233), (-.122, -.190, .231),
        (-.253, -.188, .235), (-.409, -.182, .245),
    )
    header = _spline(header_controls, 8)
    api.tube("Swept chrome exhaust header", header, .023, "chrome", sides=40)
    api.torus("Heat-tinted headpipe retaining rim", (.194, -.082, .595),
              .027, .0033, hot_steel, axis=(.85, -.52, 0), steps=84)
    for z in (.568, .621):
        api.cylinder("Header clamp bolt", (.156, -.052, z), (.191, -.079, z),
                     .0054, "steel", sides=6)
    catalyst = _spline((
        (.282, -.172, .502, .024), (.283, -.174, .481, .034),
        (.279, -.176, .460, .039), (.271, -.177, .416, .037),
        (.266, -.178, .389, .033), (.261, -.178, .373, .024),
    ), 8)
    api.tube("BS6 catalytic converter case", [pt[:3] for pt in catalyst],
             [pt[3] for pt in catalyst], "chrome", sides=42)
    api.cylinder("Oxygen sensor threaded bung", (.267, -.157, .552),
                 (.254, -.140, .578), .008, "steel", sides=6, bevel=.001)
    api.tube("Oxygen sensor wire", _spline((
        (.254, -.140, .578), (.215, -.118, .602),
        (.175, -.092, .633), (.149, -.067, .686),
        (.063, -.046, .696), (-.087, -.031, .686),
        (-.160, -.024, .671), (-.232, -.042, .616),
    )), .003, "rubber", sides=12)
    silencer = _spline((
        (-.335, -.183, .241, .0255), (-.376, -.181, .244, .028),
        (-.425, -.177, .250, .043), (-.487, -.176, .253, .048),
        (-.710, -.173, .263, .049), (-.904, -.169, .270, .044),
        (-.986, -.165, .275, .034), (-1.031, -.164, .277, .030),
        (-1.074, -.163, .279, .030), (-1.089, -.163, .280, .031),
    ), 7)
    verts, faces = [], []
    sides = 72
    # Continue around the tail lip into an actual bore. The end stays hollow.
    for x, y, z, r in silencer + [
        (-1.091, -.163, .280, .028), (-1.088, -.163, .280, .023),
        (-1.073, -.163, .280, .022), (-1.049, -.163, .278, .022),
    ]:
        for step in range(sides):
            angle = step * tau / sides
            verts.append((x, y + r * cos(angle), z + r * sin(angle)))
    for row in range(len(verts) // sides - 1):
        for step in range(sides):
            a = row * sides + step
            b = row * sides + (step + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    muffler = api.mesh("Tapered chrome muffler with recessed outlet", verts, faces, "chrome")
    muffler.data.materials.append(dark_pipe)
    for face in muffler.data.polygons:
        if face.index >= (len(silencer) + 1) * sides:
            face.material_index = 1
    api.cylinder("Deep exhaust outlet baffle", (-1.048, -.163, .278),
                 (-1.046, -.163, .278), .0215, dark_pipe, sides=64, bevel=.0006)
    api.torus("Silencer neck band", (-.377, -.181, .244), .0275, .0023,
              "steel", axis=(1, 0, 0), steps=72)
    api.box("Exhaust silencer hanger", (-.542, -.141, .315), (.053, .025, .109),
            "frame", bevel=.008, rotation=(.49, 0, 0))
    _hex_head(api, "Silencer hanger screw", -.542, .290, -1, -.154, .0068)


def _controls(api):
    pedal_steel = api.material("pressed_steel_pedal", (.30, .32, .33), .80, .38)
    for side in (-1, 1):
        api.tube("Rider footrest hanger", ((-.125, side * .070, .264),
                 (-.120, side * .162, .273), (-.125, side * .227, .263)),
                 .014, "frame", sides=22)
        api.cylinder("Folding footrest pin", (-.141, side * .224, .263),
                     (-.112, side * .224, .263), .009, "steel", sides=18)
        api.cylinder("Rider footrest steel core", (-.124, side * .219, .264),
                     (-.124, side * .300, .264), .015, "steel", sides=32)
        api.cylinder("Ribbed rider footrest sleeve", (-.124, side * .229, .264),
                     (-.124, side * .302, .264), .022, "rubber", sides=48, bevel=.003)
        for index in range(8):
            api.torus("Footrest moulded tread", (-.124, side * (.235 + .008 * index), .264),
                      .021, .0018, "rubber", axis=(0, 1, 0), steps=44, sides=8)
    # Left heel-toe shift. The shifter pivot emerges from the primary case above the hanger.
    api.cylinder("Shift spindle and collar", (-.120, .158, .287), (-.120, .212, .287),
                 .014, "steel", sides=36, bevel=.0013)
    api.tube("Chrome forward shift arm", _spline((
        (-.120, .210, .287), (-.078, .222, .279),
        (-.015, .230, .279), (.035, .236, .294),
    )), .0087, "chrome", sides=26)
    api.tube("Chrome heel shift arm", _spline((
        (-.120, .210, .287), (-.164, .220, .285), (-.228, .233, .294),
    )), .0092, "chrome", sides=26)
    for x, z, label in ((.035, .294, "Toe"), (-.228, .294, "Heel")):
        api.cylinder(label + " shift contact core", (x, .235, z), (x, .283, z),
                     .008, "steel", sides=32)
        api.cylinder(label + " shift contact rubber", (x, .238, z), (x, .279, z),
                     .013, "rubber", sides=36, bevel=.0023)
        for i in range(6):
            api.torus(label + " shift grip rib", (x, .240 + .0065 * i, z), .0128, .0015,
                      "rubber", axis=(0, 1, 0), steps=36, sides=8)
    # The right pedal drives a transverse shaft. The long rod and fixed cam
    # lever run on the left beside the drum and sprocket of this UCE assembly.
    shaft_x, shaft_z = -.272, .283
    api.cylinder("Rear brake pedal through shaft", (shaft_x, -.211, shaft_z),
                 (shaft_x, .123, shaft_z), .011, "steel", sides=36)
    for side in (-1, 1):
        api.box("Rear brake shaft frame hanger", (shaft_x, side * .077, .290),
                (.037, .025, .064), "frame", bevel=.008)
        api.cylinder("Rear brake bronze shaft bushing", (shaft_x, side * .061, shaft_z),
                     (shaft_x, side * .089, shaft_z), .016, "iron", sides=34)
    api.tube("Right brake lever swept arm", _spline((
        (shaft_x, -.208, shaft_z), (-.223, -.226, .285), (-.152, -.244, .283),
        (-.044, -.249, .283), (.021, -.260, .274), (.059, -.266, .275),
    )), .0088, "chrome", sides=28)
    api.box("Right brake stamped tread backing", (.064, -.272, .275), (.045, .043, .008),
            pedal_steel, bevel=.0035, rotation=(0, -.17, 0))
    api.box("Right brake moulded rubber tread", (.065, -.272, .281), (.045, .040, .011),
            "rubber", bevel=.004, rotation=(0, -.17, 0))
    for longitudinal in (-.012, -.006, 0, .006, .012):
        api.box("Right brake moulded tread rib", (.065 + longitudinal, -.272,
                .287 + longitudinal * .17), (.0026, .034, .0022), "rubber",
                bevel=.0007, rotation=(0, -.17, 0))
    rod_front = (-.288, .120, .214)
    rod_rear = (-.629, .120, .236)
    cam_center = (-.672, .106, .267)
    api.tube("Left rear brake shaft transfer crank",
             ((shaft_x, .112, shaft_z), (-.277, .116, .250), rod_front),
             .0075, "steel", sides=18)
    api.cylinder("Left rear brake rod clevis pivot", (rod_front[0], .108, rod_front[2]),
                 (rod_front[0], .132, rod_front[2]), .0048, "steel", sides=22)
    api.cylinder("Left rear brake straight pull rod", rod_front, rod_rear,
                 .0034, "steel", sides=16, bevel=.0006)
    api.cylinder("Left drum operating cam spindle", (cam_center[0], .067, cam_center[2]),
                 cam_center, .0078, "steel", sides=28)
    api.tube("Left drum outer fixed brake cam lever",
             (cam_center, (-.656, .113, .247), rod_rear), .0069, "steel", sides=18)
    api.cylinder("Drum brake rod adjuster hex", (-.621, .120, .236),
                 (-.636, .120, .236), .0062, "steel", sides=6, bevel=.0009)
    api.cylinder("Kick-start shaft", (-.183, -.158, .350), (-.183, -.205, .350),
                 .014, "steel", sides=42)
    api.tube("Folded kick-start lever", _spline((
        (-.183, -.202, .350), (-.206, -.218, .380), (-.245, -.224, .434),
        (-.260, -.231, .476), (-.269, -.224, .499),
    )), .011, "chrome", sides=30)
    api.cylinder("Kick lever folding foot boss", (-.269, -.217, .498),
                 (-.269, -.264, .498), .0102, "steel", sides=30)
    api.cylinder("Kick-start cushion sleeve", (-.269, -.226, .498),
                 (-.269, -.276, .498), .0166, "rubber", sides=44, bevel=.003)
    for i in range(6):
        api.torus("Kick-start rubber contour", (-.269, -.231 - .008 * i, .498),
                  .0163, .00135, "rubber", axis=(0, 1, 0), steps=42, sides=9)


def build(api):
    _crankcase(api)
    _cooling_castings(api)
    _fuel_injection(api)
    _exhaust(api)
    _controls(api)
