"""Generate authentic weathered Mumbai Marathi+English textures for all 4 BEST Bus Stop Variants:
  - Hanging Marathi Devanagari route-number plate (`best_stops_01`/`06` style: black & red Limited routes!)
  - Classic pentagon-bottomed enameled BEST pole grid sign (`best_stops_03`/`05` style!)
  - 2025/2026 Mumbai Smart Digital LED arrival matrix (`पुढील बस / NEXT BUS: 211 - 3 MIN`)
  - Heritage Red BEST fascia & Smart MUPI digital Bandra poster
"""

from pathlib import Path
import random

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
FONT_DEVA = Path("C:/Windows/Fonts/Nirmala.ttc")
FONT_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")


def fbm_gray(w, h, seed=1, octaves=(6, 16, 40)):
    rng = random.Random(seed)
    acc = None
    weight = 0.0
    amp = 0.5
    for freq in octaves:
        raw = bytes(rng.randrange(256) for _ in range(freq * freq))
        g = Image.frombytes("L", (freq, freq), raw).resize((w, h), Image.Resampling.BICUBIC)
        acc = g if acc is None else Image.blend(acc, g, amp / (weight + amp))
        weight += amp
        amp *= 0.5
    return acc


def make_hanging_marathi_route_plate():
    """Directly modeled from Wikimedia real photo `best_bus_stops_01.jpg`:
    Brushed white/silver enamel hanging plate with Devanagari route numbers (regular black, Limited in red!)."""
    W, H = 1280, 256
    im = Image.new("RGB", (W, H), (226, 224, 218))
    dr = ImageDraw.Draw(im)
    dr.rectangle([6, 6, W - 6, H - 6], outline=(112, 114, 118), width=4)
    f_r = ImageFont.truetype(str(FONT_DEVA), 62, index=1, layout_engine=ImageFont.Layout.RAQM)
    row1 = [("२११,", (22, 24, 26)), (" २१४,", (188, 28, 26)), (" २२२,", (22, 24, 26)),
            (" अ-२११,", (188, 28, 26)), (" सी-१,", (22, 24, 26)), (" ८३,", (22, 24, 26)), (" ८४ मर्या.", (188, 28, 26))]
    row2 = [("२०२,", (22, 24, 26)), (" ३२१ मर्या.,", (188, 28, 26)), (" ४२२,", (22, 24, 26)),
            (" २२०,", (22, 24, 26)), (" ए-२१४", (188, 28, 26))]
    for y_pos, row in ((28, row1), (136, row2)):
        x = 34
        for tok, col in row:
            dr.text((x, y_pos), tok, font=f_r, fill=col)
            bb = dr.textbbox((0, 0), tok, font=f_r)
            x += (bb[2] - bb[0]) + 10
    # Authentic outdoor Mumbai weathering
    n = fbm_gray(W, H, seed=4101).point(lambda v: int(188 + v * 0.26))
    im = ImageChops.multiply(im, n.convert("RGB"))
    im.save(TEX_DIR / "best_hanging_routes_marathi.png")
    print("[BusVariantTex] Saved best_hanging_routes_marathi.png")


