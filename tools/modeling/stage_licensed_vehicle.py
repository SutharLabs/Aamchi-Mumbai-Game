"""Build offline, pivot-local game vehicle exchanges from pinned CC BY GLBs.

Run in Blender 5.3 with --factory-startup --disable-autoexec --python, then
pass --intake, --output and one or more vehicle profile IDs after "--".
"""
import argparse
from collections import defaultdict
from hashlib import file_digest
import json
import math
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import bmesh
import bpy
from mathutils import Matrix, Vector


AXES = {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"}
MAX_GLB_BYTES = 160 * 1024 * 1024
CAR_WHEELS = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
TWO_WHEELS = ("FrontWheel", "RearWheel")
THREE_WHEELS = ("FrontWheel", "RearLeftWheel", "RearRightWheel")
KNOWN_PARTS = {*CAR_WHEELS, *TWO_WHEELS, "Fork"}
CC_BY_4 = "https://creativecommons.org/licenses/by/4.0/"


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_json(path, limit):
    if path.stat().st_size > limit:
        raise ValueError(f"JSON exceeds the expected size: {path.name}")
    return json.loads(path.read_bytes())


def validate_glb(path):
    size = path.stat().st_size
    if size < 20 or size > MAX_GLB_BYTES:
        raise ValueError(f"GLB size is outside the supported range: {path.name}")
    with path.open("rb") as stream:
        magic, version, total, length, kind = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, total, kind) != (b"glTF", 2, size, b"JSON") or length > min(size - 20, 16_000_000):
            raise ValueError(f"Invalid glTF 2.0 header: {path.name}")
        doc = json.loads(stream.read(length))
    if doc.get("asset", {}).get("version") != "2.0":
        raise ValueError(f"Unrecognized glTF version: {path.name}")
    if any("uri" in item for key in ("buffers", "images") for item in doc.get(key, [])):
        raise ValueError(f"External buffers and images are unsupported: {path.name}")
    if doc.get("skins") or doc.get("animations"):
        raise ValueError(f"Source deformation/animations need a separate authored conversion: {path.name}")
    return doc


def source_file(root, record, expected):
    path = (root / Path(record["file"])).resolve(strict=True)
    license_url = record["licenseUrl"].replace("http://", "https://", 1)
    if not path.is_relative_to(root) or path.suffix.lower() != ".glb" or license_url != CC_BY_4:
        raise ValueError("Expected a self-contained CC BY 4.0 source inside the intake")
    if not re.fullmatch("[a-f0-9]{64}", expected) or record["sha256"] != expected or sha256(path) != expected:
        raise ValueError(f"Source SHA-256 mismatch: {path.name}")
    validate_glb(path)
    return path


def components(mesh):
    """Return the minimum vertex index of each original connected component."""
    parents = list(range(len(mesh.vertices)))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for edge in mesh.edges:
        left, right = (root(index) for index in edge.vertices)
        if left != right:
            parents[max(left, right)] = min(left, right)
    return [root(index) for index in range(len(parents))]


def component_half(obj, labels, axis, threshold, side):
    """Split an authored part set only across an empty plane between islands."""
    axis = "XYZ".index(axis)
    if side not in ("lower", "upper") or not math.isfinite(threshold):
        raise ValueError(f"Invalid component partition plane: {obj.name}")
    sides = {}
    for vertex, label in zip(obj.data.vertices, labels):
        position = (obj.matrix_world @ vertex.co)[axis]
        if abs(position - threshold) < 1e-6:
            raise ValueError(f"Component touches the partition plane: {obj.name}")
        upper = position > threshold
        if sides.setdefault(label, upper) != upper:
            raise ValueError(f"Component crosses the partition plane: {obj.name}")
    return [index for index, upper in sides.items() if upper == (side == "upper")]


def geometry_bounds(meshes):
    low = Vector((math.inf, math.inf, math.inf))
    high = Vector((-math.inf, -math.inf, -math.inf))
    for mesh, transform in meshes:
        for vertex in mesh.vertices:
            point = transform @ vertex.co
            if not all(math.isfinite(value) for value in point):
                raise ValueError(f"Non-finite vertex: {mesh.name}")
            for axis in range(3):
                low[axis] = min(low[axis], point[axis])
                high[axis] = max(high[axis], point[axis])
    if not math.isfinite(low.x):
        raise ValueError("Mesh has no vertices")
    return low, high


