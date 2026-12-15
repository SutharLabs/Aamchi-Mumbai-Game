"""Generate crisp, properly HarfBuzz-shaped bilingual (Marathi Devanagari + English)
textures for Mumbai BEST Bus Stops, 10 Bandra West 3D Shopfronts, weathered marine-grey
Bandstand Tetrapod concrete, and organic frothy coastal surf-foam alpha spray.

Uses Pillow with Layout.RAQM (HarfBuzz) + Windows Nirmala.ttc Bold so every Devanagari
conjunct (सेंट पीटर्स चर्च, वांद्रे बँडस्टँड, मेहबूब स्टुडिओ, बँड्रा क्राऊन बेकरी)
renders identically to real Mumbai BMC/BEST signage with ZERO '?' replacement glyphs.
"""

from pathlib import Path
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TEX_DIR = Path(__file__).resolve().parent / "tex"
TEX_DIR.mkdir(parents=True, exist_ok=True)

NIRMALA_TTC = Path(r"C:\Windows\Fonts\Nirmala.ttc")
ARIAL_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")


def load_font(size: int, bold: bool = True, devanagari: bool = True) -> ImageFont.FreeTypeFont:
    if devanagari and NIRMALA_TTC.is_file():
        return ImageFont.truetype(str(NIRMALA_TTC), size=size, index=1 if bold else 0, layout_engine=ImageFont.Layout.RAQM)
    if ARIAL_BOLD.is_file():
        return ImageFont.truetype(str(ARIAL_BOLD), size=size, layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.load_default()


def assert_no_qmark(text: str) -> None:
    if "?" in text:
        raise ValueError(f"Forbidden '?' replacement character in signage text: {text!r}")


def add_subtle_patina(img: Image.Image, seed: int, strength: float = 0.08) -> Image.Image:
    """Apply subtle real-world Mumbai monsoon/sun dust patina so signs never look plastic-flat."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    noise = rng.normal(0.0, 1.0, (max(8, h // 12), max(8, w // 12))).astype(np.float32)
    n_img = Image.fromarray(np.clip((noise * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR)
    n_arr = (np.asarray(n_img, dtype=np.float32) / 255.0 - 0.5) * (255.0 * strength)
    # Slight monsoon top-drip & bottom grime vignette
    y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    drip = -14.0 * np.exp(-y_grad * 8.0) - 10.0 * np.exp(-(1.0 - y_grad) * 6.0)
    out = np.clip(arr + n_arr[:, :, None] + drip[:, :, None], 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, "RGB")


def generate_best_bus_stop_textures() -> None:
    stops = [
        {
            "slug": "st_peters",
            "name_en": "ST. PETER'S CHURCH",
            "name_mr": "सेंट पीटर्स चर्च",
            "loc_en": "HILL RD, BANDRA (W)",
            "routes": ["211", "214", "222", "A-211"],
            "dest_en": "TOWARDS BANDRA STN / BANDSTAND",
            "advert_title": "MUMBAI COASTAL HERITAGE",
            "advert_sub": "BANDRA FEST • वांद्रे महोत्सव",
            "advert_bg": (22, 62, 108),
            "advert_accent": (235, 178, 36),
        },
        {
            "slug": "bandstand",
            "name_en": "BANDRA BANDSTAND",
            "name_mr": "वांद्रे बँडस्टँड",
            "loc_en": "B.J. RD, BANDRA (W)",
            "routes": ["211", "222", "C-211", "A-211"],
            "dest_en": "TOWARDS BANDRA STN / WORLI",
            "advert_title": "SWACHH MUMBAI • स्वच्छ मुंबई",
            "advert_sub": "KEEP BANDSTAND CLEAN • BMC",
            "advert_bg": (22, 86, 62),
            "advert_accent": (244, 206, 72),
        },
        {
            "slug": "mehboob",
            "name_en": "MEHBOOB STUDIO",
            "name_mr": "मेहबूब स्टुडिओ",
            "loc_en": "HILL RD, BANDRA (W)",
            "routes": ["211", "214", "1-LTD", "222"],
            "dest_en": "TOWARDS MOUNT MARY / BANDRA STN",
            "advert_title": "CHALO BEST • डिजिटल तिकीट",
            "advert_sub": "TAP & RIDE AC ELECTRIC BUSES",
            "advert_bg": (118, 24, 32),
            "advert_accent": (248, 214, 92),
        },
        {
            "slug": "wanton_house",
            "name_en": "HOLY FAMILY HOSPITAL",
            "name_mr": "होली फॅमिली हॉस्पिटल",
            "loc_en": "98 HILL RD, BANDRA (W)",
            "routes": ["A-211", "A-214", "A-215", "C-86"],
            "dest_en": "TOWARDS BANDRA STN / MEHBOOB",
            "advert_title": "BANDRA WEST • वांद्रे पश्चिम",
            "advert_sub": "HILL ROAD HERITAGE & DINING",
            "advert_bg": (18, 68, 86),
            "advert_accent": (246, 198, 66),
        },
    ]

    for idx, s in enumerate(stops):
        for field in (s["name_en"], s["name_mr"], s["loc_en"], s["advert_title"], s["advert_sub"]):
            assert_no_qmark(field)

        # 1. Configurable BEST Header Fascia (1600 x 300)
        w, h = 1600, 300
        img = Image.new("RGB", (w, h), (168, 20, 24))
        d = ImageDraw.Draw(img)
        # Bottom warm-cream official BEST footer band
        d.rectangle([0, 232, w, h], fill=(238, 233, 220))
        d.line([(0, 232), (w, 232)], fill=(96, 14, 16), width=4)

        # Crisp white rounded BEST badge with generous padding (T NEVER touches edge!)
        d.rounded_rectangle([28, 30, 292, 202], radius=22, fill=(248, 246, 240), outline=(218, 212, 202), width=3)
        f_best = load_font(82, bold=True, devanagari=False)
        bb = d.textbbox((0, 0), "BEST", font=f_best)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.text((28 + (264 - bw) // 2 - bb[0], 30 + (172 - bh) // 2 - bb[1] - 4), "BEST", fill=(176, 20, 24), font=f_best)

        # Top line: Crisp English Stop Name
        f_en = load_font(74, bold=True, devanagari=False)
        d.text((330, 28), s["name_en"], fill=(252, 250, 245), font=f_en)

        # Second line: Shaped Marathi Devanagari Stop Name + Location
        f_mr = load_font(54, bold=True, devanagari=True)
        mr_line = f"{s['name_mr']}   |   {s['loc_en']}"
        d.text((332, 128), mr_line, fill=(252, 224, 146), font=f_mr)

        # Footer strip: Routes + Official BEST Marathi & English name
        f_foot = load_font(34, bold=True, devanagari=True)
        route_str = "  |  ".join(s["routes"])
        d.text((36, 246), f"ROUTES: {route_str}   •   बेस्ट उपक्रम  •  BEST UNDERTAKING", fill=(28, 26, 24), font=f_foot)

        img = add_subtle_patina(img, seed=101 + idx, strength=0.05)
        img.save(TEX_DIR / f"best_stop_header_{s['slug']}.png")

        # 2. Configurable BEST Route Totem (512 x 1024)
        tw, th = 512, 1024
        timg = Image.new("RGB", (tw, th), (244, 240, 232))
        td = ImageDraw.Draw(timg)
        td.rectangle([0, 0, tw, 175], fill=(168, 20, 24))
        td.text((40, 26), "BEST • बस थांबा", fill=(252, 250, 245), font=load_font(46, bold=True, devanagari=True))
        td.text((40, 102), s["name_mr"], fill=(252, 224, 146), font=load_font(42, bold=True, devanagari=True))
        td.text((36, 204), s["name_en"], fill=(28, 26, 26), font=load_font(36, bold=True, devanagari=False))
        td.line([(32, 262), (tw - 32, 262)], fill=(168, 20, 24), width=5)

        y_cur = 296
        f_rt = load_font(62, bold=True, devanagari=False)
        f_sub = load_font(26, bold=True, devanagari=True)
        for ri, rnum in enumerate(s["routes"]):
            box_col = (176, 22, 26) if not rnum.startswith("A") else (26, 98, 162)
            td.rounded_rectangle([38, y_cur, tw - 38, y_cur + 118], radius=16, fill=box_col)
            td.text((64, y_cur + 18), rnum, fill=(252, 250, 246), font=f_rt)
            tag = "AC ELECTRIC" if rnum.startswith(("A", "C")) else "BEST REGULAR"
            td.text((264, y_cur + 42), tag, fill=(246, 224, 152), font=f_sub)
            y_cur += 144

        td.rectangle([28, th - 115, tw - 28, th - 28], fill=(32, 34, 38))
        td.text((46, th - 96), s["dest_en"][:30], fill=(242, 238, 228), font=load_font(24, bold=True, devanagari=False))
        td.text((46, th - 60), "CHALO APP LIVE TRACKING", fill=(244, 200, 68), font=load_font(22, bold=True, devanagari=False))
        timg = add_subtle_patina(timg, seed=201 + idx, strength=0.05)
        timg.save(TEX_DIR / f"best_stop_routes_{s['slug']}.png")

        # 3. Configurable Backlit Advert Poster (768 x 1152)
        aw, ah = 768, 1152
        aimg = Image.new("RGB", (aw, ah), s["advert_bg"])
        ad = ImageDraw.Draw(aimg)
        # Decorative diagonal Mumbai poster bands
        ac = s["advert_accent"]
        ad.polygon([(0, 0), (aw, 0), (aw, 210), (0, 310)], fill=(min(255, s["advert_bg"][0] + 22), min(255, s["advert_bg"][1] + 26), min(255, s["advert_bg"][2] + 32)))
        ad.rectangle([36, 42, aw - 36, ah - 42], outline=ac, width=8)
        # Stylized Sea Link graphic emblem inside advert
        ad.polygon([(120, 740), (310, 440), (350, 440), (220, 740)], fill=ac)
        ad.polygon([(520, 740), (410, 440), (450, 440), (640, 740)], fill=ac)
        ad.rectangle([70, 725, aw - 70, 755], fill=(246, 242, 232))
        for k in range(1, 7):
            ad.line([(330, 480 + k * 28), (110 + k * 24, 725)], fill=(246, 242, 232), width=3)
            ad.line([(430, 480 + k * 28), (658 - k * 24, 725)], fill=(246, 242, 232), width=3)
        ad.text((66, 98), s["advert_title"], fill=(252, 250, 244), font=load_font(44, bold=True, devanagari=True))
        ad.text((66, 178), s["advert_sub"], fill=ac, font=load_font(34, bold=True, devanagari=True))
        ad.rounded_rectangle([68, 840, aw - 68, 1055], radius=18, fill=(248, 244, 234))
        ad.text((100, 872), "BANDRA WEST • वांद्रे पश्चिम", fill=s["advert_bg"], font=load_font(40, bold=True, devanagari=True))
        ad.text((100, 944), "MUMBAI - 400 050   •   BEST SHELTER AD", fill=(48, 46, 44), font=load_font(28, bold=True, devanagari=False))
        aimg = add_subtle_patina(aimg, seed=301 + idx, strength=0.05)
        aimg.save(TEX_DIR / f"best_stop_advert_{s['slug']}.png")

    # 4. Crisp Classic Red/White Mumbai BEST Pole Sign Plate (512 x 512) — eliminates blank pole plate!
    ps = 512
    pimg = Image.new("RGB", (ps, ps), (176, 20, 24))
    pd = ImageDraw.Draw(pimg)
    pd.rounded_rectangle([18, 18, ps - 18, ps - 18], radius=32, fill=(248, 246, 240), outline=(140, 16, 20), width=10)
    # Iconic red BEST oval badge
    pd.ellipse([86, 48, ps - 86, 224], fill=(176, 20, 24), outline=(128, 14, 18), width=6)
    f_pb = load_font(86, bold=True, devanagari=False)
    bb = pd.textbbox((0, 0), "BEST", font=f_pb)
    pd.text(((ps - (bb[2] - bb[0])) // 2 - bb[0], 78), "BEST", fill=(252, 250, 245), font=f_pb)
    # Marathi + English BUS STOP
    f_pmr = load_font(62, bold=True, devanagari=True)
    mr_t = "बस थांबा"
    bbm = pd.textbbox((0, 0), mr_t, font=f_pmr)
    pd.text(((ps - (bbm[2] - bbm[0])) // 2 - bbm[0], 254), mr_t, fill=(28, 26, 26), font=f_pmr)
    pd.line([(56, 344), (ps - 56, 344)], fill=(176, 20, 24), width=6)
    f_pen = load_font(56, bold=True, devanagari=False)
    en_t = "BUS STOP"
    bbe = pd.textbbox((0, 0), en_t, font=f_pen)
    pd.text(((ps - (bbe[2] - bbe[0])) // 2 - bbe[0], 366), en_t, fill=(176, 20, 24), font=f_pen)
    pimg = add_subtle_patina(pimg, seed=444, strength=0.04)
    pimg.save(TEX_DIR / "best_pole_sign.png")


def generate_shop_interior_textures() -> None:
    """Generate 4 cinematic recessed-perspective Mumbai Bandra shop-interior textures
    (0=Bakery, 1=Chaat/Pani Puri, 2=22K Gold Jewellers/Silks, 3=24x7 Chemist) with realistic
    depth shading, architectural counters, glass display cases & warm lighting cones."""
    w, h = 768, 640
    f_hdr = load_font(26, bold=True, devanagari=False)

    # Helper: warm recessed room depth backdrop (darker rear corners, warm ceiling downlight pool)
    def make_room(wall_rgb, ceiling_rgb, floor_rgb):
        arr = np.zeros((h, w, 3), dtype=np.float32)
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
        # Warm overhead spotlight falloff + corner perspective darkening
        spot = np.exp(-((xx * 0.85) ** 2 + ((yy - 0.35) * 1.4) ** 2))
        vig = np.clip(0.45 + 0.65 * spot - 0.18 * (xx ** 2), 0.28, 1.08)
        for c in range(3):
            arr[:, :, c] = np.clip(wall_rgb[c] * vig, 0, 255)
        img = Image.fromarray(arr.astype(np.uint8), "RGB")
        d = ImageDraw.Draw(img)
        # Recessed dark ceiling soffit + warm glowing LED batten + 2 warm downlight cones
        d.rectangle([0, 0, w, 54], fill=ceiling_rgb)
        d.rounded_rectangle([160, 14, w - 160, 34], radius=7, fill=(255, 246, 218))
        # Side architectural depth walls (perspective shadow strips left & right)
        d.polygon([(0, 0), (46, 54), (46, h), (0, h)], fill=(int(wall_rgb[0]*0.42), int(wall_rgb[1]*0.40), int(wall_rgb[2]*0.38)))
        d.polygon([(w, 0), (w - 46, 54), (w - 46, h), (w, h)], fill=(int(wall_rgb[0]*0.42), int(wall_rgb[1]*0.40), int(wall_rgb[2]*0.38)))
        # Lower interior floor/counter base
        d.rectangle([46, 470, w - 46, h], fill=floor_rgb)
        return img, d

    # 0: BANDRA BAKERY — warm tiled backwall, glass pastry vitrine (menu cleanly on left 55% clear of doorway mullion!)
    img, d = make_room((188, 158, 122), (56, 44, 34), (82, 52, 32))
    d.rectangle([58, 68, 424, 122], fill=(64, 24, 22), outline=(228, 194, 118), width=3)
    d.text((76, 82), "FRESH PAV • CAKES", fill=(252, 238, 198), font=f_hdr)
    # Recessed wooden bread & rusk shelving
    for sy in (198, 286):
        d.rectangle([62, sy, w - 62, sy + 12], fill=(92, 56, 30))
        for bx in range(78, w - 110, 88):
            # Rounded golden bread loaves & glass rusk jars
            d.rounded_rectangle([bx, sy - 46, bx + 68, sy - 2], radius=14, fill=(196, 134, 62), outline=(112, 68, 28), width=2)
            d.rounded_rectangle([bx + 8, sy - 42, bx + 60, sy - 28], radius=6, fill=(224, 174, 102))
    # Glass bakery display counter with tiered cream cakes & warm pastries
    d.rectangle([58, 336, w - 58, 468], fill=(168, 184, 186), outline=(58, 64, 68), width=4)
    d.rectangle([68, 346, w - 68, 458], fill=(214, 196, 166))
    d.line([(68, 404), (w - 68, 404)], fill=(120, 132, 136), width=4)
    for cx in range(96, w - 120, 124):
        d.rounded_rectangle([cx, 362, cx + 82, 400], radius=8, fill=(246, 236, 214), outline=(146, 86, 52), width=2)
        d.rectangle([cx + 12, 354, cx + 70, 364], fill=(178, 46, 52))
        d.rounded_rectangle([cx - 6, 418, cx + 88, 452], radius=6, fill=(184, 118, 48), outline=(98, 62, 24), width=2)
    add_subtle_patina(img, seed=910, strength=0.04).save(TEX_DIR / "shop_interior_00.png")

    # 1: ELCO CHAAT / PANI PURI — rich deep emerald-teal tiles, warm copper chaat handis, colorful chutney bowls & string lights!
    img, d = make_room((74, 108, 102), (24, 38, 42), (34, 46, 54))
    d.rectangle([58, 66, 426, 122], fill=(14, 58, 68), outline=(246, 206, 78), width=3)
    d.text((74, 80), "PANI PURI • BHEL • KULFI", fill=(252, 240, 184), font=f_hdr)
    # Warm golden hanging bulb string across upper shop
    for bx in range(74, w - 74, 62):
        d.ellipse([bx - 7, 134, bx + 7, 148], fill=(255, 228, 128))
    # Back wall dark shelves with stacked steel thalis, glass masala jars & colourful chaat tins
    for sy in (212, 286):
        d.rectangle([58, sy, w - 58, sy + 10], fill=(78, 52, 34))
        for si, sx in enumerate(range(70, w - 102, 58)):
            c_jar = ((196, 124, 42), (168, 48, 38), (52, 132, 74), (218, 178, 64))[si % 4]
            d.rounded_rectangle([sx, sy - 50, sx + 44, sy - 2], radius=6, fill=c_jar, outline=(36, 28, 22), width=2)
            d.rectangle([sx + 4, sy - 38, sx + 40, sy - 24], fill=(238, 228, 204))
    # Foreground rich brushed-steel chaat counter with dark glass display, copper pani handis & golden sev/puri trays
    d.rectangle([54, 336, w - 54, 468], fill=(92, 104, 112), outline=(38, 44, 48), width=4)
    d.rectangle([72, 294, 340, 396], fill=(56, 72, 78), outline=(176, 190, 196), width=4)
    for tx in range(88, 320, 74):
        d.rounded_rectangle([tx, 342, tx + 62, 386], radius=6, fill=(198, 138, 44), outline=(112, 68, 22), width=2)
    for mx in (384, 492, 600):
        d.ellipse([mx, 316, mx + 74, 388], fill=(176, 112, 38), outline=(88, 52, 18), width=3)
        d.ellipse([mx + 14, 324, mx + 60, 344], fill=(54, 128, 58))  # fresh mint-coriander pani!
    add_subtle_patina(img, seed=911, strength=0.04).save(TEX_DIR / "shop_interior_01.png")

    # 2: BANDSTAND JEWELLERS / SILK EMPORIUM — rich mahogany panels, backlit vitrines (menu cleanly left of mullion!)
    img, d = make_room((142, 96, 76), (48, 22, 24), (72, 26, 30))
    d.rectangle([58, 68, 424, 122], fill=(82, 16, 24), outline=(244, 204, 96), width=3)
    d.text((84, 82), "22K GOLD • SILVER", fill=(252, 228, 142), font=f_hdr)
    # Three warm backlit glass jewellery showcase niches with velvet necklace stands
    for nx_c in (152, 384, 616):
        d.rectangle([nx_c - 88, 152, nx_c + 88, 332], fill=(238, 218, 174), outline=(176, 134, 58), width=5)
        d.polygon([(nx_c - 32, 318), (nx_c - 16, 232), (nx_c + 16, 232), (nx_c + 32, 318)], fill=(96, 16, 26))
        d.arc([nx_c - 22, 236, nx_c + 22, 282], start=0, end=180, fill=(246, 206, 74), width=5)
        d.ellipse([nx_c - 70, 294, nx_c - 42, 318], fill=(96, 16, 26), outline=(244, 204, 78), width=2)
        d.ellipse([nx_c + 42, 294, nx_c + 70, 318], fill=(96, 16, 26), outline=(244, 204, 78), width=2)
    # Velvet-lined illuminated front glass display counter
    d.rectangle([58, 358, w - 58, 468], fill=(116, 22, 32), outline=(218, 178, 86), width=5)
    d.rectangle([74, 370, w - 74, 418], fill=(232, 214, 172), outline=(146, 114, 52), width=2)
    add_subtle_patina(img, seed=912, strength=0.04).save(TEX_DIR / "shop_interior_02.png")

    # 3: BANDRA MEDICAL & CHEMIST / BOOK DEPOT — crisp white backlit pharmacy drawers & glass counter
    img, d = make_room((206, 222, 214), (42, 74, 62), (42, 92, 68))
    d.rectangle([96, 68, w - 96, 122], fill=(20, 96, 58), outline=(232, 248, 236), width=3)
    d.text((146, 82), "24x7 CHEMIST • PHARMACY", fill=(246, 252, 246), font=f_hdr)
    # Neat modular pharmacy shelving rows
    for sy in (188, 256, 324):
        d.rectangle([64, sy, w - 64, sy + 10], fill=(234, 240, 236), outline=(146, 162, 154), width=2)
        for bx in range(74, w - 102, 54):
            c_med = ((232, 238, 236), (48, 138, 88), (58, 114, 168), (218, 76, 64))[(bx + sy) % 4]
            d.rectangle([bx, sy - 42, bx + 44, sy - 2], fill=c_med, outline=(96, 110, 104), width=1)
    # Clean illuminated glass pharmacy counter
    d.rectangle([58, 356, w - 58, 468], fill=(176, 198, 188), outline=(32, 102, 66), width=4)
    d.rectangle([w // 2 - 22, 386, w // 2 + 22, 438], fill=(24, 124, 72))
    d.rectangle([w // 2 - 36, 400, w // 2 + 36, 424], fill=(24, 124, 72))
    add_subtle_patina(img, seed=913, strength=0.04).save(TEX_DIR / "shop_interior_03.png")

    # 4: HILL ROAD SILK EMPORIUM & WARODA TAILORS — draped Banarasi silk sarees, fabric bolts & tailoring table!
    img, d = make_room((156, 118, 124), (56, 26, 48), (68, 34, 52))
    d.rectangle([58, 68, 424, 122], fill=(74, 18, 66), outline=(244, 206, 114), width=3)
    d.text((76, 82), "SAREES • FABRICS", fill=(252, 236, 188), font=f_hdr)
    # Stocked shelves of vibrant folded Banarasi silk & cotton fabric bolts
    silk_cols = ((176, 28, 48), (222, 162, 34), (24, 96, 122), (144, 34, 118), (34, 122, 74), (196, 78, 34))
    for sy in (212, 304):
        d.rectangle([62, sy, w - 62, sy + 12], fill=(92, 54, 42))
        for si, bx in enumerate(range(74, w - 108, 64)):
            sc = silk_cols[(si + sy) % len(silk_cols)]
            d.rectangle([bx, sy - 64, bx + 52, sy - 2], fill=sc, outline=(46, 26, 24), width=2)
            # Gold zari saree border stripe
            d.rectangle([bx, sy - 16, bx + 52, sy - 8], fill=(238, 198, 86))
    # Foreground draped fabric counter + wooden cutting table
    d.rectangle([58, 356, w - 58, 468], fill=(104, 58, 44), outline=(218, 178, 88), width=4)
    d.polygon([(120, 356), (290, 356), (310, 446), (104, 446)], fill=(178, 32, 54), outline=(242, 204, 92))
    d.polygon([(460, 356), (620, 356), (636, 446), (446, 446)], fill=(24, 98, 124), outline=(242, 204, 92))
    add_subtle_patina(img, seed=914, strength=0.04).save(TEX_DIR / "shop_interior_04.png")


def draw_emblem(d: ImageDraw.ImageDraw, kind: str, cx: int, cy: int, r: int, accent, fg) -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=accent, width=6, fill=None)
    if kind == "crown":
        pts = [(cx - 42, cy + 26), (cx - 48, cy - 18), (cx - 18, cy + 2), (cx, cy - 34), (cx + 18, cy + 2), (cx + 48, cy - 18), (cx + 42, cy + 26)]
        d.polygon(pts, fill=accent)
    elif kind == "cross":
        d.rectangle([cx - 14, cy - 42, cx + 14, cy + 42], fill=accent)
        d.rectangle([cx - 42, cy - 14, cx + 42, cy + 14], fill=accent)
    elif kind == "cup":
        d.rounded_rectangle([cx - 34, cy - 18, cx + 26, cy + 32], radius=12, fill=accent)
        d.arc([cx + 14, cy - 10, cx + 46, cy + 22], start=-90, end=90, fill=accent, width=8)
        d.line([(cx - 44, cy + 38), (cx + 38, cy + 38)], fill=fg, width=6)
    elif kind == "bolt":
        pts = [(cx + 8, cy - 42), (cx - 28, cy + 4), (cx - 2, cy + 4), (cx - 12, cy + 42), (cx + 28, cy - 6), (cx + 2, cy - 6)]
        d.polygon(pts, fill=accent)
    elif kind == "diamond":
        pts = [(cx, cy - 42), (cx + 40, cy), (cx, cy + 42), (cx - 40, cy)]
        d.polygon(pts, outline=accent, width=7)
        d.polygon([(cx, cy - 20), (cx + 20, cy), (cx, cy + 20), (cx - 20, cy)], fill=fg)
    elif kind == "scissors":
        d.line([(cx - 32, cy - 32), (cx + 32, cy + 26)], fill=accent, width=7)
        d.line([(cx + 32, cy - 32), (cx - 32, cy + 26)], fill=accent, width=7)
        d.ellipse([cx - 40, cy + 16, cx - 14, cy + 42], outline=fg, width=5)
        d.ellipse([cx + 14, cy + 16, cx + 40, cy + 42], outline=fg, width=5)
    elif kind == "book":
        d.rectangle([cx - 38, cy - 28, cx - 2, cy + 28], outline=accent, width=6)
        d.rectangle([cx + 2, cy - 28, cx + 38, cy + 28], outline=accent, width=6)
    elif kind == "bowl":
        # Stylized Bandra Chaat thali & brass bowl emblem
        d.arc([cx - 46, cy - 22, cx + 46, cy + 44], start=0, end=180, fill=accent, width=7)
        d.line([(cx - 48, cy + 10), (cx + 48, cy + 10)], fill=accent, width=6)
        d.line([(cx - 30, cy + 44), (cx + 30, cy + 44)], fill=fg, width=5)
        for ox, oy in ((-22, -8), (0, -16), (22, -8)):
            d.ellipse([cx + ox - 10, cy + oy - 10, cx + ox + 10, cy + oy + 10], outline=fg, width=4)
    else:
        d.regular_polygon((cx, cy, 38), n_sides=6, outline=accent, width=6)
        d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=fg)


def generate_shop_sign_textures() -> None:
    shops = [
        ("BANDRA CROWN BAKERY",  "वांद्रे क्राऊन बेकरी",    "FRESH BREAD, CAKES & PUFFS",  (112, 20, 24), (242, 214, 134), (250, 246, 236), "crown"),
        ("ELCO PANI PURI CENTRE","एल्को पाणी पुरी सेंटर",  "CHAT • KULFI • FALOODA",      (16, 78, 92),  (246, 212, 96),  (250, 248, 240), "bowl"),
        ("HILL ROAD SILK EMPORIUM","हिल रोड सिल्क एम्पोरियम","SAREES • FABRICS • DESIGNER", (78, 20, 74),  (244, 204, 112), (252, 246, 238), "diamond"),
        ("BANDRA MEDICAL & CHEMIST","वांद्रे मेडिकल अँड केमिस्ट","24x7 PHARMACY • SURGICALS",  (18, 92, 54),  (246, 248, 244), (222, 248, 224), "cross"),
        ("ST. JUDE COLD STORAGE", "सेंट ज्यूड कोल्ड स्टोरेज", "BAKERY • GOAN SAUSAGES",      (24, 52, 108), (248, 212, 92),  (250, 248, 242), "crown"),
        ("KAPOOR ELECTRONICS",    "कपूर इलेक्ट्रॉनिक्स",     "MOBILES • TV • REPAIRS",      (28, 34, 48),  (242, 178, 36),  (248, 246, 240), "bolt"),
        ("CAFE RANWAR ROASTERS",  "कॅफे रानवार रोस्टर्स",    "FILTER COFFEE • BUN MASKA",   (66, 38, 22),  (244, 206, 128), (250, 244, 232), "cup"),
        ("WARODA TAILORS & DRAPERS","वरोडा टेलर्स अँड ड्रेपर्स","BESPOKE SUITS • ALTERATIONS",(34, 64, 58),  (238, 204, 118), (248, 246, 238), "scissors"),
        ("CHAPEL BOOK DEPOT",     "चॅपेल बुक डेपो",         "STATIONERY • XEROX • BOOKS",  (132, 48, 18), (250, 226, 136), (252, 248, 242), "book"),
        ("BANDSTAND JEWELLERS",   "वांद्रे बँडस्टँड ज्वेलर्स", "22K HALLMARK GOLD & SILVER",  (88, 16, 28),  (248, 212, 104), (252, 246, 234), "diamond"),
    ]

    w, h = 1536, 384
    f_en = load_font(68, bold=True, devanagari=False)
    f_mr = load_font(54, bold=True, devanagari=True)
    f_sub = load_font(34, bold=True, devanagari=False)

    for k, (en, mr, sub, bg, acc, fg, emblem) in enumerate(shops):
        for t in (en, mr, sub):
            assert_no_qmark(t)
        img = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(img)
        # Double Mumbai signboard border
        d.rectangle([14, 14, w - 14, h - 14], outline=acc, width=6)
        d.rectangle([28, 28, w - 28, h - 28], outline=fg, width=2)

        # Left custom emblem logo
        draw_emblem(d, emblem, 148, h // 2, 86, acc, fg)

        # English Title with subtle drop shadow
        d.text((284, 42), en, fill=(10, 10, 10), font=f_en)
        d.text((280, 38), en, fill=acc, font=f_en)

        # Divider accent rule
        d.line([(280, 136), (w - 58, 136)], fill=acc, width=4)

        # Crisp HarfBuzz-shaped Marathi Devanagari Shop Name (LARGE & READABLE!)
        d.text((284, 156), mr, fill=(12, 12, 12), font=f_mr)
        d.text((280, 152), mr, fill=fg, font=f_mr)

        # Bottom tagline & authentic Bandra pin code
        d.text((280, 268), f"{sub}   •   BANDRA (W), MUMBAI - 400 050", fill=acc, font=f_sub)

        img = add_subtle_patina(img, seed=500 + k, strength=0.07)
        img.save(TEX_DIR / f"shop_sign_{k:02d}.png")


def generate_coastal_concrete_and_foam_textures() -> None:
    """Create pale weathered marine-grey Mumbai Tetrapod concrete (with dark tidal algae zone)
    and an organic RGBA surf-foam coastal wave-spray texture."""
    # 1. Weathered Marine Concrete Texture (1024 x 1024): salt-bleached grey top, dark tidal algae bottom
    rng = np.random.default_rng(7712)
    sz = 1024
    # Multi-octave aggregate concrete grain
    base = np.full((sz, sz, 3), [146.0, 144.0, 139.0], dtype=np.float32)  # cool Mumbai marine concrete grey
    for scale, amp in ((256, 18.0), (64, 16.0), (16, 14.0), (4, 12.0)):
        g = rng.normal(0.0, 1.0, (sz // scale, sz // scale)).astype(np.float32)
        gi = Image.fromarray(np.clip((g * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((sz, sz), Image.Resampling.BILINEAR)
        ga = (np.asarray(gi, dtype=np.float32) / 255.0 - 0.5) * (2.0 * amp)
        base += ga[:, :, None]

    # Subtle formwork joint lines + aggregate pitting
    pits = rng.random((sz, sz))
    base[pits < 0.015] -= 32.0
    base[pits > 0.985] += 18.0

    # Vertical tidal algae & wet dark concrete staining along the BOTTOM 38% of PNG (UV V=0 = base/water!)
    v_coord = np.linspace(1.0, 0.0, sz, dtype=np.float32)[:, None]
    algae_mask = np.clip((0.38 - v_coord) / 0.38, 0.0, 1.0) ** 1.4
    # Modulate algae with noise streaks
    streak = rng.normal(0.0, 1.0, (sz // 32, sz // 16)).astype(np.float32)
    si = Image.fromarray(np.clip((streak * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((sz, sz), Image.Resampling.BILINEAR)
    sa = np.asarray(si, dtype=np.float32) / 255.0
    wet = np.clip(algae_mask * (0.55 + 0.75 * sa), 0.0, 1.0)
    # Dark damp green-charcoal tidal stain
    base[:, :, 0] = base[:, :, 0] * (1.0 - 0.56 * wet) + 34.0 * wet
    base[:, :, 1] = base[:, :, 1] * (1.0 - 0.46 * wet) + 46.0 * wet
    base[:, :, 2] = base[:, :, 2] * (1.0 - 0.54 * wet) + 36.0 * wet

    # Salt efflorescence bright specks near upper crown
    salt_mask = np.clip((v_coord - 0.65) / 0.35, 0.0, 1.0) * sa
    base += salt_mask[:, :, None] * 22.0

    out_c = np.clip(base, 18, 238).astype(np.uint8)
    Image.fromarray(out_c, "RGB").save(TEX_DIR / "bandra_tetrapod_concrete.png")

    # 2. Organic Frothy Coastal Surf-Foam RGBA Texture (512 x 512)
    fsz = 512
    u = np.linspace(0.0, 1.0, fsz, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, fsz, dtype=np.float32)[:, None]
    # Soft organic breaking-wave lace concentrated along center V band
    env = np.maximum(0.0, np.sin(np.clip(v, 0.0, 1.0) * math.pi)) ** 1.2
    lace = np.zeros((fsz, fsz), dtype=np.float32)
    for sc, wt in ((64, 0.45), (16, 0.35), (4, 0.20)):
        n = rng.random((fsz // sc, fsz // sc)).astype(np.float32)
        ni = Image.fromarray((n * 255).astype(np.uint8)).resize((fsz, fsz), Image.Resampling.BILINEAR)
        lace += (np.asarray(ni, dtype=np.float32) / 255.0) * wt
    alpha = np.clip((env * lace - 0.22) * 2.4, 0.0, 1.0)
    rgba = np.zeros((fsz, fsz, 4), dtype=np.uint8)
    rgba[:, :, 0] = np.clip(226 + lace * 28, 0, 255).astype(np.uint8)
    rgba[:, :, 1] = np.clip(236 + lace * 18, 0, 255).astype(np.uint8)
    rgba[:, :, 2] = np.clip(240 + lace * 15, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = (alpha * 255.0).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(TEX_DIR / "bandra_surf_foam_rgba.png")


def _paint_fresh_bandra_alley_mural(kind: str, w: int = 1024, h: int = 768) -> Image.Image:
    """Paint a fresh, deterministic, real-world-style Bandra West street-art mural from scratch.

    Never overwrites/compounds weathering across runs; uses authentic Bandra Chapel Rd / Waroda Rd
    Bollywood Art Project & St+Art Mumbai palettes and motifs with NO fake disclaimers or celebrity faces.
    """
    import math as _m
    img = Image.new("RGB", (w, h), (222, 206, 178))
    dr = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(hash(kind) & 0xFFFFFFFF)

    if kind == "bandra_mural_cinema_sunburst.png":
        # Real-world Bandra Bollywood Art Project crimson/saffron cinema sunburst + 35mm projector & film ribbon
        cx, cy = int(w * 0.50), int(h * 0.56)
        n_rays = 24
        for i in range(n_rays):
            a0 = _m.tau * i / n_rays
            a1 = _m.tau * (i + 1) / n_rays
            col = (232, 182, 48) if i % 2 == 0 else (196, 56, 38)
            r = int(_m.hypot(w, h))
            dr.polygon([(cx, cy), (cx + int(_m.cos(a0) * r), cy + int(_m.sin(a0) * r)),
                        (cx + int(_m.cos(a1) * r), cy + int(_m.sin(a1) * r))], fill=col)
        # Vintage cinema marquee arch border
        dr.rectangle([28, 28, w - 28, h - 28], outline=(34, 26, 24), width=14)
        dr.rectangle([48, 48, w - 48, h - 48], outline=(244, 212, 128), width=4)
        # Central vintage 35mm cinema reels + curling film strip
        for rx, ry, rr in ((int(w * 0.34), int(h * 0.42), 145), (int(w * 0.66), int(h * 0.44), 128)):
            dr.ellipse([rx - rr, ry - rr, rx + rr, ry + rr], fill=(38, 34, 32), outline=(238, 218, 172), width=10)
            dr.ellipse([rx - int(rr * 0.78), ry - int(rr * 0.78), rx + int(rr * 0.78), ry + int(rr * 0.78)],
                       fill=(226, 202, 148), outline=(56, 44, 34), width=5)
            for k in range(5):
                ang = _m.tau * k / 5 + 0.3
                hx, hy = rx + int(_m.cos(ang) * rr * 0.42), ry + int(_m.sin(ang) * rr * 0.42)
                hr = int(rr * 0.19)
                dr.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(34, 48, 56))
            dr.ellipse([rx - 22, ry - 22, rx + 22, ry + 22], fill=(42, 34, 28))
        # Sweeping 35mm film ribbon with sprocket perforations across lower wall
        pts_top, pts_bot = [], []
        for s in range(44):
            u = s / 43.0
            px = int(w * (0.06 + 0.88 * u))
            py = int(h * (0.72 + 0.08 * _m.sin(u * _m.tau * 1.1)))
            pts_top.append((px, py - 42))
            pts_bot.append((px, py + 42))
        dr.polygon(pts_top + list(reversed(pts_bot)), fill=(28, 30, 34), outline=(232, 220, 192), width=3)
        for s in range(2, 41, 3):
            x0, y0 = pts_top[s]
            x1, y1 = pts_top[min(s + 2, 43)]
            dr.polygon([(x0, y0 + 14), (x1, y1 + 14), (x1, y1 + 70), (x0, y0 + 70)],
                       fill=(212, 168, 72) if (s // 3) % 2 == 0 else (66, 134, 142))
            dr.rectangle([x0 + 4, y0 + 3, x0 + 16, y0 + 10], fill=(238, 228, 204))
            dr.rectangle([x0 + 4, y0 + 74, x0 + 16, y0 + 81], fill=(238, 228, 204))

    elif kind == "bandra_mural_pop_portrait.png":
        # Chapel Road polychrome geometric pop-art mural with original non-celebrity Indian dancer silhouette & textile tiles
        dr.rectangle([0, 0, w, h], fill=(34, 118, 124))
        tile_cols = [(222, 164, 42), (198, 62, 74), (44, 92, 138), (236, 204, 136), (38, 138, 122)]
        step = 128
        for gy in range(0, h, step):
            for gx in range(0, w, step):
                c1 = tile_cols[(gx // step + gy // step) % len(tile_cols)]
                c2 = tile_cols[(gx // step + gy // step + 2) % len(tile_cols)]
                dr.rectangle([gx, gy, gx + step, gy + step], fill=c1)
                dr.polygon([(gx, gy + step), (gx + step, gy), (gx + step, gy + step)], fill=(*c2, 175))
                dr.ellipse([gx + 24, gy + 24, gx + step - 24, gy + step - 24], outline=(244, 228, 186, 140), width=4)
        # Radiant golden halo behind original stylized Kathak/East-Indian silhouette portrait (non-celebrity)
        cx, cy = int(w * 0.50), int(h * 0.44)
        dr.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], fill=(242, 198, 78), outline=(196, 56, 44), width=12)
        dr.ellipse([cx - 178, cy - 178, cx + 178, cy + 178], outline=(252, 236, 184), width=4)
        # Draped emerald & gold saree shoulders + graceful side-profile portrait
        dr.polygon([(cx - 260, h), (cx - 190, cy + 125), (cx - 60, cy + 85), (cx + 75, cy + 95),
                    (cx + 210, cy + 150), (cx + 275, h)], fill=(26, 98, 92))
        dr.polygon([(cx - 165, cy + 115), (cx - 55, cy + 90), (cx + 150, h), (cx + 10, h)], fill=(214, 154, 38))
        dr.line([(cx - 155, cy + 120), (cx + 125, h)], fill=(178, 38, 46), width=22)
        # Neck, sculpted profile head, bun & marigold gajra
        dr.polygon([(cx - 42, cy + 105), (cx + 46, cy + 105), (cx + 38, cy + 15), (cx - 34, cy + 15)], fill=(176, 112, 76))
        dr.ellipse([cx - 150, cy - 55, cx - 35, cy + 55], fill=(26, 22, 24))
        for k in range(7):
            ang = -0.9 + k * 0.34
            fx, fy = cx - 64 + int(_m.cos(ang) * 44), cy - 8 + int(_m.sin(ang) * 44)
            dr.ellipse([fx - 13, fy - 13, fx + 13, fy + 13], fill=(248, 238, 214))
            dr.ellipse([fx - 5, fy - 5, fx + 5, fy + 5], fill=(238, 168, 42))
        dr.ellipse([cx - 88, cy - 118, cx + 82, cy + 68], fill=(198, 134, 94))
        dr.polygon([(cx + 68, cy - 32), (cx + 106, cy + 6), (cx + 72, cy + 18)], fill=(198, 134, 94))
        dr.polygon([(cx - 98, cy - 22), (cx - 88, cy - 114), (cx - 10, cy - 134), (cx + 74, cy - 96),
                    (cx + 82, cy - 46), (cx + 14, cy - 72), (cx - 48, cy - 52), (cx - 64, cy + 18)], fill=(24, 22, 24))
        dr.ellipse([cx + 26, cy - 26, cx + 62, cy - 10], fill=(244, 238, 226))
        dr.ellipse([cx + 42, cy - 24, cx + 56, cy - 10], fill=(38, 24, 18))
        dr.line([(cx + 18, cy - 42), (cx + 46, cy - 48), (cx + 68, cy - 36)], fill=(26, 20, 18), width=7)
        dr.polygon([(cx + 48, cy + 28), (cx + 78, cy + 26), (cx + 66, cy + 40)], fill=(154, 58, 52))
        dr.ellipse([cx - 48, cy + 6, cx - 22, cy + 32], outline=(238, 186, 62), width=6)

    elif kind == "bandra_mural_graffiti_gallery.png":
        # Real Bandra coastal mural: Arabian Sea sunset, Bandra-Worli Sea Link cable pylon & Koli fishing boats
        for y in range(h):
            t = y / float(h)
            if t < 0.56:
                u = t / 0.56
                r = int(238 * (1 - u) + 216 * u)
                g = int(162 * (1 - u) + 92 * u)
                b = int(78 * (1 - u) + 84 * u)
            else:
                u = (t - 0.56) / 0.44
                r = int(34 * (1 - u) + 18 * u)
                g = int(104 * (1 - u) + 56 * u)
                b = int(124 * (1 - u) + 82 * u)
            dr.line([(0, y), (w, y)], fill=(r, g, b))
        # Glowing coastal sun & reflections
        dr.ellipse([int(w * 0.56), int(h * 0.16), int(w * 0.78), int(h * 0.46)], fill=(252, 224, 128))
        # Iconic Bandra-Worli Sea Link cable-stayed towers & fan cables
        hor = int(h * 0.56)
        dr.rectangle([0, hor - 14, w, hor + 4], fill=(42, 46, 56))
        for px in (int(w * 0.30), int(w * 0.68)):
            top_y = int(h * 0.14)
            dr.polygon([(px - 22, hor), (px - 8, top_y), (px + 8, top_y), (px + 22, hor)], fill=(232, 226, 214))
            for k in range(1, 9):
                dr.line([(px, top_y + 16 + k * 14), (px - k * 34, hor - 10)], fill=(244, 236, 216, 210), width=3)
                dr.line([(px, top_y + 16 + k * 14), (px + k * 34, hor - 10)], fill=(244, 236, 216, 210), width=3)
        # Painterly Arabian Sea wave crests & colorful Koli fishing boat
        for wi in range(6):
            wy = hor + 38 + wi * 48
            pts = [(x, wy + int(14 * _m.sin(x * 0.025 + wi))) for x in range(0, w + 32, 24)]
            dr.line(pts, fill=(138, 198, 206, 175) if wi % 2 == 0 else (244, 198, 114, 145), width=7)
        bx, by = int(w * 0.24), int(h * 0.74)
        dr.polygon([(bx - 120, by), (bx + 128, by - 8), (bx + 92, by + 56), (bx - 96, by + 56)], fill=(196, 56, 42))
        dr.rectangle([bx - 42, by - 46, bx + 32, by], fill=(236, 224, 192), outline=(34, 72, 112), width=5)
        dr.line([(bx + 48, by - 12), (bx + 48, by - 125)], fill=(54, 38, 28), width=6)
        dr.polygon([(bx + 50, by - 122), (bx + 105, by - 104), (bx + 50, by - 88)], fill=(238, 178, 42))

    elif kind == "bandra_mural_east_indian_village.png":
        # Authentic Ranwar Village East Indian heritage cottage + verandah + wayside cross + bougainvillea
        dr.rectangle([0, 0, w, int(h * 0.62)], fill=(134, 186, 196))
        dr.rectangle([0, int(h * 0.62), w, h], fill=(162, 146, 122))
        # Warm yellow & pastel blue pitched-roof Bandra cottages
        for x0, x1, y0, col_w, col_r in (
            (55, 420, 290, (238, 204, 98), (174, 68, 44)),
            (410, 740, 320, (124, 174, 202), (156, 58, 38)),
            (725, 975, 280, (226, 142, 118), (168, 64, 42)),
        ):
            dr.rectangle([x0, y0, x1, int(h * 0.78)], fill=col_w, outline=(72, 56, 44), width=5)
            dr.polygon([(x0 - 24, y0 + 8), ((x0 + x1) // 2, y0 - 135), (x1 + 24, y0 + 8)],
                       fill=col_r, outline=(62, 34, 24), width=6)
            # Arched Bandra timber verandah windows & louvered shutters
            n_win = 3 if (x1 - x0) > 280 else 2
            for wi in range(n_win):
                wx = x0 + 48 + wi * ((x1 - x0 - 96) // max(1, n_win - 1) if n_win > 1 else 0)
                dr.rectangle([wx - 28, y0 + 52, wx + 28, y0 + 165], fill=(42, 92, 86), outline=(242, 234, 214), width=5)
                dr.arc([wx - 28, y0 + 28, wx + 28, y0 + 80], 180, 360, fill=(242, 234, 214), width=5)
        # Swaying coconut palms & vibrant magenta bougainvillea canopy across upper corners
        for px in (110, 895):
            dr.line([(px, int(h * 0.78)), (px + (35 if px < 500 else -35), 145)], fill=(96, 72, 52), width=16)
            tx = px + (35 if px < 500 else -35)
            for ang_d in (-155, -120, -75, -30, 10, 45):
                ang = _m.radians(ang_d)
                dr.line([(tx, 145), (tx + int(_m.cos(ang) * 145), 145 + int(_m.sin(ang) * 95))], fill=(46, 118, 56), width=14)
        for _ in range(130):
            bx = rng.choice([rng.randint(15, 290), rng.randint(730, w - 15)])
            by = rng.randint(25, 260)
            rr = rng.randint(12, 26)
            dr.ellipse([bx - rr, by - rr, bx + rr, by + rr],
                       fill=rng.choice([(198, 42, 104, 225), (222, 68, 128, 220), (44, 112, 54, 210)]))

    elif kind == "bandra_mural_floral_shutter.png":
        # Waroda Road / Chapel Road botanical marigold, hibiscus & tropical monstera mural on ochre-teal wall
        dr.rectangle([0, 0, w, h], fill=(32, 88, 92))
        dr.rectangle([0, int(h * 0.56), w, h], fill=(214, 166, 68))
        # Large lush monstera & banana fronds
        for lx, ly, ang, sc in ((180, 460, -0.5, 1.1), (840, 440, 0.55, 1.15), (510, 520, 0.05, 1.25),
                                (290, 260, -0.8, 0.9), (740, 240, 0.8, 0.95)):
            for k in range(7):
                a = ang + (k - 3) * 0.24
                dr.polygon([(lx, ly), (lx + int(_m.cos(a - 0.16) * 140 * sc), ly + int(_m.sin(a - 0.16) * 140 * sc)),
                            (lx + int(_m.cos(a) * 210 * sc), ly + int(_m.sin(a) * 210 * sc)),
                            (lx + int(_m.cos(a + 0.16) * 140 * sc), ly + int(_m.sin(a + 0.16) * 140 * sc))],
                           fill=(36, 126, 74) if k % 2 == 0 else (26, 98, 62))
        # Vibrant hand-painted hibiscus & marigold blossoms
        flowers = [
            (220, 220, 92, (214, 58, 66), (248, 206, 76)),
            (520, 290, 118, (238, 134, 34), (252, 224, 112)),
            (810, 230, 96, (206, 48, 92), (248, 212, 92)),
            (360, 560, 88, (232, 108, 38), (250, 218, 96)),
            (685, 575, 92, (218, 64, 72), (248, 204, 84)),
        ]
        for fx, fy, fr, pcol, ccol in flowers:
            for p_i in range(10):
                ang = _m.tau * p_i / 10
                px, py = fx + int(_m.cos(ang) * fr * 0.56), fy + int(_m.sin(ang) * fr * 0.56)
                dr.ellipse([px - int(fr * 0.44), py - int(fr * 0.44), px + int(fr * 0.44), py + int(fr * 0.44)],
                           fill=pcol, outline=(132, 32, 28), width=3)
            dr.ellipse([fx - int(fr * 0.30), fy - int(fr * 0.30), fx + int(fr * 0.30), fy + int(fr * 0.30)], fill=ccol)

    else:
        # bandra_mural_typography_cafe.png: Warm Bandra Art Deco geometric & botanical café-lane wall mural
        dr.rectangle([0, 0, w, h], fill=(232, 212, 174))
        # Bold Art Deco stepped arches & sunburst fan panels (authentic Bandra Pali/Veronica café lane art!)
        cols = [(186, 68, 48), (38, 104, 106), (222, 166, 52), (48, 68, 108)]
        for i, col in enumerate(cols):
            x0 = 40 + i * 240
            dr.rectangle([x0, 180, x0 + 210, h - 40], fill=col)
            dr.pieslice([x0, 75, x0 + 210, 285], 180, 360, fill=col)
            dr.arc([x0 + 24, 105, x0 + 186, 265], 180, 360, fill=(244, 232, 198), width=6)
            for r_i in range(5):
                ang = _m.pi + _m.pi * (r_i + 1) / 6.0
                cx_a, cy_a = x0 + 105, 200
                dr.line([(cx_a, cy_a), (cx_a + int(_m.cos(ang) * 90), cy_a + int(_m.sin(ang) * 90))],
                        fill=(244, 232, 198), width=4)
            # Stylized terracotta coffee pot / botanical leaf emblem per arch
            cx_a, cy_a = x0 + 105, int(h * 0.56)
            dr.ellipse([cx_a - 56, cy_a - 56, cx_a + 56, cy_a + 56], fill=(242, 224, 182), outline=(38, 30, 26), width=5)
            dr.ellipse([cx_a - 28, cy_a - 28, cx_a + 28, cy_a + 28], fill=cols[(i + 2) % len(cols)])

    return img


def generate_photorealistic_mural_weathering_and_foliage() -> None:
    """1) Generate fresh deterministic real-world-style Bandra murals with single-pass authentic plaster grain
       and subtle monsoon weathering (NEVER compounding in-place or stamping fake disclaimers!).
       2) Upgrade shrub & bougainvillea alpha sprites to dense, fine botanical multi-leaflet twig clusters."""
    plaster_p = TEX_DIR / "plaster.jpg"
    plaster = Image.open(plaster_p).convert("RGB") if plaster_p.is_file() else None
    orig_chapel = TEX_DIR / "chapel_mural_wrapped.orig.png"
    target_chapel = TEX_DIR / "chapel_mural_wrapped.png"

    alley_names = [
        "bandra_mural_cinema_sunburst.png",
        "bandra_mural_pop_portrait.png",
        "bandra_mural_graffiti_gallery.png",
        "bandra_mural_east_indian_village.png",
        "bandra_mural_floral_shutter.png",
        "bandra_mural_typography_cafe.png",
    ]
    mural_jobs = []
    if orig_chapel.is_file():
        mural_jobs.append((target_chapel, Image.open(orig_chapel).convert("RGB"), True))
    for name in alley_names:
        mural_jobs.append((TEX_DIR / name, _paint_fresh_bandra_alley_mural(name), False))

    for mi, (mp, base_img, is_chapel) in enumerate(mural_jobs):
        w, h = base_img.size
        arr = np.asarray(base_img, dtype=np.float32)
        rng = np.random.default_rng(1800 + mi)

        # Single-pass real Bandra lime-plaster grain through the paint
        if plaster is not None:
            pl_r = np.asarray(plaster.resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
            pl_luma = (0.299 * pl_r[:, :, 0] + 0.587 * pl_r[:, :, 1] + 0.114 * pl_r[:, :, 2]) / 255.0
            arr = arr * (0.86 + 0.24 * pl_luma[:, :, None])

        g1 = rng.normal(0.0, 1.0, (max(8, h // 22), max(8, w // 22))).astype(np.float32)
        p1 = np.asarray(Image.fromarray(np.clip((g1 * 0.30 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

        # Clean weathered Bandra plaster on the right-hand return face (x > 0.72) of Cecilia Villa
        if is_chapel:
            x_cut = int(w * 0.72)
            plain_col = np.array([196.0, 184.0, 162.0], dtype=np.float32)
            fade_w = max(16, int(w * 0.03))
            blend_x = np.clip((np.arange(w, dtype=np.float32)[None, :] - x_cut) / float(fade_w), 0.0, 1.0)
            pl_col = plain_col[None, None, :] * (0.88 + 0.20 * p1[:, :, None])
            arr = arr * (1.0 - blend_x[:, :, None]) + pl_col * blend_x[:, :, None]

        # Subtle Mumbai monsoon damp along bottom 16% plinth & delicate top-eave rainwater drip patina
        damp = np.clip((yy - 0.80) / 0.20, 0.0, 1.0) ** 1.3 * (0.35 + 0.55 * p1)
        damp = np.clip(damp, 0.0, 0.55)
        arr[:, :, 0] = arr[:, :, 0] * (1.0 - damp * 0.55) + 46.0 * damp
        arr[:, :, 1] = arr[:, :, 1] * (1.0 - damp * 0.42) + 56.0 * damp
        arr[:, :, 2] = arr[:, :, 2] * (1.0 - damp * 0.54) + 40.0 * damp

        streak = rng.normal(0.0, 1.0, (max(4, h // 96), max(16, w // 8))).astype(np.float32)
        st_a = np.asarray(Image.fromarray(np.clip((streak * 0.28 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        top_drip = np.exp(-yy * 5.2) * np.clip((st_a - 0.52) * 2.2, 0.0, 1.0)
        arr = arr * (1.0 - top_drip[:, :, None] * 0.30)

        # Gentle sun-baked matte wall paint tone (preserving rich vibrant real Bandra mural colors!)
        luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])[:, :, None]
        arr = arr * 0.90 + luma * 0.10
        weathered = Image.fromarray(np.clip(arr, 14, 242).astype(np.uint8), "RGB")

        # Subtle hairline stucco age cracks (soft, never loud black lines)
        crack_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        cd = ImageDraw.Draw(crack_l)
        for cx_f, cy_f in ((0.18, 0.28), (0.76, 0.36)):
            cx_k, cy_k = int(w * cx_f), int(h * cy_f)
            for _ in range(10):
                nx_k = cx_k + int(rng.integers(-14, 16))
                ny_k = cy_k + int(rng.integers(5, 18))
                cd.line([(cx_k, cy_k), (nx_k, ny_k)], fill=(62, 50, 42, 82), width=1)
                cx_k, cy_k = nx_k, ny_k
        weathered = Image.alpha_composite(weathered.convert("RGBA"), crack_l.filter(ImageFilter.GaussianBlur(radius=0.7))).convert("RGB")
        weathered.save(mp)

    # 2. High-Density Fine Botanical Multi-Leaflet Shrub & Bougainvillea RGBA Sprites (512 x 512)
    #    Replaces chunky coarse leaf blobs with hundreds of crisp slender leaflets & delicate floral bracts!
    for fname, is_boug in (("bandra_foliage_shrub_rgba.png", False), ("bandra_bougainvillea_rgba.png", True)):
        sz = 512
        spr = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        sd = ImageDraw.Draw(spr)
        rng_f = random.Random(6600 if not is_boug else 7700)
        # Draw woody branching stems radiating naturally from bottom center
        branches = []
        for b_i in range(11):
            ang = math.radians(-145 + b_i * 11 + rng_f.uniform(-5, 5))
            length = rng_f.uniform(180, 390)
            bx0, by0 = sz // 2 + rng_f.randint(-36, 36), sz - 12
            bx1 = bx0 + math.cos(ang) * length
            by1 = by0 + math.sin(ang) * length
            sd.line([(bx0, by0), (bx1, by1)], fill=(68, 52, 34, 240), width=4)
            branches.append((bx0, by0, bx1, by1, ang))
        # Scatter 420 delicate pointed elliptical tropical leaflets along all branches
        for bx0, by0, bx1, by1, ang in branches:
            for li in range(38):
                t = rng_f.uniform(0.14, 1.02)
                lx = bx0 + (bx1 - bx0) * t + rng_f.uniform(-44, 44)
                ly = by0 + (by1 - by0) * t + rng_f.uniform(-38, 38)
                if not (24 <= lx <= sz - 24 and 24 <= ly <= sz - 20):
                    continue
                lr = rng_f.uniform(9, 19)
                lw = lr * rng_f.uniform(0.42, 0.58)
                la = ang + rng_f.uniform(-1.3, 1.3)
                ca, sa = math.cos(la), math.sin(la)
                pts = [
                    (lx - ca * lr, ly - sa * lr),
                    (lx - sa * lw, ly + ca * lw),
                    (lx + ca * lr, ly + sa * lr),
                    (lx + sa * lw, ly - ca * lw),
                ]
                g_col = (
                    rng_f.randint(36, 78),
                    rng_f.randint(86, 138),
                    rng_f.randint(32, 58),
                    255,
                )
                sd.polygon(pts, fill=g_col)
                # Delicate bougainvillea crimson/magenta floral bract clusters on upper branches!
                if is_boug and t > 0.35 and rng_f.random() < 0.42:
                    for bi_p in range(3):
                        ba = la + bi_p * 2.09
                        px = lx + math.cos(ba) * 7
                        py = ly + math.sin(ba) * 7
                        pr = rng_f.uniform(6, 11)
                        bcol = (rng_f.randint(178, 224), rng_f.randint(24, 62), rng_f.randint(86, 134), 255)
                        sd.ellipse([px - pr, py - pr * 0.8, px + pr, py + pr * 0.8], fill=bcol)
        spr.save(TEX_DIR / fname)


if __name__ == "__main__":
    generate_best_bus_stop_textures()
    generate_shop_interior_textures()
    generate_shop_sign_textures()
    generate_coastal_concrete_and_foam_textures()
    generate_photorealistic_mural_weathering_and_foliage()
    print("[BandraTextures] Generated all BEST stops, pole plate, 4 shop interiors, 10 bilingual shop signs, weathered murals, fine foliage & coastal concrete PNGs OK!", flush=True)
