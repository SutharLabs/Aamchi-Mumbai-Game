"""Paint the photographed western Hill Road signs with shaped lettering."""

from pathlib import Path
from random import Random


MARATHI_NAME = "मेहबूब स्टूडिओज़"
ENGLISH_NAME = "MEHBOOB STUDIOS"
PLATE_TEXTURE = "mehboob_studios_gate_sign.png"
OLD_STREET_NAME = "ओल्ड स्ट्रीट कॅफे अँड बार"
NOSTALGIA_NAME = "नॉस्टाल्जिया"
NOSTALGIA_TEXTURE = "nostalgia_bilingual_fascia.png"
TEXTURES = Path(__file__).resolve().with_name("tex")
FONT_FILE = TEXTURES.parents[6] / "prototype/startup/art/NotoSansDevanagari.ttf"


def paste_shaped_text(image, label, language, color, bounds, axes=None, font_file=FONT_FILE):
    from PIL import Image, ImageDraw, ImageFont, features

    if not features.check_feature("raqm"):
        raise RuntimeError("Pillow needs RAQM to shape the Devanagari signs.")

    font = ImageFont.truetype(font_file, 256, layout_engine=ImageFont.Layout.RAQM)
    if axes is not None:
        font.set_variation_by_axes(list(axes))
    opts = {"font": font, "direction": "ltr", "language": language}
    left, top, right, bottom = font.getbbox(label, direction="ltr", language=language)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), label, fill=255, **opts)
    x0, y0, x1, y1 = bounds
    glyphs = mask.crop(mask.getbbox()).resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
    image.paste(color, (x0, y0), glyphs)


def paint_studio():
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1024, 564), (229, 227, 219))
    draw = ImageDraw.Draw(image)
    draw.rectangle((5, 5, 1018, 558), outline=(199, 199, 190), width=3)
    paste_shaped_text(image, MARATHI_NAME, "mr", (155, 34, 38), (32, 66, 993, 314), (560, 83))
    paste_shaped_text(image, ENGLISH_NAME, "en", (28, 45, 83), (32, 373, 993, 525), (615, 62.5))
    image.save(TEXTURES / PLATE_TEXTURE, optimize=True)


def paint_old_street():
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1152, 138), (55, 46, 38))
    draw = ImageDraw.Draw(image)
    draw.rectangle((3, 3, 1148, 134), outline=(102, 82, 56), width=2)
    rng = Random(98)
    for _ in range(260):
        x, y = rng.randrange(4, 1148), rng.randrange(4, 134)
        shade = rng.randrange(51, 63)
        draw.line((x, y, x + rng.randrange(2, 8), y), fill=(shade, shade - 9, shade - 15))
    paste_shaped_text(image, OLD_STREET_NAME, "mr", (208, 174, 98), (50, 15, 1103, 122), (610, 91))
    image.save(TEXTURES / "old_street_marathi_paint.png", optimize=True)


def paint_nostalgia():
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1600, 128), (94, 69, 61))
    draw = ImageDraw.Draw(image)
    rng = Random(931)
    for _ in range(520):
        x, y = rng.randrange(1600), rng.randrange(128)
        shade = rng.randrange(83, 104)
        draw.line((x, y, x + rng.randrange(12, 141), y), fill=(shade, shade - 23, shade - 31))
    draw.rectangle((4, 3, 1595, 125), outline=(56, 40, 35), width=3)
    draw.rectangle((9, 7, 1590, 121), outline=(132, 100, 81), width=2)
    gold = (214, 179, 107)
    for x in (58, 675, 1540):
        draw.ellipse((x - 12, 66, x + 14, 92), fill=(46, 35, 27))
        draw.ellipse((x - 13, 63, x + 13, 89), fill=gold)
    serif = Path("C:/Windows/Fonts/georgia.ttf")
    for label, language, shape, axes, family in (
        (NOSTALGIA_NAME, "mr", (111, 24, 619, 103), (610, 90), FONT_FILE),
        ("Nostalgia", "en", (736, 22, 1477, 108), None, serif),
    ):
        x0, y0, x1, y1 = shape
        paste_shaped_text(image, label, language, (46, 35, 28), (x0 + 3, y0 + 5, x1 + 3, y1 + 5),
                          axes, family)
        paste_shaped_text(image, label, language, gold, shape, axes, family)
    image.save(TEXTURES / NOSTALGIA_TEXTURE, optimize=True)


if __name__ == "__main__":
    paint_studio()
    paint_old_street()
    paint_nostalgia()
