"""SCV110 II ID steering handle and controls from the F-9 and F-4-30 fiches."""

import math

from mathutils import Vector

from mumbai_street_vehicles import curve


CONTROL_EXITS = {
    "front_brake_rh": (.276, .151, 1.032),
    "front_brake_lh": (.279, -.133, 1.020),
    "rear_brake_lh": (.276, -.145, 1.025),
    "throttle_pull": (.260, .143, 1.010),
    "throttle_return": (.270, .131, 1.007),
    "switch_rh": (.227, .133, 1.022),
    "switch_lh": (.227, -.126, 1.030),
}

_CASTER = math.radians(27.5)
_STEM_AXIS = Vector((-math.sin(_CASTER), 0, math.cos(_CASTER)))
_STEM_TOP = Vector((.191, 0, .981))


def _round_profile(v, name, origin, axis, profile, finish, *, segments=16, hollow=False):
    """Turn a radius profile about the actual shaft or fastener axis."""
    origin, axis = Vector(origin), Vector(axis).normalized()
    radial = axis.orthogonal().normalized()
    across = axis.cross(radial)
    directions = [radial * math.cos(angle) + across * math.sin(angle)
                  for angle in (math.tau * index / segments for index in range(segments))]
    points = [origin + axis * length + direction * radius
              for length, radius in profile for direction in directions]
    faces = []
    ring_count = len(profile)
    for row in range(ring_count if hollow else ring_count - 1):
        here, there = row * segments, ((row + 1) % ring_count) * segments
        for column in range(segments):
            following = (column + 1) % segments
            faces.append((here + column, here + following, there + following, there + column))
    if not hollow:
        faces.extend((tuple(reversed(range(segments))),
                      tuple(range(len(points) - segments, len(points)))))
    return v.mesh(name, points, faces, finish, smooth=segments > 6)


def _handle_frame(v, ends):
    right, left = ends[1], ends[-1]
    side_path = ((.197, 0, 1.008), (.213, .057, 1.011), (.263, .092, 1.019),
                 (.318, .118, 1.027), (.271, .143, 1.035),
                 (.223, .170, 1.052), (.202, .188, 1.061))
    # Keep the outer supports behind the switches, with a single welded handle
    # joining both sides and a separate removable coupling below the weldment.
    right_half = [*side_path, right[0], right[1]]
    left_half = [(x, -y, z) for x, y, z in side_path[1:]] + [left[0], left[1]]
    v.tube("F9-1 | steering handle steel weldment 53100-K0P-D00",
           list(reversed(left_half)) + right_half, "black_satin", .010, smooth=False)
    _round_profile(v, "F9-1 | welded handle socket above the steering stem", _STEM_TOP, _STEM_AXIS,
                   ((-.015, .014), (-.015, .018), (.005, .018), (.022, .016),
                    (.022, .012), (-.015, .012)), "black_satin", hollow=True)
    _round_profile(v, "F9-2 | inner handle set collar 53124-KWP-900", _STEM_TOP, _STEM_AXIS,
                   ((-.013, .0107), (-.013, .0135), (-.007, .0145),
                    (.009, .0145), (.009, .0107)), "steel", hollow=True)
    _round_profile(v, "F9-7 | outer handle set collar 90502-KWP-900", (.195, .020, .982), (0, 1, 0),
                   ((0, .0053), (0, .0095), (.0045, .0095), (.0045, .0053)),
                   "steel", hollow=True)
    _round_profile(v, "F9-10 | M10 x 55 transverse set bolt 95801-10055-08",
                   (.195, -.0275, .982), (0, 1, 0),
                   ((0, .005), (.044, .005), (.055, .0045)), "steel", segments=12)
    _round_profile(v, "F9-10 | flanged hex bolt head", (.195, -.0265, .982), (0, -1, 0),
                   ((0, .009), (.0012, .009), (.0012, .0075), (.006, .0075)), "steel", segments=6)
    _round_profile(v, "F9-6 | special flange nut 90304-KTE-911", (.195, .0245, .982), (0, 1, 0),
                   ((0, .0051), (0, .009), (.0014, .009), (.0014, .0077),
                    (.0064, .0077), (.0064, .0051)), "steel", segments=6, hollow=True)
    for side in (-1, 1):
        x, y, z = .272, side * .138, 1.036
        v.box("F9-1 | welded control-side mounting tab", (x, y, z - .007),
              (.028, .019, .006), "black_satin", .002)
        v.tube("F9-1 | molded handle cover support sleeve",
               [(x, y, z), (.230, side * .168, 1.052), (.202, side * .188, 1.061)],
               "plastic", .0117, smooth=False)


