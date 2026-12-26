"""Build reference-review copies of the Ranwar four-wheel vehicles in Blender."""

import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent
GENERATED = HERE.parents[1]
REFERENCES = {
    "premier-padmini": ("mumbai-premier-padmini-taxi", "MumbaiPremierPadminiTaxi", (-0.16, -0.34, 0.56)),
    "wagonr-taxi": ("wagonr-taxi-v001", "Hatchback", (0.02, -0.36, 0.65)),
    "ertiga-tour-m": ("ertiga-tour-m-v001", "ErtigaTourM", (0.10, -0.37, 0.72)),
    "tata-ace-gold": ("tata-ace-gold-v001", "TataAceGold", (0.92, -0.35, 0.80)),
    "hindustan-ambassador": ("licensed-ranwar-vehicles/hindustan-ambassador", None, (-0.10, -0.37, 0.68)),
    "mahindra-thar": ("licensed-ranwar-vehicles/mahindra-thar", None, (-0.12, -0.38, 0.82)),
    "tata-nano": ("licensed-ranwar-vehicles/tata-nano", None, (0.108849, -0.395967, 0.696464)),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot_sources(source, base, review):
    destination = review / "original"
    destination.mkdir(parents=True, exist_ok=True)
    if base:
        inputs = sorted(p for p in source.glob(base + "*") if p.suffix.lower() in (".glb", ".blend", ".fbx", ".json"))
    else:
        inputs = sorted([*source.glob("*.glb"), source / "vehicle.json"])
    for path in inputs:
        copy = destination / path.name
        source_hash = digest(path)
        if not copy.exists():
            shutil.copyfile(path, copy)
        if digest(copy) != source_hash:
            raise RuntimeError(f"Archived original {copy} differs from its input.")
    return destination


def gltf_xyz(values):
    return Vector((values[0], -values[2], values[1]))


def import_glb(path, collection, offset=None):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = set(bpy.data.objects) - old
    helpers = {bone.custom_shape for obj in imported if obj.type == "ARMATURE"
               for bone in obj.pose.bones if bone.custom_shape}
    objects = sorted(imported - helpers, key=lambda item: item.name)
    for obj in objects:
        for parent in tuple(obj.users_collection):
            parent.objects.unlink(obj)
        collection.objects.link(obj)
        if offset is not None and obj.parent not in objects:
            obj.location += offset
    return objects


def collection(scene, name):
    part = bpy.data.collections.new(name)
    scene.collection.children.link(part)
    return part


def load_model(model, review):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    relative_source, base, hip = REFERENCES[model]
    raw = snapshot_sources(GENERATED / relative_source, base, review)
    vehicle_parts = []
    if base:
        body = collection(scene, "01 Author's vehicle and moving parts")
        vehicle_parts.extend(import_glb(raw / f"{base}.glb", body))
    else:
        manifest = json.loads((raw / "vehicle.json").read_bytes())
        for index, (part, details) in enumerate(manifest["parts"].items(), 1):
            grouped = collection(scene, f"{index:02d} {part}")
            offset = gltf_xyz(details["pivot_gltf_m"]) if part != "Body" else None
            vehicle_parts.extend(import_glb(raw / details["file"], grouped, offset))
    bpy.context.view_layer.update()
    return scene, vehicle_parts, Vector(hip), raw


def measure(objects):
    corners = [obj.matrix_world @ Vector(corner) for obj in objects
               if obj.type == "MESH" for corner in obj.bound_box]
    if not corners:
        raise RuntimeError("Vehicle has no geometry.")
    return tuple(Vector(tuple(fn(p[i] for p in corners) for i in range(3))) for fn in (min, max))


def triangles(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    count = 0
    for obj in objects:
        if obj.type == "MESH":
            mesh = obj.evaluated_get(depsgraph).data
            mesh.calc_loop_triangles()
            count += len(mesh.loop_triangles)
    return count


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio(scene, low, high):
    center = (low + high) / 2
    length = high.x - low.x
    studio_parts = collection(scene, "Studio only")
    world = bpy.data.worlds.new("Neutral studio")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.21, 0.24, 0.28, 1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.45
    scene.world = world
    for name, coords, energy, size in (
        ("Softbox front", (length, -length, 4.5), 1250, 5.0),
        ("Softbox rear", (-length, length * 0.34, 3.1), 1150, 4.2),
        ("Softbox cabin", (-0.3, length * 0.9, 4.3), 700, 3.2),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size = energy, "DISK", size
        light = bpy.data.objects.new(name, data)
        studio_parts.objects.link(light)
        light.location = coords
        aim(light, center)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, low.z - 0.012))
    ground = bpy.context.object
    for parent in tuple(ground.users_collection):
        parent.objects.unlink(ground)
    studio_parts.objects.link(ground)
    ground.name = "Studio floor"
    finish = bpy.data.materials.new("Studio graphite")
    finish.diffuse_color = (0.065, 0.081, 0.105, 1)
    finish.use_nodes = True
    shader = finish.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = finish.diffuse_color
    shader.inputs["Roughness"].default_value = 0.48
    ground.data.materials.append(finish)
    data = bpy.data.cameras.new("Matched review camera")
    camera = bpy.data.objects.new("Matched review camera", data)
    studio_parts.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 760, 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    return camera, studio_parts


def render_review(scene, camera, low, high, hip, directory, shots):
    directory.mkdir(exist_ok=True, parents=True)
    length = high.x - low.x
    center = (low + high) / 2
    exterior_target = Vector((center.x, center.y, high.z * 0.48))
    views = {
        "front": (exterior_target + Vector((length * 1.09, -length * 1.26, length * 0.44)), exterior_target, 49),
        "rear": (exterior_target + Vector((-length * 1.09, length * 1.26, length * 0.44)), exterior_target, 49),
        "side": (exterior_target + Vector((0.0, -length * 2.08, length * 0.07)), exterior_target, 55),
        "cabin": (hip + Vector((-0.30, 0.41, 0.46)), hip + Vector((0.62, 0.08, 0.27)), 19),
    }
    studio_parts = bpy.data.collections["Studio only"]
    fill = bpy.data.objects.get("Portable cabin review light")
    if fill:
        fill.location = hip + Vector((-.435, .49, .61))
    else:
        data = bpy.data.lights.new("Portable cabin review light", "AREA")
        data.energy, data.shape, data.size = 18, "DISK", .31
        fill = bpy.data.objects.new("Portable cabin review light", data)
        studio_parts.objects.link(fill)
        fill.location = hip + Vector((-.435, .49, .61))
    aim(fill, views["cabin"][1])
    for name in shots:
        location, target, lens = views[name]
        camera.location = location
        camera.data.lens = lens
        camera.data.clip_start = 0.018
        aim(camera, target)
        fill.hide_render = name != "cabin"
        scene.render.filepath = str(directory / (name + ".png"))
        bpy.ops.render.render(write_still=True)


def render_metal(scene, camera, directory, pressing):
    directory.mkdir(exist_ok=True, parents=True)
    y = (pressing.minimum_side + .015) * (pressing.side or 1)
    focus = Vector((pressing.x, y, pressing.z))
    camera.location = focus + Vector((.81, .60, .21))
    camera.data.lens = 50 if pressing.length > .5 else 67
    camera.data.clip_start = .018
    aim(camera, focus)
    data = bpy.data.lights.new("Grazing strip light", "AREA")
    data.energy, data.shape, data.size, data.size_y = 84, "RECTANGLE", 1.15, .044
    light = bpy.data.objects.new("Grazing strip light", data)
    bpy.data.collections["Studio only"].objects.link(light)
    light.location = focus + Vector((-.75, .60, -.18))
    aim(light, focus)
    lights = [obj for obj in bpy.data.collections["Studio only"].objects
              if obj.type == "LIGHT" and obj != light]
    energies = {obj.name: obj.data.energy for obj in lights}
    previous_strength = scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .11
    for obj in lights:
        obj.data.energy *= .23
    scene.render.filepath = str(directory / "metal.png")
    bpy.ops.render.render(write_still=True)
    for obj in lights:
        obj.data.energy = energies[obj.name]
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = previous_strength
    bpy.data.objects.remove(light, do_unlink=True)


def separate_finishes(objects):
    for item in list(objects):
        if item.type != "MESH" or len(item.material_slots) < 2 or item.parent and item.parent.type == "ARMATURE":
            continue
        # Keep independent rig objects and wheels intact. The connected shell
        # imports can expose each material section as an editable component.
        if not item.name.startswith(("Body", "Hatchback", "ErtigaTourM", "TataAceGold")):
            continue
        bpy.ops.object.select_all(action="DESELECT")
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
        before = set(bpy.data.objects)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")
        separated = sorted(set(bpy.data.objects) - before, key=lambda obj: obj.name)
        for part in [item, *separated]:
            materials = {part.material_slots[p.material_index].material.name for p in part.data.polygons
                         if part.material_slots[p.material_index].material}
            if len(materials) == 1:
                part.name = "Body section - " + materials.pop()
        objects.extend(separated)


def axis_contract(model, original, review, objects):
    source_manifest = original / "vehicle.json"
    if not source_manifest.exists():
        return
    manifest = json.loads(source_manifest.read_bytes())
    poses = {}
    for name, record in manifest["parts"].items():
        if "Wheel" not in name:
            continue
        part = next((o for o in objects if o.name == name or o.name.startswith(name + "_")), None)
        position = part.matrix_world.translation if part else gltf_xyz(record["pivot_gltf_m"])
        poses[name] = {"blender_m": list(position), "unreal_cm": [100 * position.x, -100 * position.y, 100 * position.z]}
    (review / "workshop-wheel-origins.json").write_text(json.dumps(poses, indent=2) + "\n", encoding="utf-8")


def select_parts(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)


def deliver(model, scene, objects, hip, raw, review, original_bounds, original_triangles, changes,
            metal_changes, camera, studio_parts):
    select_parts(objects)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(review / "Workshop.blend"))
    bpy.ops.export_scene.gltf(filepath=str(review / "Workshop.glb"), export_format="GLB",
                             use_selection=True, export_apply=True, export_animations=True)
    axis_contract(model, raw, review, objects)
    low, high = measure(objects)
    bounds = [list(point) for point in (low, high)]
    source = {path.name: digest(path) for path in sorted(raw.iterdir()) if path.is_file()}
    report = {
        "model": model, "input_files_sha256": source, "source_bounds_blender_m": [list(p) for p in original_bounds],
        "output_bounds_blender_m": bounds, "source_triangles": original_triangles, "output_triangles": triangles(objects),
        "mesh_objects": sum(o.type == "MESH" for o in objects), "change_log": changes,
        "formed_metal": metal_changes,
        "workshop_glb_sha256": digest(review / "Workshop.glb"),
    }
    (review / "revision.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Workshop exports done {model}: {report['source_triangles']} -> {report['output_triangles']} evaluated triangles", flush=True)


