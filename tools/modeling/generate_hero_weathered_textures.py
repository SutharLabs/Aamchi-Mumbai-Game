"""Generate weathered photorealistic Mumbai PBR textures for our Piece-by-Piece 3D Hero Assets.

Blends downloaded Poly Haven CC0 2K `chipped_concrete` / `clay_plaster` / `beige_wall_001` maps
with authentic Mumbai weathering:
  - BMC Chrome-Yellow (`#F0BE16`) & Jet-Black (`#1B1D20`) median paint with chipped concrete
    aggregate along edges, tyre scuffs, and monsoon silt base grime
  - Bandstand / B.J. Road weathered black-and-white coastal kerb with sea-salt bloom & algae
  - BMC grey & terracotta interlocking footpath paver blocks with dark sand joints
  - Engraved Bandra Wayside Cross marble plaque ("ERECTED BY THE RESIDENTS OF RANWAR...") & "INRI"
  - Marathi-primary BEST Bus Stop headers (HarfBuzz Devanagari on top, English below!)
  - Realistic Indian `धोका / DANGER 440 V` BEST/Adani electric utility box stencil decal
"""

import math
from pathlib import Path
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
CC0_TEX = ROOT / "assets/thirdparty_cc0/polyhaven/textures"
FONT_DEVA = Path("C:/Windows/Fonts/Nirmala.ttc")
FONT_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")


def load_cc0_img(tex_id, size=(1024, 1024)):
    d = CC0_TEX / tex_id
    for pat in ("*diff*.jpg", "*diff*.png", "*.jpg"):
        hits = sorted(d.glob(pat))
        if hits:
            return Image.open(hits[0]).convert("RGB").resize(size, Image.Resampling.LANCZOS)
    return Image.new("RGB", size, (140, 138, 132))


def fbm_gray(w, h, seed=1, octaves=(6, 16, 40, 96)):
    rng = random.Random(seed)
    acc = None
    weight = 0.0
    amp = 0.5
    for freq in octaves:
        raw = bytes(rng.randrange(256) for _ in range(freq * freq))
        g = Image.frombytes("L", (freq, freq), raw).resize((w, h), Image.Resampling.BICUBIC)
        if acc is None:
            acc = g
            weight = amp
        else:
            acc = Image.blend(acc, g, amp / (weight + amp))
            weight += amp
        amp *= 0.5
    return acc


