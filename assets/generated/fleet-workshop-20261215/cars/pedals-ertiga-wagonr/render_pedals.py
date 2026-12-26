"""Render cutaway proof of both installed pedals and independent demonstrations."""
from pathlib import Path
import argparse
import sys

import bpy
from mathutils import Vector
import bmesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import car_workshop


def trim_for_proof(slug, scene):
    ertiga = slug == "ertiga-tour-m"
    x0, x1, y0, y1, z0, z1 = ((.425,1.13,-.603,-.107,.319,.931) if ertiga
                               else (.337,.985,-.603,-.097,.520,1.001))
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        if any(c.name=="Driver pedals and carriers" for c in obj.users_collection):
            continue
        if obj.parent or not obj.name.startswith("Body section - "):
            obj.hide_render = True
            continue
        if not ertiga and not obj.name.endswith(("_05","_09","_10","_11")):
            obj.hide_render = True
            continue
        mesh = bmesh.new()
        mesh.from_mesh(obj.data)
        mask = []
        for face in mesh.faces:
            points = [obj.matrix_world @ vertex.co for vertex in face.verts]
            at = obj.matrix_world @ face.calc_center_median()
            outside = not (x0 <= at.x <= x1 and y0 <= at.y <= y1 and z0 <= at.z <= z1)
            if not ertiga:
                footer = all(p.z < .603 for p in points)
                previous_pedals = any(all(.657<=p.x<=.814 and .609<=p.z<=.809 and
                                          abs(p.y-y)<=.038 for p in points)
                                      for y in (-.230,-.360,-.470))
                outside = outside or not (footer or previous_pedals)
            if outside:
                mask.append(face)
        if len(mask) == len(mesh.faces):
            obj.hide_render = True
        else:
            bmesh.ops.delete(mesh, geom=mask, context="FACES")
            mesh.to_mesh(obj.data)
        mesh.free()


def review(source, slug, stages):
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene = bpy.context.scene
    scene.frame_set(1)
    trim_for_proof(slug, scene)
    ertiga=slug == "ertiga-tour-m"
    floor = .355 if ertiga else .550
    camera, studio = car_workshop.studio(scene,Vector((.33,-.64,floor-.046)),Vector((1.05,-.08,floor+.68)))
    for obj in studio.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .21
    target = (.884,-.365,.554) if ertiga else (.782,-.346,.749)
    camera.location = (.225,-.613,.575) if ertiga else (.167,-.638,.784)
    camera.data.lens = 36
    camera.data.clip_start = .033
    car_workshop.aim(camera, target)
    for name, where, color, energy, size in (
        ("Footwell key", (.48,-.54,floor+.37), (.90,.95,1.0), 4.0, .26),
        ("Footwell fill", (.56,-.13,floor+.43), (1.0,.87,.70), 2.0, .28),
        ("Pad grazing light", (.48,-.37,floor+.16), (.90,.96,1.0), 1.15, .13),
    ):
        lamp = bpy.data.lights.new(name,"AREA")
        lamp.color, lamp.energy, lamp.size = color, energy, size
        light = bpy.data.objects.new(name,lamp)
        studio.objects.link(light)
        light.location = where
        car_workshop.aim(light,target)
    scene.cycles.samples = 7
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.resolution_x,scene.render.resolution_y = 730,490
    for name, frame in stages:
        scene.frame_set(frame)
        scene.render.filepath = str(HERE/slug/(name+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=("ertiga-tour-m","wagonr-taxi"),required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    revised = HERE/args.model/"Pedals.blend"
    source = HERE.parent/"seat-mounts-ertiga-wagonr"/args.model/"SeatMounts.blend"
    review(source,args.model,(("01-baseline",1),))
    review(revised,args.model,(("02-revised-rest",1),("03-clutch-pressed",26),("04-brake-pressed",60)))
