"""Export a Blender review assembly as one mesh per game pivot and a complete GLB.

Run Blender with the reviewed .blend open, then pass the prior vehicle.json and
an empty output directory after --. Use --capture for aligned review views.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


def position_gltf(vector):
    return [round(vector.x, 6), round(vector.z, 6), round(-vector.y, 6)]


def glb_receipt(path):
    data = path.read_bytes()
    encoded_length = int.from_bytes(data[12:16], "little")
    assert data[:4] == b"glTF" and data[16:20] == b"JSON", path
    document = json.loads(data[20:20 + encoded_length])
    assert not any("uri" in resource for field in ("buffers", "images")
                   for resource in document.get(field, ())), path
    triangles = sum(document["accessors"][primitive["indices"]]["count"] // 3
                    for mesh in document["meshes"] for primitive in mesh["primitives"])
    return {"file": path.name, "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data), "triangles": triangles}, document


def export(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for item in objects:
        item.select_set(True)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_animations=False)
    return glb_receipt(path)


def compact_mount(mount, name, temporary):
    copies = []
    dependency_graph = bpy.context.evaluated_depsgraph_get()
    to_pivot = Matrix.Translation(-mount.matrix_world.translation)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in mount.children_recursive:
        if obj.type != "MESH":
            continue
        ancestor = obj.parent
        while ancestor != mount and not ancestor.name.endswith(" mount"):
            ancestor = ancestor.parent
        if ancestor != mount:
            continue
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dependency_graph),
                                              preserve_all_data_layers=True, depsgraph=dependency_graph)
        mesh.transform(to_pivot @ obj.matrix_world)
        if mesh.uv_layers:
            mesh.uv_layers[0].name = "Surface"
        copy = bpy.data.objects.new("Runtime " + obj.name, mesh)
        temporary.objects.link(copy)
        copy.select_set(True)
        copies.append(copy)
    if not copies:
        raise ValueError(f"Empty vehicle assembly {name}.")
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    mesh_object = bpy.context.view_layer.objects.active
    mesh_object.name = name
    return mesh_object


def write_outputs(output, record):
    bpy.context.view_layer.update()
    parts = record["parts"]
    mounts = {name: bpy.data.objects[name + " mount"] for name in parts}
    pivots = {name: mount.matrix_world.translation.copy() for name, mount in mounts.items()}
    for name, pivot in pivots.items():
        if any(abs(a - b) > 2e-5 for a, b in zip(position_gltf(pivot), parts[name]["pivot_gltf_m"])):
            raise ValueError(f"Review shifted the {name} pivot. Inspect and update the input manifest first.")
    temporary = bpy.data.collections.new("Temporary compact runtime meshes")
    bpy.context.scene.collection.children.link(temporary)
    compact = {}
    coordinates = []
    for name, parent in mounts.items():
        item = compact_mount(parent, name, temporary)
        compact[name] = item
        coordinates.extend(position_gltf(vertex.co + pivots[name]) for vertex in item.data.vertices)
        receipt, document = export(output / f"{name}.glb", [item])
        if len(document["meshes"]) != 1 or not 0 < receipt["triangles"] <= 240_000:
            raise ValueError(f"Invalid production part {name}.")
        parts[name].update(receipt)
    for name, item in compact.items():
        parent_name = parts[name]["parent"]
        item.parent = compact.get(parent_name)
        item.location = pivots[name] - pivots[parent_name] if parent_name else pivots[name]
    record["assembly"], document = export(output / "Vehicle.glb", compact.values())
    child_parents = {document["nodes"][child]["name"]: parent["name"]
                     for parent in document["nodes"] for child in parent.get("children", ())}
    assert all(child_parents.get(name) == part["parent"] for name, part in parts.items())
    low = [min(row[i] for row in coordinates) for i in range(3)]
    high = [max(row[i] for row in coordinates) for i in range(3)]
    record["bounds_m"] = {"min": low, "max": high}
    record["dimensions_m"] = {label: round(high[i] - low[i], 6)
                              for i, label in enumerate(("length", "height", "width"))}
    for item in compact.values():
        bpy.data.objects.remove(item, do_unlink=True)
    bpy.data.collections.remove(temporary)
    (output / "vehicle.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def capture(output, side_only=False):
    output = output.resolve()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("Vehicle review background")
    scene.world.color = (.11, .14, .19)
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = False
    for material in bpy.data.materials:
        if material.node_tree:
            nodes = material.node_tree.nodes
            shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
            if shader:
                material.diffuse_color = shader.inputs["Base Color"].default_value
                base_color = shader.inputs["Base Color"]
                if base_color.is_linked and base_color.links[0].from_node.type == "TEX_IMAGE":
                    nodes.active = base_color.links[0].from_node
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    camera = bpy.data.objects.new("Vehicle comparison", bpy.data.cameras.new("Vehicle comparison"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    angles = {"side": ((.015, -4.2, .88), (0, 0, .62), 2.55)}
    if not side_only:
        angles.update({"front": ((2.7, -2.4, 1.65), (0, 0, .63), 2.44),
                       "cockpit": ((-.15, -.12, 1.66), (.38, 0, 1.02), .54)})
    for name, (location, target, width) in angles.items():
        camera.location = location
        camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera.data.ortho_scale = width
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", action="store_true")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    record = json.loads(options.manifest.read_text(encoding="utf-8"))
    options.output.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.frame_set(1)
    write_outputs(options.output, record)
    if options.capture:
        capture(options.output)


if __name__ == "__main__":
    main()
