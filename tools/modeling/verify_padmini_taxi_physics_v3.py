"""Measure Padmini rolling, steering and floor contact from the exported GLB.

Run with standard Python, passing one or more GLB paths. Use --enforce-last to
check the final artifact against the low-speed flat-road acceptance tolerances.
"""

import argparse
from bisect import bisect_right
from hashlib import sha256
from itertools import pairwise
import json
import math
from pathlib import Path
import struct


CODES = ("FL", "FR", "RL", "RR")
IDENTITY = (0., 0., 0., 1.)
ZERO = (0., 0., 0.)
X, Y, Z = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
VALUE_TYPES = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}
COMPONENT_TYPES = {5121: ("B", 255), 5123: ("H", 65535), 5125: ("I", 4294967295), 5126: ("f", 1)}


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def scale(vector, factor):
    return tuple(value * factor for value in vector)


def normal(vector):
    return scale(vector, 1 / math.hypot(*vector))


def quaternion_product(a, b):
    a_vector, b_vector = a[:3], b[:3]
    vector = add(add(scale(b_vector, a[3]), scale(a_vector, b[3])), cross(a_vector, b_vector))
    return (*vector, a[3] * b[3] - dot(a_vector, b_vector))


def inverse(quaternion):
    return (*scale(quaternion[:3], -1), quaternion[3])


def rotate(quaternion, vector):
    twice = scale(cross(quaternion[:3], vector), 2)
    return add(add(vector, scale(twice, quaternion[3])), cross(quaternion[:3], twice))


def signed_twist(before, after, axis):
    relative = quaternion_product(inverse(before), after)
    if relative[3] < 0:
        relative = scale(relative, -1)
    return 2 * math.atan2(dot(relative[:3], axis), relative[3])


