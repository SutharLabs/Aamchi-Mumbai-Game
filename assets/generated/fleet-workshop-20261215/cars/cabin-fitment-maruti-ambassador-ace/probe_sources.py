"""Record materials and locate the visible WagonR door-trim discontinuity."""
import json
from pathlib import Path

import bpy
from mathutils import Vector

CARS=Path(__file__).resolve().parent.parent
SLUGS=("ertiga-tour-m","wagonr-taxi","hindustan-ambassador","tata-ace-gold")


def material_description(mat):
    if not mat.use_nodes:
        return None
    node=next((n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED"),None)
    if not node:
        return None
    return {s:{"value":round(pin.default_value,3) if s!="Base Color" else [round(v,3) for v in pin.default_value],
               "linked":pin.is_linked} for s in ("Base Color","Metallic","Roughness","Normal")
            if s!="Normal" for pin in [node.inputs.get(s)]}


def right_door_probe(previous):
    stamp=json.loads((previous/"camera-verification.json").read_text())
    origin=Vector(stamp["doorway_camera_m"])+Vector((-.10,-.15,.12))
    aim=Vector(stamp["aim_m"])+Vector((-.21,.036,.150))
    lens=bpy.data.cameras.new("Source inspection")
    lens.lens=26
    camera=bpy.data.objects.new("Source inspection",lens)
    bpy.context.scene.collection.objects.link(camera)
    camera.location=origin
    camera.rotation_euler=(aim-origin).to_track_quat("-Z","Y").to_euler()
    scene=bpy.context.scene
    scene.render.resolution_x=710
    scene.render.resolution_y=480
    scene.frame_set(44)
    bpy.context.view_layer.update()
    corners=lens.view_frame(scene=scene)
    lx,hx=min(v.x for v in corners),max(v.x for v in corners)
    lz,hz=min(v.y for v in corners),max(v.y for v in corners)
    g=bpy.context.evaluated_depsgraph_get()
    for py in (145,170,192,220,246,268,295,324,353,383):
        for px in (570,613,637,665,690,704):
            local=Vector((lx+(hx-lx)*px/709,hz-(hz-lz)*py/479,corners[0].z))
            ray=camera.matrix_world.to_3x3()@local
            found,point,_,i,obj,_=scene.ray_cast(g,origin,ray.normalized(),distance=2.0)
            if found:
                native=obj.matrix_world.inverted()@point
                print("TRIM",px,py,obj.name,tuple(round(v,4) for v in point),
                      tuple(round(v,4) for v in native),i,flush=True)


for slug in SLUGS:
    previous=(CARS/"pedals-ertiga-wagonr"/"reference-fitment" if slug in SLUGS[:2] else
              CARS/"pedals-ambassador-ace")/slug
    bpy.ops.wm.open_mainfile(filepath=str(previous/"Pedals.blend"),load_ui=False)
    print("MODEL",slug,flush=True)
    for mat in bpy.data.materials:
        if any(p in mat.name.lower() for p in ("carpet","polyprop","plast","finish","felt","rubber","steel","cabin","blinn","graphite")):
            print("MATERIAL",mat.name,json.dumps(material_description(mat)),flush=True)
    if slug=="wagonr-taxi":
        right_door_probe(previous)
