"""Build the native visual and handling profiles for the reviewed roadside fleet."""

import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_ranwar_vehicles import _bind_wagonr_rear_optics, _import_visual_part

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
        # The restored Thar adds fitted cabin and seat fabrics to the road shell.
        thar_body = (directory.name, name) == ("mahindra-thar", "Body")
        triangle_budget, material_budget = (270_000, 64) if thar_body else (240_000, 54)
        result[name] = _import_visual_part(
            tools, assets, directory, name, receipt, destination=destination,
            triangle_budget=triangle_budget, material_budget=material_budget, allow_cpu_access=name == "Body", require_images=False,
            finish_slots=receipt.get("reviewed_finish_slots", ()),
            k7_baked_finishes=directory.name == "best-electric-ac-bus",
            thar_paint_slots=receipt.get("resident_paint_slots", ()) if thar_body else (),
        )
    return result


def configure_mirrors(assets, tools, profile, destination, fork, records):
    if not records:
        profile.set_editor_property("mirror_lenses", [])
        profile.set_editor_property("mirror_material", None)
        return
    if fork is None or len(records) != 2:
        raise ValueError("Expected two distinct mirror lenses on the steering fork.")
    slot_names = {}
    for item in fork.get_editor_property("static_materials"):
        label = str(item.get_editor_property("material_slot_name"))
        imported = str(item.get_editor_property("imported_material_slot_name"))
        slot_names[label] = slot_names[imported] = label
    lenses = []
    for record in records:
        slot = record["slot"]
        label = slot_names.get(slot)
        if not label or any(str(lens.get_editor_property("material_slot")) == label for lens in lenses):
            raise ValueError(f"Expected an independent imported mirror material slot: {slot}.")
        normal = record["normal_fork_unreal"]
        if not math.isclose(sum(x ** 2 for x in normal), 1.0, abs_tol=1.0e-4) or normal[0] >= -0.5:
            raise ValueError(f"Expected a normalized rear-facing fork mirror normal: {slot}.")
        lens = unreal.RanwarVehicleMirrorLens()
        lens.set_editor_property("material_slot", unreal.Name(label))
        lens.set_editor_property("center", vector(record["center_fork_unreal_cm"], -100.0, 100.0))
        lens.set_editor_property("normal", vector(normal, -1.0, 1.0))
        lenses.append(lens)

    name = "M_RearViewMirror"
    package = f"{destination}/{name}"
    material = (assets.load_asset(package) if assets.does_asset_exist(package)
                else tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create the rearview mirror material at {package}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    sample = editor.create_material_expression(material, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0)
    sample.set_editor_property("parameter_name", unreal.Name("RearViewTexture"))
    placeholder = assets.load_asset("/Engine/EngineResources/Black")
    if placeholder is None:
        raise RuntimeError("The default rearview texture is missing.")
    sample.set_editor_property("texture", placeholder)
    sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
                               if placeholder.get_editor_property("srgb")
                               else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    tint = editor.create_material_expression(material, unreal.MaterialExpressionMultiply, -160, 0)
    tint.set_editor_property("const_b", 0.86)
    editor.connect_material_expressions(sample, "RGB", tint, "A")
    editor.connect_material_property(tint, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save the rearview mirror material at {package}.")
    profile.set_editor_property("mirror_lenses", lenses)
    profile.set_editor_property("mirror_material", material)


def configure_bullet_instruments(assets, tools, profile, directory, destination, meshes, manifest):
    gauges = unreal.RanwarBulletInstrumentProfile()
    record = manifest.get("instruments")
    if record is None:
        profile.set_editor_property("bullet_instruments", gauges)
        return
    physics = manifest.get("physics", {})
    fork = meshes["Fork"]
    slots = {str(item.get_editor_property("imported_material_slot_name")):
             item.get_editor_property("material_slot_name")
             for item in fork.get_editor_property("static_materials")}

    def unit(values):
        direction = vector(values, -1.0, 1.0)
        if not math.isclose(sum(x ** 2 for x in values), 1.0, abs_tol=1.0e-4):
            raise ValueError("Expected a unit instrument axis.")
        return direction

    def ink(values):
        rgb = [round(255 * scalar(channel, 0, 1)) for channel in values]
        return unreal.Color(*rgb, 255)

    for field, mesh_name in (("needle", "SpeedometerNeedle"), ("fuel_needle", "FuelGaugeNeedle")):
        if mesh_name not in manifest["parts"]:
            continue
        gauges.set_editor_property(field + "_center", vector(record[field + "_center_fork_unreal_cm"], -90, 90))
        gauges.set_editor_property(field + "_axis", unit(record[field + "_axis_unreal"]))
        gauges.set_editor_property(field + "_sweep_degrees",
                                   scalar(record[field + "_sweep_degrees_unreal"], -300, 300))
        gauges.set_editor_property(field, _import_visual_part(
            tools, assets, directory, mesh_name, manifest["parts"][mesh_name],
            destination=destination, triangle_budget=500, material_budget=2, require_images=False,
        ))

    gauges.set_editor_property("max_speed_kph", scalar(record["max_speed_kph"], 70, 225))
    if "odometer_center_fork_unreal_cm" in record:
        gauges.set_editor_property("odometer_center", vector(record["odometer_center_fork_unreal_cm"], -90, 90))
        gauges.set_editor_property("odometer_normal", unit(record.get("odometer_normal_unreal", record.get("needle_axis_unreal"))))
        gauges.set_editor_property("odometer_up", unit(record["odometer_up_unreal"]))
        for field in ("odometer_digit_spacing", "odometer_glyph_height"):
            gauges.set_editor_property(field + "_cm", scalar(record[field + "_m"], .001, .020) * 100)
        gauges.set_editor_property("odometer_digit_count", int(scalar(record.get("odometer_digit_count", 6), 1, 8)))
        gauges.set_editor_property("odometer_units_per_kilometre",
                                   int(scalar(record.get("odometer_units_per_kilometre", 10), 1, 10)))
        if "odometer_ink_rgb" in record:
            gauges.set_editor_property("odometer_ink_color", ink(record["odometer_ink_rgb"]))
    else:
        gauges.set_editor_property("odometer_digit_count", 0)
    if "digital_speed_center_fork_unreal_cm" in record:
        gauges.set_editor_property("digital_speed_center", vector(record["digital_speed_center_fork_unreal_cm"], -90, 90))
        for field in ("digital_speed_normal", "digital_speed_up"):
            gauges.set_editor_property(field, unit(record[field + "_unreal"]))
        gauges.set_editor_property("digital_speed_glyph_height_cm",
                                   scalar(record["digital_speed_glyph_height_m"], .001, .050) * 100)
        if "digital_speed_ink_rgb" in record:
            gauges.set_editor_property("digital_speed_ink_color", ink(record["digital_speed_ink_rgb"]))
    if lamp := record.get("fuel_lamp_material"):
        if lamp not in slots:
            raise ValueError(f"The instrument fork has no independent {lamp} lens.")
        gauges.set_editor_property("fuel_lamp_slot", slots[lamp])
        gauges.set_editor_property("fuel_lamp_material", bullet_fuel_lens_material(assets, tools, destination))
    if bar_slots := record.get("fuel_bar_slots"):
        if len(set(bar_slots)) != len(bar_slots) or any(name not in slots for name in bar_slots):
            raise ValueError("Fuel bars require unique material sections on the fork mesh.")
        gauges.set_editor_property("fuel_bar_slots", [slots[name] for name in bar_slots])
        gauges.set_editor_property("fuel_bar_material", lcd_fuel_bar_material(assets, tools, destination))
        if starts := record.get("fuel_bar_start_litres"):
            if len(starts) != len(bar_slots) or sorted(set(starts)) != starts:
                raise ValueError("Fuel bar thresholds must increase from empty to full.")
            gauges.set_editor_property("fuel_bar_start_litres",
                                       [scalar(start, 0, physics["fuel_capacity_l"]) for start in starts])
    for field, key, low, high in (
        ("fuel_capacity_litres", "fuel_capacity_l", 3, 25),
        ("low_fuel_warning_litres", "low_fuel_l", 0, 8),
        ("economy_km_per_litre", "city_km_per_l", 15, 120),
        ("idle_litres_per_hour", "idle_l_per_hour", .05, 1),
    ):
        if key in physics:
            gauges.set_editor_property(field, scalar(physics[key], low, high))
    profile.set_editor_property("bullet_instruments", gauges)


def bullet_fuel_lens_material(assets, tools, destination):
    name = "M_BulletFuelWarning"
    package = f"{destination}/{name}"
    material = (assets.load_asset(package) if assets.does_asset_exist(package)
                else tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create Bullet warning lens at {package}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    lens = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -480, -110)
    lens.set_editor_property("constant", unreal.LinearColor(.30, .092, .008, 1.0))
    editor.connect_material_property(lens, "", unreal.MaterialProperty.MP_BASE_COLOR)
    lamp = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -480, 150)
    lamp.set_editor_property("constant", unreal.LinearColor(1.0, .26, .025, 1.0))
    amount = editor.create_material_expression(material, unreal.MaterialExpressionScalarParameter, -480, 290)
    amount.set_editor_property("parameter_name", unreal.Name("LampGlow"))
    amount.set_editor_property("default_value", 0.0)
    glow = editor.create_material_expression(material, unreal.MaterialExpressionMultiply, -170, 165)
    editor.connect_material_expressions(lamp, "", glow, "A")
    editor.connect_material_expressions(amount, "", glow, "B")
    editor.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save Bullet warning lens at {package}.")
    return material


def lcd_fuel_bar_material(assets, tools, destination):
    name = "M_InstrumentLcdBar"
    package = f"{destination}/{name}"
    material = (assets.load_asset(package) if assets.does_asset_exist(package)
                else tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not prepare {package}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    mix = editor.create_material_expression(material, unreal.MaterialExpressionLinearInterpolate, -160, 0)
    for index, (socket, color) in enumerate((("A", (.42, .253, .109)), ("B", (.037, .021, .011)))):
        sample = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -440, index * 100)
        sample.set_editor_property("constant", unreal.LinearColor(*color, 1.0))
        editor.connect_material_expressions(sample, "", mix, socket)
    active = editor.create_material_expression(material, unreal.MaterialExpressionScalarParameter, -440, 200)
    active.set_editor_property("parameter_name", unreal.Name("LampGlow"))
    active.set_editor_property("default_value", 0.0)
    editor.connect_material_expressions(active, "", mix, "Alpha")
    editor.connect_material_property(mix, "", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save {package}.")
    return material


def configure_bullet_physics(profile, record):
    physics = unreal.RanwarBulletPhysicsProfile()
    if record is not None:
        for field, key, low, high in (
            ("dry_mass_kg", "dry_mass_kg", 65, 240),
            ("fuel_capacity_litres", "fuel_capacity_l", 3, 25),
            ("fuel_density_kg_per_litre", "fuel_density_kg_per_l", .70, .80),
            ("kerb_fuel_fraction", "curb_fuel_fraction", 0.0, 1.0),
            ("rider_mass_kg", "rider_mass_kg", 45, 125),
            ("front_brake_share", "front_brake_share", .5, .9),
        ):
            physics.set_editor_property(field, scalar(record[key], low, high))
        for field, key in (("dry_center_cm", "dry_center_unreal_cm"),
                           ("fuel_center_empty_cm", "fuel_center_empty_unreal_cm"),
                           ("fuel_center_full_cm", "fuel_center_full_unreal_cm"),
                           ("rider_center_cm", "rider_center_unreal_cm")):
            physics.set_editor_property(field, vector(record[key], -150, 150))
        for field in ("has_front_abs", "has_rear_abs"):
            if field in record:
                if not isinstance(record[field], bool):
                    raise ValueError(f"Expected a brake hardware flag for {field}.")
                physics.set_editor_property(field, record[field])
    profile.set_editor_property("bullet_physics", physics)


def road_exchange_vector(values, *, position=False):
    point = vector(values, -4, 4) if position else vector(values, -1, 1)
    if not position and not math.isclose(sum(v * v for v in values), 1.0, abs_tol=1.0e-4):
        raise ValueError("Expected a normalized road instrument axis.")
    factor = 100 if position else 1
    return unreal.Vector(point.x * factor, point.z * factor, point.y * factor)


def road_ink(values):
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError("Expected three road instrument color channels.")
    return unreal.Color(*(round(255 * scalar(channel, 0, 1)) for channel in values), 255)


def road_pointer_material(assets, tools, destination, name, rgb):
    color = road_ink(rgb)
    package = f"{destination}/{name}"
    material = (assets.load_asset(package) if assets.does_asset_exist(package)
                else tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create the road instrument pointer at {package}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    tone = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -320, 0)
    tone.set_editor_property("constant", unreal.LinearColor(color.r / 255.0, color.g / 255.0, color.b / 255.0, 1))
    editor.connect_material_property(tone, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save the road instrument pointer at {package}.")
    return material


def configure_road_calibration(assets, tools, profile, manifest, destination):
    physics = unreal.RanwarBulletPhysicsProfile()
    gauges = unreal.RanwarBulletInstrumentProfile()
    record = manifest.get("road_load")
    dials = manifest.get("road_instruments")
    if (record is None) != (dials is None):
        raise ValueError("Road handling and cockpit instruments must be staged together.")
    if record is not None:
        for field, key, low, high in (
            ("dry_mass_kg", "dry_mass_kg", 450, 2500),
            ("fuel_capacity_litres", "fuel_capacity_l", 8, 85),
            ("fuel_density_kg_per_litre", "fuel_density_kg_per_l", .70, .87),
            ("kerb_fuel_fraction", "curb_fuel_fraction", 0, 1),
            ("rider_mass_kg", "rider_mass_kg", 45, 150),
            ("front_drive_share", "front_drive_share", 0, 1),
            ("front_brake_share", "front_brake_share", .5, .9),
        ):
            physics.set_editor_property(field, scalar(record[key], low, high))
        for field in ("dry_center", "fuel_center_empty", "fuel_center_full", "rider_center"):
            physics.set_editor_property(field + "_cm", vector(record[field + "_unreal_cm"], -300, 300))
        for field in ("has_front_abs", "has_rear_abs"):
            if not isinstance(record[field], bool):
                raise ValueError(f"Expected a road brake hardware flag for {field}.")
            physics.set_editor_property(field, record[field])
        for field, key, low, high in (
            ("fuel_capacity_litres", "fuel_capacity_l", 8, 85),
            ("low_fuel_warning_litres", "low_fuel_l", 0, 12),
            ("economy_km_per_litre", "city_km_per_l", 5, 35),
            ("idle_litres_per_hour", "idle_l_per_hour", .1, 2),
        ):
            gauges.set_editor_property(field, scalar(record[key], low, high))
        gauges.set_editor_property("max_speed_kph", scalar(dials["max_speed_kph"], 70, 225))
        gauges.set_editor_property("odometer_digit_count", 0)
        for field, needle in (("needle", dials.get("speed_needle_pose") or dials.get("speed_marker_pose")),
                              ("fuel_needle", dials.get("fuel_needle_pose"))):
            if needle is None:
                continue
            center = road_exchange_vector(needle["center_gltf_m"], position=True)
            tip = road_exchange_vector(needle["tip_gltf_m"], position=True)
            gauges.set_editor_property(field + "_center", center)
            gauges.set_editor_property(field + "_tip_offset_cm", tip - center)
            gauges.set_editor_property(field + "_axis", road_exchange_vector(needle.get("axis_gltf", [-1, 0, 0])))
            # The Y/Z exchange changes handedness, so angular sweeps change sign.
            gauges.set_editor_property(field + "_sweep_degrees", -scalar(needle.get("sweep_degrees_gltf", 0), -320, 320))
            if "travel_gltf_m" in needle:
                gauges.set_editor_property(field + "_travel_cm", road_exchange_vector(needle["travel_gltf_m"], position=True))
            gauges.set_editor_property(field + "_width_cm", scalar(needle["width_m"], .0005, .012) * 100)
            gauges.set_editor_property(field + "_material", road_pointer_material(
                assets, tools, destination, "M_Road_" + field, needle["color_rgb"]))
        for source, field in (("odometer", "odometer"), ("digital_speed", "digital_speed"),
                              ("fuel_display", "digital_fuel")):
            if source + "_center_gltf_m" not in dials:
                continue
            for suffix in ("center", "normal", "up"):
                key = f"{source}_{suffix}_gltf" + ("_m" if suffix == "center" else "")
                gauges.set_editor_property(f"{field}_{suffix}", road_exchange_vector(dials[key], position=suffix == "center"))
            if source == "fuel_display":
                height = min(dials[source + "_height_m"] * 1.1, dials[source + "_width_m"] * .29)
            else:
                height = dials[source + "_glyph_height_m"]
            gauges.set_editor_property(field + "_glyph_height_cm", scalar(height, .001, .060) * 100)
            rgb = dials.get(source + "_color_rgb")
            if rgb is not None:
                gauges.set_editor_property(field + "_ink_color", road_ink(rgb))
        if "odometer_center_gltf_m" in dials:
            gauges.set_editor_property("odometer_digit_spacing_cm", scalar(dials["odometer_digit_spacing_m"], .001, .025) * 100)
            gauges.set_editor_property("odometer_digit_count", int(scalar(dials["odometer_digit_count"], 1, 8)))
            gauges.set_editor_property("odometer_units_per_kilometre", int(scalar(dials["odometer_units_per_kilometre"], 1, 10)))
    profile.set_editor_property("road_load", physics)
    profile.set_editor_property("road_instruments", gauges)


def configure_stock_taxi_art(assets, tools, profile, body, destination):
    original = assets.load_asset("/Game/Ranwar/Vehicles/HatchbackWiperProfile")
    asset_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleWiperProfile")
    if original is None or asset_class is None:
        raise RuntimeError("The original WagonR wiper profile must be imported first.")
    wipers = open_data_asset(assets, tools, asset_class, destination, "Wipers")
    wipers.set_editor_property("body", body)
    wipers.set_editor_property("parts", original.get_editor_property("parts"))
    if not assets.save_loaded_asset(wipers):
        raise RuntimeError("Could not save the WagonR articulated windshield wipers.")
    profile.set_editor_property("wiper_profile", wipers)
    materials = {str(slot.get_editor_property("imported_material_slot_name")):
                 slot.get_editor_property("material_interface") for slot in body.get_editor_property("static_materials")}
    _bind_wagonr_rear_optics(materials, assets, tools)
    for name in ("Hatchback_TailStop", "Hatchback_HighStop"):
        if not assets.save_loaded_asset(materials[name]):
            raise RuntimeError(f"Could not save articulated WagonR optics: {name}")


def configure_bicycle_drive(profile, parts, meshes, drive):
    if not drive:
        profile.set_editor_property("bicycle_gear_ratio", 0.0)
        profile.set_editor_property("bicycle_pedal_contact", unreal.Vector())
        profile.set_editor_property("service_parts", [])
        return

    crank_pivot = vector(parts["Crank"]["pivot_unreal_cm"])
    modules = []
    for name, parent in (("Crank", "Body"), ("PedalLeft", "Crank"), ("PedalRight", "Crank")):
        if parts[name].get("parent") != parent:
            raise ValueError(f"Invalid bicycle service parent for {name}.")
        pivot = vector(parts[name]["pivot_unreal_cm"])
        module = unreal.RanwarVehicleServicePart()
        module.set_editor_property("part_id", unreal.Name(name))
        if parent != "Body":
            module.set_editor_property("parent_part_id", unreal.Name(parent))
            pivot = unreal.Vector(pivot.x - crank_pivot.x, pivot.y - crank_pivot.y, pivot.z - crank_pivot.z)
        module.set_editor_property("relative_pivot", pivot)
        module.set_editor_property("mesh", meshes[name])
        modules.append(module)
    if (modules[1].get_editor_property("relative_pivot").y >= 0
            or modules[2].get_editor_property("relative_pivot").y <= 0):
        raise ValueError("Bicycle pedals must be on opposite sides of the crank.")
    profile.set_editor_property("service_parts", modules)
    profile.set_editor_property("bicycle_gear_ratio", scalar(drive["chainring_teeth"], 20, 65)
                                / scalar(drive["rear_sprocket_teeth"], 8, 36))
    profile.set_editor_property("bicycle_pedal_contact", vector(drive["pedal_contact_offset_unreal_cm"], -8, 8))


def configure_bicycle_dynamics(profile, record):
    calibration = unreal.RanwarBicycleDynamicsProfile()
    if record:
        for key, minimum, maximum in (
            ("dry_mass_kg", 8, 35), ("rider_mass_kg", 25, 140),
            ("speed_limit_kph", 8, 45), ("reverse_limit_kph", 1, 8),
            ("launch_acceleration_mps2", .25, 4), ("brake_deceleration_mps2", 1, 9),
            ("dry_grip", .25, 1.2), ("front_brake_share", .25, .90),
            ("saddle_frequency_hz", 2, 10), ("saddle_damping_ratio", .35, 1.5),
            ("max_rider_power_w", 60, 500), ("rolling_resistance", .002, .035), ("drag_area_m2", .25, 1.2),
        ):
            calibration.set_editor_property(key, scalar(record[key], minimum, maximum))
        for key in ("dry_center", "rider_center"):
            center = vector(record[key + "_unreal_cm"], -160, 160)
            if center.z <= 0.0:
                raise ValueError("The bicycle and rider mass centers must be above the road.")
            calibration.set_editor_property(key + "_cm", center)
        for key, minimum, maximum in (
            ("max_curb_rise", .03, .15), ("saddle_travel", .003, .04), ("tire_deflection", .003, .03),
        ):
            calibration.set_editor_property(key + "_cm", 100.0 * scalar(record[key + "_m"], minimum, maximum))
    profile.set_editor_property("bicycle_dynamics", calibration)


def electric_bus_doors(manifest, model):
    doors = manifest.get("bus_doors")
    if doors is None:
        return []
    names = ("FrontDoorForwardLeaf", "FrontDoorRearLeaf", "CenterDoorForwardLeaf", "CenterDoorRearLeaf")
    if model != "best-electric-ac-bus" or not isinstance(doors, list) or len(doors) != len(names):
        raise ValueError("Unexpected K7 boarding door configuration.")
    result = []
    for index, (name, door) in enumerate(zip(names, doors, strict=True)):
        if not isinstance(door, dict) or door.get("part") != name:
            raise ValueError(f"Bad K7 door part at index {index}.")
        part = manifest["parts"][name]
        pivot = vector(part["pivot_unreal_cm"], -450.0, 450.0)
        yaw = scalar(door["open_yaw_degrees"], -95.0, 95.0)
        sign = -1.0 if index % 2 == 0 else 1.0
        if part["parent"] != "Body" or not -132.0 <= pivot.y <= -115.0 or abs(pivot.z) > 2.0 or yaw * sign < 80.0:
            raise ValueError(f"The K7 door {name} has invalid native hinge placement or travel.")
        result.append((name, pivot, yaw))
    if any(not 75.0 <= result[i][1].x - result[i + 1][1].x <= 100.0 for i in (0, 2)):
        raise ValueError("The K7 door assembly no longer fits its two boarding apertures.")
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
    bicycle_drive = manifest.get("bicycle_drive")
    if bicycle_drive:
        if spec["family"] != "Bicycle" or not articulated_fork:
            raise ValueError("The bicycle crank rig requires an articulated fork and two wheels.")
        names += ("Crank", "PedalLeft", "PedalRight")
    doors = electric_bus_doors(manifest, model)
    names += tuple(name for name, _, _ in doors)
    destination = f"{DESTINATION}/{model.replace('-', '_')}"
    meshes = load_parts(assets, tools, directory, destination, parts, names)
    profile = open_data_asset(assets, tools, asset_class, destination, "Profile")

    label = spec["label"]
    profile.set_editor_property("display_name", unreal.Text(label))
    profile.set_editor_property("family", getattr(unreal.RanwarVehicleKind, FAMILY_ENUMS[spec["family"]]))
    profile.set_editor_property("body", meshes["Body"])
    if model == "best-electric-ac-bus":
        leaves = []
        for name, pivot, yaw in doors:
            leaf = unreal.RanwarK7DoorLeaf()
            leaf.set_editor_property("mesh", meshes[name])
            leaf.set_editor_property("pivot", pivot)
            leaf.set_editor_property("open_yaw_degrees", yaw)
            leaves.append(leaf)
        profile.set_editor_property("k7_door_leaves", leaves)
    pivots = [vector(parts[wheel]["pivot_unreal_cm"], -700.0, 700.0) for wheel in wheels]
    radii = [scalar(parts[wheel]["radius_m"], 0.12, 0.65) * 100.0 for wheel in wheels]
    if articulated_fork:
        profile.set_editor_property("fork", meshes["Fork"])
        profile.set_editor_property("fork_pivot", vector(parts["Fork"]["pivot_unreal_cm"]))
        profile.set_editor_property("steering_axis", vector(manifest.get("steering_axis_unreal", [0, 0, 1]), -1.0, 1.0))
    if articulated_fork and len(wheels) == 2:
        # An existing profile may have used the generic road-wheel layout before
        # it gained a dedicated fork. Keep both representations from spawning.
        for prop in ("road_wheel_meshes", "road_wheel_pivots", "road_wheel_radii"):
            profile.set_editor_property(prop, [])
        profile.set_editor_property("steered_wheel_count", 0)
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
    grip = manifest.get("driver_right_grip_unreal_cm")
    grip_inward = manifest.get("driver_right_grip_inward_unreal")
    if grip is not None or grip_inward is not None:
        center = vector(grip, -200.0, 200.0)
        direction = vector(grip_inward, -1.0, 1.0)
        if not articulated_fork or center.y <= 0.0 or direction.y >= 0.0 or not math.isclose(
                direction.x ** 2 + direction.y ** 2 + direction.z ** 2, 1.0, abs_tol=1.0e-4):
            raise ValueError(f"Expected a normalized inward right-grip axis and a fork for {model}.")
        profile.set_editor_property("driver_right_grip", center)
        profile.set_editor_property("driver_right_grip_inward", direction)
    else:
        profile.set_editor_property("driver_right_grip", unreal.Vector())
        profile.set_editor_property("driver_right_grip_inward", unreal.Vector())
    lamp_offset = manifest.get("headlamp_fork_unreal_cm")
    if lamp_offset is not None and not articulated_fork:
        raise ValueError(f"Expected a fork for the authored headlamp of {model}.")
    profile.set_editor_property("headlamp_fork_offset", unreal.Vector() if lamp_offset is None
                                else vector(lamp_offset, -100.0, 100.0))
    if spec["family"] == "Bicycle":
        configure_bicycle_drive(profile, parts, meshes, bicycle_drive)
        configure_bicycle_dynamics(profile, manifest.get("bicycle_dynamics"))

    configure_mirrors(assets, tools, profile, destination, meshes.get("Fork"), manifest.get("mirror_lenses"))
    configure_bullet_instruments(assets, tools, profile, directory, destination, meshes, manifest)
    configure_bullet_physics(profile, manifest.get("physics"))
    configure_road_calibration(assets, tools, profile, manifest, destination)
    if model == "wagonr-taxi":
        configure_stock_taxi_art(assets, tools, profile, meshes["Body"], destination)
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


def run(root, *, refresh_models=()):
    source = (root / "assets/generated/licensed-ranwar-vehicles").resolve(strict=True)
    specifications = read_json(source / "specifications.json")
    if specifications["schema_version"] != 1 or len(specifications["vehicles"]) > 40:
        raise ValueError("Unsupported vehicle specification manifest.")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    vehicle_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    if vehicle_class is None:
        raise RuntimeError("Build the Unreal editor module before importing vehicles.")
    if refresh_models:
        for model in refresh_models:
            spec = specifications["vehicles"][model]
            if model == "best-electric-ac-bus":
                manifest = read_json(source / model / "vehicle.json")
                if spec["family"] != "BestBus" or not electric_bus_doors(manifest, model):
                    raise ValueError("The standalone K7 boarding rig is missing from the staged fleet.")
            make_profile(assets, tools, vehicle_class, source, model, spec)
            unreal.log(f"Saved verified vehicle refresh for {model}.")
        return
    fleet_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarLicensedFleet")
    if fleet_class is None:
        raise RuntimeError("Build the Unreal editor module before importing the licensed fleet.")
    profiles = []
    standalone = 0
    for model, spec in specifications["vehicles"].items():
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,49}", model):
            raise ValueError("Invalid fleet vehicle identifier.")
        if (source / model / "vehicle.json").is_file():
            prof = make_profile(assets, tools, vehicle_class, source, model, spec)
            if spec["family"] == "BestBus" or spec.get("standalone", False):
                standalone += 1
            else:
                profiles.append(prof)
    if not profiles:
        raise RuntimeError("No verified parts are staged for the licensed fleet.")
    fleet = open_data_asset(assets, tools, fleet_class, DESTINATION, "VehicleFleet")
    fleet.set_editor_property("profiles", profiles)
    if not assets.save_loaded_asset(fleet):
        raise RuntimeError("Could not save the roadside fleet.")
    unreal.log(
        f"Saved licensed roadside fleet with {len(profiles) + standalone} drivable models."
    )


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    selected = tuple(model for flag, model in (
        ("AMG_REFRESH_LICENSED_K7", "best-electric-ac-bus"),
        ("AMG_REFRESH_LICENSED_THAR", "mahindra-thar"),
    ) if os.environ.get(flag) == "1")
    run(project.parent, refresh_models=selected)