class GLB:
    def __init__(self, path):
        data = path.read_bytes()
        if struct.unpack_from("<4sII", data) != (b"glTF", 2, len(data)):
            raise ValueError(f"Invalid GLB header for {path}")
        chunks = {}
        cursor = 12
        while cursor < len(data):
            length, kind = struct.unpack_from("<I4s", data, cursor)
            cursor += 8
            chunks[kind] = data[cursor:cursor + length]
            cursor += length
        self.doc, self.payload = json.loads(chunks[b"JSON"]), chunks[b"BIN\0"]
        self.nodes = self.doc.get("nodes", [])
        self.ids = {node.get("name"): index for index, node in enumerate(self.nodes)}
        self.parents = {child: index for index, node in enumerate(self.nodes) for child in node.get("children", [])}
        self.sha = sha256(data).hexdigest()

    def data(self, index):
        accessor = self.doc["accessors"][index]
        view = self.doc["bufferViews"][accessor["bufferView"]]
        kind, divisor = COMPONENT_TYPES[accessor["componentType"]]
        unpack = struct.Struct("<" + kind * VALUE_TYPES[accessor["type"]])
        offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", unpack.size)
        values = [unpack.unpack_from(self.payload, offset + i * stride) for i in range(accessor["count"])]
        if accessor.get("normalized"):
            return [scale(value, 1 / divisor) for value in values]
        return values

    def tracks(self, clip):
        tracks = {}
        for channel in clip["channels"]:
            target = channel["target"]
            sampler = clip["samplers"][channel["sampler"]]
            times = [row[0] for row in self.data(sampler["input"])]
            mode = sampler.get("interpolation", "LINEAR")
            if mode not in {"STEP", "LINEAR"}:
                raise ValueError(f"Unsupported sampler interpolation {mode}")
            tracks[target["node"], target["path"]] = (times, self.data(sampler["output"]), mode)
        return tracks

    def pose(self, tracks, time):
        cache = {}

        def local(node, index, path, rest):
            track = tracks.get((index, path))
            if track is None:
                return node.get(path, rest)
            times, values, mode = track
            left = max(0, bisect_right(times, time) - 1)
            if time <= times[0] or left == len(times) - 1 or mode == "STEP":
                return values[left]
            fraction = (time - times[left]) / (times[left+1] - times[left])
            a, b = values[left], values[left+1]
            if path == "rotation" and dot(a, b) < 0:
                b = scale(b, -1)
            blend = add(scale(a, 1 - fraction), scale(b, fraction))
            return normal(blend) if path == "rotation" else blend

        def world(index):
            if index not in cache:
                node = self.nodes[index]
                if "matrix" in node or any(abs(c - 1) > 1e-5 for c in local(node, index, "scale", (1, 1, 1))):
                    raise ValueError(f"Non-rigid node in wheel chain: {node.get('name')}")
                translation = local(node, index, "translation", ZERO)
                rotation = normal(local(node, index, "rotation", IDENTITY))
                if index in self.parents:
                    origin, frame = world(self.parents[index])
                    translation = add(origin, rotate(frame, translation))
                    rotation = quaternion_product(frame, rotation)
                cache[index] = translation, rotation
            return cache[index]

        return world, local

    def rigid_primitives(self, mesh_name, joint_name, material_labels=()):
        """Return mesh triangles in the named joint's rest coordinate space."""
        node = self.nodes[self.ids[mesh_name]]
        mesh = self.doc["meshes"][node["mesh"]]
        skin = self.doc["skins"][node["skin"]]
        joint_index = skin["joints"].index(self.ids[joint_name])
        bind = self.data(skin["inverseBindMatrices"])[joint_index]
        materials = self.doc["materials"]
        for primitive in mesh["primitives"]:
            material = materials[primitive["material"]].get("name", "").lower()
            if material_labels and not any(label in material for label in material_labels):
                continue
            attrs = primitive["attributes"]
            points = []
            vertex_streams = (self.data(attrs[key]) for key in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            for point, joints, weights in zip(*vertex_streams):
                if sum(weight for joint, weight in zip(joints, weights) if joint == joint_index) < .999:
                    raise ValueError(f"{mesh_name} includes a vertex influenced by another joint")
                points.append(tuple(dot(bind[axis::4], (*point, 1.0)) for axis in range(3)))
            indices = [index[0] for index in self.data(primitive["indices"])] if "indices" in primitive else range(len(points))
            yield points, indices

    def wheel_shape(self, code):
        """Collect actual skinned tire vertices in the spindle's rest coordinate space."""
        name = f"Wheel_{code}"
        tire_points = {point for points, _ in self.rigid_primitives(name + "_Mesh", name, ("tire", "tyre", "tread"))
                       for point in points}
        if not tire_points:
            raise ValueError(f"{name} has no identifiable skinned tire surface")
        return sorted(tire_points)


def floor_height(origin, rotation, up, points):
    local_up = rotate(inverse(rotation), up)
    return dot(origin, up) + min(dot(local_up, point) for point in points)


def wheel_pose(gltf, tracks, time):
    world, local = gltf.pose(tracks, time)
    root_origin, root_rotation = world(gltf.ids["Root"])
    centers = {}
    directions = {}
    wheel_spins = {}
    heights = {}
    for code in CODES:
        wheel = gltf.ids[f"Wheel_{code}"]
        origin, rotation = world(wheel)
        _, support = world(gltf.parents[wheel])
        rest_quaternion = gltf.nodes[wheel].get("rotation", IDENTITY)
        centers[code] = origin
        directions[code] = rotate(quaternion_product(support, rest_quaternion), X)
        wheel_spins[code] = local(gltf.nodes[wheel], wheel, "rotation", IDENTITY)
        heights[code] = origin, rotation
    steering = gltf.ids["SteeringWheel"]
    handwheel = local(gltf.nodes[steering], steering, "rotation", IDENTITY)
    return root_origin, root_rotation, centers, directions, wheel_spins, heights, handwheel


def glass_at(triangles, y, z):
    """Resolve the forward intersection of an X ray with actual exported glass triangles."""
    result = None
    for triangle, bounds, denominator in triangles:
        ymin, ymax, zmin, zmax = bounds
        if not (ymin <= y <= ymax and zmin <= z <= zmax):
            continue
        a, b, c = triangle
        weight_a = ((b[2]-c[2])*(y-c[1]) + (c[1]-b[1])*(z-c[2])) / denominator
        weight_b = ((c[2]-a[2])*(y-c[1]) + (a[1]-c[1])*(z-c[2])) / denominator
        weight_c = 1 - weight_a - weight_b
        if min(weight_a, weight_b, weight_c) >= -1e-7:
            x = weight_a*a[0] + weight_b*b[0] + weight_c*c[0]
            result = x if result is None else max(x, result)
    return result


def windshield_triangles(gltf, tracks, time):
    world, _ = gltf.pose(tracks, time)
    origin, rotation = world(gltf.ids["Body"])
    triangles = []
    for points, indices in gltf.rigid_primitives("Body_Glazing", "Body"):
        coordinates = [add(origin, rotate(rotation, point)) for point in points]
        for i in range(0, len(indices), 3):
            a, b, c = triangle = tuple(coordinates[index] for index in indices[i:i+3])
            if min(a[0], b[0], c[0]) < .2:
                continue
            denominator = (b[2]-c[2])*(a[1]-c[1]) + (c[1]-b[1])*(a[2]-c[2])
            if abs(denominator) > 1e-12:
                bound = (min(a[1], b[1], c[1]), max(a[1], b[1], c[1]),
                         min(a[2], b[2], c[2]), max(a[2], b[2], c[2]))
                triangles.append((triangle, bound, denominator))
    if not triangles:
        raise ValueError("Forward windshield triangles are missing")
    return triangles


def wiper_contact(gltf, clip):
    tracks = gltf.tracks(clip)
    result = {}
    for code in ("L", "R"):
        arm = "Wiper_" + code
        blade = "WiperBlade_" + code
        if blade not in gltf.ids:
            blade = arm
        times = tracks[gltf.ids[arm], "rotation"][0]
        triangles = windshield_triangles(gltf, tracks, times[0])
        points = {point for vertices, _ in gltf.rigid_primitives(blade + "_Mesh", blade, ("rubber", "trim"))
                  for point in vertices}
        if not points:
            raise ValueError(f"{blade} has no identifiable rubber blade surface")
        offsets = []
        outside = 0
        for time in times:
            world, _ = gltf.pose(tracks, time)
            origin, orientation = world(gltf.ids[blade])
            for point in points:
                x, y, z = add(origin, rotate(orientation, point))
                surface = glass_at(triangles, y, z)
                if surface is None:
                    outside += 1
                else:
                    offsets.append(x - surface)
        result[code] = {"frames": len(times), "rubber_surface_vertices": len(points),
                        "outside_windshield_samples": outside,
                        "clearance_min_m": round(min(offsets), 6), "clearance_max_m": round(max(offsets), 6)}
    return result


def audit(path):
    gltf = GLB(path)
    clips = gltf.doc.get("animations", [])
    drive = next((clip for clip in clips if clip["name"].lower() == "drive"), None)
    meshes = gltf.doc.get("meshes", [])
    triangles = sum(gltf.doc["accessors"][primitive.get("indices", primitive["attributes"]["POSITION"])]["count"] // 3
                    for mesh in meshes for primitive in mesh["primitives"] if primitive.get("mode", 4) == 4)
    skins = gltf.doc.get("skins", [])
    result = {"revision": path.parent.name, "file": path.name, "sha256": gltf.sha,
              "mesh_count": len(meshes), "triangle_count": triangles,
              "joint_count": len({joint for skin in skins for joint in skin["joints"]}),
              "clips": [clip["name"] for clip in clips]}
    if drive is None:
        result["status"] = "static asset: no driving motion"
        return result

    tracks = gltf.tracks(drive)
    track_times = tracks[gltf.ids["Root"], "translation"][0]
    start, end = track_times[0], track_times[-1]
    times = [start + (end - start) * n / round((end - start) * 30) for n in range(round((end - start) * 30) + 1)]
    tires = {code: gltf.wheel_shape(code) for code in CODES}
    radii = {code: max(math.hypot(x, z) for x, _, z in tires[code]) for code in CODES}
    poses = [wheel_pose(gltf, tracks, time) for time in times]
    up = rotate(poses[0][1], Z)
    floor = min(floor_height(*poses[0][5][code], up, tires[code]) for code in CODES)
    wheelbase = abs(dot(subtract(poses[0][2]["FL"], poses[0][2]["RL"]), rotate(poses[0][1], X)))
    lateral_offsets = {code: dot(subtract(poses[0][2][code], scale(add(poses[0][2]["RL"], poses[0][2]["RR"]), .5)),
                                rotate(poses[0][1], Y)) for code in CODES}
    stats = {code: {"max_lateral_m_s": 0., "max_roll_error_m_s": 0., "roll_error_absolute_m": 0.,
                    "path_forward_m": 0., "signed_roll_m": 0., "floor_min_m": float("inf"),
                    "floor_max_m": -float("inf")} for code in CODES}
    for pose in poses:
        for code in CODES:
            offset = floor_height(*pose[5][code], up, tires[code]) - floor
            stats[code]["floor_min_m"] = min(stats[code]["floor_min_m"], offset)
            stats[code]["floor_max_m"] = max(stats[code]["floor_max_m"], offset)

    root_path = 0.0
    max_steer_error = max_steer_split = 0.0
    speed_samples = []
    steering_low = steering_high = 0.0
    handwheel_rotation = 0.0
    handwheel_evaluated = handwheel_wrong_sign = 0
    for (before, after), (t0, t1) in zip(pairwise(poses), pairwise(times)):
        dt = t1 - t0
        forward = normal(add(rotate(before[1], X), rotate(after[1], X)))
        left = cross(up, forward)
        yaw = signed_twist(before[1], after[1], Z)
        rear_steps = [subtract(after[2][code], before[2][code]) for code in ("RL", "RR")]
        rear_motion = dot(scale(add(*rear_steps), .5), forward)
        curvature = yaw / rear_motion if abs(rear_motion / dt) > .30 else None
        speed_samples.append(rear_motion / dt)
        root_path += math.dist(before[0], after[0])
        front_angles = []
        for code in CODES:
            wheel_forward = normal(add(before[3][code], after[3][code]))
            wheel_left = cross(up, wheel_forward)
            wheel_motion = subtract(after[2][code], before[2][code])
            wheel_forward_displacement = dot(wheel_motion, wheel_forward)
            rolling_arc = signed_twist(before[4][code], after[4][code], Y) * radii[code]
            error = abs(rolling_arc - wheel_forward_displacement)
            values = stats[code]
            values["max_lateral_m_s"] = max(values["max_lateral_m_s"], abs(dot(wheel_motion, wheel_left)) / dt)
            values["max_roll_error_m_s"] = max(values["max_roll_error_m_s"], error / dt)
            values["roll_error_absolute_m"] += error
            values["path_forward_m"] += wheel_forward_displacement
            values["signed_roll_m"] += rolling_arc

            if code[0] == "F":
                steer = math.atan2(dot(wheel_forward, left), dot(wheel_forward, forward))
                front_angles.append(steer)
                if curvature is not None:
                    expected = math.atan2(wheelbase * curvature, 1 - lateral_offsets[code] * curvature)
                    max_steer_error = max(max_steer_error, abs(steer - expected))
        max_steer_split = max(max_steer_split, abs(front_angles[0] - front_angles[1]))
        mean_steering = sum(front_angles) / 2
        steering_low, steering_high = min(steering_low, mean_steering), max(steering_high, mean_steering)
        handwheel_rotation += signed_twist(before[6], after[6], normal((.958, 0, -.286)))
        if abs(mean_steering) > math.radians(4):
            handwheel_evaluated += 1
            handwheel_wrong_sign += int(handwheel_rotation * mean_steering > 0)

    result.update({"duration_s": round(end - start, 6), "samples": len(times), "root_path_m": round(root_path, 6),
                   "peak_rear_speed_m_s": round(max(map(abs, speed_samples)), 6),
                   "start_and_end_rear_speed_m_s": [round(speed, 6) for speed in (speed_samples[0], speed_samples[-1])],
                   "floor_rest_plane_m": round(floor, 6),
                   "wheelbase_m": round(wheelbase, 6), "max_front_angle_split_deg": round(math.degrees(max_steer_split), 6),
                   "max_ackermann_error_deg_above_0_30_m_s": round(math.degrees(max_steer_error), 6),
                   "mean_front_steer_extrema_deg": [round(math.degrees(a), 6) for a in (steering_low, steering_high)],
                   "handwheel_direction_frames_evaluated": handwheel_evaluated,
                   "handwheel_direction_frames_wrong": handwheel_wrong_sign,
                   "wheels": {code: {key: round(v, 6) for key, v in {**stats[code], "radius_m": radii[code],
                                                                        "tire_shape_points": len(tires[code])}.items()}
                              for code in CODES}})
    wipers = next((clip for clip in clips if clip["name"].lower() == "wipers"), None)
    if wipers:
        result["wiper_surface_clearance"] = wiper_contact(gltf, wipers)
    return result


def acceptance(report):
    failures = []
    if "wheels" not in report:
        return ["Drive clip is missing"]
    lo, hi = report["mean_front_steer_extrema_deg"]
    if not (lo < -10 and hi > 10):
        failures.append("Drive must visibly steer left and right")
    if report["max_ackermann_error_deg_above_0_30_m_s"] > 1.0:
        failures.append("Front steering departs from the rear-axle path by more than 1 degree")
    if report["handwheel_direction_frames_wrong"]:
        failures.append("Driver handwheel reverses the road-wheel steering direction")
    if max(map(abs, report["start_and_end_rear_speed_m_s"])) > .02:
        failures.append("Drive does not start and end stopped")
    if abs(report["floor_rest_plane_m"]) > .0025:
        failures.append("The resting tire plane differs from the scene ground datum by over 2.5 mm")
    for code, wheel in report["wheels"].items():
        if wheel["max_lateral_m_s"] > .035:
            failures.append(f"{code} lateral scrub exceeds 0.035 m/s")
        if wheel["roll_error_absolute_m"] > .018 or wheel["signed_roll_m"] <= 0:
            failures.append(f"{code} signed roll does not match wheel travel")
        if max(abs(wheel["floor_min_m"]), abs(wheel["floor_max_m"])) > .0025:
            failures.append(f"{code} shape drifts more than 2.5 mm from the flat road")
    if "wiper_surface_clearance" in report:
        for code, wiper in report["wiper_surface_clearance"].items():
            if wiper["outside_windshield_samples"]:
                failures.append(f"Wiper {code} sweeps outside the windshield")
            if wiper["clearance_min_m"] < -.002 or wiper["clearance_max_m"] > .012:
                failures.append(f"Wiper {code} loses glass clearance within the admissible band")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--enforce-last", action="store_true")
    args = parser.parse_args()
    reports = [audit(path) for path in args.paths]
    report = {"scope": "Exported low-speed kinematics and shape contact against the rest road plane. This is not a road-force or suspension simulation.",
              "assets": reports, "final_failures": acceptance(reports[-1]) if args.enforce_last else []}
    formatted = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(formatted, encoding="utf-8")
    print(formatted, end="")
    return int(bool(report["final_failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
