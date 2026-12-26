"""Validate the exported binary models and update hashes for the standalone parts."""
import hashlib
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_glb(file):
    with file.open("rb") as handle:
        magic, version, length, json_size, json_magic = struct.unpack("<4sIII4s", handle.read(20))
        if (magic, version, length, json_magic) != (b"glTF", 2, file.stat().st_size, b"JSON"):
            raise ValueError(f"Invalid GLB header in {file}")
        data = json.loads(handle.read(json_size))
        bin_size, bin_magic = struct.unpack("<I4s", handle.read(8))
        if bin_magic != b"BIN\0" or bin_size != len(handle.read()):
            raise ValueError(f"Invalid GLB binary chunk in {file}")
    if any("uri" in image for image in data.get("images", [])):
        raise ValueError(f"External texture in {file}")
    return data


def contents(file, data):
    vertices = 0
    triangles = 0
    for mesh in data["meshes"]:
        for primitive in mesh["primitives"]:
            vertices += data["accessors"][primitive["attributes"]["POSITION"]]["count"]
            if primitive.get("mode", 4) == 4:
                triangles += data["accessors"][primitive["indices"]]["count"] // 3
    with file.open("rb") as handle:
        hashed = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"sha256": hashed, "bytes": file.stat().st_size, "vertices": vertices,
            "triangles": triangles, "embedded_images": len(data.get("images", []))}


def check_mount(data, part, offset, expected_parent=None):
    nodes = data["nodes"]
    mount = next(index for index, node in enumerate(nodes) if node.get("name") == part + " mount")
    parents = {child:index for index,node in enumerate(nodes) for child in node.get("children", [])}
    if mount in parents:
        actual_parent = nodes[parents[mount]].get("name")
        if not expected_parent or actual_parent != expected_parent + " mount":
            raise ValueError(f"Mount {part} is under {actual_parent}, expected {expected_parent}")
    elif expected_parent:
        raise ValueError(f"Mount {part} was exported without {expected_parent}")
    position = [0,0,0]
    next_node = mount
    while next_node is not None:
        node = nodes[next_node]
        position = [a + b for a,b in zip(position,node.get("translation", [0,0,0]))]
        next_node = parents.get(next_node)
    if any(not math.isclose(current, initial, abs_tol=1e-6)
           for current, initial in zip(position, offset)):
        raise ValueError(f"Mount {part} moved to {position} from {offset}")


def clip_channels(data):
    nodes = data["nodes"]
    return {clip["name"]: {(nodes[entry["target"]["node"]]["name"], entry["target"]["path"])
                           for entry in clip["channels"]} for clip in data.get("animations", [])}


def check_steering(data):
    steer = next(node for node in data["nodes"] if node.get("name") == "Steer")
    steer_children = {data["nodes"][index].get("name") for index in steer.get("children", [])}
    expected_switches = {"Left switch | high and low beam markings", "Right switch | combined red engine stop and starter rocker"}
    if expected_switches - steer_children:
        raise ValueError(f"Switches are missing from Steer: {expected_switches - steer_children}")
    for wheel in ("Front", "Rear"):
        bone = next(node for node in data["nodes"] if node.get("name") == wheel+"Wheel")
        visible = [data["nodes"][index].get("name", "") for index in bone.get("children", [])]
        if not any(name.startswith(wheel+" wheel valve") for name in visible):
            raise ValueError(f"The {wheel.lower()} valve isn't attached to its rotating bone")


def verify(folder):
    revised = folder / "revised"
    file = revised / "Vehicle.glb"
    data = read_glb(file)
    record = contents(file, data)
    sourced = folder / "original" / "vehicle.json"
    if sourced.is_file():
        manifest = json.loads(sourced.read_text())
        parts = manifest["parts"]
        for name, part in parts.items():
            check_mount(data, name, part["pivot_gltf_m"], part["parent"])
            part_file = revised / "parts" / part["file"]
            part_data = read_glb(part_file)
            check_mount(part_data, name, [0,0,0])
            part.update(contents(part_file, part_data))
        manifest["assembly"] = {"file": "../Vehicle.glb", **record}
        manifest["status"] = "workshop_review"
        (revised / "parts" / "vehicle.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
        record["pivot_checks"] = list(parts)
    else:
        original = read_glb(folder / "original" / "MumbaiHondaActiva6G.glb")
        check_steering(data)
        source_channels, revised_channels = clip_channels(original), clip_channels(data)
        for name, channels in source_channels.items():
            if channels - revised_channels.get(name,set()):
                raise ValueError(f"Activa lost animation channels in {name}: {channels - revised_channels.get(name,set())}")
        if not source_channels:
            raise ValueError("Activa source has no licensed animation clips to compare")
        record["animations_preserved"] = sorted(source_channels)
        record["steering_switches_attached"] = True
    # Record equality against the actual production bytes, not merely the recorded source descriptors.
    production = ROOT.parents[1] / (folder.name if not sourced.is_file() else "licensed-ranwar-vehicles/" + folder.name)
    copied = []
    for original_copy in sorted((folder / "original").iterdir()):
        with original_copy.open("rb") as handle:
            copy_hash = hashlib.file_digest(handle, "sha256").hexdigest()
        with (production / original_copy.name).open("rb") as handle:
            production_hash = hashlib.file_digest(handle, "sha256").hexdigest()
        if copy_hash != production_hash:
            raise ValueError(f"Copied input {original_copy.name} differs from production")
        copied.append({"file": original_copy.name, "sha256": copy_hash})
    record["unchanged_source_copies"] = copied
    (revised / "export-validation.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")
    print(f"{folder.name}: {record['triangles']:,} triangles, {record['embedded_images']} embedded images, {len(copied)} original files verified")


if __name__ == "__main__":
    import sys

    selected = [ROOT / name for name in sys.argv[1:]]
    for directory in selected or sorted(folder for folder in ROOT.iterdir() if (folder / "revised" / "Vehicle.glb").is_file()):
        verify(directory)