def make_weathered_bmc_paint(base_rgb, out_path, seed=11, coastal_salt=False):
    """Paint BMC chrome-yellow / jet-black pigment over real CC0 chipped concrete with edge chips & silt."""
    W = H = 1024
    conc = load_cc0_img("chipped_concrete", (W, H))
    conc_l = conc.convert("L")
    paint = Image.new("RGB", (W, H), tuple(int(c * 255) for c in base_rgb))
    grain = ImageEnhance.Contrast(conc_l).enhance(1.35).point(lambda v: int(155 + v * 0.48))
    paint = ImageChops.multiply(paint, grain.convert("RGB"))

    raw_conc = ImageEnhance.Brightness(conc).enhance(0.92)
    n1 = fbm_gray(W, H, seed=seed)
    n2 = fbm_gray(W, H, seed=seed + 77, octaves=(8, 22, 56, 128))

    chip_mask = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(chip_mask)
    rng = random.Random(seed + 19)
    for _ in range(190):
        side = rng.choice(("top", "left", "right", "mid"))
        if side == "top":
            cx, cy = rng.randint(0, W), rng.randint(0, 130)
            rx, ry = rng.randint(14, 60), rng.randint(8, 34)
        elif side == "left":
            cx, cy = rng.randint(0, 82), rng.randint(0, H)
            rx, ry = rng.randint(8, 32), rng.randint(16, 62)
        elif side == "right":
            cx, cy = rng.randint(W - 82, W), rng.randint(0, H)
            rx, ry = rng.randint(8, 32), rng.randint(16, 62)
        else:
            cx, cy = rng.randint(60, W - 60), rng.randint(120, H - 140)
            rx, ry = rng.randint(8, 38), rng.randint(6, 22)
        dr.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=rng.randint(160, 255))
    chip_mask = chip_mask.filter(ImageFilter.GaussianBlur(7))
    chip_mask = ImageChops.multiply(chip_mask, n2.point(lambda v: 255 if v > 118 else int(v * 0.78)))
    col = Image.composite(raw_conc, paint, chip_mask)

    silt_grad = Image.new("L", (W, H), 0)
    s_dr = ImageDraw.Draw(silt_grad)
    for y in range(int(H * 0.62), H):
        t = max(0.0, (y - H * 0.62) / (H * 0.38))
        s_dr.line([(0, y), (W, y)], fill=int((t ** 1.45) * 235))
    for _ in range(18):
        sy = rng.randint(int(H * 0.42), int(H * 0.88))
        sx0 = rng.randint(0, W - 180)
        sx1 = sx0 + rng.randint(90, 280)
        s_dr.line([(sx0, sy), (sx1, sy + rng.randint(-12, 12))], fill=rng.randint(120, 200), width=rng.randint(8, 22))
    silt_grad = ImageChops.multiply(silt_grad.filter(ImageFilter.GaussianBlur(5)), n1.point(lambda v: int(130 + v * 0.49)))
    col = Image.composite(Image.new("RGB", (W, H), (42, 39, 34)), col, silt_grad)

    drips = Image.new("L", (W, H), 0)
    d_dr = ImageDraw.Draw(drips)
    for _ in range(42):
        dx = rng.randint(10, W - 10)
        dl = rng.randint(120, 560)
        d_dr.line([(dx, 0), (dx + rng.randint(-8, 8), dl)], fill=rng.randint(35, 92), width=rng.randint(4, 14))
    drips = drips.filter(ImageFilter.GaussianBlur(6))
    col = Image.composite(Image.new("RGB", (W, H), (30, 29, 26)), col, drips)

    if coastal_salt:
        salt_m = n2.point(lambda v: int((v - 165) * 2.1) if v > 165 else 0)
        col = Image.composite(Image.new("RGB", (W, H), (222, 220, 212)), col, salt_m)
        alg_grad = Image.new("L", (W, H), 0)
        a_dr = ImageDraw.Draw(alg_grad)
        for y in range(int(H * 0.72), H):
            t = max(0.0, (y - H * 0.72) / (H * 0.28))
            a_dr.line([(0, y), (W, y)], fill=int((t ** 1.2) * 185))
        alg_m = ImageChops.multiply(alg_grad, n1.point(lambda v: 255 if v > 110 else int(v * 0.7)))
        col = Image.composite(Image.new("RGB", (W, H), (26, 40, 22)), col, alg_m)

    col.save(out_path, quality=92)
    print(f"[HeroTex] Saved {out_path.name}")


