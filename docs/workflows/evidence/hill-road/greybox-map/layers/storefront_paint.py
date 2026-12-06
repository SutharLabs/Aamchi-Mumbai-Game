"""Create original storefront paint for Hill Road, Chapel Road and Veronica Street.

Study references establish scale and paint placement. The painted imagery is
created here and the figure is extended from the existing original game mural.
Run with Pillow and NumPy installed after changing the source compositions.
"""

from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


TEXTURES = Path(__file__).resolve().with_name("tex")
IVORY = (248, 222, 167)


def star(draw, x, y, radius, color):
    points = []
    for segment in range(16):
        angle = segment * pi / 8
        reach = radius if segment % 2 == 0 else radius * (0.24 if segment % 4 == 1 else 0.37)
        points.append((x + cos(angle) * reach, y + sin(angle) * reach))
    draw.polygon(points, fill=color)


def letters(draw, words, box, color, *, tilt=False):
    left, top, right, bottom = box
    family = "arialbi.ttf" if tilt else "arialbd.ttf"
    glyphs = Path(r"C:\Windows\Fonts") / family
    size = bottom - top
    while size > 18:
        font = ImageFont.truetype(str(glyphs), size)
        bounds = draw.textbbox((0, 0), words, font=font)
        if bounds[2] - bounds[0] <= right - left and bounds[3] - bounds[1] <= bottom - top:
            break
        size -= 2
    x = (left + right - bounds[2] - bounds[0]) / 2
    y = (top + bottom - bounds[3] - bounds[1]) / 2
    draw.text((x + 2, y + 3), words, font=font, fill=(106, 63, 62))
    draw.text((x, y), words, font=font, fill=color)


def finish(canvas, seed, *, slats=False):
    """Put grain, roll marks and pale chips into the painted surface."""
    rng = np.random.default_rng(seed)
    height, width = canvas.height, canvas.width
    paper = np.array(canvas, dtype=np.float32)
    noise = rng.normal(0, 3.0, (height, width))
    faded = np.asarray(Image.fromarray(rng.integers(74, 215, (12, 15), dtype=np.uint8))
                       .resize((width, height), Image.Resampling.BICUBIC), dtype=np.float32)
    noise += (faded - 135) * 0.14
    if slats:
        roll = np.linspace(0, height - 1, height) % 21
        noise += np.where(roll < 3.0, -18.0, np.where(roll < 6.0, 11.0, 0.0))[:, None]
    paper += noise[..., None]
    image = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for _ in range(90):
        x, y = int(rng.integers(0, width)), int(rng.integers(0, height))
        r, g, b = image.getpixel((x, y))
        color = (min(255, r + 24), min(255, g + 17), min(255, b + 11))
        draw.line((x, y, x + int(rng.integers(2, 15)), y + int(rng.integers(-2, 3))), fill=color, width=1)
    return image


