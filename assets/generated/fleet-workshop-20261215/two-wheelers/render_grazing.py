"""Capture directional finish proof on the physical panel under review."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from inspect_fleet import ACTIVA, IDS, assemble, scene_for_review
from inspect_iterations import targets


def area(location, aim, power, width, height):
    bpy.ops.object.light_add(type="AREA", location=location)
    lamp = bpy.context.object
    lamp.data.shape = "RECTANGLE"
    lamp.data.energy = power
    lamp.data.size = width
    lamp.data.size_y = height
    lamp.rotation_euler = (aim - lamp.location).to_track_quat("-Z", "Y").to_euler()


def render(model, original):
    if original:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assemble(model)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(ROOT / model / "revised" / "Vehicle.blend"))
    scene = scene_for_review()
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 850
    scene.render.resolution_y = 640
    scene.world.use_nodes = True
    node = scene.world.node_tree.nodes.get("Background")
    node.inputs["Color"].default_value = (.21,.28,.37,1)
    node.inputs["Strength"].default_value = .23
    _, target, angle, scale = targets(model)[4]
    aim = Vector(target)
    area(aim + Vector((.85,-.68,.32)), aim, 37, .15, .67)
    area(aim + Vector((-.50,-1.37,.75)), aim, 58, .80, .50)
    camera = scene.camera
    camera.location = aim + Vector(angle)
    camera.rotation_euler = (-Vector(angle)).to_track_quat("-Z", "Y").to_euler()
    camera.data.ortho_scale = scale
    prefix = "before" if original else "after"
    scene.render.filepath = str(ROOT / model / "images" / (prefix + "-grazing-light.png"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    arguments=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    stages = (True,False) if not arguments else ((True,) if arguments[0] == "source" else (False,))
    for first in stages:
        for key in (arguments[1:] or (ACTIVA,*IDS)):
            render(key, first)
