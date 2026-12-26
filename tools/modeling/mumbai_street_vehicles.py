"""Build the Tata Ace Gold and Ertiga Tour M from original Blender geometry.

blender -b --factory-startup --python tools/modeling/mumbai_street_vehicles.py -- --asset ace --output <dir> [--render <dir>]
"""

import argparse
import json
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Matrix, Vector


def point(xyz):
    """Convert vehicle-space metres (+X forward, +Y right, +Z up) to Blender."""
    return Vector((xyz[0], -xyz[1], xyz[2]))


def material(name, rgba, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = rgba
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Alpha"].default_value = rgba[3]
    if rgba[3] < 1:
        mat.surface_render_method = "BLENDED"
    return mat


class Vehicle:
    def __init__(self, base):
        self.parts = []
        self.groups = {}
        self.group = "Bodywork"
        self.finish = {
            "paint": material("Body enamel", (*base, 1), 0.29, 0.17),
            "bumper": material("Textured charcoal bumper", (0.036, 0.043, 0.052, 1), 0.72),
            "plastic": material("Cabin charcoal polypropylene", (0.041, 0.048, 0.055, 1), 0.69),
            "trim": material("Dark window trim and grille", (0.015, 0.019, 0.022, 1), 0.54),
            "tire": material("Tyre sidewall", (0.019, 0.022, 0.024, 1), 0.87),
            "tread": material("Machined tyre tread", (0.032, 0.035, 0.036, 1), 0.88),
            "steel": material("Brushed and stamped steel", (0.34, 0.36, 0.38, 1), 0.41, 0.65),
            "chrome": material("Polished plated metal", (0.70, 0.76, 0.79, 1), 0.24, 0.74),
            "floor": material("Interior rubber and carpet", (0.027, 0.025, 0.024, 1), 0.93),
            "liner": material("Headliner and pillar coverings", (0.29, 0.28, 0.25, 1), 0.89),
            "cloth": material("Dark grey seat fabric", (0.070, 0.077, 0.085, 1), 0.96),
            "insert": material("Seat inserts", (0.137, 0.149, 0.153, 1), 0.94),
            "glass": material("Clear blue-grey automotive glazing", (0.32, 0.51, 0.58, 0.15), 0.10),
            "clear": material("Clear lamp lens", (0.59, 0.70, 0.78, 1), 0.22, 0.32),
            "red": material("Tail lamp ruby polycarbonate", (0.37, 0.013, 0.018, 1), 0.24),
            "orange": material("Indicator amber polycarbonate", (0.69, 0.16, 0.012, 1), 0.28),
            "plate": material("Commercial yellow registration", (0.87, 0.58, 0.079, 1), 0.66),
            "ink": material("Instrument graphics", (0.82, 0.84, 0.74, 1), 0.69),
        }

    def part(self, name, data, finish):
        obj = bpy.data.objects.new(name, data)
        if self.group not in self.groups:
            collection = bpy.data.collections.new(self.group)
            bpy.context.scene.collection.children.link(collection)
            self.groups[self.group] = collection
        self.groups[self.group].objects.link(obj)
        data.materials.append(self.finish[finish])
        self.parts.append(obj)
        return obj

    def mesh(self, name, vertices, faces, finish, *, smooth=False, bevel=0.0):
        data = bpy.data.meshes.new(name)
        # Coordinate conversion changes handedness.
        data.from_pydata([point(v) for v in vertices], [], [tuple(reversed(f)) for f in faces])
        data.update()
        obj = self.part(name, data, finish)
        for polygon in data.polygons:
            polygon.use_smooth = smooth
        if bevel:
            edge = obj.modifiers.new("Soft manufactured edge", "BEVEL")
            edge.width = bevel
            edge.segments = 3
            edge.harden_normals = True
        return obj

    def box(self, name, center, dims, finish, radius=0.014, *, tilt=0.0):
        dx, dy, dz = (v * 0.5 for v in dims)
        x, y, z = center
        co, si = math.cos(tilt), math.sin(tilt)
        corners = [(x + a * co + c * si, y + b, z + c * co - a * si)
                   for a, b, c in [(-dx, -dy, -dz), (dx, -dy, -dz), (dx, dy, -dz), (-dx, dy, -dz),
                                   (-dx, -dy, dz), (dx, -dy, dz), (dx, dy, dz), (-dx, dy, dz)]]
        return self.mesh(name, corners, ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                                         (2, 3, 7, 6), (3, 0, 4, 7)), finish, bevel=radius)

    def tube(self, name, coords, finish, radius, *, closed=False, smooth=True):
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions = "3D"
        data.resolution_u = 1
        data.bevel_depth = radius
        data.bevel_resolution = 3 if smooth else 1
        data.use_fill_caps = not closed
        line = data.splines.new("POLY")
        line.points.add(len(coords) - 1)
        for key, value in zip(line.points, coords):
            key.co = (*point(value), 1)
        line.use_cyclic_u = closed
        return self.part(name, data, finish)

    def label(self, text, center, direction, size, finish="ink"):
        data = bpy.data.curves.new(text, "FONT")
        data.body = text
        data.align_x = "CENTER"
        data.align_y = "CENTER"
        data.size = size
        data.resolution_u = 3
        obj = self.part(text, data, finish)
        normal = point(direction).normalized()
        up = Vector((0, 0, 1))
        across = up.cross(normal)
        obj.matrix_world = Matrix((across, up, normal)).transposed().to_4x4()
        obj.location = point(center)
        return obj

    def ring(self, name, center, profile, finish, *, axis="side", segments=56):
        x, y, z = center
        vertices, faces = [], []
        for offset, radius in profile:
            for i in range(segments):
                theta = math.tau * i / segments
                u, v = radius * math.cos(theta), radius * math.sin(theta)
                if axis == "side":
                    vertices.append((x + u, y + offset, z + v))
                else:
                    vertices.append((x + offset, y + u, z + v))
        for i in range(len(profile) - 1):
            for n in range(segments):
                j = (n + 1) % segments
                a, b = i * segments + n, i * segments + j
                if axis == "side":
                    faces.append((a, b, b + segments, a + segments))
                else:
                    faces.append((a + segments, b + segments, b, a))
        faces.extend((tuple(reversed(range(segments))),
                      tuple(range((len(profile) - 1) * segments, len(vertices)))))
        if axis == "front":
            # Rings face forward along X and are ordered from back to front.
            faces = [tuple(reversed(f)) if len(f) > 4 else f for f in faces]
        return self.mesh(name, vertices, faces, finish, smooth=True)

    def glass(self, name, outline, *, border=0.017):
        # Explicit apertures keep the windshield and doors visibly hollow in DX11.
        self.mesh(name, outline, [tuple(range(len(outline)))], "glass")
        self.tube(name + " gasket", outline, "trim", border, closed=True)

    def panel(self, name, corners, finish, *, smooth=False):
        return self.mesh(name, corners, [tuple(range(len(corners)))], finish, smooth=smooth)

    def wheel(self, label, center, radius, width, style):
        self.group = label
        x, y, z = center
        side = math.copysign(1, y)
        half = width / 2
        profile = [(-half, radius * .59), (-half, radius * .73), (-half * .91, radius * .88),
                   (-half * .72, radius * .974), (-half * .52, radius),
                   (half * .52, radius), (half * .72, radius * .974),
                   (half * .91, radius * .88), (half, radius * .73), (half, radius * .59)]
        self.ring(label + " radial rubber", center, profile, "tire", segments=64)
        face_y = y + side * (half + .001)
        rim = radius * (.59 if style == "steel" else .62)
        self.ring(label + " steel rim", (x, face_y, z),
                  [(d, rim * scale) for d, scale in sorted(
                      [(-.017 * side, 1.01), (.010 * side, 1.01), (.014 * side, .95), (.016 * side, .67)],
                      key=lambda row: row[0])], "steel", segments=56)
        for ring_scale in (.865, .98):
            track = [(x + math.cos(i * math.tau / 52) * rim * ring_scale, face_y + side * .009,
                      z + math.sin(i * math.tau / 52) * rim * ring_scale) for i in range(52)]
            self.tube("Pressed wheel edge", track, "chrome" if style == "cover" else "trim", .003,
                      closed=True)
        for n in range(10 if style == "cover" else 8):
            angle = n * math.tau / (10 if style == "cover" else 8)
            ox, oz = x + rim * .773 * math.cos(angle), z + rim * .773 * math.sin(angle)
            self.box("Wheel vent", (ox, face_y + side * .020, oz), (rim * .18, .007, rim * .10),
                     "trim", .006, tilt=-angle)
        self.ring("Bearing hub", (x, face_y + side * .022, z),
                  [(-.007, .042), (.007, .045)], "steel", segments=24)
        for n in range(4):
            angle = n * math.tau / 4 + .24
            lug = (x + .046 * math.cos(angle), face_y + side * .025, z + .046 * math.sin(angle))
            self.ring("Wheel lug", lug, [(-.005, .009), (.005, .008)], "chrome", segments=8)
        self._tire_sipes(center, radius, width)
        self.group = "Bodywork"

    def _tire_sipes(self, center, radius, width):
        x, y, z = center
        verts, faces = [], []
        for count in range(56):
            for side in (-1, 1):
                theta = count * math.tau / 56
                corners = [(0, width * .14), (.015, width * .16), (.034, width * .42), (.026, width * .44)]
                start = len(verts)
                for skew, width_part in corners:
                    angle = theta + skew + (0.043 if side > 0 else 0.0)
                    outer = radius + 0.0008 - radius * .025 * (width_part / (width * .5)) ** 4
                    verts.append((x + outer * math.cos(angle), y + side * width_part,
                                  z + outer * math.sin(angle)))
                faces.append(tuple(range(start, start + 4)))
        mat = self.mesh("Raised tread relief", verts, faces, "tread")
        mat.data.materials[0].use_backface_culling = False


