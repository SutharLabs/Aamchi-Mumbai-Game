"""Prepare independent 2019 BEST K7 passenger door leaves for runtime."""

import hashlib
import json
import math
from pathlib import Path
import struct

import bpy
from mathutils import Matrix


DOOR_LEAVES = (
    ("FrontDoorForwardLeaf", "Front forward door drive", "front", "forward"),
    ("FrontDoorRearLeaf", "Front rear door drive", "front", "rear"),
    ("CenterDoorForwardLeaf", "Centre forward door drive", "center", "forward"),
    ("CenterDoorRearLeaf", "Centre rear door drive", "center", "rear"),
)
CLOSED_FRAME = 1
OPEN_FRAME = 68
TREAD_MIN_Y_M = 1.21
TREAD_MAX_Y_M = 1.37
TREAD_TOP_M = .25
TREAD_THICKNESS_M = .072
SILL_TOP_M = .475
CABIN_FLOOR_M = .65
CURBSIDE_RAIL_LIFT_M = .025


def moving_leaf_anchors():
    return {name: bpy.data.objects[source] for name, source, _, _ in DOOR_LEAVES}


def k7_door_objects():
    """Objects excluded from the closed static runtime body."""
    return {obj for anchor in moving_leaf_anchors().values() for obj in (anchor, *anchor.children_recursive)}


def prepare_k7_boarding(parts):
    """Fit the shallow boarding treads and clear the player's path into the aisle."""
    anchors = moving_leaf_anchors()
    receipt = {}
    for group, label in (("front", "Front"), ("center", "Centre")):
        forward = anchors[("Front" if group == "front" else "Center") + "DoorForwardLeaf"].location.x
        rear = anchors[("Front" if group == "front" else "Center") + "DoorRearLeaf"].location.x
        x = (forward + rear) * .5
        width = forward - rear - .05
        tread = f"K7 {label.lower()} lower boarding tread"
        surround = f"K7 {label.lower()} lower boarding sill wrap"
        for name in (tread, surround):
            obj = bpy.data.objects.get(name)
            if obj:
                bpy.data.objects.remove(obj, do_unlink=True)

        parts.box(tread, (x, (TREAD_MIN_Y_M + TREAD_MAX_Y_M) * .5, TREAD_TOP_M - TREAD_THICKNESS_M * .5),
                  (width, TREAD_MAX_Y_M - TREAD_MIN_Y_M, TREAD_THICKNESS_M), "coal", .007)
        # Keep the positive-edge nosing inside the closed leaf's dark sill. The
        # wrap stays below the leaf bottom at z=.4755 and cannot meet its swing.
        parts.box(surround, (x, 1.244, .450), (width + .02, .018, .040), "coal", .003)
        nosing = bpy.data.objects[label + " yellow nosing"]
        pose = nosing.matrix_world.copy()
        pose.translation.y = 1.200
        pose.translation.z = .464
        nosing.matrix_world = pose
        receipt[group] = {
            "lower_tread_native_bounds_cm": {
                "min": [round((x - width * .5) * 100, 4), -TREAD_MAX_Y_M * 100,
                        round((TREAD_TOP_M - TREAD_THICKNESS_M) * 100, 4)],
                "max": [round((x + width * .5) * 100, 4), -TREAD_MIN_Y_M * 100, TREAD_TOP_M * 100],
            },
            "upper_tread_top_cm": SILL_TOP_M * 100,
            "cabin_floor_top_cm": CABIN_FLOOR_M * 100,
            "doorway_x_bounds_cm": [round((rear - .025) * 100, 4), round((forward + .025) * 100, 4)],
            "aisle_y_cm": -10.0,
        }
    # Preserve the near-side grab rail and its straps while clearing the 1.68 m
    # capsule above the .65 m floor. The one strap over the centre opening
    # moves to the midpoint between the two neighbouring straps behind it.
    rail = bpy.data.objects["Yellow grab rail / roof.001"]
    lift = CURBSIDE_RAIL_LIFT_M - rail.location.z
    rail.location.z = CURBSIDE_RAIL_LIFT_M
    # Extend the tops of the four supporting posts into the moved rail.
    # The tapered adjustment leaves their floor anchors and lower shafts intact.
    for number in range(5, 9):
        post = bpy.data.objects[f"Grab pole with floor foot.{number:03}"]
        for vertex in post.data.vertices:
            if vertex.co.z > 1.98:
                vertex.co.z += min((vertex.co.z - 1.98) / .36, 1.0) * lift
        post.data.update()
    for number in range(10, 20):
        grip = bpy.data.objects[f"Flexible overhead grip.{number:03}"]
        grip.location.z = CURBSIDE_RAIL_LIFT_M
    bpy.data.objects["Flexible overhead grip.015"].location.x = -.777
    bpy.context.view_layer.update()
    return receipt


def metre_points(points):
    """Return positions in the bus exchange's X-forward, Y-up, Z-right coordinates."""
    return [[round(v.x, 6), round(v.z, 6), round(-v.y, 6)] for v in points]


