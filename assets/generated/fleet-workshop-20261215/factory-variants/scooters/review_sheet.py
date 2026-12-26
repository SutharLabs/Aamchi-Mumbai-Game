"""Create the matched closed/open and stowed/deployed workshop sheet."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parent
PANELS=(
    ("Honda Activa 6G DLX · external filler", "activa/fuel-lid-closed.png", "activa/fuel-lid-open.png"),
    ("Honda Activa 6G DLX · centre stand", "activa/centre-stand-stowed.png", "activa/centre-stand-deployed.png"),
    ("Vinish mint scooter · side stand", "vinish/side-stand-stowed.png", "vinish/side-stand-deployed.png"),
)


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf",size)


page=Image.new("RGB",(1410,2180),(24,28,34))
draw=ImageDraw.Draw(page)
draw.text((36,19),"Scooter hardware and controls",font=font(47),fill=(238,241,246))
draw.text((36,85),"CLOSED / STOWED",font=font(22),fill=(228,193,142))
draw.text((716,85),"OPEN / DEPLOYED",font=font(22),fill=(228,193,142))
for row,(title,first,second) in enumerate(PANELS):
    y=126+516*row
    draw.text((36,y),title,font=font(28),fill=(208,218,231))
    for column,key in enumerate((first,second)):
        photo=ImageOps.contain(Image.open(ROOT/key).convert("RGB"),(661,466),Image.Resampling.LANCZOS)
        page.paste(photo,(36+680*column,y+36))
draw.text((36,1674),"Honda Activa 6G DLX · underseat compartment",font=font(28),fill=(208,218,231))
photo=ImageOps.contain(Image.open(ROOT/"activa/underseat.png").convert("RGB"),(680,460),Image.Resampling.LANCZOS)
page.paste(photo,(36,1710))
page.save(ROOT/"scooter-hardware-review.jpg",quality=92,optimize=True)
