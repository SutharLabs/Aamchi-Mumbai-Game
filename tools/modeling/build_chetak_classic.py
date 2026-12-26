"""Reconstruct the archival classic Chetak as a clean rigid-part vehicle."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


PI = math.pi
ROUTE = {
    "Body": ((0.0, 0.0, 0.0), None),
    "Fork": ((0.385, 0.0, 0.920), "Body"),
    "FrontWheel": ((0.615, 0.0, 0.216), "Fork"),
    "RearWheel": ((-0.615, 0.0, 0.216), "Body"),
}
SOURCE_HASH = "480b186aca5a1fcf87178f104706799bc3c2a203dcbb0d80dbf42457112e65c5"
SOURCE_URL = "https://sketchfab.com/3d-models/scooter-chetak-old-4ba0dca0adf64dd889f553f4a847c7c7"
STATIONS = {name: [] for name in ROUTE}
STEERING_AXIS = (-math.sin(math.radians(18)), 0, math.cos(math.radians(18)))
PREVIEW_LOCK = 26
UPPER_SHELL_LIFT = 0.036
STAND_PIVOT = (-0.067, 0.0, 0.238)
STAND_FOLDED_ANGLE = math.radians(80)
KICKSTART_PIVOT = (-0.627, -0.185, 0.246)
KICKSTART_TRAVEL = math.radians(78)
HEADLAMP_CENTER = Vector((0.444, 0.0, 1.034))
MIRROR_CENTER = Vector((0.273, -0.263, 1.227))
MIRROR_EYE = Vector((-0.185, 0.0, 1.573))
MIRROR_NORMAL = ((MIRROR_EYE - (MIRROR_CENTER + Vector((0.0, 0.0, UPPER_SHELL_LIFT)))).normalized()
                 + Vector((-0.988, -0.156, 0.0)).normalized()).normalized()
METER_AXIS = Vector((-0.24, 0.0, 1.0)).normalized()
METER_UP = Vector((1.0, 0.0, 0.24)).normalized()
METER_PIVOT = Vector((0.301, 0.0, 1.10024 + UPPER_SHELL_LIFT))

SERVICE_ASSEMBLIES = {
    "Headlamp": ("Fork", HEADLAMP_CENTER + Vector((0, 0, UPPER_SHELL_LIFT)),
                 ("Headlamp seating gasket", "Chrome headlamp retaining ring", "Recessed reflector bowl",
                  "Headlamp bulb shield", "Curved clear headlamp lens", "Moulded headlamp lens flute")),
    "Mirror": ("Fork", MIRROR_CENTER + Vector((0, 0, UPPER_SHELL_LIFT)),
               ("Single round-mirror stalk", "Round black mirror housing", "Round mirror inset", "Round mirror bezel")),
    "FrontFender": ("Fork", (0.615, 0.0, 0.216), ("Pressed front mudguard shell", "Mudguard crown trim")),
    "LeftCowl": ("Body", (-0.31, 0.16, 0.54),
                 ("Left pressed side panel", "Left cowl body beading", "Left cowl tool compartment",
                  "Tool door", "Left cowl rub strip")),
    "RightCowl": ("Body", (-0.31, -0.16, 0.54),
                  ("Right pressed side panel", "Right cowl body beading", "Pressed engine cooling",
                   "Right cowl cooling slot", "Pressed cooling louvre")),
    "RiderSaddle": ("Body", (-0.158, 0.0, 0.770),
                    ("Separate rider saddle", "Rider saddle fitted welt", "Rider saddle rolled steel pan")),
    "PillionSeat": ("Body", (-0.69, 0.0, 0.76),
                    ("Separate pillion saddle", "Pillion saddle fitted welt", "Pillion saddle rolled steel pan")),
    "FuelCap": ("Body", (-0.417, 0, 0.792), ("Fuel filler cap",)),
    "CenterStand": ("Body", STAND_PIVOT, ("Centre stand moving",)),
    "RearSpare": ("Body", (-0.811, 0, 0.661),
                  ("Rear-mounted spare tire", "Rear-mounted spare pressed rim", "Rear-mounted spare rim lip",
                   "Rear-mounted spare dished", "Rear-mounted spare centre", "Spare pressed backing")),
    "Engine": ("Body", (-0.385, -0.103, 0.253),
               ("Right integrated gearbox swingarm", "Right gearbox cover", "Rear engine pivot", "Rear axle lateral coupling",
                "Gearbox cover", "Engine exhaust", "Engine cylinder", "Engine silencer", "Engine kickstart")),
    "Kickstarter": ("Engine", KICKSTART_PIVOT, ("Kickstarter",)),
    "Exhaust": ("Engine", (-0.427, -0.172, 0.235), ("Exhaust",)),
    "TailLamp": ("Body", (-0.81, 0, 0.41), ("Tail lamp", "Tail red", "Tail lens")),
}


def material(name, color, roughness, metallic=0.0):
    item = bpy.data.materials.new("Chetak_" + name)
    item.diffuse_color = (*color, 1.0)
    item.use_nodes = True
    surface = item.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = item.diffuse_color
    surface.inputs["Metallic"].default_value = metallic
    surface.inputs["Roughness"].default_value = roughness
    return item


def finishes():
    finishes_by_part = {
        "paint": material("PetrolBlueEnamel", (0.045, 0.132, 0.191), 0.38, 0.25),
        "rubber": material("Rubber", (0.037, 0.043, 0.047), 0.87),
        "vinyl": material("BlackVinyl", (0.027, 0.028, 0.025), 0.55),
        "steel": material("PressedSteel", (0.31, 0.31, 0.29), 0.41, 0.69),
        "chrome": material("PolishedTrim", (0.58, 0.63, 0.64), 0.24, 0.89),
        "lens": material("HeadlampGlass", (0.68, 0.73, 0.70), 0.18, 0.21),
        "red": material("RedLens", (0.51, 0.028, 0.018), 0.22, 0.09),
        "amber": material("AmberLens", (0.76, 0.30, 0.032), 0.28, 0.08),
        "ivory": material("IvoryMeterAndPlate", (0.72, 0.72, 0.61), 0.54),
        "dial": material("MeterGraphite", (0.016, 0.021, 0.023), 0.67),
    }
    glaze = material("ClearOpticalGlaze", (0.72, 0.77, 0.76), 0.22)
    glaze.surface_render_method = "BLENDED"
    glaze.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = 0.29
    finishes_by_part["glaze"] = glaze
    finishes_by_part["headlamp_lens"] = material("HeadlampReflector", (0.58, 0.61, 0.58), 0.22, 0.82)
    finishes_by_part["tail_lens"] = material("TailStopLens", (0.51, 0.028, 0.018), 0.22, 0.09)
    finishes_by_part["mirror_lens"] = material("MirrorLens", (0.57, 0.63, 0.67), 0.12, 0.94)
    return finishes_by_part


def mesh(name, station, vertices, faces, finish, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    edit = bmesh.new()
    edit.from_mesh(data)
    bmesh.ops.recalc_face_normals(edit, faces=list(edit.faces))
    edit.to_mesh(data)
    edit.free()
    data.materials.append(finish)
    if smooth:
        foreach = [len(face.vertices) <= 4 for face in data.polygons]
        data.polygons.foreach_set("use_smooth", foreach)
    welded = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(welded)
    STATIONS[station].append(welded)
    return welded


def loop_faces(count, rings, *, closed=False, caps=True):
    links = rings if closed else rings - 1
    faces = [(
        row * count + side,
        row * count + (side + 1) % count,
        ((row + 1) % rings) * count + (side + 1) % count,
        ((row + 1) % rings) * count + side,
    ) for row in range(links) for side in range(count)]
    if caps and not closed:
        faces.extend((tuple(reversed(range(count))), tuple(range((rings - 1) * count, rings * count))))
    return faces


def spline(points, subdivisions=3, *, closed=False):
    points = list(map(Vector, points))
    count = len(points)
    result = []
    for index in range(count if closed else count - 1):
        a = points[(index - 1) % count] if closed or index else points[0]
        b = points[index]
        c = points[(index + 1) % count]
        d = points[(index + 2) % count] if closed or index + 2 < count else points[-1]
        for substep in range(subdivisions):
            t = substep / subdivisions
            result.append(0.5 * (2.0 * b + (c - a) * t
                                 + (2.0 * a - 5.0 * b + 4.0 * c - d) * t * t
                                 + (-a + 3.0 * b - 3.0 * c + d) * t * t * t))
    if not closed:
        result.append(points[-1])
    return result


def tube(name, station, path, radius, finish, *, sides=8, closed=False):
    points = list(map(Vector, path))
    vertices = []
    axis = Vector((0.19, 0.88, 0.43))
    for index, center in enumerate(points):
        before = points[(index - 1) % len(points)] if closed or index else center
        after = points[(index + 1) % len(points)] if closed or index + 1 < len(points) else center
        tangent = (after - before).normalized()
        normal = tangent.cross(axis)
        if normal.length < 0.12:
            normal = tangent.cross(Vector((0, 0, 1)))
        normal.normalize()
        binormal = tangent.cross(normal)
        for side in range(sides):
            theta = 2 * PI * side / sides
            vertices.append(center + radius * (math.cos(theta) * normal + math.sin(theta) * binormal))
    return mesh(name, station, vertices, loop_faces(sides, len(points), closed=closed), finish)


def rod(name, station, first, second, radius, finish, sides=12):
    return tube(name, station, (first, second), radius, finish, sides=sides)


def signed_power(value, exponent):
    return math.copysign(abs(value) ** exponent, value)


def longitudinal_loft(name, station, profiles, finish, *, count=24, exponent=0.8):
    vertices = []
    profiles = spline(profiles, 3)
    for x, z, width, thickness in profiles:
        for side in range(count):
            theta = 2 * PI * side / count
            vertices.append((x, max(width, 0.001) * signed_power(math.cos(theta), exponent),
                             z + max(thickness, 0.001) * signed_power(math.sin(theta), exponent)))
    return mesh(name, station, vertices, loop_faces(count, len(profiles)), finish)


def cushion(name, station, outline, to_point, finish, *, samples=3):
    profile = spline(outline, samples, closed=True)
    center = sum(profile, Vector((0, 0))) / len(profile)
    levels = ((0.79, -0.36), (0.98, -0.19), (1.0, 0), (0.94, 0.47),
              (0.77, 0.80), (0.49, 0.96), (0.20, 1.0))
    vertices = [to_point(*(center + fraction * (point - center)), elevation)
                for fraction, elevation in levels for point in profile]
    return mesh(name, station, vertices, loop_faces(len(profile), len(levels)), finish)


def band(name, station, center, profile, finish, *, steps=40, transverse=False, closed=True):
    x, y, z = center
    vertices = []
    for width, radius in profile:
        for index in range(steps):
            theta = 2 * PI * index / steps
            run = radius * math.cos(theta)
            vertices.append((x + width, y + run, z + radius * math.sin(theta)) if transverse
                            else (x + run, y + width, z + radius * math.sin(theta)))
    return mesh(name, station, vertices, loop_faces(steps, len(profile), closed=closed), finish)


def molded_tire(name, station, center, radius, finish, *, spare=False):
    # This is a single closed tire carcass. The crown groove and alternating rain cuts
    # are recessed into it, with the mold ribs and bead kept below the original envelope.
    pitch_count = 24 if spare else 32
    pitch_samples = ((0.0, 0.0), (0.201, 0.0), (0.244, 1.0), (0.312, 1.0),
                     (0.354, 0.0), (0.540, 0.0), (0.772, 0.0))
    # Side section rows are (half-width, radius, central groove, diagonal groove).
    shoulder = [(0.0020, radius, 1.00, 0.00), (0.0044, radius, 0.20, 0.00),
                (0.0062, radius, 0.00, 0.00), (0.0110, radius - 0.0003, 0, 0.10),
                (0.0170, radius - 0.0010, 0, 0.62), (0.0260, radius - 0.0043, 0, 1.00),
                (0.0350, radius - 0.0090, 0, 0.95), (0.0440, radius - 0.0200, 0, 0.56),
                (0.0510, radius - 0.0290, 0, 0), (0.0516, radius - 0.0430, 0, 0),
                (0.0520, radius - 0.0450, 0, 0), (0.0517, radius - 0.0470, 0, 0),
                (0.0520, radius - 0.0520, 0, 0), (0.0460, 0.1420, 0, 0),
                (0.0320, 0.1320, 0, 0)]
    section = [(-width, depth, main, cuts) for width, depth, main, cuts in reversed(shoulder)]
    section += [(0, radius, 1.0, 0.0)] + shoulder
    x, y, z = center
    vertices = []
    for width, base, center_groove, cross_groove in section:
        spread = min(1.0, max(0.0, (abs(width) - 0.0062) / 0.038))
        # The two rows sit a fraction of a pitch apart, so their cuts do not form a square block.
        phase_shift = 0.42 * spread + 0.27 * min(1.0, spread * 4) * (width < 0)
        center_blend = max(0.0, 1 - abs(width) / 0.013)
        for pitch in range(pitch_count):
            for phase, diagonal in pitch_samples:
                angle = 2 * PI * (pitch + phase + phase_shift) / pitch_count
                pattern_phase = (phase + phase_shift) % 1.0
                zigzag = 1 - 4 * abs(pattern_phase - 0.5)
                lateral = width + 0.0028 * center_blend * zigzag
                depth = base - 0.0049 * center_groove - 0.0051 * cross_groove * diagonal
                radial = depth * math.cos(angle)
                height = z + depth * math.sin(angle)
                vertices.append((x + lateral, y + radial, height) if spare else (x + radial, y + lateral, height))
    steps = pitch_count * len(pitch_samples)
    tire = mesh(name, station, vertices, loop_faces(steps, len(section), closed=True), finish)

    # Give the painter an unwrapped carcass chart. A position-based radial projection
    # folds over the incurved tread and can collapse its UVs at the circumference seam.
    run = [0.0]
    for first, second in zip(section, section[1:] + section[:1]):
        run.append(run[-1] + math.hypot(second[0] - first[0], second[1] - first[1]))
    azimuth = [(pitch + phase) / pitch_count for pitch in range(pitch_count) for phase, _ in pitch_samples]
    coordinates = tire.data.uv_layers.new(name="TireProfile")
    for face in tire.data.polygons:
        indices = [divmod(index, steps) for index in face.vertices]
        seam_u = {0, steps - 1}.issubset(index for _, index in indices)
        seam_v = {0, len(section) - 1}.issubset(row for row, _ in indices)
        for loop, (row, index) in zip(face.loop_indices, indices, strict=True):
            u = 1.0 if seam_u and index == 0 else azimuth[index]
            v = 1.0 if seam_v and row == 0 else run[row] / run[-1]
            coordinates.data[loop].uv = (u, v if spare else 1.0 - v)
    return tire


def wheel(name, station, pivot, m, *, spare=False):
    x, y, z = pivot
    radius = 0.198 if spare else 0.216
    steps = 32 if spare else 40
    molded_tire(name + " tire", station, pivot, radius, m["rubber"], spare=spare)
    band(name + " pressed rim", station, pivot,
         [(-0.039, 0.143), (-0.035, 0.136), (-0.033, 0.124), (-0.028, 0.114),
          (0.028, 0.114), (0.033, 0.124), (0.035, 0.136), (0.039, 0.143), (0.031, 0.145),
          (-0.031, 0.145)], m["steel"], steps=steps, transverse=spare)
    band(name + " rim lip", station, pivot, [(-0.039, 0.143), (-0.042, 0.140), (-0.041, 0.133),
          (-0.036, 0.132), (0.036, 0.132), (0.041, 0.133), (0.042, 0.140),
          (0.039, 0.143), (0.030, 0.145), (-0.030, 0.145)], m["steel"], steps=steps, transverse=spare)
    # The pressed outer cover and the right brake face keep separate profiles.
    cover_sign = -1 if spare else 1
    cover = [(0.033, 0.127), (0.040, 0.128), (0.043, 0.124), (0.043, 0.114),
             (0.037, 0.094), (0.035, 0.083), (0.041, 0.075), (0.049, 0.067),
             (0.052, 0.057), (0.050, 0.029), (0.028, 0.026), (0.028, 0.118)]
    band(name + " dished wheel cover", station, pivot,
         [(cover_sign * width, radial) for width, radial in cover],
         m["steel"], steps=32 if not spare else 28, transverse=spare)
    cap = [(0.047, 0.028), (0.053, 0.028), (0.059, 0.026), (0.063, 0.021),
           (0.064, 0.016)]
    band(name + " centre cover cap", station, pivot,
         [(cover_sign * width, radial) for width, radial in cap],
         m["chrome"], steps=20, transverse=spare, closed=False)
    if spare:
        rod("Spare pressed backing", station, (x - 0.031, y, z), (x + 0.032, y, z),
            0.116, m["steel"], 24)
        return
    band(name + " stepped brake drum", station, pivot,
         [(-0.053, 0.003), (-0.053, 0.044), (-0.046, 0.059), (-0.039, 0.064),
          (-0.038, 0.101), (-0.033, 0.112), (-0.018, 0.117), (0.029, 0.117),
          (0.029, 0.003)], m["steel"], steps=steps)
    for index in range(5):
        theta = 2 * PI * index / 5
        dx, dz = 0.079 * math.cos(theta), 0.079 * math.sin(theta)
        rod(name + " drum fastener seat", station, (x + dx, y - 0.036, z + dz),
            (x + dx, y - 0.041, z + dz), 0.010, m["steel"], 10)
        rod(name + " drum fastener", station, (x + dx, y - 0.040, z + dz),
            (x + dx, y - 0.045, z + dz), 0.0068, m["chrome"], 6)
        dx, dz = 0.058 * math.cos(theta), 0.058 * math.sin(theta)
        rod(name + " cover flange fastener", station, (x + dx, y + 0.050, z + dz),
            (x + dx, y + 0.057, z + dz), 0.0074, m["chrome"], 8)


def fender(name, station, x, z, radius, theta_range, width, m):
    steps = 20
    vertices = []
    for index in range(steps + 1):
        angle = math.radians(theta_range[0] + (theta_range[1] - theta_range[0]) * index / steps)
        shoulder = 0.70 + 0.30 * math.sin(PI * index / steps)
        for side in range(16):
            phi = 2 * PI * side / 16
            eta = signed_power(math.cos(phi), 0.84)
            peak = -0.025 + 0.049 * (1 - abs(eta) ** 1.8)
            rim = radius + peak + 0.005 * math.sin(phi)
            vertices.append((x + rim * math.cos(angle), shoulder * width * eta, z + rim * math.sin(angle)))
    mesh(name, station, vertices, loop_faces(16, steps + 1), m["paint"])


def drill_round_opening(part, station, first, second, radius, finish):
    cutter = rod("Round opening cutter", station, first, second, radius, finish, 24)
    modifier = part.modifiers.new("Through hole", "BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.object = cutter
    bpy.context.view_layer.objects.active = part
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    STATIONS[station].remove(cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)


def kickstarter(m):
    station = "Body"
    x, y, z = KICKSTART_PIVOT
    pedal_x, pedal_y, pedal_z = -0.469, -0.273, 0.325

    def along_shaft(name, inner, outer, radius, finish, sides=12):
        return rod(name, station, (x, y + inner, z), (x, y + outer, z), radius, finish, sides)

    along_shaft("Engine kickstart case boss", 0.050, 0.016, 0.020, m["steel"])
    band("Engine kickstart shaft seal", station, KICKSTART_PIVOT,
         [(0.015, 0.019), (0.018, 0.019), (0.018, 0.011), (0.015, 0.011)], m["rubber"], steps=10)
    along_shaft("Kickstarter splined shaft", 0.020, -0.013, 0.0105, m["steel"], 10)
    band("Kickstarter clamp hub", station, KICKSTART_PIVOT,
         [(0.007, 0.0185), (0.003, 0.022), (-0.012, 0.022), (-0.015, 0.019),
          (-0.015, 0.0105), (0.007, 0.0105)], m["steel"], steps=12)
    rod("Kickstarter clamp D-bolt", station, (x - 0.018, y - 0.005, z + 0.016),
        (x + 0.014, y - 0.005, z + 0.016), 0.0032, m["steel"], 8)
    rod("Kickstarter clamp hex nut", station, (x + 0.012, y - 0.005, z + 0.016),
        (x + 0.018, y - 0.005, z + 0.016), 0.0055, m["steel"], 6)

    # Clear the gearbox face with the low root dogleg, then curve up to the tread.
    path = spline([(-0.626, -0.196, 0.236), (-0.601, -0.209, 0.224),
                   (-0.564, -0.215, 0.228), (-0.526, -0.222, 0.253),
                   (-0.494, -0.236, 0.288), (pedal_x, pedal_y + 0.018, pedal_z + 0.002)], 2)
    vertices = []
    for i, point in enumerate(path):
        tangent = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        height_axis = Vector((-tangent.z, 0, tangent.x)).normalized()
        height = 0.012 - 0.004 * i / (len(path) - 1)
        for side in range(8):
            angle = side * 2 * PI / 8
            vertices.append(point + height_axis * (height * math.cos(angle))
                            + Vector((0, 0.0066 * math.sin(angle), 0)))
    mesh("Kickstarter forged lever", station, vertices, loop_faces(8, len(path)), m["chrome"])
    rod("Kickstarter pedal steel core", station, (pedal_x, pedal_y + 0.022, pedal_z),
        (pedal_x, pedal_y - 0.025, pedal_z), 0.007, m["steel"], 10)
    band("Kickstarter rubber pedal", station, (pedal_x, pedal_y, pedal_z),
         [(-0.025, 0.010), (-0.022, 0.0135), (0.012, 0.0135), (0.016, 0.010),
          (0.016, 0.0068), (-0.025, 0.0068)], m["rubber"], steps=12)
    for i in range(5):
        offset = pedal_y - 0.018 + 0.0065 * i
        mesh("Kickstarter pedal tread", station,
             [(pedal_x + px, py, pedal_z + pz) for py in (offset, offset + 0.0024)
              for px, pz in ((-0.009, 0.008), (0.009, 0.008), (0.008, 0.014), (-0.008, 0.014))],
             loop_faces(4, 2), m["rubber"], smooth=False)


def rear_powertrain(m):
    station = "Body"
    case = [(-0.668, 0.207), (-0.645, 0.172), (-0.577, 0.161), (-0.516, 0.184),
            (-0.473, 0.203), (-0.414, 0.220), (-0.382, 0.253), (-0.418, 0.292),
            (-0.488, 0.301), (-0.538, 0.277), (-0.609, 0.263), (-0.650, 0.247)]
    cushion("Right integrated gearbox swingarm", station, case,
            lambda x, z, h: (x, -0.104 - 0.035 * h, z), m["steel"], samples=2)
    cushion("Right gearbox cover", station, case[0:5] + case[-4:],
            lambda x, z, h: (x, -0.122 - 0.040 * h, z), m["steel"], samples=2)
    rod("Rear engine pivot bushing", station, (-0.385, -0.128, 0.253), (-0.385, -0.077, 0.253),
        0.019, m["steel"], 12)
    rod("Rear axle lateral coupling", station, (-0.615, -0.136, 0.216), (-0.615, -0.050, 0.216),
        0.027, m["steel"], 16)
    for x, z in ((-0.642, 0.212), (-0.597, 0.173), (-0.534, 0.189), (-0.488, 0.251), (-0.582, 0.248)):
        rod("Gearbox cover flange screw", station, (x, -0.145, z), (x, -0.163, z),
            0.0048, m["chrome"], 6)
    kickstarter(m)

    # The front-facing two-stroke cylinder belongs to the engine case. Its lower
    # port, rather than the clutch or the axle, takes the two-stud exhaust flange.
    cylinder_base = Vector((-0.483, -0.142, 0.260))
    cylinder_head = Vector((-0.386, -0.151, 0.301))
    cylinder_axis = (cylinder_head - cylinder_base).normalized()
    rod("Engine cylinder base casting", station, cylinder_base, cylinder_head, 0.025, m["steel"], 16)
    for index in range(5):
        ring = cylinder_base.lerp(cylinder_head, 0.26 + 0.124 * index)
        rod("Engine cylinder cooling fin", station, ring - 0.002 * cylinder_axis,
            ring + 0.002 * cylinder_axis, 0.032 if index in (0, 4) else 0.036, m["steel"], 16)
    rod("Engine cylinder head", station, cylinder_head - 0.016 * cylinder_axis,
        cylinder_head + 0.007 * cylinder_axis, 0.031, m["steel"], 16)
    port_x, port_y, joint_z = -0.427, -0.172, 0.235
    rod("Engine exhaust port stub", station, (port_x, port_y + 0.014, 0.275),
        (port_x, port_y, joint_z + 0.006), 0.015, m["steel"], 16)
    # The flange-type Classic uses a thin seal and opposed open slots on two fixed studs.
    for name, bottom, top, radius, finish in (
        ("Engine exhaust port mounting face", 0.001, 0.007, 0.016, m["steel"]),
        ("Engine exhaust port gasket", -0.0006, 0.0015, 0.0155, m["dial"]),
    ):
        rings = [(bottom, radius), (top, radius), (top, 0.0115), (bottom, 0.0115)]
        mesh(name, station,
             [(port_x + r * math.cos(angle), port_y + r * math.sin(angle), joint_z + z)
              for z, r in rings for angle in (2 * PI * i / 24 for i in range(24))],
             loop_faces(24, len(rings), closed=True), finish)

    exhaust = material("HeatDarkenedExhaustSteel", (0.061, 0.058, 0.053), 0.66, 0.56)
    half_flange = [(0, -0.015), (0.012, -0.015), (0.023, -0.013), (0.029, -0.008),
                   (0.029, 0.003), (0.025, 0.007), (0.023, 0.005), (0.023, 0.0),
                   (0.021, -0.003), (0.017, -0.003), (0.015, 0.0), (0.015, 0.007),
                   (0.011, 0.013)]
    flange_outline = half_flange + [(-x, -y) for x, y in half_flange]
    flange = mesh("Exhaust two-bolt header flange", station,
                  [(port_x + x, port_y + y, joint_z + dz) for dz in (-0.0045, -0.0003)
                   for x, y in flange_outline], loop_faces(len(flange_outline), 2), m["steel"], smooth=False)
    drill_round_opening(flange, station, (port_x, port_y, joint_z - 0.01),
                        (port_x, port_y, joint_z + 0.01), 0.0115, m["steel"])
    for x in (port_x - 0.019, port_x + 0.019):
        rod("Engine exhaust port stud foot", station, (x, port_y, joint_z + 0.005),
            (port_x + (x - port_x) * 0.65, port_y + 0.004, joint_z + 0.017), 0.005, m["steel"], 12)
        rod("Engine exhaust port stud", station, (x, port_y, joint_z + 0.008),
            (x, port_y, joint_z - 0.013), 0.003, m["steel"], 10)
        rod("Exhaust flange washer", station, (x, port_y, joint_z - 0.0058),
            (x, port_y, joint_z - 0.0044), 0.0067, m["steel"], 14)
        rod("Exhaust flange nut", station, (x, port_y, joint_z - 0.011),
            (x, port_y, joint_z - 0.0056), 0.0051, m["steel"], 6)

    # The two pressings sit across the scooter just ahead of the rear tyre.
    # The old scan supplies the height and the installed photographs show the routing.
    seam_z = 0.201
    seam = [(-0.374, -0.081), (-0.360, -0.103), (-0.253, -0.103), (-0.229, -0.091),
            (-0.219, -0.069), (-0.218, 0.076), (-0.230, 0.101), (-0.252, 0.109),
            (-0.353, 0.109), (-0.374, 0.098), (-0.383, 0.076), (-0.383, -0.059)]
    perimeter = spline(seam, 2, closed=True)
    count = len(perimeter)
    center = sum(perimeter, Vector((0, 0))) / count
    edge_normals = []
    for index in range(count):
        tangent = (perimeter[(index + 1) % count] - perimeter[index - 1]).normalized()
        edge_normals.append(Vector((tangent.y, -tangent.x)))

    # The stamped halves meet at the folded edge. Share its contour and omit
    # the buried return faces so the outlet can use a finer circular section.
    seam_edge = (1.0, 0.0014, 0.0009)
    upper_profile = (seam_edge, (0.94, 0.01363, 0), (0.77, 0.0232, 0),
                     (0.49, 0.02784, 0), (0.20, 0.029, 0))
    lower_profile = ((0.20, -0.030, 0), (0.49, -0.0288, 0), (0.77, -0.0240, 0),
                     (0.94, -0.0141, 0), (0.998, -0.0024, 0),
                     (1.0, -0.0013, 0.0024), (1.0, 0.0006, 0.0024), seam_edge)
    for name, profile in (("upper", upper_profile), ("lower", lower_profile)):
        vertices = []
        for scale, height, offset in profile:
            for point, normal in zip(perimeter, edge_normals, strict=True):
                x, y = center + scale * (point - center) + offset * normal
                vertices.append((x, y, seam_z + height))
        faces = loop_faces(count, len(profile), caps=False)
        if name == "upper":
            faces.append(tuple(range(len(vertices) - count, len(vertices))))
        else:
            faces.append(tuple(reversed(range(count))))
        mesh(f"Exhaust {name} stamped pan", station, vertices, faces, exhaust)
    for x in (-0.353, -0.328, -0.303, -0.278):
        tube("Exhaust pressed stiffening bead", station,
             [(x, -0.062, 0.183), (x, -0.043, 0.177), (x, 0.042, 0.177), (x, 0.065, 0.183)],
             0.0038, exhaust, sides=6)

    # The header drops below the kickstart and follows the outer right floor edge.
    # Open up the plan-view return to show how the pipe leaves the right run
    # and goes back inward to the top shoulder of the transverse pressing.
    tube("Exhaust return header", station, spline([(port_x, port_y, joint_z + 0.0002),
         (-0.426, -0.174, 0.209), (-0.411, -0.185, 0.184), (-0.374, -0.201, 0.173),
         (-0.295, -0.222, 0.173), (-0.219, -0.225, 0.177), (-0.191, -0.207, 0.194),
         (-0.209, -0.176, 0.220), (-0.246, -0.160, 0.243), (-0.267, -0.137, 0.255),
         (-0.279, -0.111, 0.249), (-0.276, -0.089, 0.230), (-0.270, -0.083, 0.214)], 2),
         0.0123, exhaust, sides=10)
    rod("Exhaust inlet weld", station, (-0.276, -0.090, 0.229), (-0.270, -0.084, 0.213),
        0.0148, exhaust, 16)

    # Plate 9 items 9–11. The box has a close-coupled folded ear on the case side.
    mount_x, mount_z = -0.383, 0.240
    rod("Engine silencer crankcase lug", station, (mount_x, -0.112, mount_z),
        (mount_x, -0.139, mount_z), 0.0105, m["steel"], 14)
    foot = [(-0.085, 0.214), (-0.120, 0.216), (-0.135, 0.224), (-0.139, 0.230),
            (-0.139, 0.251), (-0.144, 0.251), (-0.144, 0.229), (-0.139, 0.220),
            (-0.123, 0.211), (-0.085, 0.209)]
    ear = mesh("Exhaust short mounting ear", station,
               [(x, y, z) for x in (mount_x - 0.015, mount_x + 0.015) for y, z in foot],
               loop_faces(len(foot), 2), m["steel"], smooth=False)
    drill_round_opening(ear, station, (mount_x, -0.155, mount_z), (mount_x, -0.124, mount_z),
                        0.0055, m["steel"])
    rod("Exhaust crankcase plain washer", station, (mount_x, -0.146, mount_z),
        (mount_x, -0.1438, mount_z), 0.0081, m["steel"], 16)
    rod("Exhaust crankcase spring washer", station, (mount_x, -0.148, mount_z),
        (mount_x, -0.1459, mount_z), 0.0073, m["steel"], 14)
    rod("Exhaust crankcase mount bolt", station, (mount_x, -0.153, mount_z),
        (mount_x, -0.1478, mount_z), 0.0074, m["steel"], 6)
    rod("Exhaust crankcase mount bolt shank", station, (mount_x, -0.148, mount_z),
        (mount_x, -0.128, mount_z), 0.005, m["steel"], 14)

    # The installed tube blends out of the shoulder into a shallow downhill run.
    # A low weld bead is part of the tube surface at the shoulder.
    centerline = spline(((-0.355, 0.081, 0.224), (-0.378, 0.094, 0.221),
                         (-0.407, 0.105, 0.215), (-0.438, 0.110, 0.208),
                         (-0.468, 0.111, 0.203)), 2)
    tangents = [(centerline[min(i + 1, len(centerline) - 1)] - centerline[max(0, i - 1)]).normalized()
                for i in range(len(centerline))]
    sides = 24

    def outlet_ring(point, direction, radius):
        across = direction.cross(Vector((0, 0, 1))).normalized()
        up = across.cross(direction)
        return [point + radius * (across * math.cos(angle) + up * math.sin(angle))
                for angle in (2 * PI * i / sides for i in range(sides))]

    wall = list(zip(centerline, tangents, strict=True))
    radii = (0.0086, 0.0088, 0.00910, 0.0087, 0.0086, 0.0086, 0.0086, 0.0086, 0.0086)
    rings = [outlet_ring(point, direction, radius)
             for (point, direction), radius in zip(wall, radii, strict=True)]
    rings.extend(outlet_ring(*wall[index], 0.00745) for index in (-1, 5, 0))
    outlet = mesh("Exhaust rearward tailpipe", station, [vertex for ring in rings for vertex in ring],
                  loop_faces(sides, len(rings), closed=True), exhaust)
    soot = material("TailpipeSoot", (0.002, 0.0017, 0.0014), 0.99)
    soot.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.0
    outlet.data.materials.append(soot)
    inner_start = len(wall) * sides
    for polygon in outlet.data.polygons:
        if all(vertex >= inner_start for vertex in polygon.vertices):
            polygon.material_index = 1


def rear_assembly(m):
    station = "Body"
    backbone = longitudinal_loft("Steel backbone and fuel tank cover", station,
                      [(-0.747, 0.533, 0.037, 0.087), (-0.721, 0.552, 0.118, 0.141),
                       (-0.650, 0.565, 0.161, 0.186), (-0.472, 0.573, 0.172, 0.213),
                       (-0.319, 0.561, 0.154, 0.190), (-0.219, 0.495, 0.151, 0.173),
                       (-0.155, 0.366, 0.132, 0.102), (-0.055, 0.304, 0.104, 0.040)],
                      m["paint"], exponent=0.66)
    # Press clearance over the rolling tyre while preserving the saddle supports and body shoulders.
    axle_x, _, axle_z = ROUTE["RearWheel"][0]
    well_radius = 0.235
    for vertex in backbone.data.vertices:
        x, y, z = vertex.co
        span = x - axle_x
        if abs(span) < well_radius:
            crown = axle_z + math.sqrt(well_radius ** 2 - span ** 2)
            lateral = max(0.0, min(1.0, (0.125 - abs(y)) / 0.056))
            vertex.co.z = z + max(0.0, crown - z) * lateral ** 2 * (3 - 2 * lateral)
    backbone.data.update()
    outline = [(-0.837, 0.376), (-0.780, 0.492), (-0.679, 0.575), (-0.560, 0.618),
               (-0.430, 0.641), (-0.325, 0.620), (-0.267, 0.564), (-0.246, 0.489),
               (-0.260, 0.395), (-0.310, 0.353), (-0.427, 0.337), (-0.605, 0.328),
               (-0.765, 0.321), (-0.833, 0.330)]
    perimeter = spline(outline, 3, closed=True)
    center = sum(perimeter, Vector((0.0, 0.0))) / len(perimeter)
    stamped_sections = [(0.85, 0.135), (0.967, 0.155), (1.00, 0.174), (0.983, 0.201),
                        (0.942, 0.233), (0.845, 0.255), (0.665, 0.268), (0.410, 0.272),
                        (0.131, 0.273)]
    for sign in (-1, 1):
        side = "Left" if sign > 0 else "Right"
        vertices = []

        def panel_relief(x, z, fraction):
            relief = 0.023 * max(0.0, (0.505 - z) / 0.17) - 0.014 * max(0.0, (z - 0.52) / 0.12)
            tail_turn = max(0.0, min(1.0, (-x - 0.56) / 0.215)) ** 1.25
            shoulder = max(0.0, min(1.0, (z - 0.475) / 0.095))
            if sign > 0:
                relief -= (0.024 + 0.037 * max(0.0, min(1.0, (-x - 0.57) / 0.20))
                           + 0.018 * max(0.0, (z - 0.52) / 0.12) + 0.012 * (1.0 - fraction))
                hem = max(0.0, min(1.0, (0.49 - z) / 0.09))
                forward_curve = max(0.0, 1.0 - abs(x + 0.40) / 0.14)
                spare_relief = max(0.0, min(1.0, (z - 0.41) / 0.10))
                relief += (0.006 * shoulder * forward_curve
                           - (0.026 - 0.019 * spare_relief) * tail_turn - 0.010 * hem)
            else:
                relief -= 0.046 * tail_turn + 0.008 * shoulder
            return relief

        for fraction, offset in stamped_sections:
            for point in perimeter:
                x, z = center + fraction * (point - center)
                # Pressed panels carry a broad, near-flat central face and a tight edge return.
                vertices.append((x, sign * (offset + panel_relief(x, z, fraction)), z))
        faces = loop_faces(len(perimeter), len(stamped_sections))
        mesh(f"{side} pressed side panel", station, vertices, faces, m["paint"])
        tube(f"{side} cowl body beading", station,
             [(x, sign * (0.172 + panel_relief(x, z, 1.0)), z) for x, z in perimeter],
             0.0024, m["rubber"], closed=True)
        panel = BVHTree.FromPolygons(vertices, faces)

        def fitted_face(x, z, offset=0.0):
            hit, _, _, _ = panel.ray_cast(Vector((x, sign * 0.36, z)), Vector((0, -sign, 0)), 0.24)
            if hit is None:
                raise ValueError(f"{side} panel detail off its stamped surface at {x:.3f}, {z:.3f}")
            return (x, hit.y + sign * offset, z)

        if sign < 0:
            vent_outline = [(-0.681, 0.391), (-0.670, 0.470), (-0.654, 0.484), (-0.460, 0.487),
                            (-0.443, 0.474), (-0.444, 0.395), (-0.461, 0.382), (-0.665, 0.381)]
            cooling = cushion("Pressed engine cooling panel", station, vent_outline,
                              lambda x, z, t: fitted_face(x, z, 0.001 + 0.006 * t), m["paint"])
            cooling_surface = BVHTree.FromPolygons([vertex.co for vertex in cooling.data.vertices],
                                                   [face.vertices[:] for face in cooling.data.polygons])

            def cooling_face(x, z, offset):
                hit, _, _, _ = cooling_surface.ray_cast(Vector((x, -0.36, z)), Vector((0, 1, 0)), 0.24)
                if hit is None:
                    raise ValueError(f"Cooling slot detail off its backing at {x:.3f}, {z:.3f}")
                return (x, hit.y - offset, z)

            for row in range(5):
                z = 0.395 + row * 0.016
                left, right = -0.662 + 0.003 * row, -0.465 + 0.001 * row
                slot = [(left, z), (left + 0.012, z + 0.0045), (right - 0.009, z + 0.0055),
                        (right, z + 0.002), (right - 0.010, z - 0.0025), (left + 0.010, z - 0.0045)]
                cushion("Right cowl cooling slot inset", station, slot,
                        lambda x, level, t: cooling_face(x, level, 0.0010 + 0.0012 * t), m["rubber"], samples=2)
                tube("Pressed cooling louvre lip", station,
                     [cooling_face(left + 0.015 + (right - left - 0.024) * index / 6,
                                   z + 0.0055, 0.0021) for index in range(7)],
                     0.00125, m["paint"], sides=6)
        else:
            hatch = [(-0.672, 0.513), (-0.653, 0.570), (-0.625, 0.590), (-0.446, 0.600),
                     (-0.415, 0.587), (-0.410, 0.513), (-0.430, 0.497), (-0.653, 0.496)]
            cushion("Left cowl tool compartment door", station, hatch,
                    lambda x, z, t: fitted_face(x, z, 0.0018 + 0.0055 * t), m["paint"])
            tube("Tool door perimeter seal", station, [fitted_face(x, z, 0.003) for x, z in spline(
                hatch, 3, closed=True)], 0.00165, m["rubber"], sides=7, closed=True)
            rod("Tool door barrel lock", station, fitted_face(-0.547, 0.572, 0.004),
                fitted_face(-0.547, 0.572, 0.009), 0.0068, m["chrome"], 12)
            tube("Left cowl rub strip", station,
                 [fitted_face(x, 0.474, 0.0038) for x in (-0.738, -0.685, -0.606, -0.526)],
                 0.0041, m["rubber"], sides=7)
    rear_powertrain(m)
    fender("Rear rolled fender", station, -0.615, 0.216, 0.238, (30, 172), 0.097, m)
    flap_sections = [(0.224, -0.903, 0.051), (0.231, -0.905, 0.059), (0.255, -0.907, 0.066),
                     (0.298, -0.905, 0.072), (0.333, -0.892, 0.079), (0.368, -0.874, 0.082)]
    across = (-1, -0.75, -0.40, 0, 0.40, 0.75, 1)
    flap_rings = [(u, 0) for u in across] + [(u, 0.004) for u in reversed(across)]
    mesh("Rear splash flap", station,
         [(x - 0.005 * (1 - u * u) + depth, u * half_width, z)
          for z, x, half_width in flap_sections for u, depth in flap_rings],
         loop_faces(len(flap_rings), len(flap_sections)), m["rubber"])
    wheel("Rear-mounted spare", station, (-0.811, 0.0, 0.661), m, spare=True)
    for sign in (-1, 1):
        tube("Bolted spare carrier brace", station, spline([(-0.773, sign * 0.067, 0.530),
             (-0.768, sign * 0.100, 0.621), (-0.741, sign * 0.114, 0.694),
             (-0.690, sign * 0.101, 0.730)], 3), 0.0075, m["steel"])
        rod("Spare brace attachment bolt", station, (-0.769, sign * 0.086, 0.664),
            (-0.780, sign * 0.086, 0.664), 0.0085, m["chrome"], 6)
    rod("Spare mounting spindle", station, (-0.779, 0, 0.662), (-0.719, 0, 0.662), 0.025, m["steel"], 16)
    for index in range(3):
        angle = 2.0 * PI * index / 3.0
        y, z = 0.087 * math.cos(angle), 0.661 + 0.087 * math.sin(angle)
        rod("Spare wheel fastener", station, (-0.852, y, z), (-0.845, y, z), 0.006, m["chrome"], 6)
    seat_frame = material("SeatFrameBlackEnamel", (0.033, 0.037, 0.039), 0.38, 0.42)
    # Longitudinal sections are (x, top, half-width, bottom) in metres. The rider's broad
    # crown retains its original height at the driver contact station.
    saddles = (
        ("Rider", [(-0.396, 0.818, 0.081, 0.792), (-0.376, 0.836, 0.124, 0.787),
                   (-0.335, 0.845, 0.140, 0.775), (-0.274, 0.848, 0.142, 0.772),
                   (-0.245, 0.848, 0.140, 0.770), (-0.165, 0.844, 0.106, 0.770),
                   (-0.095, 0.836, 0.072, 0.776), (-0.071, 0.823, 0.053, 0.789)], 0.45),
        ("Pillion", [(-0.733, 0.805, 0.070, 0.766), (-0.715, 0.820, 0.111, 0.760),
                     (-0.669, 0.824, 0.121, 0.760), (-0.599, 0.823, 0.124, 0.774),
                     (-0.520, 0.819, 0.118, 0.786), (-0.457, 0.816, 0.104, 0.791),
                     (-0.434, 0.809, 0.074, 0.792)], 0.44),
    )
    for name, sections, exponent in saddles:
        profile = [(x, (top + bottom) * 0.5, width, (top - bottom) * 0.5) for x, top, width, bottom in sections]
        longitudinal_loft(f"Separate {name.lower()} saddle", station, profile, m["vinyl"],
                          count=20, exponent=exponent)
        # The welt follows the same signed cross-section as the vinyl rather than floating at its bounding width.
        seam_angle = -PI / 5
        edge = [(x, width * math.cos(seam_angle) ** exponent,
                 middle + half_depth * signed_power(math.sin(seam_angle), exponent))
                for x, middle, width, half_depth in spline(profile, 3)]
        tube(f"{name} saddle fitted welt", station, edge + [(x, -y, z) for x, y, z in reversed(edge)],
             0.0015, m["rubber"], sides=6, closed=True)
        pan = [(x, bottom + 0.004, width * 0.81, 0.007) for x, _, width, bottom in sections]
        longitudinal_loft(f"{name} saddle rolled steel pan", station, pan, seat_frame, count=12, exponent=0.47)

    # The spare-equipped split-seat reference has a low black return loop and separate carrier brackets.
    grab_rail_side = [(-0.480, 0.110, 0.746), (-0.504, 0.146, 0.747), (-0.571, 0.160, 0.744),
                      (-0.662, 0.159, 0.738), (-0.715, 0.153, 0.720), (-0.736, 0.132, 0.699),
                      (-0.738, 0.094, 0.691)]
    grab_rail = grab_rail_side + [(-0.738, 0.0, 0.690)]
    grab_rail += [(x, -y, z) for x, y, z in reversed(grab_rail_side)]
    tube("Pillion wraparound grab rail", station, spline(grab_rail, 3), 0.008, seat_frame, sides=10)
    for sign in (-1, 1):
        tube("Pillion saddle carrier runner", station, spline([(-0.706, sign * 0.104, 0.706),
             (-0.707, sign * 0.106, 0.741), (-0.680, sign * 0.112, 0.753),
             (-0.557, sign * 0.108, 0.771), (-0.469, sign * 0.084, 0.786)], 3), 0.006, seat_frame)
        rod("Pillion rail rear mounting stay", station, (-0.708, sign * 0.102, 0.690),
            (-0.726, sign * 0.145, 0.710), 0.007, seat_frame)
        rod("Pillion rail forward mounting stay", station, (-0.478, sign * 0.086, 0.761),
            (-0.492, sign * 0.127, 0.747), 0.008, seat_frame)
        rod("Pillion rail mounting bolt", station, (-0.486, sign * 0.109, 0.749),
            (-0.486, sign * 0.119, 0.749), 0.0048, m["steel"], 6)

    longitudinal_loft("Rider saddle hinge pedestal", station,
                      [(-0.270, 0.722, 0.047, 0.015), (-0.246, 0.725, 0.045, 0.017),
                       (-0.218, 0.732, 0.042, 0.021), (-0.184, 0.751, 0.040, 0.018),
                       (-0.153, 0.770, 0.033, 0.012)], seat_frame, count=16, exponent=0.62)
    rod("Rider saddle transverse hinge pin", station, (-0.158, -0.047, 0.770),
        (-0.158, 0.047, 0.770), 0.006, m["steel"], 10)
    for sign in (-1, 1):
        y = sign * 0.091
        rod("Saddle spring lower cup", station, (-0.333, y, 0.742), (-0.333, y, 0.748), 0.019, seat_frame)
        rod("Saddle spring upper cup", station, (-0.333, y, 0.773), (-0.333, y, 0.778), 0.018, seat_frame)
        helix = [(-0.333 + 0.014 * math.cos(2 * PI * i / 9),
                  y + 0.014 * math.sin(2 * PI * i / 9), 0.748 + 0.026 * i / 27)
                 for i in range(28)]
        tube("Saddle coil spring", station, helix, 0.0025, seat_frame, sides=6)
    rod("Fuel filler neck between saddles", station, (-0.417, 0, 0.780), (-0.417, 0, 0.792), 0.014, m["steel"], 14)
    rod("Fuel filler cap", station, (-0.417, 0, 0.789), (-0.417, 0, 0.800), 0.016, m["rubber"], 16)
    tail_parts = len(STATIONS[station])
    light_outline = [(-0.079, 0.520), (-0.072, 0.553), (-0.060, 0.558), (0.060, 0.558),
                     (0.072, 0.553), (0.079, 0.520), (0.062, 0.492), (-0.062, 0.492)]
    cushion("Tail lamp spacer", station, light_outline, lambda y, z, t: (-0.824 - 0.025 * t, y, z), m["paint"])
    cushion("Tail lamp beading", station, light_outline, lambda y, z, t: (-0.845 - 0.006 * t, y, z), m["rubber"])
    lens = [(y * 0.91, 0.525 + (z - 0.525) * 0.84) for y, z in light_outline]
    cushion("Tail red prismatic lens", station, lens, lambda y, z, t: (-0.851 - 0.017 * t, y, z), m["tail_lens"])
    for z in (0.512, 0.520, 0.528, 0.536):
        tube("Tail lamp horizontal prism", station, [(-0.861, -0.053, z), (-0.869, 0, z), (-0.861, 0.053, z)],
             0.0010, m["tail_lens"], sides=6)
    for sign in (-1, 1):
        y = sign * 0.060
        rod("Tail lens screw", station, (-0.866, y, 0.525), (-0.858, y, 0.525), 0.0035, m["steel"], 8)
    for part in STATIONS[station][tail_parts:]:
        part.data.transform(Matrix.Translation((-0.025, 0, -0.104)))
    # The pressed centre return continues from behind the lamp down over the
    # wheel opening. Its rear crown gives the plate a separate mounting surface.
    return_rings = [(0.333, -0.855, 0.069, 0.020), (0.351, -0.854, 0.083, 0.023),
                    (0.385, -0.845, 0.098, 0.026), (0.419, -0.820, 0.110, 0.044),
                    (0.446, -0.799, 0.110, 0.047), (0.458, -0.789, 0.094, 0.044)]
    count = 20
    vertices = []
    for z, x, width, depth in return_rings:
        for index in range(count):
            angle = 2 * PI * index / count
            vertices.append((x + depth * math.cos(angle), width * math.sin(angle), z))
    mesh("Central rear return pressing", station, vertices, loop_faces(count, len(return_rings)), m["paint"])

    def rear_plate_x(z):
        return -0.917 + 0.25 * (z - 0.339)

    plate = [(-0.068, 0.365), (-0.064, 0.368), (0.064, 0.368), (0.068, 0.365),
             (0.068, 0.323), (0.064, 0.320), (-0.064, 0.320), (-0.068, 0.323)]
    mesh("Rear plate panel", station,
         [(rear_plate_x(z) + depth, y, z) for depth in (0, 0.0025) for y, z in plate],
         loop_faces(len(plate), 2), m["ivory"])
    for y in (-0.049, 0.049):
        rod("Rear plate spacer boss", station, (-0.866, y, 0.354),
            (rear_plate_x(0.354) + 0.0025, y, 0.354), 0.007, m["steel"], 10)
        rod("Rear plate fixing screw", station, (rear_plate_x(0.354) + 0.001, y, 0.354),
            (rear_plate_x(0.354) - 0.0015, y, 0.354), 0.003, m["steel"], 8)
    detail_z = 0.342
    for left, right in ((-0.052, -0.020), (-0.014, 0.018), (0.024, 0.049)):
        rod("Unnumbered plate detail", station,
            (rear_plate_x(detail_z) - 0.0006, left, detail_z),
            (rear_plate_x(detail_z) - 0.0006, right, detail_z), 0.0013, m["rubber"], 6)


def centre_stand(m, *, deployed=False):
    station = "Body"
    pivot = Vector(STAND_PIVOT)
    fold = Matrix.Identity(4) if deployed else (
        Matrix.Translation(pivot) @ Matrix.Rotation(STAND_FOLDED_ANGLE, 4, "Y") @ Matrix.Translation(-pivot))
    for side in (-1, 1):
        leg = "left" if side > 0 else "right"
        cushion("Centre stand " + leg + " hinge saddle", station,
                [(-0.097, 0.264), (-0.083, 0.229), (-0.065, 0.222),
                 (-0.051, 0.237), (-0.052, 0.266)],
                lambda x, z, h: (x, side * (0.099 + 0.019 * h), z), m["steel"], samples=2)
        rod("Centre stand " + leg + " hinge pin", station,
            (pivot.x, side * 0.087, pivot.z), (pivot.x, side * 0.132, pivot.z),
            0.009, m["steel"], 12)
        # The shoes reach below the riding contact plane when deployed, so a
        # parked scooter can rest on the rear tyre and lift the front wheel.
        leg_points = [(-0.067, side * 0.101, 0.237), (-0.063, side * 0.108, 0.194),
                      (-0.076, side * 0.119, 0.104), (-0.092, side * 0.132, -0.004)]
        tube("Centre stand moving " + leg + " formed leg", station,
             [fold @ point for point in spline(leg_points, 2)], 0.010, m["steel"], sides=8)
        rod("Centre stand moving " + leg + " foot plate", station,
            fold @ Vector((-0.092, side * 0.132, -0.014)),
            fold @ Vector((-0.092, side * 0.132, -0.0055)), 0.015, m["steel"], 12)
    tube("Centre stand moving cross brace", station, [fold @ point for point in spline([
         (-0.072, -0.114, 0.149), (-0.071, -0.072, 0.152),
         (-0.071, 0.072, 0.152), (-0.072, 0.114, 0.149)], 2)], 0.009, m["steel"], sides=8)
    tube("Centre stand moving left operating tang", station, [fold @ point for point in spline([
         (-0.079, 0.122, 0.086), (-0.097, 0.151, 0.069),
         (-0.113, 0.185, 0.066), (-0.125, 0.199, 0.071)], 2)],
         0.0062, m["steel"], sides=8)
    rod("Centre stand moving tang tread", station, fold @ Vector((-0.123, 0.196, 0.070)),
        fold @ Vector((-0.135, 0.207, 0.073)), 0.0085, m["rubber"], 8)
    fixed_eye = Vector((-0.156, 0.090, 0.239))
    moving_eye = fold @ Vector((-0.066, 0.087, 0.203))
    rod("Centre stand return spring frame tab", station, (-0.157, 0.091, 0.276), fixed_eye,
        0.0055, m["steel"], 8)
    rod("Centre stand moving spring eye", station, fold @ Vector((-0.066, 0.109, 0.203)),
        moving_eye, 0.0044, m["steel"], 8)
    direction = (moving_eye - fixed_eye).normalized()
    normal = direction.cross(Vector((0, 1, 0))).normalized()
    binormal = direction.cross(normal)
    spring = [fixed_eye]
    for index in range(49):
        point = fixed_eye.lerp(moving_eye, 0.12 + 0.76 * index / 48)
        angle = 16 * PI * index / 48
        spring.append(point + 0.0049 * (math.cos(angle) * normal + math.sin(angle) * binormal))
    spring.append(moving_eye)
    tube("Centre stand return spring", station, spring, 0.00135, m["steel"], sides=5)
    rod("Centre stand rubber stop mounting stud", station, (-0.202, 0.119, 0.281),
        (-0.202, 0.119, 0.246), 0.0055, m["steel"], 10)
    rod("Centre stand rubber stop", station, (-0.202, 0.119, 0.248), (-0.202, 0.119, 0.229),
        0.0105, m["rubber"], 10)


def body_front(m):
    station = "Body"
    floor = longitudinal_loft("Step-through floor pressing", station,
                              [(-0.295, 0.349, 0.116, 0.045), (-0.218, 0.308, 0.170, 0.036),
                               (-0.142, 0.280, 0.204, 0.024), (-0.025, 0.273, 0.222, 0.025),
                               (0.116, 0.275, 0.223, 0.023), (0.229, 0.285, 0.215, 0.026),
                               (0.305, 0.306, 0.205, 0.038), (0.364, 0.345, 0.182, 0.046),
                               (0.425, 0.409, 0.148, 0.053), (0.450, 0.445, 0.114, 0.052)],
                              m["paint"], exponent=0.29)
    longitudinal_loft("Raised frame tunnel between foot lanes", station,
                      [(-0.241, 0.329, 0.081, 0.054), (-0.130, 0.308, 0.082, 0.036),
                       (0.021, 0.300, 0.073, 0.032), (0.163, 0.301, 0.070, 0.033),
                       (0.271, 0.310, 0.069, 0.035), (0.338, 0.338, 0.067, 0.036),
                       (0.385, 0.385, 0.066, 0.040), (0.410, 0.421, 0.073, 0.036)],
                      m["paint"], exponent=0.31)
    floor_bvh = BVHTree.FromPolygons([v.co for v in floor.data.vertices],
                                     [tuple(p.vertices) for p in floor.data.polygons])

    def floor_top(x, y):
        hit, _, _, _ = floor_bvh.ray_cast(Vector((x, y, 0.70)), Vector((0, 0, -1)), 0.60)
        if hit is None:
            raise ValueError(f"Footboard trim is outside the pressing at {x:.3f}, {y:.3f}")
        return hit.z

    apron_sections = spline([(0.403, 0.394, 0.137, 0.020),
                             (0.414, 0.430, 0.172, 0.021),
                             (0.411, 0.477, 0.207, 0.022),
                             (0.407, 0.540, 0.225, 0.022),
                             (0.419, 0.617, 0.229, 0.024),
                             (0.412, 0.700, 0.233, 0.023),
                             (0.390, 0.778, 0.230, 0.021),
                             (0.362, 0.856, 0.222, 0.019),
                             (0.342, 0.918, 0.208, 0.017),
                             (0.336, 0.947, 0.173, 0.014),
                             (0.335, 0.953, 0.137, 0.013)], 4)

    def apron_edge_z(z, shoulder):
        return z - 0.016 * shoulder * max(0.0, min(1.0, (z - 0.815) / 0.105))

    def apron_face(y, z):
        lower, upper = next((a, b) for a, b in zip(apron_sections, apron_sections[1:])
                            if a[1] <= z <= b[1])
        weight = (z - lower[1]) / (upper[1] - lower[1])
        a, w, thickness = ((1 - weight) * lower[i] + weight * upper[i] for i in (0, 2, 3))
        sideways = min(abs(y) / w, 0.999)
        return a - 0.033 * sideways ** 2 + thickness * math.sqrt(1 - sideways ** (2 / 0.84))

    vertices = []
    for x, z, width, depth in apron_sections:
        for side in range(32):
            theta = 2 * PI * side / 32
            sideways = signed_power(math.cos(theta), 0.84)
            shoulder = abs(sideways) ** 4
            vertices.append((x - 0.033 * sideways ** 2 + depth * math.sin(theta),
                             width * sideways, apron_edge_z(z, shoulder)))
    mesh("Curved steel leg shield", station, vertices, loop_faces(32, len(apron_sections)), m["paint"])
    edge_cap = [(0.335 - 0.033 * (y / 0.137)**2, y, apron_edge_z(0.953, (y / 0.137)**4))
                for y in (-0.108, -0.072, -0.036, 0.0, 0.036, 0.072, 0.108)]
    rolled = [(x - 0.033, -width, apron_edge_z(z, 1)) for x,z,width,_ in apron_sections]
    rolled.extend(edge_cap)
    rolled.extend((x - 0.033, width, apron_edge_z(z, 1))
                  for x,z,width,_ in reversed(apron_sections))
    tube("Rolled leg shield binding", station, rolled, 0.0042, m["rubber"], sides=8, closed=True)
    horn_sections = spline([
        (0.534, 0.043, 0.008), (0.546, 0.062, 0.038), (0.576, 0.065, 0.050),
        (0.614, 0.063, 0.048), (0.654, 0.041, 0.044), (0.693, 0.028, 0.038),
        (0.759, 0.026, 0.040), (0.814, 0.027, 0.048), (0.866, 0.034, 0.058),
        (0.904, 0.034, 0.061), (0.933, 0.028, 0.058), (0.946, 0.020, 0.043),
    ], 2)

    def horn_dimensions(z):
        lower, upper = next((a, b) for a, b in zip(horn_sections, horn_sections[1:])
                            if a[0] <= z <= b[0])
        fraction = (z - lower[0]) / (upper[0] - lower[0])
        return ((1 - fraction) * lower[1] + fraction * upper[1],
                (1 - fraction) * lower[2] + fraction * upper[2])

    def horn_face(y, z, width, relief, groove_depth):
        across = min(1.0, abs(y) / width)
        crown = max(0.0, 1.0 - across ** (2.0 / 0.77)) ** 0.45
        groove = max(0.0, min(1.0, (0.84 - across) / 0.22))
        return apron_face(y, z) - 0.003 + (relief + 0.003) * crown - groove * groove_depth

    grille_rows = (0.552, 0.565, 0.578, 0.591, 0.604)
    horn_levels = [(z, 0.0) for z, _, _ in horn_sections
                   if all(abs(z - center) > 0.0024 for center in grille_rows)]
    horn_levels.extend((center + offset, recess) for center in grille_rows
                       for offset, recess in ((-0.0024, 0.0), (-0.0015, 0.0030),
                                              (0.0015, 0.0030), (0.0024, 0.0)))
    vertices = []
    for z, recess in sorted(horn_levels):
        width, relief = horn_dimensions(z)
        for side in range(16):
            turn = 2 * PI * side / 16
            y = width * signed_power(math.cos(turn), 0.77)
            x = (horn_face(y, z, width, relief, recess) if side <= 8
                 else apron_face(y, z) - 0.003 + 0.006 * math.sin(turn))
            vertices.append((x, y, z))
    mesh("Front horncast and column base", station, vertices, loop_faces(16, len(horn_levels)), m["paint"])
    for z in grille_rows:
        width, relief = horn_dimensions(z)
        points = [(horn_face(y, z, width, relief, 0.0030) + 0.0003, y, z)
                  for y in (-0.58 * width, -0.34 * width, 0.0, 0.34 * width, 0.58 * width)]
        tube("Horncast grille slot", station, points, 0.0013, m["rubber"], sides=6)
    head = Vector(ROUTE["Fork"][0])
    axis = Vector(STEERING_AXIS)
    bearing_frame = Matrix.Translation(head) @ Vector((0, 1, 0)).rotation_difference(axis).to_matrix().to_4x4()
    for name, profile in (
        ("Fixed upper steering bearing housing",
         ((-0.070, 0.027), (-0.053, 0.033), (-0.032, 0.034), (-0.006, 0.031),
          (0.022, 0.026), (0.044, 0.023), (0.055, 0.022), (0.055, 0.020), (-0.070, 0.020))),
        ("Fixed lower steering bearing housing",
         ((-0.407, 0.031), (-0.392, 0.033), (-0.365, 0.037), (-0.338, 0.037),
          (-0.315, 0.034), (-0.302, 0.031), (-0.302, 0.028), (-0.407, 0.028))),
    ):
        housing = band(name, station, (0, 0, 0), profile, m["paint"], steps=14)
        housing.data.transform(bearing_frame)
    pocket = [(-0.109, 0.530), (-0.136, 0.559), (-0.133, 0.663), (-0.118, 0.705),
              (-0.089, 0.716), (0.089, 0.716), (0.118, 0.705), (0.133, 0.663),
              (0.136, 0.559), (0.109, 0.530)]
    cushion("Rider-side inner leg shield and storage case", station, pocket,
            lambda y,z,t: (apron_face(y, z) - 0.053 - 0.083 * t, y, z), m["rubber"], samples=2)
    pocket_lid = [(-0.084, 0.572), (-0.098, 0.599), (-0.091, 0.669), (-0.067, 0.683),
                  (0.067, 0.683), (0.091, 0.669), (0.098, 0.599), (0.084, 0.572)]
    tube("Inner storage lid seams", station,
         [(apron_face(y, z) - 0.123, y, z) for y,z in spline(pocket_lid, 2, closed=True)],
         0.0020, m["dial"], sides=6, closed=True)
    lock_x = apron_face(0.0, 0.665) - 0.137
    rod("Inner storage latch", station, (lock_x, 0.0, 0.665),
        (lock_x - 0.006, 0.0, 0.665), 0.008, m["steel"], 10)
    for sign in (-1, 1):
        indicator = [(-0.038,0.549),(0.038,0.549),(0.044,0.555),(0.044,0.602),
                     (0.038,0.608),(-0.038,0.608),(-0.044,0.602),(-0.044,0.555)]
        for name, finish, sections in (
            ("Front indicator carrier", m["paint"], ((-0.009,1.06),(0.020,1.0),(0.026,0.90))),
            ("Front amber indicator lens", m["amber"], ((0.025,0.79),(0.031,0.78),(0.032,0.70))),
        ):
            points = [(apron_face(0.171 + y * scale, z) + x, sign * (0.171 + y * scale),
                       0.579 + (z - 0.579) * scale) for x,scale in sections for y,z in indicator]
            mesh(name, station, points, loop_faces(len(indicator), len(sections)), finish, smooth=False)
    for sign in (-1, 1):
        mat_outline = [(-0.156, 0.080), (-0.149, 0.164), (-0.076, 0.193), (0.174, 0.194),
                       (0.305, 0.171), (0.324, 0.109), (0.249, 0.081), (-0.076, 0.081)]

        cushion("Fitted rubber floor mat", station, mat_outline,
                lambda x,y,t: (x,sign*y,floor_top(x,y)+0.003+0.003*t), m["rubber"], samples=2)
        for index in range(11):
            x = -0.113 + index * 0.032
            path = [(x, sign * 0.095, floor_top(x, 0.095) + 0.006),
                    (x + 0.022, sign * 0.134, floor_top(x + 0.022, 0.134) + 0.006),
                    (x, sign * 0.168, floor_top(x, 0.168) + 0.006)]
            tube("Shallow floor mat tread", station, path, 0.00135, m["rubber"], sides=6)
        edging = spline([(-0.239, 0.150), (-0.147, 0.197), (-0.031, 0.218),
                         (0.119, 0.220), (0.231, 0.211), (0.304, 0.201), (0.375, 0.172)], 3)
        tube("Bright floorboard edging", station,
             [(x, sign * y, floor_top(x,y) - 0.006) for x,y in edging], 0.0045, m["chrome"])
    tube("Rear brake pedal stem", station, [(0.226,-0.126,0.288),(0.231,-0.119,0.321),
         (0.246,-0.117,0.344)], 0.0065, m["steel"])
    longitudinal_loft("Ribbed right foot brake pad", station,
                      [(0.226,0.343,0.017,0.004),(0.244,0.346,0.028,0.006),
                       (0.266,0.344,0.025,0.005)], m["rubber"], count=12, exponent=0.45)
    STATIONS[station][-1].data.transform(Matrix.Translation((0,-0.119,0)))
    centre_stand(m)


def front_mudguard(m):
    station = "Fork"
    x, _, z = ROUTE["FrontWheel"][0]
    # Draw the forward return inward and carry the stamped crown back over the axle.
    # The side lips leave space for the moving tire and the aft end clears the deck.
    sections = spline([
        (29, 0.047, 0.242, 0.230), (36, 0.063, 0.255, 0.221),
        (48, 0.080, 0.291, 0.204), (65, 0.091, 0.316, 0.187),
        (83, 0.092, 0.334, 0.192), (97, 0.084, 0.333, 0.207),
        (107, 0.073, 0.303, 0.216), (117, 0.054, 0.269, 0.228),
    ], 3)
    outer_angles = [PI * (index / 14 - 0.5) for index in range(15)]
    vertices = []
    for angle, width, crown, lip in sections:
        heading = math.radians(angle)
        # Close the shell with an underside and narrow pressed returns at both lips.
        for thickness, profile in ((0.0, outer_angles), (0.004, reversed(outer_angles))):
            for cross in profile:
                y = (width - thickness * 0.35) * math.sin(cross)
                radius = lip + (crown - lip) * max(0.0, math.cos(cross)) ** 0.82 - thickness
                vertices.append((x + radius * math.cos(heading), y, z + radius * math.sin(heading)))
    mesh("Pressed front mudguard shell", station, vertices, loop_faces(30, len(sections)), m["paint"])
    trim = []
    for angle, _, crown, _ in sections:
        if 28 <= angle <= 73:
            direction = math.radians(angle)
            trim.append((x + (crown + 0.002) * math.cos(direction), 0,
                         z + (crown + 0.002) * math.sin(direction)))
    tube("Mudguard crown trim blade", station, trim, 0.0025, m["chrome"], sides=8)


def steering_hardware(m):
    station = "Fork"
    head = Vector(ROUTE[station][0])
    axis = Vector(STEERING_AXIS)
    # The painted shield hides the central steering shaft. Retain the exposed
    # collar under the head unit and the lower steel section at the link.
    rod("Steering stem upper collar", station, head + axis * 0.035, head + axis * 0.105,
        0.017, m["steel"], 16)
    rod("Lower concentric steering column", station, head - axis * 0.399, head - axis * 0.503,
        0.024, m["steel"], 16)
    front_mudguard(m)
    tube("Right single-sided front carrier", station, spline([
        (0.535, 0.000, 0.449), (0.577, -0.030, 0.415), (0.634, -0.072, 0.370),
        (0.676, -0.083, 0.319), (0.702, -0.084, 0.271),
    ], 3), 0.020, m["steel"], sides=16)

    # The axle trails its separate hinge. The wheel rolls on its own export
    # pivot while the hub backing plate, spring and cable turn with the fork.
    link_pivot = (0.702, -0.084, 0.271)
    axle = ROUTE["FrontWheel"][0]
    outline = [
        (0.593, 0.211), (0.611, 0.193), (0.639, 0.200), (0.688, 0.233),
        (0.722, 0.257), (0.727, 0.275), (0.711, 0.290), (0.691, 0.283),
        (0.666, 0.256), (0.621, 0.239), (0.600, 0.232),
    ]
    cushion("Right cast trailing link", station, outline,
            lambda x, z, relief: (x, -0.073 - 0.024 * relief, z), m["steel"])
    for label, x, _, z in (("Link hinge", *link_pivot), ("Front axle", *axle)):
        rod(label + " washer", station, (x, -0.083, z), (x, -0.106, z), 0.017, m["steel"], 16)
        rod(label + " hex head", station, (x, -0.104, z), (x, -0.114, z), 0.012, m["chrome"], 6)
    x, _, z = axle
    rod("Stationary front drum backing plate", station, (x, -0.050, z), (x, -0.064, z),
        0.078, m["steel"], 36)
    rod("Front brake arm", station, (0.650, -0.075, 0.253), (0.682, -0.085, 0.284),
        0.007, m["steel"], sides=8)
    rod("Front brake cable adjuster", station, (0.677, -0.089, 0.286), (0.675, -0.093, 0.313),
        0.005, m["chrome"], sides=8)
    tube("Front brake Bowden housing", station, spline([
        (0.507, -0.045, 0.535), (0.553, -0.087, 0.473), (0.588, -0.115, 0.412),
        (0.642, -0.108, 0.355), (0.675, -0.093, 0.311),
    ], 3), 0.0032, m["rubber"], sides=8)

    lower = Vector((0.650, -0.088, 0.239))
    upper = Vector((0.610, -0.086, 0.414))
    spring_axis = (upper - lower).normalized()
    first = spring_axis.cross(Vector((0, 1, 0))).normalized()
    second = spring_axis.cross(first).normalized()
    rod("Front damper canister", station, lower, lower.lerp(upper, 0.65), 0.014, m["steel"], sides=18)
    rod("Front damper rod", station, lower.lerp(upper, 0.54), upper, 0.008, m["chrome"], sides=14)
    for position in (0.15, 0.84):
        seat = lower.lerp(upper, position)
        rod("Front spring seat", station, seat - spring_axis * 0.003, seat + spring_axis * 0.003,
            0.023, m["steel"], 18)
    coil = []
    for index in range(61):
        fraction = index / 60
        angle = 2 * PI * (6.5 * fraction)
        center = lower.lerp(upper, 0.17 + 0.65 * fraction)
        coil.append(center + 0.020 * (math.cos(angle) * first + math.sin(angle) * second))
    tube("Single front coil spring", station, coil, 0.0032, m["steel"], sides=7)
    for label, mount in (("Damper upper mounting pin", upper), ("Damper lower mounting pin", lower)):
        rod(label, station, mount + Vector((0, -0.015, 0)), mount + Vector((0, 0.012, 0)),
            0.011, m["chrome"], 12)
    lower_fork_count = len(STATIONS[station])
    assemble_headset(m)
    bracket_height = Matrix.Translation(Vector((0, 0, UPPER_SHELL_LIFT)))
    for obj in STATIONS[station][lower_fork_count:]:
        obj.data.transform(bracket_height)


def dial_print(name, value, point, size, finish):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = value
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.resolution_u = 4
    curve.materials.append(finish)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    across = Vector((0, -1, 0))
    up = Vector((1, 0, 0.24)).normalized()
    obj.matrix_world = Matrix((across, up, across.cross(up))).transposed().to_4x4()
    obj.location = point
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    STATIONS["Fork"].append(obj)


def right_mirror(m):
    station = "Fork"
    center = MIRROR_CENTER
    normal = MIRROR_NORMAL
    lateral = normal.cross(Vector((0, 0, 1))).normalized()
    up = lateral.cross(normal).normalized()
    tube("Single round-mirror stalk", station, spline([(0.299,-0.173,1.041),(0.278,-0.218,1.155),
         center - normal * 0.009], 3), 0.0045, m["chrome"])
    rod("Round black mirror housing", station, center - normal * 0.016,
        center - normal * 0.003, 0.044, m["rubber"], 36)
    vertices = [center]
    steps, rings = 40, 5
    for ring in range(1, rings + 1):
        fraction = ring / rings
        for index in range(steps):
            phase = 2 * PI * index / steps
            vertices.append(center - normal * (0.0028 * fraction ** 2)
                            + (lateral * math.cos(phase) + up * math.sin(phase)) * (0.039 * fraction))
    triangles = [(0, 1 + index, 1 + (index + 1) % steps) for index in range(steps)]
    faces = triangles + [tuple(index + 1 for index in face)
                         for face in loop_faces(steps, rings, caps=False)]
    glass = mesh("Round mirror inset", station, vertices, faces, m["mirror_lens"])
    uv = glass.data.uv_layers.new(name="Surface")
    for loop in glass.data.loops:
        direction = glass.data.vertices[loop.vertex_index].co - center
        uv.data[loop.index].uv = (0.5 + direction.dot(lateral) / 0.078, 0.5 + direction.dot(up) / 0.078)
    glass["preserve_optical_uv"] = True
    rim = [center - normal * 0.0027
           + (lateral * math.cos(2 * PI * i / steps) + up * math.sin(2 * PI * i / steps)) * 0.041
           for i in range(steps)]
    tube("Round mirror bezel", station, rim, 0.0019, m["chrome"], sides=6, closed=True)


def assemble_headset(m):
    station = "Fork"
    center = (0.416, 0.0, 1.034)
    # Rotating die-cast carrier, separate lamp shell, retaining rim and lens.
    band("Pressed headlamp and meter nacelle", station, center,
         [(-0.120, 0.029), (-0.101, 0.044), (-0.067, 0.059),
          (-0.024, 0.074), (0.006, 0.083), (0.023, 0.081),
          (0.020, 0.069), (0.004, 0.067), (-0.100, 0.028)], m["paint"], transverse=True)
    band("Headlamp seating gasket", station, center,
         [(0.020,0.069),(0.026,0.069),(0.026,0.077),(0.021,0.078)], m["rubber"], transverse=True)
    band("Chrome headlamp retaining ring", station, center,
         [(0.020,0.080),(0.026,0.081),(0.031,0.078),(0.032,0.073),
          (0.027,0.071),(0.022,0.072)], m["chrome"], transverse=True)
    band("Recessed reflector bowl", station, center,
         [(-0.009,0.015),(0.001,0.039),(0.012,0.059),(0.022,0.071),
          (0.019,0.070),(0.008,0.055),(-0.012,0.015)], m["headlamp_lens"], transverse=True)
    rod("Headlamp bulb shield", station, (0.426,0,1.034), (0.439,0,1.034), 0.011, m["steel"], 16)
    band("Curved clear headlamp lens", station, center,
         [(0.028,0.072),(0.033,0.068),(0.037,0.056),(0.040,0.036),
          (0.041,0.012),(0.041,0.0005),(0.037,0.0005),(0.036,0.035),(0.027,0.070)],
         m["glaze"], transverse=True)
    for index in range(-7, 8):
        y = index * 0.008
        span = math.sqrt(0.066**2-y*y)
        optical_path = [(0.4573 - 0.012 * ((y*y+z*z)**0.5/0.072)**3, y, 1.034+z)
                        for z in (-span, -span*0.5, 0, span*0.5, span)]
        tube("Moulded headlamp lens flute", station, optical_path, 0.00065, m["lens"], sides=6)

    # A recessed mechanical meter is carried by the casting, with a back
    # cover, bevel, dial and odometer opening represented as independent pieces.
    shell_outline = [(0.260,-0.022),(0.270,-0.057),(0.326,-0.060),(0.363,-0.031),
                     (0.365,0.030),(0.326,0.061),(0.270,0.056),(0.260,0.024)]
    def deck(x, y, depth):
        return (x, y, 1.076 + 0.24 * (x - 0.30) + depth)
    longitudinal_loft("Cast instrument carrier joined to steering head", station,
                      [(0.258,1.058,0.025,0.012),(0.277,1.067,0.048,0.019),
                       (0.306,1.071,0.058,0.022),(0.345,1.079,0.054,0.021),
                       (0.373,1.078,0.046,0.017),(0.396,1.070,0.036,0.012)],
                      m["paint"], exponent=0.64)
    cushion("Pressed handlebar upper cover", station, shell_outline,
            lambda x,y,t: deck(x,y,0.004 + 0.017*t), m["paint"])
    dial_outline = [(0.278,-0.013),(0.290,-0.053),(0.322,-0.054),(0.353,-0.025),
                    (0.356,0.024),(0.322,0.055),(0.290,0.053),(0.278,0.013)]
    tube("Mechanical speedometer metal rim", station, [deck(x,y,0.022) for x,y in spline(dial_outline,3,closed=True)],
         0.0024,m["chrome"],closed=True)
    face = [(0.317 + (x-0.317) * 0.91, y*0.91) for x,y in dial_outline]
    cushion("Inset black speed and odometer face",station,face,lambda x,y,t: deck(x,y,0.0175+0.0015*t),m["dial"])
    for index in range(13):
        heading = math.radians(-100 + 200 * index / 12)
        x = 0.301 + 0.044 * math.cos(heading)
        y = 0.045 * math.sin(heading)
        tick_end = (x, y, 0.020)
        tick_start = (0.301+(x-0.301)*0.87, y*0.88, 0.020)
        rod("Mechanical dial graduation",station,deck(*tick_start),deck(*tick_end),0.00065,m["ivory"],6)
        if index % 2 == 0:
            dial_print("Dial numeral",str(index*10),deck(0.301+(x-0.301)*0.68,y*0.70,0.0205),
                       0.0068,m["ivory"])
    odometer = [(0.302,-0.015),(0.310,-0.015),(0.310,0.015),(0.302,0.015)]
    cushion("Recessed mechanical odometer window",station,odometer,
            lambda x,y,t: deck(x,y,0.020+0.0008*t),m["rubber"],samples=1)
    dial_print("Speedometer units","km/h",deck(0.287,0.000,0.0205),0.0054,m["ivory"])
    zero_heading = math.radians(-100)
    rod("Speedometer needle", station, deck(0.301, 0, 0.024),
        deck(0.301 + 0.039 * math.cos(zero_heading), 0.039 * math.sin(zero_heading), 0.024), 0.0011, m["red"], 7)

    for sign in (-1,1):
        vertices = []
        sections = ((0.041,0.321,1.038,0.044,0.027),
                    (0.091,0.315,1.035,0.037,0.021),
                    (0.152,0.298,1.029,0.030,0.015),
                    (0.196,0.283,1.025,0.021,0.014),
                    (0.226,0.271,1.024,0.014,0.012))
        for y,x,z,half_x,half_z in sections:
            for index in range(16):
                angle = 2*PI*index/16
                vertices.append((x+half_x*signed_power(math.cos(angle),0.65),sign*y,
                                 z+half_z*signed_power(math.sin(angle),0.65)))
        mesh("Cast handlebar wing",station,vertices,loop_faces(16,len(sections)),m["steel"])
        rod("Twist gear sleeve" if sign > 0 else "Throttle sleeve",station,
            (0.268,sign*0.190,1.024),(0.267,sign*0.234,1.024),0.019,m["steel"],16)
        rod("Ribbed rubber handgrip",station,(0.267,sign*0.234,1.024),(0.267,sign*0.344,1.025),
            0.0175,m["rubber"],16)
        for index in range(7):
            y = 0.240 + 0.014 * index
            rod("Moulded grip rib",station,(0.267,sign*y,1.024),(0.267,sign*(y+0.002),1.024),
                0.0183,m["rubber"],12)
        tube("Clutch lever" if sign > 0 else "Front brake lever",station,
             spline([(0.304,sign*0.186,1.031),(0.315,sign*0.226,1.028),
                     (0.307,sign*0.277,1.024),(0.290,sign*0.307,1.022)],3),0.0042,m["chrome"])
        rod("Lever pivot pin",station,(0.304,sign*0.187,1.017),(0.304,sign*0.187,1.039),0.005,m["steel"],10)
        tube("Control cable exit",station,spline([(0.308,sign*0.182,1.015),(0.344,sign*0.110,0.996),
             (0.374,sign*0.047,0.992),(0.378,sign*0.033,0.961)],3),0.0027,m["rubber"])
    for index in range(5):
        rod("Hand-shift index stamp",station,
            (0.263 + index*0.004,0.201 + index*0.003,1.045),
            (0.265 + index*0.004,0.201 + index*0.003,1.045),0.0008,m["dial"],6)
    right_mirror(m)


def gltf(point):
    x, y, z = point
    return [round(v, 6) for v in (x, z, -y)]


def unreal(point, metres=True):
    x, y, z = point
    multiplier = 100 if metres else 1
    return [round(multiplier * v, 6) for v in (x, -y, z)]


def glb_info(path):
    data = path.read_bytes()
    size = int.from_bytes(data[12:16], "little")
    document = json.loads(data[20:20 + size])
    assert len(document["meshes"]) == 1 and "animations" not in document
    triangles = sum(document["accessors"][primitive["indices"]]["count"] // 3
                    for primitive in document["meshes"][0]["primitives"])
    record = {"file": path.name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
              "triangles": triangles, "surfaces": len(document["meshes"][0]["primitives"])}
    painted = [material["name"] for material in document.get("materials", ())
               if material.get("pbrMetallicRoughness", {}).get("baseColorTexture")]
    if painted:
        record.update({"reviewed_finish_slots": painted, "embedded_images": len(document["images"])})
    return record


def compact(objects, name, pivot):
    bpy.ops.object.select_all(action="DESELECT")
    active = None
    for original in objects:
        data = original.data.copy()
        data.transform(Matrix.Translation(-Vector(pivot)))
        copy = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(copy)
        copy.select_set(True)
        active = active or copy
    bpy.context.view_layer.objects.active = active
    if len(objects) > 1:
        bpy.ops.object.join()
    active.name = name
    active.data.name = name
    return active


def export(output, name, objects, pivot, *, textures=False):
    active = compact(objects, name, pivot)
    triangles = active.modifiers.new("Export triangles for tangent space", "TRIANGULATE")
    triangles.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=triangles.name)
    path = output / (name + ".glb")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_animations=False, export_tangents=True,
                              export_image_format="AUTO" if textures else "NONE")
    bpy.data.objects.remove(active, do_unlink=True)
    return glb_info(path)


def removable_objects():
    sections = {}
    assigned = set()
    for name, (parent, _, prefixes) in SERVICE_ASSEMBLIES.items():
        station = parent
        while station in SERVICE_ASSEMBLIES:
            station = SERVICE_ASSEMBLIES[station][0]
        objects = [obj for obj in STATIONS[station] if obj.name.startswith(prefixes)]
        if not objects or assigned.intersection(objects):
            raise ValueError(f"Missing or multiply assigned Chetak service part: {name}")
        sections[name] = objects
        assigned.update(objects)
    return sections, assigned


def export_assets(output):
    vertices = [gltf(vertex.co) for items in STATIONS.values() for obj in items for vertex in obj.data.vertices]
    mins = [min(v[i] for v in vertices) for i in range(3)]
    maxs = [max(v[i] for v in vertices) for i in range(3)]
    dimensions = [round(maximum - minimum, 6) for minimum, maximum in zip(mins, maxs)]
    record = {
        "schema": 1,
        "id": "chetak-classic-v001",
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": "4ba0dca0adf64dd889f553f4a847c7c7",
        "source": SOURCE_URL,
        "creator": "Amal.Kumar",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_sha256": SOURCE_HASH,
        "source_geometry_reused": False,
        "visual_target": "1996-style Indian-market petrol Chetak 12V Electronic two-stroke, with period rear spare carrier",
        "visual_references": {
            "owner_photo_1996": "https://commons.wikimedia.org/wiki/File:Bajaj_Chetak_1996_2_stroke.jpg",
            "bajaj_heritage": "https://www.chetak.com/our-presence",
            "factory_parts_catalog_later_four_stroke": "https://africanbikersworld.com/manuals/bajaj/assets/files/Bajaj_Chetak-SparePartsCatalogRevDec2004.pdf",
            "two_stroke_mechanical_study": "https://dsource.in/dcontent/idc-archive/assets/projects/doc/rishi-soman-p2-report.pdf#page=24",
        },
        "bounds_m": {"min": mins, "max": maxs},
        "dimensions_m": dict(zip(("length", "height", "width"), dimensions)),
        "wheelbase_m": 1.23,
        "parts": {},
        "grips_unreal_cm": {"left": unreal((0.264, 0.275, 1.023 + UPPER_SHELL_LIFT)),
                           "right": unreal((0.264, -0.275, 1.023 + UPPER_SHELL_LIFT))},
        "seat_unreal_cm": unreal((-0.245,0.0,0.847)),
        "driver_hip_unreal_cm": unreal((-0.245, 0.0, 0.938)),
        "driver_right_grip_unreal_cm": unreal((0.267, -0.282, 1.024 + UPPER_SHELL_LIFT)),
        "driver_right_grip_inward_unreal": [0, -1, 0],
        "footboards_unreal_cm": {"left": unreal((0.080,0.130,0.301)), "right": unreal((0.080,-0.130,0.301))},
        "steering_limit_deg_preview": PREVIEW_LOCK,
        "steering_axis_gltf": gltf(STEERING_AXIS),
        "steering_axis_unreal": unreal(STEERING_AXIS, False),
        "optics": {
            "headlamp_offset_cm": [3.1, 0.0, 0.0],
            "reflector_slot": "Chetak_HeadlampReflector",
            "tail_slot": "Chetak_TailStopLens",
            "mirror": {"slot": "Chetak_MirrorLens", "center_fork_unreal_cm": [0, 0, 0],
                       "normal_fork_unreal": unreal(MIRROR_NORMAL, False)},
        },
        "physics": {
            "dry_mass_kg": 99.0, "curb_fuel_fraction": 0.90, "fuel_capacity_l": 6.0,
            "fuel_density_kg_per_l": 0.745, "low_fuel_l": 1.4, "rider_mass_kg": 75.0,
            "dry_center_unreal_cm": [-14.0, 2.5, 49.0], "fuel_center_empty_unreal_cm": [-44.0, 0.0, 68.0],
            "fuel_center_full_unreal_cm": [-44.0, 0.0, 73.0], "rider_center_unreal_cm": [-13.0, 0.0, 108.0],
            "front_brake_share": 0.59, "has_front_abs": False, "has_rear_abs": False,
            "city_km_per_l": 42.0, "idle_l_per_hour": 0.30,
        },
        "powertrain": {
            "rated_power_w": 5500.0, "rated_power_rpm": 5500.0,
            "peak_torque_nm": 10.8, "peak_torque_rpm": 3500.0,
            "gear_ratios": [15.381, 10.462, 7.238, 5.397],
        },
        "instruments": {
            "max_speed_kph": 120.0, "needle_axis_unreal": unreal(METER_AXIS, False),
            "needle_sweep_degrees_unreal": -200.0,
            "odometer_normal_unreal": unreal(METER_AXIS, False), "odometer_up_unreal": unreal(METER_UP, False),
            "odometer_digit_spacing_m": 0.0045, "odometer_glyph_height_m": 0.0050,
            "odometer_digit_count": 5, "odometer_units_per_kilometre": 1,
            "odometer_ink_rgb": [0.82, 0.78, 0.64],
        },
        "notes": [
            "Round headlamp, cast steering wings, sprung split seats and fixed apron indicators follow the photographed 1996-style two-stroke. The upright rear spare is the game vehicle's period accessory.",
            "Reference scan pavement, textures and geometry do not appear in the new mesh. All parts, finishes and hardware were constructed for gameplay.",
            "The antique finish uses authored panel-local pigment, chip, road dirt and contact strokes with embedded albedo, roughness/metallic and normal maps.",
            "The 1.23 m wheelbase, 216 mm tire radius and 18-degree steering axis are gameplay geometry estimates. The later four-stroke parts catalogue corroborates shared assembly construction and wheel hardware.",
            "The four ratios are a 2T repair-donor estimate. Centers of mass, city mileage and idle fuel flow are calibrated estimates.",
            "Removable modules have independent local pivots. Their material slots reference the shared textures in Chetak.glb.",
            "The silencer uses the flanged Classic configuration with a short crankcase tab, a forward-running return pipe and a left rearward outlet. Routing follows period installed photos, with dimensions fitted to the existing game chassis.",
            "The kickstarter is an independent crankcase-mounted module with a lateral shaft and a Blender stroke control.",
            "The tailpipe follows the archival scan's leftward offset, with a smooth shoulder bend and a 24-sided thin open rim.",
            "Steering and rolling offsets are assembly-relative. For front wheel attachment, subtract Fork pivot from FrontWheel pivot first.",
            "Center stand and kick lever are in riding positions. Use simplified vehicle collision in engine. LODs may be produced by the native importer.",
        ],
    }
    sections, assigned = removable_objects()
    fork = Vector(ROUTE["Fork"][0])
    meter = METER_PIVOT
    meter_window = Vector((0.306, 0, 1.076 + 0.24 * (0.306 - 0.30) + 0.0219 + UPPER_SHELL_LIFT))
    record["instruments"].update({"needle_center_fork_unreal_cm": unreal(meter - fork),
                                  "odometer_center_fork_unreal_cm": unreal(meter_window - fork)})
    needle = bpy.data.objects["Speedometer needle"]
    assigned.add(needle)
    record["parts"]["SpeedometerNeedle"] = export(output, "SpeedometerNeedle", [needle], meter)
    for station, objects in STATIONS.items():
        pivot, parent = ROUTE[station]
        part = export(output, station, [obj for obj in objects if obj not in assigned], pivot)
        if station == "RearWheel":
            parent = "Engine"
        part.update({"pivot_gltf_m": gltf(pivot), "pivot_unreal_cm": unreal(pivot), "parent": parent})
        if station.endswith("Wheel"):
            part.update({"radius_m": pivot[2], "roll_axis_gltf": [0, 0, 1]})
        record["parts"][station] = part
    record["service_parts"] = []
    for name, (parent, pivot, _) in SERVICE_ASSEMBLIES.items():
        part = export(output, name, sections[name], pivot)
        part.update({"pivot_gltf_m": gltf(pivot), "pivot_unreal_cm": unreal(pivot), "parent": parent})
        record["parts"][name] = part
        record["service_parts"].append(name)
    whole = [obj for items in STATIONS.values() for obj in items]
    record["whole"] = export(output, "Chetak", whole, (0, 0, 0), textures=True)
    if (mins[1] != 0 or not 1.70 < dimensions[0] < 1.92 or record["whole"]["triangles"] >= 95_000
            or sum(part["triangles"] for part in record["parts"].values()) != record["whole"]["triangles"]):
        raise RuntimeError(f"Unexpected Chetak geometry or preview cost: {record['bounds_m']}, {record['whole']}")
    (output / "vehicle.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def inspect_steering():
    def geometry(name, transform):
        data = bpy.data.objects[name].data
        vertices = [transform @ vertex.co for vertex in data.vertices]
        polygons = [tuple(poly.vertices) for poly in data.polygons]
        return vertices, BVHTree.FromPolygons(vertices, polygons, epsilon=0.0001)

    def sampled_gap(a, b):
        return min(min(b[1].find_nearest(point)[3] for point in a[0]),
                   min(a[1].find_nearest(point)[3] for point in b[0]))

    pivot = Vector(ROUTE["Fork"][0])
    rest = Matrix.Identity(4)
    fixed = [
        "Step-through floor pressing",
        "Raised frame tunnel between foot lanes",
        "Curved steel leg shield",
        "Front horncast and column base",
        "Rider-side inner leg shield and storage case",
        "Fixed upper steering bearing housing",
        "Fixed lower steering bearing housing",
        "Rolled leg shield binding",
    ]
    fixed_prefixes = ("Front indicator carrier", "Front amber indicator lens", "Fitted rubber floor mat")
    fixed.extend(obj.name for obj in STATIONS["Body"] if obj.name.startswith(fixed_prefixes))
    moving = [
        "Front tire",
        "Pressed front mudguard shell",
        "Right cast trailing link",
        "Right single-sided front carrier",
        "Single front coil spring",
        "Steering stem upper collar",
        "Lower concentric steering column",
        "Pressed headlamp and meter nacelle",
        "Pressed handlebar upper cover",
        "Cast instrument carrier joined to steering head",
        "Chrome headlamp retaining ring",
        "Curved clear headlamp lens",
    ]
    fixed_geometry = {name: geometry(name, rest) for name in fixed}
    fender_surface = geometry("Pressed front mudguard shell", rest)
    tyre_surface = geometry("Front tire", rest)
    fender_contact = fender_surface[1].overlap(tyre_surface[1])
    angles = list(range(-PREVIEW_LOCK, PREVIEW_LOCK + 1, 2))
    contacts = []
    shell_gaps = {}
    for lock in angles:
        yaw = Matrix.Rotation(math.radians(lock), 4, Vector(STEERING_AXIS))
        pose = Matrix.Translation(pivot) @ yaw @ Matrix.Translation(-pivot)
        for name in moving:
            posed = geometry(name, pose)
            for body_name, surface in fixed_geometry.items():
                intersections = posed[1].overlap(surface[1])
                if intersections:
                    contacts.append({"steering_deg": lock, "moving": name, "fixed": body_name,
                                     "triangle_intersections": len(intersections)})
                gap_mm = sampled_gap(posed, surface) * 1000.0
                previous = shell_gaps.get(name)
                if previous is None or gap_mm < previous["minimum_sampled_gap_mm"]:
                    shell_gaps[name] = {"fixed": body_name, "steering_deg": lock,
                                        "minimum_sampled_gap_mm": gap_mm}
    for report in shell_gaps.values():
        report["minimum_sampled_gap_mm"] = round(report["minimum_sampled_gap_mm"], 2)
    return {
        "steering_deg": angles,
        "shell_contacts": contacts,
        "minimum_sampled_vertex_to_shell_gaps": shell_gaps,
        "mudguard_to_tire": {
            "intersections": len(fender_contact),
            "minimum_sampled_vertex_gap_mm": round(sampled_gap(fender_surface, tyre_surface) * 1000.0, 2),
        },
        "suspension_sampled": False,
    }


def mount_editable_assembly():
    mounts = {}
    for name, (pivot, parent) in ROUTE.items():
        joint = bpy.data.objects.new(name + " pivot", None)
        bpy.context.collection.objects.link(joint)
        joint.empty_display_type = "PLAIN_AXES"
        joint.empty_display_size = 0.065
        joint["rest_position_gltf_m"] = gltf(pivot)
        mounts[name] = joint
        if parent:
            joint.parent = mounts[parent]
            joint.location = Vector(pivot) - Vector(ROUTE[parent][0])
        if name == "Fork":
            joint["steering_rotation_axis"] = list(STEERING_AXIS)
        elif name.endswith("Wheel"):
            joint["roll_rotation_axis"] = (0, -1, 0)
        bpy.context.view_layer.update()
        for original in STATIONS[name]:
            original.parent = joint
            original.matrix_parent_inverse = joint.matrix_world.inverted()
    sections, _ = removable_objects()
    for name, (parent, pivot, _) in SERVICE_ASSEMBLIES.items():
        joint = bpy.data.objects.new(name + " service pivot", None)
        bpy.context.collection.objects.link(joint)
        joint.empty_display_type = "PLAIN_AXES"
        joint.empty_display_size = 0.045
        joint.parent = mounts[parent]
        parent_pivot = ROUTE[parent][0] if parent in ROUTE else SERVICE_ASSEMBLIES[parent][1]
        joint.location = Vector(pivot) - Vector(parent_pivot)
        joint["service_part_id"] = name
        joint["rest_position_gltf_m"] = gltf(pivot)
        mounts[name] = joint
        bpy.context.view_layer.update()
        for original in sections[name]:
            original.parent = joint
            original.matrix_parent_inverse = joint.matrix_world.inverted()

    rear = mounts["RearWheel"]
    rear.parent = mounts["Engine"]
    rear.location = Vector(ROUTE["RearWheel"][0]) - Vector(SERVICE_ASSEMBLIES["Engine"][1])
    needle = bpy.data.objects["Speedometer needle"]
    dial = bpy.data.objects.new("Speedometer needle pivot", None)
    bpy.context.collection.objects.link(dial)
    dial.parent = mounts["Fork"]
    dial.location = METER_PIVOT - Vector(ROUTE["Fork"][0])
    dial.empty_display_size = 0.025
    bpy.context.view_layer.update()
    needle.parent = dial
    needle.matrix_parent_inverse = dial.matrix_world.inverted()
    set_rig_controls(mounts, dial)


def set_rig_controls(mounts, dial):
    rig = mounts["Body"]
    for name, low, high, label in (
        ("Steering degrees", -PREVIEW_LOCK, PREVIEW_LOCK, "Steering lock about the authored shaft"),
        ("Front wheel degrees", -3600, 3600, "Independent front wheel rotation"),
        ("Rear wheel degrees", -3600, 3600, "Independent driven rear wheel rotation"),
        ("Engine swingarm degrees", -1.5, 1.5, "Small authoring range at the engine pivot"),
        ("Kickstart travel", 0, 1, "0 returns the starter, 1 previews the full pedal stroke"),
        ("Stand deployment", 0, 1, "0 rides folded, 1 deploys the center stand"),
        ("Speedometer km/h", 0, 120, "Mechanical speedometer needle"),
    ):
        rig[name] = 0.0
        rig.id_properties_ui(name).update(min=float(low), max=float(high), description=label)

    def bind(part, property_id, expression, index, channel):
        driver = part.driver_add(channel, index).driver
        driver.type = "SCRIPTED"
        variable = driver.variables.new()
        variable.name = "control"
        variable.type = "SINGLE_PROP"
        variable.targets[0].id = rig
        variable.targets[0].data_path = f'["{property_id}"]'
        driver.expression = expression

    def quaternion_drive(part, axis, property_id, radians_expression):
        part.rotation_mode = "QUATERNION"
        bind(part, property_id, f"cos(({radians_expression}) * 0.5)", 0, "rotation_quaternion")
        for index, direction in enumerate(axis, 1):
            if direction != 0:
                bind(part, property_id, f"{direction:.9f} * sin(({radians_expression}) * 0.5)",
                     index, "rotation_quaternion")

    radians_per_degree = PI / 180.0
    quaternion_drive(mounts["Fork"], STEERING_AXIS, "Steering degrees",
                     f"min({PREVIEW_LOCK}, max(-{PREVIEW_LOCK}, control)) * {radians_per_degree}")
    quaternion_drive(dial, METER_AXIS, "Speedometer km/h", f"min(120, max(0, control)) * {radians_per_degree * 200 / 120}")
    for location in ("Front", "Rear"):
        bind(mounts[f"{location}Wheel"], f"{location} wheel degrees",
             f"control * {radians_per_degree}", 1, "rotation_euler")
    bind(mounts["Engine"], "Engine swingarm degrees",
         f"min(1.5, max(-1.5, control)) * {radians_per_degree}", 1, "rotation_euler")
    bind(mounts["Kickstarter"], "Kickstart travel",
         f"min(1, max(0, control)) * {KICKSTART_TRAVEL}", 1, "rotation_euler")
    bind(mounts["CenterStand"], "Stand deployment",
         f"min(1, max(0, control)) * {-STAND_FOLDED_ANGLE}", 1, "rotation_euler")
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig


def capture(output):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (0.13, 0.16, 0.20)
    settings = scene.display.shading
    settings.light = "STUDIO"
    settings.color_type = "TEXTURE"
    settings.show_shadows = True
    settings.show_cavity = True
    settings.cavity_type = "BOTH"
    settings.background_type = "WORLD"
    scene.view_settings.view_transform = "Standard"
    scene.display.render_aa = "8"
    scene.render.resolution_x = 900
    scene.render.resolution_y = 560
    scene.render.resolution_percentage = 100
    for title, eye in {"front-three-quarter": (2.3,-2.6,1.51), "rear-three-quarter": (-2.5,2.5,1.45),
                       "right-profile": (0,-3.8,0.625), "cockpit": (-0.88,-0.78,2.15),
                       "left-profile": (0,3.8,0.625), "headlamp-detail": (1.64,-0.95,1.29),
                       "meter-detail": (-0.24,-0.18,1.83), "wheel-link-detail": (1.07,-1.16,0.63),
                       "top-and-rear": (-0.64,0.69,2.47), "underside": (-0.29,-0.28,-2.2),
                       "exhaust-and-stand": (-0.91,-1.16,0.09)}.items():
        camera_data = bpy.data.cameras.new(title)
        camera = bpy.data.objects.new(title, camera_data)
        bpy.context.collection.objects.link(camera)
        camera.location = eye
        detail = {
            "headlamp-detail": ((0.35,0.0,0.94),0.91),
            "meter-detail": ((0.32,0.0,1.11),0.85),
            "wheel-link-detail": ((0.63,-0.01,0.26),0.76),
            "top-and-rear": ((-0.25,0.0,0.54),1.66),
            "underside": ((-0.13,0.0,0.21),1.75),
            "exhaust-and-stand": ((-0.42,0.0,0.29),0.98),
        }.get(title, ((0.0, 0.0, 0.62), 2.32))
        camera.rotation_euler = (Vector(detail[0]) - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera_data.type = "ORTHO"
        camera_data.ortho_scale = detail[1]
        scene.camera = camera
        scene.render.filepath = str(output / f"{title}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--qa-json", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = finishes()
    rear_assembly(m)
    body_front(m)
    steering_hardware(m)
    wheel("Front", "FrontWheel", ROUTE["FrontWheel"][0], m)
    wheel("Rear", "RearWheel", ROUTE["RearWheel"][0], m)
    steering = inspect_steering()
    if args.qa_json:
        args.qa_json.parent.mkdir(exist_ok=True, parents=True)
        args.qa_json.write_text(json.dumps(steering, indent=2) + "\n", encoding="utf-8")
    if steering["shell_contacts"] or steering["mudguard_to_tire"]["intersections"]:
        raise RuntimeError("Chetak moving shells intersect fixed bodywork or the front tire in the steering check.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from chetak_classic_paint import apply_paint
    apply_paint((obj for objects in STATIONS.values() for obj in objects), args.output / "textures")
    print(json.dumps(export_assets(args.output), indent=2), flush=True)
    if args.preview:
        args.preview.mkdir(exist_ok=True, parents=True)
        (args.preview / "steering-clearance.json").write_text(json.dumps(steering, indent=2) + "\n",
                                                             encoding="utf-8")
        mount_editable_assembly()
        capture(args.preview)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.preview / "chetak-classic.blend"))


if __name__ == "__main__":
    main()
