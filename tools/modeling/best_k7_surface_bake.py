"""Bake original K7 material relief and make an editable high-detail master."""

import math

import bpy
import numpy as np


RELIEF = {
    "crimson-frp": (.00019, 0.0, (19, 27), (31, -17), (5, 9)),
    "silver-brushed": (.00017, .64, (6, 81), (9, 59), (3, 20)),
    "cabin-polymer": (.00023, 0.0, (50, 41), (-39, 55), (11, 5)),
    "cabin-rubber": (.00036, .15, (28, 19), (21, -32), (7, 5)),
    "coal": (.00019, .12, (44, 37), (-37, 51), (12, 15)),
    "gray": (.00010, .38, (27, 63), (35, -24), (6, 14)),
}


def height(u, v, parameters):
    amplitude, anisotropy, first, second, broad = parameters
    def wave(frequency):
        return np.sin(2.0 * math.pi * (frequency[0] * u + frequency[1] * v))

    return amplitude * ((.45 + .25 * anisotropy) * wave(first)
                        + (.33 - .18 * anisotropy) * wave(second)
                        + .22 * wave(broad))


def patch(scene, name, segments, parameters=None):
    resolution = segments + 1
    vertex_uv = np.stack(np.meshgrid(np.linspace(0, 1, resolution),
                                    np.linspace(0, 1, resolution)), axis=-1).reshape(-1, 2)
    # Use a half-metre square so the normal slope is in real units.
    vertices = np.zeros((len(vertex_uv), 3))
    vertices[:, :2] = .5 * (vertex_uv - .5)
    if parameters:
        vertices[:, 2] = height(vertex_uv[:, 0], vertex_uv[:, 1], parameters)
    row_starts = np.arange(segments)[:, None] * resolution
    corners = (row_starts + np.arange(segments)).reshape(-1)
    faces = corners[:, None] + np.array([0, 1, resolution + 1, resolution])[None, :]
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices.tolist(), [], faces.tolist())
    data.update()
    data.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=np.bool_))
    uv = data.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", vertex_uv[faces].astype(np.float32).reshape(-1))
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def attach_normal(material, image, strength=1.0):
    nodes, links = material.node_tree.nodes, material.node_tree.links
    sample = nodes.new("ShaderNodeTexImage")
    sample.image = image
    mapper = nodes.new("ShaderNodeNormalMap")
    mapper.inputs["Strength"].default_value = strength
    links.new(sample.outputs["Color"], mapper.inputs["Color"])
    links.new(mapper.outputs["Normal"], nodes.get("Principled BSDF").inputs["Normal"])


def normal_metrics(image, name):
    if tuple(image.size) != (512, 512):
        raise RuntimeError(f"Unexpected K7 tangent texture size: {name}")
    values = np.empty(512 * 512 * 4, dtype=np.float32)
    image.pixels.foreach_get(values)
    normals = values.reshape(-1, 4)[:, :3]
    spread = normals[:, :2].std(axis=0)
    if max(spread) < .006 or normals[:, 2].min() < .90:
        raise RuntimeError(f"K7 geometric normal map has a flat or unfilled region: {name}, {spread}")
    return {"normal_resolution": 512, "high_poly_quads": 320 * 320,
            "baked_xy_standard_deviation": [round(float(value), 6) for value in spread]}


