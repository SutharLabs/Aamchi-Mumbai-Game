"""Measure continuous blade contact and the arm anchor on the saved meshes."""
import json
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from factory_models import names, proof
from mechanisms import clip_pose
from wiper_geometry import windshield_surface


def blade_edges(obj, dependency_graph):
    evaluated = obj.evaluated_get(dependency_graph)
    return [evaluated.matrix_world @ vertex.co for vertex in evaluated.data.vertices
            if vertex.index % 6 in (0,1)]


def check(model, render, extra_views=False):
    directory = HERE/model
    bpy.ops.wm.open_mainfile(filepath=str(directory/"Factory.blend"))
    scene = bpy.context.scene
    clip = "Single windshield wipe" if model=="nano" else "Twin windshield wipe"
    screen = windshield_surface(names("Transparent_Glass" if model=="nano" else "aiStandardSurface41SG"))
    blades = [o for o in scene.objects if o.name.endswith("rubber blade contact strip")]
    assert len(blades) == (1 if model=="nano" else 2), f"Wrong number of blades for {model}"
    receipts = {}
    for frame in range(1,35):
        clip_pose(scene,(clip,),frame)
        evaluated = bpy.context.evaluated_depsgraph_get()
        for blade in blades:
            labels = receipts.setdefault(blade.name,{"frames":0,"max_contact_gap_mm":0.0,"max_arm_anchor_span_mm":0.0})
            distances = [screen.find_nearest(position)[-1] for position in blade_edges(blade,evaluated)]
            labels["max_contact_gap_mm"] = max(labels["max_contact_gap_mm"],round(1000*max(distances),3))
            arm = bpy.data.objects[blade.name.removesuffix(" rubber blade contact strip")+" sprung steel arm"]
            evaluated_arm = arm.evaluated_get(evaluated)
            center = arm.parent.evaluated_get(evaluated).matrix_world.translation
            radius = max((evaluated_arm.matrix_world@vertex.co-center).length for vertex in list(evaluated_arm.data.vertices)[:4])
            labels["max_arm_anchor_span_mm"] = max(labels["max_arm_anchor_span_mm"],round(1000*radius,3))
            labels["frames"] += 1
    for label, result in receipts.items():
        if result["max_contact_gap_mm"] > 4 or result["max_arm_anchor_span_mm"] > 11:
            raise RuntimeError(f"Blade lost contact or arm lost its shaft: {label}: {result}")
    (directory/"wiper-contact.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipts),flush=True)
    if render:
        if model=="thar":
            proof(directory,(2.70,-2.30,2.12),(.46,-.03,1.50),"wiper-sweep",(clip,),16,55)
            if not extra_views:
                return
            proof(directory,(-.79,2.25,1.58),(-.10,.30,.91),"rear-seat-entry",
                  ("Left front door","Left co-driver tip and slide"),52,34)
            proof(directory,(-.67,.02,1.49),(.27,-.13,.98),"cockpit",(),1,20,True)
            proof(directory,(-.34,0,1.49),(-1.33,0,.99),"split-backrests",("Left rear seat fold",),45,18,True)
        else:
            proof(directory,(2.85,-2.40,1.92),(.75,-.03,1.34),"wiper-sweep",(clip,),16,52)
            proof(directory,(-.12,.03,1.21),(.62,0,.97),"analogue-dial",("Analog gauge full scale test",),22,28,True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    check(args[0],"--render" in args[1:],"--extra-views" in args[1:])

