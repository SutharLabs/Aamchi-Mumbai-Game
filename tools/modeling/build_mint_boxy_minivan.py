"""Finish the CC0 Mint boxy minivan as a parked Ranwar shop van."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mint_teal_hatchback import (
    combine_body, decimated_shell, export, plate_material, principled, projected_part, require, triangles,
)


ASSET = "MintBoxyMinivan"
SOURCE = "https://mint.gg/free-3d-models/compact-boxy-minivan"
DIMENSIONS = (3.35, 1.53, 1.73)


def import_van(archive):
    with ZipFile(archive) as zipped:
        member, = [name for name in zipped.namelist()
                   if PurePosixPath(name).name == "compact-boxy-minivan.glb"
                   and "mint-compact-boxy-minivan" in PurePosixPath(name).parts]
        contents = zipped.read(member)
    size = struct.unpack_from("<I", contents, 12)[0]
    doc = json.loads(contents[20:20 + size])
    require(not any("uri" in part for part in doc.get("images", []) + doc.get("buffers", [])),
            "Van source must contain its own maps")
    with TemporaryDirectory(prefix="mint-boxy-source-") as work:
        source = Path(work) / "source.glb"
        source.write_bytes(contents)
        bpy.ops.import_scene.gltf(filepath=str(source))
    van, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    minimum = [min(v.co[axis] for v in van.data.vertices) for axis in range(3)]
    maximum = [max(v.co[axis] for v in van.data.vertices) for axis in range(3)]
    center = [(a + b) / 2 for a, b in zip(minimum, maximum)]
    forward, side, up = [length / (maximum[axis] - minimum[axis])
                         for length, axis in zip(DIMENSIONS, (1, 0, 2))]
    van.data.transform(Matrix(((0, -forward, 0, center[1] * forward), (side, 0, 0, -center[0] * side),
                               (0, 0, up, -minimum[2] * up), (0, 0, 0, 1))))
    van.data.update()
    bpy.context.view_layer.update()
    material, = van.data.materials
    material.name = f"{ASSET}_Shell"
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            node.image.name = f"{ASSET}_{node.image.name}"
    return van, member, hashlib.sha256(contents).hexdigest()


def patch(van, name, material, columns, sections, offset, texture=False):
    yz = [(y, z) for y in columns for z in sections]
    n = len(sections)
    faces = [(i + j, i + j + n, i + j + n + 1, i + j + 1)
             for i in range(0, n * (len(columns) - 1), n) for j in range(n - 1)]
    uv = [(u / (len(columns) - 1), v / (n - 1)) if texture else (0.5, 0.5)
          for u in range(len(columns)) for v in range(n)]
    return projected_part(van, name, yz, faces, uv, material, offset)


def finish(van):
    gasket, _ = principled(f"{ASSET}_Seal", (0.026, 0.038, 0.033), 0.68)
    ruby, _ = principled(f"{ASSET}_RedLens", (0.30, 0.010, 0.015), 0.34)
    clear, _ = principled(f"{ASSET}_ClearLens", (0.52, 0.49, 0.43), 0.32)
    black, _ = principled(f"{ASSET}_Hardware", (0.055, 0.068, 0.072), 0.61)
    parts = []
    for side in (-1, 1):
        cols = tuple(side * y for y in (0.488, 0.55, 0.607))
        parts.append(patch(van, "Tail lamp housing", gasket, cols, (0.720, 0.800, 0.880, 0.960, 1.009), 0.005))
        cols = tuple(side * y for y in (0.498, 0.55, 0.597))
        parts.append(patch(van, "Tail and brake lens", ruby, cols, (0.733, 0.780, 0.829, 0.876), 0.010))
        parts.append(patch(van, "Reverse lens", clear, cols, (0.890, 0.928), 0.010))
        parts.append(patch(van, "Upper red reflector", ruby, cols, (0.942, 0.991), 0.010))
        cols = tuple(side * y for y in (0.454, 0.460))
        parts.append(patch(van, "Hatch side seal", gasket, cols, (0.724, 0.89, 1.03, 1.18, 1.37, 1.53, 1.587), 0.003))
    hatch_spans = (-0.46, -0.35, -0.23, -0.115, 0.0, 0.115, 0.23, 0.35, 0.46)
    parts.append(patch(van, "Hatch lower seal", gasket, hatch_spans, (0.720, 0.726), 0.004))
    parts.append(patch(van, "Hatch upper seal", gasket, hatch_spans, (1.582, 1.588), 0.004))
    parts.append(patch(van, "Hatch pull", black, (0.110, 0.0, -0.110), (0.981, 1.014), 0.008))
    parts.append(patch(van, "Registration plate", plate_material(ASSET, "MH 02 DK 2471"),
                       (0.209, 0.105, 0.0, -0.105, -0.209), (0.804, 0.898), 0.007, texture=True))
    return parts


def build(archive, directory):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source, member, checksum = import_van(archive)
    source_triangles = triangles(source.data)
    panels = finish(source)
    directory.mkdir(parents=True, exist_ok=True)
    assembly = combine_body(decimated_shell(source, 12500), panels)
    receipt = export(assembly, directory / f"{ASSET}.glb")
    require(abs(receipt["bounds_m_blender"][0][2]) <= 0.004, "Parked van requires a tire-contact ground pivot")
    require(receipt["triangles"] <= 12800, "Parked van must fit the traffic prop triangle budget")
    receipt.update({
        "schema": 1, "model": ASSET, "license": "CC0-1.0", "source_url": SOURCE,
        "archive_member": member, "source_sha256": checksum, "source_triangles": source_triangles,
        "target_dimensions_m": DIMENSIONS, "runtime_role": "parked street prop",
        "changes": ["rescaled ground-pivot assembly", "rear lens and tail lamp housings", "liftgate seal and pull",
                    "fictional private plate", "parked shell mesh reduction"],
    })
    (directory / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    build(options.archive.resolve(strict=True), options.output.resolve())