def mix(a, b, fraction):
    return tuple(i + (j - i) * fraction for i, j in zip(a, b))


def curve(points, detail=2, *, closed=True):
    """Round a profile with corner-cutting interpolation while retaining its physical envelope."""
    result = list(points)
    for _ in range(detail):
        out = [] if closed else [result[0]]
        count = len(result) if closed else len(result) - 1
        for i in range(count):
            a, b = result[i], result[(i + 1) % len(result)]
            out.extend((mix(a, b, .22), mix(a, b, .78)))
        if not closed:
            out.append(result[-1])
        result = out
    return result


def casing_boundary(corners):
    """Match a two-pass rounded aperture while keeping the exterior joins square."""
    points = []
    for first, second in zip(corners, corners[1:] + corners[:1]):
        points.extend((mix(first, second, .3432), mix(first, second, .6568), second, second))
    return points


def station_at(stations, x):
    for a, b in zip(stations, stations[1:]):
        if x <= b[0]:
            return mix(a[1:], b[1:], (x - a[0]) / (b[0] - a[0]))
    return stations[-1][1:]


def grid(v, name, rows, finish, *, reverse=False, smooth=True):
    columns = len(rows[0])
    faces = []
    for i in range(len(rows) - 1):
        for j in range(columns - 1):
            a = i * columns + j
            face = (a, a + columns, a + columns + 1, a + 1)
            faces.append(tuple(reversed(face)) if reverse else face)
    return v.mesh(name, [p for row in rows for p in row], faces, finish, smooth=smooth)


def body_sides(v, stations, axles, arch_radius, *, sill, fascia_recess=0.0):
    start, end = stations[0][0], stations[-1][0]
    steps = math.ceil((end - start) / .036)
    sections = {start + (end - start) * i / steps for i in range(steps + 1)}
    for axle in axles:
        for n in range(33):
            x = axle + arch_radius * math.cos(n * math.pi / 32)
            if start <= x <= end:
                sections.add(x)
    sections.update(s[0] for s in stations)
    for side in (-1, 1):
        rows, arches = [], {axle: [] for axle in axles}
        for x in sorted(sections):
            width, bottom, top = station_at(stations, x)
            base = max(sill, bottom)
            for axle in axles:
                distance = abs(x - axle)
                if distance <= arch_radius + 1e-6:
                    crest = v.radius + math.sqrt(max(0.0, arch_radius ** 2 - distance ** 2))
                    if crest > base:
                        base = crest
                        arches[axle].append((x, side * (width - .018), crest))
            row = []
            for fraction, inset in ((0., .017), (.12, .007), (.35, .0), (.63, .0), (.83, .004), (1., .024)):
                z = base + (top - base) * fraction
                # Tuck the low front wing inside the wrapped bumper skin.
                approach = max(0.0, 1 - (end - x) / .40)
                retreat = fascia_recess * approach ** 2 * max(0.0, .826 - z) / .46
                row.append((x - retreat, side * (width - inset), z))
            rows.append(row)
        grid(v, "Contoured rocker, doors and fenders", rows, "paint", reverse=side > 0)
        for axle, points in arches.items():
            if len(points) < 3:
                continue
            v.tube("Rolled wheel opening", points, "paint", .010)
            grid(v, "Inner wheel-well return", [[(x, y, z), (x, y - .103 * side, z - .017)]
                                               for x, y, z in points], "trim", reverse=side < 0)


