"""Build original modular Bandra traffic signal assets in metre scale.

Run with Blender in background mode. Blender +Y is the lens-facing direction.
The glTF exporter converts this to -Z with +Y up.
"""

import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mumbai_street_furniture_surfaces import apply_weathering, project_weather_uv


ROOT = Path(__file__).resolve().parents[2]
ASSET_ID = "mumbai-traffic-signal-v001"
OUTPUT = ROOT / "assets" / "generated" / ASSET_ID
RADIUS = 0.150
LENS_DEPTH = 0.125
ASPECTS = (
    ("Red", 0.365, (1.0, 0.055, 0.024)),
    ("Amber", 0.0, (1.0, 0.39, 0.022)),
    ("Green", -0.365, (0.033, 0.86, 0.235)),
)
ROAD_SOCKET = (0.25, 0.0, 2.88)
MAST_SOCKET = (3.23, 0.0, 5.89)
LENS_POSITIONS = {name: (0.0, LENS_DEPTH, height) for name, height, _ in ASPECTS}
REFERENCES = (
    "User-supplied Google Street View at 115 Hill Road and 98 Hill Road, February 2026",
    "Project Street View sv01-st-peters-from-hill-road-junction.png, February 2026",
    "https://portal.mcgm.gov.in/irj/go/km/docs/documents/Unified%20Schedule%20of%20Rates/Road%20and%20Traffic/Traffic%20-ATC%20Specification%2020.06.2018.pdf#page=36",
    "https://portal.mcgm.gov.in/irj/go/km/docs/documents/Unified%20Schedule%20of%20Rates/Road%20and%20Traffic/Traffic%20USOR%202023.pdf#page=9",
)


