"""Rework the pinned in-game RX100 exchange using the Indian RX100 handbook.

Run with Blender 5.3 in background mode. Pass the previous reviewed RX100
exchange directory before a new output directory after --.
"""

import argparse
import hashlib
import json
from math import atan2, cos, degrees, hypot, radians, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage_licensed_vehicle import export_glb, extract_mesh, geometry_bounds, gltf, unreal_cm
from two_wheeler_load_profiles import build_load_profile


HANDBOOK = "https://www.manualslib.com/manual/4061043/Yamaha-Rx100.html?page=65"
WORKSHOP = "https://www.team-bhp.com/forum/attachments/motorbikes/2458003d1685627399-yamaha-rx100-full-owners-manual-pdf-rx_100_workshop_manual_compressed.pdf#page=85"
PARTS_CATALOGUE = "https://safexbikes.com/parts_catalog/yamaha%20rx100.pdf"
DASH_REFERENCE = ("https://www.team-bhp.com/forum/attachments/motorbikes/"
                  "2457908d1685600295-yamaha-rx100-full-owners-manual-pdf-yamaha-rx100-owners-manual.pdf#page=20")
BODY_SOURCE = "89a571728dc6fe120ea2ea973fa2d082a3f919a8269218e7bf551fa4b83cdf95"
WHEELBASE = 1.240
CASTER = 27.5
SOURCE_STEM_UPPER = Vector((.338, 0, .967))
SOURCE_STEM_LOWER = Vector((.4295, 0, .7388))
SOURCE_STAND_HINGE = Vector((-.139, 0, .305))
FRONT_FENDER = 7383
CRASH_GUARD = 29039
CENTER_STAND = {29567, 29591, 29619, 29643, 29671, 29695}
# The source GLB hash freezes the polygon ordering. Each number names the
# first polygon in an inspected, complete mesh island, using coincident
# positions solely for classification. The original UV seams stay intact.
STEERING_ISLANDS = {
    0, 12, 32, 54, 74, 94, 106, 126,
    193, 217, 241, 255, 267, 283, 307, 331, 345, 357,
    375, 383, 399, 419, 455, 479, 503, 513, 525, 537, 549,
    561, 571, 583, 595, 607,
    1339, 1363, 1367, 1371, 1379, 1387, 1391, 1397, 1401, 1405,
    1409, 1421, 1445, 1457, 1463, 1475, 1487, 1493, 1505,
    1586, 1598, 1634, 1640, 1652, 1664, 1676, 1688,
    1700, 1712, 1748, 1754, 1766, 1778, 1790, 1802, 1814, 1818,
    2181, 2205, 2241, 2253, 2259, 2307, 2319, 2325, 2533, 2573,
    2901, 4391, FRONT_FENDER, 8347, 9333, 9405, 9785, 10769,
    25283, 25447, 26929, 27579, 28011,
}
SPEEDOMETER_NEEDLE = "SpeedometerNeedle"
ODOMETER_NUMERALS = "OdometerNumerals"
SPEED_MAX_KPH = 140
SPEED_SWEEP = 246
ODOMETER_SPACING = .0044
ODOMETER_HEIGHT = .0042
ODOMETER_INK = (.86, .88, .79)
WHEELS = {"FrontWheel": (.2921, .0635, .2214), "RearWheel": (.29845, .06985, .2041)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def imported_mesh(path):
    previous = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    new = set(bpy.context.scene.objects) - previous
    meshes = [obj for obj in new if obj.type == "MESH"]
    if len(meshes) != 1:
        raise ValueError(f"Expected one mesh in {path.name}.")
    obj = meshes[0]
    obj.data.transform(obj.matrix_world)
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    for other in new - {obj}:
        bpy.data.objects.remove(other, do_unlink=True)
    return obj


def label_islands(mesh):
    parents = list(range(len(mesh.vertices)))
    position_groups = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for vertex in mesh.vertices:
        key = tuple(round(float(value), 5) for value in vertex.co)
        parents[vertex.index] = position_groups.setdefault(key, vertex.index)
    for edge in mesh.edges:
        a, b = edge.vertices
        parents[root(a)] = root(b)
    first_polygon = {}
    for polygon in mesh.polygons:
        first_polygon.setdefault(root(polygon.vertices[0]), polygon.index)
    return [first_polygon.get(root(index), -1) for index in range(len(parents))]


def smoothstep(low, high, value):
    t = max(0.0, min(1.0, (value - low) / (high - low)))
    return t * t * (3.0 - 2.0 * t)


def reset_part(obj, data, name, pivot):
    part = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(part)
    part.data.transform(Matrix.Translation(-pivot))
    part.data.update()
    bpy.data.objects.remove(obj, do_unlink=True)
    return part


def solid_finish(name, rgb, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    surface = mat.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = mat.diffuse_color
    surface.inputs["Roughness"].default_value = roughness
    surface.inputs["Metallic"].default_value = metallic
    return mat


def mesh_part(name, points, faces, finish):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(finish)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def join_into(active, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [active, *objects]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()


def dial_text(text, center, basis, size, mat):
    curve = bpy.data.curves.new(text, "FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.resolution_u = 12
    curve.materials.append(mat)
    obj = bpy.data.objects.new(text, curve)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = Matrix.Translation(center) @ basis.to_4x4()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    return obj


def repaint_cluster_trim(fork, fork_pivot, steered, hinge_turn, ink):
    shell = solid_finish("RX100 matte console trim", (.015, .018, .019), .64)
    amber = solid_finish("RX100 turn indicator glass", (.48, .22, .027), .27)
    green = solid_finish("RX100 neutral indicator glass", (.037, .31, .16), .25)
    blue = solid_finish("RX100 headlamp indicator glass", (.041, .12, .38), .26)
    alloy = solid_finish("RX100 ignition lock alloy", (.27, .29, .29), .40, .62)
    fork.data.materials.append(shell)
    slot = len(fork.data.materials) - 1

    def frame(point, normal):
        center = steered(Vector(point)) - fork_pivot
        facing = (hinge_turn @ Vector(normal)).normalized()
        right = hinge_turn @ Vector((0, -1, 0))
        right = (right - facing * right.dot(facing)).normalized()
        up = facing.cross(right)
        return center, facing, right, up

    def paint_shell(center, normal, right, up, half_width, half_height):
        for face in fork.data.polygons:
            delta = face.center - center
            if (abs(delta.dot(right)) < half_width and abs(delta.dot(up)) < half_height
                    and abs(delta.dot(normal)) < .0011 and face.normal.dot(normal) > .9993):
                face.material_index = slot

    fascia, normal, right, up = frame((.483260, -.001254, 1.075331), (-.844484, .000911, .535581))
    paint_shell(fascia, normal, right, up, .040, .009)
    # Cover the original baked wordmark across the entire sloped panel so
    # triangles in its rounded mesh cannot leave pieces of the old ink showing.
    badge = [fascia + x * right + y * up + normal * .0016 for x, y in
             ((-.032, -.012), (.032, -.012), (.037, -.007), (.037, .007),
              (.032, .012), (-.032, .012), (-.037, .007), (-.037, -.007))]
    printed = [
        mesh_part("RX100 Yamaha console badge", badge, [tuple(range(8))], shell),
        dial_text("YAMAHA", fascia + normal * .0018, Matrix((right, up, normal)).transposed(), .010, ink),
    ]
    for side in (1, -1):
        center, normal, right, up = frame((.43622, .10050 if side == 1 else -.10313, 1.06390),
                                          (-.462001, .00050, .886879))
        paint_shell(center, normal, right, up, .0258, .046)

        def at(x, y, height=.00125):
            return center + x * right + y * up + height * normal

        lettering_basis = Matrix((right, up, normal)).transposed()
        printed.append(dial_text("TURN", at(0, .042), lettering_basis, .0042, ink))
        arrow = [(-.012, 0), (-.004, -.006), (-.004, -.003),
                 (.012, -.003), (.012, .003), (-.004, .003), (-.004, .006)]
        arrow = [(x * side, y) for x, y in arrow]
        if side == -1:
            arrow.reverse()
        printed.append(mesh_part("RX100 turn arrow", [at(x, y + .031) for x, y in arrow],
                                 [tuple(range(len(arrow)))], amber))
        if side == 1:
            for y, label, lens in ((.013, "NEUTRAL", green), (-.013, "HIGH BEAM", blue)):
                printed.append(dial_text(label, at(0, y), lettering_basis, .0038, ink))
                verts = [at(x, y + v - .008) for x, v in ((-.013, -.0027), (.013, -.0027), (.013, .0027), (-.013, .0027))]
                printed.append(mesh_part(label, verts, [(0, 1, 2, 3)], lens))
        else:
            y = -.010
            hole = [at(.0079 * cos(a), y + .0079 * sin(a), .0018) for a in (tau * i / 48 for i in range(48))]
            printed.append(mesh_part("RX100 ignition tumbler face", hole, [tuple(range(48))], alloy))
            cut = [at(x, y + v, .0021) for x, v in ((-.0012, -.0045), (.0012, -.0045), (.0012, .0045), (-.0012, .0045))]
            printed.append(mesh_part("RX100 ignition key slot", cut, [(0, 1, 2, 3)], shell))
            printed.append(dial_text("IGNITION", at(0, -.024), lettering_basis, .0040, ink))
    return printed


def build_dashboard(fork, fork_pivot, steered, hinge_turn):
    # Sampled from central display island 399 in the pinned mesh. The console
    # shell, flasher/telltale panels and side inscriptions keep their original UVs.
    source_center = Vector((.430752, -.001254, 1.044370))
    normal = (hinge_turn @ Vector((-.374607, .000404, .927184))).normalized()
    right = hinge_turn @ Vector((0, -1, 0))
    right = right - normal * right.dot(normal)
    right.normalize()
    up = normal.cross(right)
    basis = Matrix((right, up, normal)).transposed()
    center = steered(source_center) - fork_pivot
    text_face = solid_finish("RX100 aged ivory dial printing", ODOMETER_INK, .65)
    dial = solid_finish("RX100 black speedometer dial", (.011, .014, .015), .49)
    window = solid_finish("RX100 dark odometer drums", (.029, .033, .026), .52)
    rim = solid_finish("RX100 satin odometer aperture", (.095, .10, .09), .52, .28)
    paint = solid_finish("RX100 orange pointer", (.98, .15, .011), .4)
    red = solid_finish("RX100 red dial markings", (.69, .038, .029), .57)
    green = solid_finish("RX100 green dial markings", (.12, .38, .15), .59)

    patched = 0
    fork.data.materials.append(dial)
    for face in fork.data.polygons:
        delta = face.center - center
        if (face.normal.dot(normal) > .99995 and abs(delta.dot(normal)) < .00010
                and abs(delta.dot(right)) < .048 and abs(delta.dot(up)) < .043):
            face.material_index = len(fork.data.materials) - 1
            patched += 1
    if patched < 10 or patched > 45:
        raise ValueError(f"RX100 display face selection differs from the measured cluster: {patched}")

    def surface(horizontal, vertical, lift=.00028):
        return center + right * horizontal + up * vertical + normal * lift

    def angle_direction(angle):
        return right * sin(angle) + up * cos(angle)

    def rect(name, x, y, width, height, z, finish):
        points = [surface(x + u * width * .5, y + v * height * .5, z)
                  for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return mesh_part(name, points, [(0, 1, 2, 3)], finish)

    fixed = []
    for mark in range(29):
        angle = radians(SPEED_SWEEP * (mark / 28.0 - .5))
        direction = angle_direction(angle)
        lateral = normal.cross(direction)
        major = mark % 4 == 0
        half_width = .00042 if major else .00028
        start_radius = .033 if major else .0350
        finish_radius = .0374
        mark_center = center + normal * .00030
        points = [mark_center + direction * r + lateral * d
                  for r, d in ((start_radius, -half_width), (finish_radius, -half_width),
                               (finish_radius, half_width), (start_radius, half_width))]
        fixed.append(mesh_part("RX100 graduations", points, [(0, 1, 2, 3)], text_face))
        if major:
            tick_center = mark_center + direction * .0271
            fixed.append(dial_text(str(mark * 5), tick_center, basis, .0052, text_face))
        if mark == 28:
            continue
        arc = green if 4 <= mark < 14 else red if 23 <= mark else None
        if arc is not None:
            following = angle_direction(angle + radians(SPEED_SWEEP / 28))
            lift = center + normal * .00029
            points = [lift + angle_direction(angle) * .0324, lift + following * .0324,
                      lift + following * .0316, lift + angle_direction(angle) * .0316]
            fixed.append(mesh_part("RX100 dial speed band", points, [(3, 2, 1, 0)], arc))

    fixed.append(dial_text("km/h", surface(0, -.015), basis, .0046, text_face))
    fixed.append(rect("RX100 odometer metallic surround", 0, .0128, .0315, .0085, .00032, rim))
    fixed.append(rect("RX100 odometer recessed drums", 0, .0128, .0293, .0067, .00044, window))
    fixed.extend(repaint_cluster_trim(fork, fork_pivot, steered, hinge_turn, text_face))
    join_into(fork, fixed)

    needle_center = surface(0, 0, .00115)
    tip = angle_direction(radians(-SPEED_SWEEP * .5))
    cross = normal.cross(tip)
    outline = ((-.0075, -.00125), (.0040, -.00135), (.0325, -.00040),
               (.0341, 0), (.0325, .00040), (.0040, .00135), (-.0075, .00125))
    points = [tip * length + cross * width + normal * lift
              for lift in (0, .00035) for length, width in outline]
    size = len(outline)
    faces = [tuple(range(size - 1, -1, -1)), tuple(range(size, size * 2))]
    faces.extend((index, (index + 1) % size, (index + 1) % size + size, index + size) for index in range(size))
    needle = mesh_part(SPEEDOMETER_NEEDLE, points, faces, paint)

    # A small stationary cap covers the bearing; the tapered pointer spins under it.
    cap_center = needle_center + normal * .00053
    cap = [cap_center + .00265 * (right * cos(angle) + up * sin(angle))
           for angle in (tau * i / 32 for i in range(32))]
    join_into(fork, [mesh_part("RX100 spindle cap", cap, [tuple(range(32))], rim)])

    row = surface(0, .0128, .00063)
    zeros = [dial_text("0", right * ODOMETER_SPACING * (index - 2.5), basis, .0058, text_face)
             for index in range(6)]
    odometer = zeros[0]
    join_into(odometer, zeros[1:])
    odometer.data.transform(odometer.matrix_world)
    odometer.matrix_world = Matrix.Identity(4)
    odometer.name = ODOMETER_NUMERALS

    return ({SPEEDOMETER_NEEDLE: (needle, needle_center), ODOMETER_NUMERALS: (odometer, row)}, {
        "source": DASH_REFERENCE,
        "needle_center_fork_gltf_m": gltf(needle_center),
        "needle_center_fork_unreal_cm": unreal_cm(needle_center),
        "needle_axis_gltf": gltf(normal),
        "needle_axis_unreal": [round(value, 6) for value in (normal.x, -normal.y, normal.z)],
        "needle_sweep_degrees_gltf": -SPEED_SWEEP,
        "needle_sweep_degrees_unreal": SPEED_SWEEP,
        "max_speed_kph": SPEED_MAX_KPH,
        "odometer_center_fork_gltf_m": gltf(row),
        "odometer_center_fork_unreal_cm": unreal_cm(row),
        "odometer_normal_gltf": gltf(normal),
        "odometer_up_gltf": gltf(up),
        "odometer_up_unreal": [round(value, 6) for value in (up.x, -up.y, up.z)],
        "odometer_digit_spacing_m": ODOMETER_SPACING,
        "odometer_glyph_height_m": ODOMETER_HEIGHT,
        "odometer_digit_count": 6,
        "odometer_units_per_kilometre": 10,
        "odometer_ink_rgb": ODOMETER_INK,
    })


def build(source, output):
    manifest = json.loads((source / "vehicle.json").read_text(encoding="utf-8"))
    if manifest["id"] != "yamaha-rx100" or manifest["parts"]["Body"]["sha256"] != BODY_SOURCE:
        raise ValueError("Use the reviewed pre-rework Yamaha RX100 exchange.")
    for part in manifest["parts"].values():
        if digest(source / part["file"]) != part["sha256"]:
            raise ValueError(f"Source file changed: {part['file']}.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    body = imported_mesh(source / "Body.glb")
    labels = label_islands(body.data)
    known = set(labels)
    if len(known) < 300 or (STEERING_ISLANDS | CENTER_STAND | {CRASH_GUARD}) - known:
        raise ValueError("The verified separation islands were not recovered.")

    old = {name: Vector((part["pivot_gltf_m"][0], -part["pivot_gltf_m"][2], part["pivot_gltf_m"][1]))
           for name, part in manifest["parts"].items() if name in WHEELS}
    pivot = {"Body": Vector((0, 0, 0))}
    for name, (radius, _, _) in WHEELS.items():
        pivot[name] = Vector(((.5 if name.startswith("Front") else -.5) * WHEELBASE, 0, radius))
    front = "FrontWheel"
    rear = "RearWheel"
    old_axis = (SOURCE_STEM_UPPER - SOURCE_STEM_LOWER).normalized()
    source_caster = atan2(-old_axis.x, old_axis.z)
    hinge_turn = Matrix.Rotation(source_caster - radians(CASTER), 3, "Y")
    stand_turn = Matrix.Rotation(radians(100), 3, "Y")
    steering_axis = (hinge_turn @ old_axis).normalized()

    def steered(point):
        return pivot[front] + hinge_turn @ (point - old[front])

    pivot["Fork"] = steered(SOURCE_STEM_UPPER)
    longitudinal_scale = WHEELBASE / manifest["wheelbase_m"]
    for vertex, island in zip(body.data.vertices, labels):
        point = vertex.co.copy()
        if island == FRONT_FENDER:
            # Pull the chrome guard toward the corrected smaller tire while
            # retaining the formed lip and lateral mounting points.
            relative = point - old[front]
            radius = hypot(relative.x, relative.z)
            target_radius = WHEELS[front][0] + .64 * (radius - manifest["parts"][front]["radius_m"])
            factor = target_radius / radius
            point.x = old[front].x + factor * relative.x
            point.z = old[front].z + factor * relative.z
        if island in STEERING_ISLANDS:
            vertex.co = steered(point)
        else:
            if island in CENTER_STAND:
                point = SOURCE_STAND_HINGE + stand_turn @ (point - SOURCE_STAND_HINGE)
            fallback = Vector((point.x * longitudinal_scale, point.y, point.z))
            front_approach = smoothstep(-.62, .62, fallback.x)
            old_radius = manifest["parts"][front]["radius_m"]
            rear_delta = pivot[rear].z - old[rear].z
            fallback.z += rear_delta + (pivot[front].z - old_radius - rear_delta) * front_approach
            # Deform only the tank nose and adjacent fixed frame geometry.
            # The headset itself follows the corrected bearing center.
            nose = smoothstep(.11, .305, point.x) * smoothstep(.59, .76, point.z)
            vertex.co = fallback.lerp(steered(point), nose)

    fork_data = extract_mesh(body, labels, STEERING_ISLANDS)
    body_data = extract_mesh(body, labels, STEERING_ISLANDS | {CRASH_GUARD}, keep=False)
    fork = bpy.data.objects.new("Fork", fork_data)
    bpy.context.collection.objects.link(fork)
    fork.data.transform(Matrix.Translation(-pivot["Fork"]))
    groups = {"Body": reset_part(body, body_data, "Body", pivot["Body"]), "Fork": fork}
    dashboard_parts, manifest["instruments"] = build_dashboard(fork, pivot["Fork"], steered, hinge_turn)
    for name, (obj, local_center) in dashboard_parts.items():
        groups[name] = obj
        pivot[name] = pivot["Fork"] + local_center
    manifest["physics"] = build_load_profile("yamaha-rx100")
    shared_materials = {mat.name: mat for mat in body_data.materials}
    for name, (radius, nominal_width, old_rim) in WHEELS.items():
        wheel = imported_mesh(source / f"{name}.glb")
        source_radius = manifest["parts"][name]["radius_m"]
        tire_materials = {idx for idx, mat in enumerate(wheel.data.materials) if mat.name.startswith("Tyer1")}
        tire_vertices = {v for face in wheel.data.polygons if face.material_index in tire_materials for v in face.vertices}
        if not tire_vertices:
            raise ValueError(f"Expected the original rubber material on {name}.")
        tire_radii = [hypot(wheel.data.vertices[v].co.x, wheel.data.vertices[v].co.z) for v in tire_vertices]
        inner_tire = min(tire_radii)
        old_width = max(wheel.data.vertices[v].co.y for v in tire_vertices) - min(
            wheel.data.vertices[v].co.y for v in tire_vertices)
        # An 18-inch bead-seat diameter gives a 228.6 mm seating radius.
        # The external rolled rim lip sits a few millimetres above it.
        rim_lip = .235
        for vertex in wheel.data.vertices:
            point = vertex.co
            radial = hypot(point.x, point.z)
            if vertex.index in tire_vertices:
                tire_fraction = max(0.0, min(1.0, (radial - inner_tire) / (source_radius - inner_tire)))
                target = .2286 + tire_fraction * (radius - .2286)
                point.y *= nominal_width / old_width
            else:
                rim_fraction = smoothstep(.075, old_rim, radial)
                target = radial + rim_fraction * (rim_lip - old_rim)
                point.y *= 1 + rim_fraction * (nominal_width / old_width - 1)
            if radial > 1e-6:
                point.x *= target / radial
                point.z *= target / radial
        # The pinned wheel exchanges carry the same lambert and tire images.
        # Reuse those materials across the complete GLB instead of embedding
        # copies after importing each separately authored exchange.
        for index, material in enumerate(wheel.data.materials):
            source_name = material.name.split(".", 1)[0]
            wheel.data.materials[index] = shared_materials.setdefault(source_name, material)
        wheel.name = name
        groups[name] = wheel

    low, high = geometry_bounds([(obj.data, Matrix.Translation(pivot[name])) for name, obj in groups.items()])
    if abs(low.z) > .001 or abs((pivot[front] - pivot[rear]).xy.length - WHEELBASE) > 1e-6:
        raise ValueError(f"Unexpected ground contact or axle spacing: {low.z:.6f}.")
    parents = {
        "Body": None, "Fork": "Body", front: "Fork", rear: "Body",
        SPEEDOMETER_NEEDLE: "Fork", ODOMETER_NUMERALS: "Fork",
    }
    parts = {}
    for name, obj in groups.items():
        obj.data.update()
        obj.data.calc_loop_triangles()
        info = export_glb(output / f"{name}.glb", [obj])
        info.update(triangles=len(obj.data.loop_triangles), parent=parents[name],
                    pivot_gltf_m=gltf(pivot[name]), pivot_unreal_cm=unreal_cm(pivot[name]))
        if name in WHEELS:
            info.update(radius_m=WHEELS[name][0], roll_axis_gltf=[0, 0, 1])
        parts[name] = info
    for name, obj in groups.items():
        parent = parents[name]
        obj.parent = groups[parent] if parent else None
        obj.location = pivot[name] - pivot[parent] if parent else pivot[name]
    bpy.context.view_layer.update()
    manifest["assembly"] = export_glb(output / "Vehicle.glb", list(groups.values()))
    manifest["parts"] = parts
    manifest["bounds_m"] = {"min": [round(low.x, 6), round(low.z, 6), round(-high.y, 6)],
                            "max": [round(high.x, 6), round(high.z, 6), round(-low.y, 6)]}
    manifest["dimensions_m"] = {label: round(high[i] - low[i], 6)
                                for i, label in enumerate(("length", "width", "height"))}
    manifest["wheelbase_m"] = WHEELBASE
    manifest["steering_axis_gltf"] = gltf(steering_axis)
    manifest["steering_axis_unreal"] = [round(steering_axis.x, 6), round(-steering_axis.y, 6), round(steering_axis.z, 6)]
    manifest["headlamp_fork_unreal_cm"] = unreal_cm(steered(Vector((.608, 0, .9311))) - pivot["Fork"])
    manifest["notes"] = [
        "Reviewed Indian RX100 fork and tire placement using Yamaha's workshop and parts references.",
        "Separated the front mudguard, fork, lamps, controls and meters as complete islands from the textured CC BY model.",
        "Corrected wheelbase to 1240 mm and steering head caster to 27.5 degrees. The modeled fork offset and trail are estimates.",
        "Front 2.50-18 and rear 2.75-18 road tire sizes inform the unloaded design radii and widths.",
        "Folded the center stand and removed the accessory crash guard seen in the original model.",
        "The original fuel tank paint and decals, seat, rear body silhouette and baked finishes are retained with local front fit adjustments.",
        "Rebuilt the 0–140 km/h dial, flasher lenses, ignition key slot and panel markings with a separate fork-mounted needle and rolling odometer. The fuel reserve cue is shown in the HUD.",
    ]
    manifest["reference_fit"] = {
        "handbook": HANDBOOK, "workshop_manual": WORKSHOP, "parts_catalogue": PARTS_CATALOGUE,
        "caster_deg": round(degrees(atan2(-steering_axis.x, steering_axis.z)), 4),
        "wheelbase_m": WHEELBASE, "handbook_trail_m": .090,
        "handbook_envelope_m": {"length": 2.040, "width": .740, "height": 1.050},
        "estimated_trail_m": round(
            pivot["Fork"].x - pivot["Fork"].z * steering_axis.x / steering_axis.z - pivot[front].x, 5),
        "stand_fold_deg": 100,
    }
    (output / "vehicle.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "RX100.blend"), compress=True)
    print(f"RX100: {len(STEERING_ISLANDS)} steering islands, {manifest['dimensions_m']}, {manifest['reference_fit']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    source = options.source.resolve(strict=True)
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    build(source, output)


if __name__ == "__main__":
    main()
