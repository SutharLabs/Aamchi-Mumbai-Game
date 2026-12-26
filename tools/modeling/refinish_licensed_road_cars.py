"""Refinish the licensed Ambassador and Nano using their existing road meshes."""

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import struct

from PIL import Image


PAINT_REFERENCES = {
    "hindustan-ambassador": {
        "finish": "Forest Green enamel",
        "source": "https://www.cartrade.com/hindustan-motors-cars/ambassador/colours/ambassador-forest-green-201/",
        "detail": "The green atlas islands use dielectric enamel. Existing paint color, chrome, rubber and furnishing texels are retained.",
    },
    "tata-nano": {
        "finish": "Papaya Orange metallic",
        "source": "https://www.autocarindia.com/car-reviews/tata-nano-2012-review-test-drive-281048",
        "detail": "One orange metallic paint is shared by the hood, roof, door skins and body-colored bumper covers.",
    },
}


class Exchange:
    def __init__(self, path):
        data = path.read_bytes()
        if struct.unpack_from("<4sII", data) != (b"glTF", 2, len(data)):
            raise ValueError(f"Invalid GLB header in {path}")
        json_size, json_type = struct.unpack_from("<I4s", data, 12)
        binary_size, binary_type = struct.unpack_from("<I4s", data, 20 + json_size)
        if json_type != b"JSON" or binary_type != b"BIN\0" or len(data) != binary_size + json_size + 28:
            raise ValueError(f"Expected a self-contained GLB with one binary buffer in {path}")
        self.document = json.loads(data[20:20 + json_size])
        self.binary = bytearray(data[28 + json_size:])

    def body(self):
        return next(mesh for mesh in self.document["meshes"] if mesh["name"] == "Body")

    def accessor(self, index, components):
        accessor = self.document["accessors"][index]
        view = self.document["bufferViews"][accessor["bufferView"]]
        if accessor.get("sparse"):
            raise ValueError("Sparse accessors are unsupported by the reviewed Ambassador mesh")
        component = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[accessor["componentType"]]
        unpack = struct.Struct("<" + component * components)
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", unpack.size)
        return [unpack.unpack_from(self.binary, start + i * stride) for i in range(accessor["count"])]

    def texture(self, texture_index):
        texture = self.document["textures"][texture_index]
        image = self.document["images"][texture["source"]]
        view = self.document["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        with Image.open(io.BytesIO(self.binary[start:start + view["byteLength"]])) as decoded:
            return decoded.convert("RGB")

    def append_indices(self, indices, encoding):
        component = {5121: "B", 5123: "H", 5125: "I"}[encoding]
        packed = struct.pack(f"<{len(indices)}{component}", *indices)
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        view = len(self.document["bufferViews"])
        self.document["bufferViews"].append({"buffer": 0, "byteOffset": len(self.binary),
                                             "byteLength": len(packed), "target": 34963})
        self.binary.extend(packed)
        accessor = len(self.document["accessors"])
        self.document["accessors"].append({"bufferView": view, "componentType": encoding,
                                           "count": len(indices), "type": "SCALAR"})
        return accessor

    def write(self, path):
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        self.document["buffers"][0]["byteLength"] = len(self.binary)
        metadata = json.dumps(self.document, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        metadata += b" " * (-len(metadata) % 4)
        header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(metadata) + len(self.binary), len(metadata), b"JSON")
        path.write_bytes(header + metadata + struct.pack("<I4s", len(self.binary), b"BIN\0") + self.binary)


def coat(material, exchange, strength, roughness):
    material.setdefault("extensions", {})["KHR_materials_clearcoat"] = {
        "clearcoatFactor": strength, "clearcoatRoughnessFactor": roughness,
    }
    used = exchange.document.setdefault("extensionsUsed", [])
    if "KHR_materials_clearcoat" not in used:
        used.append("KHR_materials_clearcoat")


def finish_nano(exchange):
    materials = exchange.document["materials"]
    primitive = next(part for part in exchange.body()["primitives"]
                     if materials[part["material"]]["name"] == "carpaint")
    material = materials[primitive["material"]]
    pbr = material["pbrMetallicRoughness"]
    if "baseColorTexture" in pbr:
        raise ValueError("The Nano paint source changed. Inspect material roles before refitting the finish.")
    # The imported roughness is constant, while metallic varies in steps across the body atlas.
    pbr.pop("metallicRoughnessTexture", None)
    pbr.update(baseColorFactor=[.71, .093, .012, 1], metallicFactor=.24, roughnessFactor=.33)
    coat(material, exchange, .34, .26)
    return exchange.document["accessors"][primitive["indices"]]["count"] // 3


def is_ambassador_enamel(rgb):
    red, green, blue = rgb
    return 20 <= green <= 90 and green > 1.3 * max(red, blue, 10)


def finish_ambassador(exchange):
    materials = exchange.document["materials"]
    body = exchange.body()
    finished_paint = next((part for part in body["primitives"]
                           if materials[part["material"]]["name"] == "Ambassador Forest Green Enamel"), None)
    if finished_paint is not None:
        return exchange.document["accessors"][finished_paint["indices"]]["count"] // 3
    primitive = next(part for part in body["primitives"] if materials[part["material"]]["name"] == "blinn1")
    existing = materials[primitive["material"]]
    atlas = exchange.texture(existing["pbrMetallicRoughness"]["baseColorTexture"]["index"])
    uv = exchange.accessor(primitive["attributes"]["TEXCOORD_0"], 2)
    indices = [value for (value,) in exchange.accessor(primitive["indices"], 1)]
    unchanged, enamel = [], []
    for triangle in zip(indices[::3], indices[1::3], indices[2::3]):
        corners = [uv[index] for index in triangle]
        center = tuple(sum(axis) / 3 for axis in zip(*corners))
        # Sample the center and three interior points so a single atlas edge cannot reclassify a face.
        points = [center, *(tuple(.55 * corner + .45 * middle for corner, middle in zip(point, center))
                           for point in corners)]
        colors = [atlas.getpixel((int(u % 1 * atlas.width), int(v % 1 * atlas.height))) for u, v in points]
        region = enamel if sum(map(is_ambassador_enamel, colors)) >= 3 else unchanged
        region.extend(triangle)
    if not 2500 < len(enamel) // 3 < 3000:
        raise ValueError("The Ambassador's atlas or triangulation changed. Recheck the painted islands.")
    if Counter(zip(indices[::3], indices[1::3], indices[2::3])) != Counter(
        triangle for group in (unchanged, enamel) for triangle in zip(group[::3], group[1::3], group[2::3])
    ):
        raise ValueError("Ambassador material assignment lost or duplicated a triangle")

    body_paint = deepcopy(existing)
    body_paint["name"] = "Ambassador Forest Green Enamel"
    channels = body_paint["pbrMetallicRoughness"]
    del channels["metallicRoughnessTexture"]
    channels.update(metallicFactor=.08, roughnessFactor=.38)
    coat(body_paint, exchange, .22, .36)
    material_index = len(materials)
    materials.append(body_paint)
    encoding = exchange.document["accessors"][primitive["indices"]]["componentType"]
    primitive["indices"] = exchange.append_indices(unchanged, encoding)
    body["primitives"].append({**primitive, "indices": exchange.append_indices(enamel, encoding),
                               "material": material_index})
    return len(enamel) // 3


def refresh(model, reference_index, assembly, output):
    record = json.loads(reference_index.read_text(encoding="utf-8"))
    if model != record["id"]:
        raise ValueError(f"The manifest does not describe {model}")
    output.mkdir(parents=True, exist_ok=True)
    body = reference_index.with_name(record["parts"]["Body"]["file"])
    finish = finish_nano if model == "tata-nano" else finish_ambassador
    full_exchange = record.setdefault("assembly", {"file": "Vehicle.glb"})
    for source, entry in ((body, record["parts"]["Body"]), (assembly, full_exchange)):
        result = Exchange(source)
        paint_count = finish(result)
        target = output / entry["file"]
        result.write(target)
        triangles = sum(result.document["accessors"][part["indices"]]["count"] // 3
                        for mesh in result.document["meshes"] for part in mesh["primitives"])
        entry.update(bytes=target.stat().st_size, sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                     triangles=triangles)
        print(f"{model} {entry['file']}: refinished {paint_count:,} body triangles")
    if model == "tata-nano":
        record["parts"]["Body"]["reviewed_finish_slots"] = ["carpaint"]
    record["exterior_paint_review"] = PAINT_REFERENCES[model]
    (output / "vehicle.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=sorted(PAINT_REFERENCES))
    parser.add_argument("reference_index", type=Path, help="Canonical vehicle.json beside the split body GLB")
    parser.add_argument("assembly", type=Path, help="Complete GLB from the same reviewed revision")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    refresh(args.model, args.reference_index, args.assembly, args.output)
