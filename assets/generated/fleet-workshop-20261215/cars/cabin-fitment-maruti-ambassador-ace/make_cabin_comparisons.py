"""Compile the identical-camera material and fitment comparisons."""
from pathlib import Path

from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent
MODELS={
    "ertiga-tour-m":"Maruti Suzuki Ertiga Tour M",
    "wagonr-taxi":"Maruti Suzuki WagonR Tour H3",
    "hindustan-ambassador":"Hindustan Ambassador",
    "tata-ace-gold":"Tata Ace Gold Diesel",
}


def compare(slug,title):
    folder=ROOT/slug
    sources=[("01-previous-footwell","Previous footwell"),("02-fitted-footwell","Refitted footwell")]
    if slug=="wagonr-taxi":
        sources.extend((("03-previous-doorway","Previous door and dash edge"),
                        ("04-fitted-doorway","Corrected door and dash edge")))
    images=[(Image.open(folder/(file+".png")).convert("RGB"),caption) for file,caption in sources]
    width,height=images[0][0].size
    rows=len(images)//2
    canvas=Image.new("RGB",(width*2+48,98+(height+47)*rows),"#12171c")
    draw=ImageDraw.Draw(canvas)
    heading=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",34)
    label=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",23)
    draw.text((16,14),title,font=heading,fill="#f4f3f0")
    draw.text((17,57),"Matching camera, lighting and cabin pose",font=label,fill="#b9c2cc")
    for index,(pic,caption) in enumerate(images):
        at=(16+index%2*(width+16),94+index//2*(height+45))
        canvas.paste(pic,at)
        draw.text((at[0],at[1]+height+4),caption,font=label,fill="#f4f3f0")
    canvas.save(folder/"CabinFitmentComparison.jpg",quality=93,subsampling=0)


if __name__=="__main__":
    for model,label in MODELS.items():
        compare(model,label)
