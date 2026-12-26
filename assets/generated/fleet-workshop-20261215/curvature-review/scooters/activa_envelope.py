"""Use the separately named Honda parts to identify the length, width and height endpoints."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scooter_curves import HERE, WORKSHOP, FRAMES, keep_asset, pick_minmax, points, render, scene_for_review


def envelope(objects):
    lo,hi = pick_minmax(point for obj in objects for point in points(obj))
    return {"size_mm":[round((b-a)*1000,3) for a,b in zip(lo,hi)],"min_mm":[round(value*1000,3) for value in lo],
            "max_mm":[round(value*1000,3) for value in hi]}


def endpoints(objects):
    by_name = [(obj.name, envelope([obj])) for obj in objects]
    return {"frontmost": max(by_name,key=lambda record:record[1]["max_mm"][0]),
            "rearmost":min(by_name,key=lambda record:record[1]["min_mm"][0]),
            "leftmost":max(by_name,key=lambda record:record[1]["max_mm"][1]),
            "highest":max(by_name,key=lambda record:record[1]["max_mm"][2])}


if __name__ == "__main__":
    editable = WORKSHOP/"two-wheelers/mumbai-honda-activa-6g/original/MumbaiHondaActiva6G.blend"
    bpy.ops.wm.open_mainfile(filepath=str(editable))
    production = [obj for obj in bpy.context.scene.objects if obj.type=="MESH" and not obj.hide_render
                  and not obj.name.endswith("_Mesh") and obj.name != "Preview ground (excluded)"]
    if len(production) < 200:
        raise ValueError("Did not open the Honda Blender file with its named part assembly")
    source_no_mirrors = [obj for obj in production if not obj.name.startswith("Mirror |")]
    authored = {"source_parts_with_mirrors":envelope(production),"source_parts_without_mirrors":envelope(source_no_mirrors),
                "without_mirrors_extent_parts":endpoints(source_no_mirrors)}
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"activa/Scooter.blend"))
    model = [obj for obj in bpy.context.scene.objects if keep_asset(obj) and obj.type=="MESH"]
    steering = bpy.data.objects["Steer_Mesh"]
    # The source mirror stalks connect at |y| = 0.163, above the control housing.
    # Above that height and away from the center are the mirrors, verified in named source parts.
    comparable = pick_minmax(point for obj in model for point in points(obj)
                             if obj != steering or not (abs(point.y) > .157 and point.z > 1.062))
    lo,hi = comparable
    authored["revised_without_external_mirror_mesh_clipped_to_source_mount"] = {"size_mm":[round((b-a)*1000,3) for a,b in zip(lo,hi)],
                 "min_mm":[round(value*1000,3) for value in lo],"max_mm":[round(value*1000,3) for value in hi]}
    authored["revised_mirrored_extents"] = endpoints(model)
    folder=HERE/"activa/08-measured-endpoints"
    folder.mkdir(exist_ok=True)
    (folder/"endpoints.json").write_text(json.dumps(authored,indent=2)+"\n")
    print(json.dumps(authored,indent=2))
    scene = scene_for_review()
    render(scene,folder,"side",*FRAMES["side"])
    render(scene,folder,"rear",*FRAMES["rear"])
