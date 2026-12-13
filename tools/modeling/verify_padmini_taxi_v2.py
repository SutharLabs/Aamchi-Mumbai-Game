"""Validate the rigged taxi with Blender's background Python interpreter.

Run blender --background --python-exit-code 1 --python
tools/modeling/verify_padmini_taxi_v2.py -- [asset-directory]
"""

import argparse
from collections import Counter
from hashlib import file_digest
from itertools import pairwise
import json
import math
from pathlib import Path
import struct
import sys
import traceback

import bpy
from mathutils import Matrix, Quaternion, Vector


REPOSITORY = Path(__file__).resolve().parents[2]
DEFAULT_ASSET = REPOSITORY / "assets/generated/mumbai-premier-padmini-taxi"
WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
SUSPENSION = ("Suspension_FL", "Suspension_FR", "Suspension_RL", "Suspension_RR")
DOORS = ("Door_FL", "Door_FR", "Door_RL", "Door_RR")
STEERING = ("Steer_FL", "Steer_FR")
WIPERS = ("Wiper_L", "Wiper_R")
ACCESS = (*DOORS, "Hood", "Boot")
REQUIRED_BONES = {
    "Root", "Body", "SteeringWheel", *WHEELS, *STEERING, *SUSPENSION, *ACCESS, *WIPERS,
}
CLIP_BONES = {
    "drive": (*WHEELS, *STEERING),
    "access": ACCESS,
    "wipers": WIPERS,
}
REPORT = {"failures": [], "observations": []}


def check(condition, detail):
    if not condition:
        REPORT["failures"].append(detail)


def vector_values(value):
    return [round(float(component), 6) for component in value]


def find_clip(name, clips):
    return next((value for key, value in clips.items() if name in key.casefold()), None)


def validate_pivots(pivots, up, right, right_sign, label):
    """Measure against 1100 D dimensions in the current file's world coordinates."""
    if not all(name in pivots for name in (*WHEELS, *STEERING, *ACCESS)):
        return {}
    front = sum(pivots[name].x for name in WHEELS[:2]) / 2
    rear = sum(pivots[name].x for name in WHEELS[2:]) / 2
    front_track = abs(pivots[WHEELS[0]][right] - pivots[WHEELS[1]][right])
    rear_track = abs(pivots[WHEELS[2]][right] - pivots[WHEELS[3]][right])
    check(front > rear, f"{label} front wheel pivots should face +X")
    check(abs(abs(front - rear) - 2.340) < 0.10, f"{label} wheelbase differs from 2.340 m")
    check(abs(front_track - 1.232) < 0.12, f"{label} front track differs from 1.232 m")
    check(abs(rear_track - 1.215) < 0.12, f"{label} rear track differs from 1.215 m")
    for name in (*WHEELS, *DOORS):
        expected_side = right_sign if name.endswith("R") else -right_sign
        check(pivots[name][right] * expected_side > 0.45, f"{label} {name} pivot is on the wrong side")
    if "SteeringWheel" in pivots:
        check(pivots["SteeringWheel"][right] * right_sign > 0.20, f"{label} steering wheel should be on the right")
    wheel_heights = [pivots[name][up] for name in WHEELS]
    check(max(wheel_heights) - min(wheel_heights) < 0.06, f"{label} the axles are uneven")
    for stem in ("FL", "FR"):
        wheel, steer = (pivots[f"{part}_{stem}"] for part in ("Wheel", "Steer"))
        check((wheel - steer).length < 0.16, f"{label} {stem} steering pivot is far from its wheel")
    for left, right_door in (("Door_FL", "Door_FR"), ("Door_RL", "Door_RR")):
        check(
            abs(pivots[left][right] - pivots[right_door][right]) > 0.95,
            f"{label} {left} and {right_door} hinges must sit on opposite sides of the cabin",
        )
    check(
        abs(pivots["Hood"].x - pivots["Boot"].x) > 1.0,
        f"{label} hood and boot hinge spacing is too small",
    )
    return {
        "wheelbase_m": round(abs(front - rear), 5),
        "front_track_m": round(front_track, 5),
        "rear_track_m": round(rear_track, 5),
    }


def rotation_degrees(rotations):
    first = rotations[0]
    differences = [2 * math.acos(min(1.0, abs(first.dot(rotation)))) for rotation in rotations]
    return round(math.degrees(max(differences)), 3)


def rotation_arc_degrees(rotations):
    radians = sum(2 * math.acos(min(1.0, abs(first.dot(second)))) for first, second in pairwise(rotations))
    return round(math.degrees(radians), 3)


