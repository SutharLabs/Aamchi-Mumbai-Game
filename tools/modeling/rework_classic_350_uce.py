"""Fit the reviewed Classic 350 workshop assembly to the Indian BS6 UCE Classic Black.

Open the workshop Controls.blend, then pass the original runtime manifest and an
output folder after --. The editable result and exact game exchanges are separate.
"""
import argparse
import hashlib
import json
from math import cos, radians, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bullet_350_geometry import BulletArt
from export_reviewed_two_wheeler import capture, position_gltf, write_outputs
from two_wheeler_load_profiles import build_load_profile


SPECIFICATION = (
    "https://www.royalenfield.com/content/dam/royal-enfield/india/motorcycles/"
    "classic/classic-350/dual-channel/specifications/classic-350-dual-channel.pdf#page=2"
)
OWNERS_MANUAL = "https://www.manualslib.com/manual/2324400/Royal-Enfield-Classic-350-2020.html?page=13"
PERIOD_COLOUR = "https://www.bikewale.com/royalenfield-bikes/classic-350-2019-2021/colours/classic-black/"
PERIOD_DIAL = "https://www.bikewale.com/royalenfield-bikes/classic-350-2019-2021/images/classic-odometer-217626/"
PERIOD_COCKPIT = "https://www.evoindia.com/bikes/royal-enfield-classic-350-bs6-first-ride-review"
LOWEST_FIXED_POINT = .135
OLD_EXHAUST_HEIGHT = .0395
WHEELBASE = 1.390
WHEELS = {
    "FrontWheel": (.3223, .090, .140, .2413 + .004),
    "RearWheel": (.3276, .110, .120, .2286 + .004),
}
BODY = "Body"
FORK = "Fork"
SPEEDOMETER_NEEDLE = "SpeedometerNeedle"
ODOMETER_NUMERALS = "OdometerNumerals"
FUEL_WARNING_MATERIAL = "ClassicFuelWarning"
SPEEDOMETER_START = 212.0
SPEEDOMETER_SWEEP = 244.0
SPEEDOMETER_MAX_KPH = 160.0
ODOMETER_DIGITS = 6
ODOMETER_SPACING = .00455
ODOMETER_GLYPH_HEIGHT = .00445


def freeze_parent(item, parent):
    matrix = item.matrix_world.copy()
    item.parent = parent
    item.matrix_world = matrix


def fork_part(name, world_pivot):
    mount = bpy.data.objects.new(f"{name} mount", None)
    bpy.context.scene.collection.objects.link(mount)
    mount.location = world_pivot
    bpy.context.view_layer.update()
    freeze_parent(mount, bpy.data.objects["Fork mount"])


def unreal_direction(point):
    return [round(point.x, 7), round(-point.y, 7), round(point.z, 7)]


def unreal_centimetres(point):
    return unreal_direction(point * 100)


def edit_world(item, convert):
    local_to_world = item.matrix_world.copy()
    world_to_local = local_to_world.inverted()
    for vertex in item.data.vertices:
        vertex.co = world_to_local @ convert(local_to_world @ vertex.co, vertex.index)
    item.data.update()


def change_mount(mount, center):
    children = [(child, child.matrix_world.copy()) for child in mount.children]
    mount.matrix_world.translation = center
    bpy.context.view_layer.update()
    for child, matrix in children:
        child.matrix_world = matrix
    bpy.context.view_layer.update()


def assembled_mesh(name):
    return bpy.data.objects[f"{name}_Mesh"]


