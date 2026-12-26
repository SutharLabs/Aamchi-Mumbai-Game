"""Assemble the camera-matched cabin proofs and reject duplicate motion frames."""
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE=Path(__file__).resolve().parent
MARUTI=HERE.parent/"pedals-ertiga-wagonr"/"reference-fitment"
CAPTIONS=("Previous model", "Refitted at rest", "Clutch depressed", "Brake depressed", "Accelerator depressed")


def make_sheet(directory,title,prefix,rest,extra=None):
    paths=[directory/(name+".png") for name in
           (prefix,rest,"02-clutch-pressed","03-brake-pressed","04-accelerator-pressed")]
    motions=[sha256(path.read_bytes()).hexdigest() for path in paths[1:]]
    if len(set(motions))!=len(motions):
        raise ValueError(f"{title} motion renders contain identical frames.")
    labels=list(CAPTIONS)
    if extra:
        paths.append(directory/(extra+".png"))
        labels.append("Cabin at the open driver's door")
    images=[Image.open(path).convert("RGB") for path in paths]
    width,height=images[0].size
    canvas=Image.new("RGB",(3*width+64,2*height+184),"#14191d")
    draw=ImageDraw.Draw(canvas)
    heading=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",35)
    label=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",24)
    draw.text((16,15),title,fill="#f3f4f6",font=heading)
    draw.text((16,60),"Driver foot controls shown in the complete vehicle model",fill="#bcc9d1",font=label)
    for index,(pic,caption) in enumerate(zip(images,labels)):
        x=16+(index%3)*(width+16)
        if not extra and index>=3:
            x+=(width+16)//2
        y=100+(index//3)*(height+35)
        canvas.paste(pic,(x,y))
        draw.text((x,y+height+4),caption,fill="#f3f4f6",font=label)
    canvas.save(directory/"PedalComparison.jpg",quality=92,subsampling=0)


if __name__=="__main__":
    for slug,title in (("ertiga-tour-m","Maruti Suzuki Ertiga Tour M"),("wagonr-taxi","Maruti Suzuki WagonR Tour H3")):
        make_sheet(MARUTI/slug,title,"00-previous-doorway","01-doorway-rest","05-doorway-context")
    for slug,title in (("hindustan-ambassador","Hindustan Ambassador"),("tata-ace-gold","Tata Ace Gold Diesel")):
        make_sheet(HERE/slug,title,"00-previous-model","01-at-rest")
