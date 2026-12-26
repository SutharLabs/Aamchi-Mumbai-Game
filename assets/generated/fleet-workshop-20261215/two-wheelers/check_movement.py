"""Reimport the published GLBs and exercise the independent movable assemblies."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from inspect_fleet import ACTIVA, IDS, imported


def center(obj):
    if callable(obj):
        return obj()
    return sum((obj.matrix_world @ Vector(corner) for corner in obj.bound_box), Vector())/8


def rim_marker(mount):
    mesh = next(obj for obj in mount.children_recursive if obj.type == "MESH")
    marker = max((vert.co.copy() for vert in mesh.data.vertices), key=lambda co: co.x)
    return lambda: mesh.matrix_world @ marker


def effect(part, relevant, static, turn):
    before, still = center(relevant), center(static)
    turn()
    bpy.context.view_layer.update()
    moved, static_shift = (center(relevant)-before).length, (center(static)-still).length
    if moved < .0006 or static_shift > .0001:
        raise RuntimeError(f"{part}: moving mesh shifted {moved:.5f}m and unrelated mesh shifted {static_shift:.5f}m")
    return {"operation":part, "part_displacement_m":round(moved,6), "static_displacement_m":round(static_shift,6)}


def object_rotation(obj, axis, delta):
    obj.rotation_mode = "XYZ"
    obj.rotation_euler[axis] += delta


def check(model):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = ROOT / model / "revised"
    objects = imported(folder / "Vehicle.glb")
    bpy.context.view_layer.update()
    if model == ACTIVA:
        armature = next(obj for obj in objects if obj.type == "ARMATURE")
        armature.animation_data_clear()
        steering = armature.pose.bones["Steer"]
        start = next(obj for obj in objects if obj.name.startswith("Right switch"))
        front = next(obj for obj in objects if obj.name.startswith("Front wheel valve | dust cap"))
        rear = next(obj for obj in objects if obj.name.startswith("Rear wheel valve | dust cap"))
        records = [effect("Bone: Steer", start, rear, lambda: object_rotation(steering, 2, .28)),
                   effect("Bone: FrontWheel", front, rear, lambda: object_rotation(armature.pose.bones["FrontWheel"], 0, .32)),
                   effect("Bone: RearWheel", rear, front, lambda: object_rotation(armature.pose.bones["RearWheel"], 0, .32))]
    else:
        front_mount, rear_mount = (bpy.data.objects[side+"Wheel mount"] for side in ("Front", "Rear"))
        if model == "indian-bicycle":
            front, rear = rim_marker(front_mount), rim_marker(rear_mount)
        else:
            front = next(obj for obj in objects if obj.name.startswith("Front wheel valve | dust cap"))
            rear = next(obj for obj in objects if obj.name.startswith("Rear wheel valve | dust cap"))
        records = []
        steer = bpy.data.objects.get("Fork mount")
        if steer:
            records.append(effect("Fork mount steering", front, rear, lambda: object_rotation(steer, 2, .28)))
        records.extend((effect("Front wheel roll", front, rear, lambda: object_rotation(front_mount,1,.32)),
                        effect("Rear wheel roll", rear, front, lambda: object_rotation(rear_mount,1,.32))))
    (folder / "movement-validation.json").write_text(json.dumps(records, indent=2)+"\n", encoding="utf-8")
    print("MOVEMENT",model, len(records), "checks passed")


if __name__ == "__main__":
    for key in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else (ACTIVA,*IDS)):
        check(key)
