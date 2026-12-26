"""Verify the workshop archives and assemble the matched review images."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MODELS = {
    "bajaj-re-v1": "Bajaj RE | Original game variant",
    "bajaj-re-deluxe-v2": "Bajaj RE Deluxe | Updated Mumbai trim",
    "bhushan-mumbai-auto": "Bhushan | Mumbai passenger auto",
    "green-cargo-maxima-c": "Green cargo three-wheeler | Maxima C-based",
}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_glb(path):
    with path.open("rb") as handle:
        magic, version, total = struct.unpack("<4sII", handle.read(12))
        if (magic, version, total) != (b"glTF", 2, path.stat().st_size):
            raise ValueError(f"{path} has an invalid glTF 2.0 header.")
        length, tag = struct.unpack("<I4s", handle.read(8))
        if tag != b"JSON":
            raise ValueError(f"{path} is missing its scene data.")
        return json.loads(handle.read(length))


def glb_stats(path):
    document = read_glb(path)
    meshes = document["meshes"]
    accessors = document["accessors"]
    triangles = 0
    for mesh in meshes:
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError(f"{path} includes an unexpected nontriangle primitive.")
            count = accessors[primitive.get("indices", primitive["attributes"]["POSITION"])]["count"]
            if count % 3:
                raise ValueError(f"{path} includes an incomplete triangle.")
            triangles += count // 3
    images = document.get("images", [])
    if any("bufferView" not in item for item in images):
        raise ValueError(f"{path} uses an external texture.")
    return {
        "meshes": len(meshes),
        "triangles": triangles,
        "materials": len(document.get("materials", [])),
        "embedded_textures": len(images),
    }


def verify_sources(folder, source_hashes):
    for name, entry in source_hashes.items():
        original = folder / "original" / name
        source = ROOT.parents[3] / Path(entry["source"].replace("\\", "/"))
        if digest(original) != entry["sha256"] or digest(source) != entry["sha256"]:
            raise ValueError(f"{original} does not match the game source.")


def render_review(folder, title, before, after):
    view_ids = ["exterior", "cabin"]
    view_ids.append("rear-tray" if "cargo" in folder.name else "right-entry")
    display_names = {"exterior": "Street-side exterior", "cabin": "Driver's position",
                     "right-entry": "Right passenger opening", "rear-tray": "Rear load tray"}
    revised_time = (folder / "revised.blend").stat().st_mtime_ns
    image_width, image_height = 690, 471
    margin, gap, top, row = 48, 28, 150, 526
    grid_width = image_width * 2 + gap + margin * 2
    sheet = Image.new("RGB", (grid_width, top + row * 3 + margin), "#141b22")
    draw = ImageDraw.Draw(sheet)
    font_dir = Path("C:/Windows/Fonts")
    title_font = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 37)
    heading_font = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 24)
    detail_font = ImageFont.truetype(str(font_dir / "segoeui.ttf"), 19)
    draw.text((margin, 29), title, fill="#ffffff", font=title_font)
    draw.text((margin, 85), f"{before:,} source triangles", fill="#a2b4bf", font=detail_font)
    draw.text((margin + image_width + gap, 85), f"{after:,} revised triangles", fill="#84d8ba", font=detail_font)

    for index, view in enumerate(view_ids):
        y = top + row * index
        for column, state in enumerate(("before", "after")):
            x = margin + column * (image_width + gap)
            draw.text((x, y - 32), f"{display_names[view]}  /  {state.title()}",
                      fill="#e7ebef", font=heading_font)
            path = folder / f"{state}-{view}.png"
            if state == "after" and path.stat().st_mtime_ns < revised_time:
                raise ValueError(f"{path} predates the revised Blender model.")
            with Image.open(path) as frame:
                if frame.width < 600 or frame.height < 400:
                    raise ValueError(f"{path} is too small for review.")
                sheet.paste(frame.convert("RGB").resize((image_width, image_height), Image.Resampling.LANCZOS), (x, y))
    sheet.save(folder / "comparison.jpg", quality=92, subsampling=0)



def render_metal_review(folder):
    measurement = json.loads((folder / "door-surface-verification.json").read_text(encoding="utf-8"))
    font_dir = Path("C:/Windows/Fonts")
    title_font = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 35)
    detail_font = ImageFont.truetype(str(font_dir / "segoeui.ttf"), 22)
    proof = Image.new("RGB", (1740, 745), "#141b22")
    draw = ImageDraw.Draw(proof)
    draw.text((36, 22), "Cargo rickshaw | Right door sheet metal", font=title_font, fill="#ffffff")
    draw.text((36, 80), "Original panel", font=detail_font, fill="#a2b4bf")
    depth = measurement["right_door_peak_inward_depth_mm"]
    draw.text((884, 80), f"Revised panel | {depth:.2f} mm maximum modeled depth",
              font=detail_font, fill="#84d8ba")
    for x, state in ((36, "before"), (884, "after")):
        path = folder / f"{state}-door-metal.png"
        if state == "after" and path.stat().st_mtime_ns < (folder / "revised.blend").stat().st_mtime_ns:
            raise ValueError(f"{path} predates the revised cargo door.")
        with Image.open(path) as frame:
            proof.paste(frame.convert("RGB"), (x, 124))
    draw.text((36, 702), "Matching camera and grazing light. The published depth measures the model.",
              font=detail_font, fill="#a2b4bf")
    proof.save(folder / "door-metal-comparison.jpg", quality=94, subsampling=0)


def verify_workshop(slug, title, geometry_only):
    folder = ROOT / slug
    manifest = json.loads((folder / "assembly-audit.json").read_text(encoding="utf-8"))
    verify_sources(folder, manifest["sources"])
    model = folder / "Reassembled.glb"
    if digest(model) != manifest["output_sha256"]:
        raise ValueError(f"{model} has a hash mismatch.")
    blender = folder / "revised.blend"
    with blender.open("rb") as handle:
        header = handle.read(7)
        if header != b"BLENDER" and not header.startswith(bytes.fromhex("28 b5 2f fd")):
            raise ValueError(f"{blender} has an invalid Blender header.")
    model_stats = glb_stats(model)
    if model_stats["triangles"] != manifest["after_triangles"]:
        raise ValueError(f"{model} has a mismatch between the modeled and exported triangle counts.")
    if not model_stats["embedded_textures"]:
        raise ValueError(f"{model} has no baked texture.")
    for part in manifest["assembly_parts"]:
        file = folder / "parts" / part["file"]
        if digest(file) != part["sha256"]:
            raise ValueError(f"{file} has a hash mismatch.")
        count = glb_stats(file)["triangles"]
        if count != part["triangles"]:
            raise ValueError(f"{file} has a mismatch between modeled and exported triangle counts.")
    if not geometry_only:
        render_review(folder, title, manifest["before_triangles"], manifest["after_triangles"])
        if slug == "green-cargo-maxima-c":
            render_metal_review(folder)
    return {"source_triangles": manifest["before_triangles"], "parts": len(manifest["assembly_parts"]),
            "render_geometry": manifest["after_triangles"], "glb": model_stats}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--geometry-only", action="store_true")
    options = parser.parse_args()
    result = {slug: verify_workshop(slug, title, options.geometry_only) for slug, title in MODELS.items()
              if options.model in (None, slug)}
    print(json.dumps(result, indent=2))
