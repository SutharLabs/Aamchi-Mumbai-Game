"""Build the native visual and handling profiles for the reviewed roadside fleet."""

import hashlib
import json
import math
from pathlib import Path
import re
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_ranwar_vehicles import _import_visual_part

DESTINATION = "/Game/Ranwar/Vehicles/Licensed"
FAMILIES = {"Hatchback", "Rickshaw", "Motorcycle", "Scooter", "Bicycle", "BestBus"}
FAMILY_ENUMS = {
    "Hatchback": "HATCHBACK",
    "Rickshaw": "RICKSHAW",
    "Motorcycle": "MOTORCYCLE",
    "Scooter": "SCOOTER",
    "Bicycle": "BICYCLE",
    "BestBus": "BEST_BUS",
}
APPROVED_LICENSE_URLS = {
    "https://creativecommons.org/licenses/by/4.0",
    "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
}
WHEEL_LAYOUTS = (
    ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel"),
    ("FrontWheel", "RearLeftWheel", "RearRightWheel"),
    ("FrontWheel", "RearWheel"),
)


def read_json(path):
    if not path.is_file() or path.stat().st_size > 100_000:
        raise ValueError(f"Missing or oversized fleet metadata: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def scalar(value, minimum, maximum):
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("A vehicle specification is outside its expected range.")
    return value


def vector(values, minimum=-500.0, maximum=500.0):
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError("Expected a three-dimensional vehicle position.")
    return unreal.Vector(*(scalar(v, minimum, maximum) for v in values))


def open_data_asset(assets, tools, asset_class, destination, name):
    package = f"{destination}/{name}"
    content_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    on_disk = (content_dir / (package.removeprefix("/Game/") + ".uasset")).is_file()
    asset = assets.load_asset(package) if on_disk and assets.does_asset_exist(package) else None
    if asset is None:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", asset_class)
        asset = tools.create_asset(name, destination, asset_class, factory)
    if asset is None or asset.get_class() != asset_class:
        raise RuntimeError(f"Expected a native fleet data asset at {package}.")
    return asset


def load_parts(assets, tools, directory, destination, parts, names):
    result = {}
    for name in names:
        receipt = parts[name]
        if receipt["file"] != f"{name}.glb":
            raise ValueError(f"Unexpected source filename for {name}.")
        source = (directory / receipt["file"]).resolve(strict=True)
        if source.parent != directory or not 256 <= receipt["bytes"] <= 140_000_000:
            raise ValueError(f"Unexpected file path or size for {name}.")
        if source.stat().st_size != receipt["bytes"]:
            raise ValueError(f"Source size changed for {name}.")
        result[name] = _import_visual_part(
            tools, assets, directory, name, receipt, destination=destination,
            triangle_budget=240_000, material_budget=54, allow_cpu_access=name == "Body", require_images=False,
        )
    return result


def make_profile(assets, tools, asset_class, source, model, spec):
    if spec["family"] not in FAMILIES:
        raise ValueError("Unknown fleet vehicle family.")
    directory = (source / model).resolve(strict=True)
    if directory.parent != source:
        raise ValueError("Fleet vehicle path is outside the reviewed asset root.")
    manifest = read_json(directory / "vehicle.json")
    if manifest["id"] != model or manifest["schema"] != 1 or manifest["status"] != "rig_ready":
        raise ValueError(f"Fleet manifest for {model} is not an approved rig.")
    if manifest["axes_gltf"] != {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"}:
        raise ValueError(f"Unexpected exchange axes for {model}.")
    if manifest["license_url"].rstrip("/") not in APPROVED_LICENSE_URLS:
        raise ValueError(f"Fleet manifest for {model} has no approved model license.")
    parts = manifest["parts"]
    wheels = next((layout for layout in WHEEL_LAYOUTS if all(part in parts for part in layout)), ())
    if not wheels or "Body" not in parts:
        raise ValueError(f"{model} has no supported verified wheel layout.")
    expected_wheels = {"Hatchback": 4, "BestBus": 4, "Rickshaw": 3}.get(spec["family"], 2)
    if len(wheels) != expected_wheels:
        raise ValueError(f"{model} does not match the chassis wheel layout.")
    articulated_fork = "Fork" in parts and len(wheels) in (2, 3)
    names = ("Body", *wheels, *(("Fork",) if articulated_fork else ()))
    destination = f"{DESTINATION}/{model.replace('-', '_')}"
    meshes = load_parts(assets, tools, directory, destination, parts, names)
    profile = open_data_asset(assets, tools, asset_class, destination, "Profile")

    label = spec["label"]
    profile.set_editor_property("display_name", unreal.Text(label))
    profile.set_editor_property("family", getattr(unreal.RanwarVehicleKind, FAMILY_ENUMS[spec["family"]]))
    profile.set_editor_property("body", meshes["Body"])
    pivots = [vector(parts[wheel]["pivot_unreal_cm"], -700.0, 700.0) for wheel in wheels]
    radii = [scalar(parts[wheel]["radius_m"], 0.12, 0.65) * 100.0 for wheel in wheels]
    if articulated_fork:
        profile.set_editor_property("fork", meshes["Fork"])
        profile.set_editor_property("fork_pivot", vector(parts["Fork"]["pivot_unreal_cm"]))
        profile.set_editor_property("steering_axis", vector(manifest.get("steering_axis_unreal", [0, 0, 1]), -1.0, 1.0))
    if articulated_fork and len(wheels) == 2:
        for end, index in (("front", 0), ("rear", 1)):
            profile.set_editor_property(f"{end}_wheel", meshes[wheels[index]])
            profile.set_editor_property(f"{end}_wheel_pivot", pivots[index])
            profile.set_editor_property(f"{end}_wheel_radius", radii[index])
    else:
        profile.set_editor_property("road_wheel_meshes", [meshes[wheel] for wheel in wheels])
        profile.set_editor_property("road_wheel_pivots", pivots)
        profile.set_editor_property("road_wheel_radii", radii)
        profile.set_editor_property("steered_wheel_count", 2 if len(wheels) == 4 else 1)
    if "driver_hip_unreal_cm" in manifest:
        profile.set_editor_property("driver_hip", vector(manifest["driver_hip_unreal_cm"]))

    apply_vehicle_specs(profile, spec, manifest)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError(f"Could not save the gameplay profile for {model}.")
    unreal.log(f"Licensed fleet profile {model}: {len(wheels)} wheels from {manifest['source_uid']}.")
    return profile


def apply_vehicle_specs(profile, spec, manifest):
    # Preserve the observed tire radii used by each wheel node. Use the
    # specification wheelbase for steering geometry and check that the model agrees.
    measured_wheelbase = scalar(manifest["wheelbase_m"], 0.7, 7.0)
    wheelbase = scalar(spec["wheelbase_m"], 0.7, 7.0)
    if abs(measured_wheelbase - wheelbase) > wheelbase * 0.16:
        raise ValueError(f"Wheelbase differs from the selected trim for {manifest['id']}.")
    bounds = manifest["bounds_m"]
    lo = vector(bounds["min"], -8.0, 8.0)
    hi = vector(bounds["max"], -8.0, 8.0)
    body_bounds = profile.get_editor_property("body").get_bounding_box()
    body_size = body_bounds.max - body_bounds.min
    length = hi.x - lo.x
    height = hi.y - lo.y
    if not length * 65.0 < body_size.x < length * 110.0 or not height * 50.0 < body_size.z < height * 110.0:
        raise ValueError(f"Unreal import changed the body orientation or scale for {manifest['id']}.")
    body_width = min(hi.z - lo.z, scalar(spec["dimensions_m"][1], 0.48, 3.20))
    profile.set_editor_property("collision_half_extents", unreal.Vector(
        max(abs(lo.x), abs(hi.x)) * 100.0, body_width * 50.0, (hi.y - lo.y) * 50.0,
    ))
    for name, amount in (
        ("mass_kg", scalar(spec["mass_kg"], 10, 16000)),
        ("top_speed_kmh", scalar(spec["speed_kph"], 8, 225)),
        ("max_reverse_speed_kmh", scalar(spec["reverse_kph"], 2, 35)),
        ("launch_acceleration_mps2", scalar(spec["launch_mps2"], 0.5, 7)),
        ("brake_deceleration_mps2", scalar(spec["brake_mps2"], 2, 12)),
        ("dry_tire_friction", scalar(spec["grip"], 0.35, 1.4)),
        ("max_steering_degrees", scalar(spec["steer_degrees"], 10, 48)),
        ("wheelbase_cm", wheelbase * 100.0),
    ):
        profile.set_editor_property(name, amount)


def run(root):
    source = (root / "assets/generated/licensed-ranwar-vehicles").resolve(strict=True)
    specifications = read_json(source / "specifications.json")
    if specifications["schema_version"] != 1 or len(specifications["vehicles"]) > 40:
        raise ValueError("Unsupported vehicle specification manifest.")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    vehicle_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    fleet_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarLicensedFleet")
    if vehicle_class is None or fleet_class is None:
        raise RuntimeError("Build the Unreal editor module before importing the licensed fleet.")
    profiles = []
    standalone_coaches = 0
    for model, spec in specifications["vehicles"].items():
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,49}", model):
            raise ValueError("Invalid fleet vehicle identifier.")
        if (source / model / "vehicle.json").is_file():
            prof = make_profile(assets, tools, vehicle_class, source, model, spec)
            if spec["family"] == "BestBus":
                standalone_coaches += 1
            else:
                profiles.append(prof)
    if not profiles:
        raise RuntimeError("No verified parts are staged for the licensed fleet.")
    fleet = open_data_asset(assets, tools, fleet_class, DESTINATION, "VehicleFleet")
    fleet.set_editor_property("profiles", profiles)
    if not assets.save_loaded_asset(fleet):
        raise RuntimeError("Could not save the roadside fleet.")
    unreal.log(
        f"Saved licensed roadside fleet with {len(profiles) + standalone_coaches} drivable models."
    )


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    run(project.parent)
