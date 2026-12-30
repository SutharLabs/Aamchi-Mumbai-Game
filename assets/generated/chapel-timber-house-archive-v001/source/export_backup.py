"""Archive the existing Chapel Road timber house in editable and portable formats."""

import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


ARCHIVE = Path(__file__).resolve().parents[1]
ROOT = ARCHIVE.parents[2]
LAYERS = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers"
sys.path.insert(0, str(LAYERS))

from chapel_timber_site import FOOTPRINT, SHELL_FOOTPRINT, WAY_ID
from ranwar_residential_timber import build


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    render = bpy.data.collections.new("Chapel Road timber house")
    collision = bpy.data.collections.new("Gameplay collision")
    scene.collection.children.link(render)
    scene.collection.children.link(collision)
    objects = build(render)
    pivot = Vector((FOOTPRINT[0][0], -FOOTPRINT[0][1], 0))
    for obj in objects:
        obj.location -= pivot
        if obj.get("bandra_collision"):
            collision.objects.link(obj)
            render.objects.unlink(obj)
            obj.display_type = "WIRE"
            obj.hide_render = True
    bpy.context.view_layer.update()
    for collection, filename in ((render, "chapel-timber-house.glb"), (collision, "chapel-timber-collision.glb")):
        bpy.ops.object.select_all(action="DESELECT")
        for obj in collection.objects:
            obj.select_set(True)
        result = bpy.ops.export_scene.gltf(filepath=str(ARCHIVE / filename), export_format="GLB",
                                           use_selection=True, export_yup=True, export_extras=True,
                                           export_image_format="AUTO")
        if result != {"FINISHED"}:
            raise RuntimeError(f"Backup export failed for {filename}")
    bpy.ops.object.select_all(action="DESELECT")
    collision.hide_viewport = True
    scene["original_game_xz_m"] = FOOTPRINT[0]
    scene["osm_way"] = WAY_ID
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_location = Vector((-5, 4, 2.8))
                area.spaces.active.region_3d.view_distance = 19.0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(ARCHIVE / "chapel-timber-house.blend"), compress=True)
    record = {
        "original_game_pivot_xz_m": FOOTPRINT[0],
        "map_footprint_xz_m": FOOTPRINT,
        "historic_model_footprint_xz_m": SHELL_FOOTPRINT,
        "objects": [
            {"name": obj.name, "faces": len(obj.data.polygons), "collision": bool(obj.get("bandra_collision"))}
            for obj in objects
        ],
        "packed_textures": [item.name for item in bpy.data.images if item.packed_file],
    }
    (ARCHIVE / "backup-geometry.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
