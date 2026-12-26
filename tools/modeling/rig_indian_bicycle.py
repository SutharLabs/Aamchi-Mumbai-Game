"""Split the pinned Utility Roadster exchange into rigid, pivot-local parts.

Run in Blender 5.3 in background mode. Pass the unmodified donor exchange
directory and a fresh output directory after "--".
"""

import argparse
import json
from math import atan2, hypot, radians
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bicycle_road_profile import build_bicycle_road_profile
from rework_yamaha_rx100 import imported_mesh, join_into, label_islands
from stage_licensed_vehicle import export_glb, extract_mesh, gltf, sha256, unreal_cm


SOURCE_BODY = "5211fe5d53739cd45bd7ea4e6d2dd4f992955989a9dca612471f454715110c9f"
FORK_PIVOT = Vector((0.308, 0.0008, 0.855))
STEERING_AXIS = Vector((-0.061, 0.0, 0.149)).normalized()
CRANK_PIVOT = Vector((-0.10335, 0.0, 0.33055))
RIDER_HIP = Vector((-0.270, 0.0, 0.909))
RIGHT_GRIP = Vector((0.19156, -0.25121, 0.98672))
RIGHT_GRIP_INWARD = Vector((0.89329, 0.44819, 0.03414)).normalized()
REAR_BRAKE_HOUSING = 40113

# Each ID denotes the first face of a complete, visually inspected island
# after grouping coincident positions. The input hash freezes those IDs.
FORK = {
    5695, 6047, 6090, 6369, 6415, 6515, 7331, 7603, 7610, 7629, 7821, 7839,
    7881, 7896, 8267, 8273, 8280, 8928, 9170,
    17002, 17012, 17013, 17444, 17454, 17455, 17492, 17508, 17509, 17534,
    17578, 17579, 17604, 17624, 17668, 17688, 17704, 17720, 17740, 17784,
    17804, 17848, 17890, 17964, 18072, 18180, 18196, 18328, 18345, 18382,
    18398, 18514, 18522, 18539, 20586, 20602, 20619, 20656, 20672, 20688,
    20820, 20837, 20874, 20890, 20906, 21038, 21055, 21092, 21108, 21124,
    21256, 21273, 21310, 21326, 21333, 21352, 21544, 21562, 21604, 21712,
    21728, 21745, 21782, 21798, 21814, 21831, 21868, 21884, 26024, 26041,
    26078, 26095, 26642, 26652, 27362, 27774, 27776, 27845, 27878, 27927,
    28139, 28147, 28255, 28463, 28473, 31532, 31534, 31603, 31636, 31685,
    32262, 38349, 39537, 39921,
}
CRANK_ARMS = {"PedalLeft": 32898, "PedalRight": 33510}
CRANK = {*CRANK_ARMS.values(), 7091, 7135, 7179, 7223, 33220, 33241, 34123, 35864}
PEDALS = {
    "PedalLeft": {
        24124, 24419, 24994, 25101, 25205, 25221, 25534, 25766, 25775,
        25808, 25852, 25868, 25912, 25928, 25944, 25960, 25976,
    },
    "PedalRight": {
        15134, 15429, 16004, 16111, 16215, 16231, 16544, 16776, 16785,
        16818, 16862, 16878, 16922, 16938, 16954, 16970, 16986,
    },
}
PEDAL_AXLES = {"PedalLeft": 24124, "PedalRight": 15134}
SPOKE_REFLECTORS = {"FrontWheel": 7503, "RearWheel": 22350}
PARENTS = {
    "Body": None, "Fork": "Body", "FrontWheel": "Fork", "RearWheel": "Body",
    "Crank": "Body", "PedalLeft": "Crank", "PedalRight": "Crank",
}


def imported_position(part):
    x, height, right = part["pivot_gltf_m"]
    return Vector((x, -right, height))


def partition(source, labels, indices, name, keep=True):
    data = extract_mesh(source, labels, indices, keep=keep)
    part = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(part)
    return part


