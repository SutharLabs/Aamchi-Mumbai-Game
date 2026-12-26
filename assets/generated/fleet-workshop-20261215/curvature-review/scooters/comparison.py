"""Pair original and refined scooter curves under the same cameras."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)


def sheet(tag, name, original, revised, detail_names):
    width = 1380
    canvas = Image.new("RGB",(width,127+len(detail_names)*471),(24,28,34))
    draw = ImageDraw.Draw(canvas)
    draw.text((40,25),name,font=font(46),fill=(237,242,250))
    draw.text((40,90),"Previous mesh",font=font(25),fill=(225,198,151))
    draw.text((707,90),"Revised mesh",font=font(25),fill=(225,198,151))
    for row, detail in enumerate(detail_names):
        y = 131 + row*471
        draw.text((40,y),detail.title(),font=font(24),fill=(198,212,227))
        for column, directory in enumerate((original,revised)):
            file = HERE/tag/directory/(detail+".png")
            view = ImageOps.contain(Image.open(file).convert("RGB"),(635,430),Image.Resampling.LANCZOS)
            canvas.paste(view,(40+667*column,y+32))
    canvas.save(HERE/tag/"curve-comparison.jpg",quality=92,optimize=True)


sheet("activa","Honda Activa 6G DLX","01-source","09-envelope-fit",("side","front","fender","rear","seat"))
sheet("vinish","Vinish mint scooter","05-source","07-shield-and-tail",("side","front","fender","rear"))
