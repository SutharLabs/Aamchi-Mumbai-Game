"""Index the completed geometry revisions and compose their review images."""
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont, ImageOps


HERE = Path(__file__).resolve().parent
CAR_PAIR = HERE.parent / "cars" / "proportions-ertiga-wagonr"


def paths(files):
    return [f.relative_to(HERE.parent).as_posix() for f in files]


def payload(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def verify_image(file):
    with Image.open(file) as photo:
        photo.verify()


def root_runs():
    rows=[]
    for p in sorted((HERE/"thar-nano").glob("*/run.json")):
        data=payload(p)
        frame=p.parent/data["render"]
        verify_image(frame)
        rows.append({"name":data["run"],"receipt":paths([p])[0],"frames":paths([frame])})
    return rows


def scooter_runs():
    rows=[]
    for name in ("activa","vinish"):
        receipt=HERE/"scooters"/name/"review.json"
        for data in payload(receipt):
            images=[receipt.parent/frame for frame in data["frames"]]
            for frame in images:
                verify_image(frame)
            rows.append({"name":name+" "+data["run"],"receipt":paths([receipt])[0],"frames":paths(images)})
    endpoints=HERE/"scooters"/"activa"/"08-measured-endpoints"/"endpoints.json"
    if endpoints.is_file():
        payload(endpoints)
        rows.append({"name":"activa 08-measured-endpoints","receipt":paths([endpoints])[0],"frames":[]})
    return sorted(rows,key=lambda item:item["name"])


def car_runs():
    rows=[]
    for name in ("ertiga-tour-m","wagonr-taxi"):
        receipt=CAR_PAIR/name/"report.json"
        for data in payload(receipt)["runs"]:
            rows.append({"name":name+" "+str(data["run"]),"receipt":paths([receipt])[0],
                         "review":data["description"],"triangles":data["after_triangles"]})
    return rows


def bus_runs():
    folder=HERE/"bus-wheel-housings"
    rows=[]
    for p in sorted(folder.iterdir()):
        if not p.is_dir() or not re.match(r"^\d\d-",p.name):
            continue
        checks=sorted(p.glob("*.json"))
        if not checks:
            continue
        for f in checks:
            payload(f)
        frames=sorted(p.rglob("*.png"))
        for frame in frames:
            verify_image(frame)
        rows.append({"name":p.name,"receipts":paths(checks),"frames":paths(frames)})
    return rows


def bus_preview():
    folder=HERE/"bus-wheel-housings"
    for stage in reversed(sorted(folder.iterdir())):
        if stage.is_dir() and re.match(r"^\d\d-",stage.name):
            images=list(stage.rglob("revised-rear.png"))
            photos=[p for p in images if "electric-ac" in p.parts]
            if photos:
                return photos[0]
    raise FileNotFoundError("The paired electric wheel cover render is still pending.")


def newest_activa_frame():
    folder=HERE/"scooters"/"activa"
    return sorted(folder.glob("*/front.png"))[-1]


def preview():
    panels = (
        ("Thar rear seats and internal trim", HERE/"thar-nano/15-thar-controls/rear-cabin.png"),
        ("BEST electric rear wheel housing", bus_preview()),
        ("Honda Activa exterior profile", newest_activa_frame()),
        ("WagonR Tour H3 front contour", CAR_PAIR/"wagonr-taxi/after/front.png"),
        ("Ertiga Tour M glazing and crown", CAR_PAIR/"ertiga-tour-m/after/front.png"),
        ("Tata Nano corrected stance", HERE/"thar-nano/07-nano-surfaces/review.png"),
    )
    sheet=Image.new("RGB",(1290,1176),"#151a20")
    draw=ImageDraw.Draw(sheet)
    headline=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",32)
    body=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",19)
    draw.text((30,19),"Aamchi Mumbai vehicle geometry review",font=headline,fill="#f4f6fa")
    for i,(name,source) in enumerate(panels):
        x,y=30+625*(i%2),85+362*(i//2)
        with Image.open(source) as image:
            picture=ImageOps.contain(image.convert("RGB"),(606,323), Image.Resampling.LANCZOS)
        draw.rectangle((x,y,x+606,y+323),fill="#232d37")
        sheet.paste(picture,(x+(606-picture.width)//2,y+(323-picture.height)//2))
        draw.text((x,y+327),name,font=body,fill="#f4f6fa")
    sheet.save(HERE/"review-overview.jpg",quality=94,optimize=True)


def main():
    lanes={"Thar and Nano":root_runs(),"Other cars":car_runs(),
           "Scooters":scooter_runs(),"BEST buses":bus_runs()}
    record={"total":sum(len(runs) for runs in lanes.values()),
            "counts":{name:len(runs) for name,runs in lanes.items()},"runs":lanes}
    if record["total"]<20:
        raise ValueError(f"Expected at least 20 logged runs, found {record['total']}")
    (HERE/"run-index.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    preview()
    print({k:v for k,v in record.items() if k!="runs"})

if __name__=="__main__":
    main()