def read_glb(path):
    contents = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", contents)
    if (magic, version, length) != (b"glTF", 2, len(contents)):
        raise ValueError(f"{path.name} has an invalid GLB v2 header")
    chunks = {}
    cursor = 12
    while cursor < length:
        size, kind = struct.unpack_from("<I4s", contents, cursor)
        cursor += 8
        end = cursor + size
        if end > length:
            raise ValueError(f"{path.name} has a truncated {kind!r} chunk")
        chunks[kind] = contents[cursor:end]
        cursor = end
    return json.loads(chunks[b"JSON"]), chunks[b"BIN\x00"]


def float_accessor(gltf, payload, index, width):
    accessor = gltf["accessors"][index]
    if accessor["componentType"] != 5126 or "sparse" in accessor:
        raise ValueError("Expected a nonsparse IEEE float animation accessor")
    view = gltf["bufferViews"][accessor["bufferView"]]
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", width * 4)
    unpack = struct.Struct(f"<{width}f").unpack_from
    return [unpack(payload, offset + stride * index) for index in range(accessor["count"])]


def node_world_matrices(nodes):
    parents = {child: index for index, node in enumerate(nodes) for child in node.get("children", [])}
    matrices = {}

    def world(index):
        if index not in matrices:
            node = nodes[index]
            if "matrix" in node:
                matrix = Matrix([node["matrix"][offset:offset + 4] for offset in range(0, 16, 4)]).transposed()
            else:
                x, y, z, w = node.get("rotation", [0, 0, 0, 1])
                matrix = Matrix.LocRotScale(
                    Vector(node.get("translation", [0, 0, 0])),
                    Quaternion((w, x, y, z)),
                    Vector(node.get("scale", [1, 1, 1])),
                )
            matrices[index] = world(parents[index]) @ matrix if index in parents else matrix
        return matrices[index]

    return [world(index) for index in range(len(nodes))], parents


def glb_animation(gltf, payload, clip):
    nodes = gltf["nodes"]
    animation = {}
    movement = {}
    travel = {}
    duration = 0.0
    for channel in clip["channels"]:
        sampler = clip["samplers"][channel["sampler"]]
        target = channel["target"]
        node = nodes[target["node"]]
        times = [time[0] for time in float_accessor(gltf, payload, sampler["input"], 1)]
        check(
            bool(times) and all(math.isfinite(value) for value in times) and all(a < b for a, b in pairwise(times)),
            f"GLB {clip['name']} has invalid times for {node.get('name')}",
        )
        if times:
            duration = max(duration, times[-1] - times[0])
        name = node.get("name", str(target["node"]))
        if target["path"] == "translation":
            positions = float_accessor(gltf, payload, sampler["output"], 3)
            if sampler.get("interpolation") == "CUBICSPLINE":
                positions = positions[1::3]
            if positions:
                points = [Vector(position) for position in positions]
                movement[name] = round(max((point - points[0]).length for point in points), 5)
                travel[name] = round(sum((first - second).length for first, second in pairwise(points)), 5)
            continue
        if target["path"] != "rotation":
            continue
        rotations = float_accessor(gltf, payload, sampler["output"], 4)
        if sampler.get("interpolation") == "CUBICSPLINE":
            rotations = rotations[1::3]
        if len(rotations) != len(times) or not rotations:
            check(False, f"GLB {clip['name']} has incomplete rotation data for {node.get('name')}")
            continue
        check(
            all(abs(sum(value * value for value in rotation) - 1.0) < 0.02 for rotation in rotations),
            f"GLB {clip['name']} has invalid unit quaternions for {node.get('name')}",
        )
        quaternions = [Quaternion((w, x, y, z)) for x, y, z, w in rotations]
        animation[name] = {
            "rotation_range_deg": rotation_degrees(quaternions),
            "rotation_arc_deg": rotation_arc_degrees(quaternions),
            "return_to_start_deg": rotation_degrees([quaternions[0], quaternions[-1]]),
            "keyframes": len(times),
        }
    check(duration > 0.1, f"GLB {clip['name']} duration is too short")
    return {
        "duration_s": round(duration, 4),
        "rotation_tracks": animation,
        "translation_range_m": movement,
        "translation_travel_m": travel,
    }


