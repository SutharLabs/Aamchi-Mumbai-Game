"""Author the loaded Mumbai cargo rickshaw from original geometry.

blender --background --factory-startup --python tools/modeling/mumbai_cargo_rickshaw.py -- [--output <directory>] [--render <directory>]
"""

import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import random
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mumbai_street_vehicles import Vehicle, cap, cm, curve, export_mesh, grid, material, mix, point


NAME = "CargoRickshaw"
FRONT_X = 1.280
REAR_X = -0.845
TRACK = 1.250
RADIUS = 0.246
FORK = (1.200, 0, .520)
WIPER = (1.436, -0.304, 1.169)
TAILGATE = (-1.621, 0, .685)
LOAD = (-.920, 0, .687)
OUTPUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-cargo-rickshaw-v001"


def finish_library(v):
    palette = {
        "paint": ("Faded depot green enamel", (.024, .258, .120), .43, .16),
        "green_low": ("Oxidized green chassis enamel", (.024, .171, .090), .54, .05),
        "green_light": ("Pressed green strengthening ribs", (.033, .317, .148), .48, .16),
        "green_dark": ("Recessed green door and tray seams", (.015, .105, .051), .61, .05),
        "rack": ("Weathered square tube", (.054, .043, .032), .81, .23),
        "rack_pale": ("Worn cage repairs", (.115, .088, .065), .76, .26),
        "rust": ("Oxide and exposed welds", (.235, .099, .043), .91, .04),
        "yellow": ("Faded brass yellow visibility band", (.64, .379, .051), .63, .13),
        "canvas": ("Off-white fairing and cotton ties", (.649, .603, .499), .82, 0),
        "box": ("Unbleached carton", (.382, .214, .099), .92, 0),
        "box_light": ("Sun bleached carton", (.477, .278, .116), .93, 0),
        "tape": ("Paper parcel tape", (.572, .397, .186), .68, .01),
        "rope": ("Jute tie and hitch", (.439, .336, .211), .91, 0),
        "dust": ("Warm road dust", (.280, .228, .166), .87, .02),
        "vinyl": ("Charcoal molded seat vinyl", (.033, .032, .029), .61, 0),
        "vinyl_inset": ("Pebbled driver seat panels", (.073, .068, .059), .77, 0),
        "vinyl_stitch": ("Warm gray vinyl seam", (.18, .15, .116), .88, 0),
        "dash": ("Fine grained charcoal instrument panel", (.032, .035, .032), .70, 0),
        "latch": ("Plate steel release handles", (.14, .155, .149), .67, .61),
        "lamp_reflector": ("Pressed bright aluminium reflector", (.53, .58, .62), .28, .62),
    }
    for key, (label, rgb, roughness, metallic) in palette.items():
        v.finish[key] = material(label, (*rgb, 1), roughness, metallic)
    shader = v.finish["glass"].node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (.51, .65, .61, 1)
    shader.inputs["Alpha"].default_value = .09
    shader.inputs["Roughness"].default_value = .13
    v.finish["headlamp_glass"] = material("Clear moulded headlamp cover", (.72, .81, .82, .29), .16)
    paint_surface(v.finish["paint"])


def paint_surface(paint):
    """Bake fine orange peel and larger sun fading into the cab and dropside enamel."""
    size = 128
    image = bpy.data.images.new("Maxima green enamel texture", width=size, height=size, alpha=False)
    rng = random.Random(57964)
    pixels = array("f")
    for y in range(size):
        for x in range(size):
            u, v = math.tau * x / size, math.tau * y / size
            fade = .014 * math.sin(2 * u + v) + .009 * math.cos(3 * v - u)
            variation = fade + rng.uniform(-.012, .012)
            pixels.extend((.18 + variation, .53 + variation, .37 + variation, 1.0))
    image.pixels.foreach_set(pixels)
    image.pack()
    texture = paint.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    paint.node_tree.links.new(texture.outputs["Color"], paint.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])
    paint["mumbai_uv_scale"] = 2.5


def arch(v, name, center, radius, width, finish):
    x, y, z = center
    rows = []
    for i in range(21):
        angle = math.radians(12 + i * 156 / 20)
        rows.append([(x + r * math.cos(angle), y + width * w, z + r * math.sin(angle) + dz)
                     for w, r, dz in ((-.52, radius - .016, -.014), (-.47, radius, -.005),
                                      (-.31, radius + .008, .002), (0, radius + .013, .006),
                                      (.31, radius + .008, .002), (.47, radius, -.005),
                                      (.52, radius - .016, -.014))])
    grid(v, name, rows, finish, reverse=True)
    for column in (0, -1):
        v.tube(f"{name} folded lip", [row[column] for row in rows], finish, .006, smooth=False)


def side_outline(profile, side):
    return [(x, y * side, z) for x, y, z in profile]


def rounded_corners(profile, radius):
    """Keep straight runs and soften only the small stamped corner radii."""
    points = []
    for index, corner in enumerate(profile):
        before = profile[index - 1]
        after = profile[(index + 1) % len(profile)]
        entry = mix(corner, before, min(.42, radius / math.dist(corner, before)))
        leave = mix(corner, after, min(.42, radius / math.dist(corner, after)))
        for step in range(5):
            t = step / 4
            points.append(mix(mix(entry, corner, t), mix(corner, leave, t), t))
    return points


def side_panel(v, name, profile, side, finish, radius=.014):
    outline = side_outline(profile, side)
    if side > 0:
        outline.reverse()
    return v.panel(name, rounded_corners(outline, radius), finish)