def bake_relief(folder, finishes, *, reuse=False):
    strength = {"crimson-frp": .22, "silver-brushed": .32}
    if reuse:
        metrics = {}
        for name in RELIEF:
            image = bpy.data.images.load(str(folder / f"{name}-normal.png"))
            image.name = f"K7 {name} tangent normal"
            image.colorspace_settings.name = "Non-Color"
            metrics[name] = normal_metrics(image, name)
            image.pack()
            attach_normal(finishes[name], image, strength.get(name, 1.0))
        return metrics
    source_scene = bpy.context.window.scene
    bake_scene = bpy.data.scenes.new("K7 tangent normal baking")
    bpy.context.window.scene = bake_scene
    bake_scene.render.engine = "CYCLES"
    bake_scene.render.threads_mode = "FIXED"
    bake_scene.render.threads = 4
    bake_scene.cycles.samples = 1
    bake_scene.cycles.device = "CPU"
    target = patch(bake_scene, "K7 flat bake target", 1)
    target_finish = bpy.data.materials.new("K7 temporary tangent collector")
    target_finish.use_nodes = True
    target.data.materials.append(target_finish)
    destination = target_finish.node_tree.nodes.new("ShaderNodeTexImage")
    target_finish.node_tree.nodes.active = destination
    metrics = {}
    try:
        for name, parameters in RELIEF.items():
            master = patch(bake_scene, f"K7 {name} relief geometry", 320, parameters)
            master.select_set(True)
            target.select_set(True)
            bpy.context.view_layer.objects.active = target
            image = bpy.data.images.new(f"K7 {name} tangent normal", width=512, height=512, alpha=False)
            image.colorspace_settings.name = "Non-Color"
            destination.image = image
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", use_selected_to_active=True,
                                cage_extrusion=.0015, max_ray_distance=.003, margin=2)
            metrics[name] = normal_metrics(image, name)
            image.filepath_raw = str(folder / f"{name}-normal.png")
            image.file_format = "PNG"
            image.save()
            image.pack()
            attach_normal(finishes[name], image, strength.get(name, 1.0))
            data = master.data
            bpy.data.objects.remove(master, do_unlink=True)
            bpy.data.meshes.remove(data)
    finally:
        bpy.context.window.scene = source_scene
        bpy.data.objects.remove(target, do_unlink=True)
        bpy.data.materials.remove(target_finish)
        bpy.data.scenes.remove(bake_scene)
    return metrics


def apply_wheel_surface_maps(folder, paint_image):
    # A few microns of rubber grain complement the molded tread without drawing extra grooves.
    size = 512
    height = np.random.default_rng(2407).normal(0, .000018, (size, size))
    grain_x = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * size / (2 * 2.95)
    grain_y = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * size / (2 * .72)
    normals = np.stack((-grain_x, -grain_y, np.ones_like(height)), axis=-1)
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    rubber = paint_image(folder / "road-rubber-micro-normal.png", .5 + .5 * normals, "Non-Color")
    for name in ("tread rubber", "tyre sidewall", "recessed tread rubber"):
        attach_normal(bpy.data.materials["K7 wheel / " + name], rubber)
    for wheel, relief in (("painted stamped steel", "silver-brushed"), ("rolled rim bead", "silver-brushed"),
                          ("dark cast hub", "gray")):
        attach_normal(bpy.data.materials["K7 wheel / " + wheel],
                      bpy.data.images[f"K7 {relief} tangent normal"], .24)


def embed_solid_paint(folder, paint_image):
    """Store opaque pigments in base-color textures and preserve independent emission."""
    materials = {slot.material for obj in bpy.context.scene.objects if obj.type == "MESH"
                 for slot in obj.material_slots if slot.material and obj.data.uv_layers}
    baked = []
    for material in sorted(materials, key=lambda value: value.name):
        if not material.use_nodes:
            continue
        shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            continue
        color = shader.inputs["Base Color"]
        if color.is_linked or shader.inputs["Alpha"].default_value < .999 or shader.inputs["Transmission Weight"].default_value > 0:
            continue
        linear = np.array(color.default_value[:3])
        # The byte-backed sRGB image stores encoded colors.
        srgb = np.where(linear <= .0031308, 12.92 * linear, 1.055 * np.power(linear, 1.0 / 2.4) - .055)
        safe_name = "".join(ch.lower() if ch.isalnum() else "-" for ch in material.name).strip("-")
        node = material.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = paint_image(folder / f"{safe_name}-base-color.png", np.tile(srgb, (4, 4, 1)), "sRGB")
        material.node_tree.links.new(node.outputs["Color"], color)
        baked.append(material.name)
    return baked


