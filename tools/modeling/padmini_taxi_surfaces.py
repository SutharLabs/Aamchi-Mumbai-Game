"""Original bitmap materials for the Premier Padmini taxi.

Body UVs use U along the car and V from sill (0) to beltline (1).
Roofs and small parts can use ordinary planar or local part UVs. Normal
maps use the OpenGL/glTF convention. The R/G/B mask holds 1/roughness/metal.
"""

from pathlib import Path
import struct
import zlib

import bpy
import numpy as np


def _write_png(path, pixels):
    height, width, channels = pixels.shape
    if channels != 3:
        raise ValueError("Expected an RGB texture")

    def chunk(kind, data):
        payload = kind + data
        return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload))

    rows = np.empty((height, 1 + width * 3), dtype=np.uint8)
    rows[:, 0] = 0
    rows[:, 1:] = pixels.reshape(height, width * 3)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows.tobytes(), 5)) + chunk(b"IEND", b"")
    )


def _surface_grid(size, seed):
    axis = (np.arange(size, dtype=np.float32) + 0.5) / size
    return (*np.meshgrid(axis, 1 - axis), np.random.default_rng(seed))


def _noise(u, v, rng, octaves):
    grid = np.zeros_like(u)
    for frequency, amplitude in octaves:
        direction = rng.integers(-frequency, frequency + 1, size=(8, 2))
        phase = rng.uniform(0, np.pi * 2, size=8)
        for (nx, ny), offset in zip(direction, phase):
            grid += amplitude * np.sin(2 * np.pi * (nx * u + ny * v) + offset) / 4
    return grid


def _brush(u, v, x, y, width, height, slant=0):
    dx = (u - x - (v - y) * slant) / width
    dy = (v - y) / height
    return np.exp(-(dx * dx + dy * dy))


# Body UV brush layout. Four low deposits are concentrated at the lower
# arch lips/jack points. Five separate drips originate from the beltline.
_ROAD_DEPOSITS = (
    (0.151, 0.074, 0.100, 0.048, 0.34), (0.337, 0.057, 0.113, 0.086, 0.56),
    (0.623, 0.064, 0.097, 0.053, 0.32), (0.876, 0.081, 0.088, 0.102, 0.59),
)
_RAIN_DRIPS = (
    (0.102, 0.656, 0.008, 0.112, 0.014, 0.11), (0.280, 0.690, 0.003, 0.094, -0.013, 0.16),
    (0.518, 0.786, 0.004, 0.090, 0.009, 0.08), (0.718, 0.686, 0.006, 0.137, -0.024, 0.20),
    (0.916, 0.672, 0.004, 0.103, 0.011, 0.13),
)
_SILL_NICKS = (
    (0.205, 0.141, 0.0063, 0.0016), (0.216, 0.139, 0.0014, 0.0018),
    (0.314, 0.189, 0.0027, 0.0025), (0.463, 0.105, 0.0052, 0.0014),
    (0.646, 0.097, 0.0081, 0.0011), (0.653, 0.100, 0.0030, 0.0015),
    (0.790, 0.145, 0.0017, 0.0067), (0.942, 0.165, 0.0031, 0.0017),
)


