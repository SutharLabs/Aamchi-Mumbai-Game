"""Index the complete vehicle workshop and make matched image sheets."""
import hashlib
import json
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
MODELS = {
    "buses": {
        "classic-single": "Classic BEST single-decker",
        "classic-double": "Classic BEST double-decker",
        "electric-ac": "BEST electric AC",
    },
    "three-wheelers": {
        "bajaj-re-v1": "Bajaj RE v1",
        "bajaj-re-deluxe-v2": "Bajaj RE Deluxe v2",
        "bhushan-mumbai-auto": "Bhushan Mumbai auto",
        "green-cargo-maxima-c": "Maxima C-style cargo rickshaw",
    },
    "two-wheelers": {
        "mumbai-honda-activa-6g": "Honda Activa 6G",
        "pulsar-135-ls-2": "Bajaj Pulsar 135 LS",
        "royal-enfield-classic-350": "Royal Enfield Classic 350",
        "yamaha-rx100": "Yamaha RX100",
        "indian-bicycle": "Indian roadster bicycle",
    },
    "cars": {
        "premier-padmini": "Premier Padmini taxi",
        "wagonr-taxi": "Maruti Suzuki WagonR Tour H3 taxi",
        "ertiga-tour-m": "Maruti Suzuki Ertiga Tour M",
        "tata-ace-gold": "Tata Ace Gold Diesel",
        "hindustan-ambassador": "Hindustan Ambassador",
        "mahindra-thar": "Mahindra Thar",
        "tata-nano": "Tata Nano",
    },
    "other-two-wheelers": {
        "vinish-scooter": "Vinish retro scooter",
        "vinish-street-motorcycle": "Vinish street motorcycle",
    },
}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_gltf(path):
    with path.open("rb") as stream:
        magic, version, whole, limit, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, whole, chunk) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("Incorrect GLB header or length")
        content = json.loads(stream.read(limit))
    accessors = content["accessors"]
    meshes = content["meshes"]
    triangle_count = 0
    for mesh in meshes:
        for primitive in mesh["primitives"]:
            if primitive.get("mode", 4) == 4:
                ref = primitive.get("indices", primitive["attributes"]["POSITION"])
                triangle_count += accessors[ref]["count"] // 3
    photos = content.get("images", [])
    if not triangle_count or any("bufferView" not in photo for photo in photos):
        raise ValueError("Expected mesh geometry and embedded material maps")
    animations = sorted(animation["name"] for animation in content.get("animations", []))
    if path.parent.name == "premier-padmini":
        names = {node.get("name") for node in content["nodes"]}
        if animations != ["Access", "Drive", "Wipers"] or "Icosphere" in names:
            raise ValueError("Padmini animation set or rig export filtering needs review")
    return {"sha256": checksum(path), "glb_triangles": triangle_count,
            "meshes": len(meshes), "embedded_images": len(photos), "clips": animations}


def records(group, folder):
    if group == "buses":
        before, after, detail = "before-cabin.png", "after-cabin.png", "after-exterior.png"
        export = next(iter(folder.glob("*-revised.glb")), None)
        source = next(iter(folder.glob("*-workshop.blend")), None)
    elif group == "three-wheelers":
        before, after, detail = "before-cabin.png", "after-cabin.png", "after-exterior.png"
        export, source = folder / "Reassembled.glb", folder / "revised.blend"
    elif group == "two-wheelers":
        before, after, detail = "images/before-cockpit.png", "images/after-cockpit.png", "images/after-front.png"
        export, source = folder / "revised/Vehicle.glb", folder / "revised/Vehicle.blend"
    else:
        stem = "controls" if group == "other-two-wheelers" else "cabin"
        before, after, detail = f"before/{stem}.png", f"after/{stem}.png", "after/front.png"
        export, source = folder / "Workshop.glb", folder / "Workshop.blend"
    checks = {}
    if export and export.exists() and source and source.exists():
        checks = inspect_gltf(export)
        checks["glb"] = export.relative_to(HERE).as_posix()
        checks["blend"] = source.relative_to(HERE).as_posix()
    frames = [folder / name for name in (before, after, detail)]
    for frame in frames:
        with Image.open(frame) as picture:
            picture.verify()
    checks["frames"] = [path.relative_to(HERE).as_posix() for path in frames]
    return frames, checks


