"""Validate seat floor contact, movement and jamb assignment in the saved model."""
import json
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from factory_models import proof
from mechanisms import clip_pose
from seat_supports import surface, vertical_hit


def matches(prefix):
    return [part for part in bpy.context.scene.objects if part.name.startswith(prefix) and part.type=="MESH"]


def position(label, low):
    obj=bpy.data.objects[label]
    points=[obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    return min(point.z for point in points) if low else max(point.z for point in points)


def floor_plate_checks(stations):
    largest=0.0
    for item in stations:
        x,y=item["xy_m"]
        target=item["floor_m"]
        plates=[surface(part) for part in matches(item["name"]+" floor mounting plate")]
        bottom=vertical_hit(plates,x,y,target-.020,1)
        if bottom>target+.001:
            raise RuntimeError(f"Seat foot raised above floor: {item} -> {bottom}")
        largest=max(largest,bottom-target)
        if "seat_contact_m" in item:
            riser=[surface(part) for part in matches(item["name"]+" pressed riser")]
            top=vertical_hit(riser,x,y,item["seat_contact_m"]+.035,-1)
            # Front Nano risers use a separate upper tab above the attached rail.
            if "Nano front" in item["name"]:
                tabs=[surface(part) for part in matches(item["name"]+" cushion mounting tab")]
                top=vertical_hit(tabs,x,y,item["seat_contact_m"]+.035,-1)
            if abs(top-item["seat_contact_m"])>.007:
                raise RuntimeError(f"Mount top misses measured cushion or rail: {item} -> {top}")
    return round(largest*1000,3)


def thar_travel(scene):
    contact = {"tip_and_slide_frames":0,"driver_adjustment_frames":0}
    overlap_min=100.0
    for clip,key,frames,side,y in (
        ("Left co-driver tip and slide","tip_and_slide_frames",(1,12,23,28,34,45,65,86,96,106),"left",.409),
        ("Driver seat slide and height","driver_adjustment_frames",(1,12,24,35,45,55,65,76,86,97,107),"right",-.409),
    ):
        cushion=bpy.data.objects[f"Thar front {side} | contoured base and bolsters"]
        clip_pose(scene,(),1)
        base_z=cushion.matrix_world.translation.z
        for frame in frames:
            clip_pose(scene,(clip,),frame)
            if side=="left" and abs(cushion.matrix_world.translation.z-base_z)>.001:
                raise RuntimeError(f"Co-driver cushion lifts during backrest movement at frame {frame}")
            for lane in (y-.127,y+.127):
                prefix=f"Thar {side} front rail {lane:+.3f}"
                clearance=position(prefix+" lower riser sleeve",False)-position(prefix+" upper seat-pan post",True)
                overlap_min=min(overlap_min,clearance)
                if clearance<-.001:
                    raise RuntimeError(f"Seat risers separate during {clip}, frame {frame}: {clearance}")
                fixed=bpy.data.objects[prefix+" fixed floor track"]
                carriage=bpy.data.objects[prefix+" nested moving carriage"]
                reach=abs(fixed.matrix_world.translation.x-carriage.matrix_world.translation.x)+.29/2
                if reach>.53/2+.002:
                    raise RuntimeError(f"Seat carriage leaves track in {clip}, frame {frame}")
            contact[key]+=1
    contact["minimum_riser_overlap_mm"]=round(overlap_min*1000,3)
    return contact


def check(model,render):
    directory=HERE/model
    bpy.ops.wm.open_mainfile(filepath=str(directory/"Factory.blend"))
    scene=bpy.context.scene
    clip_pose(scene,(),1)
    record=json.loads((directory/"mechanisms.json").read_text(encoding="utf-8"))
    stations=record["seat_support_stations"]
    verdict={"measured_floor_mounts":len(stations),"max_positive_mount_gap_mm":floor_plate_checks(stations)}
    if model=="thar":
        verdict.update(thar_travel(scene))
        for side in ("left","right"):
            body=bpy.data.objects[f"Thar {side} fixed upper jamb painted steel return"]
            seal=bpy.data.objects[f"Thar {side} upper jamb rubber weatherseal"]
            door=bpy.data.objects[f"Thar {side} door | skin and window frame"]
            assert body.parent is None and seal.parent is None
            assert body.data.materials[0]==door.data.materials[0]
            assert body.data.materials[0]!=seal.data.materials[0]
        verdict["painted_fixed_upper_jambs"]=2
    else:
        shell=surface(bpy.data.objects["Body section - Nano LX taupe cross-weave seat"])
        pans=[surface(obj) for obj in matches("Nano formed front seat underpan")]
        clearance=[]
        for station in stations:
            if not station["name"].startswith("Nano front"):
                continue
            x,y=station["xy_m"]
            top=station["seat_contact_m"]
            pan=vertical_hit(pans,x,y,.544,1)
            cloth=vertical_hit([shell],x,y,.581,1)
            if not pan <= top < cloth-.018:
                raise RuntimeError(f"Nano mount does not terminate inside its pan beneath the cushion: {station}")
            clearance.append(cloth-top)
        verdict["minimum_front_mount_to_visible_upholstery_mm"]=round(min(clearance)*1000,3)
    (directory/"seat-support-verification.json").write_text(json.dumps(verdict,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verdict),flush=True)
    if not render:
        return
    if model=="thar":
        proof(directory,(-.67,-3.12,1.83),(.02,-.50,1.12),"right-open-door-jamb",
              ("Right front door",),45,37,True)
        proof(directory,(-.68,2.14,1.14),(-.21,.30,.83),"co-driver-seat-rails",
              ("Left front door","Left co-driver tip and slide"),52,36,True)
    else:
        proof(directory,(-.17,-2.08,1.00),(.12,-.27,.58),"front-seat-rails",
              ("Right front door",),48,38,True)
        proof(directory,(-1.37,-2.21,1.06),(-.65,-.23,.59),"rear-bench-mounts",
              ("Right rear door",),49,41,True)


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    check(args[0],"--render" in args[1:])

