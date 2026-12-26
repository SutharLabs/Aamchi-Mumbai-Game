"""Locate original moving panels before rebuilding the factory mechanisms."""
import bpy
import json
from pathlib import Path
from collections import defaultdict

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/"curvature-review"
MODELS={
 "thar":BASE/"thar-nano/15-thar-controls/Vehicle.blend",
 "nano":BASE/"thar-nano/12-nano-envelope/Vehicle.blend",
}

def islands(ob):
    coords=[ob.matrix_world@v.co for v in ob.data.vertices]
    by_pos={}
    root=list(range(len(coords)))
    def find(x):
        while x!=root[x]:
            root[x]=root[root[x]]
            x=root[x]
        return x
    def union(x,y):
        root[find(x)]=find(y)
    for i,p in enumerate(coords):
        q=tuple(round(v,5) for v in p)
        if q in by_pos:
            union(i,by_pos[q])
        else:
            by_pos[q]=i
    for e in ob.data.edges:
        union(*e.vertices)
    groups=defaultdict(list)
    for i,x in enumerate(ob.data.polygons):
        groups[find(x.vertices[0])].append(i)
    results=[]
    for faces in groups.values():
        vertices={i for f in faces for i in ob.data.polygons[f].vertices}
        points=[coords[i] for i in vertices]
        bounds=[[round(fn(v[j] for v in points),4) for j in range(3)] for fn in (min,max)]
        results.append({"faces":len(faces),"first":faces[0],"bounds":bounds})
    return sorted(results,key=lambda a:a["faces"],reverse=True)

for name,file in MODELS.items():
    bpy.ops.wm.open_mainfile(filepath=str(file))
    records={}
    for obj in bpy.context.scene.objects:
        if obj.type=="MESH" and obj.name.startswith("Body section"):
            records[obj.name]=islands(obj)
    (HERE/(name+"-islands.json")).write_text(json.dumps(records,indent=2))