def calibrated_wheel(name, old, center):
    wheel = assembled_mesh(name)
    mount = bpy.data.objects[f"{name} mount"]
    roles = {}
    measures = {}
    for face in wheel.data.polygons:
        material = wheel.material_slots[face.material_index].material.name
        role = material.split(".")[0]
        for index in face.vertices:
            roles[index] = role
    for vertex in wheel.data.vertices:
        local = wheel.matrix_world @ vertex.co - old
        role = roles[vertex.index]
        measures[role] = max(measures.get(role, 0.0), Vector((local.x, local.z)).length)
        if role == "SEAT":
            measures["width"] = max(measures.get("width", 0.0), abs(local.y))
    radius, width, disc, rim = WHEELS[name]

    def convert(world, index, role=None):
        local = world - old
        item_role = role or roles[index]
        radial = Vector((local.x, local.z)).length
        scale = rim / measures["STEEL"]
        if item_role == "Disk":
            scale = disc / measures["Disk"]
        elif radial > measures["STEEL"]:
            fitted = rim + (radius - rim) * (radial - measures["STEEL"]) / (measures["SEAT"] - measures["STEEL"])
            scale = fitted / radial
        if item_role == "SEAT":
            local.y *= width / (2 * measures["width"])
        return center + Vector((local.x * scale, local.y, local.z * scale))

    edit_world(wheel, convert)
    for child in mount.children:
        if child != wheel and child.type == "MESH":
            edit_world(child, lambda point, index: convert(point, index, "STEEL"))
    change_mount(mount, center)
    return measures


def smoothstep(amount):
    s = max(0.0, min(1.0, amount))
    return s * s * (3.0 - 2.0 * s)


def handlebar_fit(point):
    side_limit = .337309 if point.y < 0 else .325420
    lateral = abs(point.y)
    blend = smoothstep((lateral - .145) / .070)
    point.y *= 1.0 + (.395 / side_limit - 1.0) * blend
    lower = max(point.z - .952, 0.0) * (1.0 - (1.090 - .952) / (1.130135 - .952))
    point.z -= lower * blend
    return point


def reshape_workshop(front_old, front, rear_old, rear):
    fork = assembled_mesh(FORK)
    front_shift = front - front_old

    def fit_fork(point, _index):
        lower = 1.0 - smoothstep((point.z - .470) / .416)
        point += front_shift * lower
        if point.x > .305 and .198 < point.z < .715 and abs(point.y) < .082:
            # Follow the front tyre envelope in the skirted fender and retain a visible reveal.
            v = Vector((point.x - front.x, point.z - front.z))
            if v.length > .29:
                shrink = (1.0 - smoothstep((point.z - .665) / .055)) * .011
                point.x -= v.x / v.length * shrink
                point.z -= v.y / v.length * shrink
        if point.z > .952 and abs(point.y) > .145:
            point = handlebar_fit(point)
        return point

    edit_world(fork, fit_fork)
    body = assembled_mesh(BODY)
    rear_shift = rear - rear_old
    rear_travel = WHEELS["RearWheel"][0] - .31226
    old_seats = set()
    for face in body.data.polygons:
        if body.material_slots[face.material_index].material.name == "SEAT.003":
            points = [body.matrix_world @ body.data.vertices[i].co for i in face.vertices]
            if all(-.545 < p.x < -.185 and .665 < p.z < .785 and abs(p.y) < .14 for p in points):
                old_seats.update(face.vertices)

    def fit_body(point, i):
        if i in old_seats:
            point.z += .024 * smoothstep((point.z - .665) / .112)
        if point.z < .30:
            a = max(0.0, min(1.0, (point.z - OLD_EXHAUST_HEIGHT) / (.30 - OLD_EXHAUST_HEIGHT)))
            point.z = max(point.z, LOWEST_FIXED_POINT + a * (.30 - LOWEST_FIXED_POINT))
        if point.x < -.52 and .34 < point.z < .66 and abs(point.y) < .088:
            # Give the taller rear tyre its factory rolling section beneath the existing fender.
            a = smoothstep((-.52 - point.x) / .150) * smoothstep((point.z - .34) / .18)
            v = Vector((point.x - rear_old.x, point.z - rear_old.z))
            if v.length > .32:
                point.x += a * (rear_shift.x + v.x / v.length * rear_travel)
                point.z += a * (rear_shift.z + v.y / v.length * rear_travel)
        return point

    edit_world(body, fit_body)
    for child in bpy.data.objects["Body mount"].children:
        if child != body and child.type == "MESH":
            edit_world(child, fit_body)
    # Remove the legacy rigid pegs. The reviewed UCE brake and shift hardware replaces them.
    obsolete = []
    for face in body.data.polygons:
        points = [body.matrix_world @ body.data.vertices[i].co for i in face.vertices]
        if all(-.014 < p.x < .030 and .205 < p.z < .256 and abs(p.y) > .199 for p in points):
            obsolete.append(face.index)
    if obsolete:
        bm = bmesh.new()
        bm.from_mesh(body.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in obsolete], context="FACES")
        bm.to_mesh(body.data)
        bm.free()