def cap(v, name, stations, finish="paint"):
    """Crowned, longitudinally sampled roof or hood with closed edge lines."""
    rows = []
    for x, width, edge_z, rise in stations:
        rows.append([(x, width * t, edge_z + rise * (1 - t * t))
                     for t in (-1., -.88, -.69, -.46, -.23, 0., .23, .46, .69, .88, 1.)])
    grid(v, name, rows, finish)


def front_skin(v, profile, name, finish):
    """Transverse, wrapped fascia. Each station is centre X, half-width, Z, shoulder setback."""
    stations = []
    for x, half, z, setback in profile:
        stations.append([(x - setback * t ** 4, half * t, z) for t in
                         (-1., -.92, -.81, -.63, -.44, -.22, 0., .22, .44, .63, .81, .92, 1.)])
    grid(v, name, stations, finish, reverse=profile[0][0] < 0)


def windshield(v, name, bottom_x, bottom_width, bottom_z, top_x, top_width, top_z):
    sign = math.copysign(1, bottom_x)
    rows = []
    for n in range(7):
        x, width, z = mix((bottom_x, bottom_width, bottom_z), (top_x, top_width, top_z), n / 6)
        rows.append([(x - sign * .038 * t ** 2, width * t, z + .012 * t * t)
                     for t in (-1., -.85, -.65, -.44, -.22, 0., .22, .44, .65, .85, 1.)])
    grid(v, name + " curved transparent pane", rows, "glass", reverse=sign < 0)
    contour = [*rows[0], *(row[-1] for row in rows[1:]), *reversed(rows[-1][:-1]),
               *(row[0] for row in reversed(rows[1:-1]))]
    v.tube(name + " flexible seal", contour, "trim", .014, closed=True)
    return rows


def surround(v, name, aperture, boundary, *, colour="paint"):
    """Form an opaque lip around matching window outlines."""
    size = len(aperture)
    if size != len(boundary):
        raise ValueError(f"{name} window outlines must have the same node count")
    faces = []
    for i in range(size):
        next_index = (i + 1) % size
        if boundary[i] == boundary[next_index]:
            faces.append((i, size + next_index, size + i))
        else:
            faces.append((i, next_index, size + next_index, size + i))
    panel = v.mesh(name, [*boundary, *aperture], faces, colour, smooth=True)
    panel.data.materials[0].use_backface_culling = False


def front_lamps(v, x, span, z, *, tall=False):
    for side in (-1, 1):
        inset = .059 if tall else .069
        bed = .166 if tall else .115
        points = [(x, side * (span - .134), z - bed * .48), (x - .008, side * (span - .142), z + bed * .25),
                  (x - .063, side * (span + .116), z + bed * .83),
                  (x - .11, side * (span + .138), z + bed * .67),
                  (x - inset, side * (span + .124), z - bed * .43),
                  (x - .012, side * (span - .081), z - bed * .55)]
        edge = curve(points)
        plate = [(px - .005, py, pz) for px, py, pz in edge]
        v.tube("Headlight moulded gasket", plate, "trim", .014, closed=True)
        v.panel("Clear sculpted headlamp lens", edge, "clear", smooth=True)
        if tall:
            amber = curve([(x - .003, side * (span - .092), z + .042),
                           (x - .068, side * (span + .110), z + .115),
                           (x - .10, side * (span + .12), z + .102),
                           (x - .059, side * (span + .086), z + .058)])
            v.panel("Amber upper lens segment", amber, "orange")
        else:
            v.tube("MPV projector strip", [(x + .002, side * (span - .075), z + .016),
                                           (x - .044, side * (span + .075), z + .058),
                                           (x - .086, side * (span + .119), z + .070)], "ink", .007)
            center = (x + .002, side * (span - .012), z + .002)
            v.ring("Projector dark lamp bore", center, [(.001, .031), (.005, .037)],
                   "trim", axis="front", segments=30)
            v.ring("Projector optic", (center[0] + .006, center[1], center[2]),
                   [(.003, .023), (.007, .026)], "clear", axis="front", segments=32)
        for i in range(4 if tall else 3):
            v.tube("Lens reflector fluting", [(x - i * .012, side * (span - .077 + i * .047), z - .023),
                                              (x - i * .014, side * (span - .072 + i * .049), z + .023)],
                   "chrome", .002)


def vent(v, name, center, dims, *, horizontal=True):
    x, y, z = center
    width, height = dims
    v.box(name, (x, y, z), (.034, width, height), "trim", .012)
    if horizontal:
        for i in range(4):
            v.box(name + " vane", (x - .020, y, z + (i - 1.5) * height / 5),
                  (.007, width * .88, .006), "plastic", .003)
    else:
        for i in range(6):
            v.box(name + " vane", (x - .020, y + (i - 2.5) * width / 7, z),
                  (.007, .006, height * .84), "plastic", .003)


def wipers(v, origin, width, tilt):
    x, _, z = origin
    for side in (-1, 1):
        base = (x, side * width * .77, z)
        bend = (x - tilt * .12, side * width * .50, z + .052)
        tip = (x - tilt * .26, side * width * .19, z + .107)
        v.tube("Parked wiper arm", [base, bend, tip], "trim", .008)
        v.tube("Wiper rubber blade", [(tip[0] + tilt * .06, tip[1] - .10, tip[2] - .023),
                                      (tip[0] - tilt * .06, tip[1] + .14, tip[2] + .024)], "tire", .010)
        v.box("Windscreen spindle", base, (.046, .044, .034), "bumper", .012)


def plate_at(v, mark, center, direction):
    x, y, z = center
    v.box("Registration plate mount", center, (.017, .309, .091), "trim", .010)
    v.box("Pressed registration plate", (x + direction * .010, y, z), (.008, .298, .078), "plate", .003)
    v.label(mark, (x + direction * .015, y, z), (direction, 0, 0), .037, "trim")


def mirrors(v, x, width, z, *, truck):
    for side in (-1, 1):
        y = side * width
        end = y + side * (.144 if truck else .122)
        v.tube("Door mirror attachment", [(x, y, z - .085), (x + .045, end, z - .045), (x + .074, end, z)],
               "bumper", .021)
        v.box("Rounded door mirror housing", (x + .067, end, z + .021),
              (.127, .099 if truck else .188, .176 if truck else .108),
              "trim" if truck else "paint", .036)
        v.box("Mirror glass", (x - .002, end, z + .021),
              (.008, .078 if truck else .159, .144 if truck else .084), "chrome", .011)
        if not truck:
            v.box("Integrated mirror repeater", (x + .119, end + side * .007, z + .015),
                  (.011, .120, .009), "clear", .004)


