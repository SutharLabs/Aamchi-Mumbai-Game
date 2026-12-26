"""Probe installed floor, bulkhead, dashboard, and legacy pedals in each source cabin."""
from pathlib import Path

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
MODELS=("hindustan-ambassador","tata-ace-gold")

for name in MODELS:
    path=HERE.parent/name/"Workshop.blend"
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    scene=bpy.context.scene
    floor=.20 if name==MODELS[0] else .465
    base=.60 if name==MODELS[0] else 1.60
    scene.frame_set(1)
    depsgraph=bpy.context.evaluated_depsgraph_get()
    print("MODEL",name,flush=True)
    for axis,offsets in (("floor",(-.20,-.10,0,.08,.16)),("dash",(-.20,-.10,0,.08,.16)),("toe",(0,.08,.16,.25,.32))):
        for offset in offsets:
            for y in (-.25,-.38,-.50):
                if axis=="dash":
                    origin=(base+offset,y,floor+.30)
                    direction=(0,0,1)
                elif axis=="floor":
                    origin=(base+offset,y,floor+.13)
                    direction=(0,0,-1)
                else:
                    origin=(base-.20,y,floor+.03+offset)
                    direction=(1,0,0)
                ok,point,_,_,obj,_=scene.ray_cast(depsgraph,origin,direction,distance=.72)
                if ok:
                    print(axis,origin,tuple(round(a,3) for a in point),obj.name,flush=True)
    if name==MODELS[1]:
        for obj in scene.objects:
            if obj.type!="MESH" or not obj.name.lower().startswith("tataacegold"):
                continue
            tally={}
            for face in obj.data.polygons:
                points=[obj.matrix_world @ obj.data.vertices[i].co for i in face.vertices]
                for y in (-.266,-.362,-.443):
                    if all(1.60<=v.x<=1.739 and .533<=v.z<=.719 and abs(v.y-y)<=.037 for v in points):
                        key=(obj.material_slots[face.material_index].material.name,y)
                        tally[key]=tally.get(key,0)+1
                        break
            if tally:
                print("MASK",obj.name,tally,flush=True)
