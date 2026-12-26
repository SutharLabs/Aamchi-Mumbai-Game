"""Lay out matched renders and link them to the models they depict."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
MODELS = (
    ("mumbai-honda-activa-6g", "Honda Activa 6G DLX", "Beam, stop and starter switches"),
    ("pulsar-135-ls-2", "Bajaj Pulsar 135 LS", "Analogue tachometer, LCD and cast alloy"),
    ("royal-enfield-classic-350", "Royal Enfield Classic 350", "Mechanical speedometer, ignition and pillion saddle"),
    ("yamaha-rx100", "Yamaha RX100", "Three-part instrument panel and main switch"),
    ("indian-bicycle", "Indian step-through bicycle", "Press-steel chain case and front brake linkage"),
)


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)


def paint_pair(canvas, model, shot, y, content_width, height):
    directory = ROOT / model / "images"
    for index, stage in enumerate(("before", "after")):
        photo = Image.open(directory / f"{stage}-{shot}.png").convert("RGB")
        if shot == "painted-detail":
            minimum = 115 if model == "mumbai-honda-activa-6g" else 208
            photo = photo.crop((18, minimum, 782, 560))
        x = 32 + index * (content_width + 18)
        photo = ImageOps.contain(photo, (content_width, height), Image.Resampling.LANCZOS)
        canvas.paste(photo, (x+(content_width-photo.width)//2, y))


def individual():
    width = 1400
    per = (width - 82) // 2
    review_label = (("front", "Front three-quarter"), ("rear", "Rear three-quarter"),
                    ("side", "Drive-side profile"), ("painted-detail", "Rider controls"))
    for key, name, description in MODELS:
        canvas = Image.new("RGB", (width, 2070), (24, 28, 34))
        draw = ImageDraw.Draw(canvas)
        draw.text((32, 22), name, font=font(49), fill=(237, 242, 250))
        draw.text((32, 78), description, font=font(24), fill=(168, 183, 197))
        for x, label in ((32, "Source model"), (50 + per, "Revised model")):
            draw.text((x, 123), label, font=font(24), fill=(224, 193, 139))
        for number, (shot, label) in enumerate(review_label):
            y = 164 + 473 * number
            draw.text((32, y), label, font=font(22), fill=(204, 217, 229))
            paint_pair(canvas, key, shot, y+30, per, 430)
        canvas.save(ROOT / key / "images" / "comparison.jpg", quality=91, optimize=True)


def overview():
    width, height = 1400, 1750
    per = (width - 82) // 2
    canvas = Image.new("RGB", (width, height), (24, 28, 34))
    draw = ImageDraw.Draw(canvas)
    draw.text((32, 24), "Mumbai two-wheelers", font=font(51), fill=(237, 242, 250))
    draw.text((32, 85), "Source model", font=font(25), fill=(224, 193, 139))
    draw.text((50+per, 85), "Revised model", font=font(25), fill=(224, 193, 139))
    for index, (key, name, description) in enumerate(MODELS):
        y = 128 + 321 * index
        draw.text((32, y), name, font=font(28), fill=(237, 242, 250))
        draw.text((45+per, y+5), description, font=font(23), fill=(168, 183, 197))
        shot = "side" if key == "indian-bicycle" else "painted-detail"
        paint_pair(canvas, key, shot, y+39, per, 267)
    canvas.save(ROOT / "two-wheeler-comparison.jpg", quality=91, optimize=True)


def iteration_panels():
    for key, name, _ in MODELS:
        root = ROOT / key / "iterations"
        source, final = root / "source", root / "final"
        destinations = list(sorted(final.glob("*.png")))
        if len(destinations) != 10:
            raise RuntimeError(f"Expected ten reviewed regions for {key}, found {len(destinations)}")
        width, height = 1100, 4320
        canvas = Image.new("RGB", (width, height), (24,28,34))
        draw = ImageDraw.Draw(canvas)
        draw.text((35,23), name, font=font(43), fill=(237,242,250))
        draw.text((35,86), "SOURCE", font=font(24), fill=(224,193,139))
        draw.text((560,86), "REVISED", font=font(24), fill=(224,193,139))
        for index, after in enumerate(destinations):
            y = 124 + 418*index
            label = after.stem.replace("-", " ").title()
            draw.text((35,y), label, font=font(22), fill=(222,228,237))
            for col, file in enumerate((source/after.name, after)):
                view = ImageOps.contain(Image.open(file).convert("RGB"), (499,377), Image.Resampling.LANCZOS)
                canvas.paste(view,(35+525*col, y+31))
        canvas.save(root / "ten-view-review.jpg", quality=90, optimize=True)


def metal_panels():
    width, height = 1400, 2840
    canvas = Image.new("RGB", (width,height), (24,28,34))
    draw = ImageDraw.Draw(canvas)
    draw.text((35,22), "Paint and metal under grazing light", font=font(44), fill=(237,242,250))
    labels = ("Source model", "Revised model")
    for side, label in enumerate(labels):
        draw.text((35+677*side,86), label, font=font(24), fill=(224,193,139))
    for index, (key, name, _) in enumerate(MODELS):
        y = 121 + index*538
        draw.text((35,y), name, font=font(29), fill=(237,242,250))
        paint_pair(canvas,key,"grazing-light",y+38,659,483)
    canvas.save(ROOT / "metal-finish-comparison.jpg", quality=91, optimize=True)


if __name__ == "__main__":
    import sys

    individual()
    overview()
    if "--iterations" in sys.argv:
        iteration_panels()
    if "--metal" in sys.argv:
        metal_panels()
