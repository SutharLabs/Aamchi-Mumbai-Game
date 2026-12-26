"""Decode embedded Tevy KTX2/Basis textures with Blender's Khronos DLL.

Run in Windows Python with Pillow installed. The donor mesh buffers, glTF
node hierarchy and transforms are retained unchanged in the output GLB.
"""

import argparse
import ctypes as ct
import io
import json
import os
from pathlib import Path, PurePosixPath
import struct
from zipfile import ZipFile

from PIL import Image


def load_ktx(blender_directory):
    with os.add_dll_directory(str(blender_directory)):
        ktx = ct.CDLL(str(blender_directory / "ktx.dll"))
    ptr = ct.c_void_p
    size = ct.c_size_t
    uint = ct.c_uint
    signatures = {
        "ktxTexture2_CreateFromMemory": (ct.c_int, [ptr, size, uint, ct.POINTER(ptr)]),
        "ktxTexture2_TranscodeBasis": (ct.c_int, [ptr, ct.c_int, uint]),
        "ktxTexture2_GetImageOffset": (ct.c_int, [ptr, uint, uint, uint, ct.POINTER(size)]),
        "ktxTexture_GetData": (ptr, [ptr]),
        "ktxTexture_GetDataSize": (size, [ptr]),
        "ktxTexture2_Destroy": (None, [ptr]),
        "ktxTexture2_NeedsTranscoding": (ct.c_bool, [ptr]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(ktx, name)
        function.restype = result
        function.argtypes = arguments
    return ktx


def check_ktx(status):
    if status:
        raise ValueError(f"KTX returned error {status}")


def png_from_ktx(ktx, source):
    if not source.startswith(b"\xabKTX 20\xbb\r\n\x1a\n"):
        raise ValueError("Expected a KTX 2 image")
    width, height = struct.unpack_from("<II", source, 20)
    if not 0 < width * height <= 16_777_216:
        raise ValueError(f"Unexpected image extent {width} × {height}")
    texture = ct.c_void_p()
    storage = ct.create_string_buffer(source)
    check_ktx(ktx.ktxTexture2_CreateFromMemory(storage, len(source), 1, ct.byref(texture)))
    try:
        if not ktx.ktxTexture2_NeedsTranscoding(texture):
            raise ValueError("Expected a Basis Universal image")
        check_ktx(ktx.ktxTexture2_TranscodeBasis(texture, 13, 0))
        offset = ct.c_size_t()
        check_ktx(ktx.ktxTexture2_GetImageOffset(texture, 0, 0, 0, ct.byref(offset)))
        pixels = width * height * 4
        base = ktx.ktxTexture_GetData(texture)
        if not base or offset.value + pixels > ktx.ktxTexture_GetDataSize(texture):
            raise ValueError("KTX image pixels fall outside decoded data")
        image = Image.frombytes("RGBA", (width, height), ct.string_at(base + offset.value, pixels))
        with io.BytesIO() as buffer:
            image.save(buffer, "PNG")
            return buffer.getvalue()
    finally:
        ktx.ktxTexture2_Destroy(texture)


def review_glb(ktx, source):
    magic, version, length, json_length, json_name = struct.unpack_from("<4sIII4s", source)
    if (magic, version, length, json_name) != (b"glTF", 2, len(source), b"JSON"):
        raise ValueError("Expected a complete glTF 2.0 binary")
    bin_header = 20 + json_length
    bin_length, bin_name = struct.unpack_from("<I4s", source, bin_header)
    if bin_name != b"BIN\x00" or bin_header + 8 + bin_length != len(source):
        raise ValueError("Unexpected binary buffer")
    doc = json.loads(source[20:bin_header])
    binary = bytearray(source[bin_header + 8:])
    image_ids = set()
    for texture in doc["textures"]:
        extensions = texture.get("extensions", {})
        basis = extensions.pop("KHR_texture_basisu", None)
        if basis is not None:
            texture["source"] = basis["source"]
            image_ids.add(basis["source"])
        if not extensions:
            texture.pop("extensions", None)
    if not image_ids:
        raise ValueError("Expected at least one Basis Universal image")
    for image_id in sorted(image_ids):
        image = doc["images"][image_id]
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        png = png_from_ktx(ktx, bytes(binary[start:start + view["byteLength"]]))
        image["bufferView"] = len(doc["bufferViews"])
        image["mimeType"] = "image/png"
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(png)})
        binary.extend(png)
        binary.extend(b"\x00" * (-len(binary) % 4))
    doc["buffers"][0]["byteLength"] = len(binary)
    for key in ("extensionsUsed", "extensionsRequired"):
        if "KHR_texture_basisu" in doc.get(key, []):
            doc[key].remove("KHR_texture_basisu")
    encoded = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(encoded) + len(binary), len(encoded), b"JSON")
    return header + encoded + struct.pack("<I4s", len(binary), b"BIN\x00") + binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("blender_shared", type=Path, help="Blender directory containing ktx.dll")
    parser.add_argument("model", help="Tevy archive folder name")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ktx = load_ktx(args.blender_shared)
    with ZipFile(args.archive) as archive:
        entries = [path for path in map(PurePosixPath, archive.namelist())
                   if path.name.endswith("-lod0.glb") and args.model in path.parts]
        if len(entries) != 1 or not args.model.startswith("tevy-"):
            raise ValueError(f"Expected one Tevy LOD0 GLB for {args.model}.")
        args.output.write_bytes(review_glb(ktx, archive.read(entries[0].as_posix())))
    print(f"Decoded {entries[0].name} to {args.output}")


if __name__ == "__main__":
    main()
