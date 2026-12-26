"""Check the two shape-study exports and build their matched-view sheets."""

import argparse
import hashlib
import json
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MODELS = {"ertiga-tour-m": "Ertiga Tour M", "wagonr-taxi": "WagonR Tour H3 taxi"}
ANGLES = ("front", "side", "rear")


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def glb_stats(path):
    with path.open("rb") as stream:
        magic, ver, size = struct.unpack("<4sII", stream.read(12))
        if (magic, ver, size) != (b"glTF", 2, path.stat().st_size):
            raise ValueError(f"Invalid GLB header in {path}")
        n, tag = struct.unpack("<I4s", stream.read(8))
        if tag != b"JSON":
            raise ValueError(f"Missing GLB scene document in {path}")
        document = json.loads(stream.read(n))
    counts = []
    for mesh in document["meshes"]:
        count = 0
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError(f"Unexpected primitive mode in {path}")
            source = primitive.get("indices", primitive["attributes"]["POSITION"])
            elements = document["accessors"][source]["count"]
            if elements % 3:
                raise ValueError(f"Invalid index count in {path}")
            count += elements // 3
        counts.append(count)
    images = document.get("images", [])
    if any("bufferView" not in image for image in images):
        raise ValueError(f"A texture is referenced externally in {path}")
    return {
        "triangles": sum(counts[node["mesh"]] for node in document["nodes"] if "mesh" in node),
        "embedded_textures": len(images),
        "materials": len(document.get("materials", [])),
    }


def comparison(folder, title, audit):
    image = Image.new("RGB", (1480, 1588), "#141b22")
    draw = ImageDraw.Draw(image)
    font_dir = Path("C:/Windows/Fonts")
    large = ImageFont.truetype(str(font_dir/"segoeuib.ttf"), 35)
    regular = ImageFont.truetype(str(font_dir/"segoeui.ttf"), 22)
    draw.text((44, 22), title, font=large, fill="white")
    before = audit["source_triangles"]
    after = audit["output_triangles"]
    draw.text((44, 76), f"Previous workshop  /  {before:,} triangles", font=regular, fill="#a9b8c9")
    draw.text((756, 76), f"Refined body  /  {after:,} triangles", font=regular, fill="#97d7bd")

    output_time = (folder/"Refined.blend").stat().st_mtime_ns
    for row, angle in enumerate(ANGLES):
        y = 146 + 480*row
        draw.text((44, y-35), angle.title(), font=regular, fill="#eef2f8")
        for index, kind in enumerate(("before", "after")):
            path = folder/kind/f"{angle}.png"
            if kind == "after" and path.stat().st_mtime_ns < output_time:
                raise ValueError(f"Stale result frame {path}")
            with Image.open(path) as picture:
                if picture.size != (680,430):
                    raise ValueError(f"Unexpected frame size in {path}")
                image.paste(picture.convert("RGB"), (44+712*index, y))
    image.save(folder/"comparison.jpg", quality=93, subsampling=0)


def verify(slug, title, models_only):
    folder = ROOT/slug
    report = json.loads((folder/"report.json").read_text())
    for subpath, expected in report["input_sha256"].items():
        if subpath.startswith("baseline"):
            source = ROOT.parent/slug/Path(subpath).name
        else:
            source = ROOT.parent/slug/subpath
        if fingerprint(folder/subpath) != expected or fingerprint(source) != expected:
            raise ValueError(f"Incorrect source snapshot {subpath} for {slug}.")
    glb = folder/"Refined.glb"
    blend = folder/"Refined.blend"
    if fingerprint(glb) != report["glb_sha256"] or fingerprint(blend) != report["blend_sha256"]:
        raise ValueError(f"Export fingerprint mismatch for {slug}.")
    gltf = glb_stats(glb)
    if gltf["triangles"] != report["output_triangles"] or gltf["embedded_textures"] < 2:
        raise ValueError(f"Invalid export counts for {slug}.")
    if not models_only:
        comparison(folder, title, report)
    return {"asset": slug, "initial_triangles": report["source_triangles"],
            "shape_runs_completed": len(report["runs"]), "final_mesh": gltf,
            "revised_dimensions": report["revised_dimensions"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models-only", action="store_true")
    arguments = parser.parse_args()
    audits = [verify(slug, name, arguments.models_only) for slug, name in MODELS.items()]
    print(json.dumps(audits, indent=2))
