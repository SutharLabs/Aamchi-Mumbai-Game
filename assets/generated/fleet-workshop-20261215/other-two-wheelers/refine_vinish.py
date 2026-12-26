"""Author material and assembly updates for the two fictional Vinish variants."""
import math
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cars"))
from car_workshop import aim, collection, digest, import_glb, measure, select_parts, studio, triangles
from workshop_parts import box, paint, replace_finish, surface


def link_to(part, parent):
    world = part.matrix_world.copy()
    part.parent = parent
    part.matrix_world = world


def set_finish_inputs(material, values):
    shader = next(node for node in bpy.data.materials[material].node_tree.nodes
                  if node.type == "BSDF_PRINCIPLED")
    for name, value in values.items():
        target = shader.inputs[name]
        for link in tuple(target.links):
            shader.id_data.links.remove(link)
        target.default_value = value


def print_instrument_face(scooter, folder):
    tree = bpy.data.materials["Dials"].node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    texture = shader.inputs["Base Color"].links[0].from_node
    image = texture.image.copy()
    image.name = "Rebalanced printed instrument face"
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    rgb = pixels.reshape((-1, 4))[:, :3]
    if scooter:
        rgb[:] = np.power(np.clip(rgb, 0, 1), 1.7) * .67
    else:
        rgb[:] = np.power(np.clip(rgb, 0, 1), 2.30) * .80
    image.pixels.foreach_set(pixels)
    image.update()
    image.filepath_raw = str(folder / "InstrumentFace-BaseColor.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    texture.image = image


def detail(objects, parent, folder, scooter):
    body = bpy.data.objects["Body"]
    fork = bpy.data.objects["Fork"]
    name = "Retro scooter" if scooter else "Orange street bike"
    color = (.22, .095, .040) if scooter else (.019, .021, .025)
    seat = paint(name + " fine grain saddle", color, .58, "vinyl", folder)
    rubber = paint(name + " dashboard and molded rubber", (.018, .021, .024), .75, "rubber", folder)
    metal = paint(name + " brushed bracket metal", (.22, .24, .25), .41, "steel", folder, metal=.7)
    replace_finish(objects, "Seat_Brown" if scooter else "Seat_Black", seat)
    replace_finish(objects, "Rubber" if scooter else "Grip", rubber)
    replace_finish(objects, "Steel_Brushed", metal)
    set_finish_inputs("Dials", {"Roughness": .64, "Metallic": 0, "Specular IOR Level": .18,
                                "Coat Weight": 0})
    print_instrument_face(scooter, folder)
    if scooter:
        for x in (-.091, -.050, -.009, .032, .073, .114):
            for y in (-.102, .102):
                tread = box("Replaceable floorboard tread insert", (x, y, .344), (.019, .083, .005),
                            .0017, rubber, parent)
                link_to(tread, body)
        for y in (-.229, .229):
            bracket = box("Brake switch housing lower seam", (.211, y, .966),
                          (.039, .020, .009), .003, rubber, parent)
            link_to(bracket, fork)
        return "Reworked the saddle grain and brushed trim, built the floorboard treads and switch housings, and removed glare on the printed analogue dial."
    set_finish_inputs("Mirror", {"Base Color": (.51, .55, .60, 1), "Metallic": 1,
                                 "Roughness": .11, "Coat Weight": 0})
    for z in (.57, .604, .638, .672, .706, .740):
        # Improvements follow the radiator in the actual source mesh.
        hit = surface(objects, (.54, 0, z), (-1, 0, 0), .22)
        if hit and .346 < hit.x < .434:
            part = box("Layered radiator honeycomb support", (hit.x + .0015, 0, z),
                       (.005, .235, .008), .0015, metal, parent)
            link_to(part, body)
    for y in (-.251, .251):
        part = box("Steering-mounted switch case fastening plate", (.301, y, 1.077),
                   (.036, .015, .021), .0035, rubber, parent)
        link_to(part, fork)
    return "Reworked saddle and grip finishes, added fastener plates and radiator crosspieces, and isolated the anti-glare TFT and reflective mirror faces."


def render(scene, camera, length, directory, name):
    directory.mkdir(exist_ok=True)
    if name == "controls":
        camera.location = (-.53, -.37, 1.48)
        target = (.264, -.015, 1.036)
        camera.data.lens = 37
    elif name == "exploded":
        camera.location = (length * 1.33, -length * 1.73, length * .85)
        target = (0, 0, .55)
        camera.data.lens = 43
    else:
        camera.location = (length * 1.16, -length * 1.32, length * .66)
        target = (0, 0, .57)
        camera.data.lens = 46
    aim(camera, target)
    scene.render.filepath = str(directory / (name + ".png"))
    bpy.ops.render.render(write_still=True)


def run(raw, controls_only=False):
    folder = raw.parents[1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    assets = collection(scene, "Original Body, Fork, wheels, Swingarm and Stand")
    objects = import_glb(raw, assets)
    body = bpy.data.objects["Body"]
    body.matrix_world = Matrix.Rotation(math.pi / 2, 4, "Z") @ body.matrix_world
    bpy.context.view_layer.update()
    low, high = measure(objects)
    length = high.x - low.x
    count = triangles(objects)
    camera, _ = studio(scene, low, high)
    scene.cycles.samples = 8
    for name in ("front", "controls"):
        if not (folder / "before" / (name + ".png")).exists():
            render(scene, camera, length, folder / "before", name)
    parts = collection(scene, "New editable controls and trim")
    outcome = detail(objects, parts, folder / "PaintMaps", raw.stem == "scooter")
    objects += list(parts.objects)
    bpy.context.view_layer.update()
    select_parts(objects)
    scene.camera = camera
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Workshop.blend"))
    bpy.ops.export_scene.gltf(filepath=str(folder / "Workshop.glb"), export_format="GLB",
                             use_selection=True, export_apply=True)
    report = {
        "source_file": raw.name,
        "source_sha256": digest(raw),
        "workshop_glb_sha256": digest(folder / "Workshop.glb"),
        "source_triangles": count,
        "output_triangles": triangles(objects),
        "change_log": [outcome, "Original hierarchy kept with independent fork, wheels, swingarm and side stand."],
        "references": ["https://vinish.dev/free-3d-models/motorcycles",
                       "https://vespaindia.com/pdf/media/reviews/First-Ride_vespa.PDF" if raw.stem == "scooter"
                       else "https://www.autocarindia.com/bike-reviews/2017-ktm-duke-390-review-test-ride-404417"],
    }
    (folder / "revision.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if controls_only:
        render(scene, camera, length, folder / "after", "controls")
        return
    for name in ("front", "controls"):
        render(scene, camera, length, folder / "after", name)
    for name, offset in (("Fork", (.36, 0, .12)), ("Wheel_Front", (.11, -.63, -.02)),
                         ("Swingarm", (-.40, 0, .03)), ("Wheel_Rear", (0, -.38, 0)),
                         ("Side_Stand", (0, .24, .08))):
        obj = bpy.data.objects[name]
        matrix = obj.matrix_world.copy()
        matrix.translation += Vector(offset)
        obj.matrix_world = matrix
        bpy.context.view_layer.update()
    render(scene, camera, length, folder / "after", "exploded")


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    switches = [part for part in only if part.startswith("--")]
    only = [part for part in only if part not in switches]
    for model in sorted(HERE.glob("*/original/*.glb")):
        if not only or model.stem in only:
            run(model, controls_only="--controls-only" in switches)
