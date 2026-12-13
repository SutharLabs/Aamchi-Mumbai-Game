"""Bake an approved rig's closed pose to the map's single static mesh contract."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bpy


def triangles(mesh):
    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


def select(scene, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def export(source, output, group, budget):
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    scene = bpy.context.scene
    scene.frame_set(1)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    geometry = []
    for original in bpy.data.collections[group].objects:
        if original.type != "MESH":
            continue
        evaluated = original.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
        mesh.transform(evaluated.matrix_world)
        geometry.append((original.name, mesh))
    if not geometry:
        raise ValueError(f"No meshes in {group}")
    counts = [triangles(mesh) for _, mesh in geometry]
    fixed = sum(count for count in counts if count <= 96)
    reducible = sum(count for count in counts if count > 96)
    ratio = min(1., .98 * (budget - fixed) / reducible) if reducible else 1.
    if ratio <= 0:
        raise ValueError(f"Budget {budget} is below the retained hardware count")
    objects = []
    for (name,mesh),count in zip(geometry,counts):
        obj = bpy.data.objects.new(f"Parked {name}", mesh)
        scene.collection.objects.link(obj)
        if count > 96 and ratio < 1.:
            select(scene,[obj])
            mod = obj.modifiers.new("Parked mesh budget", "DECIMATE")
            mod.ratio = ratio
            bpy.ops.object.modifier_apply(modifier=mod.name)
        objects.append(obj)
    select(scene,objects)
    bpy.ops.object.join()
    model = bpy.context.object
    model.name = output.stem
    model.data.name = output.stem
    count = triangles(model.data)
    if not 0 < count <= budget:
        raise ValueError(f"Parked mesh has {count} triangles and budget is {budget}")
    bounds = [[round(extreme(vert.co[axis] for vert in model.data.vertices),5)
               for axis in range(3)] for extreme in (min,max)]
    if abs(bounds[0][2]) > .012:
        raise ValueError(f"Parked wheels do not sit at ground-origin height {bounds[0][2]}")
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(output),export_format="GLB",use_selection=True,
                              export_animations=False,export_skins=False,export_yup=True)
    with output.open("rb") as stream:
        checksum = file_digest(stream,"sha256").hexdigest()
    receipt = {"asset":output.name,"source":source.name,"pose_frame":1,"triangles":count,
               "triangle_budget":budget,"materials":len(model.data.materials),
               "bounds_m_blender":bounds,"sha256":checksum}
    output.with_name(output.stem+".json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt),flush=True)


if __name__ == "__main__":
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("source",type=Path)
    command.add_argument("output",type=Path)
    command.add_argument("--collection",required=True)
    command.add_argument("--triangles",required=True,type=int)
    flags = command.parse_args(sys.argv[sys.argv.index("--")+1:])
    export(flags.source.resolve(strict=True),flags.output.resolve(),flags.collection,flags.triangles)
