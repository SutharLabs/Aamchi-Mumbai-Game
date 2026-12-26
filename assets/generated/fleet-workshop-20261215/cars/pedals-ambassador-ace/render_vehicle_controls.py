"""Compare installed cabin pedals from a reproducible matched view."""
import argparse
from itertools import product
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build_vehicle_controls import PARAMETERS, PEAK
import car_workshop


def find_eye(scene,slug,data):
    period=slug=="hindustan-ambassador"
    x_grid=(.10,.20,.30,.36,.41) if period else (1.04,1.13,1.22,1.30,1.37)
    base=Vector((.19,-.56,.50)) if period else Vector((1.14,-.55,.70))
    options=product(x_grid,(-.48,-.55,-.61,-.66,-.70),
                    tuple(data["floor"]+dz for dz in (.14,.19,.25,.30,.34,.44)))
    poses=json.loads((HERE/slug/"verification.json").read_text())["positions_and_motion"]["1"]
    targets={name:Vector(row["pad_center_m"]) for name,row in poses.items()}
    graph=bpy.context.evaluated_depsgraph_get()
    rows=[]
    for options_xyz in options:
        eye=Vector(options_xyz)
        seen={}
        for name,target in targets.items():
            ray=target-eye
            found,_,_,_,obj,_=scene.ray_cast(graph,eye,ray.normalized(),distance=ray.length+.010)
            seen[name]=obj.name if found else ""
        count=sum(seen[name].startswith(name+" | ") for name in targets)
        rows.append((count*100-(eye-base).length*10,eye,seen))
    _,eye,seen=max(rows,key=lambda row:row[0])
    aim=sum(targets.values(),Vector())/3+Vector((.052,.020,.057))
    print(f"CAMERA {slug} {tuple(eye)} {seen}",flush=True)
    return eye,aim,seen


def set_stage(scene,position,aim,data):
    camera,studio=car_workshop.studio(scene,Vector((-1.6,-.8,0)),Vector((1.9,.8,1.69)))
    camera.location=position
    camera.data.lens=34
    camera.data.clip_start=.015
    car_workshop.aim(camera,aim)
    for name,loc,power,size,color in (
            ("Footwell key",position+Vector((-.07,-.15,.20)),7.0,.31,(1.0,.94,.88)),
            ("Bounced cabin fill",position+Vector((.015,.14,.07)),4.5,.21,(.86,.94,1.0))):
        data=bpy.data.lights.new(name,"AREA")
        data.energy,data.size,data.color=power,size,color
        lamp=bpy.data.objects.new(name,data)
        studio.objects.link(lamp)
        lamp.location=loc
        car_workshop.aim(lamp,aim)
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    scene.cycles.samples=6
    scene.render.resolution_x,scene.render.resolution_y=710,470


def output(scene,folder,name):
    scene.render.filepath=str(folder/(name+".png"))
    bpy.ops.render.render(write_still=True)


def run(slug,skip_before):
    info=PARAMETERS[slug]
    folder=HERE/slug
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Pedals.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    eye,aim,seen=find_eye(scene,slug,info)
    set_stage(scene,eye,aim,info)
    for idx,(state,at) in enumerate((("at-rest",1), *((name.lower()+"-pressed",at) for name,at in PEAK.items())),1):
        scene.frame_set(at)
        output(scene,folder,f"0{idx}-{state}")
    if not skip_before:
        bpy.ops.wm.open_mainfile(filepath=str(HERE.parent/slug/"Workshop.blend"),load_ui=False)
        scene=bpy.context.scene
        scene.frame_set(1)
        set_stage(scene,eye,aim,info)
        output(scene,folder,"00-previous-model")
    (folder/"camera-verification.json").write_text(json.dumps({
        "eye_m":tuple(eye),"aim_m":tuple(aim),"pad_rays":seen,"cutaway":False,
    },indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=PARAMETERS)
    parser.add_argument("--skip-before",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in PARAMETERS:
        if args.model in (None,model):
            run(model,args.skip_before)
