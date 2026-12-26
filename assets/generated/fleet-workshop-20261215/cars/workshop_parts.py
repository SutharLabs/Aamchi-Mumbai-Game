"""Editable controls, trim and hand-authored paint masks for the vehicle copies."""

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector


# The tuples are strokes drawn in normalized UV space. Each surface has its
# own brush spacing, edge width and palette.
STROKES = {
    "vinyl": ((0.08, 0.12, 0.028, 0.62, 0.10), (0.89, 0.74, 0.021, 0.36, 0.07), (0.22, 0.10, 0.14, 0.027, -0.11)),
    "cloth": ((0.08, 0.52, 0.021, 0.68, -0.14), (0.91, 0.60, 0.024, 0.61, -0.10), (0.48, 0.12, 0.36, 0.027, 0.08)),
    "steel": ((0.31, 0.24, 0.18, 0.006, 0.13), (0.67, 0.62, 0.21, 0.005, 0.10), (0.22, 0.79, 0.071, 0.009, -0.10)),
    "rubber": ((0.50, 0.08, 0.41, 0.020, -0.10), (0.54, 0.89, 0.39, 0.014, -0.10), (0.14, 0.19, 0.12, 0.037, 0.08)),
    "enamel": ((0.18, 0.09, 0.13, 0.043, -0.08), (0.84, 0.77, 0.12, 0.078, 0.043), (0.20, 0.82, 0.10, 0.011, 0.050)),
    "glass": ((0.12, 0.03, 0.30, 0.012, -0.06), (0.78, 0.97, 0.29, 0.012, -0.06)),
}


def paint(name, color, roughness, kind, output, *, metal=0, alpha=1):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    size = 384
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1)
    field = np.zeros_like(x)
    for u, v, rx, ry, amount in STROKES[kind]:
        field += amount * np.exp(-((x - u) / rx) ** 2 - ((y - v) / ry) ** 2)
    if kind == "cloth":
        field += 0.075 * np.cos(x * 2 * np.pi * 74) * np.cos(y * 2 * np.pi * 83)
    elif kind == "steel":
        field += 0.04 * np.cos(y * 2 * np.pi * 128)
    elif kind in ("vinyl", "rubber"):
        field += 0.02 * np.cos(x * 107 * np.pi) * np.sin(y * 123 * np.pi)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, alpha)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        mat.surface_render_method = "DITHERED"
    output.mkdir(parents=True, exist_ok=True)

    def image(tag, array, space):
        path = output / f"{name}-{tag}.png"
        img = bpy.data.images.new(name + " " + tag, width=size, height=size, alpha=True)
        img.colorspace_settings.name = space
        img.pixels.foreach_set(np.ascontiguousarray(array, dtype=np.float32).ravel())
        img.update()
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        img.pack()
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        node.label = tag
        return node

    base = np.ones((size, size, 4), dtype=np.float32)
    for i, channel in enumerate(color):
        base[:, :, i] = np.clip(channel * (1 + field), 0, 1)
    # ORM uses green for roughness and blue for the constant metallic value.
    data = np.ones_like(base)
    data[:, :, 1] = np.clip(roughness + field * 0.32, 0.03, 1)
    data[:, :, 2] = metal
    albedo = image("BaseColor", base, "sRGB")
    orm = image("ORM", data, "Non-Color")
    mat.node_tree.links.new(albedo.outputs["Color"], shader.inputs["Base Color"])
    channels = mat.node_tree.nodes.new("ShaderNodeSeparateColor")
    mat.node_tree.links.new(orm.outputs["Color"], channels.inputs["Color"])
    mat.node_tree.links.new(channels.outputs["Green"], shader.inputs["Roughness"])
    mat.node_tree.links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
    return mat


def finish(obj, name, mat, parent_collection):
    obj.name = name
    for old in tuple(obj.users_collection):
        old.objects.unlink(obj)
    parent_collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def box(name, xyz, size, radius, mat, collection):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = obj.modifiers.new("Moulded edge radius", "BEVEL")
    bevel.width, bevel.segments = radius, 5
    bevel.affect = "EDGES"
    obj.modifiers.new("Weighted face normals", "WEIGHTED_NORMAL")
    return finish(obj, name, mat, collection)


def spindle(name, xyz, radius, depth, mat, collection, axis="X"):
    rotation = (0, math.pi / 2, 0) if axis == "X" else ((math.pi / 2, 0, 0) if axis == "Y" else (0, 0, 0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth,
                                       location=xyz, rotation=rotation)
    obj = bpy.context.object
    bevel = obj.modifiers.new("Turned edge radius", "BEVEL")
    bevel.width, bevel.segments = min(0.0025, depth * .18), 4
    obj.modifiers.new("Weighted face normals", "WEIGHTED_NORMAL")
    return finish(obj, name, mat, collection)


def ring(name, xyz, radius, thickness, mat, collection):
    bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=12,
                                     major_radius=radius, minor_radius=thickness,
                                     location=xyz, rotation=(0, math.pi / 2, 0))
    obj = bpy.context.object
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return finish(obj, name, mat, collection)


def path(name, points, radius, mat, collection):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", radius, 3
    curve.resolution_u = 16
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for node, xyz in zip(spline.bezier_points, points, strict=True):
        node.co = xyz
        node.handle_left_type = node.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    obj.data.materials.append(mat)
    return obj


def badge(name, text, xyz, size, mat, collection):
    data = bpy.data.curves.new(name, "FONT")
    data.body, data.size = text, size
    data.align_x, data.align_y = "CENTER", "CENTER"
    data.extrude = 0.00036
    obj = bpy.data.objects.new(name, data)
    obj.location = xyz
    obj.rotation_euler = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_euler()
    collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    obj.data.materials.append(mat)
    return obj


def replace_finish(objects, original, material):
    count = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            if slot.material and slot.material.name == original:
                slot.material = material
                count += 1
    if not count:
        raise RuntimeError(f"Finish {original!r} was not found.")


def surface(objects, start, direction, max_distance=4.0):
    direction = Vector(direction).normalized()
    start = Vector(start)
    hits = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        inverse = obj.matrix_world.inverted()
        hit, local, normal, _ = obj.ray_cast(inverse @ start, inverse.to_3x3() @ direction)
        if hit:
            world = obj.matrix_world @ local
            length = (world - start).length
            if length < max_distance:
                hits.append((length, world))
    return min(hits, default=(None, None), key=lambda row: row[0])[1]


def local_glass(material, alpha):
    mat = bpy.data.materials.get(material)
    if not mat:
        raise RuntimeError(f"Missing glazing {material}")
    bsdf = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    for label, value in (("Alpha", alpha), ("Roughness", 0.13), ("Base Color", (.32, .38, .36, 1))):
        pin = bsdf.inputs[label]
        for link in tuple(pin.links):
            mat.node_tree.links.remove(link)
        pin.default_value = value
    mat.name = "Cabin · grey laminated safety glass"
    mat.surface_render_method = "DITHERED"