def midpoint(positions):
    return Vector(tuple((min(p[i] for p in positions) + max(p[i] for p in positions)) * 0.5
                        for i in range(3)))


def fit_pedals(source, labels):
    groups = {name: [v for v, label in zip(source.data.vertices, labels) if label in islands]
              for name, islands in PEDALS.items()}
    raw = {name: midpoint([v.co for v, label in zip(source.data.vertices, labels) if label == axle])
           for name, axle in PEDAL_AXLES.items()}
    right = raw["PedalRight"] - CRANK_PIVOT
    left = raw["PedalLeft"] - CRANK_PIVOT
    span = (abs(right.y) + abs(left.y)) * 0.5
    radius = (hypot(right.x, right.z) + hypot(left.x, left.z)) * 0.5
    direction = Vector((right.x - left.x, 0, right.z - left.z)).normalized()
    positions = {
        "PedalRight": CRANK_PIVOT + radius * direction + Vector((0, -span, 0)),
        "PedalLeft": CRANK_PIVOT - radius * direction + Vector((0, span, 0)),
    }
    top_heights = {}
    for name, vertices in groups.items():
        # The donor cages are modeled at different pitch angles. Level their
        # bearing surfaces about their spindle, then match the opposed cranks.
        points = list({tuple(v.co - raw[name]) for v in vertices})
        center = Vector(tuple(sum(p[i] for p in points) / len(points) for i in range(3)))
        xx = sum((p[0] - center.x) ** 2 for p in points)
        zz = sum((p[2] - center.z) ** 2 for p in points)
        xz = sum((p[0] - center.x) * (p[2] - center.z) for p in points)
        leveling = Matrix.Rotation(0.5 * atan2(2.0 * xz, xx - zz), 3, "Y")
        for vertex in vertices:
            vertex.co = positions[name] + leveling @ (vertex.co - raw[name])
        top_heights[name] = max(v.co.z for v in vertices) - positions[name].z
        offset = positions[name] - raw[name]
        arm = raw[name] - CRANK_PIVOT
        arm.y = 0
        for vertex, label in zip(source.data.vertices, labels):
            if label == CRANK_ARMS[name]:
                blend = max(0.0, min(1.0, (vertex.co - CRANK_PIVOT).dot(arm) / arm.length_squared))
                vertex.co += blend * offset
    if max(top_heights.values()) - min(top_heights.values()) > 0.003:
        raise ValueError(f"Pedal platform heights differ: {top_heights}")
    return positions, radius, min(top_heights.values())


def split_brake_housing(source, labels, body, fork):
    # Keep the rear run on the frame and bring the upper run onto the bars.
    # Both halves meet on the steering axis under the head tube's upper edge.
    height = 0.795
    axis_center = FORK_PIVOT + STEERING_AXIS * ((height - FORK_PIVOT.z) / STEERING_AXIS.z)
    original_center = Vector((0.361, -0.0061, height))
    for name, destination, upper in (("Rear housing frame run", body, False),
                                     ("Rear housing handlebar run", fork, True)):
        cable = partition(source, labels, {REAR_BRAKE_HOUSING}, name)
        edit = bmesh.new()
        try:
            edit.from_mesh(cable.data)
            bmesh.ops.bisect_plane(edit, geom=[*edit.verts, *edit.edges, *edit.faces],
                                   dist=1e-6, plane_co=(0, 0, height), plane_no=(0, 0, 1),
                                   clear_inner=upper, clear_outer=not upper)
            for vertex in edit.verts:
                blend = max(0.0, 1.0 - abs(vertex.co.z - height) / 0.036)
                vertex.co += (axis_center - original_center) * blend
            edit.to_mesh(cable.data)
        finally:
            edit.free()
        if not cable.data.polygons:
            raise ValueError("The two rear-brake cable runs were not separated.")
        join_into(destination, [cable])


def preserve_materials(wheels, body_materials):
    for wheel in wheels:
        for index, material in enumerate(wheel.data.materials):
            key = material.name.split(".", 1)[0]
            wheel.data.materials[index] = body_materials.setdefault(key, material)


