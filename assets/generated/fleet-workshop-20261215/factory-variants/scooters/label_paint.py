"""Paint the independent FUEL and SEAT controls."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

folder=Path(__file__).resolve().parent/"activa/paint"
folder.mkdir(parents=True,exist_ok=True)
layout=Image.new("RGB",(256,384),(36,38,41))
draw=ImageDraw.Draw(layout)
font=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',63)
draw.text((128,89),"FUEL",font=font,fill=(235,228,211),anchor="mm")
draw.line((25,191,230,191),fill=(77,79,82),width=6)
draw.text((128,285),"SEAT",font=font,fill=(235,228,211),anchor="mm")
layout.save(folder/"fuel-seat.png")
