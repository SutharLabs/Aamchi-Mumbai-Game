"""Measure the small liner and mounting seams against the surrounding vehicle meshes."""
from pathlib import Path
import sys
import json

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from fit_cabin_surfaces import MODELS,stock_tree


def gap(a,b):
    return round((a-b)*1000,2) if a is not None and b is not None else None


for slug in MODELS:
    folder=ROOT/slug
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Pedals.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    samples={}
    if slug=="ertiga-tour-m":
        stock=stock_tree(scene,("CabinCharcoalPoly","InteriorRubberAndCarpet","WarmBeigeLower"))
        for name in ("Clutch","Brake","Accelerator"):
            part=scene.objects.get(name+" | body attachment flange") if name!="Accelerator" else scene.objects.get(
                "Ertiga | accelerator position sensor housing")
            center=part.matrix_world.translation
            hit,_,_,_=stock.ray_cast(center-Vector((.020,0,0)),Vector((1,0,0)),.11)
            bridge=scene.objects.get(name+" | rear bulkhead mounting bridge")
            targets=(part,bridge) if bridge else (part,)
            edge=max((obj.matrix_world @ v.co).x for obj in targets for v in obj.data.vertices)
            samples[name]={"hardware_front_m":edge,"body_mount_m":hit.x if hit is not None else None,
                           "seating_overlap_mm":gap(edge,hit.x if hit is not None else None)}
    else:
        names={
            "wagonr-taxi":("Hatchback_Finish_05","WagonR | carpeted wheelhouse and bulkhead return"),
            "tata-ace-gold":("Gold_InteriorRubberAndCarpet","Ace Gold | fitted front cabin bulkhead and wheelhouse liner"),
            "hindustan-ambassador":("blinn1.004","Ambassador | close-fitting textured driver heel mat"),
        }
        finish, part=names[slug]
        stock=stock_tree(scene,(finish,))
        obj=scene.objects[part]
        vertices=[obj.matrix_world@v.co for v in obj.data.vertices]
        points=[p for p in vertices if p.z<min(q.z for q in vertices)+(.004 if slug!="wagonr-taxi" else .0001)]
        for idx,p in enumerate(points):
            hit,_,_,_=stock.ray_cast(p+Vector((0,0,.086)),Vector((0,0,-1)),.18)
            lower=p.z-.0027 if slug=="hindustan-ambassador" else p.z
            samples[idx]={"panel_edge_m":list(p),"stock_floor_m":hit.z if hit is not None else None,
                          "edge_above_stock_floor_mm":gap(lower,hit.z if hit is not None else None)}
    (folder/"contact-probes.json").write_text(json.dumps(samples,indent=2)+"\n")
    print("CONTACT",slug,samples,flush=True)
