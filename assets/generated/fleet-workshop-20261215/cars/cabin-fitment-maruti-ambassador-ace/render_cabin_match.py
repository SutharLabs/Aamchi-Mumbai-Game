"""Capture the new cabin finish from exactly the previous witness cameras."""
import argparse
import json
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fit_cabin_surfaces import CARS, MODELS, previous_folder
sys.path.insert(0,str(CARS/"pedals-ambassador-ace"))
from render_reference_fitment import hold_doors_open, studio
from render_vehicle_controls import PARAMETERS, set_stage
import car_workshop


def output(scene,folder,name):
    scene.render.filepath=str(folder/(name+".png"))
    bpy.ops.render.render(write_still=True)


def run(slug):
    source=previous_folder(slug)
    folder=HERE/slug
    receipt=json.loads((source/"camera-verification.json").read_text())
    aim=Vector(receipt["aim_m"])
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Pedals.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    maruti=slug in MODELS[:2]
    if maruti:
        hold_doors_open(scene)
        eye=Vector(receipt["footwell_camera_m"])
        camera=studio(scene,slug,eye,aim,"footwell")
        previous=source/"01-doorway-rest.png"
    else:
        eye=Vector(receipt["eye_m"])
        set_stage(scene,eye,aim,PARAMETERS[slug])
        previous=source/"01-at-rest.png"
    shutil.copy2(previous,folder/"01-previous-footwell.png")
    output(scene,folder,"02-fitted-footwell")
    if slug=="wagonr-taxi":
        eye=Vector(receipt["doorway_camera_m"])
        camera.location=eye+Vector((-.10,-.15,.12))
        camera.data.lens=26
        car_workshop.aim(camera,aim+Vector((-.21,.036,.150)))
        shutil.copy2(source/"05-doorway-context.png",folder/"03-previous-doorway.png")
        output(scene,folder,"04-fitted-doorway")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if args.model in (None,model):
            run(model)
