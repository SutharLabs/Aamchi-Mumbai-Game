"""Check the refitted assemblies at their actual GLB rest locations in Blender."""
import json
from pathlib import Path

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent

placements={"FuelLid":(-.763,0,.744), "FuelCap":(-.833,0,.702), "CentreStand":(-.297,0,.249),
            "FuelSeatRocker":(.1828,-.037,.793),"HeadlampRocker":(.259,.196,1.046)}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(HERE/"activa/Scooter.glb"))
objects=bpy.context.scene.objects
for item in objects:
    if item.animation_data:
        for track in item.animation_data.nla_tracks:
            track.mute=True
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
result={}
for name,expected in placements.items():
    current=objects[name].matrix_world.translation
    difference=(current-Vector(expected)).length*1000
    if difference>.4:
        raise RuntimeError(f"{name} moved off its fitting point by {difference:.3f} mm")
    result[name]={"location_m":[round(value,6) for value in current],"anchor_error_mm":round(difference,6)}
(HERE/"activa/reimport-rest-verification.json").write_text(json.dumps(result,indent=2)+"\n")
print("ACTIVA-REST",result)