def sheet(group, rows):
    font_dir = Path("C:/Windows/Fonts")
    title = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 34)
    label = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 21)
    body = ImageFont.truetype(str(font_dir / "segoeui.ttf"), 17)
    pad, w, h, gap = 30, 409, 239, 14
    row_height = h + 55
    image = Image.new("RGB", (pad * 2 + w * 3 + gap * 2, 112 + row_height * len(rows)), "#131820")
    draw = ImageDraw.Draw(image)
    heading = {"buses": "BEST bus review", "three-wheelers": "Mumbai rickshaw review",
               "two-wheelers": "Indian motorcycle, scooter and bicycle review",
               "cars": "Mumbai cars and mini truck", "other-two-wheelers": "Fictional two-wheeler variants"}
    draw.text((pad, 22), heading[group], font=title, fill="#edf0f6")
    for index, wording in enumerate(("ORIGINAL • DETAIL VIEW", "WORKSHOP • DETAIL VIEW", "WORKSHOP • EXTERIOR")):
        draw.text((pad + index * (w + gap), 74), wording, font=body, fill="#b7c2d4")
    for row, (name, frames, checks) in enumerate(rows):
        top = 109 + row_height * row
        mesh = checks.get("glb_triangles")
        draw.text((pad, top), f"{name}   ·   {mesh:,} triangles" if mesh else name, font=label, fill="#ffdea0")
        for column, frame in enumerate(frames):
            with Image.open(frame) as picture:
                pane = ImageOps.contain(picture.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
                x = pad + column * (w + gap)
                y = top + 34
                draw.rectangle((x, y, x + w, y + h), fill="#242d3b")
                image.paste(pane, (x + (w - pane.width) // 2, y + (h - pane.height) // 2))
    image.save(HERE / f"{group}-comparison.jpg", quality=93, optimize=True)


def highlights():
    examples = (
        ("Classic BEST double-decker", "buses/classic-double/after-stairs.png"),
        ("BEST electric AC aisle", "buses/electric-ac/after-cabin.png"),
        ("Hill Road cargo rickshaw", "three-wheelers/green-cargo-maxima-c/after-exterior.png"),
        ("Royal Enfield Classic 350", "two-wheelers/royal-enfield-classic-350/images/after-front.png"),
        ("Premier Padmini taxi", "cars/premier-padmini/after/front.png"),
        ("Mahindra Thar driver cabin", "cars/mahindra-thar/after/cabin.png"),
    )
    canvas = Image.new("RGB", (1412, 1080), "#131820")
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 37)
    name_font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 20)
    draw.text((32, 19), "Aamchi Mumbai vehicle workshop", font=title, fill="#edf0f6")
    for index, (name, path) in enumerate(examples):
        left, top = 32 + index % 2 * 682, 90 + index // 2 * 326
        with Image.open(HERE / path) as image:
            frame = ImageOps.contain(image.convert("RGB"), (666, 280), Image.Resampling.LANCZOS)
        draw.rectangle((left, top, left + 665, top + 279), fill="#242d3b")
        canvas.paste(frame, (left + (666 - frame.width) // 2, top + (280 - frame.height) // 2))
        draw.text((left, top + 284), name, font=name_font, fill="#ffdea0")
    canvas.save(HERE / "workshop-highlights.jpg", quality=93, optimize=True)


def run():
    audited = {}
    errors = {}
    for group, models in MODELS.items():
        rows = []
        for key, name in models.items():
            try:
                images, checks = records(group, HERE / group / key)
                if "glb" not in checks:
                    raise ValueError("Missing Blender or GLB model")
                rows.append((name, images, checks))
                audited[key] = checks
            except (OSError, ValueError, KeyError) as error:
                errors[key] = str(error)
        if rows:
            sheet(group, rows)
    report = {"audited_count": len(audited), "vehicles": audited, "issues": errors}
    (HERE / "export-audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not errors:
        highlights()
    print(f"Checked {len(audited)} GLB exports and their comparison frames")
    for key, reason in errors.items():
        print(key, reason)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(run())
