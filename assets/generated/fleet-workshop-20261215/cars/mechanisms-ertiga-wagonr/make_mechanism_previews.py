"""Assemble the three inspected mechanism frames into a review image."""
from pathlib import Path
import argparse

from PIL import Image, ImageDraw, ImageFont

HERE=Path(__file__).resolve().parent
TITLES={"ertiga-tour-m":"Ertiga Tour M","wagonr-taxi":"WagonR Tour H3 taxi"}

def build(key,title):
    directory=HERE/key
    source_time=(directory/"Mechanisms.blend").stat().st_mtime_ns
    names=("doors-parked","doors-open","wipers-at-end")
    views=[]
    for name in names:
        path=directory/(name+".png")
        if path.stat().st_mtime_ns<source_time:
            raise ValueError(f"Stale movement proof {path}")
        with Image.open(path) as original:
            views.append(original.convert("RGB"))
    font_path=Path("C:/Windows/Fonts")
    title_font=ImageFont.truetype(str(font_path/"segoeuib.ttf"),43)
    label_font=ImageFont.truetype(str(font_path/"segoeui.ttf"),24)
    board=Image.new("RGB",(2288,650),"#151e26")
    draw=ImageDraw.Draw(board)
    draw.text((36,20),title,font=title_font,fill="#fff")
    draw.text((36,80),"Articulated model / Blender verification frames",font=label_font,fill="#a9bdc8")
    for i,(label,view) in enumerate(zip(("Parked","Side doors open","Wiper sweep"),views)):
        x=36+750*i
        draw.text((x,123),label,font=label_font,fill="#e6f0f4")
        board.paste(view,(x,160))
    board.save(directory/"MotionProof.jpg",quality=92,subsampling=0)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",choices=TITLES)
    opts=p.parse_args()
    for name,title in TITLES.items():
        if opts.model in (name,None):
            build(name,title)
