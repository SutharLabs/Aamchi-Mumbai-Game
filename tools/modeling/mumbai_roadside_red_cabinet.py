"""Export the Mumbai outdoor electrical feeder pillar box and its numbered variants."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tempfile

import bpy


ROOT = Path(__file__).resolve().parents[2]
LAYERS = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers"
sys.path.insert(0, str(LAYERS))

from carmel_roadside_cabinet import MATERIALS, REFERENCE_NUMBER, build_model, random_number, validate_number


ASSET = "mumbai-outdoor-electrical-feeder-pillar-v001"
NAME = "MumbaiOutdoorElectricalFeederPillar"
OUTPUT = ROOT / "assets/generated" / ASSET
BLANK_ASSET = "mumbai-outdoor-electrical-feeder-pillar-blank-v001"
BLANK_NAME = "MumbaiOutdoorElectricalFeederPillarBlank"


def close(values, expected):
    return all(math.isclose(value, target, abs_tol=1e-5) for value, target in zip(values, expected, strict=True))


def validate_glb(path, name=NAME):
    with path.open("rb") as stream:
        magic, version, size = struct.unpack("<4sII", stream.read(12))
        length, kind = struct.unpack("<I4s", stream.read(8))
        if (magic, version, size, kind) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("The generated cabinet is not a valid GLB container.")
        contents = json.loads(stream.read(length))
    node, = contents["nodes"]
    if node["name"] != name or node.get("children") or node.get("matrix"):
        raise ValueError("The GLB must contain one static cabinet mesh.")
    if (not close(node.get("translation", (0, 0, 0)), (0, 0, 0))
            or not close(node.get("rotation", (0, 0, 0, 1)), (0, 0, 0, 1))
            or not close(node.get("scale", (1, 1, 1)), (1, 1, 1))):
        raise ValueError("The cabinet node must keep its baked ground-center pivot.")
    primitives = contents["meshes"][node["mesh"]]["primitives"]
    material_names = [material["name"] for material in contents["materials"]]
    expected = {f"mat_L2_carmel_cabinet_{part}" for part in MATERIALS}
    used = {material_names[primitive["material"]] for primitive in primitives}
    if used != expected or len(primitives) != len(expected):
        raise ValueError(f"Wrong cabinet material sections: {sorted(used)}")
    images = contents.get("images", [])
    if not images or any("bufferView" not in image or "uri" in image for image in images):
        raise ValueError("The GLB must carry its surface textures inside the file.")
    accessors = contents["accessors"]
    positions = [accessors[p["attributes"]["POSITION"]] for p in primitives]
    lower = [min(p["min"][i] for p in positions) for i in range(3)]
    upper = [max(p["max"][i] for p in positions) for i in range(3)]
    if not close(lower, (-0.54, 0.0, -0.181)) or not close(upper, (0.54, 2.049, 0.280)):
        raise ValueError(f"Unexpected cabinet bounds: {lower} to {upper}")
    triangles = sum(accessors[p["indices"]]["count"] // 3 for p in primitives)
    return {
        "node": name,
        "bounds_m": {"min": lower, "max": upper},
        "triangles": triangles,
        "material_sections": sorted(used),
        "embedded_images": len(images),
    }


def select_parts(parts):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = next(obj for obj in parts if obj["cabinet_part"] == "body")


def build_asset(number=REFERENCE_NUMBER, output=OUTPUT, *, asset=ASSET, name=NAME):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    parts = build_model(collection, number=number, name=name)
    if {obj["cabinet_part"] for obj in parts} != set(MATERIALS):
        raise ValueError("The editable model is missing a cabinet part.")
    bpy.ops.file.pack_all()
    select_parts(parts)
    bpy.context.preferences.filepaths.save_version = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"{asset}-", dir=output.parent) as staging:
        stage = Path(staging)
        blend_path, glb_path = (stage / f"{asset}.{suffix}" for suffix in ("blend", "glb"))
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = joined.data.name = name
        del joined["cabinet_part"]
        joined["asset_id"] = asset
        if number is not None:
            joined["cabinet_number"] = number
        bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB",
                                  use_selection=True, export_yup=True, export_extras=True)
        glb = validate_glb(glb_path, name)
        receipt = {
            "asset_id": asset,
            "name": "Mumbai outdoor electrical feeder pillar box",
            "cabinet_number": number,
            "units": "metres",
            "origin": "Ground center of the rectangular masonry plinth",
            "axes": {"blender": {"up": "+Z", "front": "-Y"}, "glb": {"up": "+Y", "front": "+Z"}},
            "source": "docs/workflows/evidence/hill-road/greybox-map/layers/carmel_roadside_cabinet.py",
            "exporter": "tools/modeling/mumbai_roadside_red_cabinet.py",
            "reference": "User-supplied Street View image of the red twin-door cabinet beside Apostolic Carmel Gate No. 1.",
            "provenance": "Original mesh, lettering, stripe and notice geometry based on the visual reference.",
            "textures": [{"file": "weathered_paint.jpg", "license": "CC0 1.0",
                          "source": "https://ambientcg.com/a/PaintedPlaster006"}],
            "editable_parts": sorted(MATERIALS),
            "layout_collision_parts": ["body", "stone"],
            "glb": glb,
            "artifacts": {path.name: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                      "bytes": path.stat().st_size}
                          for path in (blend_path, glb_path)},
        }
        receipt_path = stage / f"{asset}-receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        output.mkdir(exist_ok=True)
        for path in (blend_path, glb_path, receipt_path):
            path.replace(output / path.name)
    print(f"Cabinet export verified: {glb['triangles']} triangles, {len(glb['material_sections'])} materials.")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    numbers = parser.add_mutually_exclusive_group()
    numbers.add_argument("--number", type=validate_number, help="Print an exact eight-digit number.")
    numbers.add_argument("--random-number", action="store_true", help="Print a fresh eight-digit number.")
    numbers.add_argument("--blank-number", action="store_true", help="Leave both number positions blank.")
    parser.add_argument("--seed", type=int, help="Repeat a --random-number selection.")
    parser.add_argument("--output", type=Path, help="Choose a separate export directory.")
    args = parser.parse_args(argv)
    if args.seed is not None and not args.random_number:
        parser.error("--seed requires --random-number")
    number = args.number or REFERENCE_NUMBER
    if args.random_number:
        number = random_number(args.seed)
    elif args.blank_number:
        number = None
    standard_assets = {None: BLANK_ASSET, REFERENCE_NUMBER: ASSET}
    asset = standard_assets.get(number, f"{ASSET}-{number}")
    default_output = OUTPUT if number in standard_assets else OUTPUT.parent / asset
    output = (args.output or default_output).resolve()
    name = BLANK_NAME if number is None else NAME
    build_asset(number, output, asset=asset, name=name)
    print(f"Feeder pillar {number or '(blank)'} saved to {output}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