def make_bmc_interlocking_pavers(out_path):
    """Authentic Mumbai BMC grey & faded-terracotta interlocking footpath concrete pavers."""
    W = H = 1024
    conc = load_cc0_img("chipped_concrete", (W, H)).convert("L")
    im = Image.new("RGB", (W, H), (46, 44, 40))
    dr = ImageDraw.Draw(im)
    rng = random.Random(505)
    pw, ph = 128, 64
    for row in range(H // ph + 1):
        ox = (pw // 2) if (row % 2 == 1) else 0
        for col_i in range(-1, W // pw + 2):
            x0, y0 = col_i * pw + ox + 4, row * ph + 4
            x1, y1 = x0 + pw - 8, y0 + ph - 8
            is_red = ((row + col_i) % 3 == 0)
            if is_red:
                r = rng.randint(128, 152); g = rng.randint(78, 96); b = rng.randint(68, 82)
            else:
                v = rng.randint(132, 162)
                r, g, b = v, v - rng.randint(2, 6), v - rng.randint(5, 11)
            dr.rounded_rectangle([x0, y0, x1, y1], radius=5, fill=(r, g, b), outline=(86, 82, 76), width=2)
    grain = ImageEnhance.Contrast(conc).enhance(1.25).point(lambda v: int(168 + v * 0.36))
    im = ImageChops.multiply(im, grain.convert("RGB"))
    grime = fbm_gray(W, H, seed=606).point(lambda v: int(195 + v * 0.24))
    im = ImageChops.multiply(im, grime.convert("RGB"))
    im.save(out_path, quality=92)
    print(f"[HeroTex] Saved {out_path.name}")


def make_bandra_cross_limewash(out_path):
    """Weathered Bandra white limewash plaster with dark monsoon rain streaks & subtle peeling."""
    W = H = 1024
    clay = load_cc0_img("clay_plaster", (W, H)).convert("L")
    base = Image.new("RGB", (W, H), (226, 221, 212))
    grain = ImageEnhance.Contrast(clay).enhance(1.18).point(lambda v: int(192 + v * 0.25))
    im = ImageChops.multiply(base, grain.convert("RGB"))
    rng = random.Random(919)
    drips = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(drips)
    for _ in range(38):
        x = rng.randint(15, W - 15)
        l = rng.randint(180, 640)
        dr.line([(x, 0), (x + rng.randint(-10, 10), l)], fill=rng.randint(36, 92), width=rng.randint(6, 18))
    drips = drips.filter(ImageFilter.GaussianBlur(8))
    im = Image.composite(Image.new("RGB", (W, H), (68, 70, 58)), im, drips)
    im.save(out_path, quality=92)
    print(f"[HeroTex] Saved {out_path.name}")


def make_cross_plaques():
    """Engraved Bandra Heritage Wayside Cross marble dedication plaque + INRI scroll."""
    im = Image.new("RGB", (768, 384), (214, 209, 200))
    dr = ImageDraw.Draw(im)
    dr.rectangle([14, 14, 754, 370], outline=(108, 100, 92), width=6)
    dr.rectangle([26, 26, 742, 358], outline=(146, 138, 128), width=2)
    f_lg = ImageFont.truetype(str(FONT_BOLD), 38)
    f_md = ImageFont.truetype(str(FONT_BOLD), 26)
    f_sm = ImageFont.truetype(str(FONT_BOLD), 22)
    lines = [
        ("HOLY CROSS", f_lg, 50, (78, 32, 26)),
        ("ERECTED BY THE RESIDENTS OF", f_md, 118, (48, 44, 40)),
        ("RANWAR & WARODA ROAD, BANDRA", f_md, 162, (48, 44, 40)),
        ("RESTORED  1962  -  BANDRA WEST", f_sm, 222, (82, 72, 64)),
        ("PRAY FOR US", f_md, 282, (78, 32, 26)),
    ]
    for txt, font, y, col in lines:
        bb = dr.textbbox((0, 0), txt, font=font)
        tw = bb[2] - bb[0]
        dr.text(((768 - tw) // 2, y), txt, font=font, fill=col)
    n = fbm_gray(768, 384, seed=909).point(lambda v: int(205 + v * 0.20))
    im = ImageChops.multiply(im, n.convert("RGB"))
    soot = Image.new("L", (768, 384), 0)
    s_dr = ImageDraw.Draw(soot)
    for y in range(115):
        s_dr.line([(0, y), (768, y)], fill=int(((1.0 - y / 115.0) ** 1.5) * 105))
    im = Image.composite(Image.new("RGB", (768, 384), (36, 32, 28)), im, soot)
    im.save(TEX_DIR / "bandra_cross_plaque.png")

    inri = Image.new("RGB", (256, 128), (210, 204, 194))
    dr2 = ImageDraw.Draw(inri)
    dr2.rectangle([8, 8, 248, 120], outline=(104, 96, 88), width=4)
    f_inri = ImageFont.truetype(str(FONT_BOLD), 58)
    bb = dr2.textbbox((0, 0), "I.N.R.I.", font=f_inri)
    dr2.text(((256 - (bb[2] - bb[0])) // 2, 30), "I.N.R.I.", font=f_inri, fill=(54, 44, 38))
    inri.save(TEX_DIR / "bandra_cross_inri.png")
    print("[HeroTex] Saved bandra_cross_plaque.png + bandra_cross_inri.png")


def make_marathi_first_best_headers_and_adverts():
    """Upgrade BEST bus stop headers (Marathi PRIMARY on top) + believable Mumbai flex-print adverts!"""
    stops = [
        ("st_peters", "सेंट पीटर्स चर्च", "ST. PETER'S CHURCH  |  HILL RD, BANDRA (W)", "मार्ग / ROUTES: 211  |  214  |  222  |  A-211"),
        ("bandstand", "बँडस्टँड प्रोमेनेड", "BANDSTAND PROMENADE  |  B.J. RD, BANDRA (W)", "मार्ग / ROUTES: 211  |  214  |  A-211"),
        ("hill_road", "हिल रोड जंक्शन", "HILL ROAD JUNCTION  |  BANDRA (W)", "मार्ग / ROUTES: 211  |  222  |  A-211  |  C-1"),
    ]
    W, H = 1536, 256
    f_mr = ImageFont.truetype(str(FONT_DEVA), 68, index=1)
    f_en = ImageFont.truetype(str(FONT_BOLD), 36)
    f_rt = ImageFont.truetype(str(FONT_DEVA), 26, index=1)
    f_logo = ImageFont.truetype(str(FONT_BOLD), 56)
    f_logo_mr = ImageFont.truetype(str(FONT_DEVA), 32, index=1)

    for slug, mr_name, en_name, routes in stops:
        im = Image.new("RGB", (W, H), (168, 20, 24))
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle([18, 18, 256, 178], radius=12, fill=(246, 244, 240))
        dr.text((58, 30), "BEST", font=f_logo, fill=(168, 20, 24))
        dr.text((92, 108), "बेस्ट", font=f_logo_mr, fill=(168, 20, 24), layout_engine=ImageFont.Layout.RAQM)
        dr.text((292, 14), mr_name, font=f_mr, fill=(252, 248, 240), layout_engine=ImageFont.Layout.RAQM)
        dr.text((294, 118), en_name, font=f_en, fill=(250, 232, 178))
        dr.rectangle([0, 192, W, H], fill=(238, 236, 230))
        dr.text((28, 206), routes + "   •   बृहन्मुंबई विद्युत पुरवठा व परिवहन उपक्रम", font=f_rt,
                fill=(30, 32, 36), layout_engine=ImageFont.Layout.RAQM)
        n = fbm_gray(W, H, seed=700 + len(slug)).point(lambda v: int(212 + v * 0.17))
        im = ImageChops.multiply(im, n.convert("RGB"))
        im.save(TEX_DIR / f"best_stop_header_{slug}.png")

    # Believable printed Mumbai outdoor flex adverts (replacing geometric placeholder!)
    ads = [
        ("st_peters", (22, 54, 104), (242, 186, 36), "बँडस्टँड हेरिटेज वॉक", "BANDRA WEST", "FESTIVAL OF LIGHTS", "Hill Rd • Ranwar • Chapel Rd", "BMC & MUMBAI TOURISM"),
        ("bandstand", (18, 78, 66),  (250, 204, 62), "स्वच्छ मुंबई • सुंदर मुंबई", "KEEP BANDRA CLEAN", "WET & DRY WASTE", "Use Green & Blue BMC Bins", "BRIHANMUMBAI MUNICIPAL CORP."),
        ("hill_road", (118, 22, 34), (252, 214, 96), "मुंबई चहा व बेकरी महोत्सव", "HILL ROAD MARKET", "FRESH IRANI CHAI & PAV", "Open Daily 7 AM - 11 PM", "BANDRA SHOPKEEPERS ASSOC."),
    ]
    AW, AH = 512, 768
    fa_mr = ImageFont.truetype(str(FONT_DEVA), 32, index=1, layout_engine=ImageFont.Layout.RAQM)
    fa_lg = ImageFont.truetype(str(FONT_BOLD), 36)
    fa_md = ImageFont.truetype(str(FONT_BOLD), 26)
    fa_sm = ImageFont.truetype(str(FONT_BOLD), 20)
    for slug, bg, acc, mr_h, en_h, sub, loc, foot in ads:
        im = Image.new("RGB", (AW, AH), bg)
        dr = ImageDraw.Draw(im)
        for y in range(180, 560):
            t = (y - 180) / 380.0
            r = int(bg[0] * (1 - t * 0.4) + acc[0] * t * 0.55)
            g = int(bg[1] * (1 - t * 0.4) + acc[1] * t * 0.50)
            b = int(bg[2] * (1 - t * 0.5) + acc[2] * t * 0.35)
            dr.line([(20, y), (AW - 20, y)], fill=(min(255, r), min(255, g), min(255, b)))
        dr.rectangle([16, 16, AW - 16, AH - 16], outline=acc, width=5)
        dr.rectangle([28, 34, AW - 28, 126], fill=acc)
        # Center every text line inside safe margins so ZERO letters ever clip ("KEEP BANDRA CLEAN" fits 100%!)
        for txt, font, y_p, fill_c in (
            (mr_h, fa_mr, 58, (22, 24, 28)),
            (en_h, fa_lg, 212, (252, 248, 240)),
            (sub,  fa_md, 274, acc),
        ):
            bb = dr.textbbox((0, 0), txt, font=font)
            dr.text((max(36, (AW - (bb[2] - bb[0])) // 2), y_p), txt, font=font, fill=fill_c)
        dr.polygon([(40, 520), (190, 355), (218, 355), (260, 520)], fill=(20, 28, 42))
        for k in range(7):
            dr.line([(204, 370 + k * 14), (60 + k * 24, 520)], fill=(242, 232, 210), width=2)
            dr.line([(204, 370 + k * 14), (440 - k * 24, 520)], fill=(242, 232, 210), width=2)
        dr.rectangle([28, 540, AW - 28, 640], fill=(245, 242, 234))
        for txt, font, y_p, fill_c in ((loc, fa_md, 574, (28, 30, 34)), (foot, fa_sm, 678, (238, 232, 218))):
            bb = dr.textbbox((0, 0), txt, font=font)
            dr.text((max(34, (AW - (bb[2] - bb[0])) // 2), y_p), txt, font=font, fill=fill_c)
        n = fbm_gray(AW, AH, seed=750 + len(slug)).point(lambda v: int(196 + v * 0.23))
        im = ImageChops.multiply(im, n.convert("RGB"))
        im.save(TEX_DIR / f"best_stop_advert_{slug}.png")
    print("[HeroTex] Updated Marathi-first BEST headers + realistic Mumbai flex adverts (3 stops)")


def make_mumbai_danger_plate():
    """Authentic Indian `धोका / DANGER 440 V` weathered tin electric-box plate for Poly Haven utility_box_01."""
    W, H = 512, 384
    im = Image.new("RGB", (W, H), (235, 228, 212))
    dr = ImageDraw.Draw(im)
    dr.rectangle([10, 10, W - 10, H - 10], outline=(190, 26, 22), width=10)
    dr.rectangle([20, 20, W - 20, 118], fill=(190, 26, 22))
    f_mr = ImageFont.truetype(str(FONT_DEVA), 64, index=1)
    f_en = ImageFont.truetype(str(FONT_BOLD), 56)
    f_sm = ImageFont.truetype(str(FONT_BOLD), 36)
    dr.text((156, 28), "धोका", font=f_mr, fill=(250, 246, 240), layout_engine=ImageFont.Layout.RAQM)
    dr.text((126, 146), "DANGER", font=f_en, fill=(190, 26, 22))
    dr.text((124, 226), "440 VOLTS", font=f_en, fill=(28, 28, 30))
    dr.text((88, 304), "BEST / ADANI ELEC.", font=f_sm, fill=(44, 46, 52))
    n = fbm_gray(W, H, seed=811).point(lambda v: int(196 + v * 0.23))
    im = ImageChops.multiply(im, n.convert("RGB"))
    im.save(TEX_DIR / "mumbai_danger_440v.png")
    print("[HeroTex] Saved mumbai_danger_440v.png")


def make_matched_shop_interiors():
    """Generate 3 additional category-accurate Bandra shop interiors so NO restaurant/pharmacy shows a chaat counter!
      - shop_interior_05.png: Warm Bandra Bistro / Sizzler & Grill dining room (Kobe Sizzlers, Jimme's, Old Street)
      - shop_interior_06.png: Bright Green/White Mumbai Chemist & Pharmacy (Al Medica, Shree Ganesh, Bandra Medical)
      - shop_interior_07.png: Bandra Boutique / Sarees / Footwear display racks (Kala Niketan, Retroz, Hill Rd Footwear)
    """
    W, H = 768, 512
    f_lg = ImageFont.truetype(str(FONT_BOLD), 32)
    f_sm = ImageFont.truetype(str(FONT_BOLD), 20)

    # 05: Warm Bandra Bistro / Sizzler & Grill Dining Room
    im = Image.new("RGB", (W, H), (56, 38, 28))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 92], fill=(42, 28, 22))         # dark timber ceiling
    dr.rectangle([0, 380, W, H], fill=(82, 62, 46))        # warm wooden floor
    # Warm backlit amber wall panels + framed Bandra vintage photos + hanging warm pendant lamps!
    for gx in (110, 384, 658):
        dr.line([(gx, 0), (gx, 115)], fill=(26, 22, 20), width=4)
        dr.ellipse([gx - 38, 105, gx + 38, 152], fill=(252, 212, 126), outline=(142, 92, 34), width=3)
    # Dark wood shelving & warm dining booths
    for sy in (176, 246, 316):
        dr.rectangle([50, sy, W - 50, sy + 14], fill=(96, 62, 36))
    for bx in range(72, W - 80, 74):
        dr.rounded_rectangle([bx, 134, bx + 42, 176], radius=4, fill=(142, 86, 46), outline=(58, 36, 22), width=2)
        dr.rounded_rectangle([bx + 8, 204, bx + 38, 246], radius=6, fill=(186, 132, 64))
    # Dining tables with crisp white runners & warm candlelight
    for tx in (86, 310, 534):
        dr.rectangle([tx, 336, tx + 150, 390], fill=(224, 214, 198), outline=(92, 64, 42), width=3)
        dr.rectangle([tx + 12, 390, tx + 26, 468], fill=(64, 40, 24))
        dr.rectangle([tx + 124, 390, tx + 138, 468], fill=(64, 40, 24))
    dr.text((224, 44), "BANDRA GRILL & DINING", font=f_lg, fill=(246, 210, 126))
    im.save(TEX_DIR / "shop_interior_05.png")

    # 06: Bright Mumbai Chemist & Medical Pharmacy
    im = Image.new("RGB", (W, H), (228, 238, 234))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 86], fill=(20, 116, 76))        # bright pharmacy header green
    dr.rectangle([0, 386, W, H], fill=(198, 208, 206))     # clean ceramic tile floor
    # Green pharmacy cross + bold text
    dr.rectangle([62, 18, 92, 72], fill=(248, 252, 250))
    dr.rectangle([48, 32, 106, 58], fill=(248, 252, 250))
    dr.text((132, 26), "CHEMIST & DRUGGIST • RX 24 HRS", font=f_lg, fill=(248, 252, 250))
    # Neatly stocked white medicine shelves with colorful pill/syrup cartons
    rng = random.Random(6061)
    box_cols = ((214, 62, 54), (42, 124, 186), (36, 152, 92), (236, 182, 42), (124, 78, 162), (240, 242, 246))
    for sy in (152, 218, 284, 350):
        dr.rectangle([32, sy, W - 32, sy + 10], fill=(154, 168, 166))
        for bx in range(44, W - 64, 38):
            bh = rng.randint(32, 52)
            bw = rng.randint(24, 34)
            dr.rectangle([bx, sy - bh, bx + bw, sy], fill=rng.choice(box_cols), outline=(96, 104, 108), width=1)
    dr.rectangle([160, 358, W - 160, 446], fill=(244, 248, 246), outline=(24, 118, 78), width=4)
    dr.text((266, 390), "DISPENSING COUNTER", font=f_sm, fill=(22, 98, 66))
    im.save(TEX_DIR / "shop_interior_06.png")

    # 07: Bandra Boutique / Ethnic Apparel & Footwear Showcase
    im = Image.new("RGB", (W, H), (222, 212, 198))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 82], fill=(78, 26, 48))
    dr.rectangle([0, 396, W, H], fill=(166, 148, 128))
    dr.text((196, 24), "BANDRA BOUTIQUE & APPAREL", font=f_lg, fill=(248, 214, 128))
    fab_cols = ((176, 34, 54), (218, 156, 32), (34, 96, 128), (112, 42, 118), (28, 116, 76), (206, 94, 42))
    dr.line([(48, 134), (W - 48, 134)], fill=(184, 152, 84), width=6)
    for k, rx in enumerate(range(68, W - 90, 56)):
        c = fab_cols[k % len(fab_cols)]
        dr.polygon([(rx + 22, 136), (rx + 4, 178), (rx, 348), (rx + 46, 348), (rx + 42, 178)], fill=c, outline=(52, 34, 34))
    for sx in (64, 290, 516):
        dr.rectangle([sx, 360, sx + 178, 412], fill=(96, 62, 42))
    im.save(TEX_DIR / "shop_interior_07.png")

    # 08: Mumbai Frankie & Kathi Roll Grill Counter (Dedicated for Tibbs Frankies / Shawarma House — NO Pani Puri!)
    im = Image.new("RGB", (W, H), (142, 32, 24))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 88], fill=(176, 28, 22))
    dr.rectangle([28, 14, W - 28, 76], fill=(248, 206, 44))
    dr.text((112, 28), "HOT FRANKIES • ROLLS • TAVA GRILL", font=f_lg, fill=(142, 22, 18))
    dr.rectangle([0, 392, W, H], fill=(96, 86, 78))
    # Stainless steel tawa grill hood + warm backlit menu board + vertical rotisserie counter!
    dr.rectangle([48, 114, W - 48, 232], fill=(32, 34, 38), outline=(242, 194, 48), width=4)
    dr.text((78, 132), "PANEER FRANKIE    Rs. 90      CHICKEN TIKKA ROLL   Rs. 130", font=f_sm, fill=(252, 246, 228))
    dr.text((78, 176), "SCHEZWAN FRANKIE  Rs. 100     EGG CHEESE FRANKIE   Rs. 110", font=f_sm, fill=(250, 212, 86))
    dr.rectangle([48, 266, W - 48, 418], fill=(186, 192, 196), outline=(72, 76, 82), width=4)
    dr.ellipse([120, 286, 320, 392], fill=(42, 40, 38), outline=(120, 124, 128), width=4)  # Hot cast-iron tawa
    dr.rectangle([420, 290, 660, 390], fill=(238, 226, 196), outline=(112, 92, 64), width=3)  # Foil-wrapped rolls tray
    im.save(TEX_DIR / "shop_interior_08.png")

    # 03: Mumbai General Provisions / Kirana & Optics Store (NO "24x7 CHEMIST" — Pharmacy belongs strictly to 06!)
    im = Image.new("RGB", (W, H), (228, 222, 210))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 80], fill=(32, 72, 114))
    dr.text((156, 22), "PROVISIONS • DAIRY • GENERAL STORES", font=f_lg, fill=(250, 218, 86))
    dr.rectangle([0, 394, W, H], fill=(154, 144, 132))
    pack_cols = ((208, 48, 38), (242, 186, 36), (34, 132, 76), (38, 96, 172), (196, 98, 32), (236, 234, 224))
    for sy in (148, 216, 284, 352):
        dr.rectangle([28, sy, W - 28, sy + 10], fill=(116, 86, 56))
        for bx in range(42, W - 64, 42):
            bh = rng.randint(36, 54)
            bw = rng.randint(26, 36)
            dr.rectangle([bx, sy - bh, bx + bw, sy], fill=rng.choice(pack_cols), outline=(64, 54, 48), width=1)
    im.save(TEX_DIR / "shop_interior_03.png")

    # 09: Bandra Heritage Bookstore & Stationery Depot (Dedicated for St. Peter's Books — ZERO Chemist sign!)
    im = Image.new("RGB", (W, H), (218, 206, 186))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 82], fill=(42, 62, 84))
    dr.text((168, 24), "BOOKS • STATIONERY • ART PRINTS", font=f_lg, fill=(248, 214, 122))
    dr.rectangle([0, 396, W, H], fill=(128, 92, 62))
    spine_cols = ((146, 34, 36), (32, 78, 124), (36, 108, 66), (196, 142, 34), (92, 48, 108), (186, 82, 34), (54, 62, 74))
    for sy in (152, 222, 292, 362):
        dr.rectangle([26, sy, W - 26, sy + 12], fill=(96, 62, 36))
        bx = 38
        while bx < W - 48:
            bw = rng.randint(12, 22)
            bh = rng.randint(42, 60)
            dr.rectangle([bx, sy - bh, bx + bw, sy], fill=rng.choice(spine_cols), outline=(42, 34, 28), width=1)
            bx += bw + 2
    im.save(TEX_DIR / "shop_interior_09.png")

    # 10: Bandra East Indian / Goan Kitchen (Dedicated for Jimme's Kitchen — unique from Bistro 05!)
    im = Image.new("RGB", (W, H), (222, 198, 168))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, 86], fill=(92, 30, 26))
    dr.text((126, 24), "EAST INDIAN & GOAN HOME KITCHEN", font=f_lg, fill=(248, 212, 118))
    dr.rectangle([0, 392, W, H], fill=(118, 72, 46))
    # Checkerboard Portuguese-Bandra floor & tiled kitchen backsplash + warm pendant lamps + menu chalkboard!
    for tx in range(36, W - 36, 48):
        for ty in (110, 158):
            c = (232, 224, 206) if ((tx // 48 + ty // 48) % 2 == 0) else (44, 108, 114)
            dr.rectangle([tx, ty, tx + 44, ty + 44], fill=c, outline=(182, 174, 158))
    dr.rectangle([52, 224, 370, 374], fill=(28, 36, 34), outline=(168, 122, 58), width=4)
    dr.text((74, 244), "SORPOTEL & SANNAS   Rs. 260", font=f_sm, fill=(248, 232, 186))
    dr.text((74, 286), "BOMBIL FRY • PRAWN CURRY", font=f_sm, fill=(246, 204, 92))
    dr.text((74, 328), "VINDALOO • CHICKEN CAFREAL", font=f_sm, fill=(248, 232, 186))
    # Brass handi & dining counter on right
    dr.rectangle([410, 250, W - 48, 386], fill=(142, 86, 48), outline=(74, 42, 24), width=3)
    for hx in (455, 565, 665):
        dr.ellipse([hx - 34, 286, hx + 34, 346], fill=(198, 152, 54), outline=(108, 76, 22), width=3)
    im.save(TEX_DIR / "shop_interior_10.png")
    print("[HeroTex] Saved shop_interior_03/05/06/07/08/09/10.png (incl. Goan Kitchen & Bookstore!)")


def clean_chapel_mural_floating_label():
    """Re-weather chapel_mural_wrapped.png cleanly from .orig without the floating 'BANDRA DEC 2026' box!"""
    orig = TEX_DIR / "chapel_mural_wrapped.orig.png"
    dst = TEX_DIR / "chapel_mural_wrapped.png"
    if not orig.is_file():
        return
    im = Image.open(orig).convert("RGB")
    W, H = im.size
    # Blend natural subtle Bandra plaster grain & lower monsoon damp without ANY fake pasted date badge!
    pl = load_cc0_img("clay_plaster", (W, H)).convert("L")
    grain = ImageEnhance.Contrast(pl).enhance(1.15).point(lambda v: int(188 + v * 0.28))
    im = ImageChops.multiply(im, grain.convert("RGB"))
    # Clean weathered Bandra plaster on right-hand return (x > 72%) so M05 has zero duplicate mural copy
    ret = Image.new("RGB", (W, H), (198, 186, 166))
    ret = ImageChops.multiply(ret, grain.convert("RGB"))
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    x0 = int(W * 0.72)
    for x in range(x0, W):
        t = min(1.0, (x - x0) / max(1.0, W * 0.03))
        md.line([(x, 0), (x, H)], fill=int(t * 255))
    im = Image.composite(ret, im, mask)
    # Soft natural bottom monsoon dampness fade
    damp = Image.new("L", (W, H), 0)
    dd = ImageDraw.Draw(damp)
    for y in range(int(H * 0.78), H):
        t = max(0.0, (y - H * 0.78) / (H * 0.22))
        dd.line([(0, y), (W, y)], fill=int((t ** 1.4) * 145))
    damp = ImageChops.multiply(damp, fbm_gray(W, H, seed=555))
    im = Image.composite(Image.new("RGB", (W, H), (44, 52, 38)), im, damp)
    im.save(dst)
    print("[HeroTex] Cleaned chapel_mural_wrapped.png (removed floating DEC 2026 label!)")


def main():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    make_weathered_bmc_paint((0.95, 0.76, 0.04), TEX_DIR / "bmc_divider_yellow_weathered.jpg", seed=101)
    make_weathered_bmc_paint((0.10, 0.10, 0.11), TEX_DIR / "bmc_divider_black_weathered.jpg", seed=102)
    make_weathered_bmc_paint((0.84, 0.82, 0.78), TEX_DIR / "bj_coastal_kerb_white.jpg", seed=201, coastal_salt=True)
    make_weathered_bmc_paint((0.13, 0.13, 0.14), TEX_DIR / "bj_coastal_kerb_black.jpg", seed=202, coastal_salt=True)
    make_bmc_interlocking_pavers(TEX_DIR / "bmc_interlock_pavers.jpg")
    make_bandra_cross_limewash(TEX_DIR / "bandra_cross_limewash.jpg")
    make_cross_plaques()
    make_marathi_first_best_headers_and_adverts()
    make_mumbai_danger_plate()
    make_matched_shop_interiors()
    clean_chapel_mural_floating_label()


if __name__ == "__main__":
    main()