def old_street():
    fascia = Image.new("RGB", (1024, 128), (219, 163, 55))
    draw = ImageDraw.Draw(fascia)
    draw.rectangle((7, 6, 1016, 121), outline=(121, 66, 41), width=4)
    draw.rectangle((15, 12, 1008, 115), outline=(251, 210, 111), width=2)
    star(draw, 51, 65, 25, (110, 43, 44))
    star(draw, 973, 64, 25, (110, 43, 44))
    letters(draw, "OLD STREET CAFE & BAR", (95, 23, 929, 105), (51, 39, 31))
    finish(fascia, 97).save(TEXTURES / "old_street_fascia_paint.png", optimize=True)

    rose = Image.new("RGB", (424, 768), (157, 65, 91))
    draw = ImageDraw.Draw(rose)
    draw.polygon(((0, 0), (424, 0), (424, 430), (304, 500), (160, 436), (0, 500)), fill=(188, 81, 106))
    draw.arc((31, 27, 394, 729), 0, 360, fill=(214, 114, 126), width=8)
    draw.arc((50, 64, 376, 702), 190, 350, fill=(232, 138, 139), width=4)
    for x, y, radius in ((81, 132, 21), (341, 145, 30), (215, 639, 31), (104, 544, 16), (324, 557, 22)):
        star(draw, x, y, radius, (229, 162, 148))
    for index, words in enumerate(("good thoughts", "good words", "good deeds")):
        top = 230 + index * 81
        letters(draw, words, (42, top, 382, top + 63), IVORY, tilt=True)
    finish(rose, 95).save(TEXTURES / "old_street_pink_paint.png", optimize=True)

    blue = Image.new("RGB", (400, 768), (40, 68, 122))
    draw = ImageDraw.Draw(blue)
    draw.ellipse((34, 157, 366, 491), fill=(49, 89, 146), outline=(108, 142, 181), width=6)
    for step in range(18):
        angle = step * pi / 9
        draw.line((200 + cos(angle) * 176, 324 + sin(angle) * 176,
                   200 + cos(angle) * 190, 324 + sin(angle) * 190), fill=(196, 153, 89), width=4)
    draw.arc((63, 482, 337, 681), 192, 350, fill=(108, 142, 181), width=4)
    for x, y in ((99, 132), (329, 514), (122, 579), (262, 607), (300, 98)):
        star(draw, x, y, 15, (224, 187, 119))
    letters(draw, "IT'S ALL", (65, 260, 335, 334), IVORY, tilt=True)
    letters(draw, "GOOD", (64, 334, 336, 417), IVORY)
    finish(blue, 96, slats=True).save(TEXTURES / "old_street_blue_paint.png", optimize=True)


def chapel():
    height = 648
    width = 1664
    canvas = Image.new("RGB", (width, height), (145, 71, 99))
    draw = ImageDraw.Draw(canvas)
    # Long diagonal ribbons and tile emblems carry the painting around the return.
    colors = ((86, 67, 122), (193, 105, 88), (212, 139, 112), (82, 120, 115), (121, 63, 101))
    for x in range(-155, width, 78):
        column = (x + 155) // 78
        draw.polygon(((x, 0), (x + 73, 0), (x + 250, height), (x + 156, height)),
                     fill=colors[column % len(colors)])
    draw.polygon(((0, 506), (211, 402), (480, 475), (879, 395), (1199, 459),
                  (width, 364), (width, height), (0, height)), fill=(60, 102, 110))
    draw.line(((0, 548), (219, 470), (478, 533), (831, 469), (1150, 512), (width, 422)),
              fill=(153, 166, 129), width=10)
    for x, y in ((62, 342), (129, 186), (1148, 279), (1301, 305), (1414, 375), (1538, 282)):
        # Original geometric flourishes use the warm dress / textile tones in the lane.
        draw.arc((x - 69, y - 75, x + 69, y + 75), 180, 357, fill=(232, 163, 111), width=8)
        for r, color in ((54, (130, 57, 77)), (43, IVORY), (35, (192, 82, 72)), (20, (232, 164, 109))):
            draw.polygon(((x, y - r), (x + r, y), (x, y + r), (x - r, y)), fill=color)
        star(draw, x, y, 10, (118, 73, 91))
    with (Image.open(TEXTURES / "ranwar_village_mural.png") as original,
          Image.open(TEXTURES / "ranwar_village_mural_face.png") as portrait):
        figure = original.convert("RGB")
        # Register the refined portrait to the original skin, with the hair and scene coming from the base painting.
        face = Image.new("L", figure.size)
        ImageDraw.Draw(face).polygon(((241, 143), (252, 118), (289, 99), (327, 103),
                                       (348, 128), (361, 151), (369, 165), (360, 181),
                                       (354, 205), (344, 221), (317, 225), (290, 220),
                                       (268, 203), (244, 182)), fill=255)
        figure.paste(portrait.resize(figure.size, Image.Resampling.LANCZOS),
                     mask=face.filter(ImageFilter.GaussianBlur(3.5)))
        figure = figure.resize((926, height), Image.Resampling.LANCZOS)
        mask = np.broadcast_to(np.minimum(np.arange(926), np.arange(925, -1, -1)), (height, 926))
        mask = Image.fromarray(np.clip(mask * 255 / 31, 0, 255).astype(np.uint8))
        canvas.paste(figure, (246, 0), mask)
    finish(canvas, 27).save(TEXTURES / "chapel_mural_wrapped.png", optimize=True)


