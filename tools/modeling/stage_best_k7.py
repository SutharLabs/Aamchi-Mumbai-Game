"""Consolidate the approved K7 parts and stage them for the game importers."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import sys
import tempfile

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[2]
FLEET = ROOT / "assets/generated/licensed-ranwar-vehicles/best-electric-ac-bus"
WHEELS = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
DOORS = ("FrontDoorForwardLeaf", "FrontDoorRearLeaf", "CenterDoorForwardLeaf", "CenterDoorRearLeaf")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def scene_data(path):
    with path.open("rb") as stream:
        magic, version, total, length, kind = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, total, kind) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError(f"Invalid binary glTF: {path}")
        return json.loads(stream.read(length))


def bounds(objects):
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    return [value(point[i] for point in points) for value in (min, max) for i in range(3)]


def consolidate(name, source, target, source_hash, pivot):
    if digest(source) != source_hash:
        raise ValueError(f"Unverified source mesh: {source}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    original = bounds(objects)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    mesh = bpy.context.object
    world = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.matrix_world = world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.view_layer.update()
    if any(not math.isclose(a, b, abs_tol=1e-5) for a, b in zip(original, bounds([mesh]), strict=True)):
        raise ValueError(f"Consolidation changed the bounds of {name}")
    mesh.name = mesh.data.name = name
    bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", use_selection=True,
                              export_animations=False)
    data = scene_data(target)
    if len(data["meshes"]) != 1 or data.get("animations") or len(data["buffers"]) != 1:
        raise ValueError(f"Expected one static mesh and one embedded buffer: {name}")
    if any("uri" in item for kind in ("images", "buffers") for item in data.get(kind, ())):
        raise ValueError(f"External textures or geometry: {name}")
    primitives = data["meshes"][0]["primitives"]
    triangles = sum(data["accessors"][primitive["indices"]]["count"] // 3 for primitive in primitives)
    if not 1 <= len(primitives) <= 54 or not 1 <= triangles <= 240_000:
        raise ValueError(f"{name} exceeds the Unreal near-mesh budget")
    x, up, right = pivot
    return {"file": target.name, "sha256": digest(target), "bytes": target.stat().st_size,
            "triangles": triangles, "pivot_gltf_m": pivot,
            "pivot_unreal_cm": [round(axis * 100, 6) for axis in (x, right, up)],
            "parent": None if name == "Body" else "Body"}


def stage(factory, install):
    runtime = factory / "runtime"
    destination = factory / "engine-parts"
    destination.mkdir(exist_ok=True)
    geometry = json.loads((runtime / "geometry.json").read_text(encoding="utf-8"))
    if (geometry["axes_gltf"] != {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"}
            or set(geometry["wheels"]) != set(WHEELS)
            or set(geometry.get("doors", {})) != set(DOORS)
            or not math.isclose(geometry["wheelbase_m"], 4.4, abs_tol=.002)):
        raise ValueError("The reviewed K7 has unexpected axes, wheelbase or articulated parts.")
    parts = {}
    for name in ("Body", *WHEELS, *DOORS):
        filename = f"{name}.glb"
        wheel = geometry["wheels"].get(name)
        articulated = wheel or geometry["doors"].get(name)
        source_hash = articulated["sha256"] if articulated else geometry["body_sha256"]
        pivot = articulated["pivot_gltf_m"] if articulated else geometry["body_origin_gltf_m"]
        parts[name] = consolidate(name, runtime / filename, destination / filename, source_hash, pivot)
        if wheel:
            parts[name].update(radius_m=wheel["radius_m"], roll_axis_gltf=[0, 0, 1])
    body = scene_data(destination / "Body.glb")
    if (parts["Body"]["triangles"] != geometry["body_triangles"]
            or len(body["images"]) < 20
            or not any(material["name"] == "K7 / crimson-frp" and material.get("normalTexture")
                       and material["pbrMetallicRoughness"].get("baseColorTexture") for material in body["materials"])):
        raise ValueError("K7 consolidation lost body geometry, paint or baked surface maps.")
    record = json.loads((FLEET / "vehicle.json").read_text(encoding="utf-8"))
    length, height, width = [round(high - low, 6)
                             for low, high in zip(geometry["bounds_gltf_m"]["min"], geometry["bounds_gltf_m"]["max"])]
    record.update(source_sha256=digest(factory / "FactoryBus.glb"), parts=parts,
                  bus_doors=[{"part": name, "open_yaw_degrees": geometry["doors"][name]["open_yaw_unreal_deg"]}
                             for name in DOORS],
                  bounds_m=geometry["bounds_gltf_m"], wheelbase_m=geometry["wheelbase_m"],
                  dimensions_m={"length": length, "width": width, "height": height, "body_width": 2.465},
                  driver_hip_unreal_cm=geometry["driver_hip_unreal_cm"],
                  notes=["Original K7-influenced A-211 coach with a fitted windscreen, bonded rear lamps and a baked body finish.",
                         "Fixed workshop assemblies share the game body mesh. Front and center boarding doors retain four independent hinges.",
                         "Wipers are parked in the runtime.",
                         "Four independent wheel assemblies contain the modeled grooves, separate rims and twin rear tires."])
    receipt = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    (destination / "vehicle.json").write_text(receipt, encoding="utf-8")
    if install:
        backup = factory / "previous-installed-vehicle"
        if not backup.exists():
            shutil.copytree(FLEET, backup)
        # All binary parts are verified before replacing the active manifest.
        with tempfile.TemporaryDirectory(prefix="k7-install-", dir=FLEET.parent) as temporary:
            staged = Path(temporary)
            for entry in parts.values():
                binary = staged / entry["file"]
                shutil.copyfile(destination / binary.name, binary)
                if digest(binary) != entry["sha256"]:
                    raise ValueError(f"Copy failed verification: {binary.name}")
            (staged / "vehicle.json").write_text(receipt, encoding="utf-8")
            for filename in (*(entry["file"] for entry in parts.values()), "vehicle.json"):
                (staged / filename).replace(FLEET / filename)
    print(f"K7 validated with {parts['Body']['triangles']:,} body triangles and four independent wheels.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("factory", type=Path)
    parser.add_argument("--install", action="store_true")
    arguments = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    factory = arguments.factory.resolve(strict=True)
    if not factory.is_relative_to((ROOT / "builds/local").resolve()):
        raise ValueError("K7 workshop outputs must be under builds/local.")
    stage(factory, arguments.install)