def steering(v, center, radius, degrees):
    x, y, z = center
    angle = math.radians(degrees)
    base = (x + .122, y, z - .129)
    v.tube("Steering column", [base, center], "plastic", .043)

    def spoke_point(turn, length):
        rise = math.sin(turn) * length
        return (x + math.sin(angle) * rise, y + math.cos(turn) * length, z + math.cos(angle) * rise)

    outline = [spoke_point(i * math.tau / 56, radius) for i in range(56)]
    v.tube("Steering wheel moulded grip", outline, "trim", .017, closed=True)
    for turn in (.12, math.pi - .12, -math.pi * .5):
        v.tube("Steering wheel spoke", [spoke_point(turn, .032), spoke_point(turn, radius * .94)],
               "plastic", .021)
    v.box("Horn and centre pad", (x - .018, y, z), (.052, .126, .101), "plastic", .022, tilt=angle)
    v.box("Centre badge", (x - .046, y, z), (.004, .034, .025), "steel", .006)


def gauges(v, x, y, z, *, truck):
    v.box("Raised instrument pod", (x + .039, y, z), (.137, .302, .128), "plastic", .045)
    v.box("Recessed instrument panel", (x - .034, y, z), (.013, .276, .096), "trim", .023)
    for i, lateral in enumerate((-.066, .066)):
        center = (x - .042, y + lateral, z + (.002 if truck else .003))
        v.ring("Gauge plated ring", center, [(-.003, .040), (.006, .040)], "chrome", axis="front", segments=36)
        v.ring("Gauge face", (center[0] - .005, center[1], center[2]),
               [(-.003, .036), (.003, .036)], "trim", axis="front", segments=36)
        for n in range(12):
            a = math.radians(135 + n * 25)
            inner, outer = .024, .030
            v.tube("Dial graduation", [(center[0] - .010, center[1] + inner * math.cos(a),
                                       center[2] + inner * math.sin(a)),
                                      (center[0] - .010, center[1] + outer * math.cos(a),
                                       center[2] + outer * math.sin(a))], "ink", .0011, smooth=False)
        turn = .65 if i else 1.8
        v.tube("Gauge needle", [(center[0] - .012, center[1], center[2]),
                               (center[0] - .012, center[1] + .026 * math.cos(turn),
                                center[2] + .026 * math.sin(turn))], "orange", .0019)


def seat(v, center, width, *, highback=True):
    x, y, z = center
    v.box("Seat support rail", (x + .04, y, z - .14), (.34, width * .76, .12), "steel", .021)
    v.box("Contoured seat cushion", (x + .025, y, z - .041), (.429, width, .104), "cloth", .061)
    v.box("Seat cushion insert", (x + .035, y, z + .008), (.321, width * .65, .020), "insert", .018)
    rise = .42 if highback else .31
    v.box("Upholstered reclining seat back", (x - .184, y, z + rise * .49),
          (.117, width * .95, rise), "cloth", .051, tilt=-.13)
    v.box("Cloth face insert", (x - .123, y, z + rise * .47),
          (.024, width * .64, rise * .77), "insert", .018, tilt=-.13)
    for side in (-1, 1):
        v.tube("Contrast seat stitching",
               [(x - .109, y + side * width * .29, z + .063),
                (x - .122, y + side * width * .29, z + rise * .54),
                (x - .151, y + side * width * .29, z + rise * .83)], "liner", .0012)
    headrests = [y - .205, y + .205] if width > .65 else [y]
    for headrest_y in headrests:
        for stem_offset in (-.064, .064):
            v.tube("Head restraint stems",
                   [(x - .205, headrest_y + stem_offset, z + rise * .96),
                    (x - .220, headrest_y + stem_offset, z + rise + .05)], "steel", .007)
        v.box("Head restraint", (x - .22, headrest_y, z + rise + .054),
              (.115, min(.24, width * .53), .119), "cloth", .037, tilt=-.13)


def wheel_tubs(v, axle, *, inner, outer, floor):
    radius = v.radius + .033
    for side in (-1, 1):
        rows = []
        for i in range(29):
            angle = i * math.pi / 28
            x = axle + radius * math.cos(angle)
            z = max(floor - .011, v.radius + radius * math.sin(angle))
            rows.append([(x, side * inner, z), (x, side * outer, z)])
        grid(v, "Moulded inner wheel housing", rows, "plastic", reverse=side < 0)
        profile = [row[0] for row in rows]
        profile.extend(((profile[-1][0], side * inner, floor - .015),
                        (profile[0][0], side * inner, floor - .015)))
        v.panel("Wheel tub inner footwell panel", profile, "plastic")


