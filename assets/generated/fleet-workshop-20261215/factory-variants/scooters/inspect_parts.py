"""Identify the close-fit connected parts exported inside a merged scooter mesh."""
import json
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def islands(mesh):
    parent=list(range(len(mesh.data.vertices)))
    def root(index):
        while parent[index] != index:
            parent[index]=parent[parent[index]]
            index=parent[index]
        return index
    for edge in mesh.data.edges:
        a,b=edge.vertices
        parent[root(a)]=root(b)
    parts={}
    for poly in mesh.data.polygons:
        parts.setdefault(root(poly.vertices[0]),[]).append(poly.index)
    return sorted(parts.values(),key=lambda part:part[0])


def assembly(obj):
    global_coords=[obj.matrix_world @ v.co for v in obj.data.vertices]
    records=[]
    for faces in islands(obj):
        indices={i for f in faces for i in obj.data.polygons[f].vertices}
        xyz=[global_coords[i] for i in indices]
        mins,maxes=[[round(fn(v[i] for v in xyz),6) for i in range(3)] for fn in (min,max)]
        mats=sorted({obj.material_slots[obj.data.polygons[i].material_index].material.name for i in faces})
        records.append({"id":faces[0],"faces":faces,"min":mins,"max":maxes,"materials":mats})
    return records


if __name__=="__main__":
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/"curvature-review/scooters/activa/Scooter.blend"))
    output={}
    for name in ["Body_Mesh","Steer_Mesh"]:
        output[name]=assembly(bpy.data.objects[name])
    (HERE/"activa-component-islands.json").write_text(json.dumps(output,separators=(",",":")))
    for name, records in output.items():
        def focus(p):
            if name=="Steer_Mesh":
                return .35<p["min"][0]<.49 and .94<p["min"][2]<1.06 and abs(p["max"][1])<.109 and len(p["faces"])>6
            x,y,z=p["min"]
            a,b,c=p["max"]
            return ((-.95<x<-.64 and .63<z<.74 and c<.782 and len(p["faces"])>10) or
                    (-.45<x<-.29 and -.14<y<.138 and .16<z<.24 and c<.272 and len(p["faces"])>10) or
                    (.01<x<.34 and .74<z<.85 and a<.34 and len(p["faces"])>10))
        for p in records:
            if focus(p):
                print("FEATURE",name,p["id"],len(p["faces"]),p["min"],p["max"],p["materials"])
