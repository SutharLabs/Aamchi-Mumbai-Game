"""Original weathering for galvanized steel, painted masts, polymer and concrete."""

import bpy
import numpy as np


SIZE = 256
PROFILES = {
    "zinc": (810, 0.17, 0.19, 0.14),
    "paint": (524, 0.20, 0.18, 0.19),
    "polymer": (360, 0.12, 0.14, 0.16),
    "concrete": (261, 0.24, 0.27, 0.28),
}


def field(rng, sx, sy):
    """Periodic value noise preserves the rain direction across each tile seam."""
    grid = rng.random((sy, sx))
    x = np.arange(SIZE) * sx / SIZE
    y = np.arange(SIZE) * sy / SIZE
    i, j = x.astype(int), y.astype(int)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a = grid[j[:, None], i] * (1 - fx) + grid[j[:, None], (i + 1) % sx] * fx
    b = (grid[((j + 1) % sy)[:, None], i] * (1 - fx)
         + grid[((j + 1) % sy)[:, None], (i + 1) % sx] * fx)
    return a * (1 - fy[:, None]) + b * fy[:, None]


def spangles(rng):
    """Small facets approximate the irregular crystals of a hot-dipped zinc coat."""
    n = 26
    points = rng.uniform(0.08, 0.92, (n, n, 2))
    shades = rng.uniform(-0.85, 0.85, (n, n))
    y, x = np.mgrid[0:SIZE, 0:SIZE] * n / SIZE
    ix, iy = x.astype(int), y.astype(int)
    best = np.full((SIZE, SIZE), np.inf)
    result = np.zeros((SIZE, SIZE))
    for v in (-1, 0, 1):
        for u in (-1, 0, 1):
            cx, cy = (ix + u) % n, (iy + v) % n
            seed = points[cy, cx]
            distance = (x - ix - u - seed[:, :, 0]) ** 2 + (y - iy - v - seed[:, :, 1]) ** 2
            update = distance < best
            result = np.where(update, shades[cy, cx], result)
            best = np.minimum(distance, best)
    return result


def weather(kind):
    seed, contrast, relief, rough_change = PROFILES[kind]
    rng = np.random.default_rng(seed)
    cloud = field(rng, 5, 6) - 0.50
    mottles = field(rng, 27, 34) - 0.50
    fine = rng.normal(0.0, 0.14, (SIZE, SIZE))
    runs = np.maximum(0.0, field(rng, 43, 7) - 0.47) * field(rng, 9, 4)
    flecks = np.clip((field(rng, 108, 96) - 0.70) * 2.1, 0, 1)
    if kind == "zinc":
        marks = 0.40 * spangles(rng) + 0.72 * cloud + 0.22 * mottles + 0.58 * fine - 0.65 * runs
    elif kind == "paint":
        marks = 0.72 * cloud + 0.34 * mottles + 0.46 * fine - 1.4 * runs + 0.50 * flecks
    elif kind == "polymer":
        marks = 0.48 * cloud + 0.44 * mottles + 0.52 * fine - 0.84 * runs + 0.32 * flecks
    else:
        marks = 0.94 * cloud + 0.53 * mottles + 0.75 * fine - 0.37 * runs - 0.65 * flecks
    grit = (0.48 * fine + 0.33 * mottles - 0.40 * flecks + 0.18 * runs) * relief
    color_factor = np.clip(1.0 + 2.5 * contrast * marks, 0.56, 1.35)
    roughness_delta = np.clip(-marks * rough_change, -0.18, 0.23)
    warm = np.clip(runs - 0.03, 0, 0.26) * (0.66 if kind == "paint" else 0.38)
    return color_factor, roughness_delta, warm, grit


def packed_image(name, pixels, *, data=False):
    image = bpy.data.images.new(name, width=SIZE, height=SIZE, alpha=False)
    if data:
        image.colorspace_settings.name = "Non-Color"
    rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    rgba[:, :, :3] = pixels
    image.pixels.foreach_set(np.ascontiguousarray(rgba).ravel())
    image.pack()
    return image


def texture_node(tree, coordinates, image, x, y):
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    node.location = (x, y)
    tree.links.new(coordinates.outputs["UV"], node.inputs["Vector"])
    return node


def apply_weathering(material, kind, color, roughness, metal):
    factor, delta, streak, grit = weather(kind)
    base_rgb = np.clip(factor[:, :, None] * np.array(color), 0, 1)
    base_rgb[:, :, 1] *= 1 - streak * 0.25
    base_rgb[:, :, 2] *= 1 - streak * 0.66
    # Packed PNG bytes are display-encoded. Keep the authored linear PBR values
    # when the game and Blender decode the base-colour images.
    base_rgb = np.where(base_rgb <= 0.0031308, 12.92 * base_rgb,
                        1.055 * np.power(base_rgb, 1 / 2.4) - 0.055)
    # The packed map already carries roughness and metallic in glTF's G and B channels.
    orm = np.ones((SIZE, SIZE, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(roughness + delta, 0.18, 0.98)
    orm[:, :, 2] = np.clip(metal * (1.0 - 1.7 * streak), 0.0, 1.0)
    du = (np.roll(grit, -1, axis=1) - np.roll(grit, 1, axis=1)) * 6.0
    dv = (np.roll(grit, -1, axis=0) - np.roll(grit, 1, axis=0)) * 6.0
    normal = np.stack((-du, -dv, np.ones_like(du)), axis=2)
    normal /= np.linalg.norm(normal, axis=2)[:, :, None]

    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    uv = tree.nodes.new("ShaderNodeTexCoord")
    uv.location = (-920, 0)
    images = []
    for suffix, array, data, y in (("Base", base_rgb, False, 240), ("RoughMetal", orm, True, -85),
                                    ("Normal", normal / 2.0 + 0.5, True, -430)):
        image = packed_image(f"{material.name}_{suffix}", array, data=data)
        images.append(texture_node(tree, uv, image, -660, y))
    base, rough_metal, bump = images
    tree.links.new(base.outputs["Color"], shader.inputs["Base Color"])
    separate = tree.nodes.new("ShaderNodeSeparateColor")
    separate.location = (-340, -75)
    tree.links.new(rough_metal.outputs["Color"], separate.inputs["Color"])
    tree.links.new(separate.outputs["Green"], shader.inputs["Roughness"])
    tree.links.new(separate.outputs["Blue"], shader.inputs["Metallic"])
    normals = tree.nodes.new("ShaderNodeNormalMap")
    normals.location = (-340, -405)
    normals.inputs["Strength"].default_value = 0.38 if kind == "concrete" else 0.28
    tree.links.new(bump.outputs["Color"], normals.inputs["Color"])
    tree.links.new(normals.outputs["Normal"], shader.inputs["Normal"])


def project_weather_uv(mesh, *, repeat_m=0.65):
    """Project each triangle onto its dominant plane at a consistent metric scale."""
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    projected = ((1, 2), (0, 2), (0, 1))
    for polygon in mesh.polygons:
        axis = max(range(3), key=lambda component: abs(polygon.normal[component]))
        u, v = projected[axis]
        for loop in polygon.loop_indices:
            point = mesh.vertices[mesh.loops[loop].vertex_index].co
            layer.data[loop].uv = point[u] / repeat_m, point[v] / repeat_m
