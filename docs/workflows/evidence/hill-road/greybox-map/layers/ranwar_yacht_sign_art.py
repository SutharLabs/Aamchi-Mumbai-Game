"""Draw original Yacht fascia and window graphics from the dated street photos."""

import math
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFont, features


def lettering(draw, font_file, label, at, size, weight, width, color, shadow, language="en"):
    font = ImageFont.truetype(font_file, size, layout_engine=ImageFont.Layout.RAQM)
    font.set_variation_by_axes([weight, width])
    opts = {"font": font, "direction": "ltr", "language": language, "anchor": "mt"}
    x, y = at
    draw.text((x + 5, y + 8), label, fill=shadow, **opts)
    draw.text((x, y), label, fill=color, **opts)


def fascia(font_file):
    rng = random.Random(754290)
    width, height = 1200, 400
    cloud = Image.frombytes("L", (28, 14), rng.randbytes(28 * 14)).resize((width, height), Image.Resampling.BICUBIC)
    data = cloud.tobytes()
    pixels = bytearray()
    for row in range(height):
        light = 0.86 + 0.14 * row / (height - 1)
        for value in data[row * width:(row + 1) * width]:
            noise = 0.020 * (value / 255 - 0.5) + rng.uniform(-0.013, 0.013)
            pixels.extend(round(255 * (base * light + noise)) for base in (0.12, 0.44, 0.66))
    sign = Image.frombytes("RGB", (width, height), bytes(pixels))
    draw = ImageDraw.Draw(sign)
    draw.rectangle((10, 4, width - 11, height - 5), outline=(41, 109, 149), width=5)
    for x in (34, width - 35):
        for top in (25, height - 32):
            draw.ellipse((x, top, x + 7, top + 7), fill=(126, 145, 141))
    for _ in range(120):
        x = rng.randrange(8, width - 12)
        top = rng.choice((rng.randrange(5, 20), rng.randrange(height - 22, height - 5)))
        draw.line((x, top, x + rng.randrange(1, 7), top), fill=(105, 130, 135))
    lettering(draw, font_file, "यॉट", (614, 24), 208, 800, 98,
              (250, 246, 230), (25, 58, 78), "mr")
    # Three rounded crests and similar proportions to the formed white wave.
    curve = [(x, round(243 + 13 * math.sin((x - 449) * math.tau / 105))) for x in range(449, 766)]
    draw.line([(x + 4, y + 6) for x, y in curve], fill=(28, 64, 83), width=20)
    draw.line(curve, fill=(244, 241, 227), width=19)
    lettering(draw, font_file, "YACHT", (329, 276), 116, 900, 88,
              (249, 246, 228), (26, 60, 80))
    lettering(draw, font_file, "RESTO BAR", (824, 300), 82, 875, 90,
              (226, 47, 59), (86, 37, 59))
    return sign


def window_panel(font_file):
    panel = Image.new("RGB", (600, 850), (31, 37, 46))
    draw = ImageDraw.Draw(panel)
    draw.line(((16, 837), (111, 758), (159, 713), (247, 671), (305, 620),
               (363, 530), (425, 509), (519, 455), (570, 371)), fill=(64, 99, 151), width=21)
    draw.polygon(((12, 772), (99, 724), (178, 676), (219, 624), (285, 589),
                  (334, 540), (368, 461), (403, 440), (485, 426), (551, 398),
                  (575, 349), (528, 360), (452, 359), (379, 382), (334, 391),
                  (277, 495), (219, 546), (178, 578), (137, 647), (90, 671), (12, 720)),
                 fill=(204, 174, 97))
    # Dark vessel-shaped interruption is drawn from scratch, as is the trim.
    silhouette = ((192, 772), (194, 602), (205, 570), (245, 541), (248, 497), (262, 464),
                  (285, 457), (310, 470), (327, 505), (329, 539), (374, 579), (381, 612), (381, 774))
    draw.polygon(silhouette, fill=(40, 46, 55), outline=(116, 105, 82), width=3)
    lettering(draw, font_file, "150", (417, 551), 73, 700, 69,
              (222, 193, 128), (48, 44, 40))
    lettering(draw, font_file, "YEARS", (503, 578), 35, 700, 73,
              (218, 187, 119), (48, 44, 40))
    lettering(draw, font_file, "OF HERITAGE", (469, 635), 30, 700, 73,
              (218, 187, 119), (48, 44, 40))
    # Small gold mark on the other side of the ribbon.
    draw.polygon(((38, 584), (61, 584), (67, 633), (57, 648), (55, 664),
                  (65, 672), (33, 672), (43, 664), (41, 649), (32, 630)),
                 fill=(205, 176, 100), outline=(230, 201, 118), width=2)
    draw.arc((37, 605, 62, 635), 22, 320, fill=(55, 49, 42), width=3)
    draw.arc((39, 618, 60, 644), 200, 470, fill=(55, 49, 42), width=3)
    return panel


def main():
    if not features.check_feature("raqm"):
        raise RuntimeError("Pillow needs RAQM to shape the Marathi name.")
    layer = Path(__file__).resolve().parent
    font_file = layer.parents[5] / "prototype/startup/art/NotoSansDevanagari.ttf"
    fascia(font_file).save(layer / "tex/ranwar_yacht_sign.png", optimize=True)
    window_panel(font_file).save(layer / "tex/ranwar_yacht_windows.png", optimize=True)


if __name__ == "__main__":
    main()
