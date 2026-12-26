"""Measure the rim receiver surface directly for the two valve mounts."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_fleet import ACTIVA, IDS, assemble
from inspect_iterations import AXLES

for model in (ACTIVA,*IDS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assemble(model)
    bpy.context.view_layer.update()
    fx, rx, fz, rz = AXLES[model]
    for name, center, angle in (("FrontWheel", (fx,0,fz), 38), ("RearWheel", (rx,0,rz), 142)):
        mesh = next(obj for obj in bpy.context.scene.objects if obj.name.startswith(name+"_Mesh"))
        inverse = mesh.matrix_world.inverted()
        toe = math.radians(angle)
        radial = Vector((math.cos(toe),0,math.sin(toe)))
        print("VALVE",model,name)
        for fraction in (.55,.575,.60,.625,.65,.675,.70,.72,.75,.775,.80,.825,.85,.875,.90,.925,.95):
            world = Vector(center) + radial*center[2]*fraction + Vector((0,-.3,0))
            hit, loc, normal, index = mesh.ray_cast(inverse@world, inverse.to_3x3()@Vector((0,1,0)))
            if hit:
                slot = mesh.data.materials[mesh.data.polygons[index].material_index]
                print("VALVE",fraction, round((mesh.matrix_world@loc).y,4),slot.name)
            else:
                print("VALVE",fraction,"open")
