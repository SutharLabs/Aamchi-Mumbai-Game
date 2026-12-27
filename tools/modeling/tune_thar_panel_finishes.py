"""Bake matching red exterior paint onto the 2020 Thar while retaining the badge artwork."""

import argparse
from io import BytesIO
import json
import struct
import sys
from pathlib import Path


PAINTED = frozenset(
    f"aiStandardSurface{slot}SG" for slot in (1, 2, 3, 4, 21, 33, 43, 44)
)
PAINT_FACTOR = (.65, .70, .83, 1)
PAINT_RGB = (190, 34, 34)
PAINT_METAL = .08
PAINT_ROUGHNESS = .30
PAINT_SPECULAR = .65
COAT_TEXTURE = "Thar_Red_Rage_Coat"
# The two source atlases also carry the period THAR and 4x4 badges. Keep their
# antialiased artwork while padding the rest of each atlas with the body color.
BADGES = {
    "aiStandardSurface2SG": (786, 760, 859, 804),
    "aiStandardSurface43SG": (59, 194, 91, 216),
}
ROOF = "aiStandardSurface25SG"
WEATHERSEAL = "aiStandardSurface34SG"
UNPAINTED = {
    "aiStandardSurface6SG": ((.006, .0065, .0075), .78),  # Bumper corner cladding
    "aiStandardSurface7SG": ((.0065, .007, .008), .74),  # Front and rear wheel arches
    ROOF: ((.005, .0053, .006), .82),  # Removable black hardtop
    WEATHERSEAL: ((.0055, .006, .0065), .84),  # Door, rear glass and windscreen rubber
}


def coat_texture(scene, binary, material_name=None, source_index=None):
    from PIL import Image

    label = COAT_TEXTURE if material_name is None else f"{COAT_TEXTURE}_{material_name}"
    for index, texture in enumerate(scene["textures"]):
        if scene["images"][texture["source"]].get("name") == label:
            return index

    if material_name is None:
        coat = Image.new("RGB", (4, 4), PAINT_RGB)
    else:
        source = scene["images"][scene["textures"][source_index]["source"]]
        view = scene["bufferViews"][source["bufferView"]]
        offset = view.get("byteOffset", 0)
        with Image.open(BytesIO(binary[offset:offset + view["byteLength"]])) as original:
            if original.size != (1024, 1024):
                raise ValueError(f"Unexpected badge atlas dimensions on {material_name}: {original.size}")
            coat = Image.new("RGB", original.size, PAINT_RGB)
            bounds = BADGES[material_name]
            coat.paste(original.crop(bounds).convert("RGB"), bounds[:2])
    encoded = BytesIO()
    coat.save(encoded, format="PNG", optimize=True)
    data = encoded.getvalue()
    binary.extend(bytes(-len(binary) % 4))
    views = scene["bufferViews"]
    images = scene["images"]
    textures = scene["textures"]
    views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
    images.append({"name": label, "bufferView": len(views) - 1, "mimeType": "image/png"})
    textures.append({"source": len(images) - 1})
    binary.extend(data)
    return len(textures) - 1


