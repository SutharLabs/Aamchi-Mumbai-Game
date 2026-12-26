"""Assemble verified, rigid GLB wheel parts without re-exporting their finishes."""

from hashlib import file_digest
import json
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile


PARTS = ("Body", "FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
TABLES = ("bufferViews", "accessors", "images", "samplers", "textures", "materials", "meshes", "nodes")


def read_glb(path):
    data = path.read_bytes()
    magic, version, total, json_size, chunk = struct.unpack_from("<4sIII4s", data)
    if (magic, version, total, chunk) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError(f"Expected a binary glTF 2.0 file: {path}")
    end = 20 + json_size
    bin_size, chunk = struct.unpack_from("<I4s", data, end)
    if chunk != b"BIN\0" or end + 8 + bin_size != total:
        raise ValueError(f"Expected one embedded glTF binary buffer: {path}")
    return json.loads(data[20:end]), data[end + 8:]


def part_receipt(path):
    gltf, _ = read_glb(path)
    triangles = sum(gltf["accessors"][prim["indices"]]["count"] // 3
                    for mesh in gltf["meshes"] for prim in mesh["primitives"])
    return {**receipt(path), "triangles": triangles}


def receipt(path):
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": digest}


def offset_field(record, field, amount):
    if field in record:
        record[field] += amount


def offset_material_textures(record, amount):
    for key, value in record.items():
        if isinstance(value, dict):
            if key.lower().endswith("texture") and "index" in value:
                value["index"] += amount
            else:
                offset_material_textures(value, amount)


def append_part(combined, payload, path, name, pivot):
    part, data = read_glb(path)
    if len(part["buffers"]) != 1 or any(part.get(key) for key in ("skins", "animations", "cameras")):
        raise ValueError(f"Expected rigid vehicle geometry in {path}.")
    offsets = {key: len(combined[key]) for key in TABLES}
    for row in part.get("bufferViews", []):
        row["byteOffset"] = row.get("byteOffset", 0) + len(payload)
    for key in ("accessors", "images"):
        for row in part.get(key, []):
            if row.get("uri") or row.get("sparse"):
                raise ValueError(f"Expected embedded, contiguous vehicle data in {path}.")
            offset_field(row, "bufferView", offsets["bufferViews"])
    for texture in part.get("textures", []):
        if "extensions" in texture:
            raise ValueError(f"Unsupported texture source extension in {path}.")
        offset_field(texture, "sampler", offsets["samplers"])
        offset_field(texture, "source", offsets["images"])
    for material in part.get("materials", []):
        offset_material_textures(material, offsets["textures"])
    for mesh in part["meshes"]:
        for primitive in mesh["primitives"]:
            for field in primitive["attributes"]:
                primitive["attributes"][field] += offsets["accessors"]
            offset_field(primitive, "indices", offsets["accessors"])
            offset_field(primitive, "material", offsets["materials"])
    for node in part["nodes"]:
        offset_field(node, "mesh", offsets["meshes"])
        if "children" in node:
            node["children"] = [index + offsets["nodes"] for index in node["children"]]
    for extension_key in ("extensionsUsed", "extensionsRequired"):
        if extension_key in part:
            combined[extension_key] = sorted(set(combined.get(extension_key, [])) | set(part[extension_key]))
    roots = [node + offsets["nodes"] for node in part["scenes"][part.get("scene", 0)]["nodes"]]
    if len(roots) == 1:
        part["nodes"][roots[0] - offsets["nodes"]]["name"] = name + "_Geometry"
    for key in TABLES:
        combined[key].extend(part.get(key, []))
    combined["scenes"][0]["nodes"].append(len(combined["nodes"]))
    combined["nodes"].append({"name": name, "translation": pivot, "children": roots})
    payload.extend(data)


def assemble(directory, manifest):
    combined = {"asset": {"version": "2.0", "generator": "Ranwar road vehicle assembly"},
                "scene": 0, "scenes": [{"nodes": []}], **{key: [] for key in TABLES}}
    payload = bytearray()
    for name in PARTS:
        part = manifest["parts"][name]
        source = directory / part["file"]
        if receipt(source)["sha256"] != part["sha256"]:
            raise ValueError(f"Vehicle part differs from its reviewed manifest: {source}")
        append_part(combined, payload, source, name, part["pivot_gltf_m"])
    combined = {key: value for key, value in combined.items() if value or key == "scene"}
    combined["buffers"] = [{"byteLength": len(payload)}]
    path = directory / "Vehicle.glb"
    write_glb(path, combined, payload)
    return receipt(path)


def write_glb(path, gltf, payload):
    content = json.dumps(gltf, ensure_ascii=True, separators=(",", ":")).encode()
    content += b" " * (-len(content) % 4)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(content) + len(payload), len(content), b"JSON"))
            stream.write(content)
            stream.write(struct.pack("<I4s", len(payload), b"BIN\0"))
            stream.write(payload)
            stream.close()
            temporary.replace(path)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)
