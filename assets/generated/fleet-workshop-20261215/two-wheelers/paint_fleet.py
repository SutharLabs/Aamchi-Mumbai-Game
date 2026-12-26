"""Paint original artwork and part-finish brush layers for the working copies."""
from math import cos, sin, radians
from pathlib import Path
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent / "paint"
SIZE = 512
STYLE = {
    "satin-chrome": ((135,143,150), (185,190,192), (62,65,71)),
    "black-moulding": ((32,33,36), (73,75,77), (11,14,16)),
    "aged-black-enamel": ((28,30,33), (85,87,88), (15,17,21)),
    "painted-steel": ((31,34,37), (64,69,78), (13,14,17)),
    "rubber": ((27,27,26), (52,51,47), (12,14,14)),
    "amber-lens": ((212,94,15), (255,167,52), (145,42,9)),
}
ROOT.mkdir(exist_ok=True)

def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)

def strokes(name, base, polish, dark):
    image = Image.new("RGB", (SIZE,SIZE), base)
    dust = Image.new("RGBA", image.size)
    brush = ImageDraw.Draw(dust, "RGBA")
    paths = (
        ([(5,84),(115,67),(275,72),(460,93),(507,105)], polish, 34, 28),
        ([(5,290),(170,274),(324,285),(507,302)], dark, 26, 50),
        ([(2,410),(115,394),(280,403),(507,433)], dark, 18, 28),
        ([(0,475),(117,457),(295,479),(512,466)], polish, 22, 21),
    )
    for points,color,width,opacity in paths:
        brush.line(points, fill=(*color,opacity),width=width, joint="curve")
    dust = dust.filter(ImageFilter.GaussianBlur(13))
    tiny = ImageDraw.Draw(dust, "RGBA")
    rng = random.Random(27)
    for i in range(52):
        x,y = rng.randrange(17,488),rng.randrange(24,490)
        tiny.line([(x,y),(x+rng.randrange(3,16),y+1)], fill=(*polish,rng.randrange(9,28)),width=1)
    dust.save(ROOT / (name+"-brush.png"))
    Image.alpha_composite(image.convert("RGBA"),dust).convert("RGB").save(ROOT/(name+".png"))

def instrument(kind, halo, needle, top, bottom, full, segment, lcd=False):
    art=Image.new("RGB", (SIZE,SIZE), (20,22,24))
    d=ImageDraw.Draw(art)
    d.ellipse((15,15,497,497), fill=(23,26,28), outline=(96,100,102), width=5)
    d.arc((26,26,486,486), 131, 410, fill=halo, width=4)
    for i in range(full+1):
        theta = radians(138 + i/full*264)
        big = i%segment==0
        dx,dy=cos(theta), sin(theta)
        inner=203 if not big else 181
        a=(256+inner*dx,256+inner*dy)
        b=(256+218*dx,256+218*dy)
        d.line([a,b], fill=halo if i>full*.82 and kind=="pulsar" else (232,232,225), width=5 if big else 2)
        if big:
            value = str(i if kind=="pulsar" else round(i*140/full/20)*20)
            d.text((256+155*dx,256+155*dy),value,fill=(237,232,216), font=font(28),anchor="mm")
    d.text((256,142),top,font=font(24),fill=(217,221,214),anchor="mm")
    d.text((256,180),bottom,font=font(20),fill=(185,193,187),anchor="mm")
    d.rounded_rectangle((170,335,342,376),radius=8, fill=(68,85,70) if lcd else (235,226,192),outline=(96,104,99),width=4)
    d.text((256,355),"00000.0",font=font(29),fill=(14,25,17),anchor="mm")
    d.polygon([(243,248),(257,263),(109,375)], fill=needle)
    d.ellipse((235,235,277,277),fill=(21,23,26),outline=(95,99,100),width=3)
    art.save(ROOT/(kind+"-dial.png"))

def panel(name, background, labels, fill):
    art=Image.new("RGB", (SIZE,SIZE), (22,25,25))
    d=ImageDraw.Draw(art)
    d.rounded_rectangle((10,10,502,502),radius=52,fill=background,outline=(75,79,80),width=10)
    for index,(word,size,colour) in enumerate(labels):
        d.text((256,105 + index*140), word,font=font(size),fill=colour or fill, anchor="mm")
    art.save(ROOT/(name+".png"))

for name, colours in STYLE.items():
    strokes(name, *colours)
instrument("pulsar",(192,52,38),(244,63,46),"DTS-i","x1000 r/min",12,2)
instrument("classic",(208,193,167),(234,227,206),"CLASSIC 350","km/h",28,4)
instrument("rx100",(223,170,101),(236,131,30),"YAMAHA","km/h",28,4)
panel("pulsar-lcd",(95,115,106),[("0",180,None),("km/h",65,None),("TRIP 000.0",60,None)],(13,32,29))
panel("rx100-left",(24,26,27),[("TURN",82,(231,154,42)),("NEUTRAL",61,(123,182,80)),("HIGH BEAM",57,(100,145,211))],None)
panel("rx100-right",(23,25,26),[("IGNITION",71,None),("OFF  ON",77,None),("LOCK",80,None)],(227,218,191))
panel("activa-lights",(36,37,39),[("HI",102,None),("—",80,None),("LO",102,None)],(229,228,215))
panel("activa-start",(165,31,33),[("STOP",78,None),("RUN",79,None),("START",71,None)],(248,233,223))


def optics(name, base, highlight, shading):
    lens = Image.new("RGB", (SIZE, SIZE), base)
    d = ImageDraw.Draw(lens)
    for column in range(8, 505, 12):
        d.line((column, 9, column, 503), fill=shading, width=3)
        d.line((column+4, 9, column+4, 503), fill=highlight, width=2)
    for row in (98, 155, 331, 395):
        d.line((15, row, 497, row), fill=highlight, width=4)
    wash = Image.new("RGBA", lens.size)
    glint = ImageDraw.Draw(wash)
    glint.polygon([(1,26),(501,97),(501,119),(2,81)], fill=(*highlight,65))
    glint.polygon([(1,275),(501,160),(501,197),(2,331)], fill=(*shading,52))
    wash = wash.filter(ImageFilter.GaussianBlur(17))
    Image.alpha_composite(lens.convert("RGBA"), wash).convert("RGB").save(ROOT / (name + ".png"))


optics("halogen-fluted", (180,179,173), (210,207,198), (134,137,133))
optics("indicator-amber", (205,96,26), (237,137,43), (134,54,12))
optics("ruby-lens", (169,25,29), (208,43,47), (112,16,20))