def extract_mesh(obj, labels=None, allowed=None, keep=True):
    mesh = obj.data.copy()
    if labels is None:
        return mesh
    editor = bmesh.new()
    try:
        editor.from_mesh(mesh)
        editor.verts.ensure_lookup_table()
        discard = [vert for vert in editor.verts if (labels[vert.index] in allowed) != keep]
        bmesh.ops.delete(editor, geom=discard, context="VERTS")
        editor.to_mesh(mesh)
    finally:
        editor.free()
    mesh.update()
    return mesh


def split_source(objects, parts, omissions):
    by_name = {obj.name: obj for obj in objects}
    if set(omissions) - set(by_name) or set(parts) - KNOWN_PARTS:
        raise ValueError("Unknown omit object or part")
    whole = set(omissions)
    partial = defaultdict(set)
    labels = {}
    result = defaultdict(list)
    for part, selection in parts.items():
        for name in selection.get("objects", []):
            if name in whole or name in partial or name not in by_name:
                raise ValueError(f"Missing or repeated source object: {name}")
            obj = by_name[name]
            result[part].append((extract_mesh(obj), obj.matrix_world.copy()))
            whole.add(name)
        selected_components = dict(selection.get("components", {}))
        for name, plane in selection.get("component_halves", {}).items():
            if name not in by_name or name in selected_components:
                raise ValueError(f"Missing or repeated component plane: {name}")
            if name not in labels:
                labels[name] = components(by_name[name].data)
            selected_components[name] = component_half(by_name[name], labels[name], *plane)
        for name, ids in selected_components.items():
            if name in whole or name not in by_name or len(ids) != len(set(ids)) or partial[name].intersection(ids):
                raise ValueError(f"Invalid component selection: {name}")
            obj = by_name[name]
            if name not in labels:
                labels[name] = components(obj.data)
            if not set(ids).issubset(labels[name]):
                raise ValueError(f"Unknown connected component: {name}")
            result[part].append((extract_mesh(obj, labels[name], set(ids)), obj.matrix_world.copy()))
            partial[name].update(ids)
        if not result[part] or any(not len(mesh.polygons) for mesh, _ in result[part]):
            raise ValueError(f"No complete faces in {part}")
    for obj in objects:
        if obj.name not in whole:
            ids = partial.get(obj.name)
            mesh = extract_mesh(obj, labels.get(obj.name), ids, keep=False)
            if len(mesh.polygons):
                result["Body"].append((mesh, obj.matrix_world.copy()))
            else:
                bpy.data.meshes.remove(mesh)
    return result


def center(box):
    return (box[0] + box[1]) / 2


def mean(points):
    return sum(points, Vector((0, 0, 0))) / len(points)


def xyz(vector):
    return [round(value, 6) for value in vector]


def gltf(vector):
    return xyz(Vector((vector.x, vector.z, -vector.y)))


def unreal_cm(vector):
    return xyz(Vector((vector.x, -vector.y, vector.z)) * 100.0)


def part_names(partitions):
    present = {name for name in partitions if name.endswith("Wheel")}
    for wheel_set in (CAR_WHEELS, TWO_WHEELS, THREE_WHEELS):
        if present == set(wheel_set):
            return wheel_set
    if present:
        raise ValueError("Incomplete wheel set")
    return ()


