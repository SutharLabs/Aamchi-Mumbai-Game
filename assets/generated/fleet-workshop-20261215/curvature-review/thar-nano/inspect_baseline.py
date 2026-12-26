import sys,json
from collections import defaultdict
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

workshop=Path(__file__).resolve().parents[2]
for model in ("mahindra-thar","tata-nano"):
    depot=workshop/"cars"/model
    bpy.ops.wm.open_mainfile(filepath=str(depot/"Workshop.blend"))
    data={}
    for o in bpy.context.scene.objects:
        if o.type!="MESH" or "Studio" in o.name:continue
        if o.name.startswith(("Body","Front","Rear")):
            coords=defaultdict(list)
            pts=[o.matrix_world@v.co for v in o.data.vertices]
            for f in o.data.polygons:
                m=o.material_slots[f.material_index].material
                coords[m.name if m else "?"].extend(pts[i] for i in f.vertices)
            data[o.name]={"origin":list(o.matrix_world.translation),"materials":{}}
            for m, values in coords.items():
                bounds=[[round(fn(v[i] for v in values),3) for i in range(3)] for fn in (min,max)]
                data[o.name]["materials"][m]=[len(values),bounds]
    if model=="mahindra-thar":
        objs=[o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith(("Body","Thar seat","Thar contoured","Thar adjustable"))]
        deps=bpy.context.evaluated_depsgraph_get()
        tree=[(o,BVHTree.FromObject(o,deps),o.matrix_world.inverted()) for o in objs]
        samples=[]
        for x in [-1.54,-1.39,-1.25,-1.1,-.95,-.79,-.65,-.52,-.36,-.2,0,.17,.38]:
            for y in [-.63,-.4,0,.4,.63]:
                hits=[]
                for o,bv,inv in tree:
                    pos,_,index,_=bv.ray_cast(inv@Vector((x,y,1.62)),inv.to_3x3()@Vector((0,0,-1)),1.5)
                    if pos is not None:
                        z=(o.matrix_world@pos).z
                        mat=o.material_slots[o.data.polygons[index].material_index].material.name if index<len(o.data.polygons) else ""
                        hits.append((round(z,3),o.name,mat))
                samples.append({"x":x,"y":y,"surfaces":sorted(hits,reverse=True)})
        data["cabin_rays"]=samples
    (Path(__file__).parent/(model+"-baseline.json")).write_text(json.dumps(data,indent=2))
