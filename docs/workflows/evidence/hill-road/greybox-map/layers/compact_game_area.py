"""Build an optional byte-smaller GLB beside the staged Ranwar pack.

This strips unused UV buffers from primitives with no texture samplers. The
currently installed game asset stays pinned while the engines test it.
"""

from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct


OUT = Path(__file__).resolve().parent / "out"
SOURCE = OUT / "game-area-v1"
CANDIDATE = OUT / "game-area-compact"
JSON_CHUNK, BIN_CHUNK = 0x4E4F534A, 0x004E4942


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_glb(path):
    with path.open("rb") as stream:
        magic, version, size, json_size, chunk_type = struct.unpack("<4s4I", stream.read(20))
        if (magic, version, size, chunk_type) != (b"glTF", 2, path.stat().st_size, JSON_CHUNK):
            raise ValueError("Unexpected Ranwar GLB header")
        document = json.loads(stream.read(json_size))
        data_size, chunk_type = struct.unpack("<2I", stream.read(8))
        if chunk_type != BIN_CHUNK or 28 + json_size + data_size != size:
            raise ValueError("Unexpected Ranwar GLB binary chunk")
        return document, memoryview(stream.read(data_size))


def has_sampler(value):
    return any(key.endswith("Texture") or isinstance(child, dict) and has_sampler(child)
               for key, child in value.items())


def render_views(document):
    return [primitive for mesh in document["meshes"] for primitive in mesh["primitives"]]


def compact(document, data):
    unsupported = {"skins", "animations", "extensions", "cameras"} & document.keys()
    if unsupported or len(document["buffers"]) != 1:
        raise ValueError("Compact copy expects the static, single-buffer area export")
    primitives = render_views(document)
    if any("targets" in primitive or "extensions" in primitive for primitive in primitives):
        raise ValueError("Compact copy does not support morph targets or mesh extensions")
    dropped = 0
    used_accessors = set()
    for primitive in primitives:
        attrs = primitive["attributes"]
        material = document["materials"][primitive["material"]] if "material" in primitive else {}
        if "TEXCOORD_0" in attrs and not has_sampler(material):
            attrs.pop("TEXCOORD_0")
            dropped += 1
        used_accessors.update(attrs.values())
        used_accessors.add(primitive["indices"])
    old_accessors = document["accessors"]
    kept_accessors = sorted(used_accessors)
    accessor_map = {accessor: i for i, accessor in enumerate(kept_accessors)}
    document["accessors"] = [old_accessors[i] for i in kept_accessors]
    for primitive in primitives:
        primitive["indices"] = accessor_map[primitive["indices"]]
        primitive["attributes"] = {key: accessor_map[value] for key, value in primitive["attributes"].items()}
    view_users = document["accessors"] + document["images"]
    if any("sparse" in item or "bufferView" not in item for item in view_users):
        raise ValueError("Compact copy expects explicit unsparsed vertex and embedded image buffers")
    used_views = sorted({item["bufferView"] for item in view_users})
    view_map = {view: i for i, view in enumerate(used_views)}
    old_views = document["bufferViews"]
    buffer = bytearray()
    new_views = []
    for view in used_views:
        record = deepcopy(old_views[view])
        offset = record.get("byteOffset", 0)
        length = record["byteLength"]
        if record["buffer"] != 0 or not 0 <= offset <= offset + length <= len(data):
            raise ValueError("Invalid embedded buffer view range")
        buffer.extend(b"\0" * (-len(buffer) % 4))
        record["byteOffset"] = len(buffer)
        buffer.extend(data[offset:offset + length])
        new_views.append(record)
    buffer.extend(b"\0" * (-len(buffer) % 4))
    for item in view_users:
        item["bufferView"] = view_map[item["bufferView"]]
    document["bufferViews"] = new_views
    document["buffers"][0]["byteLength"] = len(buffer)
    return buffer, dropped


def write_compacted_glb(output, document, data):
    buffer, dropped = compact(document, data)
    chunk = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    chunk += b" " * (-len(chunk) % 4)
    with output.open("wb") as stream:
        stream.write(struct.pack("<4s4I", b"glTF", 2, 28 + len(chunk) + len(buffer), len(chunk), JSON_CHUNK))
        stream.write(chunk)
        stream.write(struct.pack("<2I", len(buffer), BIN_CHUNK))
        stream.write(buffer)
    return dropped


def main(source_pack, target_pack):
    filename = "ranwar-v1.glb"
    source = source_pack / filename
    target_pack.mkdir(parents=True, exist_ok=True)
    output = target_pack / filename
    document, data = read_glb(source)
    dropped = write_compacted_glb(output, document, data)
    manifest = json.loads((source_pack / "area.json").read_text(encoding="utf-8"))
    if manifest.get("vestibule_doors_sha256"):
        leaf_source = source_pack / "vestibule-doors.json"
        if digest(leaf_source) != manifest["vestibule_doors_sha256"]:
            raise ValueError("Ranwar vestibule geometry differs from its source manifest.")
        shutil.copyfile(leaf_source, target_pack / leaf_source.name)
    manifest["asset_sha256"] = digest(output)
    (target_pack / "area.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    report = {"uv_streams_removed": dropped, "old_bytes": source.stat().st_size,
              "new_bytes": output.stat().st_size, "original_sha256": digest(source),
              "candidate_sha256": manifest["asset_sha256"]}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--visibility", action="store_true", help="compact the repaired facade geometry")
    parser.add_argument("--inset-st-peters", action="store_true", help="compact the repaired facade geometry with St Peter's insets")
    args = parser.parse_args()
    if args.inset_st_peters:
        main(OUT / "game-area-v1-visibility-inset", OUT / "game-area-visibility-inset-compact")
    elif args.visibility:
        main(OUT / "game-area-v1-visibility", OUT / "game-area-visibility-compact")
    else:
        main(SOURCE, CANDIDATE)