def validate_glb(path, wheel_radius_m, *, flat_road=False, live_rear_axle=False):
    gltf, payload = read_glb(path)
    nodes = gltf["nodes"]
    matrices, parents = node_world_matrices(nodes)
    skins = gltf.get("skins", [])
    joint_indices = {index for skin in skins for index in skin["joints"]}
    all_indices = {node.get("name"): index for index, node in enumerate(nodes)}
    joint_names = {nodes[index].get("name") for index in joint_indices}
    missing = REQUIRED_BONES - joint_names
    check(not missing, f"GLB required skin joints missing: {', '.join(sorted(missing))}")
    pivots = {name: matrices[index].translation for name, index in all_indices.items() if name in REQUIRED_BONES}
    dimensions = validate_pivots(pivots, up=1, right=2, right_sign=1, label="GLB")
    assigned_meshes = [node for node in nodes if "skin" in node and "mesh" in node]
    check(bool(assigned_meshes), "GLB has no mesh referencing its skin")
    links = {
        "Body": "Root",
        **{suspension: "Root" for suspension in SUSPENSION},
        **dict(zip(WHEELS, (*STEERING, *SUSPENSION[2:]))),
        **dict(zip(STEERING, SUSPENSION[:2])),
        **{name: "Body" for name in (*ACCESS, *WIPERS, "SteeringWheel")},
    }
    if live_rear_axle:
        links.update({"RearAxle": "Root", "Suspension_RL": "RearAxle", "Suspension_RR": "RearAxle"})
    for child_name, parent_name in links.items():
        child, parent = all_indices.get(child_name), all_indices.get(parent_name)
        check(
            child is not None and parent is not None and parents.get(child) == parent,
            f"GLB {child_name} must inherit {parent_name}",
        )
    clips = {clip["name"]: glb_animation(gltf, payload, clip) for clip in gltf.get("animations", [])}
    for name, bones in CLIP_BONES.items():
        clip = find_clip(name, clips)
        check(clip is not None, f"GLB missing {name} animation")
        if clip is None:
            continue
        for bone in bones:
            track = clip["rotation_tracks"].get(bone, {})
            rotation = track.get("rotation_range_deg", 0)
            minimum = 5 if bone in STEERING else 12
            check(rotation >= minimum, f"GLB {name} must animate {bone} by at least {minimum} degrees")
            if name in {"access", "wipers"}:
                check(track.get("return_to_start_deg", 180) < 0.75, f"GLB {name} does not reset {bone} to its start pose")
    drive = find_clip("drive", clips)
    if drive:
        root_travel = drive["translation_travel_m"].get("Root", 0)
        check(root_travel > 1, "GLB Drive must visibly translate the vehicle")
        for name in WHEELS:
            arc = drive["rotation_tracks"].get(name, {}).get("rotation_arc_deg", 0)
            check(arc > 360, f"GLB Drive {name} does not make a full revolution")
            rolling_distance = math.radians(arc) * wheel_radius_m
            check(
                root_travel > 0 and abs(rolling_distance / root_travel - 1) <= 0.12,
                f"GLB Drive {name} rolling distance {rolling_distance:.3f} m differs from chassis travel {root_travel:.3f} m",
            )
        travel = drive["translation_range_m"]
        if flat_road:
            check(all(travel.get(name, 0) <= 0.001 for name in SUSPENSION),
                  "GLB flat-road Drive must hold unsprung hubs within 1 mm of their rest heights")
            check(drive["rotation_tracks"].get("Body", {}).get("rotation_range_deg", 0) >= .25,
                  "GLB flat-road Drive must animate the sprung body")
        else:
            check(any(travel.get(name, 0) > 0.001 for name in SUSPENSION),
                  "GLB Drive lacks suspension travel above 1 mm")
    images = gltf.get("images", [])
    materials = gltf.get("materials", [])
    maps = Counter()
    for material in materials:
        maps.update(key for key in ("normalTexture", "occlusionTexture", "emissiveTexture") if key in material)
        maps.update(key for key in material.get("pbrMetallicRoughness", {}) if key.endswith("Texture"))
    check(len(images) >= 3, "GLB lacks the embedded PBR texture set")
    check(all("bufferView" in image for image in images), "GLB image dependencies must be embedded")
    check(maps["baseColorTexture"] > 0, "GLB is missing a material base-colour texture")
    check(maps["metallicRoughnessTexture"] > 0, "GLB is missing the metallic/roughness texture")
    check(maps["normalTexture"] > 0, "GLB is missing the normal texture")
    return {
        "size_bytes": path.stat().st_size,
        "bound_mesh_nodes": len(assigned_meshes),
        "mesh_count": len(gltf["meshes"]),
        "materials": len(materials),
        "embedded_images": len(images),
        "material_map_bindings": dict(maps),
        "pivots_m": {name: vector_values(point) for name, point in sorted(pivots.items())},
        "measured_chassis": dimensions,
        "animations": clips,
    }