def normalization(profile, partitions, wheels):
    all_geometry = [pair for partition in partitions.values() for pair in partition]
    part_bounds = {name: geometry_bounds(partitions[name]) for name in wheels}
    if wheels:
        front = mean([center(part_bounds[name]) for name in wheels if name.startswith("Front")])
        rear = mean([center(part_bounds[name]) for name in wheels if name.startswith("Rear")])
        forward = front - rear
        forward.z = 0
        axle_center = (front + rear) / 2
        wheel_bounds = [part_bounds[name] for name in wheels]
        axle_center.z = min(low.z for low, _ in wheel_bounds)
        if profile.get("level_contacts"):
            front_contact = min(part_bounds[name][0].z for name in wheels if name.startswith("Front"))
            rear_contact = min(part_bounds[name][0].z for name in wheels if name.startswith("Rear"))
            forward.z = front_contact - rear_contact
    else:
        low, high = geometry_bounds(all_geometry)
        axle_center = center((low, high))
        axle_center.z = low.z
        forward = Vector({"X": (1, 0, 0), "-X": (-1, 0, 0), "Y": (0, 1, 0), "-Y": (0, -1, 0)}[profile["forward"]])
    distance = forward.length
    if distance < 1e-7:
        raise ValueError("Front and rear axles coincide")
    forward /= distance
    lateral = Vector((0, 0, 1)).cross(forward).normalized()
    up = forward.cross(lateral)
    origin_rotation = Matrix((forward, lateral, up)).to_4x4()
    if wheels and profile.get("level_contacts"):
        low, _ = geometry_bounds([(mesh, origin_rotation @ world) for name in wheels for mesh, world in partitions[name]])
        axle_center += up * (low.z - (origin_rotation @ axle_center).z)
    oriented = [(mesh, origin_rotation @ transform) for mesh, transform in all_geometry]
    low, high = geometry_bounds(oriented)
    expected_length = float(profile["length_m"])
    if not 1.1 <= expected_length <= 6 or high.x - low.x <= 1e-5:
        raise ValueError("Implausible vehicle length")
    scale = expected_length / (high.x - low.x)
    wheelbase = distance * scale if wheels else None
    expected_base = profile.get("wheelbase_m")
    if expected_base and wheelbase and abs(wheelbase - expected_base) > expected_base * 0.15:
        raise ValueError("Measured wheelbase disagrees with the profile")
    return Matrix.Scale(scale, 4) @ origin_rotation @ Matrix.Translation(-axle_center), wheelbase


def export_glb(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True,
        export_yup=True, export_cameras=False, export_lights=False, export_animations=False,
    )
    doc = validate_glb(path)
    geom = doc.get("meshes", [])
    if len(geom) != sum(obj.type == "MESH" for obj in objects):
        raise ValueError(f"Unexpected glTF mesh count: {path.name}")
    return {"file": path.name, "sha256": sha256(path), "bytes": path.stat().st_size}


def combine_part(part, pairs, normal, pivot):
    bpy.ops.object.select_all(action="DESELECT")
    result = []
    for index, (mesh, world) in enumerate(pairs):
        mesh.transform(Matrix.Translation(-pivot) @ normal @ world)
        obj = bpy.data.objects.new(f"{part}_Mesh_{index+1:02}", mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.select_set(True)
        result.append(obj)
    joined = result[0]
    bpy.context.view_layer.objects.active = joined
    if len(result) > 1:
        bpy.ops.object.join()
    joined.name = f"{part}_Mesh"
    joined.data.name = part
    joined.data.calc_loop_triangles()
    return joined


def reduce_part(obj, face_limit):
    starting_count = len(obj.data.loop_triangles)
    if not isinstance(face_limit, int) or face_limit < 200:
        raise ValueError(f"Invalid face limit: {obj.name}")
    if starting_count <= face_limit:
        return
    frame = [(obj.data, Matrix.Identity(4))]
    old_low, old_high = geometry_bounds(frame)
    bpy.context.view_layer.objects.active = obj
    reducer = obj.modifiers.new(name="Profile triangle limit", type="DECIMATE")
    reducer.ratio = face_limit / starting_count
    reducer.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=reducer.name)
    obj.data.calc_loop_triangles()
    new_low, new_high = geometry_bounds([(obj.data, Matrix.Identity(4))])
    if len(obj.data.loop_triangles) > face_limit + 4 or max((new_low - old_low).length, (new_high - old_high).length) > 0.012:
        raise ValueError(f"Decimation missed the part or bounds target: {obj.name}")


def paint_untextured_surfaces(colors):
    def linear(value):
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    for name, rgb in colors.items():
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", rgb):
            raise ValueError(f"Invalid paint color: {name}")
        material = bpy.data.materials[name]
        shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        socket = shader.inputs["Base Color"]
        if socket.is_linked:
            raise ValueError(f"Paint override would replace a linked input: {name}")
        color = tuple(linear(int(rgb[i:i+2], 16) / 255) for i in (1, 3, 5))
        socket.default_value = (*color, socket.default_value[3])
        material.diffuse_color = socket.default_value


