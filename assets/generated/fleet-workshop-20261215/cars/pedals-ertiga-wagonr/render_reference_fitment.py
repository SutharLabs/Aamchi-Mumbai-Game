"""Review through the open driver's door of the complete vehicle."""
from pathlib import Path
import argparse
import itertools
import json
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build_reference_fitment import FITMENT, MODELS, PEAK, ROOT
import car_workshop


def sample_targets(slug):
    poses=json.loads((ROOT/slug/"fitment-receipt.json").read_text())["poses"]["1"]
    return {name:Vector(state["pad_m"]) for name,state in poses.items()}


def hit(scene, depsgraph, origin, endpoint):
    span=endpoint-origin
    ok,point,_,_,obj,_=scene.ray_cast(depsgraph,origin,span.normalized(),distance=span.length+.025)
    return obj.name if ok else ""


def hold_doors_open(scene):
    scene.frame_set(44)
    for door in scene.objects:
        if door.type!="EMPTY" or not door.name.startswith("Door"):
            continue
        angle=door.rotation_quaternion.copy()
        door.animation_data_clear()
        door.rotation_quaternion=angle
    scene.frame_set(1)
    bpy.context.view_layer.update()


def camera_search(scene, slug, targets, near=False):
    ertiga=slug=="ertiga-tour-m"
    base=Vector((.313,-1.11,.824)) if ertiga else Vector((.280,-1.04,.983))
    ground=FITMENT[slug]["floor"]
    ext_lateral=-.795 if ertiga else -.727
    g=bpy.context.evaluated_depsgraph_get()
    rest=bpy.data.objects["Driver | tapered left footrest cap"].location
    eyes=[Vector(p) for p in itertools.product((-.25,-.13,-.03,.07,.17,.27,.37,.47,.57),
                    (ext_lateral+.067,ext_lateral+.025,ext_lateral-.015,ext_lateral-.06,
                     ext_lateral-.105,ext_lateral-.17,ext_lateral-.26,ext_lateral-.39,ext_lateral-.49),
                    tuple(ground+s for s in (.23,.31,.37,.43,.49,.54,.60,.65,.71)))]
    if near:
        base=Vector((.320,-.665,.880)) if ertiga else Vector((.237,-.57,.77))
        eyes=[Vector(p) for p in itertools.product((.07,.14,.22,.31,.38,.46,.54),
                  (-.48,-.53,-.58,-.63,-.68,-.73,-.78,-.83,-.88,-.94),
                  tuple(ground+s for s in (.17,.23,.30,.37,.43,.49,.55,.61,.66)))]
    hinges={n:Vector(row[1]) for n,row in zip(PEAK,FITMENT[slug]["controls"])}
    rows=[]
    for eye in eyes:
        seen={name:hit(scene,g,eye,target) for name,target in targets.items()}
        surface=sum(hit(scene,g,eye,target+Vector((0,dy,dz))).startswith(name+" |")
                    for name,target in targets.items() for dy,dz in ((-.013,-.012),(.013,.012),(-.013,.012),(.013,-.012)))
        pivot_hits={name:hit(scene,g,eye,place) for name,place in hinges.items()}
        visibility=sum(part.startswith(name+" |") for name,part in seen.items())
        shielded=sum(not (part.startswith(name+" |") or "spring winding" in part) for name,part in pivot_hits.items())
        rest_seen=hit(scene,g,eye,rest).startswith("Driver |")
        score=visibility*100+surface*2.5+shielded*6+3*rest_seen-(base-eye).length*(48 if near else 25)
        rows.append((score,eye,seen,pivot_hits))
    _,eye,hits,pivots=max(rows,key=lambda row:row[0])
    print(f"REVIEW {slug} eye {tuple(eye)} pad rays {hits} pivot rays {pivots}",flush=True)
    return eye,hits,pivots


def studio(scene, slug, camera_pos, target, mode):
    floor=FITMENT[slug]["floor"]
    camera, group=car_workshop.studio(scene,Vector((-1.49,-.82,.0)),Vector((1.45,.82,1.68)))
    camera.location=camera_pos
    camera.data.lens=34 if mode=="footwell" else 28
    camera.data.clip_start=.027
    car_workshop.aim(camera,target)
    for name, where, energy, size in (
        ("Open doorway softbox",(camera_pos.x-.06,camera_pos.y-.25,floor+.73),16,.46),
        ("Driver footwell bounce",(.490,-.590,floor+.32),5.4,.23),
        ("Carpet grazing light",(.500,-.650,floor+.17),1.30,.17),
    ):
        lamp=bpy.data.lights.new(name,"AREA")
        lamp.color=(.98,.96,.91) if name=="Open doorway softbox" else (.86,.93,1)
        lamp.energy,lamp.size=energy,size
        light=bpy.data.objects.new(name,lamp)
        group.objects.link(light)
        light.location=where
        car_workshop.aim(light,target)
    scene.cycles.samples=5
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    scene.render.resolution_x,scene.render.resolution_y=(710,480)
    return camera


def render(scene, folder, output):
    scene.render.filepath=str(folder/(output+".png"))
    bpy.ops.render.render(write_still=True)


def run(slug, quick=False):
    folder=ROOT/slug
    source=folder/"Pedals.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene=bpy.context.scene
    hold_doors_open(scene)
    targets=sample_targets(slug)
    doorway,_,_=camera_search(scene,slug,targets)
    eye,hits,pivots=camera_search(scene,slug,targets,near=True)
    center=sum(targets.values(),Vector())/3
    aim=center+Vector((-.014,.012,.039))
    camera=studio(scene,slug,eye,aim,"footwell")
    if quick:
        scene.cycles.samples=4
        scene.render.resolution_percentage=65
    render(scene,folder,"01-doorway-rest")
    if quick:
        return
    for index,name in enumerate(PEAK,start=2):
        scene.frame_set(PEAK[name])
        render(scene,folder,f"0{index}-{name.lower()}-pressed")
    scene.frame_set(1)
    camera.location=doorway+Vector((-.10,-.15,.12))
    camera.data.lens=26
    car_workshop.aim(camera, aim+Vector((-.21,.036,.150)))
    render(scene,folder,"05-doorway-context")
    (folder/"camera-verification.json").write_text(json.dumps({
        "driver_door_frame":44, "footwell_camera_m":list(eye), "doorway_camera_m":list(doorway), "aim_m":list(aim),
        "first_object_on_line_to_pad":hits, "first_object_on_line_to_pivot":pivots,
        "all_scene_parts_retained":True,
    },indent=2)+"\n")
    previous=HERE/slug/"Pedals.blend"
    bpy.ops.wm.open_mainfile(filepath=str(previous),load_ui=False)
    scene=bpy.context.scene
    hold_doors_open(scene)
    studio(scene,slug,eye,aim,"footwell")
    render(scene,folder,"00-previous-doorway")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    parser.add_argument("--quick",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if args.model in (None,model):
            run(model,args.quick)