def belongs_to_vehicle(mesh, rig):
    parent = mesh.parent
    while parent is not None:
        if parent == rig:
            return True
        parent = parent.parent
    return any(mod.type == "ARMATURE" and mod.object == rig for mod in mesh.modifiers)


def mesh_summary(scene, rig, label):
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and belongs_to_vehicle(obj, rig)]
    check(bool(meshes), f"{label} has no vehicle meshes associated with the armature")
    if not meshes:
        return {}
    dependencies = bpy.context.evaluated_depsgraph_get()
    points = []
    triangles = 0
    materials = set()
    weights = Counter()
    for mesh in meshes:
        evaluated = mesh.evaluated_get(dependencies)
        evaluated.data.calc_loop_triangles()
        triangles += len(evaluated.data.loop_triangles)
        materials.update(material for material in evaluated.data.materials if material is not None)
        points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
        binding_names = {group.index: group.name for group in mesh.vertex_groups if group.name in rig.data.bones}
        bad_weights = 0
        for vertex in mesh.data.vertices:
            bindings = [group for group in vertex.groups if group.group in binding_names and group.weight > 0.0001]
            if len(bindings) != 1 or abs(bindings[0].weight - 1.0) > 0.001:
                bad_weights += 1
                continue
            weights[binding_names[bindings[0].group]] += 1
        check(bad_weights == 0, f"{label} {mesh.name} has {bad_weights} vertices without one full rigid weight")
    min_values = [min(point[axis] for point in points) for axis in range(3)]
    max_values = [max(point[axis] for point in points) for axis in range(3)]
    size = [hi - lo for lo, hi in zip(min_values, max_values)]
    check(3.70 < size[0] < 4.22, f"{label} taxi overall length is outside a plausible 3.70–4.22 m")
    check(1.33 < size[1] < 1.85, f"{label} taxi width is outside a plausible 1.33–1.85 m")
    check(1.36 < size[2] < 1.79, f"{label} taxi height is outside a plausible 1.36–1.79 m")
    check(len(materials) >= 5, f"{label} vehicle material assignments are incomplete")
    images = {
        node.image
        for material in materials if material.node_tree is not None
        for node in material.node_tree.nodes
        if node.type == "TEX_IMAGE" and node.image is not None
    }
    unresolved = [
        image.name for image in images
        if image.source == "FILE" and not image.packed_file
        and (not image.filepath or not Path(bpy.path.abspath(image.filepath)).is_file())
    ]
    check(not unresolved, f"{label} unresolved texture sources: {', '.join(sorted(unresolved))}")
    driven_parts = {"Body", "SteeringWheel", *WHEELS, *ACCESS, *WIPERS}
    missing_parts = driven_parts - weights.keys()
    check(not missing_parts, f"{label} bones without visible vertex weights: {', '.join(sorted(missing_parts))}")
    return {
        "meshes": len(meshes),
        "triangles": triangles,
        "bounds_min_m": vector_values(min_values),
        "bounds_max_m": vector_values(max_values),
        "dimensions_m": vector_values(size),
        "materials": sorted(material.name for material in materials),
        "images": sorted(image.name for image in images),
        "rigid_vertices_by_bone": dict(sorted(weights.items())),
    }


def action_ranges(scene, rig, action, names):
    animation = rig.animation_data_create()
    animation.use_nla = False
    animation.action = action
    if not animation.action_slot:
        suitable_slots = [slot for slot in action.slots if slot.target_id_type == "OBJECT"]
        if len(suitable_slots) == 1:
            animation.action_slot = suitable_slots[0]
    start, end = action.frame_range
    samples = min(81, max(9, math.ceil(end - start) + 1))
    rotations = {name: [] for name in names}
    for index in range(samples):
        frame = start + (end - start) * index / (samples - 1)
        scene.frame_set(math.floor(frame), subframe=frame % 1)
        for name in names:
            # The local pose basis excludes inherited chassis and steering movement.
            rotations[name].append(rig.pose.bones[name].matrix_basis.to_quaternion().normalized())
    animation.action = None
    return {name: rotation_degrees(values) for name, values in rotations.items()}


