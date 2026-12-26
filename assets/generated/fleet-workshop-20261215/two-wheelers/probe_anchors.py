"""Measure mount points on the preserved and first working assemblies."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from inspect_fleet import ACTIVA, IDS, assemble, scene_for_review
from inspect_iterations import targets

POINTS = {
    ACTIVA: {"02": [(307, 259), (274, 250), (349, 254)], "05": [(327, 190), (300, 278)],
             "06": [(182, 202), (342, 255), (395, 286)], "08": [(305, 264), (264, 230), (355, 233)]},
    IDS[0]: {"02": [(303, 247), (275, 254), (355, 247)], "05": [(318, 202), (315, 100), (360, 245)],
             "06": [(234, 202), (366, 239)], "08": [(300, 280), (256, 241), (353, 250)], "09": [(279, 225), (386, 222)]},
    IDS[1]: {"02": [(303, 236), (285, 264), (326, 268)], "05": [(355, 75), (294, 232), (376, 206)],
             "06": [(170, 219), (244, 248)], "08": [(299, 258), (309, 216), (297, 299)], "09": [(300, 289), (404, 275)]},
    IDS[2]: {"02": [(307, 259), (284, 249), (335, 249)], "05": [(468, 96), (296, 245), (170, 248)],
             "06": [(208, 221), (369, 239)], "08": [(303, 264), (283, 229), (346, 225)], "09": [(283, 292), (363, 224)]},
    IDS[3]: {"02": [(307, 244), (307, 260)], "04": [(302, 235), (196, 239), (401, 251)],
             "05": [(103,308),(121,334),(126,339),(131,320),(380,351),(477,277),(241,355)],
             "08": [(305, 240), (302, 260)], "09": [(283, 275), (363, 265)]},
}


def point(scene, focus, angle, scale, coordinate):
    view = Vector(angle)
    rotation = (-view).to_track_quat("-Z", "Y")
    x, y = coordinate
    pixel_offset = Vector(((x/610-.5)*scale, (.5-y/474)*scale*474/610, 0))
    ray_origin = Vector(focus) + view + rotation @ pixel_offset
    hit, co, normal, face, obj, _ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), ray_origin, -view.normalized())
    if hit:
        material = obj.material_slots[obj.data.polygons[face].material_index].material
        return obj.name, [round(value, 4) for value in co], [round(value, 3) for value in normal], material.name
    return "miss"


if __name__ == "__main__":
    models = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else POINTS
    for key in models:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assemble(key)
        bpy.context.view_layer.update()
        print("ANCHOR", key)
        for name, focus, angle, scale in targets(key):
            for coordinate in POINTS[key].get(name[:2], ()):
                print("ANCHOR", name, coordinate, point(bpy.context.scene, focus, angle, scale, coordinate))
