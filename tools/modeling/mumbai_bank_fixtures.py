"""Generate the original Mumbai bank ATM and centered roller shutter in Blender."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector


ROOT = Path(__file__).resolve().parents[2]
DESTINATION = ROOT / "assets/generated/mumbai-bank-fixtures-v001"
ASSET_ID = "mumbai-bank-fixtures-v001"


def finish(name, rgb, roughness, metal=0.0, emit=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*rgb, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = material.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    if emit:
        shader.inputs["Emission Color"].default_value = (*rgb, 1.0)
        shader.inputs["Emission Strength"].default_value = emit
    return material


class FixtureMesh:
    """Accumulate compact authored parts in one static mesh with named finishes."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.materials = {}
        self.face_material = []

    def add(self, vertices, faces, finish):
        offset = len(self.vertices)
        self.vertices.extend(vertices)
        self.faces.extend(tuple(offset + i for i in face) for face in faces)
        slot = self.materials.setdefault(finish, len(self.materials))
        self.face_material.extend([slot] * len(faces))

    def box(self, x, y, z, size, finish, bevel=0.004, *, pitch=0.0, steps=2):
        """Place a box in Blender metres, with +Y facing the person at the ATM."""
        body = bmesh.new()
        try:
            bmesh.ops.create_cube(body, size=1.0)
            for vertex in body.verts:
                vertex.co = Vector(component * extent for component, extent in zip(vertex.co, size, strict=True))
            if bevel:
                radius = min(bevel, min(size) * 0.45)
                bmesh.ops.bevel(body, geom=list(body.edges), offset=radius, segments=steps,
                                affect="EDGES", profile=0.5, clamp_overlap=True)
            body.normal_update()
            body.verts.index_update()
            body.verts.ensure_lookup_table()
            rotate = Matrix.Rotation(pitch, 3, "X")
            center = Vector((x, y, z))
            vertices = [tuple(rotate @ vertex.co + center) for vertex in body.verts]
            faces = [tuple(vertex.index for vertex in face.verts) for face in body.faces]
            self.add(vertices, faces, finish)
        finally:
            body.free()

    def button(self, x, y, z, radius, length, finish, *, segments=12):
        """A shallow round fixture along the front-facing Y axis."""
        vertices = []
        for depth in (y - length * 0.5, y + length * 0.5):
            vertices.extend((x + radius * math.sin(i * math.tau / segments), depth,
                             z + radius * math.cos(i * math.tau / segments)) for i in range(segments))
        faces = [tuple(reversed(range(segments))), tuple(range(segments, segments * 2))]
        faces.extend((i, (i + 1) % segments, (i + 1) % segments + segments,
                      i + segments) for i in range(segments))
        self.add(vertices, faces, finish)

    def profile(self, half_width, outline_yz, finish):
        """Extrude the curved cross-section of a shutter slat across its width."""
        section = len(outline_yz)
        vertices = [(width, y, z) for width in (-half_width, half_width) for y, z in outline_yz]
        faces = [tuple(range(section)), tuple(reversed(range(section, section * 2)))]
        faces.extend((i + section, (i + 1) % section + section, (i + 1) % section,
                      i) for i in range(section))
        self.add(vertices, faces, finish)

    def object(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for material in self.materials:
            mesh.materials.append(material)
        for polygon, slot in zip(mesh.polygons, self.face_material, strict=True):
            polygon.material_index = slot
        if mesh.validate(verbose=False):
            raise ValueError(f"Invalid mesh geometry in {name}")
        # The authored controls use Y as depth. The shipped fixtures follow
        # the project Interchange contract of glTF +X forward, +Y up.
        mesh.transform(Matrix.Rotation(-math.pi * 0.5, 4, "Z"))
        mesh.update()
        model = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(model)
        return model


DIGIT_SEGMENTS = ("abcdef", "bc", "abdeg", "abcdg", "bcfg", "acdfg", "acdefg", "abc", "abcdefg", "abcdfg")
SEGMENT_LAYOUT = {
    "a": (0.0, 0.0036, 0.0058, 0.0011), "b": (0.0032, 0.0019, 0.0011, 0.0030),
    "c": (0.0032, -0.0019, 0.0011, 0.0030), "d": (0.0, -0.0036, 0.0058, 0.0011),
    "e": (-0.0032, -0.0019, 0.0011, 0.0030), "f": (-0.0032, 0.0019, 0.0011, 0.0030),
    "g": (0.0, 0.0, 0.0058, 0.0011),
}


def keypad(mesh, bezels, keys, ink, controls):
    tilt = math.radians(-13)
    plane = Matrix.Rotation(tilt, 3, "X")
    deck = Vector((-0.026, 0.221, 1.073))

    def box_at(x, travel, rise, width, depth, height, material, bevel):
        pos = deck + plane @ Vector((x, travel, rise))
        mesh.box(*pos, (width, depth, height), material, bevel, pitch=tilt)

    box_at(0.0, 0.0, 0.002, 0.299, 0.206, 0.024, bezels, 0.009)
    for row, labels in enumerate((("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("", "0", ""))):
        travel = (row - 1.5) * 0.045
        for column, label in enumerate(labels):
            x = (column - 1.48) * 0.05
            box_at(x, travel, 0.019, 0.041, 0.035, 0.013, keys, 0.004)
            for segment in DIGIT_SEGMENTS[int(label)] if label else ():
                dx, dy, width, depth = SEGMENT_LAYOUT[segment]
                box_at(x + dx, travel + dy, 0.026, width, depth, 0.0012, ink, 0.0)
    for row, color in enumerate(controls):
        box_at(0.102, (row - 1.5) * 0.045, 0.019, 0.052, 0.035, 0.013, color, 0.005)
    # Tactile pip on five and raised divider before the action keys.
    box_at(-0.024, -0.023, 0.027, 0.0038, 0.0038, 0.0025, ink, 0.001)
    box_at(0.060, 0.0, 0.019, 0.008, 0.165, 0.014, bezels, 0.002)


def atm_model():
    shell = finish("atm_enamel", (0.195, 0.239, 0.259), 0.41, 0.28)
    satin = finish("atm_satin_alloy", (0.405, 0.465, 0.491), 0.36, 0.70)
    trim = finish("atm_charcoal", (0.034, 0.046, 0.056), 0.43, 0.22)
    rubber = finish("atm_recess", (0.013, 0.018, 0.021), 0.75)
    header = finish("atm_header", (0.035, 0.115, 0.148), 0.38, 0.12)
    bezel = finish("atm_bezel", (0.079, 0.108, 0.120), 0.40, 0.25)
    screen = finish("atm_screen", (0.018, 0.053, 0.072), 0.31, 0.15, 0.36)
    ui = finish("atm_screen_graphics", (0.075, 0.275, 0.337), 0.34, 0.05, 0.42)
    lamp = finish("atm_reader_light", (0.031, 0.45, 0.26), 0.36, 0.15, 0.75)
    keycap = finish("atm_keycap", (0.58, 0.63, 0.64), 0.39, 0.62)
    ink = finish("atm_key_ink", (0.025, 0.031, 0.034), 0.51)
    actions = [finish(name, color, 0.43, 0.10) for name, color in (
        ("atm_key_cancel", (0.57, 0.043, 0.043)),
        ("atm_key_clear", (0.68, 0.39, 0.055)),
        ("atm_key_enter", (0.055, 0.38, 0.16)),
        ("atm_key_aux", (0.23, 0.26, 0.27)),
    )]
    mesh = FixtureMesh()
    # Rear spine, plinth, access covers and service seams.
    mesh.box(0, -0.02, 0.050, (0.716, 0.620, 0.100), trim, 0.011, steps=3)
    mesh.box(0, -0.02, 0.461, (0.730, 0.620, 0.756), shell, 0.021, steps=4)
    mesh.box(0, -0.025, 1.432, (0.730, 0.610, 0.496), shell, 0.022, steps=4)
    # Leave room for all four keypad rows below the screen overhang.
    mesh.box(0, -0.111, 0.948, (0.730, 0.438, 0.508), shell, 0.020, steps=4)
    mesh.box(0, 0.291, 0.417, (0.646, 0.033, 0.603), bezel, 0.012, steps=3)
    mesh.box(0, 0.310, 0.388, (0.613, 0.018, 0.520), shell, 0.015, steps=3)
    mesh.box(0, 0.317, 0.107, (0.675, 0.017, 0.047), trim, 0.006)
    mesh.box(0, -0.324, 0.546, (0.540, 0.012, 0.624), bezel, 0.013)
    for side in (-1, 1):
        mesh.box(side * 0.338, 0.20, 0.465, (0.024, 0.203, 0.690), satin, 0.006)
        for index in range(8):
            mesh.box(side * 0.364, -0.158, 0.271 + 0.018 * index, (0.002, 0.144, 0.006), trim, 0.0008)
        for height in (0.190, 0.588):
            mesh.button(side * 0.280, 0.321, height, 0.0050, 0.002, satin)
    mesh.button(0.238, 0.320, 0.392, 0.020, 0.009, satin, segments=18)
    mesh.box(0.238, 0.326, 0.392, (0.011, 0.002, 0.002), rubber, 0.0005)

    # Hood, blank swappable header, recessed glass and its function buttons.
    mesh.box(0, 0.280, 1.574, (0.681, 0.087, 0.179), trim, 0.014, steps=3)
    mesh.box(0, 0.314, 1.580, (0.634, 0.030, 0.146), header, 0.012, steps=3)
    mesh.box(0, 0.285, 1.657, (0.637, 0.084, 0.018), satin, 0.006)
    mesh.box(0, 0.257, 1.315, (0.608, 0.123, 0.349), trim, 0.019, steps=4)
    mesh.box(0, 0.318, 1.322, (0.460, 0.015, 0.286), bezel, 0.012, steps=3)
    mesh.box(0, 0.326, 1.324, (0.407, 0.004, 0.241), screen, 0.008)
    mesh.box(0, 0.329, 1.402, (0.351, 0.001, 0.012), ui, 0.0004)
    for index, width in enumerate((0.112, 0.074, 0.095)):
        mesh.box(-0.170 + width / 2, 0.329, 1.343 - index * 0.023, (width, 0.001, 0.004), ui, 0.0003)
    for side in (-1, 1):
        mesh.box(side * 0.279, 0.316, 1.322, (0.043, 0.020, 0.235), bezel, 0.006)
        for index in range(4):
            mesh.box(side * 0.279, 0.328, 1.246 + index * 0.047, (0.027, 0.004, 0.021), satin, 0.0018)
    mesh.button(0.272, 0.328, 1.484, 0.008, 0.004, rubber)

    # Lower control shelf with molded privacy wings and separate card reader.
    mesh.box(0, 0.202, 1.022, (0.690, 0.223, 0.102), bezel, 0.016, steps=4, pitch=math.radians(-13))
    for side in (-1, 1):
        mesh.box(side * 0.326, 0.187, 1.102, (0.071, 0.144, 0.176), shell, 0.012, steps=3)
        mesh.box(side * 0.214, 0.244, 1.093, (0.020, 0.129, 0.058), trim, 0.007, pitch=math.radians(-8))
    keypad(mesh, trim, keycap, ink, actions)
    mesh.box(0.263, 0.257, 1.069, (0.115, 0.119, 0.067), satin, 0.012, steps=3)
    mesh.box(0.263, 0.317, 1.068, (0.095, 0.015, 0.046), trim, 0.007)
    mesh.box(0.263, 0.326, 1.068, (0.076, 0.005, 0.011), rubber, 0.001)
    mesh.box(0.263, 0.326, 1.085, (0.055, 0.004, 0.004), lamp, 0.001)

    # Receipt mouth and cash pocket. Recess backing is inset behind the outer lip.
    mesh.box(0, 0.294, 0.944, (0.317, 0.057, 0.058), trim, 0.012, steps=3)
    mesh.box(0, 0.324, 0.944, (0.239, 0.009, 0.010), rubber, 0.001)
    for side in (-1, 1):
        mesh.box(side * 0.209, 0.306, 0.809, (0.067, 0.040, 0.169), satin, 0.009)
    mesh.box(0, 0.303, 0.883, (0.401, 0.046, 0.035), satin, 0.008)
    mesh.box(0, 0.296, 0.744, (0.411, 0.068, 0.042), satin, 0.008)
    mesh.box(0, 0.289, 0.802, (0.350, 0.013, 0.075), rubber, 0.007)
    mesh.box(0, 0.304, 0.776, (0.334, 0.044, 0.018), trim, 0.003)
    mesh.box(0, 0.299, 0.841, (0.330, 0.013, 0.017), bezel, 0.003)
    return mesh.object("MumbaiAtm")


def shutter_model():
    galvanized = finish("shutter_galvanized", (0.400, 0.432, 0.456), 0.43, 0.76)
    brushed = finish("shutter_brushed", (0.359, 0.391, 0.418), 0.52, 0.73)
    rail = finish("shutter_end_rail", (0.208, 0.240, 0.260), 0.43, 0.73)
    seal = finish("shutter_bottom_seal", (0.041, 0.048, 0.050), 0.75)
    lock = finish("shutter_lock", (0.448, 0.485, 0.502), 0.35, 0.80)
    mesh = FixtureMesh()
    count = 34
    low = -1.120
    pitch = (1.200 - low) / count
    for row in range(count):
        start = low + row * pitch
        # Joined ribbon with a rounded raised seam and a concealed rear interlock.
        section = [(-0.022, 0.0), (-0.022, 1.0), (0.001, 1.0), (0.008, 0.97),
                   (0.013, 0.87), (0.016, 0.72), (0.016, 0.34), (0.023, 0.26),
                   (0.027, 0.13), (0.024, 0.06), (0.018, 0.0)]
        mesh.profile(0.883, [(y, start + z * pitch) for y, z in section],
                     brushed if row % 9 in (1, 6) else galvanized)
    for side in (-1, 1):
        mesh.box(side * 0.889, -0.002, 0.023, (0.022, 0.054, 2.354), rail, 0.004)
        mesh.box(side * 0.732, 0.022, -1.151, (0.134, 0.017, 0.050), rail, 0.005)
    mesh.box(0, 0.0, -1.155, (1.794, 0.064, 0.074), rail, 0.008, steps=3)
    mesh.box(0, 0.0, -1.193, (1.788, 0.047, 0.014), seal, 0.003)
    mesh.box(0, 0.028, -1.155, (0.234, 0.012, 0.049), lock, 0.005)
    mesh.button(0, 0.034, -1.155, 0.016, 0.006, rail, segments=16)
    mesh.box(0, 0.038, -1.155, (0.0115, 0.002, 0.0027), seal, 0.0005)
    for side in (-1, 1):
        mesh.button(side * 0.090, 0.036, -1.155, 0.0045, 0.003, rail)
    return mesh.object("MumbaiBankShutter")


def export_model(model, directory):
    bpy.ops.object.select_all(action="DESELECT")
    model.select_set(True)
    bpy.context.view_layer.objects.active = model
    path = directory / (model.name + ".glb")
    result = bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                                       export_yup=True, export_animations=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"GLB export failed for {model.name}")
    payload = path.read_bytes()
    ident, version, length, size, kind = struct.unpack_from("<4sIII4s", payload)
    if (ident, version, length, kind) != (b"glTF", 2, len(payload), b"JSON"):
        raise ValueError(f"Invalid GLB header for {model.name}")
    document = json.loads(payload[20:20 + size])
    if len(document["nodes"]) != 1 or len(document["meshes"]) != 1:
        raise ValueError(f"{model.name} must export as one static mesh")
    node = document["nodes"][0]
    if any(key in node for key in ("translation", "rotation", "scale", "matrix")):
        raise ValueError(f"{model.name} origin or axes changed in export")
    prims = document["meshes"][node["mesh"]]["primitives"]
    accessors = document["accessors"]
    bounds = [(accessors[p["attributes"]["POSITION"]]["min"],
               accessors[p["attributes"]["POSITION"]]["max"]) for p in prims]
    lower = [min(box[0][i] for box in bounds) for i in range(3)]
    upper = [max(box[1][i] for box in bounds) for i in range(3)]
    to_cm = lambda p: [round(v * 100, 4) for v in p]
    native_min = to_cm((lower[0], lower[2], lower[1]))
    native_max = to_cm((upper[0], upper[2], upper[1]))
    sections = Counter()
    for primitive in prims:
        count = accessors[primitive["indices"]]["count"]
        if primitive.get("mode", 4) != 4 or count % 3:
            raise ValueError("Expected complete triangle primitives in GLB")
        section = document["materials"][primitive["material"]]["name"]
        sections[section] += count // 3
    if model.name == "MumbaiAtm":
        if native_min != [-33.0, -36.5, 0.0] or native_max != [33.0, 36.5, 168.0] \
                or sections["atm_header"] == 0:
            raise ValueError(f"ATM bounds/header do not match the actor: {native_min}, {native_max}")
        plate = next(p for p in prims if document["materials"][p["material"]]["name"] == "atm_header")
        plate_bounds = accessors[plate["attributes"]["POSITION"]]
        label_plane = round(100 * plate_bounds["max"][0], 3)
        label_center = round(50 * (plate_bounds["min"][1] + plate_bounds["max"][1]), 3)
        if (label_plane, label_center) != (32.9, 158.0):
            raise ValueError(f"ATM header does not match the label socket: {label_plane}, {label_center}")
    elif native_min[1:] != [-90.0, -120.0] or native_max[1:] != [90.0, 120.0]:
        raise ValueError(f"Shutter width, height or pivot changed: {native_min}, {native_max}")
    return {
        "file": path.name,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "native_bounds_cm": [native_min, native_max],
        "glb_bounds_m": [lower, upper],
        "triangles": sum(sections.values()),
        "material_sections": dict(sections),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DESTINATION)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    args.out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    models = (atm_model(), shutter_model())
    manifest = {
        "asset_id": ASSET_ID,
        "generator": "tools/modeling/mumbai_bank_fixtures.py",
        "provenance": "Original game meshes and materials with no third-party textures or bank marks.",
        "units": "metres",
        "axes": {"blender": {"forward": "+X", "up": "+Z"},
                 "glb": {"forward": "+X", "up": "+Y"},
                 "native_unreal": {"forward": "+X", "up": "+Z", "bounds_units": "centimetres"}},
        "atm": {"origin": "ground center", "label_native_cm": [34.3, 0.0, 158.0],
                "header_face_native_x_cm": 32.9, "header_material_slot": "atm_header"},
        "shutter": {"origin": "opening center", "face_width_height_cm": [180.0, 240.0]},
    }
    with TemporaryDirectory(prefix="bank-fixtures-", dir=args.out.parent) as temporary:
        stage = Path(temporary)
        manifest["models"] = {model.name: export_model(model, stage) for model in models}
        receipt = stage / "manifest.json"
        receipt.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for model in manifest["models"].values():
            (stage / model["file"]).replace(args.out / model["file"])
        receipt.replace(args.out / receipt.name)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