def repair_relief_uvs(finishes):
    """Supply a consistent per-panel tangent basis where a legacy face has collapsed UVs."""
    surfaces = {finishes[name] for name in RELIEF}
    repaired = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or not surfaces.intersection(obj.data.materials):
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        mesh = obj.data
        had_uv = bool(mesh.uv_layers)
        uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
        world = obj.matrix_world
        normal_matrix = world.to_3x3().inverted_safe().transposed()
        count = 0
        for face in mesh.polygons:
            if mesh.materials[face.material_index] not in surfaces or face.area < 1e-10:
                continue
            loops = list(face.loop_indices)
            coords = [uv.data[index].uv.copy() for index in loops]
            area = sum(a.x * b.y - a.y * b.x for a, b in zip(coords, coords[1:] + coords[:1]))
            if had_uv and abs(area) > 1e-10:
                continue
            normal = normal_matrix @ face.normal
            axis = max(range(3), key=lambda i: abs(normal[i]))
            u_axis, v_axis = (axis + 1) % 3, (axis + 2) % 3
            direction = 1 if normal[axis] >= 0 else -1
            for loop in loops:
                point = world @ mesh.vertices[mesh.loops[loop].vertex_index].co
                uv.data[loop].uv = (2.0 * direction * point[u_axis], 2.0 * point[v_axis])
            count += 1
        if count:
            repaired[obj.name] = count
    return repaired


def high_detail_master(path, finishes):
    """Save the complete bus with promoted, UV-displaced surface panels for later bakes."""
    parameters = {finishes[name]: RELIEF[name] for name in RELIEF}
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    promoted = {}
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        if not obj.name.startswith(("Curved fiberglass", "Main coach roof", "Aerodynamic crimson",
                                    "Clean curved EV", "Rear sleek EV", "Contoured rocker",
                                    "Silver belt stripe", "Rear silver EV", "Low-floor chassis deck")):
            continue
        if len(obj.data.polygons) < 4 or not obj.data.uv_layers or not obj.data.materials:
            continue
        relief = parameters.get(obj.data.materials[0])
        if relief is None:
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for modifier in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        subdivision = obj.modifiers.new("Geometric surface bake source", "SUBSURF")
        subdivision.subdivision_type = "SIMPLE"
        subdivision.levels = 3 if len(obj.data.polygons) > 96 else 4
        bpy.ops.object.modifier_apply(modifier=subdivision.name)
        mesh = obj.data
        count = len(mesh.vertices)
        indices = np.empty(len(mesh.loops), dtype=np.int32)
        uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        mesh.loops.foreach_get("vertex_index", indices)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        vertex_uv = np.zeros((count, 2), dtype=np.float32)
        vertex_uv[indices] = uv.reshape(-1, 2)
        coords = np.empty(count * 3, dtype=np.float32)
        normals = np.empty_like(coords)
        mesh.vertices.foreach_get("co", coords)
        mesh.vertices.foreach_get("normal", normals)
        depths = height(vertex_uv[:, 0], vertex_uv[:, 1], relief)
        mesh.vertices.foreach_set("co", coords + (normals.reshape(-1, 3) * depths[:, None]).reshape(-1))
        mesh.update()
        obj.select_set(False)
        promoted[obj.name] = len(mesh.polygons)
    if not promoted:
        raise RuntimeError("The complete K7 high-detail master contains no promoted panels.")
    graph = bpy.context.evaluated_depsgraph_get()
    count = 0
    for obj in objects:
        mesh = obj.evaluated_get(graph).data
        mesh.calc_loop_triangles()
        count += len(mesh.loop_triangles)
    for material in parameters:
        nodes = material.node_tree.nodes
        normal = nodes.get("Principled BSDF").inputs["Normal"]
        for link in list(normal.links):
            material.node_tree.links.remove(link)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, copy=True)
    return {"triangles": count, "displaced_panel_faces": promoted}