def source_door_poses():
    scene = bpy.context.scene
    anchors = moving_leaf_anchors()
    frame = scene.frame_current
    try:
        scene.frame_set(CLOSED_FRAME)
        poses = {name: obj.matrix_world.copy() for name, obj in anchors.items()}
        scene.frame_set(OPEN_FRAME)
        result = {}
        for name, obj in anchors.items():
            closed = poses[name]
            rotation = obj.matrix_world.to_quaternion() @ closed.to_quaternion().inverted()
            angles = rotation.to_euler()
            pivot = closed.translation
            if (obj.matrix_world.translation - pivot).length > .0001 or max(abs(angles.x), abs(angles.y)) > .0001:
                raise ValueError(f"K7 door no longer rotates about a fixed vertical hinge: {name}")
            yaw = -math.degrees(angles.z)
            if not 87.0 <= abs(yaw) <= 89.0:
                raise ValueError(f"The K7 source open pose is missing for {name}: {yaw:.3f} degrees")
            result[name] = (pivot.copy(), round(yaw, 4))
        return result
    finally:
        scene.frame_set(frame)


def joined_leaf(anchor, name):
    evaluated = bpy.context.evaluated_depsgraph_get()
    offset = Matrix.Translation(-anchor.matrix_world.translation)
    scene = bpy.context.scene
    source = [obj for obj in anchor.children_recursive if obj.type == "MESH"]
    if not source:
        raise ValueError(f"No moving geometry found for {name}")
    temporary = []
    try:
        for obj in source:
            posed = obj.evaluated_get(evaluated)
            mesh = bpy.data.meshes.new_from_object(posed, preserve_all_data_layers=True, depsgraph=evaluated)
            local = offset @ posed.matrix_world
            mesh.transform(local)
            if local.to_3x3().determinant() < 0:
                mesh.flip_normals()
            neutral = bpy.data.objects.new(name + " source piece", mesh)
            scene.collection.objects.link(neutral)
            temporary.append(neutral)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in temporary:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = temporary[0]
        bpy.ops.object.join()
    except Exception:
        for obj in temporary:
            # Join removes merged Blender object references after success.
            if obj.id_data is not None:
                bpy.data.objects.remove(obj, do_unlink=True)
        raise
    leaf = bpy.context.object
    leaf.name = name
    leaf.data.name = name
    leaf.data.validate()
    leaf.data.update()
    return leaf


def validate_leaf_exchange(path):
    with path.open("rb") as source:
        magic, version, length, header_size, kind = struct.unpack("<4sIII4s", source.read(20))
        if (magic, version, length, kind) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError(f"Invalid K7 moving leaf GLB: {path}")
        glb = json.loads(source.read(header_size))
    if len(glb.get("meshes", ())) != 1 or len(glb.get("nodes", ())) != 1 or glb.get("animations"):
        raise ValueError(f"Expected one static mesh at a neutral hinge: {path}")
    primitives = glb["meshes"][0]["primitives"]
    count = sum(glb["accessors"][part["indices"]]["count"] // 3 for part in primitives)
    if not count or len(glb.get("materials", ())) < 2:
        raise ValueError(f"Moving leaf is missing its extrusion or glazed surfaces: {path}")
    with path.open("rb") as artifact:
        digest = hashlib.file_digest(artifact, "sha256").hexdigest()
    return count, digest


def export_k7_door_leaves(runtime, export):
    """Bake four closed neutral meshes, with each actual factory pivot separate."""
    directory = Path(runtime)
    directory.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    frame = scene.frame_current
    active = bpy.context.view_layer.objects.active
    selected = tuple(bpy.context.selected_objects)
    poses = source_door_poses()
    result = {}
    try:
        scene.frame_set(CLOSED_FRAME)
        anchors = moving_leaf_anchors()
        for name, _, group, side in DOOR_LEAVES:
            pivot, yaw = poses[name]
            leaf = joined_leaf(anchors[name], name)
            mesh = leaf.data
            try:
                points = metre_points(vertex.co for vertex in mesh.vertices)
                low = [round(min(axis), 6) for axis in zip(*points, strict=True)]
                high = [round(max(axis), 6) for axis in zip(*points, strict=True)]
                if abs(low[2]) > .07 or abs(high[2]) > .07 or low[1] < .40 or high[1] > 2.49:
                    raise ValueError(f"Door is not centred on its bottom hinge: {name}: {low} {high}")
                path = directory / (name + ".glb")
                export(path, [leaf])
                triangles, digest = validate_leaf_exchange(path)
            finally:
                bpy.data.objects.remove(leaf, do_unlink=True)
                bpy.data.meshes.remove(mesh)
            result[name] = {
                "file": path.name,
                "sha256": digest,
                "triangles": triangles,
                "door": group,
                "leaf": side,
                "pivot_gltf_m": metre_points([pivot])[0],
                "pivot_unreal_cm": [round(value * 100.0, 5) for value in (pivot.x, -pivot.y, pivot.z)],
                "open_yaw_unreal_deg": yaw,
                "local_bounds_gltf_m": {"min": low, "max": high},
            }
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in selected:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = active
        scene.frame_set(frame)
    return result