def attach_front_hose_to_fork():
    body = assembled_mesh(BODY)
    vertices = [body.matrix_world @ v.co for v in body.data.vertices]
    parents = list(range(len(vertices)))

    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def link(i, j):
        parents[root(i)] = root(j)

    coincident = {}
    for i, vertex in enumerate(vertices):
        key = tuple(round(value, 5) for value in vertex)
        previous = coincident.setdefault(key, i)
        link(i, previous)
    for edge in body.data.edges:
        link(*edge.vertices)
    hose_roots = {
        root(i) for face in body.data.polygons
        if body.material_slots[face.material_index].material.name == "SEAT.003"
        for i in face.vertices
        if vertices[i].x > .433 and -.10 < vertices[i].y < -.035 and .44 < vertices[i].z < .69
    }
    selected = {i for i in range(len(vertices)) if root(i) in hose_roots}
    if not 15 < len(selected) < 800:
        raise ValueError(f"Unexpected front brake hose geometry, {len(selected)} vertices.")

    def delete_vertices(mesh, delete_indices):
        edit = bmesh.new()
        edit.from_mesh(mesh)
        edit.verts.ensure_lookup_table()
        bmesh.ops.delete(edit, geom=[edit.verts[i] for i in delete_indices], context="VERTS")
        edit.to_mesh(mesh)
        edit.free()

    hose_mesh = body.data.copy()
    delete_vertices(hose_mesh, set(range(len(vertices))) - selected)
    hose = bpy.data.objects.new("Front brake hose on steering assembly", hose_mesh)
    bpy.context.scene.collection.objects.link(hose)
    hose.matrix_world = body.matrix_world
    freeze_parent(hose, bpy.data.objects["Fork mount"])
    delete_vertices(body.data, selected)


def open_rear_tyre_clearance(rear):
    def fit(point, _index):
        if -.817 < point.x < -.143 and .226 < point.z < .475 and -.078 < point.y < -.015:
            # Both longitudinal members need clearance over their complete length.
            point.y -= .046
        if -.575 < point.x < -.385 and .338 < point.z < .608 and abs(point.y) < .091:
            # Clear the guard's wide front face as well as its side walls.
            min_x = rear.x + (.351 ** 2 - (point.z - rear.z) ** 2) ** .5
            point.x = max(point.x, min_x)
        if point.x >= -.385:
            return point
        r = Vector((point.x - rear.x, point.z - rear.z))
        radius = r.length
        if radius < .17 or radius > .375:
            return point
        lateral = abs(point.y)
        if point.z > .479 and lateral < .047 and .25 < radius < .343:
            # The inner fender arch wraps over the tyre crown near the centre plane.
            point.x += r.x / radius * (.343 - radius)
            point.z += r.y / radius * (.343 - radius)
        elif lateral > .019 and lateral < .068:
            # Open the side of the guard and chassis where the wider UCE rear tyre passes.
            influence = smoothstep((radius - .17) / .043) * (1.0 - smoothstep((radius - .350) / .025))
            point.y = point.y + (.068 - lateral) * influence * (1 if point.y > 0 else -1)
        return point

    edit_world(assembled_mesh(BODY), fit)


def parent_workshop_controls():
    root = bpy.data.objects["Body mount"]
    for item in list(bpy.context.scene.objects):
        if item.parent is None and item.name.lower().startswith(("left rider peg", "right rider peg",
                                                                  "left gear change", "right rear brake",
                                                                  "left heel-toe shifter pivot")):
            freeze_parent(item, root)


