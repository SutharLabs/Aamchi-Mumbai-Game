"""Capture ten distinct physical detail views of each preserved and current build."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from inspect_fleet import ACTIVA, IDS, assemble, scene_for_review

AXLES = {ACTIVA: (.630, -.630, .2334, .217), "pulsar-135-ls-2": (.6500, -.6786, .302, .303),
         "royal-enfield-classic-350": (.6664, -.6999, .344, .311), "yamaha-rx100": (.6493, -.6493, .312, .312),
         "indian-bicycle": (.5608, -.5607, .341, .341)}
FRONT = {ACTIVA: (.38, 0, .92), "pulsar-135-ls-2": (.53, 0, .90), "royal-enfield-classic-350": (.49, 0, .90),
         "yamaha-rx100": (.51, 0, .92), "indian-bicycle": (.45, 0, .72)}
BODIES = {ACTIVA: (-.48, -.21, .63), "pulsar-135-ls-2": (.04, -.13, .79),
          "royal-enfield-classic-350": (.02, -.12, .85), "yamaha-rx100": (.03, -.11, .79),
          "indian-bicycle": (-.31, -.08, .37)}


def targets(tag):
    front_x, rear_x, front_z, rear_z = AXLES[tag]
    nose = FRONT[tag]
    panel = BODIES[tag]
    is_bicycle = tag == "indian-bicycle"
    return (
        ("01-proportion", (0, 0, .67), (1.4, -3.3, .7), 2.58),
        ("02-front-assembly", nose, (2.8, -.85, .53), .69),
        ("03-front-wheel", (front_x, 0, front_z), (.42, -2.5, .29), .74),
        ("04-rider-controls", (.23 if tag == ACTIVA else .44, 0, .89 if is_bicycle else 1.025), (-.8, .02, .76), .86),
        ("05-formed-panel", panel, (.50, -2.5, .43), .67),
        ("06-seat-and-access", (-.28, 0, .83 if is_bicycle else .76), (-.60, 2.5, 1.1), .88),
        ("07-rear-wheel", (rear_x, 0, rear_z), (-.4, -2.5, .26), .77),
        ("08-rear-assembly", (-.72, 0, .67 if is_bicycle else .58), (-2.1, -.7, .6), .72),
        ("09-lower-assembly", (-.1, 0, .38 if is_bicycle else .32), (-.45, -2.4, .25), 1.17),
        ("10-fit-and-clearance", (0, 0, .53), (1.9, -2.4, 1.45), 2.55),
    )


def studio(scene):
    scene.render.resolution_x = 610
    scene.render.resolution_y = 474
    scene.display.shading.studiolight_rotate_z = .56
    scene.display.shading.curvature_ridge_factor = 1.35
    scene.display.shading.curvature_valley_factor = 1.32
    return scene


def render(scene, folder, tag, numbers):
    for name, focus, angle, scale in targets(tag):
        if numbers and name[:2] not in numbers:
            continue
        camera = scene.camera
        camera.location = Vector(focus) + Vector(angle)
        camera.rotation_euler = (-Vector(angle)).to_track_quat("-Z", "Y").to_euler()
        camera.data.ortho_scale = scale
        scene.render.filepath = str(folder / (name+".png"))
        bpy.ops.render.render(write_still=True)


def run(stage, numbers, models):
    for tag in models or (ACTIVA, *IDS):
        folder = ROOT / tag / "iterations" / stage
        folder.mkdir(parents=True, exist_ok=True)
        if stage == "source":
            bpy.ops.wm.read_factory_settings(use_empty=True)
            assemble(tag)
        else:
            bpy.ops.wm.open_mainfile(filepath=str(ROOT / tag / "revised" / "Vehicle.blend"))
        render(studio(scene_for_review()), folder, tag, numbers)
        (folder / "cameras.json").write_text(json.dumps(targets(tag), indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--")+1:]
    stage = arguments[0]
    numbers = set(arguments[1].split(",")) if arguments[1] != "all" else set()
    run(stage, numbers, arguments[2:])