def veronicas():
    ink, lemon, tomato = (41, 35, 69), (248, 190, 68), (213, 68, 69)
    aqua, indigo, cream = (96, 170, 149), (68, 99, 152), (249, 226, 182)
    mural = Image.new("RGB", (1400, 484), indigo)
    draw = ImageDraw.Draw(mural)
    draw.polygon(((0, 0), (513, 0), (396, 142), (285, 410), (0, 420)), fill=lemon)
    draw.polygon(((401, 133), (547, 0), (958, 0), (872, 193), (748, 407), (312, 410)), fill=tomato)
    draw.polygon(((972, 0), (1400, 0), (1400, 426), (772, 411)), fill=aqua)
    draw.polygon(((0, 380), (374, 398), (867, 383), (1400, 407), (1400, 484), (0, 484)), fill=ink)
    draw.line(((0, 363), (365, 374), (783, 362), (1400, 386)), fill=cream, width=12)
    draw.polygon(((146, 222), (179, 210), (213, 198), (264, 190), (311, 211), (345, 237), (306, 255),
                  (263, 270), (210, 264), (176, 247)), fill=cream, outline=ink, width=10)
    draw.ellipse((221, 194, 285, 265), fill=indigo, outline=ink, width=6)
    draw.ellipse((240, 208, 271, 252), fill=ink)
    draw.ellipse((243, 212, 255, 226), fill=cream)
    for pos in ((175, 198, 155, 171), (213, 183, 206, 152), (255, 177, 256, 139), (298, 186, 309, 153)):
        draw.line(pos, fill=ink, width=9)
    for x, y, radius, ink_color in ((105, 116, 29, tomato), (396, 289, 26, cream), (859, 126, 28, lemon),
                                     (911, 274, 27, indigo), (1320, 81, 38, lemon), (1238, 265, 39, ink)):
        star(draw, x, y, radius, ink_color)
    draw.arc((987, 222, 1200, 358), 195, 355, fill=ink, width=10)
    draw.arc((1021, 244, 1163, 331), 195, 350, fill=cream, width=13)
    letters(draw, "Hey!", (52, 20, 375, 143), indigo, tilt=True)
    letters(draw, "VERONICA'S", (450, 148, 875, 267), cream, tilt=True)
    letters(draw, "RANWAR", (965, 82, 1290, 222), ink)
    letters(draw, "SANDWICH SHOP", (497, 400, 911, 465), cream)
    finish(mural, 115).save(TEXTURES / "veronicas_gable_mural.png", optimize=True)

    shutter = Image.new("RGB", (440, 490), indigo)
    draw = ImageDraw.Draw(shutter)
    draw.polygon(((0, 285), (122, 248), (283, 290), (440, 252), (440, 490), (0, 490)), fill=lemon)
    draw.line(((0, 285), (122, 248), (283, 290), (440, 252)), fill=cream, width=8)
    for x, radius in ((132, 95), (310, 90)):
        draw.arc((x - radius, 64, x + radius, 264), 190, 345, fill=aqua, width=8)
        star(draw, x, 154, 30, cream)
    letters(draw, "COFFEE", (28, 338, 411, 458), ink, tilt=True)
    finish(shutter, 116, slats=True).save(TEXTURES / "veronicas_shutter_paint.png", optimize=True)

    door = Image.new("RGB", (262, 496), tomato)
    draw = ImageDraw.Draw(door)
    draw.arc((14, 134, 245, 378), 0, 360, fill=ink, width=8)
    for x, y, radius in ((128, 199, 38), (72, 280, 23), (188, 275, 21), (123, 370, 29)):
        star(draw, x, y, radius, cream)
    letters(draw, "JUDE", (40, 31, 226, 106), cream)
    letters(draw, "BAKERY", (27, 419, 233, 470), cream)
    finish(door, 117).save(TEXTURES / "veronicas_red_panel_paint.png", optimize=True)


if __name__ == "__main__":
    old_street()
    chapel()
    veronicas()