def run(args):
    from formed_metal import PRESSINGS, refine_metal
    review = HERE / args.model
    review.mkdir(parents=True, exist_ok=True)
    scene, objects, hip, raw = load_model(args.model, review)
    low, high = measure(objects)
    count = triangles(objects)
    print(f"Workshop {args.model}: bounds {tuple(low)} to {tuple(high)}; triangles {count}", flush=True)
    camera, stage = studio(scene, low, high)
    shots = args.views.split(",")
    metal_views = PRESSINGS.get(args.model, ())
    if args.metal and metal_views:
        render_metal(scene, camera, review / "before", metal_views[0])
    if args.mode == "before":
        render_review(scene, camera, low, high, hip, review / "before", shots)
        return
    from car_detail_passes import PASSES
    details = collection(scene, "Workshop added finish and mechanical parts")
    changes = PASSES[args.model](objects, details, review / "PaintMaps")
    bpy.context.view_layer.update()
    metal_changes = refine_metal(args.model, objects) if args.metal else []
    separate_finishes(objects)
    objects.extend(sorted(details.objects, key=lambda item: item.name))
    deliver(args.model, scene, objects, hip, raw, review, (low, high), count, changes,
            metal_changes, camera, stage)
    if args.metal and metal_changes:
        render_metal(scene, camera, review / "after", metal_views[0])
    render_review(scene, camera, low, high, hip, review / "after", shots)


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--model", choices=REFERENCES, required=True)
    options.add_argument("--views", default="front,cabin")
    options.add_argument("--mode", choices=("before", "build"), default="before")
    options.add_argument("--metal", action="store_true")
    run(options.parse_args(sys.argv[sys.argv.index("--") + 1:]))
