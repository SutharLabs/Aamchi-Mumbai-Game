"""Export each moving assembly at its local hinge, hub or control pivot."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

ROOT=Path(__file__).resolve().parent


def checksum(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()


def export(path, objects):
    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),use_selection=True,export_format="GLB",
        export_apply=True,export_animations=False)
    return {"file":path.name,"sha256":checksum(path),"mesh_sections":len(objects)}


def run(slug):
    folder=ROOT/slug
    receipt=json.loads((folder/"mechanisms.json").read_text())
    target=folder/"parts"
    target.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Mechanisms.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    part_report={}
    originals=[ob for ob in scene.objects if ob.type=="MESH" and ob.parent is None]
    part_report["FixedBody"]=export(target/"FixedBody.glb",originals)
    for name,record in receipt["mechanical_parts"].items():
        joint=scene.objects[name]
        local=joint.matrix_world.inverted_safe()
        clones=[]
        for obj in joint.children:
            if obj.type!="MESH":
                continue
            clone=bpy.data.objects.new(obj.name+" local",obj.data)
            scene.collection.objects.link(clone)
            clone.matrix_world=local @ obj.matrix_world
            clones.append(clone)
        part_report[name]={
            **export(target/(name+".glb"),clones),
            "pivot_blender_m":record.get("pivot_blender_m",list(joint.matrix_world.translation)),
        }
        if name.startswith("Wheel"):
            tyre=[]
            hardware=[]
            for obj in clones:
                material=obj.data.materials[0].name if obj.data.materials else ""
                if ("Tyre" in material or "Tread" in material or
                    (slug=="wagonr-taxi" and material.endswith("_39"))):
                    tyre.append(obj)
                else:
                    hardware.append(obj)
            # Only the unambiguous Ertiga tyre materials support a clean direct split.
            if slug=="ertiga-tour-m" and tyre and hardware:
                part_report[name]["stock_tyre"]=export(target/(name+"Tyre.glb"),tyre)
                part_report[name]["stock_hardware"]=export(target/(name+"Hardware.glb"),hardware)
        for clone in clones:
            bpy.data.objects.remove(clone,do_unlink=True)
    (target/"parts.json").write_text(json.dumps(part_report,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    for slug in ("ertiga-tour-m","wagonr-taxi"):
        run(slug)