def cabin(v, hip, wheel, radius, degrees, ankle, *, truck, half_width,
          truck_front_axle=1.23, truck_cab_back=.32, instrument_panel=gauges):
    v.group = "Cabin and upholstery"
    hx, hy, hz = hip
    wx, wy, wz = wheel
    ax, ay, az = ankle
    floor_z = .43 if truck else .307
    cabin_front = 1.77 if truck else 1.11
    cabin_back = truck_cab_back if truck else -2.03
    v.box("Full cabin floor", ((cabin_front + cabin_back) / 2, 0, floor_z),
          (cabin_front - cabin_back, half_width * 2 - .11, .064), "floor", .045)
    if truck:
        wheel_tubs(v, truck_front_axle, inner=.548, outer=.734, floor=floor_z)
    else:
        wheel_tubs(v, -1.39, inner=.626, outer=.831, floor=floor_z)
        wheel_tubs(v, 1.35, inner=.628, outer=.824, floor=floor_z)
        v.box("Insulated firewall between pedals and engine bay", (1.016, 0, .634),
              (.065, 1.583, .642), "plastic", .026, tilt=-.11)
        v.box("Sculpted lower footwell toe board", (.985, 0, .428),
              (.070, 1.519, .242), "floor", .024, tilt=.45)
        for side in (-1, 1):
            v.box("Moulded A-pillar footwell side trim", (.800, side * .774, .580),
                  (.401, .064, .474), "plastic", .029)
            v.box("Front footwell rubber mat and heel recess", (.755, side * .365, floor_z + .041),
                  (.408, .435, .015), "floor", .008)
            for offset in (-.144, -.096, -.048, 0, .048, .096, .144):
                v.box("Footwell mat channel", (.782, side * .365 + offset, floor_z + .050),
                      (.318, .016, .005), "plastic", .002)
    dashboard_x = wx + (.161 if truck else .189)
    colour = "bumper" if truck else "beige"
    v.box("Rounded dashboard upper moulding", (dashboard_x, 0, wz + .031),
          (.31 if truck else .38, half_width * 2 - .097, .145), "plastic", .073, tilt=-.137)
    v.box("Recessed dashboard lower fascia", (dashboard_x + .014, 0, wz - .072),
          (.284, half_width * 2 - .113, .181), colour, .042)
    instrument_panel(v, dashboard_x - .103, wy, wz + .104, truck=truck)
    steering(v, wheel, radius, degrees)
    vent(v, "Left fascia air outlet", (dashboard_x - .17, -half_width + .13, wz + .043), (.121, .067))
    vent(v, "Right fascia air outlet", (dashboard_x - .17, half_width - .105, wz + .049), (.108, .061))
    if truck:
        vent(v, "Centre fascia vents", (dashboard_x - .172, -.05, wz + .052), (.226, .065))
        v.box("Power-mode switch", (dashboard_x - .161, .112, wz - .021), (.012, .048, .027),
              "trim", .006)
        v.label("PWR", (dashboard_x - .169, .112, wz - .021), (-1, 0, 0), .009, "ink")
    else:
        v.box("Horizontal central vent strip", (dashboard_x - .175, 0, wz + .054), (.045, .298, .070),
              "trim", .021)
        for off in (-.101, .084):
            vent(v, "Centre adjustable louvers", (dashboard_x - .161, off, wz + .055), (.126, .057))
        v.box("Simple Tour M radio fascia", (dashboard_x - .190, 0, wz - .026), (.016, .249, .062),
              "trim", .011)
        v.box("Radio display", (dashboard_x - .202, 0, wz - .024), (.005, .133, .029), "glass", .004)
    for i in range(3):
        knob = (dashboard_x - .152, -.119 + .080 * i, wz - .095)
        v.ring("Climate rotary control", knob, [(-.019, .021), (-.002, .025)], "trim",
               axis="front", segments=22)
        v.box("Rotary indicator notch", (knob[0] - .021, knob[1], knob[2] + .012),
              (.003, .004, .010), "ink", .0)
    v.box("Hazard switch", (dashboard_x - .185, .029, wz + .011), (.008, .035, .026), "red", .006)
    v.box("Glove compartment cover", (dashboard_x - .135, -half_width * .53, wz - .101),
          (.020, .386, .134), "plastic" if truck else "beige", .024)
    v.box("Glove compartment release", (dashboard_x - .150, -half_width * .51, wz - .059),
          (.018, .092, .019), "trim", .008)
    for i, off in enumerate((-.084, .012, .093)):
        v.tube("Pedal hinge", [(ax + .113, ay + off, az + .15), (ax + .030, ay + off, az + .033)],
               "steel", .009)
        v.box("Patterned pedal", (ax + .023, ay + off, az + .025),
              (.025, .052 - (i == 2) * .010, .075), "trim", .009, tilt=.27)
        for rail in (-.025, -.004, .018):
            v.box("Anti-slip pedal rib", (ax + .005, ay + off, az + .025 + rail),
                  (.006, .043 - (i == 2) * .012, .005), "steel", .001)
    console_x = hx + .130
    v.box("Transmission tunnel", (console_x, 0, floor_z + .138), (.53, .193, .205), "plastic", .031)
    for width, rise in ((.056,.221),(.047,.230),(.041,.240),(.034,.252)):
        v.box("Fold of the manual gear lever gaiter", (console_x + .096, 0, floor_z + rise),
              (width * 1.36, width * 1.80, .012), "trim", .005)
    v.tube("Manual gear shifter", [(console_x + .096, 0, floor_z + .222),
                                  (console_x + .067, 0, floor_z + .324)], "steel", .013)
    v.box("Manual shift knob", (console_x + .062, 0, floor_z + .342), (.068, .058, .043), "trim", .022)
    v.tube("Mechanical handbrake", [(hx - .085, .030, floor_z + .248),
                                     (hx + .022, .030, floor_z + .313)], "trim", .018)
    for pos in (-hy, hy):
        seat(v, (hx, pos, hz - .090), .460 if truck else .476)
        y = math.copysign(half_width - .08, pos)
        v.box("Front interior door card", (hx + .142, y, hz + .025), (.811, .047, .386), "plastic", .035)
        handed = math.copysign(1, y)
        if truck:
            release = (hx + .260, y - handed * .026, hz + .049)
            v.ring("Door manual-window regulator base", release,
                   [(-.005,.022),(.005,.022)], "plastic", segments=20)
            glass_crank = (hx + .322, y - handed * .042, hz + .009)
            v.tube("Ace door window crank", [release, glass_crank], "trim", .007, smooth=False)
            v.ring("Window crank swiveling grip", glass_crank,
                   [(-.011,.012),(.011,.011)], "bumper", segments=18)
        else:
            v.box("Tour M upper door card beige insert", (hx + .111, y - handed*.017, hz + .151),
                  (.707,.029,.110), "beige", .024, tilt=-.015)
            v.box("Molded lower map and bottle pocket", (hx+.066, y - handed*.031, hz - .075),
                  (.499,.058,.109), "beige", .022)
            v.box("Dark mouth of the molded lower door pocket", (hx+.071, y - handed*.049, hz - .034),
                  (.420,.021,.046), "trim", .010)
            v.box("Power-window rocker instrument strip", (hx + .259, y-handed*.064, hz+.105),
                  (.140,.046,.019), "plastic", .006)
            switches = (.219,.249,.279,.309) if pos>0 else (.272,)
            for offset in switches:
                v.box("Inset raised power-window rocker", (hx+offset,y-handed*.065,hz+.117),
                      (.021,.020,.007), "trim", .002)
        v.box("Front door armrest", (hx + .113, y - math.copysign(.056, y), hz + .066),
              (.335, .084, .059), "bumper", .021)
        v.box("Door release", (hx + .295, y - math.copysign(.027, y), hz + .151),
              (.073, .012, .024), "steel", .007)
        v.tube("Cabin seat belt", [(hx - .28, y, hz + .56), (hx - .21, y, hz + .174),
                                  (hx - .19, y, floor_z + .090)], "cloth", .014)
        v.box("Red belt buckle", (hx - .077, math.copysign(.094, pos), hz - .092),
              (.052, .034, .041), "red", .008)
    if not truck:
        for lateral, width in ((-.221, .813), (.464, .524)):
            seat(v, (-.81, lateral, .679), width, highback=False)
        for lateral in (-.316, .316):
            seat(v, (-1.47, lateral, .662), .424, highback=False)
        for side in (-1, 1):
            v.box("Rear door moulded trim", (-.77, side * (half_width - .059), .728),
                  (.786, .065, .305), "beige", .027)
            v.box("Rear door armrest", (-.79, side * (half_width - .094), .803),
                  (.32, .078, .053), "bumper", .021)
            for x in (-.618, -1.284):
                v.box("Overhead rear air duct housing", (x, side * .405, 1.573),
                      (.193, .209, .042), "beige", .014)
                for offset in (-.069, -.035, 0, .035, .069):
                    v.box("Overhead louvre slot", (x + offset, side * .405, 1.549),
                          (.011, .158, .011), "trim", .004)
        for x in (hx - .103, hx - .198):
            v.box("Console cupholder well", (x, .0, floor_z + .251),
                  (.079, .081, .009), "trim", .025)
    v.group = "Bodywork"


