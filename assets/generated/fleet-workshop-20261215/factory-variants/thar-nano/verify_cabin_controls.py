"""Evaluate the pedal sweep against the modeled floor and render the cabin proof."""
import json
from pathlib import Path
import sys
import math

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from factory_models import proof
from cabin_controls import cabin_surfaces, clearance_mm
from mechanisms import clip_pose


def tread_vertices(part):
    evaluated=part.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]


DOORWAY = {
    "thar": ((-.27,-1.07,.992),(.32,-.393,.668),32),
    "nano": ((.15,-.945,.760),(.687,-.325,.538),31),
}


def doorway_proof(directory, variant, name, clips, frame):
    camera,target,lens=DOORWAY[variant]
    proof(directory,camera,target,name,clips,frame,lens,True)


def review(variant, render, previous=None):
    directory=HERE/variant
    name=variant.title()
    bpy.ops.wm.open_mainfile(filepath=str(directory/"Factory.blend"))
    scene=bpy.context.scene
    shell=cabin_surfaces(name)
    results={}
    positions=[]
    for label in ("Clutch","Brake","Accelerator"):
        part=bpy.data.objects[f"{name} {label} | rubber tread pad"]
        pivot=bpy.data.objects[f"{name} {label} pedal pivot"]
        shank=bpy.data.objects[f"{name} {label} | stamped lever shank"]
        clip=label+" pedal press and return"
        clip_pose(scene,(),1)
        neutral=part.matrix_world.translation.copy()
        fixed=pivot.matrix_world.translation.copy()
        positions.append(neutral)
        facing=part.matrix_world.to_quaternion() @ Vector((-1,0,0))
        tilt=math.degrees(math.asin(facing.z))
        if facing.x>=0 or tilt<20 or fixed.z<=neutral.z+.15:
            raise RuntimeError(f"{name} {label} has incorrect pad pitch or hanger location")
        for fixed_part in [o for o in scene.objects if o.name.startswith(f"{name} {label} folded carrier")]:
            if fixed_part.parent==pivot:
                raise RuntimeError(f"{fixed_part.name} was incorrectly attached to the moving lever")
        samples=tuple(range(1,62,3))
        gap, shaft_gap, travel=float("inf"),float("inf"),0.0
        grips=[o for o in pivot.children if " | molded grip" in o.name or " | satin pedal surround" in o.name]
        for frame in samples:
            clip_pose(scene,(clip,),frame)
            points=(vertex for piece in [part,*grips] for vertex in tread_vertices(piece))
            gap=min(gap, *(clearance_mm(shell,vertex) for vertex in points))
            shaft_points=[v for v in tread_vertices(shank) if v.z<fixed.z-.072]
            shaft_gap=min(shaft_gap, *(clearance_mm(shell,vertex) for vertex in shaft_points))
            if (pivot.matrix_world.translation-fixed).length>1e-5:
                raise RuntimeError(f"{name} {label} pin moves at frame {frame}")
            travel=max(travel,(part.matrix_world.translation-neutral).length)
        if gap<5.0 or shaft_gap<1.0 or travel<.025:
            raise RuntimeError(f"{name} {label}: pad clearance {gap:.2f} mm, lower shank clearance "
                               f"{shaft_gap:.2f} mm, movement {travel*1000:.2f} mm")
        results[label]={"sampled_pose_count":len(samples),
                        "minimum_evaluated_pad_clearance_mm":round(gap,2),
                        "minimum_evaluated_lower_shank_clearance_mm":round(shaft_gap,2),
                        "maximum_pad_displacement_mm":round(travel*1000,2),
                        "pitch_up_deg":round(tilt,2),
                        "rest_pad_height_above_vehicle_ground_mm":round(neutral.z*1000,1),
                        "rest_pad_blender_m":[round(value,4) for value in neutral],
                        "fixed_pivot":True}
    spacings=[round((a.y-b.y)*1000,1) for a,b in zip(positions,positions[1:])]
    if len(spacings)!=2 or min(spacings)<65 or max(spacings)>110:
        raise RuntimeError(f"{name} pedal order or spacing no longer matches the layout: {spacings}")
    if positions[2].x<=positions[1].x or positions[2].z>=positions[1].z:
        raise RuntimeError(f"{name} accelerator should rest ahead of and below the service brake")
    results["successive_pad_spacing_mm"]=spacings
    (directory/"pedal-contact-verification.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(results),flush=True)
    if not render:
        return
    doorway_proof(directory,variant,"pedal-controls",("Right front door",),45)
    doorway_proof(directory,variant,"pedals-depressed",
                  ("Right front door","Clutch pedal press and return"),25)
    if previous:
        bpy.ops.wm.open_mainfile(filepath=previous)
        doorway_proof(directory,variant,"pedals-before-doorway",("Right front door",),45)


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    previous=args[args.index("--before")+1] if "--before" in args else None
    review(args[0],"--render" in args[1:],previous)