def apply_finishes(scene, binary):
    materials = scene["materials"]
    articulated = bool(scene.get("animations"))
    # The static Godot assembly duplicates some slot labels on independent
    # wheel meshes. Select the body only when present as a separate assembly node.
    body = next((node for node in scene["nodes"] if node.get("name") == "Body_Geometry"), None)
    eligible = ({primitive["material"] for primitive in scene["meshes"][body["mesh"]]["primitives"]}
                if body is not None else range(len(materials)))
    expected = (PAINTED | UNPAINTED.keys()) - ({ROOF} if articulated else set())
    found = {materials[index].get("name") for index in eligible}
    missing = expected - found
    if missing:
        raise ValueError(f"Missing original Thar material identifiers: {sorted(missing)}")
    changed = []
    for index in sorted(eligible):
        material = materials[index]
        name = material["name"]
        if name in PAINTED:
            pbr = material["pbrMetallicRoughness"]
            # Black atlas gutters tint smaller mips differently on each panel.
            # Use the same coat everywhere, with separate maps only where a badge is baked.
            if name in BADGES:
                texture = coat_texture(scene, binary, name, pbr["baseColorTexture"]["index"])
            else:
                texture = coat_texture(scene, binary)
                material.pop("normalTexture", None)
            pbr["baseColorTexture"] = {"index": texture}
            pbr.pop("metallicRoughnessTexture", None)
            pbr["baseColorFactor"] = PAINT_FACTOR
            pbr["metallicFactor"] = PAINT_METAL
            pbr["roughnessFactor"] = PAINT_ROUGHNESS
            material["extensions"]["KHR_materials_specular"] = {"specularFactor": PAINT_SPECULAR}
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
    original_size = scene["buffers"][0]["byteLength"]
    binary = bytearray(tail[8:8 + original_size])
    changed = apply_finishes(scene, binary)
    scene["buffers"][0]["byteLength"] = len(binary)
    binary.extend(bytes(-len(binary) % 4))
    metadata = json.dumps(scene, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    metadata += b" " * (-len(metadata) % 4)
    header = struct.pack("<4s3I4s", b"glTF", 2, 28 + len(metadata) + len(binary), len(metadata), b"JSON")
    with output.open("xb") as target:
        target.write(header)
        target.write(metadata)
        target.write(struct.pack("<I4s", len(binary), b"BIN\x00"))
        target.write(binary)
    for index, name in changed:
        print(f"Material {index:>2} {name}")
    print(f"Preserved {original_size:,} bytes of geometry, original textures and animation data.")


def apply_to_blender(materials):
    """Apply the same values to the editable workshop model."""
    import bpy
    import numpy as np

    def blender_coat(name, original):
        label = f"{COAT_TEXTURE}_{name}" if name in BADGES else COAT_TEXTURE
        existing = bpy.data.images.get(label)
        if existing is not None:
            return existing
        width, height = original.size if name in BADGES else (4, 4)
        pixels = np.empty((height, width, 4), dtype=np.float32)
        pixels[:, :] = [*(value / 255 for value in PAINT_RGB), 1.0]
        if name in BADGES:
            if (width, height) != (1024, 1024):
                raise ValueError(f"Unexpected badge atlas dimensions on {name}: {(width, height)}")
            source = np.empty(pixels.size, dtype=np.float32)
            original.pixels.foreach_get(source)
            x0, y0, x1, y1 = BADGES[name]
            region = np.s_[height - y1:height - y0, x0:x1, :3]
            pixels[region] = source.reshape(pixels.shape)[region]
        image = bpy.data.images.new(label, width=width, height=height)
        image.pixels.foreach_set(pixels.reshape(-1))
        image.pack()
        return image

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

        def multiply(socket, label, multiplier):
            if label in graph.nodes:
                return
            if not socket.is_linked:
                socket.default_value *= multiplier
                return
            previous = socket.links[0].from_socket
            node = graph.nodes.new("ShaderNodeMath")
            node.name = label
            node.location = (surface.location.x - 150, surface.location.y - 160)
            node.operation = "MULTIPLY"
            node.inputs[1].default_value = multiplier
            graph.links.new(previous, node.inputs[0])
            graph.links.new(node.outputs[0], socket)

        if name in PAINTED:
            texture = graph.nodes.get("Thar matched coat texture")
            if texture is None:
                old_tint = graph.nodes.get("Thar paint tint")
                original = old_tint.inputs[1].links[0].from_node if old_tint else inputs["Base Color"].links[0].from_node
                texture = graph.nodes.new("ShaderNodeTexImage")
                texture.name = "Thar matched coat texture"
                texture.location = (surface.location.x - 450, surface.location.y)
                texture.image = blender_coat(name, original.image)
                tint = old_tint or graph.nodes.new("ShaderNodeMixRGB")
                tint.name = "Thar paint tint"
                tint.blend_type = "MULTIPLY"
                tint.location = (surface.location.x - 225, surface.location.y)
                tint.inputs[0].default_value = 1.0
                tint.inputs[2].default_value = PAINT_FACTOR
                graph.links.new(texture.outputs["Color"], tint.inputs[1])
                graph.links.new(tint.outputs[0], inputs["Base Color"])
            set_value(inputs["Metallic"], PAINT_METAL)
            set_value(inputs["Roughness"], PAINT_ROUGHNESS)
            set_value(inputs["Specular IOR Level"], .5 * PAINT_SPECULAR)
            if name not in BADGES:
                set_value(inputs["Normal"], (0, 0, 0))
        elif name in UNPAINTED:
            rgb, roughness = UNPAINTED[name]
            material.diffuse_color = (*rgb, 1)
            set_value(inputs["Base Color"], (*rgb, 1))
            set_value(inputs["Metallic"], 0)
            set_value(inputs["Roughness"], roughness)
            set_value(inputs["Specular IOR Level"], .5 * .38)
        else:
            multiply(inputs["Metallic"], "Thar front bumper response", .05)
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