def make_classic_pole_grid_sign():
    """Directly modeled from Wikimedia real photos `best_bus_stops_03.jpg` & `05.jpg`:
    Iconic red-framed yellow/white enameled BEST pole sign with Marathi header + 3x4 route grid tiles!"""
    W, H = 512, 768
    im = Image.new("RGB", (W, H), (236, 232, 220))
    dr = ImageDraw.Draw(im)
    # Red outer enamel rim & top yellow/red BEST header banner
    dr.rectangle([0, 0, W, H], outline=(168, 22, 24), width=18)
    dr.rectangle([18, 18, W - 18, 148], fill=(168, 22, 24))
    dr.rectangle([18, 148, W - 18, 256], fill=(242, 198, 42))
    f_mr_lg = ImageFont.truetype(str(FONT_DEVA), 56, index=1, layout_engine=ImageFont.Layout.RAQM)
    f_mr_md = ImageFont.truetype(str(FONT_DEVA), 38, index=1, layout_engine=ImageFont.Layout.RAQM)
    f_en_sm = ImageFont.truetype(str(FONT_BOLD), 28)
    f_cell  = ImageFont.truetype(str(FONT_DEVA), 40, index=1, layout_engine=ImageFont.Layout.RAQM)

    dr.text((130, 26), "बेस्ट  BEST", font=f_mr_lg, fill=(252, 248, 240))
    dr.text((152, 92), "बस थांबा", font=f_mr_md, fill=(252, 224, 128))
    dr.text((74, 158), "वांद्रे (प) • वरॊडा रोड", font=f_mr_md, fill=(24, 24, 28))
    dr.text((92, 212), "BANDRA (W) • WARODA RD", font=f_en_sm, fill=(142, 20, 22))

    # 3x4 enameled route-number tile grid (matching best_bus_stops_03.jpg!)
    routes = ["२११", "२१४", "२२२", "A-211", "C-1", "८३", "८४", "२०२", "२२०", "४२२", "३२१", ""]
    gx0, gy0, cw, ch = 36, 280, 146, 110
    for idx, rt in enumerate(routes):
        c, r = idx % 3, idx // 3
        x0, y0 = gx0 + c * cw, gy0 + r * ch
        dr.rectangle([x0, y0, x0 + cw - 8, y0 + ch - 8], fill=(244, 242, 236), outline=(52, 54, 58), width=4)
        if rt:
            col = (176, 24, 24) if idx in (1, 3, 10) else (24, 26, 30)
            bb = dr.textbbox((0, 0), rt, font=f_cell)
            dr.text((x0 + (cw - 8 - (bb[2] - bb[0])) // 2, y0 + 24), rt, font=f_cell, fill=col)

    n = fbm_gray(W, H, seed=4102).point(lambda v: int(186 + v * 0.27))
    im = ImageChops.multiply(im, n.convert("RGB"))
    im.save(TEX_DIR / "best_pole_grid_sign.png")
    print("[BusVariantTex] Saved best_pole_grid_sign.png")


def make_smart_led_arrival_board():
    """2025/2026 Mumbai BEST Smart Digital Bus Shelter glowing amber/green LED live arrival matrix."""
    W, H = 1280, 256
    im = Image.new("RGB", (W, H), (14, 16, 18))
    dr = ImageDraw.Draw(im)
    # Subtle LED dot-matrix background grid
    for x in range(8, W, 12):
        dr.line([(x, 8), (x, H - 8)], fill=(22, 24, 28), width=1)
    for y in range(8, H, 12):
        dr.line([(8, y), (W - 8, y)], fill=(22, 24, 28), width=1)
    dr.rectangle([6, 6, W - 6, H - 6], outline=(58, 62, 68), width=5)
    f_mr = ImageFont.truetype(str(FONT_DEVA), 44, index=1, layout_engine=ImageFont.Layout.RAQM)
    f_en = ImageFont.truetype(str(FONT_BOLD), 40)
    f_tm = ImageFont.truetype(str(FONT_BOLD), 44)
    dr.text((34, 22), "बँडस्टँड / BANDSTAND  •  पुढील बस / NEXT BUS", font=f_mr, fill=(255, 176, 28))
    dr.line([(24, 88), (W - 24, 88)], fill=(96, 64, 16), width=3)
    dr.text((36, 108), "211   CUFFE PARADE / कफ परेड", font=f_mr, fill=(255, 198, 42))
    dr.text((1020, 112), "3 MIN", font=f_tm, fill=(84, 255, 112))
    dr.text((36, 176), "A-211 AC  BANDRA STN (W) / वांद्रे स्थानक", font=f_mr, fill=(255, 198, 42))
    dr.text((1020, 180), "7 MIN", font=f_tm, fill=(255, 166, 36))
    im.save(TEX_DIR / "best_smart_led_display.png")
    print("[BusVariantTex] Saved best_smart_led_display.png")


if __name__ == "__main__":
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    make_hanging_marathi_route_plate()
    make_classic_pole_grid_sign()
    make_smart_led_arrival_board()