def segment(v, name, a, b, size, finish):
    """Square-section tube with an end face and a narrow manufactured bevel."""
    length = math.dist(a, b)
    # Use stable perpendicular axes in vehicle space without changing the shared mesh writer.
    from mathutils import Vector
    tangent = (Vector(b) - Vector(a)).normalized()
    across = tangent.cross(Vector((0, 0, 1)))
    if across.length_squared < 1e-5:
        across = tangent.cross(Vector((1, 0, 0)))
    across.normalize()
    upright = tangent.cross(across)
    longitudinal = (Vector(a), Vector(b))
    vertices = [pos + (across * y + upright * z) * size / 2 for pos in longitudinal
                for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = ((3, 2, 1, 0), (4, 5, 6, 7), (1, 2, 6, 5), (0, 1, 5, 4), (3, 0, 4, 7), (2, 3, 7, 6))
    if length <= size:
        raise ValueError(f"{name} brace must be longer than its section")
    return v.mesh(name, vertices, faces, finish, bevel=.0028)


def windshield(v):
    rows = []
    for level in range(15):
        f = level / 14
        y_span = .500 + f * .005
        x_mid = 1.448 - f * .296
        z_mid = 1.156 + f * .492
        rows.append([(x_mid - (.137 - .058 * f) * abs(t) ** 3,
                      y_span * t, z_mid + .035 * t * t * (1 - 2 * f))
                     for t in (-1, -.94, -.86, -.74, -.60, -.44, -.23, 0,
                               .23, .44, .60, .74, .86, .94, 1)])
    grid(v, "Convex front glazing", rows, "glass", reverse=True)
    outline = [*rows[0], *(row[-1] for row in rows[1:]), *reversed(rows[-1][:-1]),
               *(row[0] for row in reversed(rows[1:-1]))]
    v.tube("Continuous windshield rubber compression seal", outline, "trim", .017, closed=True, smooth=False)
    v.tube("Painted sill bead", [(x - .006, y, z - .015) for x, y, z in rows[0]],
           "green_light", .012, smooth=False)
    return rows


def nose_skin(v, name, stations, finish):
    lateral_samples = (-1, -.90, -.75, -.55, -.30, 0, .30, .55, .75, .90, 1)
    rows = [[(x - setback * t ** 4, width * t, z) for t in lateral_samples]
            for x, width, z, setback in stations]
    grid(v, name, rows, finish, reverse=True)


def cab_side(v, side, windows):
    rear = ((.329, .592, 1.171), (.589, .591, 1.174), (.596, .570, 1.610), (.327, .571, 1.619))
    forward = ((.665, .591, 1.164), (.780, .589, 1.104), (.993, .580, 1.101), (1.056, .576, 1.132),
               (1.064, .558, 1.492), (1.038, .551, 1.601), (.665, .571, 1.606))
    door_back = ((.245, .564, .535), (1.039, .522, .535), (1.141, .535, .606),
                 (1.149, .571, 1.150), (.245, .590, 1.150))
    for name, finish, profile in (
        ("Lower door gap", "green_dark", ((.221, .557, .511), (1.045, .514, .513),
          (1.172, .522, .600), (1.176, .562, 1.149), (.217, .584, 1.167))),
        ("Pressed lower cab door", "paint", door_back),
        ("Formed inner door backing", "green_low", ((.261, .514, .55), (1.026, .476, .55),
          (1.137, .493, .635), (1.138, .536, 1.107), (.260, .552, 1.109))),
        ("Rear window jamb", "paint", ((.215, .580, 1.143), rear[0], rear[3], (.211, .568, 1.676))),
        ("Roof rail over both sashes", "paint", ((.244, .572, 1.605), rear[3], rear[2], forward[-1],
          forward[-2], (1.063, .548, 1.665), (.243, .574, 1.675))),
        ("Window division pressed steel", "paint", (rear[1], forward[0], forward[-1], rear[2])),
        ("Horizontal rear window sill", "paint", ((.236, .594, 1.141), (.665, .593, 1.142),
          forward[0], rear[1], rear[0], (.242, .589, 1.171))),
        ("Angled sill below forward opening", "paint", ((.652, .591, 1.134), (.767, .590, 1.085),
          (.989, .584, 1.078), (1.139, .570, 1.105), forward[3], forward[2], forward[1], forward[0])),
        ("Cab nose return ahead of the door", "paint", ((1.143, .535, .598), (1.295, .426, .512),
          (1.387, .514, .846), (1.401, .533, 1.048), (1.319, .507, 1.196),
          (1.148, .568, 1.144))),
    ):
        side_panel(v, name, profile, side, finish, .005 if "window" in name.lower() else .012)
    # Join the raked door edge to the curved windscreen without blocking either opening.
    screen = [row[-1 if side > 0 else 0] for row in windows]
    pillar_rows = [[side_outline([inside], side)[0], outside] for inside, outside in zip(
        (forward[3], (1.063, .566, 1.308), forward[4], forward[5], (1.036, .550, 1.633)),
        (screen[0], screen[4], screen[9], screen[13], screen[-1])
    )]
    grid(v, "Wrapped front A-pillar", pillar_rows, "paint", reverse=side < 0)
    v.tube("Painted windshield pillar seam", screen, "paint", .019, smooth=False)
    rear_outline = rounded_corners(side_outline(rear, side), .024)
    if side > 0:
        rear_outline.reverse()
    v.glass("Tall rectangular rear door glazing", rear_outline, border=.009)
    opening = rounded_corners(side_outline(forward, side), .020)
    v.tube("Forward shaped sash rubber seal", opening, "trim", .009, closed=True, smooth=False)
    glass_panel = ((.896, .579, 1.117), (.984, .574, 1.111), (1.048, .570, 1.148),
                   (1.054, .551, 1.492), (1.027, .546, 1.592), (.897, .554, 1.592))
    side_panel(v, "Front door sliding pane in its open position", glass_panel, side, "glass", .013)
    v.tube("Slim exposed sliding pane frame",
           side_outline(((.895, .588, 1.124), (.897, .571, 1.383), (.897, .562, 1.590)), side),
           "trim", .010, smooth=False)
    v.tube("Front door lower sash rail",
           side_outline(((.667, .588, 1.160), (.783, .586, 1.103),
                         (1.001, .579, 1.097), (1.061, .571, 1.132)), side),
           "latch", .006, smooth=False)
    for profile in (rear, glass_panel):
        v.tube("Inset stainless window runner",
               rounded_corners(side_outline([(x, y - .004, z) for x, y, z in profile], side), .015),
               "latch", .0024, closed=True, smooth=False)
    v.tube("Recessed bead in the lower door pressing", rounded_corners(side_outline(
        ((.335, .567, .645), (.970, .539, .645), (1.058, .545, .702),
         (1.082, .571, .929), (.344, .586, .925)), side), .035),
           "green_low", .0043, closed=True, smooth=False)
    lower_seam = ((.247, .569, .535), (1.037, .529, .535), (1.149, .539, .602),
                  (1.157, .576, 1.159), (1.089, .551, 1.665),
                  (.238, .577, 1.672), (.243, .595, 1.143))
    v.tube("Cab door visible shut line", rounded_corners(side_outline(lower_seam, side), .026),
           "green_dark", .0045, closed=True, smooth=False)
    for z in (.679, 1.072):
        v.box("Exposed door hinge leaf", (1.155, side * .558, z), (.049, .033, .059), "green_dark", .004)
        v.tube("Steel door hinge pin",
               [(1.174, side * .568, z - .030), (1.174, side * .568, z + .034)], "latch", .009, smooth=False)
    v.box("Recessed door handle pocket", (.409, side * .592, 1.045), (.126, .018, .042), "trim", .008)
    v.box("Black door handle grip", (.407, side * .604, 1.049), (.094, .021, .015), "bumper", .005)
    v.ring("Cab lock cylinder", (.301, side * .592, 1.046),
           [(-.009, .014), (.009, .010)], "latch", segments=20)
    v.box("Inside pressed door card", (.683, side * .503, .895), (.649, .027, .297), "green_low", .018)
    v.tube("Molded interior pull handle", side_outline(
        ((.426, .521, 1.066), (.435, .458, 1.067), (.568, .458, 1.064), (.588, .517, 1.063)), side),
           "dash", .012)
    v.box("Interior latch pivot", (.686, side * .514, 1.056), (.059, .027, .024), "dash", .006)
    v.tube("Interior metal release lever",
           side_outline(((.683, .499, 1.058), (.721, .480, 1.065), (.751, .484, 1.065)), side),
           "latch", .005, smooth=False)
    v.box("Driver lower door storage pocket", (.690, side * .480, .796), (.328, .053, .094), "dash", .012)
    v.box("Cab threshold step pad", (.684, side * .483, .573), (.526, .100, .027), "trim", .007)
    for x in (.484, .543, .602, .661, .720, .779, .838, .897):
        v.box("Step pad molded tread rib", (x, side * .483, .588), (.016, .082, .004), "bumper", .001)


def cab(v):
    windows = windshield(v)
    nose_skin(v, "Rounded pressed nose",
              ((1.251, .340, .485, .072), (1.323, .452, .533, .096),
               (1.434, .518, .646, .123), (1.479, .541, .781, .114),
               (1.481, .553, .946, .112), (1.473, .564, 1.052, .115),
               (1.449, .504, 1.162, .137)), "paint")
    nose_skin(v, "Sculpted charcoal headlamp surround",
              ((1.475, .436, .722, .105), (1.511, .485, .746, .110),
               (1.518, .493, .798, .106), (1.516, .489, .912, .101),
               (1.501, .455, .954, .097), (1.485, .422, .962, .088)), "bumper")
    cap(v, "Steel roof with a crowned leading edge",
        ((.179, .510, 1.645, .081), (.188, .555, 1.664, .120), (.246, .579, 1.677, .137),
         (.405, .583, 1.682, .136), (.735, .572, 1.675, .139), (.987, .548, 1.649, .130),
         (1.095, .523, 1.624, .112), (1.161, .494, 1.617, .092), (1.173, .467, 1.627, .066)))
    cap(v, "Padded interior headlining",
        ((.200, .487, 1.631, .052), (.320, .530, 1.647, .115), (.610, .526, 1.639, .121),
         (.913, .503, 1.618, .111), (1.090, .467, 1.595, .102)), "liner")
    v.box("Driver floor and step-through", (.701, 0, .515), (1.022, 1.078, .091), "green_low", .024)
    grid(v, "Sloped pressed steel lining behind the pedals", [
        [(1.172, -.511, .538), (1.172, .511, .538)],
        [(1.279, -.501, .620), (1.279, .501, .620)],
        [(1.379, -.495, .875), (1.379, .495, .875)],
    ], "green_low", reverse=True)
    for side in (-1, 1):
        side_panel(v, "Floor plate return at the cab nose",
                   ((1.077, .515, .518), (1.289, .475, .545), (1.345, .483, .654),
                    (1.204, .542, .737), (1.076, .547, .635)), side, "green_low", .008)
    v.box("Isolation mat", (.772, 0, .568), (.808, .922, .028), "floor", .012)
    for i in range(12):
        v.box("Traction rib", (.446 + i * .054, .009, .581), (.011, .675, .004), "plastic", .001)
    v.box("Cab rear bulkhead", (.202, 0, .859), (.052, 1.062, .640), "paint", .023)
    v.box("Cab rear inner trim pad", (.236, 0, .900), (.029, .951, .334), "floor", .015)
    v.box("Rear upper cab cross rail", (.207, 0, 1.607), (.044, 1.080, .126), "paint", .013)
    for y in (-.450, .450):
        v.box("Rear cab window pressed outer pillar", (.207, y, 1.371), (.045, .208, .415), "paint", .013)
    v.glass("Rear cab sight glass", rounded_corners([
        (.192, -.347, 1.186), (.192, .347, 1.186), (.192, .344, 1.549), (.192, -.344, 1.549)
    ], .032), border=.013)
    for side in (-1, 1):
        cab_side(v, side, windows)
        mirror = ((1.147, side * .541, 1.300), (1.259, side * .647, 1.415),
                  (1.279, side * .685, 1.471), (1.275, side * .682, 1.535))
        v.tube("Steel mirror arm", curve(mirror, detail=1, closed=False), "steel", .009, smooth=False)
        v.box("Cab convex mirror housing", (1.270, side * .681, 1.533), (.046, .123, .099),
              "trim", .014, tilt=-.127)
        v.box("Cab mirror glass", (1.242, side * .682, 1.534), (.009, .107, .083), "chrome", .010, tilt=-.127)
        front_headlamp(v, side * .299)
        v.box("Indicator plinth", (1.426, side * .399, 1.040), (.039, .162, .062), "trim", .012)
        v.box("Amber signal lens", (1.452, side * .397, 1.043), (.024, .132, .046), "orange", .010)
        for rib in range(6):
            v.box("Amber lens rib", (1.467, side * .397 + (rib - 2.5) * .019, 1.043),
                  (.003, .0024, .033), "yellow", .001)
    v.box("Small radiator grille covering", (1.516, 0, .845), (.022, .222, .089), "trim", .012)
    for z in (.815, .836, .856, .876):
        v.box("Radiator slot bar", (1.529, 0, z), (.012, .183, .007), "steel", .002)
    v.box("Commercial plate bracket", (1.496, 0, .681), (.026, .206, .071), "bumper", .006)
    v.box("Front commercial plate", (1.515, 0, .681), (.009, .189, .055), "plate", .006)
    v.label("MH 02 · AMG", (1.522, 0, .684), (1, 0, 0), .023, "trim")
    v.ring("Wiper spindle", WIPER, [(-.030, .017), (.014, .017), (.020, .011)], "trim", axis="front", segments=16)
    v.group = "CargoRickshawFork"
    arch(v, "Green front mudguard", (FRONT_X, 0, RADIUS), .285, .250, "paint")
    v.tube("Rounded mudguard leading seam", [(1.552, -.075, .340), (1.563, 0, .351),
                                            (1.552, .075, .340)], "green_light", .007, smooth=False)
    v.group = "Bodywork"


def front_headlamp(v, lateral):
    x, z = 1.527, .844
    segments = 40
    circular = [(math.cos(math.tau * i / segments), math.sin(math.tau * i / segments))
                for i in range(segments)]
    for label, profile, finish in (
        ("Rolled perimeter of the lamp pocket", ((-.028, .090), (-.008, .089), (.002, .083)), "bumper"),
        ("Thin pressed alloy lamp retainer", ((-.002, .083), (.006, .080), (.006, .075)), "steel"),
        ("Deep shaped headlamp reflector", ((.001, .075), (-.009, .061), (-.018, .042),
          (-.023, .019), (-.024, 0)), "lamp_reflector"),
        ("Sealed centre bulb", ((-.021, .010), (-.012, .009), (-.009, .005), (-.009, 0)), "clear"),
        ("Convex clear lens", ((.006, .077), (.010, .068), (.014, .045),
          (.016, .020), (.017, 0)), "headlamp_glass"),
    ):
        vertices = [(x + offset, lateral + radius * u, z + radius * w)
                    for offset, radius in profile if radius for u, w in circular]
        faces = []
        for row in range(len(vertices) // segments - 1):
            low = row * segments
            for index in range(segments):
                following = (index + 1) % segments
                faces.append((low + index, low + following, low + following + segments, low + index + segments))
        if not profile[-1][1]:
            hub = len(vertices)
            vertices.append((x + profile[-1][0], lateral, z))
            faces.extend((hub - segments + index, hub - segments + (index + 1) % segments, hub)
                         for index in range(segments))
        v.mesh(label, vertices, faces, finish, smooth=True)
    for rib in range(-4, 5):
        y = rib * .013
        reach = math.sqrt(.070 ** 2 - y ** 2)
        points = [(1.534 + .010 * (1 - (math.hypot(y, reach * row) / .075) ** 2),
                   lateral + y, .844 + reach * row) for row in (-1.0, -.5, 0.0, .5, 1.0)]
        v.tube("Moulded vertical ribs in the clear lens", points, "headlamp_glass", .0009, smooth=False)


def interior(v):
    v.box("Seat riser enclosure", (.430, 0, .687), (.433, .732, .232), "green_low", .034)
    for side in (-1, 1):
        v.box("Stamped seat slide channel", (.403, side * .239, .776), (.336, .040, .020), "latch", .003)
        v.box("Rubber seat mounting pad", (.531, side * .239, .769), (.048, .044, .026), "floor", .005)
    v.box("Driver seat cushion", (.444, 0, .824), (.472, .582, .105), "vinyl", .041)
    v.tube("Seat cushion edge piping", rounded_corners(
        ((.240, -.257, .838), (.671, -.257, .838), (.671, .257, .838), (.240, .257, .838)), .048),
           "vinyl_stitch", .0028, closed=True, smooth=False)
    for x in (.310, .386, .462, .538, .614):
        v.box("Shallow seat cushion pleat", (x, 0, .874), (.065, .476, .012), "vinyl_inset", .010)
    v.box("Vinyl driver seat back", (.292, 0, 1.104), (.114, .554, .468), "vinyl", .039, tilt=-.110)
    for level in range(5):
        z = .964 + level * .066
        v.box("Stitched horizontal seat-back pleat", (.350 - (z - 1.100) * .111, 0, z),
              (.017, .438, .060), "vinyl_inset", .008, tilt=-.110)
    for side in (-1, 1):
        v.tube("Seam around the driver seat back",
               [(.378, side * .240, .959), (.371, side * .248, 1.027), (.352, side * .251, 1.199),
                (.334, side * .224, 1.312), (.332, side * .188, 1.322)],
               "vinyl_stitch", .0027, smooth=False)
    v.box("Stamped upper instrument beam", (1.219, 0, 1.074), (.154, .870, .068), "green_low", .023, tilt=.067)
    v.box("Molded dashboard close to the windscreen", (1.227, 0, 1.113), (.151, .842, .061), "dash", .022, tilt=-.102)
    v.tube("Soft stitched scuttle edge", [(1.152, -.406, 1.105), (1.148, -.305, 1.117),
           (1.147, 0, 1.116), (1.148, .305, 1.117), (1.152, .406, 1.105)], "vinyl_stitch", .003)
    v.box("Instrument binnacle", (1.177, -.020, 1.142), (.142, .232, .095), "dash", .024, tilt=-.187)
    v.ring("Analog speedometer bezel", (1.113, -.023, 1.146), [(-.009, .040), (.010, .036)],
           "trim", axis="front", segments=30)
    v.ring("Charcoal speedometer dial", (1.101, -.023, 1.146), [(-.003, .030), (.005, .031)],
           "floor", axis="front", segments=30)
    v.tube("Analog speedometer needle", [(1.096, -.023, 1.146), (1.095, -.041, 1.167)], "orange", .0016, smooth=False)
    for x in range(11):
        ang = math.tau * x / 13 - math.pi / 4
        coords = [(1.097, -.023 + radius * math.cos(ang), 1.146 + radius * math.sin(ang))
                  for radius in (.024, .027)]
        v.tube("Gauge graduation", coords, "ink", .0011, smooth=False)
    v.box("Odometer inset", (1.094, -.024, 1.131), (.004, .023, .009), "trim", .002)
    v.label("00218", (1.091, -.024, 1.131), (-1, 0, 0), .0048, "ink")
    for index, finish in enumerate(("orange", "green_light", "red")):
        v.box("Dashboard tell-tale", (1.104, .038 + index * .019, 1.135), (.006, .010, .007), finish, .002)
    for side in (-1, 1):
        for index in range(5):
            y = side * (.275 + .022 * index)
            v.box("Dash defrost air slot", (1.256, y, 1.147), (.043, .008, .005), "trim", .0016)
        v.ring("Dashboard fastener", (1.150, side * .376, 1.102),
               [(-.005, .0075), (.002, .0080)], "latch", axis="front", segments=10)
    v.ring("Instrument ignition barrel", (1.152, .164, 1.101),
           [(-.004, .013), (.004, .014)], "latch", axis="front", segments=16)
    v.box("Ignition key slot", (1.145, .164, 1.101), (.005, .013, .004), "trim", .001)
    v.tube("Dashboard reverse pull rod", [(1.214, -.231, 1.070), (1.155, -.231, 1.070)],
           "latch", .004, smooth=False)
    v.ring("Reverse pull knob", (1.150, -.231, 1.070),
           [(-.009, .011), (.008, .015)], "dash", axis="front", segments=14)
    for index, finish in enumerate(("orange", "dash", "red")):
        v.box("Accessory switch slot", (1.150, .250 + index * .028, 1.119), (.008, .022, .018), "trim", .002)
        v.box("Accessory switch cap", (1.143, .250 + index * .028, 1.119), (.009, .013, .010), finish, .002)
    v.box("Footwell lower electrical cover", (1.156, -.261, .779), (.194, .279, .221), "dash", .015)
    for y in (-.348, -.181):
        v.box("Electrical cover screw pad", (1.049, y, .782), (.008, .019, .027), "latch", .003)
    v.group = "CargoRickshawFork"
    bar = ((1.043, -.365, 1.009), (1.057, -.263, 1.043), (1.074, 0, 1.075),
           (1.057, .263, 1.043), (1.043, .365, 1.009))
    v.tube("Centre steering handlebar", curve(bar, detail=2, closed=False), "steel", .016)
    v.tube("Steering column to footwell", [(1.030, 0, .581), (1.035, 0, .798), (1.075, 0, 1.073)],
           "trim", .026)
    for side in (-1, 1):
        grip_name = "Right twist throttle" if side > 0 else "Left twist shifter"
        v.tube(grip_name, [(1.049, side * .283, 1.036), (1.039, side * .375, 1.007)], "trim", .022)
        for i in range(9):
            y = side * (.286 + i * .010)
            v.ring("Handle grip ribbing", (1.049 - i * .001, y, 1.036 - i * .0031),
                   [(-.001, .022), (.002, .024)], "plastic", segments=12)
        if side < 0:
            v.tube("Left hand clutch lever", [(1.070, -.261, 1.050), (1.022, -.292, 1.051),
                                             (.996, -.350, 1.027)], "latch", .006)
        v.box("Handlebar switchgear housing", (1.065, side * .257, 1.050), (.063, .042, .048), "dash", .007)
        v.box("Thumb switch", (1.035, side * .258, 1.049), (.015, .025, .016),
              "red" if side > 0 else "plastic", .003)
        for index in range(3):
            v.tube("Steering control cable", curve([(1.055, side * (.252 - .008 * index), 1.046),
                   (1.141 + .008 * index, side * .210, 1.024), (1.165, side * (.135 + .009 * index), .975),
                   (1.123, side * .084, .824)], detail=1, closed=False), "trim", .0032, smooth=False)
    v.group = "Bodywork"
    v.tube("Right brake pedal bent steel arm", [(1.112, .311, .596), (1.007, .313, .616),
                                               (.957, .317, .662)], "latch", .011, smooth=False)
    v.box("Right foot brake rubber pad", (.940, .317, .672), (.104, .083, .028), "trim", .009, tilt=.36)
    for index in range(4):
        v.box("Brake pedal molded grip rib", (.911 + .018 * index, .317, .676 - .006 * index),
              (.007, .072, .004), "bumper", .001, tilt=.36)
    v.box("Brake master cylinder lower bracket", (1.126, .318, .593), (.079, .058, .052), "dash", .006)
    v.box("Gear cable channel at floor", (.812, -.379, .594), (.358, .047, .019), "green_dark", .004)
    v.tube("Parking brake lever", [(.450, -.397, .613), (.552, -.398, .786)],
           "steel", .011, smooth=False)
    v.tube("Parking brake grip", [(.516, -.400, .730), (.558, -.400, .795)], "trim", .018, smooth=False)


def running_gear(v):
    v.box("Main pressed chassis rail", (-.202, 0, .369), (2.745, .290, .164), "green_low", .025)
    v.box("Rear cross member", (-1.043, 0, .428), (.213, 1.241, .113), "green_dark", .011)
    v.box("Rear air-cooled drivetrain package", (-.702, 0, .387), (.497, .617, .324), "bumper", .029)
    v.tube("Rear drive shaft", [(REAR_X, -.590, .286), (REAR_X, .590, .286)], "steel", .034, smooth=False)
    for side in (-1, 1):
        y = side * TRACK / 2
        arch(v, "Rear rounded wheel arch", (REAR_X, y, RADIUS), .286, .225, "bumper")
        v.box("Flexible rear wheel splash guard", (-1.166, y, .235), (.043, .168, .274), "tire", .013)
        v.tube("Suspension arm", [(-.502, y * .73, .519), (-.680, y * .84, .297), (REAR_X, y, .287)],
               "steel", .026, smooth=False)
        spring = [(REAR_X + .044 + .034 * math.cos(i * math.tau / 10), y * .79 + .034 * math.sin(i * math.tau / 10),
                   .300 + i * .003) for i in range(76)]
        v.tube("Rear helical spring", spring, "steel", .004, smooth=False)
    v.group = "CargoRickshawFork"
    v.tube("Front swingarm", [(1.153, -.073, .533), (1.263, -.073, .319), (1.280, -.073, .248)],
           "green_dark", .029, smooth=False)
    v.tube("Front hydraulic casing", [(1.217, .079, .504), (1.281, .079, .262)], "steel", .019, smooth=False)
    v.tube("Front brake hose", [(1.233, .107, .527), (1.294, .117, .412), (1.285, .094, .278)],
           "trim", .005, smooth=False)
    v.group = "Bodywork"
    for label, pos in (
        ("CargoRickshawWheelFL", (FRONT_X, 0, RADIUS)),
        ("CargoRickshawWheelRL", (REAR_X, -TRACK / 2, RADIUS)),
        ("CargoRickshawWheelRR", (REAR_X, TRACK / 2, RADIUS)),
    ):
        v.wheel(label, pos, RADIUS, .134, "steel")
        if label.endswith("FL"):
            v.group = label
            v.ring("Exposed front brake drum left", (FRONT_X, -.076, RADIUS),
                   [(-.010, .101), (.002, .114), (.008, .110)], "steel", segments=32)
            for bolt in range(4):
                ang = bolt * math.tau / 4
                v.ring("Front brake backing plate bolt", (FRONT_X + .063 * math.cos(ang), -.087,
                       RADIUS + .063 * math.sin(ang)), [(-.006, .008), (.004, .008)], "chrome", segments=6)
            v.group = "Bodywork"


def bed_and_rack(v):
    v.box("Loading deck", (-.724, 0, .651), (1.846, 1.437, .067), "green_dark", .014)
    for index in range(-7, 8):
        v.box("Deck anti-slip stamped channel", (-.724, index * .091, .687), (1.727, .031, .013),
              "rack", .006)
    for side in (-1, 1):
        y = .729 * side
        v.box("Pressed steel dropside blank", (-.728, y, .825), (1.846, .033, .295), "green_low", .013)
        for panel in range(4):
            x = -.729 + (panel - 1.5) * .457
            v.box("Inset dropside pan", (x, y + .007 * side, .829), (.422, .027, .266), "paint", .014)
            for level in (.730, .803, .878):
                v.box("Stamped dropside horizontal bead", (x, y + .023 * side, level),
                      (.387, .019, .027), "green_light", .007)
            v.box("Broken yellow reflective drop-side stripe", (x, y + .030 * side, .901),
                  (.386, .003, .020), "yellow", .002)
            v.box("Drop-side folded hinge plate", (x, y + side * .024, .689), (.079, .042, .036),
                  "green_dark", .007)
        for x in (-1.630, -1.181, -.724, -.268, .190):
            v.box("Dropside U-post", (x, y + .013 * side, .817), (.041, .027, .297), "green_light", .009)
        v.box("Dropside rolled top edge", (-.728, y + .003 * side, .972), (1.848, .050, .045), "green_dark", .006)
        v.box("Drop-side end clasp", (.133, y + side * .025, .929), (.085, .029, .030), "steel", .005)
        v.box("Side diamond access step", (.251, side * .489, .369), (.180, .182, .034), "green_low", .008)
    v.box("Front steel headboard", (.186, 0, .828), (.034, 1.422, .298), "green_low", .010)
    v.box("Fixed rear bumper and plate carrier", (-1.624, 0, .533), (.081, .571, .115),
          "green_dark", .012)
    for y in (-.559, .559):
        v.box("Rear lamp grommet", (-1.613, y, .536), (.084, .159, .100), "trim", .014)
        v.box("Rear stop lamp lens", (-1.660, y - .035, .544), (.022, .062, .058), "red", .008)
        v.box("Rear amber lens", (-1.659, y + .034, .544), (.021, .054, .058), "orange", .008)
        for position, finish in ((y - .035, "red"), (y + .034, "orange")):
            for flute in range(-2, 3):
                v.box("Rear lamp pressed lens rib", (-1.672, position + flute * .008, .543),
                      (.003, .0012, .040), finish, .0005)
    v.box("Rear commercial plate", (-1.669, 0, .544), (.014, .227, .052), "plate", .004)
    v.label("MH 02 · AMG", (-1.679, 0, .545), (-1, 0, 0), .024, "trim")
    build_tailgate(v)
    rng = random.Random(4157)
    uprights = (-1.597, -1.178, -.708, -.256, .153)
    rack_heights = (1.006, 1.399, 1.908, 2.381, 2.838)
    for side in (-1, 1):
        y = side * .688
        for index, x in enumerate(uprights):
            z = 2.842 + rng.uniform(-.022, .022)
            roll = rng.uniform(-.015, .015)
            segment(v, "Rack vertical square steel upright", (x, y, .965), (x + roll, y, z),
                    .042 if index in (0, 4) else .034, "rack")
            v.box("Rack welded anchor foot", (x, y, .979), (.079, .067, .024), "rack_pale", .005)
        for level in rack_heights:
            segment(v, "Continuous cage side rail", (-1.624, y, level), (.179, y, level + .014 * side),
                    .040, "rack")
            for x in uprights:
                v.box("Rack rail oxidation at weld", (x, y + side * .022, level), (.061, .005, .022), "rust", .002)
                v.ring("Rack weld bolt washer", (x + .011, y + side * .026, level),
                       [(-.004, .008), (.004, .009)], "rack_pale", segments=8)
    for level in (1.006, 1.399, 1.908, 2.381, 2.830):
        segment(v, "Rack front headstock spreader", (.158, -.710, level), (.158, .704, level + .009),
                .041, "rack")
    segment(v, "Rack central front headstock post", (.158, -.011, 1.020), (.163, -.008, 2.839),
            .036, "rack_pale")
    segment(v, "Raised header above rear loading opening", (-1.606, -.710, 2.830),
            (-1.606, .704, 2.839), .041, "rack")
    for index, x in enumerate((-.779, .129)):
        segment(v, f"Open rack top crossbar {index}", (x, -.693, 2.826), (x + .048, .695, 2.813), .042, "rack")
    side_frame = ((.170, .571, 1.864), (.857, .447, 1.877), (.826, .455, 2.075),
                  (.651, .496, 2.269), (.408, .550, 2.390), (.151, .583, 2.439))
    for side in (-1, 1):
        profile = curve(side_outline(side_frame, side), detail=2)
        v.panel("Rounded off-white cab-top air deflector cheek", profile, "canvas")
        v.tube("Thin weathered deflector edge", profile, "rack_pale", .010, closed=True, smooth=False)
    grid(v, "Cab-top fairing front skin", [[(x, -y, z), (x + .017, 0, z + .011), (x, y, z)]
         for x, y, z in side_frame[1:]], "canvas")
    for y in (-.427, .427):
        segment(v, "Deflector short mount", (.595, y, 1.730), (.649, y, 1.885), .021, "rack")


def build_tailgate(v):
    x, _, z = TAILGATE
    for y in (-.541, 0, .541):
        v.box("Fixed rear hinge bracket", (x + .025, y, z - .024), (.058, .086, .040), "green_dark", .007)
        v.ring("Fixed rear hinge pin", (x, y, z), [(-.043, .013), (.043, .013)], "latch", segments=16)
    for side in (-1, 1):
        v.box("Fixed tailgate catch", (x + .033, side * .718, .940), (.072, .039, .063), "latch", .005)
    v.group = "CargoRickshawTailgate"
    v.box("Full-width drop tailgate", (x - .011, 0, .839), (.052, 1.459, .299), "paint", .012)
    v.box("Inner tailgate floor lip", (x + .011, 0, .706), (.028, 1.397, .030), "green_dark", .006)
    v.box("Tailgate rolled top edge", (x - .009, 0, .977), (.057, 1.443, .030), "green_dark", .006)
    for level in (.740, .816, .888):
        v.box("Rear tailgate exterior stamped bead", (x - .041, 0, level), (.020, 1.346, .029), "green_light", .006)
        v.box("Rear tailgate inside stamped bead", (x + .014, 0, level), (.018, 1.303, .025), "green_low", .004)
    v.box("Rear tailgate visibility strip", (x - .050, 0, .936), (.004, 1.254, .018), "yellow", .001)
    for y in (-.541, 0, .541):
        v.box("Tailgate swinging hinge strap", (x - .035, y, z + .052), (.017, .046, .098), "latch", .005)
        v.ring("Tailgate moving hinge barrel", (x, y, z), [(-.027, .017), (.027, .017)],
               "green_dark", segments=16)
    for side in (-1, 1):
        y = side * .666
        v.box("Tailgate latch base", (x - .044, y, .934), (.014, .079, .075), "green_dark", .006)
        v.tube("Lift-to-release latch", [(x - .054, y, .914), (x - .062, y, .943),
                                       (x - .060, y + side * .043, .952)],
               "latch", .007, smooth=False)
    v.group = "Bodywork"


def parcels(v):
    v.group = "CargoRickshawLoad"
    packages = (
        ((-.882, .162, 1.026), (.828, .727, .667)),
        ((-.859, .158, 1.586), (.800, .708, .450)),
        ((-.576, -.434, 1.060), (.515, .418, .737)),
        ((-1.351, -.303, .923), (.431, .486, .466)),
    )
    for index, (center, dims) in enumerate(packages):
        x, y, z = center
        length, width, height = dims
        v.box("Scuffed cargo carton", center, dims, "box" if index % 2 == 0 else "box_light", .012)
        v.box("Parcel tape across top flap", (x, y + .047, z + height / 2 + .004),
              (length - .016, .055, .008), "tape", .002)
        for side in (-1, 1):
            v.box("Folded carton tape end", (x + side * (length / 2 + .002), y + .047, z + height / 2 - .056),
                  (.004, .058, .104), "tape", .002)
            v.box("Dry corrugated carton edge", (x, y + side * (width / 2 + .001), z - height / 2 + .044),
                  (length * .82, .004, .012), "box_light", .001)
    for side in (-1, 1):
        for x, z in ((-1.183, 1.410), (-.701, 1.917), (-.251, 1.394)):
            y = side * .710
            v.tube("Hand-tied cross-hitch rope", [(x - .061, y, z + .051), (x + .050, y, z + .039),
                (x + .040, y - .034 * side, z - .006), (x - .035, y - .042 * side, z - .032),
                (x - .050, y + .011 * side, z - .020), (x + .058, y + .013 * side, z + .028),
                (x + .078, y + .017 * side, z - .124)], "rope", .009, smooth=False)
            for wind in (-1, 1):
                points = [(x, y + side * .009, z), (x + wind * .065, y + side * .021, z - .081),
                          (x + wind * .052, y + side * .034, z - .139),
                          (x + wind * .094, y + side * .038, z - .184)]
                grid(v, "Off-white torn tie strip", [[(a - .021 * k, b, c + abs(k) * .004)
                     for k in (-1, 0, 1)] for a, b, c in points], "canvas")
    for x in (-1.157, -.641):
        v.tube("Taut jute parcel lash", [(x, -.677, 1.407), (x, -.190, 1.821), (x, .508, 1.820),
                   (x, .694, 1.409)], "rope", .008, smooth=False)
    v.group = "Bodywork"


def wear(v):
    rng = random.Random(623)
    for side in (-1, 1):
        for i in range(22):
            x = rng.uniform(-1.511, .071)
            z = rng.uniform(.704, .758)
            size = rng.uniform(.005, .038)
            v.panel("Bed paint abrasion", [(x, side * .751, z), (x + size, side * .752, z + .005),
                                            (x + .36 * size, side * .753, z + .012)], rng.choice(("rust", "dust")))
        for x, z in ((.283, .575), (.305, .571), (.368, .573), (.913, .561), (.993, .567)):
            v.panel("Sill paint chip", [(x, side * .554, z), (x + .028, side * .554, z + .006),
                                        (x + .036, side * .554, z + .017)], "rust")
    for i in range(13):
        x = rng.uniform(.300, .868)
        y = rng.uniform(-.280, .280)
        z = 1.682 + .134 * (1 - (y / .582) ** 2)
        v.panel("Sun damage in the enamel", [(x, y, z + .0012), (x + .037, y - .002, z + .0015),
                                              (x + .044, y + .005, z + .001)], "dust")


def add_wiper(v):
    v.group = "CargoRickshawWiperFront"
    blade = [(1.272, -.092, 1.456), (1.268, .241, 1.455)]
    v.tube("Offset windshield wiper arm", [WIPER, (1.423, -.268, 1.189),
                   (1.329, -.146, 1.365), (1.275, .061, 1.456)], "trim", .006, smooth=False)
    v.tube("Wiper spring support frame", blade, "steel", .006, smooth=False)
    v.tube("Wiper rubber contact edge", [(x - .006, y, z - .008) for x, y, z in blade],
           "trim", .005, smooth=False)
    v.group = "Bodywork"


def render(assembled, output):
    from mathutils import Vector

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(assembled))
    full = bpy.context.selected_objects[:]
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1056, 704
    scene.render.image_settings.file_format = "PNG"
    scene.world.color = (.3, .3, .3)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .38
    bpy.ops.mesh.primitive_plane_add(size=100, location=(0, 0, -.003))
    bpy.context.object.data.materials.append(material("Comparison studio floor", (.117, .125, .133, 1), .91))
    for position, energy, size, tint in (
        ((3.3, 4.0, 6.0), 1100, 5.3, (1, .91, .78)),
        ((2.6, -4.1, 3.6), 670, 4.3, (.83, .93, 1)),
        ((-4.2, 1.3, 5.5), 1500, 4.0, (.96, .97, 1)),
    ):
        data = bpy.data.lights.new("Cargo studio softbox", "AREA")
        data.energy, data.shape, data.size, data.color = energy, "DISK", size, tint
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = point(position)
        obj.rotation_euler = (Vector((0, 0, .8)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    data = bpy.data.cameras.new("Cargo review camera")
    data.clip_start = .015
    camera = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    output.mkdir(parents=True, exist_ok=True)
    cabin_light = bpy.data.lights.new("Cabin detail fill", "POINT")
    cabin_light.energy = 6.0
    cabin_light.shadow_soft_size = .22
    light = bpy.data.objects.new(cabin_light.name, cabin_light)
    scene.collection.objects.link(light)
    light.location = point((.667, .241, 1.532))
    views = (
        ("front", (5.55, 6.49, 2.65), (.005, 0, 1.405), 58),
        ("side", (.193, 7.54, 2.72), (0, 0, 1.410), 53),
        ("rear", (-5.35, 6.13, 2.63), (-.042, 0, 1.433), 57),
        ("cabin", (.566, .425, 1.421), (.964, -.068, 1.029), 15),
    )

    def capture(suffix, eye, aim, lens):
        camera.location = point(eye)
        camera.rotation_euler = (point(aim) - camera.location).to_track_quat("-Z", "Y").to_euler()
        data.lens = lens
        scene.render.filepath = str(output / f"{NAME}-{suffix}.png")
        bpy.ops.render.render(write_still=True)

    for view in views:
        capture(*view)
    for obj in full:
        obj.hide_render = True
    for name, pivot in (
        ("CargoRickshawBody", (0, 0, 0)),
        ("CargoRickshawFork", FORK),
        ("CargoRickshawWheelFL", (FRONT_X, 0, RADIUS)),
        ("CargoRickshawRearWheel", (REAR_X, 0, RADIUS)),
        ("CargoRickshawWiperFront", WIPER),
        ("CargoRickshawTailgate", TAILGATE),
    ):
        bpy.ops.import_scene.gltf(filepath=str(assembled.with_name(f"{name}.glb")))
        obj = bpy.context.selected_objects[0]
        obj.location = point(pivot)
        if name == "CargoRickshawTailgate":
            obj.rotation_mode = "XYZ"
            obj.rotation_euler = (0, -math.pi / 2, 0)
    capture("rear-loading", (-5.65, 4.92, 2.50), (-.489, 0, 1.326), 52)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--render", type=Path)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ()
    options = parser.parse_args(argv)
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    v = Vehicle((.024, .258, .120))
    v.radius = RADIUS
    finish_library(v)
    cab(v)
    interior(v)
    running_gear(v)
    bed_and_rack(v)
    parcels(v)
    wear(v)
    add_wiper(v)
    for key, finish in v.finish.items():
        finish.name = f"{NAME}_{key}"
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output / f"{NAME}.blend"))
    moving_parts = {
        "CargoRickshawFork": (FORK, [*v.groups["CargoRickshawFork"].objects]),
        "CargoRickshawWheelFL": ((FRONT_X, 0, RADIUS), [*v.groups["CargoRickshawWheelFL"].objects]),
        "CargoRickshawRearWheel": ((REAR_X, 0, RADIUS),
                                 [*v.groups["CargoRickshawWheelRL"].objects, *v.groups["CargoRickshawWheelRR"].objects]),
        "CargoRickshawWiperFront": (WIPER, [*v.groups["CargoRickshawWiperFront"].objects]),
        "CargoRickshawTailgate": (TAILGATE, [*v.groups["CargoRickshawTailgate"].objects]),
        "CargoRickshawLoad": (LOAD, [*v.groups["CargoRickshawLoad"].objects]),
    }
    moving_objects = {obj for _, section in moving_parts.values() for obj in section}
    pieces = [export_mesh(NAME, v.parts, output),
              export_mesh(NAME + "Body", [p for p in v.parts if p not in moving_objects], output)]
    for name, (pivot, sources) in moving_parts.items():
        pieces.append(export_mesh(name, sources, output, pivot))
    for part in pieces:
        artifact = output / part["file"]
        part["bytes"] = artifact.stat().st_size
        part["sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    report = {
        "asset": NAME,
        "source_basis": "Bajaj Maxima C factory proportions with the February 2026 Hill Road cargo and paint cues",
        "reference": "https://www.bajajauto.com/three-wheelers/maxima-c/specifications",
        "unreal_vehicle_axes": "+X forward, +Y right, +Z up",
        "gltf_axes": "+X forward, +Y up, +Z right",
        "factory_dimensions_m": {"length": 3.230, "width": 1.493, "height": 1.818, "wheelbase": 2.125},
        "wheel_radius_cm": RADIUS * 100,
        "moving_pivots_unreal_cm": {name: cm(pivot) for name, (pivot, _) in moving_parts.items()},
        "front_wheel_mount_relative_to_fork_cm": cm((FRONT_X - FORK[0], 0, RADIUS - FORK[2])),
        "wiper_axis_unreal": [0.857, 0, 0.515],
        "wiper_sweep_degrees": 27,
        "tailgate_axis_unreal": [0, 1, 0],
        "tailgate_open_degrees": -90,
        "tailgate_collision_half_extent_unreal_cm": [4.0, 73.0, 16.0],
        "tailgate_collision_center_relative_unreal_cm": [-1.0, 0, 15.3],
        "seat_hip_unreal_cm": cm((.425, 0, .888)),
        "left_handle_unreal_cm": cm((1.037, -.338, 1.017)),
        "right_handle_unreal_cm": cm((1.037, .338, 1.017)),
        "parts": pieces,
    }
    (output / "CargoRickshaw-meshes.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("CARGO_RICKSHAW_READY", json.dumps(report), flush=True)
    if options.render:
        render(output / f"{NAME}.glb", options.render.resolve())


if __name__ == "__main__":
    main()