def inspect_blender(label):
    scene = bpy.context.scene
    armatures = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    rigs = sorted(armatures, key=lambda obj: len(REQUIRED_BONES.intersection(obj.data.bones.keys())), reverse=True)
    check(bool(rigs), f"{label} does not contain an armature")
    if not rigs:
        return {}
    rig = rigs[0]
    missing = REQUIRED_BONES - set(rig.data.bones.keys())
    check(not missing, f"{label} is missing bones: {', '.join(sorted(missing))}")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    pivots = {bone.name: rig.matrix_world @ bone.head_local for bone in rig.data.bones}
    measured = validate_pivots(pivots, up=2, right=1, right_sign=-1, label=label)
    geometry = mesh_summary(scene, rig, label)
    rig.data.pose_position = "POSE"
    animation = rig.animation_data
    if animation:
        for track in animation.nla_tracks:
            track.is_solo = False
            track.mute = True
    actions = {action.name: action for action in bpy.data.actions}
    measured_actions = {}
    for name, bones in CLIP_BONES.items():
        action = find_clip(name, actions)
        check(action is not None, f"{label} missing {name} action")
        if action is None:
            continue
        ranges = action_ranges(scene, rig, action, [bone for bone in bones if bone not in missing])
        for bone, rotation in ranges.items():
            minimum = 5 if bone in STEERING else 12
            check(rotation >= minimum, f"{label} {name} only animates {bone} by {rotation:g} degrees")
        measured_actions[action.name] = {"frame_range": vector_values(action.frame_range), "rotation_ranges_deg": ranges}
    return {
        "armature": rig.name,
        "bone_count": len(rig.data.bones),
        "pivots_m": {name: vector_values(point) for name, point in sorted(pivots.items())},
        "measured_chassis": measured,
        "geometry": geometry,
        "actions": measured_actions,
    }


def preview_inventory(asset):
    previews = {}
    for path in sorted((*asset.glob("*.png"), *asset.glob("preview/*.png"))):
        with path.open("rb") as stream:
            header = stream.read(24)
        if header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
            previews[path.relative_to(asset).as_posix()] = list(struct.unpack(">II", header[16:24]))
    check(bool(previews), "No valid preview PNGs in the delivery directory")
    return previews


def validate_asset(asset):
    metadata = asset / "metadata.json"
    source_metadata = json.loads(metadata.read_text(encoding="utf-8")) if metadata.is_file() else {}
    files = source_metadata.get("files", {})
    blend = asset / files.get("blend", "PadminiTaxi.blend")
    glb = asset / files.get("glb", "PadminiTaxi.glb")
    fbx = asset / files.get("fbx", "PadminiTaxi-unreal.fbx")
    REPORT["previews_px"] = preview_inventory(asset)
    REPORT["artifact_sha256"] = {}
    for path in (blend, glb, metadata):
        check(path.is_file() and path.stat().st_size > 0, f"Missing delivery file: {path.name}")
    for path in (blend, glb, fbx, metadata):
        if path.is_file():
            with path.open("rb") as stream:
                REPORT["artifact_sha256"][path.name] = file_digest(stream, "sha256").hexdigest()

    REPORT["metadata_fields"] = sorted(source_metadata)
    if glb.is_file():
        REPORT["glb_file"] = validate_glb(
            glb, source_metadata.get("wheel_radius_m", 0.296),
            flat_road=source_metadata.get("drive_contact") == "rigid_flat_road",
            live_rear_axle=source_metadata.get("parents", {}).get("RearAxle") == "Root",
        )
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        REPORT["glb_blender_round_trip"] = inspect_blender("GLB reimport")
    if blend.is_file():
        bpy.ops.wm.open_mainfile(filepath=str(blend), use_scripts=False)
        check(bpy.context.scene.unit_settings.system == "METRIC", "Native Blender scene should use metric units")
        REPORT["blend_file"] = inspect_blender("Native Blender")
    if fbx.is_file():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        REPORT["fbx_blender_round_trip"] = inspect_blender("FBX reimport")
    else:
        REPORT["observations"].append("No Unreal FBX supplied")


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path, nargs="?", default=DEFAULT_ASSET)
    asset = parser.parse_args(arguments).asset.resolve(strict=True)
    REPORT["blender"] = bpy.app.version_string
    try:
        validate_asset(asset)
    except Exception:
        REPORT["failures"].append(traceback.format_exc())
    REPORT["status"] = "failed" if REPORT["failures"] else "passed"
    report_path = asset / "verification.json"
    report_path.write_text(json.dumps(REPORT, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{REPORT['status'].upper()} {report_path}", flush=True)
    if REPORT["failures"]:
        for failure in REPORT["failures"]:
            print(failure, flush=True)
        raise RuntimeError("Taxi verification failed. See the report for details.")


if __name__ == "__main__":
    main()
