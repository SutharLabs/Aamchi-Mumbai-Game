"""Fit the Indian 2017 Pulsar 135 LS BS IV seat and exterior trim to reviewed art."""

import argparse
from collections import defaultdict
import json
from math import cos, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bullet_350_body import spline
from export_reviewed_two_wheeler import capture, position_gltf, write_outputs
from two_wheeler_load_profiles import build_load_profile


def finish(name, color, roughness, metallic=0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = material.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return material


def mount_mesh(item, mount, material):
    bpy.context.view_layer.update()
    neutral = item.matrix_world.copy()
    item.parent = mount
    item.matrix_world = neutral
    item.data.materials.append(material)
    for face in item.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    return item


def shape(name, vertices, faces, mount, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    return mount_mesh(item, mount, material)


def pipe(name, points, radius, mount, material):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    path = curve.splines.new("POLY")
    path.points.add(len(points) - 1)
    for control, point in zip(path.points, points):
        control.co = (*point, 1)
    item = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(item)
    bpy.ops.object.select_all(action="DESELECT")
    item.select_set(True)
    bpy.context.view_layer.objects.active = item
    bpy.ops.object.convert(target="MESH")
    return mount_mesh(item, mount, material)


def remove_split_seat_and_handles(body):
    mesh = bmesh.new()
    mesh.from_mesh(body.data)
    seat, rails = [], []
    for face in mesh.faces:
        material = body.data.materials[face.material_index].name
        coordinates = [body.matrix_world @ vertex.co for vertex in face.verts]
        if material.startswith("caucho") and all(x < -.081 and z > .758 for x, _, z in coordinates):
            seat.append(face)
        if material.startswith("Cast aluminium") and all(-.98 < x < -.765 and z > .832 for x, _, z in coordinates):
            rails.append(face)
    if len(seat) < 50 or len(rails) < 35:
        raise ValueError("Expected the split seat and both inherited aluminium grab rails.")
    bmesh.ops.delete(mesh, geom=seat + rails, context="FACES")
    mesh.to_mesh(body.data)
    mesh.free()


def move_front_wheel_fittings(body, fork):
    """Move whole hose, fender flap and caliper fitting islands to the steered assembly."""
    mesh = body.data
    positions = [body.matrix_world @ vertex.co for vertex in mesh.vertices]
    keys = [tuple(round(length, 5) for length in point) for point in positions]
    neighbours = defaultdict(set)
    for face in mesh.polygons:
        for vertex in face.vertices:
            neighbours[keys[vertex]].add(face.index)
    remaining = set(range(len(mesh.polygons)))
    fittings = set()
    while remaining:
        first = remaining.pop()
        island = {first}
        stack = [first]
        while stack:
            face = mesh.polygons[stack.pop()]
            for vertex in face.vertices:
                attached = neighbours[keys[vertex]] & remaining
                remaining.difference_update(attached)
                island.update(attached)
                stack.extend(attached)
        points = [positions[v] for index in island for v in mesh.polygons[index].vertices]
        low = [min(point[i] for point in points) for i in range(3)]
        high = [max(point[i] for point in points) for i in range(3)]
        hose = low[0] > .39 and high[0] < .61 and low[1] < -.07 and high[2] > .77 and low[2] > .27
        flap = .31 < low[0] < .32 and .39 < high[0] < .40 and .14 < low[2] < .16 and high[2] < .29
        flap_tab = .380 < low[0] < .383 and .390 < high[0] < .392 and .305 < low[2] < high[2] < .317
        fastener = low[0] > .56 and high[0] < .60 and high[1] < -.06 and .30 < low[2] < high[2] < .39
        if hose or flap or flap_tab or fastener:
            fittings.update(island)
    if len(fittings) < 110:
        raise ValueError("Expected complete front-brake hose, fender flap and caliper fitting islands.")

    neutral = body.matrix_world.copy()
    hardware = bpy.data.objects.new("Pulsar | articulated front brake fittings and fender flap", mesh.copy())
    bpy.context.scene.collection.objects.link(hardware)
    hardware.parent = fork
    hardware.matrix_world = neutral
    for data, remove in ((mesh, fittings), (hardware.data, set(range(len(mesh.polygons))) - fittings)):
        edit = bmesh.new()
        edit.from_mesh(data)
        edit.faces.ensure_lookup_table()
        bmesh.ops.delete(edit, geom=[edit.faces[i] for i in remove], context="FACES")
        edit.to_mesh(data)
        edit.free()


def fit_seat(mount):
    vinyl = finish("Pulsar | charcoal vinyl saddle", (.022, .023, .025), .73)
    piping = finish("Pulsar | seat seam", (.034, .035, .037), .65)
    rail = finish("Pulsar | satin cast grab rail", (.036, .039, .041), .38, .55)
    # Front-to-back cushion stations. Width is half-width, and heights are road-relative.
    profile = [(-.092, .030, .769, .787), (-.132, .068, .748, .805), (-.24, .118, .741, .799),
               (-.37, .134, .748, .798), (-.50, .135, .757, .817), (-.64, .129, .778, .852),
               (-.765, .117, .795, .875), (-.875, .094, .811, .889), (-.948, .052, .831, .884),
               (-.966, .010, .850, .872)]
    rows = tuple(spline(profile, steps=8))
    resolution = 48
    vertices = []
    for x, width, low, high in rows:
        for index in range(resolution):
            y, z = cos(index * tau / resolution), sin(index * tau / resolution)
            vertices.append((x, width * y, (low + high + (1 if z >= 0 else -1) * (high - low) * abs(z) ** .58) / 2))
    faces = [tuple(range(resolution))]
    for index in range(len(rows) - 1):
        for spoke in range(resolution):
            a = index * resolution
            b = a + resolution
            right = (spoke + 1) % resolution
            faces.append((a + spoke, b + spoke, b + right, a + right))
    faces.append(tuple(reversed(range(len(vertices) - resolution, len(vertices)))))
    shape("BS IV | continuous stepped seat and integral pillion", vertices, faces, mount, vinyl)
    for side in (-1, 1):
        pipe("BS IV | fitted saddle edge welt", [(x, side * width, (low + high) / 2)
                                                    for x, width, low, high in rows[3:-3]], .0016, mount, piping)
    handle = [(-.747, -.108, .830), (-.800, -.124, .858), (-.912, -.121, .883),
              (-.977, -.077, .896), (-.988, 0, .900), (-.977, .077, .896),
              (-.912, .121, .883), (-.800, .124, .858), (-.747, .108, .830)]
    pipe("BS IV | one-piece pillion grab rail", tuple(spline(handle, steps=8)), .011, mount, rail)


def add_pinstripes():
    material = finish("Pulsar | red rim inlay", (.43, .017, .032), .36, .16)
    for name in ("FrontWheel", "RearWheel"):
        mount = bpy.data.objects[name + " mount"]
        axle = mount.matrix_world.translation
        original = bpy.data.objects[name + "_Mesh"]
        local = [original.matrix_world @ vertex.co - axle for vertex in original.data.vertices]
        for side in (-1, 1):
            transverse = max(side * point.y for point in local
                             if .212 < Vector((point.x, point.z)).length < .232)
            vertices = [(axle.x + radius * cos(angle * tau / 96), axle.y + side * (transverse + .0007),
                         axle.z + radius * sin(angle * tau / 96))
                        for radius in (.220, .224) for angle in range(96)]
            faces = [(j, (j + 1) % 96, 96 + (j + 1) % 96, 96 + j) for j in range(96)]
            if side < 0:
                faces = [tuple(reversed(face)) for face in faces]
            shape(f"{name} | {side:+d} red rim stripe", vertices, faces, mount, material)


def fit_period_graphics(body, mount):
    red = finish("Pulsar | red panel transfers", (.45, .017, .033), .32, .07)
    points = [body.matrix_world @ vertex.co for vertex in body.data.vertices]
    panels = [tuple(face.vertices) for face in body.data.polygons
              if body.data.materials[face.material_index].name.startswith("aged-black-enamel")]
    panel_tree = BVHTree.FromPolygons(points, panels)
    transfers = (
        ("Tank shroud lower slash", ((-.123, .803), (.183, .825), (.135, .795), (-.096, .783))),
        ("Tail cowl tapered stripe", ((-.930, .822), (-.646, .787), (-.595, .769), (-.855, .792))),
    )
    stations, across = 56, 8
    for label, outline in transfers:
        top_start, top_end, bottom_end, bottom_start = map(Vector, outline)
        for side in (-1, 1):
            vertices, indices, faces = [], {}, []
            for index in range(stations + 1):
                alpha = index / stations
                top = top_start.lerp(top_end, alpha)
                bottom = bottom_start.lerp(bottom_end, alpha)
                for row in range(across + 1):
                    x, z = top.lerp(bottom, row / across)
                    point, _, _, _ = panel_tree.ray_cast((x, side * .5, z), (0, -side, 0), .47)
                    if point is not None:
                        indices[index, row] = len(vertices)
                        point.y += side * .00125
                        vertices.append(point)
            for i in range(stations):
                for j in range(across):
                    keys = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                    if all(key in indices for key in keys):
                        face = tuple(indices[key] for key in keys)
                        faces.append(face if side > 0 else tuple(reversed(face)))
            if len(faces) < 20:
                raise ValueError(f"Transfer {label} misses the intended painted panel.")
            shape(f"BS IV | {label} {side:+d}", vertices, faces, mount, red)


def fit_foot_controls(mount):
    steel = finish("Pulsar | dark rearset steel", (.056, .062, .066), .35, .64)
    rubber = finish("Pulsar | pedal tread rubber", (.023, .024, .025), .71)
    heel_rocker = [(-.127, .125, .298), (-.165, .142, .295),
                   (-.206, .155, .298), (-.242, .174, .311)]
    pipe("BS IV | heel shift extension to the original toe rocker", tuple(spline(heel_rocker)), .006, mount, steel)
    pipe("BS IV | horizontal heel shift peg", [(-.242, .170, .311), (-.242, .204, .311)], .010, mount, rubber)
    brake = [(-.120, -.114, .294), (-.064, -.129, .284), (-.008, -.145, .279), (.032, -.183, .285)]
    pipe("BS IV | right rear brake pedal arm", tuple(spline(brake)), .006, mount, steel)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(.034, -.185, .289))
    tread = bpy.context.object
    tread.name = "BS IV | right brake toe pad"
    tread.scale = (.037, .045, .009)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = tread.modifiers.new("Molded pedal corners", "BEVEL")
    bevel.width = .0024
    bevel.segments = 3
    mount_mesh(tread, mount, rubber)


def fit_live_lcd(fork):
    tachometer = bpy.data.objects["Analogue tachometer | numbered left dial"]
    tach_paint = tachometer.data.materials[tachometer.data.polygons[-1].material_index]
    tach_texture = next(node for node in tach_paint.node_tree.nodes if node.type == "TEX_IMAGE")
    width, height = tach_texture.image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    tach_texture.image.pixels.foreach_get(pixels)
    print_art = pixels.reshape(height, width, 4)[::-1].copy()
    if (width, height) != (512, 512):
        raise ValueError("Unexpected Pulsar tachometer print dimensions.")
    # The inherited print added an odometer to the tach face. The 2017 meter has
    # its mileage readout on the LCD. Preserve the tach marks, needle and bezel.
    print_art[334:378, 165:347] = print_art[332, 165:347]
    revised = bpy.data.images.new("Pulsar 135 LS tachometer print", width, height, alpha=False)
    revised.pixels.foreach_set(print_art[::-1].reshape(-1))
    revised.pack()
    tach_texture.image = revised

    face = bpy.data.objects["Digital speedometer | segmented LCD face"]
    glass = finish("Pulsar | warm amber LCD", (.42, .253, .109), .36, .06)
    ink = finish("Pulsar | LCD labels", (.041, .024, .012), .63)
    face.data.materials[face.data.polygons[-1].material_index] = glass
    normal = Vector((-.767, 0, .642)).normalized()
    right = Vector((0, -1, 0))
    up = normal.cross(right)
    center = Vector((.373, -.039, 1.0145))

    def point(x, y, offset=.00028):
        return center + x * right + y * up + offset * normal

    for label, x, y, height in (("km/h", -.018, -.0045, .0036), ("ODO", -.023, -.012, .0033),
                                ("F", .025, .013, .0035), ("E", .025, -.013, .0035)):
        data = bpy.data.curves.new(label, "FONT")
        data.body = label
        data.size = height
        data.align_x = "CENTER"
        data.align_y = "CENTER"
        item = bpy.data.objects.new(label, data)
        bpy.context.scene.collection.objects.link(item)
        item.location = point(x, y)
        item.rotation_euler = Matrix((right, up, normal)).transposed().to_euler()
        bpy.ops.object.select_all(action="DESELECT")
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
        bpy.ops.object.convert(target="MESH")
        mount_mesh(item, fork, ink)

    slots = []
    for index in range(6):
        label = f"PulsarFuelBar{index + 1}"
        slots.append(label)
        active = finish(label, (.037, .021, .011), .63)
        lower = -.0083 + .0031 * index
        width = .006 + index * .00040
        shape(label, [point(.025 - width / 2, lower), point(.025 + width / 2, lower),
                      point(.025 + width / 2, lower + .00175), point(.025 - width / 2, lower + .00175)],
              [(0, 1, 2, 3)], fork, active)

    def unreal(position, scale=100):
        return [round(position.x * scale, 6), round(-position.y * scale, 6), round(position.z * scale, 6)]

    lcd = point(-.002, .006) - fork.matrix_world.translation
    odometer = point(-.003, -.0118) - fork.matrix_world.translation
    return {
        "max_speed_kph": 160,
        "digital_speed_center_fork_gltf_m": position_gltf(lcd),
        "digital_speed_center_fork_unreal_cm": unreal(lcd),
        "digital_speed_normal_gltf": position_gltf(normal),
        "digital_speed_normal_unreal": unreal(normal, 1),
        "digital_speed_up_gltf": position_gltf(up),
        "digital_speed_up_unreal": unreal(up, 1),
        "digital_speed_glyph_height_m": .012,
        "digital_speed_ink_rgb": [.105, .061, .031],
        "odometer_center_fork_gltf_m": position_gltf(odometer),
        "odometer_center_fork_unreal_cm": unreal(odometer),
        "odometer_normal_gltf": position_gltf(normal),
        "odometer_normal_unreal": unreal(normal, 1),
        "odometer_up_gltf": position_gltf(up),
        "odometer_up_unreal": unreal(up, 1),
        "odometer_digit_spacing_m": .0037,
        "odometer_glyph_height_m": .0045,
        "odometer_digit_count": 6,
        "odometer_units_per_kilometre": 1,
        "odometer_ink_rgb": [.105, .061, .031],
        "fuel_bar_slots": slots,
        "fuel_bar_off_rgb": [.68, .53, .36],
        "fuel_bar_start_litres": [.8, 1.8, 3.0, 4.0, 5.2, 6.4],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    options.output.mkdir(parents=True, exist_ok=True)
    record = json.loads(options.manifest.read_text(encoding="utf-8"))
    assert record["id"] == "pulsar-135-ls-2"
    bpy.context.view_layer.update()
    body, body_mount = bpy.data.objects["Body_Mesh"], bpy.data.objects["Body mount"]
    fork = bpy.data.objects["Fork mount"]
    move_front_wheel_fittings(body, fork)
    remove_split_seat_and_handles(body)
    fit_seat(body_mount)
    fit_period_graphics(body, body_mount)
    fit_foot_controls(body_mount)
    add_pinstripes()
    painted_finish = bpy.data.materials["aged-black-enamel"]
    for item in bpy.context.scene.objects:
        if item.type == "MESH":
            for slot in item.material_slots:
                if slot.material and slot.material.name.startswith("aged-black-enamel"):
                    slot.material = painted_finish
    record["instruments"] = fit_live_lcd(fork)
    record["physics"] = build_load_profile(record["id"])
    record["notes"] += [
        "Indian 2017 BS IV visual reference with a continuous bench, round single grab rail, heel-toe shift and fitted red accents.",
        "Reviewed analogue tachometer, LCD face and molded lamp revisions follow the original fork and body pivots.",
        "The front hose, fender flap and caliper fittings were moved from the fixed body to the steering fork.",
        "Period comparison: https://www.zigwheels.com/reviews-advice/reviews/2017-bajaj-pulsar-135-ls-first-ride-review/27364/",
    ]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(options.output / "Vehicle.blend"), compress=True)
    write_outputs(options.output, record)
    capture(options.output)


if __name__ == "__main__":
    main()
