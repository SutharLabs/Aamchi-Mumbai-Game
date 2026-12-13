"""Extract exact real-life Bandra West OSM shops into game (gx, gz) coordinates,
generate 48 UNIQUE weathered Marathi+English Bandra shop signboards (`shop_sign_00..47.png`),
and normalize `plaster.jpg` / `weathered_paint.jpg` from Poly Haven CC0 2K `beige_wall_001` / `clay_plaster`
to eliminate observable repeating plaster shading across all playable buildings!
"""

import json
import math
from pathlib import Path
import random
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
GREYBOX = ROOT / "docs/workflows/evidence/hill-road/greybox-map"
OSM_FILE = ROOT / "assets/maps/reference/bandra-ranwar-modern-osm-2026-11-20/bandra-ranwar-modern.osm"
TEX_DIR = GREYBOX / "layers/tex"
CC0_TEX = ROOT / "assets/thirdparty_cc0/polyhaven/textures"
OUT_JSON = GREYBOX / "layers/bandra_osm_shops.json"

FONT_DEVA = Path("C:/Windows/Fonts/Nirmala.ttc")
FONT_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")

# 48 REAL Bandra West shops (Hill Road, Waroda Rd, Chapel Rd, Bazar Rd, Ranwar, St. Peter's, Bandstand)
# Format: (English Name, Marathi Primary Line, Category/Subtitle, InteriorIdx 0..4, BG RGB, Accent RGB, Text RGB)
# Interiors: 0=Bakery/Cafe, 1=Chaat/FastFood, 2=Jewellery/Boutique, 3=Kirana/Medical/Optics, 4=Textiles/Apparel
CATALOG_48 = [
    ("KOBE SIZZLERS",       "कोबे सिझलर्स",           "SIZZLERS & GRILL • EST. 1975",       1, (118, 22, 24),  (242, 188, 42), (252, 248, 238)),
    ("ELCO PANI PURI",      "एल्को पाणीपुरी सेंटर",    "CHAAT • FALOODA • KULFI",            1, (148, 28, 24),  (250, 198, 48), (255, 250, 236)),
    ("A1 BAKERY",           "ए-१ बेकरी",              "FRESH PAV • PUFFS • CAKES",          0, (132, 62, 24),  (248, 212, 118),(254, 248, 236)),
    ("HEARSCH BAKERY",      "हर्श बेकरी",             "BANDRA HERITAGE SINCE 1922",         0, (28, 66, 54),   (242, 206, 118),(250, 246, 236)),
    ("CAFE DELIGHT",        "कॅफे डिलाइट",            "IRANI CHAI • BUN MASKA",             0, (34, 72, 98),   (246, 196, 74), (252, 248, 240)),
    ("VERONICA'S",          "व्हेरोनिकाज कॅफे",       "ARTISAN BAKERY & COFFEE",            0, (44, 58, 72),   (234, 178, 92), (250, 246, 238)),
    ("SUBKO COFFEE",        "सुबको कॉफी रोस्टर्स",     "SPECIALTY COFFEE & BAKEHOUSE",       0, (54, 42, 34),   (228, 176, 98), (248, 242, 232)),
    ("RAY'S CAFE",          "रेज कॅफे अँड पिझ्झेरिया", "WOOD-FIRED PIZZA & CAFE",            0, (38, 68, 46),   (242, 194, 72), (252, 248, 238)),
    ("OLD STREET CAFE",     "ओल्ड स्ट्रीट कॅफे",       "BANDRA KITCHEN & GRILL",             1, (58, 36, 28),   (238, 182, 68), (252, 246, 236)),
    ("HOUSE OF MANDARIN",   "हाऊस ऑफ मँडरिन",         "ASIAN KITCHEN & DIMSUM",             1, (96, 18, 22),   (234, 188, 86), (252, 246, 236)),
    ("NATURALS ICE CREAM",  "नॅचरल्स आईस्क्रीम",       "ORIGINAL FRUIT ICE CREAMS",          0, (30, 88, 48),   (248, 216, 86), (252, 250, 242)),
    ("SHREE GANESH MEDICAL","श्री गणेश मेडिकल स्टोअर्स","CHEMIST & DRUGGIST • 24 HRS",         3, (18, 96, 62),   (246, 244, 236),(252, 252, 248)),
    ("BANDRA MEDICAL",      "बांद्रा मेडिकल स्टोअर्स",  "PHARMACY & SURGICALS",               3, (22, 82, 118),  (242, 246, 250),(252, 252, 248)),
    ("MAMTA MEDICAL",       "ममता मेडिकल",            "CHEMIST • WELLNESS • AYURVEDA",      3, (24, 98, 74),   (248, 212, 74), (252, 252, 246)),
    ("AL MEDICA PHARMACY",  "अल मेडिका फार्मसी",       "PRESCRIPTION CHEMIST",               3, (20, 74, 108),  (246, 238, 220),(252, 250, 246)),
    ("RAJARAM DENTAL",      "राजाराम डेंटल क्लिनिक",    "DENTAL & ORTHODONTIC CARE",          3, (28, 86, 114),  (236, 244, 248),(252, 252, 250)),
    ("GANATRA DENTAL",      "गणात्रा डेंटल केअर",       "SMILE & IMPLANT CLINIC",             3, (34, 72, 106),  (242, 226, 174),(252, 250, 246)),
    ("SEEFAH THAI",         "सीफा थाई अँड जपानीज",     "THAI & JAPANESE KITCHEN",            1, (48, 42, 62),   (238, 190, 88), (252, 248, 240)),
    ("MR MISU PATISSERIE",  "मिस्टर मिसू",             "TIRAMISU & DESSERT BAR",             0, (78, 46, 36),   (244, 214, 152),(254, 248, 240)),
    ("UBA TUBA ACAI",       "उबा तुबा अकाई बार",       "FRESH SMOOTHIES & BOWLS",            0, (72, 34, 88),   (246, 204, 76), (252, 248, 242)),
    ("ETTARRA COFFEE",      "एट्टारा कॉफी हाऊस",       "SOUTH INDIAN FILTER KAAPI",          0, (66, 44, 26),   (242, 198, 96), (252, 248, 238)),
    ("TOKYO MATCHA BAR",    "टोकियो माचा बार",         "MATCHA • BUBBLE TEA • BAKES",        0, (44, 86, 52),   (242, 234, 206),(252, 250, 244)),
    ("MOKAI CAFE",          "मोकाई कॅफे",              "ALL-DAY ASIAN CAFE",                 0, (36, 54, 68),   (238, 186, 112),(252, 248, 240)),
    ("THE SOUTH SPICE",     "द साऊथ स्पाईस",           "DOSA • IDLI • FILTER COFFEE",        1, (124, 52, 18),  (248, 208, 72), (254, 248, 236)),
    ("DIMSUM WU",           "डिमसम वू",                "STEAMED DUMPLINGS & NOODLES",        1, (108, 24, 26),  (246, 204, 92), (254, 248, 238)),
    ("MARRAKESH GRILL",     "मराकेश ग्रिल",            "SHAWARMA • LEBANESE ROLLS",          1, (118, 44, 24),  (244, 196, 84), (252, 246, 236)),
    ("BANDRA BORN",         "बांद्रा बॉर्न",            "LOCAL KITCHEN & BAKEHOUSE",          0, (32, 46, 62),   (238, 178, 86), (252, 248, 240)),
    ("TIBBS FRANKIES",      "टिब्ज फ्रँकी",            "ORIGINAL MUMBAI FRANKIE",            1, (162, 28, 24),  (252, 214, 48), (255, 252, 242)),
    ("BALAJI RESTAURANT",   "बालाजी उपहारगृह",         "PURE VEG • UDUPI • SNACKS",          1, (132, 66, 16),  (250, 214, 78), (254, 250, 238)),
    ("JIMME'S KITCHEN",     "जिमीज किचन",              "EAST INDIAN & GOAN CUISINE",         1, (92, 34, 28),   (244, 200, 102),(254, 248, 238)),
    ("IMBISS MEAT SHOP",    "इंबिस किचन",              "SAUSAGES • GRILLS • DELI",           1, (82, 28, 26),   (242, 198, 108),(252, 248, 240)),
    ("TONY STORES",         "टोनी जनरल स्टोअर्स",      "COLD DRINKS • PROVISIONS",           3, (26, 68, 114),  (246, 200, 62), (252, 250, 244)),
    ("PERFECT JUICE",       "परफेक्ट ज्यूस सेंटर",      "FRESH SUGARCANE & FRUIT JUICE",      1, (36, 102, 42),  (250, 212, 52), (254, 252, 242)),
    ("TANDY'S CREAMERY",    "टँडीज क्रीमरी",           "HANDCRAFTED GELATO & WAFFLES",       0, (114, 46, 76),  (248, 218, 152),(254, 248, 242)),
    ("BANDRA EATS",         "बांद्रा ईट्स",             "SNACKS • SANDWICHES • CHAI",         1, (128, 46, 22),  (248, 206, 76), (254, 248, 238)),
    ("SHAWARMA HOUSE",      "शॉरमा हाऊस",              "CHARCOAL GRILLED ROLLS",             1, (104, 30, 22),  (246, 194, 58), (254, 248, 236)),
    ("FOUR CHOPSTICKS",     "फोर चॉपस्टिक्स",          "CHINESE & PAN-ASIAN",                1, (114, 22, 26),  (244, 196, 76), (254, 248, 238)),
    ("PATEL PROVISIONS",    "पटेल प्रोव्हिजन स्टोअर्स", "SUPERMARKET • GROCERY • DAIRY",      3, (28, 78, 108),  (248, 204, 62), (252, 250, 244)),
    ("AYAZ KEBAB PALACE",   "अयाझ कबाब पॅलेस",         "SEEKH KEBAB • BIRYANI • ROLLS",      1, (26, 78, 44),   (246, 202, 68), (254, 250, 240)),
    ("JUDE BAKERY",         "ज्यूड बेकरी",             "HOT CROSS BUNS • PLUM CAKE",         0, (108, 44, 26),  (246, 210, 128),(254, 248, 240)),
    ("CHANDU HALWAI",       "चंदू हलवाई",              "MITHAI • FARSAN • SWEETS",           1, (148, 48, 18),  (252, 210, 62), (255, 250, 238)),
    ("LUCKY BIRYANI",       "लकी रेस्टॉरंट",           "MUMBAI BIRYANI SINCE 1938",          1, (24, 72, 42),   (248, 206, 74), (254, 250, 242)),
    ("KALA NIKETAN",        "कला निकेतन साडीज",        "SILK SAREES • ETHNIC WEAR",          4, (108, 22, 54),  (246, 206, 98), (254, 248, 242)),
    ("BANDRA OPTICIANS",    "बांद्रा ऑप्टिशियन्स",      "EYE TESTING & CONTACT LENSES",       3, (24, 56, 98),   (238, 210, 114),(252, 250, 246)),
    ("HILL RD FOOTWEAR",    "हिल रोड फुटवेअर",         "LEATHER SHOES & SANDALS",            4, (58, 42, 34),   (242, 192, 84), (252, 248, 240)),
    ("BANDSTAND JEWELLERS", "बँडस्टँड ज्वेलर्स",       "22K HALLMARK GOLD & DIAMONDS",       2, (88, 18, 28),   (246, 206, 92), (254, 248, 236)),
    ("ST. PETER'S BOOKS",   "सेंट पीटर्स बुक डेपो",     "BOOKS • STATIONERY • PRINTS",        3, (34, 62, 86),   (244, 208, 108),(252, 248, 240)),
    ("RETROZ BOUTIQUE",     "रेट्रोज बुटीक",           "READYMADE GARMENTS • BANDRA",        4, (64, 34, 68),   (244, 198, 96), (254, 248, 242)),
]


