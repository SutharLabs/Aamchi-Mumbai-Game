"""Adjust the 2020 Thar's exterior finishes, keeping GLB geometry and textures byte-identical."""

import argparse
import json
import struct
import sys
from pathlib import Path


PAINTED = frozenset(
    f"aiStandardSurface{slot}SG" for slot in (1, 2, 3, 4, 21, 33, 43, 44)
)
PAINT_FACTOR = (.65, .70, .83, 1)
PAINT_METAL = .08
PAINT_ROUGHNESS = .30
PAINT_SPECULAR = .65
ROOF = "aiStandardSurface25SG"
WEATHERSEAL = "aiStandardSurface34SG"
UNPAINTED = {
    "aiStandardSurface6SG": ((.006, .0065, .0075), .78),  # Bumper corner cladding
    "aiStandardSurface7SG": ((.0065, .007, .008), .74),  # Front and rear wheel arches
    ROOF: ((.005, .0053, .006), .82),  # Removable black hardtop
    WEATHERSEAL: ((.0055, .006, .0065), .84),  # Door, rear glass and windscreen rubber
}


def apply_finishes(materials, articulated):
    expected = (PAINTED | UNPAINTED.keys()) - ({ROOF} if articulated else set())
    found = {material.get("name") for material in materials}
    missing = expected - found
    if missing:
        raise ValueError(f"Missing original Thar material identifiers: {sorted(missing)}")
    changed = []
    for index, material in enumerate(materials):
        name = material["name"]
        if name in PAINTED:
            pbr = material["pbrMetallicRoughness"]
            # The packed map used 100% metal across the red painted islands.
            # Preserve coverage, lettering, albedo and normals across panels.
            pbr["baseColorFactor"] = PAINT_FACTOR
            pbr["metallicFactor"] = PAINT_METAL
            pbr["roughnessFactor"] = PAINT_ROUGHNESS
            specular = material["extensions"]["KHR_materials_specular"]
            specular["specularFactor"] = PAINT_SPECULAR
        elif name in UNPAINTED:
            rgb, roughness = UNPAINTED[name]
            pbr = material["pbrMetallicRoughness"]
            # These source maps were solid black albedo. Use a charcoal finish
            # appropriate for molded trim and leave their embedded maps available.
            pbr.pop("baseColorTexture", None)
            pbr.pop("metallicRoughnessTexture", None)
            pbr.update(baseColorFactor=[*rgb, 1], metallicFactor=0, roughnessFactor=roughness)
            extensions = material.get("extensions", {})
            extensions["KHR_materials_specular"] = {"specularFactor": .38}
            material["extensions"] = extensions
        elif name == "aiStandardSurface5SG":
            # Retain the two-tone front bumper map beside the black end caps.
            pbr = material["pbrMetallicRoughness"]
            pbr["metallicFactor"] = .05
            pbr["roughnessFactor"] = .69
        else:
            continue
        changed.append((index, name))
    return changed


def patch_glb(source, output):
    data = source.read_bytes()
    if len(data) < 28:
        raise ValueError(f"Truncated GLB: {source}")
    magic, version, size, length, kind = struct.unpack_from("<4s3I4s", data)
    if (magic, version, size, kind) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError(f"Unrecognized GLB: {source}")
    end = 20 + length
    tail = data[end:]
    if len(tail) < 8 or struct.unpack_from("<I4s", tail) != (len(tail) - 8, b"BIN\x00"):
        raise ValueError("Expected one existing binary payload.")
    scene = json.loads(data[20:end])
    changed = apply_finishes(scene["materials"], bool(scene.get("animations")))
    metadata = json.dumps(scene, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    metadata += b" " * (-len(metadata) % 4)
    header = struct.pack("<4s3I4s", b"glTF", 2, 20 + len(metadata) + len(tail), len(metadata), b"JSON")
    with output.open("xb") as target:
        target.write(header)
        target.write(metadata)
        target.write(tail)
    for index, name in changed:
        print(f"Material {index:>2} {name}")
    print(f"Preserved {len(tail) - 8:,} bytes of geometry, embedded images and animation data.")


def apply_to_blender(materials):
    """Apply the same values to the editable workshop model."""
    for material in materials:
        name = material.name
        if name not in PAINTED and name not in UNPAINTED and name != "aiStandardSurface5SG":
            continue
        graph = material.node_tree
        surface = next(node for node in graph.nodes if node.type == "BSDF_PRINCIPLED")
        inputs = surface.inputs

        def set_value(socket, value):
            for link in tuple(socket.links):
                graph.links.remove(link)
            socket.default_value = value

        def multiply(socket, label, operation, multiplier):
            if label in graph.nodes:
                return
            if not socket.is_linked:
                if operation == "ShaderNodeMixRGB":
                    socket.default_value = tuple(a * b for a, b in zip(socket.default_value, multiplier))
                else:
                    socket.default_value *= multiplier
                return
            previous = socket.links[0].from_socket
            node = graph.nodes.new(operation)
            node.name = label
            node.location = (surface.location.x - 150, surface.location.y - 160)
            if operation == "ShaderNodeMixRGB":
                node.blend_type = "MULTIPLY"
                node.inputs[0].default_value = 1
                node.inputs[2].default_value = multiplier
                input_socket = node.inputs[1]
            else:
                node.operation = "MULTIPLY"
                node.inputs[1].default_value = multiplier
                input_socket = node.inputs[0]
            graph.links.new(previous, input_socket)
            graph.links.new(node.outputs[0], socket)

        if name in PAINTED:
            multiply(inputs["Base Color"], "Thar paint tint", "ShaderNodeMixRGB", PAINT_FACTOR)
            multiply(inputs["Metallic"], "Thar paint flake response", "ShaderNodeMath", PAINT_METAL)
            set_value(inputs["Roughness"], PAINT_ROUGHNESS)
            set_value(inputs["Specular IOR Level"], .5 * PAINT_SPECULAR)
        elif name in UNPAINTED:
            rgb, roughness = UNPAINTED[name]
            material.diffuse_color = (*rgb, 1)
            set_value(inputs["Base Color"], (*rgb, 1))
            set_value(inputs["Metallic"], 0)
            set_value(inputs["Roughness"], roughness)
            set_value(inputs["Specular IOR Level"], .5 * .38)
        else:
            multiply(inputs["Metallic"], "Thar front bumper response", "ShaderNodeMath", .05)
            set_value(inputs["Roughness"], .69)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--blend", action="store_true", help="Update an editable source scene from Blender.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    if not args.blend:
        patch_glb(args.source, args.output)
        return
    import bpy
    if args.output.exists():
        raise FileExistsError(args.output)
    bpy.ops.wm.open_mainfile(filepath=str(args.source.resolve(strict=True)))
    apply_to_blender(bpy.data.materials)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()