def face_window(v, name, rows, low, high, width, *, roof_join=None, pillar=None):
    """Close pillars and header around a windscreen without filling the glass."""
    for side in (-1, 1):
        frame_rows = []
        for step, row in enumerate(rows):
            x, y, z = row[-1 if side > 0 else 0]
            if pillar is None:
                shoulder = (x - math.copysign(.060, x), y + side * width, z)
            else:
                x1, half, z1 = mix(*pillar, step / (len(rows) - 1))
                shoulder = (x1, side * half, z1)
            frame_rows.append([(x - math.copysign(.012, x), y, z),
                               shoulder])
        grid(v, name + " pillar", frame_rows, "paint", reverse=side < 0)
    edge = rows[-1]
    if roof_join is None:
        roof_edge = [(x - high, y, z + low) for x, y, z in edge]
    else:
        edge_x, half, edge_z, crown = roof_join
        scale = abs(edge[0][1])
        roof_edge = [(edge_x, y * half / scale, edge_z + crown * (1 - (y / scale) ** 2))
                     for _, y, _ in edge]
    grid(v, name + " header", [edge, roof_edge], "paint")


def badge(v, x, z, *, truck):
    outline = [(x, .069 * math.cos(i * math.tau / 36), z + .039 * math.sin(i * math.tau / 36))
               for i in range(36)]
    if truck:
        v.tube("Oval Tata emblem surround", outline, "chrome", .0038, closed=True)
        v.tube("Tata emblem crown", [(x, -.047, z + .012), (x, 0, z + .020),
                                      (x, .047, z + .012)], "chrome", .0033)
        for side in (-1, 1):
            v.tube("Tata emblem upright", [(x, side * .020, z + .015), (x, side * .016, z - .030)],
                   "chrome", .0038)
    else:
        stylized_s = [(x, -.065, z + .015), (x, .029, z + .064), (x, .064, z + .043),
                      (x, -.018, z + .008), (x, .059, z - .027), (x, -.031, z - .071),
                      (x, -.061, z - .047), (x, .019, z - .012)]
        v.panel("Suzuki bright grille emblem", stylized_s, "chrome")


def cargo_box(v):
    v.group = "Low-deck cargo body"
    front, rear, floor = .318, -1.891, .647
    length = front - rear
    center = (front + rear) * .5
    v.box("Pressed cargo bed deck", (center, 0, floor), (length, 1.491, .094), "paint", .022)
    v.box("Cargo deck wear surface", (center + .004, 0, floor + .065),
          (length - .035, 1.438, .039), "steel", .016)
    for y in (-.598, -.442, -.289, -.143, 0, .143, .289, .442, .598):
        v.box("Lengthwise rib in cargo deck", (center + .009, y, floor + .086),
              (length - .090, .048, .019), "steel", .007)
    for side in (-1, 1):
        y = side * .708
        v.box("Folded dropside cargo gate", (center, y, floor + .215), (length - .012, .033, .30), "paint", .012)
        for i in range(4):
            v.box("Pressed horizontal dropside corrugation", (center, y + side * .019, floor + .112 + i * .062),
                  (length - .068, .031, .018), "paint", .007)
        for end in (rear + .024, front - .020):
            v.box("Bed corner post", (end, y + side * .004, floor + .219),
                  (.047, .043, .345), "paint", .007)
            v.box("Exterior dropside catch", (end + math.copysign(.061, center - end),
                                              y + side * .037, floor + .276),
                  (.079, .027, .038), "steel", .006)
        for x in (-1.45, -.88, -.33, .11):
            v.box("Folded gate hinge", (x, y + side * .032, floor + .061), (.12, .032, .043),
                  "steel", .007)
            v.tube("Cargo rope hook", [(x - .036, y + side * .021, floor + .328),
                                       (x - .022, y + side * .043, floor + .347),
                                       (x + .024, y + side * .043, floor + .347),
                                       (x + .036, y + side * .020, floor + .328)], "steel", .005)
    v.box("Hinged pressed tailgate", (rear + .017, 0, floor + .215), (.034, 1.448, .294), "paint", .014)
    for i in range(4):
        v.box("Tailgate corrugation", (rear + .004, 0, floor + .106 + i * .058),
              (.021, 1.375, .016), "paint", .006)
    v.label("T A T A", (rear - .009, 0, floor + .253), (-1, 0, 0), .072, "steel")
    v.box("Front load headboard", (front - .025, 0, floor + .248), (.046, 1.44, .364), "paint", .016)
    for i in range(5):
        v.box("Headboard horizontal press lines", (front - .050, 0, floor + .094 + i * .059),
              (.022, 1.404, .019), "paint", .007)
    for y in (-.508, .508):
        v.box("Rear lighting pod housing", (rear + .103, y, .472), (.177, .222, .107), "trim", .014)
        for off, finish in ((-.058, "orange"), (.004, "red"), (.065, "clear")):
            v.box("Separate tail lamp optics", (rear + .007, y + off, .472),
                  (.022, .064, .080), finish, .005)
        for stripe in range(7):
            v.box("Tail lens moulded rib", (rear - .003, y - .078 + stripe * .025, .475),
                  (.002, .002, .058), "bumper", 0)
    v.box("Rear underrun member", (rear + .087, 0, .373), (.123, 1.28, .093), "bumper", .022)
    plate_at(v, "MH 02 AB 4106", (rear + .017, 0, .464), -1)
    v.group = "Bodywork"


def ace():
    from tata_ace_gold_detail import build_ace

    return build_ace()


