"""Prepare the CC0 Mint compact hatchback for the Ranwar ambient traffic rig."""

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bmesh
import bpy
from mathutils import Matrix, Vector


ID = "MintTealHatchback"
SOURCE = "https://mint.gg/free-3d-models/teal-compact-hatchback"
HUBS_M = ((1.084, -0.647, 0.307), (1.084, 0.647, 0.307),
          (-1.285, -0.647, 0.307), (-1.285, 0.647, 0.307))
RADIUS_M = 0.307
FLOOR_OFFSET = 0.824
WHEEL_GROUPS_EXPECTED = 4
FONT = {
    "M": (17, 27, 21, 21, 17, 17, 17), "H": (17, 17, 17, 31, 17, 17, 17),
    "D": (30, 17, 17, 17, 17, 17, 30), "K": (17, 18, 20, 24, 20, 18, 17),
    "0": (14, 17, 19, 21, 25, 17, 14), "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 2, 4, 8, 31), "4": (2, 6, 10, 18, 31, 2, 2),
    "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14), " ": (0,) * 7,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_bytes(archive):
    with ZipFile(archive) as zipped:
        candidates = [name for name in zipped.namelist()
                      if "mint-teal-compact-hatchback" in PurePosixPath(name).parts
                      and PurePosixPath(name).name == "teal-compact-hatchback.glb"]
        require(len(candidates) == 1, "Expected one supplied Mint Teal Compact Hatchback GLB")
        contents = zipped.read(candidates[0])
    magic, version, length, json_length, kind = struct.unpack_from("<4sIII4s", contents)
    require((magic, version, length, kind) == (b"glTF", 2, len(contents), b"JSON"), "Invalid source GLB")
    gltf = json.loads(contents[20:20 + json_length])
    require(not any("uri" in item for item in gltf.get("buffers", []) + gltf.get("images", [])),
            "The GLB must contain its own geometry and textures")
    return candidates[0], contents


def select(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def mesh_object(name, vertices, faces, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if material:
        mesh.materials.append(material)
    return obj


def triangles(mesh):
    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


def mesh_islands(mesh):
    parents = list(range(len(mesh.vertices)))
    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    coordinates = {}
    for vert in mesh.vertices:
        key = tuple(round(axis, 5) for axis in vert.co)
        if key in coordinates:
            parents[root(vert.index)] = root(coordinates[key])
        else:
            coordinates[key] = vert.index
    for edge in mesh.edges:
        a, b = edge.vertices
        parents[root(a)] = root(b)
    groups = {}
    for vert in mesh.vertices:
        groups.setdefault(root(vert.index), []).append(vert.index)
    return sorted(groups.values(), key=len, reverse=True)


def import_shell(contents):
    with TemporaryDirectory(prefix="mint-teal-source-") as temporary:
        source = Path(temporary) / "mint-teal-source.glb"
        source.write_bytes(contents)
        bpy.ops.import_scene.gltf(filepath=str(source))
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    require(len(objects) == 1, "Expected the supplied Mint vehicle's fused mesh")
    body = objects[0]
    source_triangles = triangles(body.data)
    islands = mesh_islands(body.data)
    require(len(islands) == WHEEL_GROUPS_EXPECTED + 1, "Expected one shell island plus four source wheels")
    keep = set(islands[0])
    clean = bmesh.new()
    clean.from_mesh(body.data)
    bmesh.ops.delete(clean, geom=[v for v in clean.verts if v.index not in keep], context="VERTS")
    clean.to_mesh(body.data)
    clean.free()
    body.data.transform(Matrix(((0.0, -2.0, 0.0, 0.0), (1.84, 0.0, 0.0, 0.0),
                                (0.0, 0.0, 1.98, FLOOR_OFFSET), (0.0, 0.0, 0.0, 1.0))))
    body.data.update()
    bpy.context.view_layer.update()
    require(len(body.data.materials) == 1 and body.data.uv_layers.active is not None,
            "Removed wheels must leave the source shell UV atlas intact")
    material = body.data.materials[0]
    material.name = f"{ID}_Shell"
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            node.image.name = f"{ID}_{node.image.name}"
    return body, source_triangles


def principled(name, color, roughness, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    material.diffuse_color = (*color, 1.0)
    return material, shader


def generated_texture(name, width, height, pixels, *, data=False):
    image = bpy.data.images.new(name, width=width, height=height, alpha=False, is_data=data)
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    return image


def texture_node(material, image):
    texture = material.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    return texture


def plate_material(prefix=ID, text="MH 02 DK 1847"):
    material, shader = principled(f"{prefix}_Plate", (0.88, 0.88, 0.84), 0.43)
    width, height = 256, 64
    ink = (0.018, 0.023, 0.025, 1.0)
    paper = (0.88, 0.88, 0.84, 1.0)
    pixels = list(paper) * width * height
    def draw(x, y, color):
        start = (y * width + x) * 4
        pixels[start:start + 4] = color

    for y in range(3, height - 3):
        for x in range(3, width - 3):
            if min(x, y, width - 1 - x, height - 1 - y) < 5:
                draw(x, y, ink)
    sx, sy = 3, 5
    left = (width - (len(text) * 6 - 1) * sx) // 2
    bottom = (height - 7 * sy) // 2
    for glyph, char in enumerate(text):
        for row, mask in enumerate(FONT[char]):
            for col in range(5):
                if mask & 1 << (4 - col):
                    for y in range(bottom + (6 - row) * sy, bottom + (7 - row) * sy):
                        for x in range(left + (glyph * 6 + col) * sx, left + (glyph * 6 + col + 1) * sx):
                            draw(x, y, ink)
    texture = texture_node(material, generated_texture(f"{prefix}_Registration", width, height, pixels))
    material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    return material


def projected_part(body, name, yz, faces, uv, material, offset):
    vertices = []
    for y, z in yz:
        found, point, normal, index = body.ray_cast(Vector((-2.3, y, z)), Vector((1, 0, 0)))
        require(found and point.x < -1.38, f"{name} was not projected onto the rear skin at {(y, z)}")
        point.x -= offset
        vertices.append(point)
    facing_faces = []
    for face in faces:
        a, b, c = (vertices[i] for i in face[:3])
        facing_faces.append(tuple(reversed(face)) if (b - a).cross(c - a).x > 0 else face)
    obj = mesh_object(name, vertices, facing_faces, material)
    texture = obj.data.uv_layers.new(name="UVMap")
    for loop in obj.data.loops:
        texture.data[loop.index].uv = uv[loop.vertex_index]
    return obj


def rear_details(body):
    lens, shader = principled(f"{ID}_RearLamp", (0.23, 0.008, 0.012), 0.29)
    shader.inputs["Emission Color"].default_value = (0.33, 0.013, 0.018, 1.0)
    shader.inputs["Emission Strength"].default_value = 0.15
    reverse, _ = principled(f"{ID}_ReverseLens", (0.52, 0.46, 0.39), 0.31)
    details = []
    # The four stations wrap the original rear shoulder and follow its wedge-shaped lamp recess.
    sections = ((0.48, 0.870, 0.915), (0.54, 0.842, 0.943),
                (0.60, 0.837, 0.951), (0.654, 0.861, 0.921))
    for side in (-1, 1):
        yz = [(y * side, height) for y, bottom, top in sections for height in (bottom, top)]
        faces = [(i, i + 2, i + 3, i + 1) for i in range(0, len(yz) - 2, 2)]
        details.append(projected_part(body, "Tail lamp", yz, faces, ((0.5, 0.5),) * len(yz), lens, 0.004))
        yz = [(y * side, height) for y, bottom, top in sections[1:3] for height in (bottom + 0.012, bottom + 0.022)]
        details.append(projected_part(body, "Reverse lens", yz, [(0, 2, 3, 1)], ((0.5, 0.5),) * 4, reverse, 0.006))

    plate_yz = [(y, z) for y in (0.205, 0.0, -0.205) for z in (0.770, 0.858)]
    plate_uv = [(u, v) for u in (0.0, 0.5, 1.0) for v in (0.0, 1.0)]
    details.append(projected_part(body, "Registration plate", plate_yz, [(0, 2, 3, 1), (2, 4, 5, 3)],
                                  plate_uv, plate_material(), 0.007))
    return details


def wheel_material():
    material, shader = principled(f"{ID}_WheelFinish", (0.33, 0.35, 0.38), 0.4)
    swatches = [
        ((0.018, 0.020, 0.024), 0.76, 0.0),
        ((0.32, 0.35, 0.39), 0.31, 0.84),
        ((0.037, 0.048, 0.056), 0.52, 0.22),
        ((0.15, 0.18, 0.21), 0.37, 0.53),
    ]
    tint = [channel for tint, _, _ in swatches for _ in range(8) for channel in (*tint, 1.0)]
    orm = [channel for _, rough, metal in swatches for _ in range(8) for channel in (1.0, rough, metal, 1.0)]
    color = texture_node(material, generated_texture(f"{ID}_WheelColor", 32, 4, tint * 4))
    surface = texture_node(material, generated_texture(f"{ID}_WheelSurface", 32, 4, orm * 4, data=True))
    channels = material.node_tree.nodes.new("ShaderNodeSeparateColor")
    links = material.node_tree.links
    links.new(color.outputs["Color"], shader.inputs["Base Color"])
    links.new(surface.outputs["Color"], channels.inputs["Color"])
    links.new(channels.outputs["Green"], shader.inputs["Roughness"])
    links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
    return material


def build_wheel(material, steps):
    vertices, faces, swatch_by_face, smooth = [], [], [], []
    def face(points, swatch, smoothed=False):
        faces.append(points)
        swatch_by_face.append(swatch)
        smooth.append(smoothed)

    def barrel(profile, swatch, *, closed=False):
        start = len(vertices)
        for y, radius in profile:
            for i in range(steps):
                angle = math.tau * i / steps
                vertices.append((radius * math.cos(angle), y, radius * math.sin(angle)))
        for ring in range(len(profile) if closed else len(profile) - 1):
            low, high = start + ring * steps, start + ((ring + 1) % len(profile)) * steps
            for i in range(steps):
                j = (i + 1) % steps
                face((low + i, low + j, high + j, high + i), swatch, True)

    barrel(((-0.091, 0.203), (-0.094, 0.264), (-0.072, 0.295), (-0.042, RADIUS_M),
            (0.042, RADIUS_M), (0.075, 0.295), (0.092, 0.261), (0.095, 0.199)), 0, closed=True)
    barrel(((-0.077, 0.202), (0.093, 0.205), (0.099, 0.196), (0.080, 0.187)), 1)
    barrel(((0.042, 0.020), (0.044, 0.166)), 2)
    barrel(((0.078, 0.057), (0.101, 0.051), (0.106, 0.001)), 3)

    for spoke in range(5):
        start = len(vertices)
        angle = spoke * math.tau / 5
        for y in (0.060, 0.097):
            for r, swing in ((0.044, -0.21), (0.187, -0.090), (0.187, 0.060), (0.044, 0.31)):
                vertices.append((r * math.cos(angle + swing), y, r * math.sin(angle + swing)))
        face(tuple(start + i for i in (3, 2, 1, 0)), 3)
        face(tuple(start + i for i in (4, 5, 6, 7)), 1)
        for i in range(4):
            j = (i + 1) % 4
            face((start + i, start + j, start + j + 4, start + i + 4), 3)
    obj = mesh_object(f"{ID}Wheel", vertices, faces, material)
    mesh = obj.data
    uv = mesh.uv_layers.new(name="UVMap")
    for polygon, swatch, smoothed in zip(mesh.polygons, swatch_by_face, smooth):
        polygon.use_smooth = smoothed
        for loop in polygon.loop_indices:
            uv.data[loop].uv = ((swatch + 0.5) / 4, 0.5)
    editor = bmesh.new()
    editor.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(editor, faces=editor.faces[:])
    editor.to_mesh(mesh)
    editor.free()
    return obj


def decimated_shell(body, budget):
    reduced = body.copy()
    reduced.data = body.data.copy()
    bpy.context.scene.collection.objects.link(reduced)
    select(reduced)
    modifier = reduced.modifiers.new("Ambient traffic shell reduction", "DECIMATE")
    modifier.ratio = budget / triangles(reduced.data)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return reduced


def combine_body(shell, details):
    select(shell)
    for source in details:
        copy = source.copy()
        copy.data = source.data.copy()
        bpy.context.scene.collection.objects.link(copy)
        copy.select_set(True)
    bpy.ops.object.join()
    return shell


def export(obj, output):
    select(obj)
    obj.name = obj.data.name = output.stem
    bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB", use_selection=True,
                              export_animations=False, export_skins=False, export_yup=True)
    bounds = [list(round(extreme(v.co[i] for v in obj.data.vertices), 5) for i in range(3))
              for extreme in (min, max)]
    return {"file": output.name, "triangles": triangles(obj.data), "materials": len(obj.data.materials),
            "bounds_m_blender": bounds, "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}


def build(archive, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    output.mkdir(parents=True, exist_ok=True)
    member, contents = source_bytes(archive)
    shell, source_triangles = import_shell(contents)
    details = rear_details(shell)
    finish = wheel_material()
    stages = []
    for level, (budget, wheel_segments) in enumerate(((8050, 28), (3950, 20), (1850, 12))):
        suffix = f"_LOD{level}" if level else ""
        body = combine_body(decimated_shell(shell, budget), details)
        wheel = build_wheel(finish, wheel_segments)
        body_entry = export(body, output / f"{ID}Body{suffix}.glb")
        wheel_entry = export(wheel, output / f"{ID}Wheel{suffix}.glb")
        require(body_entry["triangles"] + 4 * wheel_entry["triangles"] <= (11800, 6600, 3750)[level],
                f"LOD{level} exceeded the full vehicle triangle budget")
        require(abs(wheel_entry["bounds_m_blender"][0][2] + RADIUS_M) < 1e-6,
                f"LOD{level} wheel does not meet road contact")
        stages.append({"level": level, "body": body_entry, "wheel": wheel_entry,
                       "vehicle_triangles": body_entry["triangles"] + 4 * wheel_entry["triangles"]})
        bpy.data.objects.remove(body, do_unlink=True)
        bpy.data.objects.remove(wheel, do_unlink=True)
    record = {
        "schema": 1, "asset": ID, "license": "CC0-1.0", "source_url": SOURCE, "archive_member": member,
        "source_sha256": hashlib.sha256(contents).hexdigest(), "source_triangles": source_triangles,
        "source_wheel_islands_removed": WHEEL_GROUPS_EXPECTED,
        "dimensions_m": [3.798, 1.686, 1.471],
        "axes_unreal": "X forward, Y right, Z up. Body pivot at road. Wheel spin about Y.",
        "wheel_radius_cm": RADIUS_M * 100,
        "hubs_cm": {label: [round(axis * 100.0, 3) for axis in hub] for label, hub in zip(
            ("front_left", "front_right", "rear_left", "rear_right"), HUBS_M)},
        "lods": stages,
    }
    (output / "traffic-rig.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    build(args.archive.resolve(strict=True), args.output.resolve())