def _grip(v, root, tip, side):
    direction = (tip - root).normalized()
    length = (tip - root).length
    inner = .0124 if side > 0 else .0103
    if side > 0:
        _round_profile(v, "F4-30-16 | throttle pipe inside rotating grip 53140-K44-V00",
                       root, direction,
                       ((-.011, .0103), (-.011, .0121), (length - .001, .0121),
                        (length - .001, .0103)), "plastic", hollow=True)
        _round_profile(v, "F4-30-16 | twin cable throttle reel and retaining flange",
                       root, direction,
                       ((-.017, .0104), (-.017, .017), (-.014, .017), (-.014, .014),
                        (-.010, .014), (-.010, .017), (-.007, .017), (-.007, .0104)),
                       "plastic", hollow=True)
    profile = [(0, inner), (0, .016), (.003, .017), (.008, .017)]
    for index in range(1, 9):
        offset = length * index / 9
        profile.extend(((offset - .0015, .0166), (offset, .0177), (offset + .0015, .0166)))
    profile.extend(((length - .004, .017), (length - .001, .016), (length - .001, inner)))
    label = ("F4-30-16 | right throttle rubber 53140-K44-V00" if side > 0
             else "F4-30-17 | left fixed hand grip 53166-KWB-600")
    _round_profile(v, label, root, direction, profile, "tire", segments=16, hollow=True)
    _round_profile(v, "F4-30-15 | snap-in handle end cover 53102-K0L-D00",
                   tip, direction, ((-.004, .0125), (-.0015, .0163), (0, .0158)),
                   "trim", segments=16)


def _switchgear(v):
    # Distinct front and rear halves make the real throttling cable reel
    # housing removable. The left switches are individually keyed inserts.
    v.box("F4-30-18 | upper throttle housing 53167-K0L-D00", (.203, .192, 1.070),
          (.052, .055, .029), "plastic", .005, tilt=.10)
    v.box("F4-30-19 | lower throttle housing 53168-K0L-D00", (.203, .192, 1.045),
          (.051, .053, .024), "plastic", .004, tilt=.08)
    v.box("F4-30-3 | recessed starter and engine stop cassette 35130-K0P-D01", (.176, .194, 1.068),
          (.012, .022, .025), "black_satin", .002, tilt=.14)
    v.box("F4-30-3 | red start and engine stop rocker", (.170, .194, 1.068),
          (.008, .017, .021), "red", .0025, tilt=.14)
    v.box("F4-30-20 | right lever dust boot 53171-KCC-900", (.225, .196, 1.045),
          (.031, .023, .021), "trim", .003)

    v.box("F4-30-21 | left lever cast bracket 53172-KWP-910", (.218, -.190, 1.049),
          (.051, .042, .038), "steel", .004)
    v.box("F4-30-22 | left lever bracket cover 53173-KWP-910", (.203, -.192, 1.060),
          (.051, .055, .050), "plastic", .006, tilt=.14)
    v.box("F4-30-23 | left handle clamp band 53173-K24-G00", (.224, -.175, 1.049),
          (.024, .027, .024), "black_satin", .003)
    v.box("F4-30 | left switch carrier recess", (.177, -.194, 1.060),
          (.013, .034, .043), "black_satin", .004, tilt=.14)
    for label, x, height, width, depth in (
        ("F4-30-4 | dimmer and passing rocker 35170-K0P-D01", .171, 1.078, .019, .010),
        ("F4-30-6 | turn signal slider 35200-KVT-911", .167, 1.060, .024, .009),
        ("F4-30-5 | horn button 35180-KWP-901", .165, 1.045, .020, .009),
    ):
        v.box(label, (x, -.195, height), (.009, width, depth), "trim", .002, tilt=.14)


