"""Bake the K7's hand-placed paint strokes into its existing material inputs."""

import re

import bpy
import numpy as np


DETAIL_LAYERS = (
    ((.22, .15), (.82, .22), .110, (-.031, -.025, -.018), .046),
    ((.16, .65), (.43, .68), .095, (.019, .017, .014), -.023),
    ((.74, .82), (.86, .52), .045, (-.027, -.021, -.014), .024),
    ((.22, .86), (.36, .89), .013, (.021, .019, .016), -.019),
)


def image_source(socket):
    if not socket.is_linked:
        return None, None
    link = socket.links[0]
    node = link.from_node
    channel = None
    if node.type in {"SEPRGB", "SEPARATE_COLOR"}:
        channel = list(node.outputs).index(link.from_socket)
        node = node.inputs[0].links[0].from_node if node.inputs[0].is_linked else None
    if node is None or node.type != "TEX_IMAGE" or node.image is None:
        raise ValueError(f"Unsupported paint input {socket.node.name}.{socket.name} on {socket.id_data.name}")
    return node, channel


def sample_image(image, size):
    width, height = image.size[:]
    if width < 1 or height < 1:
        raise ValueError(f"Cannot read the existing paint image {image.name}")
    channels = len(image.pixels) // (width * height)
    data = np.empty(width * height * channels, dtype=np.float32)
    image.pixels.foreach_get(data)
    pixels = data.reshape(height, width, channels)[:, :, :3]
    if channels < 3:
        pixels = np.repeat(pixels[:, :, :1], 3, axis=2)
    if width == size and height == size:
        return pixels
    x, y = (np.linspace(0, extent - 1, size) for extent in (width, height))
    left, bottom = x.astype(int), y.astype(int)
    right, top = np.minimum(left + 1, width - 1), np.minimum(bottom + 1, height - 1)
    x = (x - left)[None, :, None]
    y = (y - bottom)[:, None, None]
    lower = (1 - x) * pixels[bottom[:, None], left] + x * pixels[bottom[:, None], right]
    upper = (1 - x) * pixels[top[:, None], left] + x * pixels[top[:, None], right]
    return ((1 - y) * lower + y * upper).astype(np.float32)


def to_srgb(linear):
    linear = np.maximum(linear, 0.0)
    return np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1.0 / 2.4) - .055)


def stroke_masks(size, strokes):
    u, v = np.meshgrid((np.arange(size, dtype=np.float32) + .5) / size,
                       (np.arange(size, dtype=np.float32) + .5) / size)
    color = np.zeros((size, size, 3), dtype=np.float32)
    roughness = np.zeros((size, size), dtype=np.float32)
    for start, end, radius, rgb, rough in strokes:
        x0, y0 = start
        dx, dy = end[0] - x0, end[1] - y0
        distance_squared = dx * dx + dy * dy
        along = np.clip(((u - x0) * dx + (v - y0) * dy) / max(distance_squared, 1e-9), 0, 1)
        distance = np.square(u - x0 - along * dx) + np.square(v - y0 - along * dy)
        feather = np.maximum(1 - distance / (radius * radius), 0) ** 1.7
        # Vary brush pressure along each hand-placed centre line.
        feather *= .83 + .17 * np.cos(along * np.pi + .3)
        color += feather[:, :, None] * np.asarray(rgb, dtype=np.float32)
        roughness += feather * rough
    return color, roughness


def image_node(material, socket, image, source):
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.label = "K7 hand-painted " + socket.name.lower()
    node.image = image
    node.location = (socket.node.location.x - 315, socket.node.location.y - (240 if socket.name == "Roughness" else 0))
    if source:
        node.interpolation = source.interpolation
        node.extension = source.extension
        if source.inputs["Vector"].is_linked:
            tree.links.new(source.inputs["Vector"].links[0].from_socket, node.inputs["Vector"])
    tree.links.new(node.outputs["Color"], socket)