def _enamel(size, panel, *, service_wear=False):
    seeds = {"body": 1100, "roof": 112051, "upper": 0x103D}
    u, v, rng = _surface_grid(size, seeds[panel])
    x_grid = u * 2.75 if service_wear and panel == "body" else u
    cloud = _noise(x_grid, v, rng, ((4, 0.6), (14, 0.45), (66, 0.18)))
    grain = rng.normal(0, 1, size=u.shape).astype(np.float32)
    if panel == "roof":
        filth = np.maximum.reduce((1 - u, u, v, 1 - v))
        dirt = np.clip((filth - 0.89) * 3, 0, 0.4) * np.clip(0.50 + cloud, 0, 1)
        dirt += 0.14 * _brush(u, v, 0.16, 0.31, 0.16, 0.45, 0.08)
        dust_color = np.array((157, 111, 43), dtype=np.float32)
        pigment = np.array((242, 176, 14), dtype=np.float32)
        marks = 0.28 * _brush(u, v, 0.725, 0.178, 0.023, 0.0020, 0.09)
        marks += 0.24 * _brush(u, v, 0.221, 0.837, 0.011, 0.0023)
        roughness = 0.32 + cloud * 0.040 + dirt * 0.31
    elif panel == "upper":
        dust_color = np.array((78, 73, 66), dtype=np.float32)
        pigment = np.array((22, 24, 25), dtype=np.float32)
        dirt = 0.12 * _brush(u, v, 0.09, 0.51, 0.049, 0.245, -0.04)
        dirt += 0.09 * _brush(u, v, 0.74, 0.89, 0.248, 0.033, -0.31)
        dirt *= np.clip(0.78 + cloud, 0.22, 1)
        marks = 0.34 * _brush(u, v, 0.30, 0.67, 0.038, 0.0017, 0.16)
        marks += 0.22 * _brush(u, v, 0.35, 0.666, 0.016, 0.0021, 0.21)
        roughness = 0.265 + cloud * 0.046 + dirt * 0.42
    else:
        dirt = np.clip(1 - (v / 0.32), 0, 1) ** 2 * (0.24 + 0.24 * cloud)
        for x, y, width, height, opacity in _ROAD_DEPOSITS:
            dirt += opacity * _brush(u, v, x, y, width, height) * np.clip(0.58 + 0.65 * cloud, 0.22, 0.86)
        for x, y, width, height, slant, opacity in _RAIN_DRIPS:
            dirt += opacity * _brush(u, v, x, y, width, height, slant) * (0.82 + 0.24 * cloud)
        dirt = np.clip(dirt, 0, 0.64)
        pigment = np.array((22, 24, 25), dtype=np.float32)
        dust_color = np.array((93, 80, 64), dtype=np.float32)
        marks = sum(0.48 * _brush(u, v, x, y, width, height, -0.16) for x, y, width, height in _SILL_NICKS)
        roughness = 0.265 + cloud * 0.055 + dirt * 0.52

    if service_wear and panel == "body":
        grit = np.clip((grain-1.05)*.13,0,.22)*np.clip(1-v/.26,0,1)
        dirt = np.clip(dirt + grit + .1 * _brush(u,v,.78,.068,.12,.052),0,.75)
        roughness += .28*grit
        marks += .30 * _brush(u,v,.595,.103,.005,.0011,.14)
    finish = pigment + (dust_color - pigment) * dirt[:, :, None]
    finish += (4.0 * cloud + 0.55 * grain + 21.0 * marks)[:, :, None]
    roughness += 0.25 * marks + 0.011 * grain
    height = (0.028 if service_wear else 0.085) * cloud + 0.014 * grain + 0.050 * marks
    return finish, roughness, np.zeros_like(u), height, (dirt, marks)


def _interior_or_rubber(size, family, seed):
    u, v, rng = _surface_grid(size, seed)
    mottling = _noise(u, v, rng, ((8, 0.55), (28, 0.37), (101, 0.22)))
    grain = rng.normal(0, 1, size=u.shape).astype(np.float32)
    if family == "rubber":
        baseline = np.array((39, 37, 34), dtype=np.float32)
        body = 5 * mottling + 1.1 * grain + 1.2 * np.sin(160 * np.pi * u) * np.cos(8 * np.pi * v)
        roughness = 0.79 + 0.062 * mottling + 0.019 * grain
        height = 0.12 * mottling + 0.024 * grain
    elif family == "vinyl":
        baseline = np.array((77, 66, 56), dtype=np.float32)
        pebble = np.sin(248 * np.pi * u + 3.4 * mottling) * np.sin(228 * np.pi * v + 3.0 * mottling)
        body = 8 * mottling + 3.2 * pebble + 1.1 * grain
        roughness = 0.52 + 0.060 * mottling + 0.048 * pebble
        height = 0.09 * mottling + 0.066 * pebble + 0.010 * grain
    else:
        baseline = np.array((73, 74, 71), dtype=np.float32)
        rib = np.cos(168 * np.pi * u) * np.cos(148 * np.pi * v)
        body = 6 * mottling + 3.0 * rib + 0.8 * grain
        roughness = 0.80 + 0.053 * mottling + 0.038 * rib
        height = 0.11 * mottling + 0.059 * rib + 0.012 * grain
    return baseline + body[:, :, None], roughness, np.zeros_like(u), height


def _to_bytes(values):
    return np.clip(values + 0.5, 0, 255).astype(np.uint8)


def _save_texture_set(directory, name, base, roughness, metal, height):
    paths = tuple(directory / f"{name}_{kind}.png" for kind in ("basecolor", "mr", "normal"))
    _write_png(paths[0], _to_bytes(base))
    _write_png(paths[1], _to_bytes(255 * np.stack((np.ones_like(roughness), roughness, metal), axis=-1)))
    dy, dx = np.gradient(height)
    # PNG rows increase downwards. Positive tangent green points toward +V.
    normal = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    _write_png(paths[2], _to_bytes(127.5 * (normal + 1)))
    return paths


