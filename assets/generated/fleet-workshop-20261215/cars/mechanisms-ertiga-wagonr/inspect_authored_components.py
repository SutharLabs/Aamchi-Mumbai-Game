from pathlib import Path
import json, math
import bpy
from mathutils import Vector

here=Path(__file__).resolve().parent

def meshes():
    bpy.context.view_layer.update()
    results=[]
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH":
            continue
        points=[obj.matrix_world @ Vector(v) for v in obj.bound_box]
        bounds=[[round(method(p[i] for p in points),4) for i in range(3)] for method in (min,max)]
        results.append({"name":obj.name,"bounds":bounds,
                        "parent":obj.parent.name if obj.parent else None,
                        "groups":[c.name for c in obj.users_collection]})
    return results

bpy.ops.wm.open_mainfile(filepath=str(here.parent/"ertiga-tour-m/original/ErtigaTourM.blend"),load_ui=False)
result={"ertiga":meshes()}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(here/"WagonR-named-inspection-copy.glb"))
result["wagonr"]=meshes()
(here/"authored-component-inventory.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