def _lever(v, side):
    left = side < 0
    label = "F4-30-26 | left brake lever 53178-KWP-D00" if left else "F4-30-24 | right brake lever 53175-KWP-D00"
    profile = ((.197, .242, 1.047, .0065, .0048), (.216, .252, 1.047, .0062, .0037),
               (.240, .244, 1.045, .0054, .0033), (.274, .222, 1.042, .0044, .0031),
               (.312, .197, 1.038, .0041, .0030), (.337, .178, 1.036, .0062, .0042),
               (.345, .172, 1.035, .0056, .0039), (.349, .171, 1.035, .0021, .0019))
    angles = [index * math.tau / 10 for index in range(10)]
    rings = curve(profile, 1, closed=False)
    points = [(x + width * math.cos(angle), side * span, z + thickness * math.sin(angle))
              for span, x, z, width, thickness in rings for angle in angles]
    faces = [tuple(reversed(range(10)))]
    for ring in range(len(rings) - 1):
        for index in range(10):
            next_index = (index + 1) % 10
            faces.append((ring * 10 + index, ring * 10 + next_index,
                          (ring + 1) * 10 + next_index, (ring + 1) * 10 + index))
    faces.append(tuple(range(len(points) - 10, len(points))))
    if not left:
        faces = [tuple(reversed(face)) for face in faces]
    v.mesh(label, points, faces, "black_satin", smooth=True)

    pivot_label = "F4-30-38 | left lever pivot 90115-KPL-900" if left else "F4-30-40 | right lever pivot 90115-KZN-910"
    v.box("Handlebar | brake lever mounting perch", (.231, side * .198, 1.048),
          (.030, .025, .021), "black_satin", .003)
    _round_profile(v, pivot_label, (.240, side * .201, 1.046), (0, 0, 1),
                   ((-.013, .0025), (.011, .0025), (.011, .0049),
                    (.013, .0049), (.014, .0037)), "steel", segments=12)
    _round_profile(v, "F4-30-44 | 5 mm lever locknut 90304-KPL-900",
                   (.240, side * .201, 1.033), (0, 0, 1),
                   ((-.003, .0026), (-.003, .0043), (0, .0043), (0, .0026)),
                   "steel", segments=6, hollow=True)
    switch_label = ("F4-30-8 | left stop lamp microswitch 35340-KWP-911" if left
                    else "F4-30-7 | right stop lamp microswitch 35340-K0L-D01")
    v.box(switch_label, (.229, side * .173, 1.041), (.016, .014, .010), "black_satin", .0014)
    v.tube("Handlebar | stop switch actuator and terminal",
           [(.234, side * .177, 1.043), (.241, side * .181, 1.044)], "steel", .0015, smooth=False)


def _coil(v, name, origin, axis, radius, wire, length, turns):
    origin, axis = Vector(origin), Vector(axis).normalized()
    radial = axis.orthogonal().normalized()
    across = axis.cross(radial)
    points = []
    for index in range(turns * 10 + 1):
        fraction = index / (turns * 10)
        angle = fraction * turns * math.tau
        points.append(origin + axis * (length * fraction)
                      + radius * (radial * math.cos(angle) + across * math.sin(angle)))
    v.tube(name, points, "steel", wire, smooth=False)