def finish(name, color, roughness, metal=0.0, *, weather=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    if weather:
        apply_weathering(mat, weather, color, roughness, metal)
    return mat


def prepare_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def mesh(name, vertices, faces, material, *, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    if smooth:
        for polygon in data.polygons:
            polygon.use_smooth = True
    return obj


def box(name, position, size, material, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=position)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        mod = obj.modifiers.new("Molded radius", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.harden_normals = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        normals = obj.modifiers.new("Weighted surface normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=normals.name)
    return obj


def tube(name, start, end, radius, material, *, far_radius=None, sides=20):
    a, b = Vector(start), Vector(end)
    axis = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=radius,
                                   radius2=radius if far_radius is None else far_radius,
                                   depth=axis.length, location=(a + b) * 0.5)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = axis.to_track_quat("Z", "Y")
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return obj


def combine(name, parts):
    # Joins preserve material slots and normals. The first part establishes a stable active object.
    prepare_active(parts[0])
    for obj in parts[1:]:
        obj.select_set(True)
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj = bpy.context.object
    obj.name = name
    obj.data.name = name
    project_weather_uv(obj.data)
    return obj


def optical_shell(name, at, material, *, hood=False):
    count = 44 if hood else 56
    first, last = (-2.19, 2.19) if hood else (-math.pi, math.pi)
    angles = [first + (last - first) * index / count for index in range(count + 1)]
    vertices, faces = [], []
    sections = ((0.154, 0.113), (0.171, 0.110), (0.175, 0.148), (0.153, 0.147))
    for angle in angles:
        shadow = max(0.0, (math.cos(angle) + 0.56) / 1.56) ** 0.82
        shape = ((0.167, 0.144), (0.172, 0.144), (0.176, 0.155 + 0.201 * shadow),
                 (0.172, 0.164 + 0.207 * shadow), (0.166, 0.161 + 0.211 * shadow),
                 (0.161, 0.150 + 0.200 * shadow)) if hood else sections
        for radius, depth in shape:
            vertices.append((math.sin(angle) * radius, depth, at + math.cos(angle) * radius))
    ring = len(shape)
    for row in range(count):
        for edge in range(ring):
            next_edge = (edge + 1) % ring
            faces.append((row * ring + edge, (row + 1) * ring + edge,
                          (row + 1) * ring + next_edge, row * ring + next_edge))
    if hood:
        faces.extend((tuple(reversed(range(ring))), tuple(range(count * ring, (count + 1) * ring))))
    return mesh(name, vertices, faces, material, smooth=True)


def build_head(materials):
    shell, rubber, zinc, fastener = (materials[key] for key in ("shell", "rubber", "zinc", "fastener"))
    parts = [
        box("Molded back housing", (0, -0.013, 0), (0.422, 0.231, 1.139), shell, 0.025),
        box("Back cover seam", (0, -0.132, 0), (0.386, 0.018, 1.082), rubber, 0.016),
        box("Backplate", (0, -0.151, 0), (0.357, 0.030, 1.048), shell, 0.014),
        box("Mount rail", (0, -0.187, 0), (0.137, 0.048, 0.822), zinc, 0.007),
    ]
    for name, height, _ in ASPECTS:
        parts.append(box(f"{name} module lip", (0, 0.105, height), (0.371, 0.029, 0.355),
                         rubber, 0.014))
        parts.append(optical_shell(f"{name} bezel", height, shell))
        parts.append(optical_shell(f"{name} deep visor", height, shell, hood=True))
        for side in (-1, 1):
            parts.append(tube(f"{name} side latch", (side * 0.202, 0.008, height - 0.108),
                              (side * 0.220, 0.008, height - 0.108), 0.015, fastener, sides=8))
    for sign in (-1, 1):
        at = sign * 0.365
        parts.append(box("Steel mount jaw", (0, -0.218, at), (0.181, 0.083, 0.070), zinc, 0.006))
        for x in (-0.061, 0.061):
            parts.append(tube("Clamp hex bolt", (x, -0.258, at), (x, -0.268, at),
                              0.012, fastener, sides=6))
    for x in (-0.180, 0.180):
        for at in (-0.522, 0.522):
            parts.append(tube("Service-cover fixing", (x, -0.165, at), (x, -0.178, at),
                              0.009, fastener, sides=8))
    return combine("Signal_Head", parts)


def optic_texture(name, color, *, arrow=False):
    size = 128
    pitch = 0.058
    pixels = []
    for row in range(size):
        v = (row + 0.5) / size - 0.5
        lane = round(v / (pitch * 0.88))
        dy = v - lane * pitch * 0.88
        for col in range(size):
            u = (col + 0.5) / size - 0.5
            offset = 0.5 * pitch * (lane % 2)
            dx = (u - offset + pitch / 2) % pitch - pitch / 2
            gleam = max(0.0, 1.0 - math.hypot(dx, dy) / 0.020)
            if arrow:
                # Drivers ahead of the lens see local +X on their left.
                across = -u
                arrowhead = -0.34 <= across <= -0.02 and abs(v) <= (across + 0.34) * 0.8
                stem = -0.06 <= across <= 0.31 and abs(v) <= 0.072
                gleam *= arrowhead or stem
            attenuation = 0.67 + 0.33 * max(0.0, 1.0 - 2.0 * math.hypot(u, v))
            gain = 0.035 + 0.795 * (gleam ** 0.76) * attenuation
            pixels.extend((gain * color[0], gain * color[1], gain * color[2], 1.0))
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    img.pixels.foreach_set(pixels)
    img.pack()
    return img


def build_lens(name, color, *, arrow=False):
    # Convex glazing and UVs share a pivot at the rim's center. All three optics can be swapped.
    rings, sides = 7, 48
    verts = [(0.0, 0.021, 0.0)]
    for ring in range(1, rings + 1):
        fraction = ring / rings
        depth = 0.021 * (1.0 - fraction ** 2)
        for index in range(sides):
            a = index * math.tau / sides
            verts.append((RADIUS * fraction * math.cos(a), depth, RADIUS * fraction * math.sin(a)))
    faces = [(0, 1 + (index + 1) % sides, index + 1) for index in range(sides)]
    for ring in range(rings - 1):
        inner = 1 + ring * sides
        outer = inner + sides
        for index in range(sides):
            ahead = (index + 1) % sides
            faces.append((inner + index, inner + ahead, outer + ahead, outer + index))
    mat = finish(f"Aspect_{name}", tuple(0.024 + value * 0.052 for value in color), 0.24)
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    image_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    image_node.image = optic_texture(f"LED_Matrix_{name}", color, arrow=arrow)
    mat.node_tree.links.new(image_node.outputs["Color"], shader.inputs["Base Color"])
    mat.node_tree.links.new(image_node.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = 0.0
    obj = mesh(f"Signal_Lens_{name}", verts, faces, mat, smooth=True)
    uv = obj.data.uv_layers.new(name="Optics")
    for loop in obj.data.loops:
        x, _, z = verts[loop.vertex_index]
        uv.data[loop.index].uv = (0.5 + x / (2 * RADIUS), 0.5 + z / (2 * RADIUS))
    return obj


def footing(parts, materials, *, square):
    deck, zinc, fastener = (materials[key] for key in ("concrete", "zinc", "fastener"))
    parts.append(box("Concrete pole sleeve", (0, 0, 0.055), (0.39, 0.39, 0.11), deck, 0.019))
    parts.append(box("Base plate", (0, 0, 0.126), (0.31, 0.31, 0.032), zinc, 0.006))
    for x in (-0.116, 0.116):
        for y in (-0.116, 0.116):
            parts.append(tube("Anchor nut", (x, y, 0.136), (x, y, 0.161), 0.019, fastener, sides=6))
    parts.append(box("Pole service cover", (0, 0.082 if square else 0.067, 0.458),
                     (0.106, 0.029, 0.230), zinc, 0.009))


def build_roadside(materials):
    zinc, fastener, band = (materials[key] for key in ("zinc", "fastener", "weathered_band"))
    parts = [
        tube("Tapered roadside pole", (0, 0, 0.13), (0, 0, 3.51), 0.074, zinc, far_radius=0.054),
        tube("Rounded top cap", (0, 0, 3.495), (0, 0, 3.537), 0.056, fastener, far_radius=0.050),
        box("Post side cleat", (0.146, -0.224, 2.88), (0.302, 0.087, 0.052), zinc, 0.007),
        box("Post cleat bracket", (0.0, -0.119, 2.88), (0.095, 0.245, 0.073), zinc, 0.008),
        box("Head back rail", (0.25, -0.227, 2.88), (0.067, 0.072, 0.778), zinc, 0.008),
    ]
    for at in (0.57, 0.85):
        parts.append(tube("Aged ochre paint band", (0, 0, at), (0, 0, at + 0.12), 0.073, band,
                          far_radius=0.072))
    footing(parts, materials, square=False)
    return combine("Signal_Pole_Roadside", parts)


def build_cantilever(materials):
    paint, zinc, fastener = (materials[key] for key in ("mast_paint", "zinc", "fastener"))
    parts = [
        box("Rectangular pole shaft", (0, 0, 3.336), (0.158, 0.158, 6.448), paint, 0.015),
        box("Mast cap", (0, 0, 6.592), (0.174, 0.174, 0.036), paint, 0.007),
        box("Mast joint enclosure", (0.056, -0.11, 6.360), (0.344, 0.268, 0.394), paint, 0.015),
        box("Cantilever arm", (1.725, -0.10, 6.424), (3.286, 0.129, 0.151), paint, 0.010),
        box("Arm end cap", (3.375, -0.10, 6.424), (0.033, 0.137, 0.159), fastener, 0.005),
        box("Head drop tube", (3.230, -0.228, 6.014), (0.064, 0.080, 0.620), paint, 0.008),
        box("Head drop hanger", (3.230, -0.162, 6.369), (0.218, 0.192, 0.102), zinc, 0.008),
        tube("Root brace", (0.06, -0.12, 5.71), (0.85, -0.118, 6.37), 0.024, zinc, sides=12),
    ]
    for at in (6.222, 6.498):
        for x in (-0.020, 0.194):
            parts.append(tube("Joint-cover fastener", (x, 0.021, at), (x, 0.038, at),
                              0.012, fastener, sides=6))
    footing(parts, materials, square=True)
    return combine("Signal_Pole_Cantilever", parts)


def move_to(objects, collection):
    for obj in objects:
        for owner in list(obj.users_collection):
            owner.objects.unlink(obj)
        collection.objects.link(obj)


def export(name, objects):
    path = OUTPUT / f"{name}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True, export_extras=True,
                              export_materials="EXPORT", export_animations=False)
    return path


def assembled(name, pole, head, optics, socket):
    group = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(group)
    instances = []
    for obj in (pole, head, *optics):
        instance = obj.copy()
        group.objects.link(instance)
        instances.append(instance)
    mast, housing, *lenses = instances
    mast.name = name + "_Pole"
    housing.name = name + "_Head"
    housing.location = socket
    for color, instance in zip(LENS_POSITIONS, lenses):
        instance.name = name + "_Lens_" + color
        instance.location = Vector(socket) + Vector(LENS_POSITIONS[color])
        instance["aspect"] = color.lower()
    lenses[0].data = lenses[0].data.copy()
    lit = lenses[0].data.materials[0].copy()
    lit.name = "Aspect_Red_Preview_On"
    lenses[0].data.materials[0] = lit
    shader = next(node for node in lit.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Emission Strength"].default_value = 3.5
    return group, instances


def game_axes(vector):
    x, forward, up = vector
    return [x, up, -forward]


def receipt(path):
    with path.open("rb") as stream:
        header = stream.read(12)
        assert header[:4] == b"glTF", path
        length, kind = struct.unpack("<II", stream.read(8))
        assert kind == 0x4E4F534A, path
        glb = json.loads(stream.read(length))
        stream.seek(0)
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "sha256": checksum,
        "nodes": [entry.get("name", "") for entry in glb["nodes"]],
        "triangles": sum(glb["accessors"][primitive["indices"]]["count"] // 3
                         for item in glb["meshes"] for primitive in item["primitives"]),
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    materials = {
        "shell": finish("Black_UV_Stable_Polymer", (0.031, 0.035, 0.038), 0.62, weather="polymer"),
        "rubber": finish("Seal_Rubber", (0.014, 0.015, 0.015), 0.87),
        "zinc": finish("Warm_Weathered_Galvanized_Steel", (0.27, 0.25, 0.205), 0.69, 0.42, weather="zinc"),
        "fastener": finish("Machine_Hardware", (0.13, 0.145, 0.150), 0.52, 0.62),
        "mast_paint": finish("Anthracite_Mast_Paint", (0.115, 0.127, 0.139), 0.63, 0.26, weather="paint"),
        "concrete": finish("Weathered_Concrete_Footing", (0.297, 0.267, 0.221), 0.92, weather="concrete"),
        "weathered_band": finish("Dull_Ochre_Pole_Paint", (0.41, 0.309, 0.146), 0.67, weather="paint"),
    }
    roadside = build_roadside(materials)
    cantilever = build_cantilever(materials)
    head = build_head(materials)
    optics = [build_lens(name, color) for name, _, color in ASPECTS]
    arrow = build_lens("Green_Left", ASPECTS[-1][2], arrow=True)
    standalone = {f"{ASSET_ID}-pole-roadside": roadside, f"{ASSET_ID}-pole-cantilever": cantilever,
                  f"{ASSET_ID}-head": head, f"{ASSET_ID}-lens-green-left": arrow}
    standalone.update({f"{ASSET_ID}-lens-{color.lower()}": obj for color, obj in zip(LENS_POSITIONS, optics)})
    paths = [export(name, [obj]) for name, obj in standalone.items()]
    _, roadside_parts = assembled("Bandra_Roadside", roadside, head, optics, ROAD_SOCKET)
    paths.append(export(ASSET_ID, roadside_parts))
    cantilever_group, mast_parts = assembled("Bandra_Cantilever", cantilever, head, optics, MAST_SOCKET)
    paths.append(export(f"{ASSET_ID}-cantilever", mast_parts))

    modules = bpy.data.collections.new("Unplaced reusable modules")
    bpy.context.scene.collection.children.link(modules)
    move_to(standalone.values(), modules)
    modules.hide_viewport = modules.hide_render = True
    cantilever_group.hide_viewport = cantilever_group.hide_render = True
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / f"{ASSET_ID}.blend"))

    result = {
        "asset": ASSET_ID,
        "units": "metres",
        "axes": {"up": "+Y", "lens_facing": "-Z", "arm": "+X"},
        "head_pivot": "housing center at amber lens height",
        "pole_pivot": "at ground level",
        "lens_pivot": "center of the glazing rim",
        "head_mounts": {"roadside": game_axes(ROAD_SOCKET), "cantilever": game_axes(MAST_SOCKET)},
        "lens_mounts_from_head": {color.lower(): game_axes(vector) for color, vector in LENS_POSITIONS.items()},
        "signal_order": ["red", "amber", "green"],
        "signal_sync": "One active aspect in ordinary gameplay. Hold all signal optics off when unpowered.",
        "preview": "The assembled GLBs show red active. Standalone optic meshes are unlit for native material control.",
        "source": "tools/modeling/mumbai_traffic_signal.py",
        "surface_source": "tools/modeling/mumbai_street_furniture_surfaces.py",
        "references": list(REFERENCES),
        "exports": [receipt(path) for path in paths],
    }
    (OUTPUT / f"{ASSET_ID}-receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("TRAFFIC_SIGNAL_READY", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
