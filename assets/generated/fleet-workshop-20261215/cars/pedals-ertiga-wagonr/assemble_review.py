"""Make a matched comparison from each vehicle's complete set of proof frames."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
LABELS = (
    ("01-baseline", "Previous pedal geometry"),
    ("02-revised-rest", "Rebuilt assembly at rest"),
    ("03-clutch-pressed", "Clutch pressed"),
    ("04-brake-pressed", "Brake pressed"),
)


def comparison(folder, title):
    renders = [(Image.open(folder / (name + ".png")).convert("RGB"), label) for name, label in LABELS]
    width, height = renders[0][0].size
    sheet = Image.new("RGB", (width * 2 + 48, (height + 42) * 2 + 95), "#12171c")
    draw = ImageDraw.Draw(sheet)
    heading = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 33)
    label_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
    draw.text((16, 16), title, font=heading, fill="#f4f3f0")
    draw.text((17, 58), "Driver-side cutaway with the same camera and lighting in all four frames",
              font=label_font, fill="#b9c2cc")
    for index, (frame, label) in enumerate(renders):
        x = 16 + (index % 2) * (width + 16)
        y = 95 + (index // 2) * (height + 42)
        sheet.paste(frame, (x, y))
        draw.text((x, y + height + 6), label, font=label_font, fill="#f4f3f0")
    sheet.save(folder / "PedalComparison.jpg", quality=94, subsampling=0)


if __name__ == "__main__":
    comparison(HERE / "ertiga-tour-m", "Maruti Suzuki Ertiga Tour M")
    comparison(HERE / "wagonr-taxi", "Maruti Suzuki WagonR Tour H3")
