"""Verify the bus exports, original copies and component anchors without Blender."""
from hashlib import file_digest
from pathlib import Path
import json
import math
import struct


OUTPUT = Path(__file__).resolve().parent
ASSETS = OUTPUT.parents[1]
MODELS = {
    "classic-single": ("best-bus-classic-v001", "BestBus"),
    "classic-double": ("best-double-decker-v001", "BestDoubleDecker"),
    "electric-ac": ("best-bus-electric-ac-v001", "BestElectricACBus"),
}


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def glb(path):
    data = path.read_bytes()
    magic, version, size, chunk_size, chunk_type = struct.unpack_from("<4sIIII", data)
    assert (magic, version, size, chunk_type) == (b"glTF", 2, len(data), 0x4E4F534A), path
    meta = json.loads(data[20:20 + chunk_size])
    binary_size, binary_type = struct.unpack_from("<II", data, 20 + chunk_size)
    assert binary_type == 0x004E4942 and binary_size == len(data) - 28 - chunk_size, path
    assert 0 <= binary_size - meta["buffers"][0]["byteLength"] < 4, path
    assert all("uri" not in img for img in meta.get("images", [])), path
    return meta


def count(meta):
    meshes = meta.get("meshes", [])
    tris = 0
    for mesh in meshes:
        for primitive in mesh["primitives"]:
            assert primitive.get("mode", 4) == 4
            acc = primitive.get("indices", primitive["attributes"]["POSITION"])
            n = meta["accessors"][acc]["count"]
            assert n % 3 == 0
            tris += n // 3
    return {
        "triangles": tris,
        "meshes": len(meshes),
        "images": len(meta.get("images", [])),
        "materials": len(meta.get("materials", [])),
    }


def matching_vectors(a, b):
    return len(a) == len(b) and all(math.isclose(x, y, abs_tol=1e-5) for x, y in zip(a, b))


def verify_model(model, folder, stem):
    work = OUTPUT / model
    original = work / "Original"
    report = json.loads((work / "revision.json").read_text(encoding="utf-8"))
    original_checked = 0
    for path in original.glob("*.*"):
        assert digest(path) == digest(ASSETS / folder / path.name), path
        original_checked += 1
    for path in (original / "DrivingParts").glob("*.*"):
        assert digest(path) == digest(ASSETS / "licensed-ranwar-vehicles" / "best-electric-ac-bus" / path.name), path
        original_checked += 1
    if model == "electric-ac":
        staged = json.loads((original / "DrivingParts" / "vehicle.json").read_text(encoding="utf-8"))
        pivots = {key: value["pivot_unreal_cm"] for key, value in staged["parts"].items() if key != "Body"}
    else:
        pivots = json.loads((original / f"{stem}-pivots.json").read_text(encoding="utf-8"))["pivots_cm"]
    assert pivots == report["pivots_unreal_cm"]
    assembled = work / f"{stem}-revised.glb"
    assert digest(assembled) == report["reassembled_sha256"]
    assert digest(original / f"{stem}.glb") == report["source_sha256"]
    before, after = glb(original / f"{stem}.glb"), glb(assembled)
    nodes = {node["name"]: node for node in after["nodes"] if "name" in node}
    parts = {}
    for key, info in report["separate_parts"].items():
        path = work / "revised-parts" / key
        assert digest(path) == info["sha256"] and path.stat().st_size == info["bytes"], key
        part = glb(path)
        parts[key] = count(part)
        assert parts[key]["triangles"] > 0, path
        if key != "Body.glb":
            component = Path(key).stem
            name = f"{component} pivot"
            pivot = pivots[component]
            part_node = next(item for item in part["nodes"] if item.get("name") == name)
            assert matching_vectors(part_node.get("translation", [0, 0, 0]), [0, 0, 0]), path
            assert matching_vectors(nodes[name]["extras"]["original_pivot_unreal_cm"], pivot), name
            x, y, z = pivot
            expected_gltf = [x / 100, z / 100, y / 100]
            assert matching_vectors(nodes[name]["translation"], expected_gltf), name
    source_regions = json.loads((work / "material-regions-from-original.json").read_text(encoding="utf-8"))
    extents = [
        round(max(region["max"][axis] for region in source_regions.values())
              - min(region["min"][axis] for region in source_regions.values()), 4)
        for axis in range(3)
    ]
    axle_x = [pivot[0] for name, pivot in pivots.items() if "wheel" in name.lower()]
    checks = {
        "original_files_matching_production": original_checked,
        "original_bounding_dimensions_m": extents,
        "wheelbase_m": round((max(axle_x) - min(axle_x)) / 100, 4),
        "verified_pivots": len(pivots),
        "before": count(before),
        "after": count(after),
        "parts": parts,
    }
    metal = report.get("panel_press_review")
    if metal:
        for name, result in metal.items():
            assert result["source_faces"] > 0 and result["displaced_vertices"] > 0, name
            assert 0 < result["maximum_depth_mm"] < 15, name
        checks["panel_press_review"] = metal
    return checks


if __name__ == "__main__":
    results = {model: verify_model(model, *spec) for model, spec in MODELS.items()}
    (OUTPUT / "verification.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for model, item in results.items():
        print(f"{model}: {item['before']['triangles']:,} to {item['after']['triangles']:,} triangles, "
              f"{item['verified_pivots']} preserved pivots and {item['original_files_matching_production']} exact copies")
