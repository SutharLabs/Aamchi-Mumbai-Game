"""Audit every triangle and check exported animation and rig structure."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from scooter_curves import HERE, VARIANTS, WORKSHOP, keep_asset
from verify_fleet import clip_channels, contents, read_glb


def capture(file):
    bpy.ops.wm.open_mainfile(filepath=str(file))
    result = {}
    for mesh in (obj for obj in bpy.context.scene.objects if keep_asset(obj) and obj.type == "MESH"):
        mesh.data.calc_loop_triangles()
        records = []
        for triangle in mesh.data.loop_triangles:
            a,b,c = [mesh.data.vertices[index].co for index in triangle.vertices]
            cross = (b-a).cross(c-a)
            records.append((tuple(triangle.vertices), cross))
        result[mesh.name] = records
    return result


def check(tag):
    original, animated = VARIANTS[tag]
    folder = HERE/tag
    before = capture(original)
    after = capture(folder/"Scooter.blend")
    if before.keys() != after.keys():
        raise ValueError(f"{tag}: recognizable objects differ")
    examined = misses = 0
    ratios = []
    for key in before:
        if len(before[key]) != len(after[key]):
            raise ValueError(f"{tag} changed triangle count for {key}")
        for (old_ids,old),(new_ids,new) in zip(before[key], after[key]):
            examined += 1
            if old_ids != new_ids:
                raise ValueError(f"{tag} changed indices for {key}")
            if old.length < 1e-9:
                continue
            if new.length < 1e-9 or new.dot(old) <= 0:
                misses += 1
            ratio = new.length/old.length
            if abs(ratio-1) > 0.00005:
                ratios.append(ratio)
    if misses:
        raise ValueError(f"{tag} produced {misses} degenerate or flipped source triangles")
    source = (WORKSHOP/"two-wheelers/mumbai-honda-activa-6g/revised/Vehicle.glb" if animated
              else WORKSHOP/"other-two-wheelers/vinish-scooter/Workshop.glb")
    glb = folder/"Scooter.glb"
    first, last = read_glb(source), read_glb(glb)
    initial_clips, final_clips = clip_channels(first), clip_channels(last)
    if initial_clips != final_clips:
        raise ValueError(f"{tag} exported different animation channels")
    motions = ["Steer", "FrontWheel", "RearWheel", "Seat"] if animated else ["Fork", "Wheel_Front", "Wheel_Rear", "Side_Stand", "Swingarm"]
    for name in motions:
        take = lambda model: next(node for node in model["nodes"] if node.get("name") == name)
        for property in ("translation", "rotation", "scale"):
            if take(first).get(property) != take(last).get(property):
                raise ValueError(f"{tag} changed the {property} of its {name} mount")
    data = {"triangle_indices_compared":examined, "changed_triangle_surface_areas":len(ratios),
            "area_ratio_min_max":[round(min(ratios),5),round(max(ratios),5)] if ratios else None,
            "new_flipped_or_degenerate_triangles":misses, "verified_unchanged_nodes":motions,
            "animation_channels":{k:len(v) for k,v in final_clips.items()}, "exported_glb":contents(glb,last)}
    (folder/"triangle-and-rig-check.json").write_text(json.dumps(data,indent=2)+"\n")
    print(tag, data)


if __name__ == "__main__":
    for variant in VARIANTS:
        check(variant)
