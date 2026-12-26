"""Build, rig by moving assembly, and capture the BS6 UCE Bullet 350.

Run Blender in background mode with --python-exit-code 1 and this script.
Pass an output path after --. Add --render to capture the studio walkaround.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bullet_350_body import TANK_SECTIONS, build as build_body
from bullet_350_geometry import BulletArt, interpolate_sections
from bullet_350_physics import build_physics_manifest
from bullet_350_rolling import (
    FUEL_LAMP_MATERIAL, ODOMETER_DIGIT_SPACING, ODOMETER_DISPLAY, ODOMETER_GLYPH_HEIGHT,
    ODOMETER_NUMERALS, SPEEDOMETER, SPEEDOMETER_MAX_KPH, SPEEDOMETER_NEEDLE,
    SPEEDOMETER_NORMAL, SPEEDOMETER_SWEEP_DEGREES, SPEEDOMETER_UP,
)

MODEL_ID = "royal-enfield-bullet-350"
SPECS_URL = "https://www.royalenfield.com/content/dam/royal-enfield/india/motorcycles/specifications/royal-enfield-bullet-350-technical-specifications.pdf"
AXLES = {"FrontWheel": (.6975, 0, .325), "RearWheel": (-.6975, 0, .325)}
PIVOTS = {"Body": (0, 0, 0), "Fork": (.362, 0, .928), **AXLES,
          SPEEDOMETER_NEEDLE: SPEEDOMETER, ODOMETER_NUMERALS: ODOMETER_DISPLAY}
PARENTS = {"Body": None, "Fork": "Body", "FrontWheel": "Fork", "RearWheel": "Body",
           SPEEDOMETER_NEEDLE: "Fork", ODOMETER_NUMERALS: "Fork"}
NEAR_MESH_TARGET = 215_000


def gltf_coordinates(vector):
    return [round(vector[0], 7), round(vector[2], 7), round(-vector[1], 7)]


def unreal_coordinates(vector):
    return [round(vector[0] * 100, 6), round(-vector[1] * 100, 6), round(vector[2] * 100, 6)]


def unreal_direction(vector):
    return [round(vector[0], 7), round(-vector[1], 7), round(vector[2], 7)]


def export_parts(api, output, full):
    bpy.ops.object.select_all(action="DESELECT")
    evaluation = bpy.context.evaluated_depsgraph_get()
    export_collection = bpy.data.collections.new("Temporary compact game export")
    bpy.context.scene.collection.children.link(export_collection)
    compact = {}
    receipt = {}
    all_coordinates = []
    without_mirrors = []
    for assembly, collection in api.groups.items():
        copies = []
        for source in collection.objects:
            staged = bpy.data.meshes.new_from_object(source.evaluated_get(evaluation),
                                                      preserve_all_data_layers=True,
                                                      depsgraph=evaluation)
            staged.transform(source.matrix_world)
            if assembly == "Fork" and not source.get("mirror_assembly"):
                without_mirrors.extend(tuple(vertex.co) for vertex in staged.vertices)
            copy = bpy.data.objects.new(source.name + " game copy", staged)
            export_collection.objects.link(copy)
            copies.append(copy)
            copy.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        bpy.ops.object.join()
        item = bpy.context.view_layer.objects.active
        item.name = assembly
        compact[assembly] = item
        item.data.calc_loop_triangles()
        authoring_triangles = len(item.data.loop_triangles)
        if full and authoring_triangles > NEAR_MESH_TARGET:
            reduction = item.modifiers.new("Runtime near mesh triangle ceiling", "DECIMATE")
            reduction.ratio = NEAR_MESH_TARGET / authoring_triangles
            reduction.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=reduction.name)
        item.select_set(False)

        # Find the actual packed dimensions before subtracting the exported pivot.
        coordinates = [tuple(vertex.co) for vertex in item.data.vertices]
        all_coordinates.extend(coordinates)
        if assembly != "Fork":
            without_mirrors.extend(coordinates)
        item.data.calc_loop_triangles()
        pivot = Vector(PIVOTS[assembly])
        settings = {
            "file": assembly + ".glb",
            "parent": PARENTS[assembly],
            "pivot_gltf_m": gltf_coordinates(pivot),
            "pivot_unreal_cm": unreal_coordinates(pivot),
            "triangles": len(item.data.loop_triangles),
            "authoring_triangles": authoring_triangles,
        }
        if assembly in AXLES:
            settings["radius_m"] = round(max(math.hypot(x - pivot.x, z - pivot.z)
                                             for x, _, z in coordinates), 6)
            settings["roll_axis_gltf"] = [0, 0, 1]
            settings["ground_clearance_m"] = round(min(point[2] for point in coordinates), 7)
        if full:
            for vertex in item.data.vertices:
                vertex.co -= pivot
            path = output / settings["file"]
            item.select_set(True)
            bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True)
            item.select_set(False)
            for vertex in item.data.vertices:
                vertex.co += pivot
            settings["bytes"] = path.stat().st_size
            settings["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        receipt[assembly] = settings

    if full:
        for item in compact.values():
            item.select_set(True)
        for name, item in compact.items():
            pivot = Vector(PIVOTS[name])
            for vertex in item.data.vertices:
                vertex.co -= pivot
            parent = PARENTS[name]
            if parent is not None:
                item.parent = compact[parent]
                pivot -= Vector(PIVOTS[parent])
            item.location = pivot
        bpy.context.view_layer.update()
        vehicle = output / "Vehicle.glb"
        bpy.ops.export_scene.gltf(filepath=str(vehicle), export_format="GLB", use_selection=True)
    for item in compact.values():
        bpy.data.objects.remove(item, do_unlink=True)
    bpy.data.collections.remove(export_collection)

    minimum = [min(coordinates[axis] for coordinates in all_coordinates) for axis in range(3)]
    maximum = [max(coordinates[axis] for coordinates in all_coordinates) for axis in range(3)]
    min_file, max_file = [minimum[0], minimum[2], -maximum[1]], [maximum[0], maximum[2], -minimum[1]]
    wheelbase = AXLES["FrontWheel"][0] - AXLES["RearWheel"][0]
    fork_axis = (Vector(PIVOTS["Fork"]) - Vector(AXLES["FrontWheel"])).normalized()
    tank = tuple(interpolate_sections(TANK_SECTIONS, 12))
    manifest = {
        "schema": 1,
        "id": MODEL_ID,
        "status": "rig_ready" if full else "body_review",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": "sutharlabs-bullet-350-uce-standard-black",
        "source": SPECS_URL,
        "creator": "SutharLabs",
        "license": "Original SutharLabs game asset",
        "license_url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "source_sha256": hashlib.sha256(b"".join(
            path.read_bytes() for path in sorted(Path(__file__).parent.glob("*bullet_350*.py"))
        )).hexdigest(),
        "design": "Royal Enfield Bullet 350 Standard Black BS6 UCE, Indian-market kick-start version",
        "bounds_m": {"min": min_file, "max": max_file},
        "dimensions_m": dict(zip(("length", "height", "width"),
                                 (round(hi - lo, 7) for lo, hi in zip(min_file, max_file)))),
        "wheelbase_m": wheelbase,
        "tank": {
            "factory_capacity_l": 13.5,
            "shell_dimensions_m": {
                "length": round(tank[-1][0] - tank[0][0], 3),
                "width": round(2 * max(section[3] for section in tank), 3),
                "height": round(max(section[2] for section in tank) - min(section[1] for section in tank), 3),
            },
            "dimensions_basis": "Mesh based on manufacturer and dealer photos scaled from the wheelbase",
        },
        "driver_hip_unreal_cm": [-32.0, 0.0, 87.5],
        "steering_axis_gltf": gltf_coordinates(fork_axis),
        "steering_axis_unreal": [fork_axis[0], -fork_axis[1], fork_axis[2]],
        "parts": receipt,
        "notes": [
            "Original authored geometry and generated finish maps from photo and brochure references.",
            "The compact GLBs use wheel centers as spin pivots and the headstock axis for steering.",
            "Overall envelope includes mirrors. The factory width and height exclude mirrors.",
        ],
    }
    if full:
        from bullet_350_rolling import BEAM_ORIGIN, grip_endpoints, mirror_frame

        manifest["dimensions_without_mirrors_m"] = {
            name: round(max(point[i] for point in without_mirrors) - min(point[i] for point in without_mirrors), 6)
            for i, name in enumerate(("length", "width", "height"))
        }
        inner, outer = grip_endpoints(-1)
        inward = (inner - outer).normalized()
        manifest["driver_right_grip_unreal_cm"] = unreal_coordinates((inner + outer) / 2)
        manifest["driver_right_grip_inward_unreal"] = [round(inward.x, 7), round(-inward.y, 7), round(inward.z, 7)]
        manifest["headlamp_fork_unreal_cm"] = unreal_coordinates(BEAM_ORIGIN - Vector(PIVOTS["Fork"]))
        fork_pivot = Vector(PIVOTS["Fork"])
        manifest["physics"] = build_physics_manifest()
        manifest["instruments"] = {
            "needle_center_fork_unreal_cm": unreal_coordinates(SPEEDOMETER - fork_pivot),
            "needle_axis_gltf": gltf_coordinates(SPEEDOMETER_NORMAL),
            "needle_axis_unreal": unreal_direction(SPEEDOMETER_NORMAL),
            "needle_sweep_degrees_gltf": -SPEEDOMETER_SWEEP_DEGREES,
            "needle_sweep_degrees_unreal": SPEEDOMETER_SWEEP_DEGREES,
            "max_speed_kph": SPEEDOMETER_MAX_KPH,
            "odometer_center_fork_unreal_cm": unreal_coordinates(ODOMETER_DISPLAY - fork_pivot),
            "odometer_normal_gltf": gltf_coordinates(SPEEDOMETER_NORMAL),
            "odometer_up_gltf": gltf_coordinates(SPEEDOMETER_UP),
            "odometer_up_unreal": unreal_direction(SPEEDOMETER_UP),
            "odometer_digit_spacing_m": ODOMETER_DIGIT_SPACING,
            "odometer_glyph_height_m": ODOMETER_GLYPH_HEIGHT,
            "fuel_lamp_material": FUEL_LAMP_MATERIAL,
        }
        manifest["mirror_lenses"] = []
        for sign, side in ((1, "Left"), (-1, "Right")):
            center, normal, _ = mirror_frame(sign)
            manifest["mirror_lenses"].append({
                "slot": f"MirrorGlass{side}",
                "center_fork_unreal_cm": unreal_coordinates(center - Vector(PIVOTS["Fork"])),
                "normal_fork_unreal": [round(normal.x, 7), round(-normal.y, 7), round(normal.z, 7)],
            })
        manifest["assembly"] = {"file": vehicle.name, "bytes": vehicle.stat().st_size,
                                "sha256": hashlib.sha256(vehicle.read_bytes()).hexdigest()}
        assert set(receipt) == set(PIVOTS), receipt.keys()
        assert all(abs(receipt[name]["ground_clearance_m"]) < .009 for name in AXLES), receipt
        assert abs(wheelbase - 1.395) < .0001
        assert 2.08 < manifest["dimensions_m"]["length"] < 2.25
    report = "vehicle.json" if full else "verification.json"
    (output / report).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("BULLET_MODEL", manifest["dimensions_m"], {name: value["triangles"] for name, value in receipt.items()})


def add_editable_pivots(api):
    collection = bpy.data.collections.new("Bullet articulation and preview controls")
    bpy.context.scene.collection.children.link(collection)
    pivots = {}
    for assembly, origin in PIVOTS.items():
        if assembly not in api.groups:
            continue
        empty = bpy.data.objects.new(f"{assembly} pivot", None)
        empty.empty_display_type = "PLAIN_AXES"
        empty.empty_display_size = .022 if assembly in (SPEEDOMETER_NEEDLE, ODOMETER_NUMERALS) else .115
        collection.objects.link(empty)
        parent = PARENTS[assembly]
        empty.parent = pivots.get(parent)
        empty.location = Vector(origin) - Vector(PIVOTS[parent]) if parent else origin
        pivots[assembly] = empty
    bpy.context.view_layer.update()
    for assembly, empty in pivots.items():
        for item in api.groups[assembly].objects:
            transform = item.matrix_world.copy()
            item.parent = empty
            item.matrix_world = transform
    if SPEEDOMETER_NEEDLE not in pivots:
        return

    controls = pivots["Body"]
    for name, maximum, help_text in (
        ("preview_speed_kph", SPEEDOMETER_MAX_KPH, "Move the speedometer needle along the printed dial."),
        ("preview_travel_m", 100_000.0, "Rotate both tyres by their rolling distance in metres."),
        ("preview_steering_deg", 29.0, "Steer the front fork in degrees about the steering-head axis."),
    ):
        minimum = -maximum if name == "preview_steering_deg" else 0.0
        controls[name] = 0.0
        controls.id_properties_ui(name).update(min=minimum, max=maximum, soft_min=minimum,
                                                soft_max=maximum, description=help_text)

    def preview_rotation(assembly, axis, control, factor):
        item = pivots[assembly]
        item.rotation_mode = "AXIS_ANGLE"
        item.rotation_axis_angle = (0, *axis)
        driver = item.driver_add("rotation_axis_angle", 0).driver
        value = driver.variables.new()
        value.name = "value"
        value.type = "SINGLE_PROP"
        value.targets[0].id = controls
        value.targets[0].data_path = f'["{control}"]'
        driver.expression = f"value * {factor:.10g}"

    steering_axis = (Vector(PIVOTS["Fork"]) - Vector(AXLES["FrontWheel"])).normalized()
    preview_rotation("Fork", steering_axis, "preview_steering_deg", -math.pi / 180)
    for wheel in AXLES:
        preview_rotation(wheel, (0, 1, 0), "preview_travel_m", 1 / AXLES[wheel][2])
    preview_rotation(SPEEDOMETER_NEEDLE, SPEEDOMETER_NORMAL, "preview_speed_kph",
                     -math.radians(SPEEDOMETER_SWEEP_DEGREES) / SPEEDOMETER_MAX_KPH)


def aim(item, target):
    item.rotation_euler = (Vector(target) - item.location).to_track_quat("-Z", "Y").to_euler()


def studio(api, output, quick, views):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8 if quick else 16
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.render.resolution_x = 960 if quick else 1440
    scene.render.resolution_y = 640 if quick else 960
    scene.world = bpy.data.worlds.new("Neutral blue studio fill")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.31, .37, .43, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .36
    api.material("studio", (.109, .129, .139), 0, .81)
    sweep = [(5.1 + math.sin(i / 16 * math.pi / 2) * 1.2,
              1.2 * (1 - math.cos(i / 16 * math.pi / 2)) - .004)
             for i in range(17)] + [(6.3, 6)]
    room = [(r * math.cos(i * math.tau / 128), r * math.sin(i * math.tau / 128), h)
            for r, h in sweep for i in range(128)]
    room_faces = [tuple(reversed(range(128)))]
    room_faces.extend((b + i, b + (i + 1) % 128, b + (i + 1) % 128 + 128, b + i + 128)
                      for b in range(0, (len(sweep) - 1) * 128, 128) for i in range(128))
    api.mesh("Continuous studio cove", room, room_faces, "studio", group="Studio")
    for name, loc, power, x_width, y_width, tint in (
        ("Long front softbox", (1.50, -3.30, 4.30), 530, 3.50, 1.9, (.96, .97, 1)),
        ("Warm fill", (-2.20, 1.50, 1.90), 285, 3.3, 1.7, (1, .89, .74)),
        ("Overhead paint reflection", (-.33, .33, 3.40), 410, 3.6, .67, (.76, .86, 1)),
        ("Rear chrome bounce", (-2.30, -2.65, .82), 108, 1.12, .80, (.82, .88, 1)),
        ("Long white bounce opposite", (.20, 2.80, 1.52), 135, 3.2, .70, (.95, .985, 1)),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape, data.energy = "RECTANGLE", power
        data.size, data.size_y, data.color = x_width, y_width, tint
        item = bpy.data.objects.new(name, data)
        scene.collection.objects.link(item)
        item.location = loc
        aim(item, (0, 0, .54))
    camera = bpy.data.objects.new("Walkaround", bpy.data.cameras.new("Walkaround"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    angles = {
        "front-right": ((2.85, -3.45, 1.88), (0, 0, .59), 61),
        "right-profile": ((.05, -4.05, 1.22), (0, 0, .58), 59),
        "rear-right": ((-2.9, -3.25, 1.76), (-.07, 0, .57), 60),
        "left-profile": ((-.02, 4.03, 1.17), (0, 0, .58), 59),
        "left-front": ((2.72, 3.19, 1.65), (.03, 0, .58), 58),
        "cockpit": ((-.83, -.51, 1.58), (.42, 0, 1.02), 50),
        "instrument-detail": ((-.14, -.10, 1.57), (.345, .004, 1.060), 81),
        "cradle-detail": ((.19, -1.73, .69), (.12, -.01, .493), 79),
        "engine-detail": ((.69, -1.36, .66), (-.05, -.05, .50), 83),
        "tank-detail": ((.82, -1.36, 1.49), (.045, -.025, .835), 79),
        "fuel-and-controls": ((-.58, -1.26, .61), (-.05, -.039, .66), 91),
        "rear-detail": ((-1.34, -1.33, 1.21), (-.62, 0, .625), 63),
        "assemblies": ((3.5, -4.26, 2.15), (0, 0, .62), 61),
    }
    renders = output / "walkaround"
    renders.mkdir(exist_ok=True)
    for name, (location, target, lens) in angles.items():
        if views and name not in views:
            continue
        camera.location = location
        camera.data.lens = lens
        aim(camera, target)
        offset = {"FrontWheel": Vector((.24, -.30, .015)), "RearWheel": Vector((-.26, .27, .020)),
                  "Fork": Vector((.35, 0, .17)), "Body": Vector((-.085, 0, .005))}
        for instrument in (SPEEDOMETER_NEEDLE, ODOMETER_NUMERALS):
            offset[instrument] = offset["Fork"]
        if name == "assemblies":
            for group, shift in offset.items():
                if group in api.groups:
                    for item in api.groups[group].objects:
                        item.location += shift
        scene.render.filepath = str(renders / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        if name == "assemblies":
            for group, shift in offset.items():
                if group in api.groups:
                    for item in api.groups[group].objects:
                        item.location -= shift


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--body-only", action="store_true")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--views", nargs="+")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.preferences.filepaths.save_version = 0
    api = BulletArt()
    build_body(api)
    if not options.body_only:
        from bullet_350_cables import build as build_cables
        from bullet_350_powertrain import build as build_powertrain
        from bullet_350_rolling import build as build_rolling
        build_powertrain(api)
        build_rolling(api)
        build_cables(api)
    export_parts(api, output, not options.body_only)
    add_editable_pivots(api)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.shading.color_type = "MATERIAL"
                view.region_3d.view_location = (0, 0, .59)
                view.region_3d.view_distance = 3.8
                view.region_3d.view_rotation = Vector((-2.65, 3.3, -1.29)).to_track_quat("-Z", "Y")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Bullet350.blend"), compress=True)
    if options.render:
        studio(api, output, options.quick, options.views)


if __name__ == "__main__":
    main()