def ertiga():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ertiga_tour_m_detail as detail

    v = Vehicle((.82, .84, .86))
    paint = v.finish["paint"].node_tree.nodes.get("Principled BSDF")
    paint.inputs["Metallic"].default_value = .0
    paint.inputs["Roughness"].default_value = .35
    v.finish["beige"] = material("Warm beige lower dash and door trim", (.49, .421, .32, 1), .84)
    v.finish["seam"] = material("Dark grey recessed panel seal", (.068, .077, .083, 1), .62)
    v.finish["satin"] = material("Satin black hardware and frit", (.031, .034, .037, 1), .48)
    v.finish["reflector"] = material("Bright aluminium optical reflector", (.78, .80, .83, 1), .18, .48)
    v.finish["projector"] = material("Convex projector glass", (.089, .122, .157, 1), .14, .15)
    v.finish["signal"] = material("Silver amber indicator reflector", (.76, .46, .17, 1), .32, .32)
    v.finish["lens"] = material("Clear polycarbonate lamp cover", (.72, .82, .87, .105), .13)
    v.finish["instrument"] = material("Blue illuminated analogue dial accents", (.056, .151, .278, 1), .39)
    v.finish["wheel_leather"] = material("Fine grey grained steering wheel", (.064, .065, .061, 1), .77)
    v.finish["tail_ruby"] = material("Moulded solid ruby tail optics", (.261,.009,.015,1), .23, .05)
    glazing = v.finish["glass"].node_tree.nodes.get("Principled BSDF")
    glazing.inputs["Base Color"].default_value = (.085, .111, .123, 1)
    glazing.inputs["Alpha"].default_value = .32
    glazing.inputs["Roughness"].default_value = .08
    detail.surface_textures(v)
    # Preserve the existing Unreal import slot while matching the reference body finish.
    v.finish["handle"] = v.finish["paint"].copy()
    v.finish["handle"].name = "Paint-toned handle cup recess"
    v.radius = .313
    stations = [(-2.198, .651, .344, 1.036), (-2.108, .751, .321, 1.088),
                (-1.975, .818, .294, 1.146), (-1.713, .852, .279, 1.163),
                (-1.390, .865, .274, 1.171), (-.960, .858, .271, 1.150),
                (-.290, .865, .267, 1.105), (.650, .8675, .268, 1.065),
                (1.350, .853, .271, .985), (1.795, .819, .293, .927),
                (2.077, .736, .314, .865), (2.172, .667, .369, .826)]
    terminal_edge = detail.door_skins(v, stations, station_at, grid)
    detail.bonnet(v, grid, stations, station_at)
    detail.front_fascia(v, grid, badge, plate_at, surround, terminal_edge)
    detail.headlamps(v, grid, surround)
    windscreen = detail.front_windscreen(v, grid)
    detail.cowl(v, windscreen, grid)
    detail.wipers(v)
    headliner_join = (-.225, .675, 1.579, .054)
    cap(v, "Woven panoramic headliner", [(-1.846, .642, 1.544, .048), (-1.423, .682, 1.563, .061),
                                        (-.60, .699, 1.573, .061), headliner_join], "liner")
    cap(v, "Charcoal inner windshield header", [headliner_join, (.36, .638, 1.588, .043)], "plastic")
    rear, rear_clear = detail.rear_windscreen(v, grid, surround)
    face_window(v, "Liftgate", rear, -.036, .045, .049,
                roof_join=(-1.849, .662, 1.562, .052),
                pillar=((-2.056, .766, 1.130), (-1.785, .666, 1.558)))
    detail.liftgate(v, grid, plate_at, terminal_edge)
    v.label("ERTIGA", (-2.182, .518, .902), (-1, 0, 0), .048, "chrome")
    v.label("TOUR M", (-2.182, -.489, .901), (-1, 0, 0), .045, "chrome")
    detail.spoiler(v, grid)
    for row in rear_clear[3:-3:3]:
        trace = [(x + .004, y, z) for x, y, z in row[1:-1]]
        v.tube("Rear glass defogger line", trace, "seam", .00075, smooth=False)
    for side in (-1, 1):
        detail.tail_lamps(v, side, grid)
        detail.window_group(v, side, surround, grid)
        v.box("Rear lower mud flap", (-1.775, side * .704, .344), (.023, .204, .158), "trim", .014, tilt=-.10)
    detail.shaped_mirrors(v)
    v.box("Antenna base", (.248, 0, 1.676), (.063, .032, .027), "trim", .012)
    v.tube("Rear-leaning roof mast", [(.248, 0, 1.686), (.162, 0, 1.932)], "trim", .003)
    v.box("Cabin underfloor cover", (-.147, 0, .261), (3.21, 1.393, .098), "bumper", .031)
    for x, row in [(1.35, "Front"), (-1.39, "Rear")]:
        for side, label in [(-1, "Left"), (1, "Right")]:
            name = "Wheel" + row + label
            center = (x, side * .742, v.radius)
            v.wheel(name, center, v.radius, .177, "cover")
            detail.turbine_wheel_cover(v, name, center)
    anchors = ((.10, .37, .72), (.65, .37, 1.05), .175, 20, (.83, .37, .41))
    cabin(v, *anchors, truck=False, half_width=.818)
    detail.fitted_dash(v, grid)
    detail.steering_finish(v, anchors[1], math.radians(anchors[3]))
    return v, anchors


def export_mesh(name, source, directory, pivot=(0, 0, 0)):
    """Bake an optimized single static mesh with its materials and authored split normals."""
    geometry = bpy.context.evaluated_depsgraph_get()
    vertices, faces, smooth, normals, material_ids = [], [], [], [], []
    materials = []
    seen_materials = {}
    anchor = point(pivot)
    for obj in source:
        evaluated = obj.evaluated_get(geometry)
        data = evaluated.to_mesh()
        if data is None:
            continue
        start = len(vertices)
        transform = obj.matrix_world
        normal_matrix = transform.to_3x3().inverted_safe().transposed()
        vertices.extend(transform @ value.co - anchor for value in data.vertices)
        corner_normals = data.corner_normals
        for face in data.polygons:
            faces.append(tuple(start + i for i in face.vertices))
            smooth.append(face.use_smooth)
            normals.extend((normal_matrix @ corner_normals[i].vector).normalized() for i in face.loop_indices)
            material = data.materials[face.material_index]
            if material not in seen_materials:
                seen_materials[material] = len(materials)
                materials.append(material)
            material_ids.append(seen_materials[material])
        evaluated.to_mesh_clear()
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.normals_split_custom_set(normals)
    for mat in materials:
        data.materials.append(mat)
    for face, soft, mat_index in zip(data.polygons, smooth, material_ids):
        face.use_smooth = soft
        face.material_index = mat_index
    uv_scales = [mat.get("mumbai_uv_scale") for mat in materials]
    if any(uv_scales):
        uv_data = data.uv_layers.new(name="Vehicle surface UV").data
        for face in data.polygons:
            uv_scale = uv_scales[face.material_index]
            if not uv_scale:
                continue
            projection = max(range(3), key=lambda axis: abs(face.normal[axis]))
            u_axis, v_axis = ((1, 2), (0, 2), (0, 1))[projection]
            for i in face.loop_indices:
                vertex = vertices[data.loops[i].vertex_index] + anchor
                uv_data[i].uv = (vertex[u_axis] * uv_scale, vertex[v_axis] * uv_scale)
    merged = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(merged)
    bpy.ops.object.select_all(action="DESELECT")
    merged.select_set(True)
    bpy.context.view_layer.objects.active = merged
    destination = directory / f"{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB",
                              use_selection=True, export_yup=True, export_materials="EXPORT")
    data.calc_loop_triangles()
    stats = {"file": destination.name, "triangles": len(data.loop_triangles), "materials": len(materials),
             "bounds_m": {"min": [min(pos[i] for pos in vertices) for i in (0, 2, 1)],
                          "max": [max(pos[i] for pos in vertices) for i in (0, 2, 1)]}}
    # Blender Y is opposite the right axis used by the GLB and Unreal.
    stats["bounds_m"]["min"][2], stats["bounds_m"]["max"][2] = (
        -stats["bounds_m"]["max"][2], -stats["bounds_m"]["min"][2])
    bpy.data.objects.remove(merged, do_unlink=True)
    bpy.data.meshes.remove(data)
    return stats