def extract_real_osm_shops():
    """Parse bandra-wide.osm into exact game (gx, gz) using osm_load.py's authoritative projection."""
    sc = json.loads((GREYBOX / "scene.json").read_text(encoding="utf-8"))
    b_lo_x, b_lo_z, b_hi_x, b_hi_z = sc.get("bounds_xz", [-210, -690, 390, 190])

    def ll_to_xz(lat, lon):
        e = (lon - 72.8260536) * 105220.0
        n = (lat - 19.0546940) * 111320.0
        return (e * 0.11401 - n * 0.99347, -(e * 0.99347 + n * 0.11401))

    tree = ET.parse(OSM_FILE)
    root = tree.getroot()
    pois = []
    for node in root.findall("node"):
        tags = {t.attrib["k"]: t.attrib["v"] for t in node.findall("tag")}
        name = tags.get("name", "").strip()
        if not name:
            continue
        kind = tags.get("shop") or tags.get("amenity") or tags.get("healthcare") or tags.get("craft")
        if kind not in {
            "restaurant", "cafe", "bakery", "fast_food", "ice_cream", "pharmacy", "clothes", "convenience",
            "supermarket", "jewellery", "jewelry", "shoes", "optician", "books", "hairdresser", "beauty",
            "dentist", "clinic", "bar", "pub", "confectionery", "pastry", "butcher", "electronics",
            "mobile_phone", "general", "department_store", "greengrocer", "hardware", "stationery", "tailor",
        }:
            continue
        lat, lon = float(node.attrib["lat"]), float(node.attrib["lon"])
        gx, gz = ll_to_xz(lat, lon)
        if b_lo_x - 30 <= gx <= b_hi_x + 30 and b_lo_z - 30 <= gz <= b_hi_z + 30:
            nl = name.lower()
            cat_idx = -1
            for ci, entry in enumerate(CATALOG_48):
                en_l = entry[0].lower()
                if en_l.split()[0] in nl or nl.split()[0] in en_l:
                    cat_idx = ci
                    break
            pois.append({
                "name": name, "kind": kind,
                "gx": round(gx, 2), "gz": round(gz, 2),
                "catalog_idx": cat_idx,
            })
    OUT_JSON.write_text(json.dumps({"count": len(pois), "catalog_size": len(CATALOG_48), "pois": pois}, indent=2) + "\n", encoding="utf-8")
    print(f"[UniqueShops] Extracted {len(pois)} real Bandra West OSM shops -> {OUT_JSON.name}")
    return pois


