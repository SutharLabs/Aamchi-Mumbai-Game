"""Paint properly shaped storefront lettering using the game's pinned Marathi font."""

from pathlib import Path


LAYERS = Path(__file__).resolve().parent
DEVANAGARI_FONT = LAYERS.parents[5] / "prototype/startup/art/NotoSansDevanagari.ttf"
SAMATA_FASCIA = "samata-marathi-fascia.png"
SAMATA_FASCIA_SIZE = (2048, 312)


def paint_label(image, text, at, extent, font_path, language, ink, *, stroke=2):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(str(font_path), 128, layout_engine=ImageFont.Layout.RAQM)
    bounds = font.getbbox(text, language=language, stroke_width=stroke)
    swatch = Image.new("L", (bounds[2] - bounds[0], bounds[3] - bounds[1]))
    ImageDraw.Draw(swatch).text((-bounds[0], -bounds[1]), text, fill=255, font=font,
                                stroke_width=stroke, language=language)
    mask = swatch.crop(swatch.getbbox()).resize(extent, Image.Resampling.LANCZOS)
    image.paste(ink, at, mask)


def paint_samata():
    """Repaint the documented blue Marathi/English Marian Terrace sign."""
    from PIL import Image

    # Hindustan Times, February 2024, Marian Terrace facing Chapel Road.
    # Original Unicode lettering follows the photographed wording and hierarchy.
    paint = Image.new("RGB", SAMATA_FASCIA_SIZE, "#25376d")
    serif = Path("C:/Windows/Fonts/georgia.ttf")
    if not serif.is_file():
        serif = DEVANAGARI_FONT
    font = DEVANAGARI_FONT
    ink = "#f3ebd4"
    paint_label(paint, "Samata Sahakari Bank Ltd.", (83, 27), (1880, 85), serif, "en", ink)
    paint_label(paint, "समता सहकारी बँक लि.", (117, 126), (1812, 97), font, "mr", ink)
    paint_label(paint, "BANDRA BRANCH – WITH SAFE DEPOSIT LOCKERS", (78, 254),
                (1014, 28), font, "en", ink, stroke=1)
    paint_label(paint, "वांद्रे शाखा - सुरक्षित जमा कक्ष", (1190, 252),
                (772, 31), font, "mr", ink, stroke=1)
    paint.save(LAYERS / "tex" / SAMATA_FASCIA)


if __name__ == "__main__":
    paint_samata()

