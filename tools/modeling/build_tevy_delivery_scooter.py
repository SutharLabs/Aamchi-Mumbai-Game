"""Refit the CC0 Tevy courier scooter and export its native rigid parts.

Run in Blender with -- <PNG-decoded LOD0 GLB> <intake ZIP> <output directory>.
The ZIP supplies the original source hash. The decoded GLB is a review
copy whose geometry and meshopt accessors are retained from that source.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_reviewed_two_wheeler import compact_mount, export


SOURCE_URL = "https://tevy.dev/models/delivery-scooter"
SOURCE_TRIANGLES = 32788
FRAME = Matrix.Rotation(math.pi / 2, 4, "Z")
NATIVE_PARTS = {
    "Body": ("body", "fittings", "kickstand_mesh", "lid_mesh", "lid_fittings"),
    "Fork": ("fork_fittings", "fork_mesh"),
    "FrontWheel": ("wheel_F_fittings", "wheel_F_mesh"),
    "RearWheel": ("wheel_R_mesh",),
}


def material(name, rgb, roughness, metalness=0):
    surface = bpy.data.materials.new(name)
    surface.diffuse_color = (*rgb, 1.0)
    surface.use_nodes = True
    shader = surface.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = surface.diffuse_color
    shader.inputs["Metallic"].default_value = metalness
    shader.inputs["Roughness"].default_value = roughness
    return surface


def box(name, center, size, finish, bevel=0.002):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(finish)
    if bevel:
        trim = obj.modifiers.new("Panel edge radius", "BEVEL")
        trim.width, trim.segments = bevel, 2
        bpy.ops.object.modifier_apply(modifier=trim.name)
    return obj


def label(name, text, location, size, finish):
    lettering = bpy.data.curves.new(name, "FONT")
    lettering.body = text
    lettering.align_x = "CENTER"
    lettering.align_y = "CENTER"
    lettering.size = size
    obj = bpy.data.objects.new(name, lettering)
    bpy.context.collection.objects.link(obj)
    # Text local axes become game-left, up, and rear-facing.
    obj.matrix_world = Matrix(((0, 0, -1, location[0]), (-1, 0, 0, location[1]),
                               (0, 1, 0, location[2]), (0, 0, 0, 1)))
    lettering.materials.append(finish)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    return bpy.context.object


def add_plate(center_shift):
    x, y, z = Vector((-0.915, 0, 0.563)) + center_shift
    rubber = material("CourierPlateBracket", (0.026, 0.023, 0.022), .68)
    plate = material("CourierPlateEnamel", (.77, .73, .61), .43)
    lettering = material("CourierPlateLettering", (.032, .031, .026), .52)
    objects = [
        box("Rear registration bracket", (x + .032, y, z + .043), (.074, .123, .095), rubber),
        box("Rear registration backing", (x, y, z), (.010, .189, .096), rubber),
        box("Rear registration insert", (x - .006, y, z), (.004, .182, .089), plate),
        label("Fictional regional registration line", "MH 02", (x - .0082, y, z + .019), .025, lettering),
        label("Fictional vehicle registration line", "AM 0426", (x - .0082, y, z - .018), .027, lettering),
    ]
    for side in (-1, 1):
        objects.append(box("Rear registration fastener", (x - .008, y + side * .079, z + .035),
                           (.002, .008, .008), rubber, .0005))
    return objects


def finish_optics():
    glass = bpy.data.materials["glass"]
    glass.name = "CourierWindscreen"
    glass.surface_render_method = "BLENDED"
    shader = glass.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Transmission Weight"].default_value = 0
    shader.inputs["Base Color"].default_value = (.64, .74, .77, 1)
    shader.inputs["Roughness"].default_value = .195
    shader.inputs["Alpha"].default_value = .22
    glass.diffuse_color = (.64, .74, .77, .22)
    for name in ("amber", "red", "lamp", "screen"):
        surface = bpy.data.materials[name]
        surface.name = "Courier" + name.title()
        shader = surface.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Strength"].default_value = 0.0
        shader.inputs["Roughness"].default_value = .27 if name != "screen" else .37
    body = bpy.data.materials["delivery-scooter_body0"]
    body.name = "CourierBodyAtlas"
    for node in body.node_tree.nodes:
        if node.type == "NORMAL_MAP":
            node.inputs["Strength"].default_value = .78


def mount(name, pivot, collection):
    node = bpy.data.objects.new(name + " mount", None)
    node.location = pivot
    node.empty_display_size = .10
    collection.objects.link(node)
    return node


def assign_parent(obj, parent):
    matrix = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = matrix


def mesh_copy(obj, names, shift, stand_pose):
    geometry = obj.data.copy()
    matrix = FRAME @ obj.matrix_world
    if obj.name == "kickstand_mesh":
        matrix = stand_pose @ matrix
    geometry.transform(Matrix.Translation(shift) @ matrix)
    if obj.name == "fork_fittings":
        glass = next(i for i, slot in enumerate(geometry.materials) if slot.name == "CourierWindscreen")
        glass_vertices = {index for polygon in geometry.polygons if polygon.material_index == glass
                          for index in polygon.vertices}
        for index in glass_vertices:
            point = geometry.vertices[index].co
            height = max(0.0, point.z - (1.1266 + shift.z))
            point.x += .225 * height
            point.z -= .46 * height
    item = bpy.data.objects.new(names, geometry)
    bpy.context.collection.objects.link(item)
    return item


def to_engine(values, scale=100.0):
    return [round(values[0] * scale, 5), round(-values[1] * scale, 5), round(values[2] * scale, 5)]


def read_verified_source(archive, source):
    with ZipFile(archive) as zipped:
        filename = next(path for path in zipped.namelist()
                        if "/tevy-delivery-scooter/" in path and path.endswith("lod0.glb"))
        data = zipped.read(filename)
    png_copy = source.read_bytes()

    def document(glb):
        if glb[:4] != b"glTF" or int.from_bytes(glb[8:12], "little") != len(glb):
            raise ValueError("Expected complete binary glTF input.")
        size = int.from_bytes(glb[12:16], "little")
        return json.loads(glb[20:20 + size]), glb[28 + size:]

    original, binary = document(data)
    normalized, copied_binary = document(png_copy)
    if any(original[key] != normalized.get(key) for key in ("nodes", "meshes", "accessors")):
        raise ValueError("The decoded GLB changed the donor hierarchy or geometry descriptors.")
    if not copied_binary.startswith(binary):
        raise ValueError("The decoded GLB is missing the unchanged donor geometry buffer.")
    if any(image.get("mimeType") != "image/png" for image in normalized["images"]):
        raise ValueError("The prepared donor textures must be PNG images.")
    return {"url": SOURCE_URL, "license": "CC0-1.0", "source_member": filename,
            "source_sha256": hashlib.sha256(data).hexdigest(),
            "decoded_sha256": hashlib.sha256(png_copy).hexdigest()}


def compute_wheel_radius(obj, center):
    coords = [FRAME @ obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    return max(math.hypot(point.x - center.x, point.z - center.z) for point in coords)


def closest_sweep(body, front_wheel, front_pivot, fork_pivot, axis):
    from mathutils.bvhtree import BVHTree

    vertices = [vertex.co for vertex in body.data.vertices]
    polygons = [polygon.vertices[:] for polygon in body.data.polygons]
    surfaces = BVHTree.FromPolygons(vertices, polygons)
    samples = [vertex.co + front_pivot for vertex in front_wheel.data.vertices]
    minimum = 1.0
    intersections = []
    for degrees in range(-34, 35, 2):
        rotation = Matrix.Rotation(math.radians(degrees), 3, axis)
        steered = [fork_pivot + rotation @ (point - fork_pivot) for point in samples]
        tire = BVHTree.FromPolygons(steered, [polygon.vertices[:] for polygon in front_wheel.data.polygons])
        contacts = len(surfaces.overlap(tire))
        closest = min(float(surfaces.find_nearest(point)[3]) for point in steered)
        minimum = min(minimum, closest)
        intersections.append((degrees, contacts))
    clear_range = min((abs(angle) - 2 for angle, contacts in intersections if contacts), default=34)
    if clear_range < 24:
        raise ValueError(f"Donor body interferes too early with the front tire: {intersections}")
    return {"mesh_sweep_deg": [-clear_range, clear_range], "nearest_vertex_distance_m": round(minimum, 5),
            "checked_chassis_tire_contacts": intersections}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--blend", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    source = read_verified_source(args.archive, args.source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source))
    originals = list(bpy.context.scene.objects)
    source_triangles = sum(len(obj.data.polygons) for obj in originals if obj.type == "MESH")
    if source_triangles != SOURCE_TRIANGLES:
        raise ValueError(f"Unexpected primary donor geometry: {source_triangles} triangles")

    scene = bpy.context.scene
    authored = bpy.data.collections.new("Tevy delivery scooter assembly")
    scene.collection.children.link(authored)
    get = bpy.data.objects.__getitem__
    raw_front = (FRAME @ get("wheel_F").matrix_world).translation
    raw_rear = (FRAME @ get("wheel_R").matrix_world).translation
    front_radius = compute_wheel_radius(get("wheel_F_mesh"), raw_front)
    rear_radius = compute_wheel_radius(get("wheel_R_mesh"), raw_rear)
    shift = Vector((-(raw_front.x + raw_rear.x) / 2, 0, front_radius - raw_front.z))
    raw_fork = FRAME @ get("fork").matrix_world
    axis = (raw_fork.to_quaternion() @ Vector((0, 0, 1))).normalized()
    raw_stand = (FRAME @ get("kickstand").matrix_world).translation
    foot = Vector((-0.024, .292, .010)) - raw_stand
    q = foot.rotation_difference(Vector((-.265, .013, -.025)))
    stand_pose = Matrix.Translation(raw_stand) @ q.to_matrix().to_4x4() @ Matrix.Translation(-raw_stand)
    lid_pivot = (FRAME @ get("lid").matrix_world).translation + shift
    pivots = {"Body": Vector(), "Fork": raw_fork.translation + shift,
              "FrontWheel": raw_front + shift, "RearWheel": raw_rear + shift,
              "CargoLid": lid_pivot, "Stand": raw_stand + shift}

    finish_optics()
    handles = {name: mount(name, point, authored) for name, point in pivots.items()}
    bpy.context.view_layer.update()
    for parent, children in {"Body": ("Fork", "RearWheel", "CargoLid", "Stand"),
                             "Fork": ("FrontWheel",)}.items():
        for child in children:
            assign_parent(handles[child], handles[parent])
    subgroup = {"kickstand_mesh": "Stand", "lid_mesh": "CargoLid", "lid_fittings": "CargoLid"}
    for group, names in NATIVE_PARTS.items():
        for name in names:
            obj = mesh_copy(get(name), name.replace("_", " ").title(), shift, stand_pose)
            assign_parent(obj, handles[subgroup.get(name, group)])
    for plate in add_plate(shift):
        assign_parent(plate, handles["Body"])
    for obj in originals:
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.blend:
        args.blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.blend))

    # Preserve the articulated box lid and stand mounts in the editable source.
    # Fold the closed accessories into the runtime chassis as native rigid trim.
    for group in ("CargoLid", "Stand"):
        for item in list(handles[group].children):
            assign_parent(item, handles["Body"])
    compact_collection = bpy.data.collections.new("Runtime exports")
    scene.collection.children.link(compact_collection)
    compact = {name: compact_mount(handles[name], "TevyCourier" + name, compact_collection)
               for name in NATIVE_PARTS}
    parts = {}
    for name, obj in compact.items():
        stamp, data = export(args.output / f"TevyCourier{name}.glb", [obj])
        if len(data["meshes"]) != 1 or not data.get("images"):
            raise ValueError(f"Expected a single textured native part: {name}.")
        parts[name] = stamp
        if name == "Fork":
            glass = next(m for m in data["materials"] if m["name"] == "CourierWindscreen")
            if glass.get("alphaMode") != "BLEND":
                raise ValueError("Refitted windscreen exported without blending.")
    steering = closest_sweep(compact["Body"], compact["FrontWheel"], pivots["FrontWheel"], pivots["Fork"], axis)
    for child, parent in (("Fork", "Body"), ("RearWheel", "Body"), ("FrontWheel", "Fork")):
        compact[child].parent = compact[parent]
        compact[child].location = pivots[child] - pivots[parent]
    assembly, _ = export(args.output / "TevyCourier.glb", compact.values())
    receipt = {
        "schema": 1, "source": source, "parts": parts, "assembly": assembly,
        "wheelbase_cm": round((raw_front.x - raw_rear.x) * 100, 4),
        "pivots_cm": {name: to_engine(point) for name, point in pivots.items()},
        "steering_axis": to_engine(axis, 1.0),
        "steering_review": steering,
        "front_radius_cm": round(front_radius * 100, 5),
        "rear_radius_cm": round(rear_radius * 100, 5),
        "rider_hip_cm": to_engine(Vector((-.30, 0, .88)) + shift),
        "rider_right_grip_cm": to_engine(Vector((.191, -.306, 1.086)) + shift),
        "rider_right_grip_inward": [0, -1, 0],
        "headlamp_fork_offset_cm": to_engine(Vector((.369, 0, 1.103)) + shift - pivots["Fork"]),
    }
    (args.output / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("TEVY_COURIER_PREPARED", args.output, receipt["wheelbase_cm"], steering["mesh_sweep_deg"], flush=True)


if __name__ == "__main__":
    main()