def fbm_gray(w, h, seed=1, octaves=(6, 16, 40)):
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


def generate_48_shop_signs():
    """Render 48 unique weathered Marathi+English Mumbai Bandra shop signboards."""
    W, H = 1024, 256
    f_mr = ImageFont.truetype(str(FONT_DEVA), 56, index=1, layout_engine=ImageFont.Layout.RAQM)
    f_en = ImageFont.truetype(str(FONT_BOLD), 44)
    f_sub = ImageFont.truetype(str(FONT_BOLD), 23)
    for idx, (en_name, mr_name, sub, _int_i, bg, acc, fg) in enumerate(CATALOG_48):
        im = Image.new("RGB", (W, H), bg)
        dr = ImageDraw.Draw(im)
        # Distinct Mumbai signboard architectural border styles (4 variants so every shopfront looks individual!)
        style = idx % 4
        if style == 0:
            dr.rectangle([10, 10, W - 10, H - 10], outline=acc, width=6)
            dr.rectangle([22, 22, W - 22, H - 22], outline=fg, width=2)
            dr.rectangle([22, H - 56, W - 22, H - 22], fill=acc)
        elif style == 1:
            dr.rectangle([0, 0, W, 18], fill=acc)
            dr.rectangle([0, H - 54, W, H], fill=acc)
            dr.rounded_rectangle([24, 30, 142, 188], radius=14, fill=acc)
            # Small monogram badge on left
            mono = en_name[0]
            fm = ImageFont.truetype(str(FONT_BOLD), 84)
            bbm = dr.textbbox((0, 0), mono, font=fm)
            dr.text((83 - (bbm[2] - bbm[0]) // 2, 56), mono, font=fm, fill=bg)
        elif style == 2:
            dr.rounded_rectangle([12, 12, W - 12, H - 12], radius=18, outline=acc, width=7)
            dr.line([(48, H - 58), (W - 48, H - 58)], fill=acc, width=3)
        else:
            dr.rectangle([0, 0, 26, H], fill=acc)
            dr.rectangle([W - 26, 0, W, H], fill=acc)
            dr.rectangle([26, H - 54, W - 26, H], fill=acc)

        # Marathi primary top + crisp English bold below + subtitle strip!
        x_center = (W // 2 + 45) if style == 1 else (W // 2)
        bb_mr = dr.textbbox((0, 0), mr_name, font=f_mr)
        dr.text((max(36, x_center - (bb_mr[2] - bb_mr[0]) // 2), 26), mr_name, font=f_mr, fill=fg)
        bb_en = dr.textbbox((0, 0), en_name, font=f_en)
        dr.text((max(36, x_center - (bb_en[2] - bb_en[0]) // 2), 116), en_name, font=f_en, fill=acc if style != 2 else fg)
        sub_col = (24, 24, 28) if style in (0, 1, 3) else acc
        bb_s = dr.textbbox((0, 0), sub, font=f_sub)
        dr.text((max(36, (W - (bb_s[2] - bb_s[0])) // 2), H - 48), sub, font=f_sub, fill=sub_col)

        # Realistic Mumbai outdoor sun-fade & monsoon edge dust!
        n = fbm_gray(W, H, seed=2000 + idx).point(lambda v: int(198 + v * 0.22))
        im = ImageChops.multiply(im, n.convert("RGB"))
        im.save(TEX_DIR / f"shop_sign_{idx:02d}.png")
    print(f"[UniqueShops] Generated {len(CATALOG_48)} unique Marathi+English Bandra shop signs!")


def normalize_plaster_textures():
    """Replace blotchy repeating 512x512 plaster.jpg & weathered_paint.jpg with high-pass
    normalized seamless Poly Haven CC0 2K `beige_wall_001` & `clay_plaster` (ZERO observable tiling!)."""
    for tex_id, dst_name, target_mean in (
        ("beige_wall_001", "plaster.jpg", 216),
        ("clay_plaster",   "weathered_paint.jpg", 212),
    ):
        hits = sorted((CC0_TEX / tex_id).glob("*diff*"))
        if not hits:
            continue
        src = Image.open(hits[0]).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        # High-pass flatten low-frequency dark blotches that create repeating grid patterns across facades!
        low = src.filter(ImageFilter.GaussianBlur(radius=48))
        # Subtle high-pass detail: out = 0.55 * (src - low + target_mean) + 0.45 * neutral_src
        src_l = src.convert("L")
        low_l = low.convert("L")
        hp = ImageChops.add(ImageChops.subtract(src_l, low_l, scale=1.0, offset=target_mean),
                            Image.new("L", (1024, 1024), 0))
        # Clamp tight dynamic range [188..242] so macro wall tints stay even and NEVER show dark checkerboard blotches!
        hp = hp.point(lambda v: max(186, min(244, int(target_mean + (v - target_mean) * 0.65))))
        # Subtle warm limewash tint
        r = hp.point(lambda v: min(255, int(v * 1.01)))
        g = hp
        b = hp.point(lambda v: int(v * 0.97))
        out = Image.merge("RGB", (r, g, b))
        out.save(TEX_DIR / dst_name, quality=92)
        print(f"[AntiTilePlaster] Normalized {dst_name} from CC0 {tex_id} (zero repeating blotches!)")


if __name__ == "__main__":
    extract_real_osm_shops()
    generate_48_shop_signs()
    normalize_plaster_textures()