def ensure_paint_uvs(materials):
    supplied = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.data.uv_layers or not materials.intersection(obj.data.materials):
            continue
        mesh = obj.data
        if not mesh.polygons:
            continue
        uv = mesh.uv_layers.new(name="UVMap")
        lo = [min(v.co[axis] for v in mesh.vertices) for axis in range(3)]
        size = [max(max(v.co[axis] for v in mesh.vertices) - lo[axis], .0001) for axis in range(3)]
        for face in mesh.polygons:
            drop = max(range(3), key=lambda axis: abs(face.normal[axis]))
            u, v = (drop + 1) % 3, (drop + 2) % 3
            for loop in face.loop_indices:
                point = mesh.vertices[mesh.loops[loop].vertex_index].co
                uv.uv[loop].vector = ((point[u] - lo[u]) / size[u], (point[v] - lo[v]) / size[v])
        supplied += 1
    return supplied


def paint_workshop(folder, paint_image):
    from best_k7_cabin_brushes import CABIN_BRUSHES
    from best_k7_exterior_brushes import EXTERIOR_BRUSHES
    from best_k7_road_brushes import ROAD_BRUSHES

    folder.mkdir(parents=True, exist_ok=True)
    profiles = CABIN_BRUSHES + ROAD_BRUSHES + EXTERIOR_BRUSHES
    materials = {slot.material for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.data.polygons
                 for slot in obj.material_slots if slot.material}
    entries = []
    for material in sorted(materials, key=lambda item: item.name):
        shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            raise ValueError(f"Expected a Principled shader on K7 material {material.name}")
        name = material.name
        # Specific material names take precedence over shared finishes and Blender's numeric aliases.
        matches = [(len(prefix), label, strokes) for label, prefixes, strokes in profiles for prefix in prefixes
                   if name.casefold().startswith(prefix.casefold())]
        _, family, strokes = max(matches, key=lambda entry: entry[0]) if matches else (0, "small fittings", DETAIL_LAYERS)
        color = shader.inputs["Base Color"]
        rough = shader.inputs["Roughness"]
        alpha, transmission = shader.inputs["Alpha"], shader.inputs["Transmission Weight"]
        transparent = alpha.is_linked or alpha.default_value < .999 or transmission.is_linked or transmission.default_value > 0
        # Existing UVs and sampler settings remain in use on textured surfaces.
        size = 512 if any(word in name.casefold() for word in ("crimson", "sidewall", "tread rubber", "blue textile")) else 256
        color_delta, roughness_delta = stroke_masks(size, strokes)
        key = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
        has_color = bool(np.any(color_delta)) and not transparent
        has_roughness = bool(np.any(roughness_delta))
        if has_color:
            source, _ = image_source(color)
            if source is None:
                base = to_srgb(np.asarray(color.default_value[:3]))
            else:
                base = sample_image(source.image, size)
                if source.image.colorspace_settings.name != "sRGB":
                    base = to_srgb(base)
            image = paint_image(folder / f"{key}-albedo.png", np.clip(base + color_delta, 0, 1), "sRGB")
            image_node(material, color, image, source)
        if has_roughness:
            source, channel = image_source(rough)
            if source is None:
                base = rough.default_value
            else:
                rgb = sample_image(source.image, size)
                if source.image.colorspace_settings.name == "sRGB":
                    rgb = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
                base = rgb[:, :, channel] if channel is not None else rgb @ np.array([.2126, .7152, .0722])
            matte = np.repeat(np.clip(base + roughness_delta, .015, .99)[:, :, None], 3, axis=2)
            image = paint_image(folder / f"{key}-roughness.png", matte, "Non-Color")
            image_node(material, rough, image, source)
        entries.append({"material": name, "brush_family": family, "strokes": len(strokes),
                        "albedo_painted": has_color, "roughness_painted": has_roughness,
                        "protected_transparency": transparent, "resolution": size})
    return {"materials": entries, "meshes_with_new_paint_uvs": ensure_paint_uvs(materials)}