def _brake_linkage(v):
    equalizer = (.242, -.177, 1.042)
    _round_profile(v, "F4-30-27 | CBS equalizer trunnion 53180-KWP-910", equalizer, (0, 0, 1),
                   ((-.006, .0048), (.005, .0048)), "steel", segments=12)
    for side_y in (-.184, -.170):
        v.box("F4-30-27 | cable seat on the CBS equalizer",
              (.244, side_y, 1.042), (.016, .012, .0045), "steel", .0013)
    v.box("F4-30-32 | equalizer stop block 53189-K24-900", (.268, -.163, 1.038),
          (.010, .011, .008), "black_satin", .0015)
    _coil(v, "F4-30-31 | CBS delay spring 53188-K24-900", (.253, -.177, 1.042),
          (1, .23, -.23), .0031, .0006, .013, 6)
    v.tube("F4-30-28 | parking brake lock arm 53185-KWP-910",
           [(.223, -.178, 1.037), (.210, -.181, 1.032), (.195, -.190, 1.030)],
           "steel", .0032, smooth=False)
    v.box("F4-30-29 | parking brake lock lever cover 53186-GBL-870", (.195, -.190, 1.030),
          (.019, .012, .007), "trim", .0019)
    _round_profile(v, "F4-30-39 | parking lock pivot 90115-KRP-980",
                   (.222, -.179, 1.037), (0, 0, 1),
                   ((-.005, .0022), (.002, .0022), (.002, .0036), (.004, .0036)),
                   "steel", segments=12)
    _coil(v, "F4-30-30 | parking lock arm return spring 53186-KWP-910", (.214, -.174, 1.035),
          (1, -.10, .14), .0028, .0005, .010, 5)
    _coil(v, "F4-30-33 | right lever return spring 53199-KZN-910", (.238, .200, 1.042),
          (0, 0, 1), .0036, .0006, .006, 4)


def _control_routes(v):
    routes = (
        ("F4-30-14 | right front brake cable 45450-K86-D33", (.242, .192, 1.044),
         (.254, .176, 1.042), "front_brake_rh", .0031),
        ("F4-30-13 | left CBS front cable 45440-K86-D33", (.252, -.170, 1.042),
         (.269, -.151, 1.033), "front_brake_lh", .0028),
        ("F4-30-9 | rear brake cable 43450-K0L-D01", (.252, -.184, 1.042),
         (.270, -.165, 1.035), "rear_brake_lh", .0030),
        ("F4-30-1 | throttle opening cable 17910-K0L-D01", (.212, .181, 1.048),
         (.237, .163, 1.032), "throttle_pull", .0023),
        ("F4-30-2 | throttle closing cable 17920-K0L-D01", (.222, .178, 1.044),
         (.249, .152, 1.026), "throttle_return", .0023),
    )
    for label, root, control, exit_key, radius in routes:
        start = Vector(root)
        direction = (Vector(control) - start).normalized()
        _round_profile(v, label + " | swaged ferrule", start, direction,
                       ((-.003, radius * 1.25), (.006, radius * 1.25), (.009, radius)),
                       "steel", segments=10)
        v.tube(label + " | routed outer jacket", curve([root, control, CONTROL_EXITS[exit_key]], 1, closed=False),
               "trim", radius, smooth=False)
    v.tube("F4-30-25 | CBS lever rod boot 53176-GBL-870",
           [(.251, -.176, 1.040), (.260, -.169, 1.039)], "trim", .0043, smooth=False)
    for side, exit_key in ((1, "switch_rh"), (-1, "switch_lh")):
        v.tube("Handlebar | switch cassette and brake stop loom",
               curve([(.185, side * .181, 1.060), (.216, side * .174, 1.044),
                      CONTROL_EXITS[exit_key]], 2, closed=False), "trim", .0022, smooth=False)


def build_handle_controls(v, grip_root, grip_tip):
    """Assemble F-9 and F-4-30 components in the moving steering group."""
    ends = {side: (Vector((grip_root[0], side * grip_root[1], grip_root[2])),
                   Vector((grip_tip[0], side * grip_tip[1], grip_tip[2]))) for side in (-1, 1)}
    _handle_frame(v, ends)
    _switchgear(v)
    for side, (root, tip) in ends.items():
        _grip(v, root, tip, side)
        _lever(v, side)
    _brake_linkage(v)
    _control_routes(v)