def finish_shell(art):
    paint = (0.016, 0.017, 0.018, 1.0)
    materials = [bpy.data.materials[name] for name in ("body", "body.001", "texture")]
    materials.append(art.materials["paint"])
    for material in materials:
        shader = material.node_tree.nodes.get("Principled BSDF")
        for name, value in (("Base Color", paint), ("Metallic", .24), ("Roughness", .23),
                            ("Coat Weight", .35), ("Coat Roughness", .21)):
            slot = shader.inputs[name]
            for link in list(slot.links):
                material.node_tree.links.remove(link)
            slot.default_value = value
        if material.name == "texture":
            # The inherited tank image carries a red colorway. Remove its disconnected preview node.
            for node in list(material.node_tree.nodes):
                if node.type == "TEX_IMAGE":
                    material.node_tree.nodes.remove(node)
        material.diffuse_color = paint
        material.metallic = .24
        material.roughness = .23
    for name in ("STEEL", "STEEL.001", "STEEL.002", "STEEL.003"):
        material = bpy.data.materials[name]
        shader = material.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (.66, .68, .71, 1)
        shader.inputs["Roughness"].default_value = .21
        material.diffuse_color = (.66, .68, .71, 1)
        material.roughness = .21
    gold = art.material("classic_badge_brass", (.42, .225, .077), .78, .24)
    red = art.material("classic_enamel_lettering", (.29, .025, .022), .18, .30)
    return gold, red


def tank_badges(art, gold, red):
    body = assembled_mesh(BODY)
    points = [body.matrix_world @ v.co for v in body.data.vertices]
    tank_faces = [tuple(face.vertices) for face in body.data.polygons
                  if body.material_slots[face.material_index].material.name == "texture"]
    surface = BVHTree.FromPolygons(points, tank_faces)

    def support(x, z, sign, offset):
        point, *_ = surface.ray_cast(Vector((x, sign * .40, z)), Vector((0, -sign, 0)))
        if point is None:
            raise ValueError(f"Classic tank badge left its body panel at {x}, {z}.")
        point.y += sign * offset
        return point

    for sign in (-1, 1):
        # Brochure shows a bronze perimeter and red embossed Classic Black tank lettering.
        cx, cz = .156, .827
        outline = [support(cx + .059 * cos(i * tau / 40), cz + .022 * sin(i * tau / 40), sign, .0012)
                   for i in range(40)]
        rings = []
        for ratio in (.23, .50, .78, 1.0):
            rings.extend(support(cx + ratio*.059*cos(i*tau/40), cz + ratio*.022*sin(i*tau/40),
                                 sign, .0015) for i in range(40))
        center = support(cx, cz, sign, .0015)
        faces = [(0, i + 1, (i + 1) % 40 + 1) for i in range(40)]
        faces.extend((a + i, b + i, b + (i + 1) % 40, a + (i + 1) % 40)
                     for a, b in ((1, 41), (41, 81), (81, 121)) for i in range(40))
        if sign == 1:
            faces = [tuple(reversed(face)) for face in faces]
        art.mesh("Classic Black side badge", [center, *rings], faces, gold, BODY)
        art.tube("Scrolled bronze plaque edge", outline, .00105, gold, BODY, cyclic=True, sides=8)
        for word, z in (("ROYAL", .833), ("ENFIELD", .821)):
            right = Vector((-sign, 0, 0))
            up = Vector((0, 0, 1))
            basis = Matrix((right, up, right.cross(up))).transposed()
            origin = support(cx, z, sign, .004)
            art.letters(f"Raised {word} tank lettering", word, origin, .013, red, basis, BODY, depth=.0004)


