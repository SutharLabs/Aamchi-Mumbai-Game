"""Build the Gabriel telescopic damper stack for the Activa SCV110LI.

The F-17-2 fiche identifies the assemblies and the separate service parts.
The hidden lengths and fits below are modeling dimensions, referenced to the
existing crown, axle and slider envelope of the game asset.
"""

from math import cos, sin, tau

from mathutils import Vector


def _profile(v, name, outline, place, finish, *, segments=16, hollow=True):
    """Revolve an axial section with either a continuous bore or end caps."""
    angles = [tau * index / segments for index in range(segments)]
    vertices = [
        place(height, radius * cos(angle), radius * sin(angle))
        for height, radius in outline for angle in angles
    ]
    faces = []
    row_count = len(outline) if hollow else len(outline) - 1
    for row in range(row_count):
        start = row * segments
        following = ((row + 1) % len(outline)) * segments
        for index in range(segments):
            next_index = (index + 1) % segments
            faces.append((start + index, start + next_index,
                          following + next_index, following + index))
    if not hollow:
        faces.extend((tuple(reversed(range(segments))),
                      tuple(range(len(vertices) - segments, len(vertices)))))
    return v.mesh(name, vertices, faces, finish, smooth=segments > 6)


def _coil(v, name, place, start, end, turns, radius, wire):
    """Make the concealed coil light enough for the combined steering mesh."""
    wire_sides = 5
    steps = turns * 7
    centers = []
    radials = []
    for index in range(steps + 1):
        t = index / steps
        height = start + t * (end - start)
        angle = turns * tau * t
        axis = Vector(place(height, 0, 0))
        center = Vector(place(height, radius * cos(angle), radius * sin(angle)))
        centers.append(center)
        radials.append((center - axis).normalized())
    vertices = []
    for index, (center, radial) in enumerate(zip(centers, radials)):
        tangent = (centers[min(index + 1, steps)] - centers[max(index - 1, 0)]).normalized()
        across = tangent.cross(radial).normalized()
        for side in range(wire_sides):
            angle = side * tau / wire_sides
            vertices.append(center + wire * (cos(angle) * radial + sin(angle) * across))
    faces = []
    for row in range(steps):
        start_row = row * wire_sides
        for side in range(wire_sides):
            next_side = (side + 1) % wire_sides
            faces.append((start_row + side, start_row + next_side,
                          start_row + wire_sides + next_side, start_row + wire_sides + side))
    faces.extend((tuple(reversed(range(wire_sides))),
                  tuple(range(len(vertices) - wire_sides, len(vertices)))))
    return v.mesh(name, vertices, faces, "steel", smooth=True)


