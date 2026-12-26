"""Render a matched cabin cutaway to show where the seat brackets meet the floor."""
from pathlib import Path
import sys
from mathutils import Vector
import bpy
import bmesh

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import car_workshop

SUPPORTS="Seat rails and floor attachments"


def include(obj,slug):
    if obj.type!="MESH" or obj.parent is not None:
        return False
    if any(collection.name==SUPPORTS for collection in obj.users_collection):
        return True
    if not len(obj.data.materials):
        return False
    name=obj.data.materials[0].name
    if slug=="ertiga-tour-m":
        return any(x in name for x in ("InteriorRubberAndCarpet","DarkGreySeatFabric","SeatInserts",
                "BrushedAndStampedSteel","WarmBeigeLowerDashAndDoorTrim"))
    return name.startswith("Hatchback_Finish_") and name.rsplit("_",1)[-1] in {"05","06","07","09","10","11","12","13"}


def render(slug, files, detail=False):
    for stage,source in files.items():
        bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
        scene=bpy.context.scene
        scene.frame_set(1)
        for obj in scene.objects:
            if obj.type!="MESH":
                continue
            obj.hide_render=not include(obj,slug)
            if obj.hide_render or any(c.name==SUPPORTS for c in obj.users_collection):
                continue
            # This renderer only keeps the interior lateral strip. The source vehicle
            # and exported rig retain their full body, wheels and exterior hardware.
            mesh=bmesh.new()
            mesh.from_mesh(obj.data)
            lateral=.67 if slug=="ertiga-tour-m" else .583 if detail else .70
            crop=[f for f in mesh.faces if abs((obj.matrix_world @ f.calc_center_median()).y)>lateral]
            if crop:
                bmesh.ops.delete(mesh,geom=crop,context="FACES")
                mesh.to_mesh(obj.data)
            mesh.free()
        length=2.48 if slug=="ertiga-tour-m" else 2.15
        center=-.67 if slug=="ertiga-tour-m" else -.52
        stance=Vector((center,0,.74 if slug=="ertiga-tour-m" else .94))
        low,high=Vector((-1.85,-.72,.270)),Vector((1.05,.72,1.45))
        camera,_=car_workshop.studio(scene,low,high)
        camera.data.type="ORTHO"
        camera.data.ortho_scale=length
        camera.location=(center+.29,-2.75,stance.z+.28)
        car_workshop.aim(camera,stance)
        lamp_data=bpy.data.lights.new("Cabin lower fill","AREA")
        lamp_data.energy=88
        lamp_data.shape="RECTANGLE"
        lamp_data.size=2.4
        lamp_data.size_y=.55
        lamp=bpy.data.objects.new("Cabin lower fill",lamp_data)
        scene.collection.objects.link(lamp)
        lamp.location=(center+.07,-1.28,.69)
        car_workshop.aim(lamp,(center,0,.45))
        scene.cycles.samples=8
        scene.render.threads_mode="FIXED"
        scene.render.threads=2
        scene.render.resolution_x=900
        scene.render.resolution_y=500
        suffix="mount-detail" if detail else "cabin-cutaway"
        path=HERE/slug/f"{stage}-{suffix}.png"
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)

import argparse
parser=argparse.ArgumentParser()
parser.add_argument("--model",choices=("ertiga-tour-m","wagonr-taxi"))
parser.add_argument("--detail",action="store_true")
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
for name in ("ertiga-tour-m","wagonr-taxi"):
    if args.model not in (None,name):
        continue
    render(name,{"before":HERE.parent/"mechanisms-ertiga-wagonr"/name/"Mechanisms.blend",
                 "after":HERE/name/"SeatMounts.blend"},args.detail)
