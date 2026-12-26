"""Build matched review views from unchanged two-wheel vehicle sources."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
GENERATED = ROOT / "assets" / "generated"
IDS = ("pulsar-135-ls-2", "royal-enfield-classic-350", "yamaha-rx100", "indian-bicycle")
ACTIVA = "mumbai-honda-activa-6g"

def imported(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [obj for obj in bpy.data.objects if obj not in before]

def copy_source(model, filenames, output):
    original = output / "original"
    original.mkdir(parents=True, exist_ok=True)
    for filename in filenames:
        source = model / filename
        target = original / filename
        if not target.exists():
            shutil.copy2(source, target)
        with source.open("rb") as src, target.open("rb") as dst:
            if hashlib.file_digest(src, "sha256").digest() != hashlib.file_digest(dst, "sha256").digest():
                raise RuntimeError(f"Source copy changed {source.name}")
    return original

def assemble(model_id):
    output = OUT / model_id
    if model_id == ACTIVA:
        original = copy_source(GENERATED / model_id, ["MumbaiHondaActiva6G.blend", "MumbaiHondaActiva6G.glb",
            "MumbaiHondaActiva6G-Parked.glb", "metadata.json"], output)
        imported(original / "MumbaiHondaActiva6G.glb")
        bpy.context.scene.frame_set(1)
        return output
    model = GENERATED / "licensed-ranwar-vehicles" / model_id
    report = json.loads((model / "vehicle.json").read_text())
    filenames = ["vehicle.json", *(part["file"] for part in report["parts"].values())]
    if "assembly" in report:
        filenames.append(report["assembly"]["file"])
    original = copy_source(model, filenames, output)
    for name, part in report["parts"].items():
        px, py, pz = part["pivot_gltf_m"]
        node = bpy.data.objects.new(name + " mount", None)
        node.location = (px, -pz, py)
        bpy.context.scene.collection.objects.link(node)
        for obj in imported(original / part["file"]):
            if obj.parent is None:
                obj.parent = node
    bpy.context.view_layer.update()
    return output

def describe(out):
    record = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        box = [ob.matrix_world @ Vector(x) for x in ob.bound_box]
        materials = [slot.material.name if slot.material else "" for slot in ob.material_slots]
        ob.data.calc_loop_triangles()
        parts = {}
        for face in ob.data.polygons:
            pts = [ob.matrix_world @ ob.data.vertices[i].co for i in face.vertices]
            entry = parts.setdefault(face.material_index, [[float("inf")]*3, [-float("inf")]*3])
            for point in pts:
                for i in range(3):
                    entry[0][i] = min(float(point[i]), entry[0][i])
                    entry[1][i] = max(float(point[i]), entry[1][i])
        record.append({"object":ob.name, "triangles":len(ob.data.loop_triangles), "materials":materials,
            "material_bounds": {materials[i] if i < len(materials) else str(i): [[round(v,4) for v in vec] for vec in pair] for i,pair in parts.items()},
            "min":[round(min(v[i] for v in box),4) for i in range(3)],
            "max":[round(max(v[i] for v in box),4) for i in range(3)]})
    (out / "original-geometry.json").write_text(json.dumps(record, indent=2)+"\n")

def scene_for_review():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = 800
    scene.render.resolution_y = 560
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studiolight_rotate_z = 0.4
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.curvature_ridge_factor = 1.13
    scene.display.shading.curvature_valley_factor = 1.1
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (.11, .14, .19)
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = False
    for material in bpy.data.materials:
        node = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if material.node_tree else None
        if node:
            material.diffuse_color = node.inputs["Base Color"].default_value
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    return scene

def frame(scene, out, path, shot):
    views = {
        "front": ((2.7, -3.8, 1.8), (0, 0, .60), 2.55),
        "rear": ((-3.1, 3.5, 1.87), (0, 0, .61), 2.55),
        "side": ((0, -4.0, .63), (0, 0, .60), 2.54),
        "cockpit": ((-.28, 0.03, 1.77), (path, 0, 1.04), 1.02),
    }
    eye, target, scale = views[shot]
    cam = scene.camera
    cam.location = eye
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = scale
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    for model_id in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else (ACTIVA,*IDS)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        output = assemble(model_id)
        describe(output)
        images = output / "images"
        images.mkdir(exist_ok=True)
        scene = scene_for_review()
        for shot in ("front","rear","side","cockpit"):
            frame(scene, images / f"before-{shot}.png", .52 if model_id != ACTIVA else .23, shot)