def _srgb_channel(value):
    value /= 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _material(name, color, roughness, metallic=0, coat=0, alpha=1, emission=0, texture_set=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*map(_srgb_channel, color), alpha)
    mat.roughness = roughness
    mat.metallic = metallic
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Alpha"].default_value = alpha
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = 0.22
    if emission:
        shader.inputs["Emission Color"].default_value = mat.diffuse_color
        shader.inputs["Emission Strength"].default_value = emission
    if not texture_set:
        return mat

    def bitmap(path, color_space, label, y):
        node = nodes.new("ShaderNodeTexImage")
        node.label = label
        node.location = (-660, y)
        node.image = bpy.data.images.load(str(path), check_existing=True)
        node.image.colorspace_settings.name = color_space
        return node

    base = bitmap(texture_set[0], "sRGB", "Painted color", 300)
    packed = bitmap(texture_set[1], "Non-Color", "G roughness / B metallic", 0)
    detail = bitmap(texture_set[2], "Non-Color", "OpenGL tangent normal", -300)
    split = nodes.new("ShaderNodeSeparateColor")
    split.mode = "RGB"
    split.location = (-330, 30)
    tangent = nodes.new("ShaderNodeNormalMap")
    tangent.location = (-330, -260)
    links.new(base.outputs["Color"], shader.inputs["Base Color"])
    links.new(packed.outputs["Color"], split.inputs["Color"])
    links.new(split.outputs["Green"], shader.inputs["Roughness"])
    links.new(split.outputs["Blue"], shader.inputs["Metallic"])
    links.new(detail.outputs["Color"], tangent.inputs["Color"])
    links.new(tangent.outputs["Normal"], shader.inputs["Normal"])
    return mat


def build_surfaces(out_dir, *, service_wear=False):
    """Write the taxi's paint, fabric, rubber and normal maps and bind them."""
    directory = Path(out_dir).resolve() / "textures"
    directory.mkdir(parents=True, exist_ok=True)
    body = _enamel(1024, "body", service_wear=service_wear)
    roof = _enamel(1024, "roof", service_wear=service_wear)
    upper = _enamel(1024, "upper", service_wear=service_wear)
    black = _save_texture_set(directory, "01_black_enamel", *body[:4])
    yellow = _save_texture_set(directory, "02_yellow_enamel", *roof[:4])
    rubber = _save_texture_set(directory, "03_rubber", *_interior_or_rubber(512, "rubber", 1964))
    vinyl = _save_texture_set(directory, "04_vinyl", *_interior_or_rubber(512, "vinyl", 1972))
    woven = _save_texture_set(directory, "05_woven_liner", *_interior_or_rubber(512, "woven", 1984))
    black_upper = _save_texture_set(directory, "06_upper_enamel", *upper[:4])
    for name, (dirt, marks) in (("black", body[4]), ("yellow", roof[4])):
        # An editable source aid: R weathering layout, G brush marks, B spare.
        mask = np.stack((np.clip(dirt, 0, 1), np.clip(marks, 0, 1), np.zeros_like(dirt)), axis=-1)
        _write_png(directory / f"{name}_brush_layout.png", _to_bytes(255 * mask))

    return {
        "paint": _material("Exterior | weathered black enamel", (22, 24, 25), 0.265, coat=0.29, texture_set=black),
        "paint_top": _material("Exterior | upper black enamel", (22, 24, 25), 0.265, coat=0.29, texture_set=black_upper),
        "roof_yellow": _material("Exterior | taxi yellow enamel", (242, 176, 14), 0.32, coat=0.24, texture_set=yellow),
        "tire": _material("Tires | road-worn sidewall rubber", (39, 37, 34), 0.79, texture_set=rubber),
        "tread": _material("Tires | tread rubber", (39, 37, 34), 0.79, texture_set=rubber),
        "cloth": _material("Cabin | tobacco pebble vinyl", (77, 66, 56), 0.52, texture_set=vinyl),
        "liner": _material("Cabin | woven headliner", (73, 74, 71), 0.80, texture_set=woven),
        "floor": _material("Cabin | charcoal mat", (39, 37, 34), 0.79, texture_set=rubber),
        "plastic": _material("Cabin | molded bakelite", (40, 38, 36), 0.43),
        "chrome": _material("Brightwork | polished chrome", (197, 200, 201), 0.22, metallic=0.93),
        "trim": _material("Trim | charcoal molded rubber", (32, 32, 30), 0.66),
        "bumper": _material("Bumpers | aged chrome plating", (176, 181, 184), 0.31, metallic=0.88),
        "glass": _material("Glazing | slightly cool safety glass", (95, 120, 128), 0.16, alpha=0.20),
        "glass_edge": _material("Glazing | dark window seals", (29, 30, 29), 0.68),
        "lamp": _material("Lamps | pale fluted lens", (222, 217, 196), 0.20, metallic=0.20),
        "headlamp_glow": _material("Lamps | warm marker", (242, 230, 189), 0.19, emission=0.18),
        "amber": _material("Lamps | amber indicator lens", (215, 113, 17), 0.25, coat=0.25),
        "red": _material("Lamps | ruby rear lens", (152, 24, 17), 0.25, coat=0.25),
    }
