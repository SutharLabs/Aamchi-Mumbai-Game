"""Validate the optimized Ranwar GLB and stage it in the game asset folder."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct

from reviewed_access import with_chapel_market_return, with_reviewed_shop_access, with_scarlett_gate, without_chapel_window_access


LAYERS = Path(__file__).resolve().parent
OUT = LAYERS / "out" / "game-area-v1"
GAME = LAYERS.parents[5]
RUNTIME = GAME / "prototype" / "world" / "areas" / "ranwar_v1"
SECTIONS = {"architecture", "collision", "far", "ground", "near", "props", "vegetation"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def gltf_json(path):
    with path.open("rb") as stream:
        magic, version, size, json_size, chunk_type = struct.unpack("<4s4I", stream.read(20))
        if (magic, version, size, chunk_type) != (b"glTF", 2, path.stat().st_size, 0x4E4F534A):
            raise ValueError(f"Invalid glTF 2.0 header in {path.name}")
        if not 0 < json_size < min(20_000_000, size - 20):
            raise ValueError(f"Invalid JSON chunk length in {path.name}")
        return json.loads(stream.read(json_size))


def stage(pack, validate_only):
    source = LAYERS / "out" / "ranwar-L5.glb"
    source_blend = LAYERS / "out" / "ranwar-L5.blend"
    compiled = pack / "ranwar-v1.glb"
    manifest = json.loads((pack / "area.json").read_text(encoding="utf-8"))
    expected = {}
    for tile in manifest["tiles"]:
        if not set(tile["sections"]) <= SECTIONS:
            raise ValueError("Unexpected runtime area section.")
        x, z = tile["center_xz"]
        for section in tile["sections"]:
            expected[f"V1_Tile_{tile['x']}_{tile['z']}_{section}"] = (x, 0, z)

    if "scarlett_heritage_gate_anchor" in manifest:
        from scarlett_heritage import gate_anchor

        if manifest["scarlett_heritage_gate_anchor"] != gate_anchor():
            raise ValueError("The Scarlett Heritage gate differs from its authored placement.")
        if manifest["access_points"] != with_scarlett_gate(manifest["access_points"]):
            raise ValueError("The Scarlett Heritage gate was not applied to the access records.")

    if source.is_file():
        source_scene = gltf_json(source)["scenes"][0]
        source_access = json.loads(source_scene["extras"]["access_points"])
        site_insets = manifest.get("site_access_insets_xz", {})
        site_headings = manifest.get("site_access_headings_deg", {})
        if not site_headings.keys() <= site_insets.keys():
            raise ValueError("Every adjusted heading must have a relocated access anchor.")
        originals = [point for point in source_access if point["owner"] in site_insets]
        if originals != manifest.get("original_site_access_points", []):
            raise ValueError("The original relocated access anchors did not survive staging.")
        expected_access = []
        reviewed_access = with_reviewed_shop_access(source_access) if site_insets else source_access
        for point in reviewed_access:
            if point["owner"] in site_insets:
                x, z = site_insets[point["owner"]]
                point = dict(point, x=round(point["x"] + x, 2), z=round(point["z"] + z, 2))
                if point["owner"] in site_headings:
                    point["heading_deg"] = site_headings[point["owner"]]
            expected_access.append(point)
        if manifest.get("chapel_window_replacement"):
            expected_access = without_chapel_window_access(expected_access)
        if "chapel_market_return_anchor" in manifest:
            from chapel_junction_lane_shops import fern_access_anchor

            anchor = fern_access_anchor()
            if anchor != manifest["chapel_market_return_anchor"]:
                raise ValueError("The Chapel market entrance differs from its authored placement.")
            expected_access = with_chapel_market_return(expected_access, anchor)
        if "scarlett_heritage_gate_anchor" in manifest:
            expected_access = with_scarlett_gate(expected_access)
        if len(source_access) != 602 or expected_access != manifest["access_points"]:
            raise ValueError("The original access data did not survive staging.")
        if sha256(source) != manifest["source_glb_sha256"]:
            raise ValueError("The source GLB checksum did not match the manifest.")
    else:
        expected_blend = "031f654fdb5f1082f4147c00e81f78a33509ab3c913d312d81dc027b67b9228b"
        if sha256(source_blend) != expected_blend:
            raise ValueError("The source BLEND checksum did not match the pinned release.")
        if len(manifest.get("access_points", [])) < 602:
            raise ValueError("The manifest access records are incomplete.")

    document = gltf_json(compiled)
    seen = set()
    for node in document["nodes"]:
        name = node["name"]
        if name in seen or name not in expected or "mesh" not in node:
            raise ValueError(f"Unexpected or duplicate mesh node {name}")
        seen.add(name)
        if tuple(node.get("translation", (0, 0, 0))) != expected[name]:
            raise ValueError(f"Unexpected world transform for {name}")
    if seen != expected.keys():
        raise ValueError("Some declared tile sections are missing from the exported GLB.")

    asset_digest = sha256(compiled)
    if manifest.get("asset_sha256", asset_digest) != asset_digest:
        raise ValueError("The compiled GLB checksum did not match the manifest.")
    manifest["asset_sha256"] = asset_digest
    leaf_source = pack / "vestibule-doors.json"
    leaf_digest = manifest.get("vestibule_doors_sha256")
    if leaf_digest and sha256(leaf_source) != leaf_digest:
        raise ValueError("Ranwar vestibule geometry differs from its area manifest.")
    manifest["source_blend_sha256"] = sha256(LAYERS / "out" / "ranwar-L5.blend")
    print(f"Validated {len(manifest['tiles'])} tiles and {len(seen)} mesh sections")
    print("RUNTIME_GLB_SHA256", manifest["asset_sha256"])
    print("SOURCE_BLEND_SHA256", manifest["source_blend_sha256"])
    if validate_only:
        return
    if RUNTIME.resolve() != RUNTIME:
        raise ValueError("The runtime area folder resolves outside its configured path.")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    incoming_asset = RUNTIME / "ranwar-v1.glb.stage"
    incoming_json = RUNTIME / "area.json.stage"
    shutil.copyfile(compiled, incoming_asset)
    if sha256(incoming_asset) != manifest["asset_sha256"]:
        raise ValueError("The staged runtime asset differs from the verified export.")
    incoming_json.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if leaf_digest:
        incoming_leaves = RUNTIME / "vestibule-doors.json.stage"
        shutil.copyfile(leaf_source, incoming_leaves)
        if sha256(incoming_leaves) != leaf_digest:
            raise ValueError("The staged vestibule geometry differs from the verified export.")
        incoming_leaves.replace(RUNTIME / leaf_source.name)
    incoming_asset.replace(RUNTIME / compiled.name)
    incoming_json.replace(RUNTIME / "area.json")
    print(f"Staged in {RUNTIME}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compact", action="store_true", help="stage the optional compact GLB")
    parser.add_argument("--visibility", action="store_true", help="choose the repaired facade geometry")
    parser.add_argument("--inset-st-peters", action="store_true", help="choose the repaired facade geometry with St Peter's insets")
    parser.add_argument("--validate-only", action="store_true", help="check the selected pack without staging")
    args = parser.parse_args()
    if args.inset_st_peters:
        name = "game-area-visibility-inset-compact" if args.compact else "game-area-v1-visibility-inset"
    elif args.visibility:
        name = "game-area-visibility-compact" if args.compact else "game-area-v1-visibility"
    else:
        name = "game-area-compact" if args.compact else OUT.name
    stage(OUT.parent / name, args.validate_only)
