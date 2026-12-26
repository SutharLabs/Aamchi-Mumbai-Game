"""Lay out the measured cabin support comparison frames."""
from pathlib import Path
import argparse
from PIL import Image, ImageDraw, ImageFont

HERE=Path(__file__).resolve().parent
MODELS={"ertiga-tour-m":("Ertiga Tour M","cabin-cutaway","Third row       •       Second row       •       Front row"),
        "wagonr-taxi":("WagonR Tour H3 taxi","mount-detail","Rear bench                          •                          Front row")}
def compare(slug,info):
    title,suffix,rows=info
    folder=HERE/slug
    images=[]
    for state in ("before","after"):
        with Image.open(folder/f"{state}-{suffix}.png") as source:
            if source.size!=(900,500):
                raise ValueError(f"Wrong view size for {slug} {state}")
            images.append(source.convert("RGB"))
    frame=Image.new("RGB",(1884,666),"#151d25")
    draw=ImageDraw.Draw(frame)
    fonts=Path("C:/Windows/Fonts")
    big=ImageFont.truetype(str(fonts/"segoeuib.ttf"),42)
    standard=ImageFont.truetype(str(fonts/"segoeui.ttf"),23)
    draw.text((28,18),title+" | Seat supports",font=big,fill="white")
    for x,label,pic in zip((28,956),("Before","Revised"),images):
        draw.text((x,71),label,font=standard,fill="#e2ede8")
        frame.paste(pic,(x,108))
        draw.text((x+126,624),rows,font=standard,fill="#a8bdc7")
    frame.save(folder/"SeatSupportComparison.jpg",quality=94,subsampling=0)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    opts=parser.parse_args()
    for key,info in MODELS.items():
        if opts.model in (None,key):
            compare(key,info)