def casquette(art):
    dial = bpy.data.objects["Casquette | round mechanical speedometer and chrome bezel"]
    face = max(
        (face for face in dial.data.polygons if dial.material_slots[face.material_index].material.name == "classic-dial"),
        key=lambda face: face.area,
    )
    center = dial.matrix_world @ face.center
    normal = (dial.matrix_world.to_3x3() @ face.normal).normalized()
    if normal.z < .6:
        raise ValueError("The reviewed Classic dial face is tilted away from the rider.")
    right = Vector((0, -1, 0))
    right = (right - normal * right.dot(normal)).normalized()
    up = normal.cross(right).normalized()
    basis = Matrix((right, up, normal)).transposed()
    rotation = basis.to_euler()
    cream = art.material("classic_cream_dial", (.76, .710, .56), .04, .36)
    ink = art.material("classic_ink", (.014, .012, .009), .08, .57)
    vermilion = art.material("classic_vermilion_needle", (.52, .025, .013), .32, .33)
    decimal = art.material("classic_odometer_decimal_drum", (.77, .59, .42), .0, .48)
    fuel_lens = art.material("classic_fuel_warning", (.29, .085, .008), .08, .27)
    fuel_lens.name = FUEL_WARNING_MATERIAL
    metal = "chrome"
    old_slot = next(i for i, slot in enumerate(dial.material_slots) if slot.material.name == "classic-dial")
    dial.data.materials[old_slot] = cream

    def surface(u=0.0, v=0.0, thickness=.00048):
        return center + right * u + up * v + normal * thickness

    for mark in range(33):
        angle = radians(SPEEDOMETER_START - SPEEDOMETER_SWEEP * mark / 32.0)
        u, v = cos(angle), sin(angle)
        major = mark % 4 == 0
        art.cylinder("Printed gauge graduation", surface(u * (.034 if major else .0365),
                     v * (.034 if major else .0365)), surface(u * .0387, v * .0387), .00030 if major else .00016,
                     ink, 8, group=FORK)
        if major:
            numeral = str(round(mark * SPEEDOMETER_MAX_KPH / 32))
            art.letters(f"Speedometer {numeral}", numeral, surface(u*.0295, v*.0295), .0042,
                        ink, basis, FORK, depth=.00008)
    odometer_row = .009
    art.box("Mechanical odometer black surround", surface(0, odometer_row, .00052),
            (.0294, .0067, .00062), ink, .00022, FORK, rotation)
    odometer_center = surface(0, odometer_row, .00117)
    fork_part(ODOMETER_NUMERALS, odometer_center)
    for index in range(ODOMETER_DIGITS):
        across = (index - (ODOMETER_DIGITS - 1) / 2) * ODOMETER_SPACING
        finish = decimal if index == ODOMETER_DIGITS - 1 else "white"
        art.box(f"Mechanical odometer drum {index + 1}", surface(across, odometer_row, .00090),
                (.00426, .0051, .00040), finish, .00014, FORK, rotation)
        art.letters(f"Odometer parked digit {index + 1}", "0", odometer_center + right * across,
                    ODOMETER_GLYPH_HEIGHT, ink, basis, ODOMETER_NUMERALS, depth=.00006)
    art.letters("Speedometer unit", "km/h", surface(0, .017), .0034, ink, basis, FORK, depth=.00007)
    art.letters("Classic meter inscription", "ROYAL ENFIELD", surface(0, -.011), .0035,
                ink, basis, FORK, depth=.00008)
    direction = radians(SPEEDOMETER_START)
    needle_forward = right * cos(direction) + up * sin(direction)
    needle_lateral = normal.cross(needle_forward)
    needle_center = surface(thickness=.00148)
    fork_part(SPEEDOMETER_NEEDLE, needle_center)
    outline = ((-.0070, -.0014), (.0038, -.0011), (.0315, -.00023),
               (.0315, .00023), (.0038, .0011), (-.0070, .0014))
    vertices = [needle_center + needle_forward * u + needle_lateral * v + normal * depth
                for depth in (-.00020, .00020) for u, v in outline]
    count = len(outline)
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces.extend((i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count))
    art.mesh("Moving vermilion mechanical needle", vertices, faces, vermilion, SPEEDOMETER_NEEDLE, smooth=False)
    art.cylinder("Speedometer needle rivet", surface(thickness=.00084), surface(thickness=.00205),
                 .00285, ink, 24, bevel=.00032, group=FORK)

    for name in ("Casquette | separate ignition lock surround", "Ignition lock barrel", "Ignition keyway"):
        item = bpy.data.objects[name]
        item.location.y += .054
    warning = Vector((.384, -.060, .994))
    art.cylinder("Separate BS6 warning lamp pod chrome rim", warning - normal*.006, warning, .022,
                 metal, 48, group=FORK)
    art.cylinder("Separate BS6 warning lamp pod rubber seat", warning - normal*.001, warning + normal*.001, .019,
                 "black", 48, group=FORK)
    for side, label in ((-.012, "FUEL"), (0, "MIL"), (.012, "ABS")):
        lamp = warning + right * side + up * .004 + normal * .001
        finish = fuel_lens if label == "FUEL" else "amber"
        art.cylinder(f"{label} indicator lens", lamp, lamp + normal*.00085, .00225, finish, 20, group=FORK)
        art.letters(f"{label} warning text", label, lamp - up*.007, .003, "white", basis, FORK, depth=.00012)
    for sign in (-1, 1):
        y = sign * .087
        art.sphere("Painted casquette pilot-lamp wing", (.476, y, .921), (.030, .016, .019), "paint", FORK,
                   segments=28, rings=14)
        art.cylinder("Casquette pilot lamp bright surround", (.492, y, .921), (.516, y, .921), .014,
                     metal, 36, bevel=.002, group=FORK)
        art.sphere("Casquette clear pilot lens", (.516, y, .921), (.0038, .0119, .0119), "clear", FORK,
                   segments=24, rings=12)
    fork_pivot = bpy.data.objects["Fork mount"].matrix_world.translation
    return {
        "needle_center_fork_unreal_cm": unreal_centimetres(needle_center - fork_pivot),
        "needle_axis_gltf": position_gltf(normal),
        "needle_axis_unreal": unreal_direction(normal),
        "needle_sweep_degrees_gltf": -SPEEDOMETER_SWEEP,
        "needle_sweep_degrees_unreal": SPEEDOMETER_SWEEP,
        "max_speed_kph": SPEEDOMETER_MAX_KPH,
        "odometer_center_fork_gltf_m": position_gltf(odometer_center - fork_pivot),
        "odometer_center_fork_unreal_cm": unreal_centimetres(odometer_center - fork_pivot),
        "odometer_normal_gltf": position_gltf(normal),
        "odometer_up_gltf": position_gltf(up),
        "odometer_up_unreal": unreal_direction(up),
        "odometer_digit_spacing_m": ODOMETER_SPACING,
        "odometer_glyph_height_m": ODOMETER_GLYPH_HEIGHT,
        "odometer_digit_count": ODOMETER_DIGITS,
        "odometer_units_per_kilometre": 10,
        "fuel_lamp_material": FUEL_WARNING_MATERIAL,
    }


