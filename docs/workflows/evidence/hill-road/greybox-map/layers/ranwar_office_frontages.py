"""Verified office identification on the mapped Milagres and MET frontages."""

import math
from pathlib import Path

from hill_road_devanagari_art import paste_shaped_text


MILAGRES_WAY = 227896982
MILAGRES_FRONT = ((16.459, -104.0737), (18.2378, -120.5503))
MILAGRES_DIRECTORY_OFFSET = 0.225
MILAGRES_SIGN = "office_milagres_model_bank.png"
MET_SIGN = "office_met_spandrels.png"
TEXTURES = Path(__file__).resolve().with_name("tex")
BACKWARDS_UV = ((1, 0), (0, 0), (0, 1), (1, 1))
MET_BANDS = (5.52, 8.69, 11.86, 15.03)


def build(collection):
    """Mark the verified second-floor administrative tenant above the existing entrance."""
    from L2_facades import Bucket, Frame, M

    a, b = MILAGRES_FRONT
    length = math.dist(a, b)
    tangent = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    frame = Frame(a, tangent, (tangent[1], -tangent[0]))
    # The blank second-floor strip clears the existing window hoods here.
    mid = length * 0.5 + MILAGRES_DIRECTORY_OFFSET
    back = Bucket("Office_Milagres_Plaque_Case",
                  M("office_milagres_casing", (0.30, 0.15, 0.16), 0.67))
    plaque = Bucket("Office_Milagres_Model_Coop",
                    M("office_milagres_model_bank", (1, 1, 1), 0.67, tex=MILAGRES_SIGN))
    frame.box(back, mid - 1.04, mid + 1.04, 8.405, 8.785, -.018, .128, "FLRTBK")
    frame.quad(plaque, mid - 1.015, mid + 1.015, 8.425, 8.765, .131, uv=BACKWARDS_UV)
    objects = []
    for name, part in (("MilagresPlaqueCase", back), ("MilagresModelCoop", plaque)):
        obj = part.build(collection)
        obj.name = f"V1_Office_{name}"
        obj["office_site_osm_way"] = MILAGRES_WAY
        objects.append(obj)
    return objects


def build_met_identity(collection, frame, center):
    """Continue the observed lower floor ribbons across the MET atrium."""
    from L2_facades import Bucket, M

    concrete = Bucket("Office_MET_Central_Spandrels", M("vaidya_MET_Concrete", (.87, .855, .81), .88))
    graphics = Bucket("Office_MET_Identity", M("office_met_spandrels", (1, 1, 1), .88, tex=MET_SIGN))
    left, right = center - 5.10, center + 5.10
    for index, y in enumerate(MET_BANDS):
        frame.box(concrete, left, right, y, y + .67, .04, .62, "FLRTB")
        frame.box(concrete, left, right, y + .65, y + 1.73, .04, .647, "FLRTB")
        # A narrow strip of the atlas supplies each floor's raised-letter appearance.
        v0, v1 = (index * 128 + 1) / 512, (index * 128 + 127) / 512
        frame.quad(graphics, left + .026, right - .026, y + .68, y + 1.71, .650,
                   uv=((1, v0), (0, v0), (0, v1), (1, v1)))
    objects = []
    for name, part in (("METSpandrels", concrete), ("METIdentity", graphics)):
        obj = part.build(collection)
        obj.name = f"V1_Office_{name}"
        obj["vaidya_section"] = "architecture"
        objects.append(obj)
    return objects


def paint_met():
    from PIL import Image, ImageDraw

    wall = (222, 218, 207)
    image = Image.new("RGB", (1280, 512), wall)
    draw = ImageDraw.Draw(image)
    dark = (52, 49, 45)
    serif = Path("C:/Windows/Fonts/georgiab.ttf")
    signs = (
        ("BHUJBAL KNOWLEDGE CITY", "en", 0, (321, 36, 959, 99), None, serif),
        ("मुंबई एज्युकेशनल ट्रस्ट", "mr", 256, (382, 30, 898, 95), (650, 92), None),
        ("MUMBAI EDUCATIONAL TRUST", "en", 384, (298, 36, 982, 96), (675, 88), None),
    )
    for label, language, offset, bounds, axes, font in signs:
        x0, y0, x1, y1 = bounds
        args = {"font_file": font} if font else {}
        paste_shaped_text(image, label, language, (159, 151, 137),
                          (x0 + 3, offset + y0 + 3, x1 + 3, offset + y1 + 3), axes, **args)
        paste_shaped_text(image, label, language, dark,
                          (x0, offset + y0, x1, offset + y1), axes, **args)
    copper = (139, 94, 82)
    draw.arc((595, 139, 685, 235), 18, 164, fill=copper, width=5)
    draw.arc((609, 156, 671, 219), 18, 165, fill=copper, width=4)
    draw.line(((608, 180), (640, 201), (672, 180), (671, 198), (640, 219), (609, 198), (608, 180)),
              fill=copper, width=5)
    draw.ellipse((618, 151, 635, 169), outline=copper, width=3)
    draw.ellipse((645, 151, 662, 169), outline=copper, width=3)
    draw.line(((640, 143), (640, 184)), fill=copper, width=4)
    draw.line(((617, 232), (664, 232)), fill=copper, width=3)
    image.save(TEXTURES / MET_SIGN, optimize=True)


def paint_milagres():
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1280, 218), (236, 226, 215))
    draw = ImageDraw.Draw(image)
    red = (116, 26, 43)
    draw.rectangle((6, 6, 1273, 211), outline=red, width=4)
    draw.rectangle((24, 20, 202, 197), fill=(239, 215, 211), outline=(176, 115, 116), width=2)
    for x in (45, 88, 131):
        for y in (39, 78, 117):
            draw.rectangle((x, y, x + 32, y + 31), fill=(210, 159, 166))
    draw.line(((41, 161), (102, 53), (91, 122), (145, 62), (137, 125), (186, 52)),
              fill=red, width=8, joint="curve")
    serif = Path("C:/Windows/Fonts/georgia.ttf")
    paste_shaped_text(image, "मॉडेल को-ऑप. बँक लि.", "mr", red, (243, 27, 999, 92), (640, 84))
    paste_shaped_text(image, "MODEL CO-OP. BANK LTD.", "en", red, (242, 110, 1166, 163), font_file=serif)
    paste_shaped_text(image, "ADMINISTRATIVE OFFICE  ·  2ND FLOOR", "en", (74, 58, 51),
                      (244, 174, 1160, 198), (610, 88))
    image.save(TEXTURES / MILAGRES_SIGN, optimize=True)


if __name__ == "__main__":
    paint_met()
    paint_milagres()