def cm(coords):
    return [round(x * 100, 3) for x in coords]


def render(v, name, directory, artifact=""):
    """Render the actual GLB output rendered in the same coordinate system as its source."""
    scene = bpy.context.scene
    directory.mkdir(parents=True, exist_ok=True)
    if artifact:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        bpy.ops.import_scene.gltf(filepath=artifact)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 680
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world.color = (.24, .26, .31)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.45
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -.003))
    plane = bpy.context.object
    plane.data.materials.append(material("Review studio floor", (.113, .121, .133, 1), .91))
    for label, where, power, size, colour in (
        ("Softbox key", (3.7, 3.1, 5.7), 830, 5, (1.0, .88, .75)),
        ("Softbox fill", (4.0, -3.3, 3.6), 660, 4, (.84, .93, 1.0)),
        ("Softbox back", (-4.3, 1.1, 4.7), 1150, 4, (.89, .94, 1.0)),
    ):
        lamps = bpy.data.lights.new(label, "AREA")
        lamps.energy, lamps.shape, lamps.size, lamps.color = power, "DISK", size, colour
        obj = bpy.data.objects.new(label, lamps)
        scene.collection.objects.link(obj)
        obj.location = point(where)
        obj.rotation_euler = (Vector((0, 0, .65)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    cabin_fill = bpy.data.lights.new("Soft cabin light", "POINT")
    cabin_fill.energy = 13
    cabin_fill.shadow_soft_size = .36
    obj = bpy.data.objects.new("Soft cabin light", cabin_fill)
    scene.collection.objects.link(obj)
    obj.location = point((.92 if name == "TataAceGold" else .11, -.05, 1.38))
    data = bpy.data.cameras.new("Vehicle review")
    camera = bpy.data.objects.new("Vehicle review", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    data.clip_start = .019
    if name == "TataAceGold":
        cabin_view = ((.83, -.38, 1.43), (1.49, .148, .927), 17)
    else:
        cabin_view = ((-.45, -.05, 1.37), (.686, .11, .919), 24)
    for suffix, eye, target, lens in (
        ("front", (5.41, 4.90, 2.46), (.10, 0, .835), 50),
        ("rear", (-5.42, 4.84, 2.61), (-.07, 0, .81), 50),
        ("cabin", *cabin_view),
    ):
        camera.location = point(eye)
        camera.rotation_euler = (point(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
        data.lens = lens
        scene.render.filepath = str(directory / f"{name}-{suffix}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset", required=True, choices=("ace", "ertiga"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--render", type=Path)
    index = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
    options = parser.parse_args(sys.argv[index + 1:])
    directory = options.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    if options.asset == "ace":
        name = "TataAceGold"
        model, anchors = ace()
        from tata_ace_gold_detail import FRONT_AXLE, REAR_AXLE

        axle, track, dims = (FRONT_AXLE, REAR_AXLE), (.65, .66), (3.8, 1.5, 1.845)
    else:
        name = "ErtigaTourM"
        model, anchors = ertiga()
        axle, track, dims = (1.35, -1.39), (.742, .742), (4.435, 1.735, 1.690)
    for finish in model.finish.values():
        identifier = "".join(word.capitalize() for word in re.findall(r"[A-Za-z0-9]+", finish.name))
        finish.name = f"{name}_{identifier}"
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(directory / f"{name}.blend"))
    full = export_mesh(name, model.parts, directory)
    wheel_objects = {label: list(group.objects) for label, group in model.groups.items()
                     if label.startswith("Wheel")}
    wheels = {obj for group in wheel_objects.values() for obj in group}
    pieces = [export_mesh(name + "Body", [p for p in model.parts if p not in wheels], directory)]
    pivots = {}
    for position, row in enumerate(("Front", "Rear")):
        for sign, side in ((-1, "Left"), (1, "Right")):
            part = "Wheel" + row + side
            pivot = (axle[position], sign * track[position], model.radius)
            pivots[part] = cm(pivot)
            pieces.append(export_mesh(name + part, wheel_objects[part], directory, pivot))
    if sum(p["triangles"] for p in pieces) != full["triangles"]:
        raise RuntimeError("The split files no longer account for the complete vehicle.")
    wipers = getattr(model, "wipers", {})
    if wipers:
        moving = {obj for wiper in wipers.values() for obj in wiper["parts"]}
        driving = export_mesh(name + "Driving", [obj for obj in model.parts if obj not in moving], directory)
        wiper_manifest = []
        for suffix, wiper in wipers.items():
            part = name + suffix
            piece = export_mesh(part, wiper["parts"], directory, wiper["pivot"])
            wiper_manifest.append({
                "part": part, "pivot_cm": cm(wiper["pivot"]), "axis": wiper["axis"],
                "sweep_degrees": wiper["sweep_degrees"], "position": wiper["position"],
                "triangles": piece["triangles"],
            })
        if driving["triangles"] + sum(part["triangles"] for part in wiper_manifest) != full["triangles"]:
            raise RuntimeError("The parked and animated exports have different geometry.")
        (directory / f"{name}-wipers.json").write_text(
            json.dumps({"schema": 1, "wipers": wiper_manifest}, indent=2) + "\n", encoding="utf-8")
    hip, wheel, radius, tilt, ankles = anchors
    (directory / f"{name}-pivots.json").write_text(
        json.dumps({"display_model": name, "axis": "Unreal local centimeters, +X forward, +Y right, +Z up",
                    "nominal_body_size_cm_excluding_mirrors_and_mast": cm(dims),
                    "wheelbase_cm": round((axle[0] - axle[1]) * 100, 3), "wheel_radius_cm": model.radius * 100,
                    "wheel_pivots_cm": pivots, "driver_hip_cm": cm(hip), "steering_center_cm": cm(wheel),
                    "steering_radius_cm": radius * 100, "steering_tilt_from_vertical_degrees": tilt,
                    "pedal_ankle_center_cm": cm(ankles), "benchmark_mesh": full, "components": pieces},
                   indent=2) + "\n", encoding="utf-8")
    print(f"Saved {name} with {full['triangles']} triangles across {full['materials']} material finishes")
    if options.render:
        render(model, name, options.render.resolve(), artifact=str(directory / f"{name}.glb"))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