def set_vehicle_length():
    front = assembled_mesh("FrontWheel")
    front_tip = max((front.matrix_world @ v.co).x for v in front.data.vertices)
    body_meshes = [obj for obj in bpy.data.objects["Body mount"].children_recursive if obj.type == "MESH"]
    rear_tip = min((mesh.matrix_world @ v.co).x for mesh in body_meshes for v in mesh.data.vertices)
    target = front_tip - 2.160
    change = target - rear_tip

    def adjust(point, _index):
        point.x += change * smoothstep((-.900 - point.x) / (-.900 - rear_tip))
        return point

    for obj in body_meshes:
        edit_world(obj, adjust)


def setup_material_preview():
    # Keep all source decals and bump maps embedded in the portable exchange.
    bpy.ops.file.pack_all()


def update_record(record, front, rear, head, instruments):
    for name in (SPEEDOMETER_NEEDLE, ODOMETER_NUMERALS):
        record["parts"][name] = {"parent": FORK}
    for name in record["parts"]:
        position = bpy.data.objects[f"{name} mount"].matrix_world.translation
        record["parts"][name].update(pivot_gltf_m=position_gltf(position),
                                     pivot_unreal_cm=unreal_centimetres(position))
    for name, (radius, _width, _rotor, _rim) in WHEELS.items():
        record["parts"][name]["radius_m"] = radius
    axis = (head - front).normalized()
    record["steering_axis_gltf"] = position_gltf(axis)
    record["steering_axis_unreal"] = [round(axis.x, 6), round(-axis.y, 6), round(axis.z, 6)]
    record["wheelbase_m"] = round(front.x - rear.x, 6)
    outer = handlebar_fit(Vector((.142, -.326, 1.083)))
    inner = handlebar_fit(Vector((.215, -.231, 1.068)))
    grip = (outer + inner) * .5
    inward = (inner - outer).normalized()
    record["driver_right_grip_unreal_cm"] = [round(grip.x*100, 5), round(-grip.y*100, 5), round(grip.z*100, 5)]
    record["driver_right_grip_inward_unreal"] = [round(inward.x, 7), round(-inward.y, 7), round(inward.z, 7)]
    record["driver_hip_unreal_cm"] = [-35.5, 0, 81.7]
    record["instruments"] = instruments
    record["physics"] = build_load_profile(record["id"])
    record["reference_configuration"] = {
        "variant": "India 2020 BS6 UCE Classic Black, dual-channel ABS, spoke wheels",
        "factory_dimensions_m": [2.16, .790, 1.09],
        "factory_mass_kg_90_percent_fuel_and_oil": 195,
        "fuel_tank_l": 13.5,
        "tires": ["90/90-19", "110/90-18"],
        "brake_discs_mm": [280, 240],
        "wheel_dimensions": "Nominal dimensions computed from the published tire size and nominal rim diameter.",
        "sources": [SPECIFICATION, OWNERS_MANUAL, PERIOD_COLOUR, PERIOD_DIAL, PERIOD_COCKPIT],
    }
    record["revision_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    record["notes"] = [
        "Existing CC BY workshop assembly retained with credit and revised against Indian-market BS6 UCE factory specifications.",
        "Corrected nominal spoke-wheel and brake-rotor dimensions, wheelbase, separate pivot transforms, handlebar width and sprung seat height.",
        "Re-fitted exhaust clearance, fork-mounted front brake hose, rear tyre guard, black finish, bronze badges, mechanical speedometer artwork and separate warning/ignition hardware.",
        "Fork-relative speed needle and parked mechanical odometer digits have independent pivots. The isolated amber lens represents the BS6 low-fuel telltale.",
        "The valve stems belong to the individual rolling wheels. The foot pedals use their authored rest pose in the runtime mesh.",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    record = json.loads(args.manifest.read_text(encoding="utf-8"))
    assert record["id"] == "royal-enfield-classic-350"
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.frame_set(1)
    front_old = bpy.data.objects["FrontWheel mount"].matrix_world.translation.copy()
    rear_old = bpy.data.objects["RearWheel mount"].matrix_world.translation.copy()
    head = bpy.data.objects["Fork mount"].matrix_world.translation.copy()
    midpoint = (front_old.x + rear_old.x) * .5
    front = Vector((midpoint + WHEELBASE / 2, 0, WHEELS["FrontWheel"][0]))
    rear = Vector((midpoint - WHEELBASE / 2, 0, WHEELS["RearWheel"][0]))
    for name, old, center in (("FrontWheel", front_old, front), ("RearWheel", rear_old, rear)):
        calibrated_wheel(name, old, center)
    reshape_workshop(front_old, front, rear_old, rear)
    attach_front_hose_to_fork()
    open_rear_tyre_clearance(rear)
    parent_workshop_controls()
    art = BulletArt()
    gold, red = finish_shell(art)
    tank_badges(art, gold, red)
    instruments = casquette(art)
    bpy.context.view_layer.update()
    for name, objects in art.groups.items():
        for item in objects.objects:
            freeze_parent(item, bpy.data.objects[f"{name} mount"])
    bpy.context.view_layer.update()
    set_vehicle_length()
    update_record(record, front, rear, head, instruments)
    setup_material_preview()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Vehicle.blend"), compress=True)
    write_outputs(output, record)
    if args.capture:
        capture(output)


if __name__ == "__main__":
    main()