def build_front_fork(v, front, axis_x, caster, crown_height=.758, fork_offset=.038):
    """Install both serviceable forks, their shared axle and the F-11 reflectors."""
    front_x, _, front_z = front
    caster_cos, caster_sin = cos(caster), sin(caster)
    for side in (-1, 1):
        y = side * .069
        hand = "left" if side < 0 else "right"
        case_number = "51520-K0P-D01" if side < 0 else "51420-K0P-D01"

        def place(height, ahead, across):
            return (axis_x(height) + fork_offset + ahead * caster_cos,
                    y + across, height + ahead * caster_sin)

        def part(label, outline, finish, *, segments=16, hollow=True):
            return _profile(v, f"Fork | {hand} {label}", outline, place, finish,
                            segments=segments, hollow=hollow)

        part(f"bottom case {case_number} with machined seal pocket",
             ((.268, .016), (.286, .0185), (.328, .019), (.414, .020),
              (.448, .0211), (.461, .0224), (.465, .0216), (.465, .0184),
              (.457, .0184), (.447, .0167), (.428, .0145), (.328, .0144),
              (.295, .012), (.284, .009), (.276, .0047), (.268, .0047)), "steel", segments=20)
        part("sliding pipe 51410-K0P-D01 with open damper bore",
             ((.385, .0126), (.391, .013), (crown_height - .005, .013),
              (crown_height, .0124), (crown_height, .0107), (.408, .0107),
              (.389, .0104), (.385, .0097)), "chrome", segments=20)
        part("dust wiper 51425-K14-C01",
             ((.460, .0193), (.463, .0216), (.468, .0204), (.471, .0178),
              (.471, .0132), (.467, .0131), (.460, .0135)), "trim", segments=20)
        part("oil seal 51490-K14-C01",
             ((.448, .0165), (.450, .0174), (.457, .0179), (.458, .0173),
              (.458, .0131), (.453, .0131), (.448, .0134)), "trim")
        part("oil seal stopper ring 90651-K14-C01",
             ((.4582, .0175), (.4595, .0182), (.4595, .0147), (.4582, .0147)), "steel")
        part("front fork cap bolt 90123-K0P-D01",
             ((crown_height - .015, .0090), (crown_height - .005, .0090),
              (crown_height - .004, .0109), (crown_height, .0109)), "steel",
             segments=6, hollow=False)
        part("fork cap O-ring 91351-K14-C01",
             ((crown_height - .0080, .0090), (crown_height - .0074, .0106),
              (crown_height - .0058, .0106), (crown_height - .0052, .0090)), "trim")
        part("damper seat pipe 51440-K0P-D01",
             ((.284, .0052), (.304, .0052), (.327, .0045), (.441, .0045),
              (.450, .0080), (.466, .0095), (.471, .0088), (.471, .0030),
              (.452, .0030), (.435, .0027), (.288, .0027), (.284, .0032)), "steel")
        part("damper piston ring 51437-K14-C01",
             ((.464, .0093), (.4648, .0105), (.468, .0105), (.468, .0094)), "black_satin")
        part("hydraulic oil lock 51432-K14-C01",
             ((.289, .0080), (.295, .0110), (.307, .0102), (.331, .0075),
              (.331, .0051), (.309, .0051), (.289, .0053)), "cast_aluminium")
        part("damper retaining socket bolt 90116-K14-C01",
             ((.274, .0056), (.277, .0060), (.278, .0044), (.294, .0040)), "steel",
             segments=6, hollow=False)
        part("damper bolt sealing washer 90544-K14-C01",
             ((.277, .0045), (.277, .0070), (.279, .0070), (.279, .0045)), "steel")
        _coil(v, f"Fork | {hand} main spring 51401-K0P-D01", place,
              .477, crown_height - .017, 15, .0086, .0009)
        _coil(v, f"Fork | {hand} rebound spring 51412-K0P-D01", place,
              .394, .446, 6, .0078, .0008)

        # The base casting bends away from the stanchion axis to retain the proven axle station.
        v.tube(f"Fork | {hand} bottom case leading axle lug",
               (place(.299, 0, 0), (.611, y, .248), (front_x, y, front_z)),
               "steel", .021)
        v.ring(f"Fork | {hand} axle boss in cast lug", (front_x, side * .079, front_z),
               ((-.0035, .016), (.0035, .016), (.005, .0148)), "steel", segments=20)

        # F-11 side reflex reflector. Retain the fender-tested stay and optical datums.
        reflector_x, reflector_z = .595, .440
        v.tube(f"Fork reflector | {hand} folded stay tab",
               ((.582, side * .074, .474), (.581, side * .074, .445),
                (.586, side * .076, .428), (.590, side * .107, .428),
                (reflector_x, side * .1067, reflector_z)), "steel", .0035, smooth=False)
        v.ring(f"Fork reflector | {hand} black reflex base", (reflector_x, side * .1065, reflector_z),
               ((-.002, .0252), (.002, .0252)), "trim", segments=24)
        v.ring(f"Fork reflector | {hand} amber lens 33740-KTE-601",
               (reflector_x, side * .110, reflector_z),
               ((-.003, .0228), (.0015, .0232), (.003, .0223)), "orange", segments=24)

    def axle(height, ahead, across):
        return (front_x + ahead, height, front_z - across)

    _profile(v, "Front axle | single shouldered spindle through both fork lugs",
             ((-.087, .0055), (-.078, .0060), (.082, .0060), (.085, .0067)),
             axle, "steel", hollow=False)
    _profile(v, "Front axle | right spindle head",
             ((.082, .009), (.0845, .009), (.092, .0086)), axle, "steel", segments=6, hollow=False)
    _profile(v, "Front axle | left flat retaining washer",
             ((-.085, .0062), (-.085, .0124), (-.082, .0124), (-.082, .0062)), axle, "steel")
    _profile(v, "Front axle | left hex retaining nut",
             ((-.092, .0057), (-.092, .0087), (-.0905, .009), (-.085, .009),
              (-.085, .0057)), axle, "steel", segments=6)