def relocate_body_controls(objects, records):
    if not records:
        return
    by_name = {obj.name: obj for obj in objects}
    for name, change in records.items():
        obj = by_name[name]
        shift = Vector(change["source_offset"])
        if len(shift) != 3 or not all(math.isfinite(value) for value in shift):
            raise ValueError(f"Invalid controls offset: {name}")
        obj.data = obj.data.copy()
        local_shift = obj.matrix_world.to_3x3().inverted() @ shift
        if "islands" in change:
            labels = components(obj.data)
            ids = set(change["islands"])
            if not ids or not ids.issubset(labels):
                raise ValueError(f"Unknown joint control islands: {name}")
            for vertex, label in zip(obj.data.vertices, labels):
                if label in ids:
                    vertex.co += local_shift
        else:
            obj.data.transform(Matrix.Translation(local_shift))
        obj.data.update()


def empty(name, point, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = point
    return obj


def convert(profile, record, intake, destination):
    path = source_file(intake, record, profile["source_sha256"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    bpy.context.view_layer.update()
    imported = tuple(bpy.context.scene.objects)
    source_meshes = [obj for obj in imported if obj.type == "MESH"]
    colors = profile.get("untextured_paint_srgb", {})
    paint_untextured_surfaces(colors)
    relocate_body_controls(source_meshes, profile.get("body_control_relocations", {}))
    partitions = split_source(source_meshes, profile.get("parts", {}), profile.get("omit", []))
    wheels = part_names(partitions)
    normal, wheelbase = normalization(profile, partitions, wheels)
    body_width = None
    if exclusions := profile.get("body_envelope_ignore"):
        if set(exclusions) - {obj.name for obj in source_meshes}:
            raise ValueError("Unknown attachment in the body envelope check")
        omitted = {*exclusions, *profile.get("omit", [])}
        lower, upper = geometry_bounds([(obj.data, normal @ obj.matrix_world) for obj in source_meshes if obj.name not in omitted])
        body_width = upper.y - lower.y
    if target_width := profile.get("target_body_width_m"):
        if body_width is None or not 0.6 <= target_width <= 2.5 or not 0.6 <= target_width / body_width <= 1.4:
            raise ValueError("Implausible measured body width adjustment")
        normal = Matrix.Diagonal((1, target_width / body_width, 1, 1)) @ normal
        body_width = target_width
    pivots = {"Body": Vector((0, 0, 0))}
    if "Fork" in partitions:
        pivots["Fork"] = normal @ Vector(profile["fork_pivot"])
    for part in wheels:
        low, high = geometry_bounds([(mesh, normal @ transform) for mesh, transform in partitions[part]])
        pivots[part] = center((low, high))
        if low.z > 0.065 or high.y - low.y > (high.z - low.z) * 0.85:
            raise ValueError(f"Implausible contact or wheel width: {part}")
        if not 0.14 <= (high.z - low.z) / 2 <= 0.60:
            raise ValueError(f"Implausible radius: {part}")
        ratio = (high.x - low.x) / (high.z - low.z)
        if not 0.82 <= ratio <= 1.22:
            raise ValueError(f"Wheel outline is not round in the vehicle frame: {part}")
        if part.endswith("LeftWheel") and pivots[part].y < 0 or part.endswith("RightWheel") and pivots[part].y > 0:
            raise ValueError(f"Wheel is on the opposite side in the vehicle frame: {part}")
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    groups = {part: combine_part(part, pairs, normal, pivots[part]) for part, pairs in partitions.items()}
    for part, face_limit in profile.get("triangle_limits", {}).items():
        reduce_part(groups[part], face_limit)
    bounds = geometry_bounds([(obj.data, Matrix.Translation(pivots[part])) for part, obj in groups.items()])
    parents = {
        part: ("Fork" if part == "FrontWheel" and "Fork" in groups else "Body")
        for part in groups if part != "Body"
    }
    staged = {}
    for part, mesh in groups.items():
        info = export_glb(destination / f"{part}.glb", [mesh])
        info.update(
            triangles=len(mesh.data.loop_triangles),
            pivot_gltf_m=gltf(pivots[part]), pivot_unreal_cm=unreal_cm(pivots[part]),
            parent=parents.get(part),
        )
        if part in wheels:
            low, high = geometry_bounds([(mesh.data, Matrix.Identity(4))])
            info["radius_m"] = round((high.z - low.z) / 2, 6)
            info["roll_axis_gltf"] = [0, 0, 1]
        staged[part] = info
    nodes = {}
    ordered = [name for name in ("Body", "Fork", *wheels) if name in groups]
    for part in ordered:
        parent_part = parents.get(part)
        location = pivots[part] if not parent_part else pivots[part] - pivots[parent_part]
        nodes[part] = empty(part, location, nodes.get(parent_part))
        groups[part].parent = nodes[part]
    assembly = export_glb(destination / "Vehicle.glb", [*nodes.values(), *groups.values()])
    url = urlsplit(record["source"])
    source_url = f"https://sketchfab.com{url.path}"
    if url.hostname not in ("sketchfab.com", "www.sketchfab.com") or not re.fullmatch(r"/3d-models/[a-z0-9-]+", url.path):
        raise ValueError("Unrecognized public source listing URL")
    rig_ready = bool(wheels) and (len(wheels) == 4 or "Fork" in groups)
    result = {
        "schema": 1, "id": profile["id"], "status": "rig_ready" if rig_ready else "parked_only",
        "axes_gltf": AXES, "source_uid": record["uid"], "source": source_url,
        "creator": record["creator"], "license": "CC BY 4.0", "license_url": CC_BY_4,
        "source_sha256": record["sha256"], "bounds_m": {"min": gltf(bounds[0]), "max": gltf(bounds[1])},
        "dimensions_m": {"length": round(bounds[1].x - bounds[0].x, 6),
                         "width": round(bounds[1].y - bounds[0].y, 6),
                         "height": round(bounds[1].z - bounds[0].z, 6)},
        "wheelbase_m": round(wheelbase, 6) if wheelbase is not None else None,
        "assembly": assembly, "parts": staged, "notes": profile.get("notes", []),
    }
    result["bounds_m"]["min"][2], result["bounds_m"]["max"][2] = (
        result["bounds_m"]["max"][2], result["bounds_m"]["min"][2],
    )
    if "Fork" in groups:
        direction = normal.to_3x3() @ Vector(profile["fork_axis"])
        if direction.z <= 0 or direction.length < 1e-7:
            raise ValueError("Invalid upward steering axis")
        result["steering_axis_gltf"] = gltf(direction.normalized())
        result["steering_axis_unreal"] = xyz(Vector((direction.x, -direction.y, direction.z)).normalized())
    if body_width is not None:
        result["dimensions_m"]["body_width"] = round(body_width, 6)
    if colors:
        result["untextured_paint_srgb"] = colors
    if driver_hip := profile.get("driver_hip_source"):
        result["driver_hip_unreal_cm"] = unreal_cm(normal @ Vector(driver_hip))
    (destination / "vehicle.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, default=Path(__file__).with_name("licensed_vehicle_profiles.json"))
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    intake = args.intake.resolve(strict=True)
    records = read_json(intake / "DOWNLOADS.json", 2_000_000)
    records = {row["uid"]: row for row in records}
    profiles = {row["id"]: row for row in read_json(args.profiles, 1_000_000)}
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for key in args.ids:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) or key not in profiles:
            raise ValueError(f"Unknown vehicle profile: {key}")
        profile = profiles[key]
        output = root / key
        if output.exists():
            raise FileExistsError(f"Use a new output root to compare another revision: {output}")
        with TemporaryDirectory(prefix="vehicle-", dir=root) as temp:
            staged = Path(temp) / key
            staged.mkdir()
            result = convert(profile, records[profile["uid"]], intake, staged)
            staged.rename(output)
        print(f"{key}: {result['status']} {result['dimensions_m']} {len(result['parts'])} parts", flush=True)


if __name__ == "__main__":
    main()