def check_sweep(parts, pivots, pedal_radius, output):
    roll_axis = Vector((0, 1, 0))
    min_ground = 100.0
    platform_drop = min(vertex.co.z for name in PEDALS for vertex in parts[name].data.vertices)
    for angle in range(0, 360, 5):
        rotation = Matrix.Rotation(radians(angle), 3, roll_axis)
        left, right = (pivots["Crank"] + rotation @ (pivots[name] - pivots["Crank"]) for name in PEDALS)
        min_ground = min(min_ground, left.z + platform_drop, right.z + platform_drop)
        if abs((left - right).xz.length - 2 * pedal_radius) > 1e-6:
            raise ValueError("The two pedals did not stay 180 degrees apart.")
    if min_ground < 0.10:
        raise ValueError(f"Insufficient ground clearance through a crank revolution: {min_ground:.3f} m")

    report = {
        "steering_pivot_gltf_m": gltf(FORK_PIVOT),
        "steering_axis_gltf": gltf(STEERING_AXIS),
        "crank_radius_m": round(pedal_radius, 6),
        "upright_min_pedal_ground_gap_m": round(min_ground, 6),
        "crank_samples": 72,
        "gear_ratio": "44:18",
        "gear_ratio_basis": "Generic roadster gearing estimate. The donor does not specify a drivetrain.",
    }
    (output / "bicycle-rig-check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def add_blender_controls(parts):
    body = parts["Body"]
    body["steer_degrees"] = 0.0
    body.id_properties_ui("steer_degrees").update(min=-34.0, max=34.0, description="Fork steering in degrees")
    body["crank_degrees"] = 0.0
    body.id_properties_ui("crank_degrees").update(min=0.0, max=360.0, description="Forward pedal stroke in degrees")
    fork = parts["Fork"]
    fork.rotation_mode = "AXIS_ANGLE"
    fork.rotation_axis_angle = (0.0, *STEERING_AXIS)
    controls = (
        (fork, "rotation_axis_angle", 0, "steer_degrees", 1),
        (parts["Crank"], "rotation_euler", 1, "crank_degrees", 1),
        (parts["PedalLeft"], "rotation_euler", 1, "crank_degrees", -1),
        (parts["PedalRight"], "rotation_euler", 1, "crank_degrees", -1),
    )
    for part, path, index, control, direction in controls:
        driver = part.driver_add(path, index).driver
        variable = driver.variables.new()
        variable.name = "degrees"
        variable.targets[0].id = body
        variable.targets[0].data_path = f'["{control}"]'
        driver.expression = f"degrees * {direction * radians(1)!r}"


def build(source, output):
    manifest = json.loads((source / "vehicle.json").read_text(encoding="utf-8"))
    if manifest["id"] != "indian-bicycle" or manifest["parts"]["Body"]["sha256"] != SOURCE_BODY:
        raise ValueError("Use the verified pre-rig Utility Roadster exchange as the input.")
    for record in manifest["parts"].values():
        if sha256(source / record["file"]) != record["sha256"]:
            raise ValueError(f"Source geometry changed: {record['file']}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    donor = imported_mesh(source / "Body.glb")
    labels = label_islands(donor.data)
    moving = FORK | CRANK | set().union(*PEDALS.values(), SPOKE_REFLECTORS.values(), {REAR_BRAKE_HOUSING})
    if moving - set(labels):
        raise ValueError("The inspected separation islands were not recovered.")
    if len(moving) != len(FORK) + len(CRANK) + sum(map(len, PEDALS.values())) + len(SPOKE_REFLECTORS) + 1:
        raise ValueError("A body island has more than one owner.")

    pedal_pivots, radius, deck_height = fit_pedals(donor, labels)
    pivots = {
        "Body": Vector(), "Fork": FORK_PIVOT, "Crank": CRANK_PIVOT, **pedal_pivots,
        **{name: imported_position(manifest["parts"][name]) for name in SPOKE_REFLECTORS},
    }
    parts = {"Body": partition(donor, labels, moving, "Body", keep=False),
             "Fork": partition(donor, labels, FORK, "Fork"),
             "Crank": partition(donor, labels, CRANK, "Crank")}
    for name, islands in PEDALS.items():
        parts[name] = partition(donor, labels, islands, name)
    split_brake_housing(donor, labels, parts["Body"], parts["Fork"])

    for name, label in SPOKE_REFLECTORS.items():
        wheel = imported_mesh(source / (name + ".glb"))
        reflector = partition(donor, labels, {label}, name + " spoke reflector")
        reflector.data.transform(Matrix.Translation(-pivots[name]))
        join_into(wheel, [reflector])
        parts[name] = wheel
    bpy.data.objects.remove(donor, do_unlink=True)
    preserve_materials((parts[name] for name in SPOKE_REFLECTORS),
                       {material.name: material for material in parts["Body"].data.materials})

    original = manifest["parts"]
    manifest["parts"] = {}
    for name, parent in PARENTS.items():
        obj = parts[name]
        obj.name = name
        obj.data.name = name
        if name not in SPOKE_REFLECTORS:
            obj.data.transform(Matrix.Translation(-pivots[name]))
        obj.data.update()
        obj.data.calc_loop_triangles()
        entry = export_glb(output / (name + ".glb"), [obj])
        entry.update(triangles=len(obj.data.loop_triangles), parent=parent,
                     pivot_gltf_m=gltf(pivots[name]), pivot_unreal_cm=unreal_cm(pivots[name]))
        if name in SPOKE_REFLECTORS:
            entry.update(radius_m=original[name]["radius_m"], roll_axis_gltf=[0, 0, 1])
        manifest["parts"][name] = entry

    for name, parent in PARENTS.items():
        obj = parts[name]
        obj.parent = parts[parent] if parent else None
        obj.location = pivots[name] - pivots[parent] if parent else pivots[name]
    bpy.context.view_layer.update()
    manifest["assembly"] = export_glb(output / "Vehicle.glb", [parts[name] for name in PARENTS])
    manifest.update(
        steering_axis_gltf=gltf(STEERING_AXIS),
        steering_axis_unreal=[round(value, 6) for value in (STEERING_AXIS.x, -STEERING_AXIS.y, STEERING_AXIS.z)],
        driver_hip_unreal_cm=unreal_cm(RIDER_HIP),
        driver_right_grip_unreal_cm=unreal_cm(RIGHT_GRIP),
        driver_right_grip_inward_unreal=[round(value, 6) for value in (
            RIGHT_GRIP_INWARD.x, -RIGHT_GRIP_INWARD.y, RIGHT_GRIP_INWARD.z)],
        bicycle_drive={
            "chainring_teeth": 44,
            "rear_sprocket_teeth": 18,
            "pedal_contact_offset_gltf_m": [0, round(deck_height, 6), 0],
            "pedal_contact_offset_unreal_cm": [0, 0, round(deck_height * 100.0, 4)],
        },
        notes=[
            "Generic vintage step-through bicycle with the donor's materials and proportion.",
            "Fork, handlebar, front brake, front mudguard and the front wheel steer together.",
            "The opposed donor crank arms and chainrings spin around the bottom bracket. The leveled pedal cages have independent spindle pivots.",
            "The wheel reflectors roll with their wheels. The donor chain and rear derailleur remain in their seated shape.",
            "Cadence uses an estimated 44-tooth chainring and 18-tooth rear sprocket.",
        ],
    )
    manifest["bicycle_dynamics"] = build_bicycle_road_profile(manifest)
    check_sweep(parts, pivots, radius, output)
    (output / "vehicle.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    add_blender_controls(parts)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Bicycle.blend"), compress=True)
    print("Bicycle rig exported:", {name: entry["triangles"] for name, entry in manifest["parts"].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    source = options.source.resolve(strict=True)
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    build(source, output)


if __name__ == "__main__":
    main()
