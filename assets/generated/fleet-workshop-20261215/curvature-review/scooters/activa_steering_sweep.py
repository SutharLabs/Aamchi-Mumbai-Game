"""Compare exterior panel contact pairs at 61 fixed ride-height steering positions."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from scooter_curves import HERE, VARIANTS

PIVOT=Vector((.2465038299560547,0,.875))
AXIS=Vector((-.4617486132350339,0,.8870108331782217))


def group(name, include):
    obj=bpy.data.objects[name]
    coords=[obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    faces=[]
    for face in obj.data.polygons:
        x,y,z=obj.matrix_world @ face.center
        material=obj.material_slots[face.material_index].material.name
        if include(x,y,z,material):
            faces.append(tuple(face.vertices))
    subset=sorted({vertex for face in faces for vertex in face})
    mapping={value:index for index,value in enumerate(subset)}
    return [coords[i] for i in subset], [tuple(mapping[index] for index in face) for face in faces]


def pose_check(file):
    bpy.ops.wm.open_mainfile(filepath=str(file))
    def anodized(name):
        return any(s in name for s in ("Grey", "Rubber trim", "Brightwork", "Clear molded lenses"))
    fixed=group("Body_Mesh",lambda x,y,z,mat: x>.30 and abs(y)<.22 and .285<z<.95 and anodized(mat))
    steer=group("Steer_Mesh",lambda x,y,z,mat: abs(y)<.22 and ((x>.33 and .30<z<.53) or (x>.20 and .957<z<1.16)) and anodized(mat))
    if not fixed[1] or not steer[1]:
        raise RuntimeError("No expected exterior panel faces to sweep")
    apron=BVHTree.FromPolygons(*fixed)
    checks=[]
    for angle in range(-30,31):
        rotation=Matrix.Rotation(math.radians(angle),3,AXIS)
        moved=[PIVOT+rotation@(point-PIVOT) for point in steer[0]]
        tree=BVHTree.FromPolygons(moved,steer[1])
        overlaps=apron.overlap(tree)
        nearest=min(apron.find_nearest(point)[3] for point in moved)
        checks.append({"degrees":angle,"overlap_pairs":len(overlaps),"nearest_vertex_to_apron_mm":round(nearest*1000,3)})
    return checks


if __name__ == "__main__":
    previous=pose_check(VARIANTS["activa"][0])
    revised=pose_check(HERE/"activa/Scooter.blend")
    worse=[b["degrees"] for a,b in zip(previous,revised) if a["overlap_pairs"]<b["overlap_pairs"]]
    result={"samples_per_model":len(revised),"angles_with_new_overlap_counts":worse,"previous":previous,"revised":revised,
            "measured_region":"Painted/trim outer apron versus front moving painted cowl and fender at fixed ride height"}
    (HERE/"activa/steering-sweep.json").write_text(json.dumps(result,indent=2)+"\n")
    print("Steering sweep angles with increased intersection counts:",worse)
    print("Final minimum sampled vertex clearance:",min(r["nearest_vertex_to_apron_mm"] for r in revised))
    if worse:
        raise RuntimeError(f"The revised scooter intersects newly at steering angles {worse}")
