"""Install the reviewed intake vehicle parts and native profiles."""

import hashlib
import math
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_licensed_vehicle_fleet import load_parts, make_profile, read_json, scalar, vector
from import_ranwar_arrival import _mesh_finishes, _source_mesh_info, _source_slot_name
from import_ranwar_vehicles import _import_visual_part, _read_glb, _reimport_detailed_mesh, _verified_visual_glb
from import_tevy_delivery_scooter import install as install_delivery


HATCHBACK_DESTINATION = "/Game/ModelLibrary/MintTealHatchback"
MINIVAN_DESTINATION = "/Game/Ranwar/Vehicles/IndianIntake"

# Lovson's Indian 12V two-stroke specification and the scan-aligned rig.
# Launch/brake/grip are simulation settings. Reverse input walks it back.
CHETAK_SPECS = {
    "family": "Scooter", "label": "Bajaj Chetak",
    "wheelbase_m": 1.23, "dimensions_m": [1.78, 0.72, 1.10],
    "mass_kg": 103, "speed_kph": 85, "reverse_kph": 4,
    "launch_mps2": 2.1, "brake_mps2": 5.4, "grip": 0.83, "steer_degrees": 26,
}
CHETAK_ID = "chetak-classic-v001"
CHETAK_DESTINATION = "/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001"
CHETAK_PARTS = {
    "Headlamp": "Fork", "Mirror": "Fork", "FrontFender": "Fork", "LeftCowl": "Body",
    "RightCowl": "Body", "RiderSaddle": "Body", "PillionSeat": "Body", "FuelCap": "Body",
    "CenterStand": "Body", "RearSpare": "Body", "Engine": "Body", "Kickstarter": "Engine", "Exhaust": "Engine",
    "TailLamp": "Body",
}


def lamp_material(assets, tools, name, color, glow_color, metal, roughness):
    package = f"{CHETAK_DESTINATION}/{name}"
    material = (assets.load_asset(package) if assets.does_asset_exist(package)
                else tools.create_asset(name, CHETAK_DESTINATION, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create {package}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    for property_id, value, top in (
        (unreal.MaterialProperty.MP_BASE_COLOR, color, -190),
        (unreal.MaterialProperty.MP_METALLIC, metal, -80),
        (unreal.MaterialProperty.MP_ROUGHNESS, roughness, 30),
    ):
        cls = unreal.MaterialExpressionConstant if isinstance(value, float) else unreal.MaterialExpressionConstant3Vector
        node = editor.create_material_expression(material, cls, -310, top)
        node.set_editor_property("r" if isinstance(value, float) else "constant", value)
        editor.connect_material_property(node, "", property_id)
    tint = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -500, 145)
    tint.set_editor_property("constant", glow_color)
    strength = editor.create_material_expression(material, unreal.MaterialExpressionScalarParameter, -500, 250)
    strength.set_editor_property("parameter_name", unreal.Name("LampGlow"))
    strength.set_editor_property("default_value", 0.0)
    emission = editor.create_material_expression(material, unreal.MaterialExpressionMultiply, -260, 155)
    editor.connect_material_expressions(tint, "", emission, "A")
    editor.connect_material_expressions(strength, "", emission, "B")
    editor.connect_material_property(emission, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save {package}.")
    return material


def slot_for(mesh, material_label):
    for slot in mesh.get_editor_property("static_materials"):
        if material_label in (str(slot.get_editor_property("imported_material_slot_name")),
                              str(slot.get_editor_property("material_slot_name"))):
            return slot.get_editor_property("material_slot_name")
    raise ValueError(f"{mesh.get_name()} has no independent {material_label} slot.")


def configure_chetak_mirror(assets, tools, profile, mirror, record):
    directory = "/Game/Ranwar/Vehicles/Licensed/royal_enfield_bullet_350"
    package = f"{directory}/M_RearViewMirror"
    material = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if material is None:
        name = "M_RearViewMirror"
        package = f"{CHETAK_DESTINATION}/{name}"
        material = (assets.load_asset(package) if assets.does_asset_exist(package)
                    else tools.create_asset(name, CHETAK_DESTINATION, unreal.Material, unreal.MaterialFactoryNew()))
        if not isinstance(material, unreal.Material):
            raise RuntimeError(f"Could not create {package}.")
        editor = unreal.MaterialEditingLibrary
        editor.delete_all_material_expressions(material)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        sample = editor.create_material_expression(material, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0)
        sample.set_editor_property("parameter_name", unreal.Name("RearViewTexture"))
        sample.set_editor_property("texture", assets.load_asset("/Engine/EngineResources/Black"))
        sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
                                   if sample.get_editor_property("texture").get_editor_property("srgb")
                                   else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        editor.connect_material_property(sample, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        editor.recompile_material(material)
        if not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save {package}.")
    lens = unreal.RanwarVehicleMirrorLens()
    lens.set_editor_property("material_slot", slot_for(mirror, record["slot"]))
    lens.set_editor_property("center", vector(record["center_fork_unreal_cm"], -15.0, 15.0))
    normal = record["normal_fork_unreal"]
    if normal[0] > -.5 or not math.isclose(sum(value * value for value in normal), 1, abs_tol=1.0e-4):
        raise ValueError("Expected a rear-facing Chetak mirror normal.")
    lens.set_editor_property("normal", vector(normal, -1.0, 1.0))
    profile.set_editor_property("mirror_lenses", [lens])
    profile.set_editor_property("mirror_material", material)


def configure_chetak(assets, tools, profile, directory):
    manifest = read_json(directory / "vehicle.json")
    parts = manifest["parts"]
    if set(manifest["service_parts"]) != CHETAK_PARTS.keys() or len(manifest["service_parts"]) != len(CHETAK_PARTS):
        raise ValueError("The Chetak service assembly is incomplete.")
    service_meshes = load_parts(assets, tools, directory, CHETAK_DESTINATION, parts, CHETAK_PARTS)
    frames = {"Body": profile.get_editor_property("body"), "Fork": profile.get_editor_property("fork")}
    wheels = {name: profile.get_editor_property(prop)
              for name, prop in (("FrontWheel", "front_wheel"), ("RearWheel", "rear_wheel"))}
    whole = manifest["whole"]
    shared = directory / "Chetak.glb"
    with shared.open("rb") as stream:
        if (shared.stat().st_size != whole["bytes"]
                or hashlib.file_digest(stream, "sha256").hexdigest() != whole["sha256"]):
            raise ValueError("The shared Chetak finishes differ from the Blender export.")
    bounds, names, _ = _source_mesh_info(shared, verify_materials=True)
    finishes = _mesh_finishes(shared, bounds, names, assets, tools,
                              CHETAK_DESTINATION + "_AssemblyFinishes", family="Chetak")
    # Interchange can create the material instances without writing their packages.
    for name, finish in finishes.items():
        if not assets.save_loaded_asset(finish, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save the shared Chetak finish {name}.")
    for name, mesh in {**frames, **wheels, **service_meshes}.items():
        slots = mesh.get_editor_property("static_materials")
        for index, slot in enumerate(slots):
            source = _source_slot_name(slot, finishes)
            mesh.set_material(index, finishes[source])
        if not slots or not assets.save_loaded_asset(mesh):
            raise RuntimeError(f"Could not refit the shared Chetak finish to {name}.")
    unreal.log(f"Chetak shared finish refitted to four rig meshes and {len(service_meshes)} service modules.")

    modules = []
    for name, parent in CHETAK_PARTS.items():
        record = parts[name]
        if record["parent"] != parent:
            raise ValueError(f"Unexpected Chetak service parent for {name}.")
        part = unreal.RanwarVehicleServicePart()
        part.set_editor_property("part_id", unreal.Name(name))
        if parent in CHETAK_PARTS:
            part.set_editor_property("parent_part_id", unreal.Name(parent))
        part.set_editor_property("mesh", service_meshes[name])
        base = parts[parent]["pivot_unreal_cm"]
        part.set_editor_property("relative_pivot", vector(
            [point - origin for point, origin in zip(record["pivot_unreal_cm"], base, strict=True)], -150, 150))
        part.set_editor_property("follows_fork", parent == "Fork")
        modules.append(part)
    profile.set_editor_property("service_parts", modules)

    optical = manifest["optics"]
    configure_chetak_mirror(assets, tools, profile, service_meshes["Mirror"], optical["mirror"])
    lamps = unreal.RanwarClassicLampProfile()
    lamps.set_editor_property("beam_offset", vector(optical["headlamp_offset_cm"], -15, 15))
    lamps.set_editor_property("reflector_slot", slot_for(service_meshes["Headlamp"], optical["reflector_slot"]))
    lamps.set_editor_property("reflector_material", lamp_material(
        assets, tools, "M_ChetakHeadlamp", unreal.LinearColor(0.58, 0.61, 0.58, 1.0),
        unreal.LinearColor(5.2, 3.7, 2.35, 1.0), .82, .22))
    lamps.set_editor_property("tail_slot", slot_for(service_meshes["TailLamp"], optical["tail_slot"]))
    lamps.set_editor_property("tail_material", lamp_material(
        assets, tools, "M_ChetakTailStop", unreal.LinearColor(0.51, 0.028, 0.018, 1.0),
        unreal.LinearColor(5.0, 0.25, 0.11, 1.0), .09, .22))
    profile.set_editor_property("classic_lamps", lamps)

    power = manifest["powertrain"]
    drive = unreal.RanwarChetakDriveProfile()
    for key, lo, hi in (("rated_power_w", 3500, 7500), ("rated_power_rpm", 4200, 6500),
                        ("peak_torque_nm", 7, 14), ("peak_torque_rpm", 2400, 4500)):
        drive.set_editor_property(key, scalar(power[key], lo, hi))
    ratios = [scalar(ratio, 4, 20) for ratio in power["gear_ratios"]]
    if len(ratios) != 4 or sorted(set(ratios), reverse=True) != ratios:
        raise ValueError("Expected four decreasing Chetak engine-to-wheel ratios.")
    drive.set_editor_property("gear_ratios", ratios)
    profile.set_editor_property("chetak_drive", drive)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError("Could not save the Chetak mechanical and optical setup.")


def install_stable_mesh(assets, tools, directory, name, destination, triangle_budget):
    path = directory / f"{name}.glb"
    document = _read_glb(path)
    triangles = sum(document["accessors"][primitive["indices"]]["count"] // 3
                    for mesh in document["meshes"] for primitive in mesh["primitives"])
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    receipt = {"triangles": triangles, "sha256": digest}
    _verified_visual_glb(directory, name, receipt, triangle_budget=triangle_budget, material_budget=12)
    package = f"{destination}/{name}"
    mesh = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if isinstance(mesh, unreal.StaticMesh):
        if assets.get_metadata_tag(mesh, "SourceSHA256") == digest:
            return mesh
        mesh = _reimport_detailed_mesh(mesh, path, destination)
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        mesh.set_editor_property("lod_group", "SmallProp")
    else:
        mesh = _import_visual_part(tools, assets, directory, name, receipt, destination=destination,
                                   triangle_budget=triangle_budget, material_budget=12)
    if mesh.get_path_name().split(".", 1)[0] != package and not assets.rename_loaded_asset(mesh, package):
        raise RuntimeError(f"Could not install {name} at the runtime package {package}.")
    assets.set_metadata_tag(mesh, "SourceSHA256", digest)
    if not assets.save_loaded_asset(mesh):
        raise RuntimeError(f"Could not save the stable runtime package for {name}.")
    return mesh


def import_hatchback(generated, assets, tools):
    directory = (generated / "mint-teal-compact-hatchback").resolve(strict=True)
    for part, budget in (("Body", 29000), ("Wheel", 3200)):
        name = f"MintTealHatchback{part}"
        mesh = install_stable_mesh(assets, tools, directory, name, HATCHBACK_DESTINATION, budget)
        bounds = mesh.get_bounding_box()
        size = bounds.max - bounds.min
        if part == "Body" and not (310 < size.x < 460 and 130 < size.y < 205 and 115 < size.z < 185):
            raise ValueError(f"Unexpected hatchback body scale or axes: {bounds}")
        if part == "Wheel" and not (42 < size.x < 85 and 10 < size.y < 32 and 42 < size.z < 85):
            raise ValueError(f"Unexpected hatchback wheel scale or axes: {bounds}")
        unreal.log(f"Indian intake {name}: {size.x:.1f} x {size.y:.1f} x {size.z:.1f} cm.")


def import_minivan(generated, assets, tools):
    directory = generated / "mint-boxy-minivan-v001"
    path = directory / "MintBoxyMinivan.glb"
    if not path.is_file():
        return
    mesh = install_stable_mesh(assets, tools, directory, "MintBoxyMinivan", MINIVAN_DESTINATION, 30000)
    bounds = mesh.get_bounding_box()
    size = bounds.max - bounds.min
    if not (300 < size.x < 390 and 125 < size.y < 175 and 145 < size.z < 205 and abs(bounds.min.z) < 2.0):
        raise ValueError(f"Unexpected parked minivan scale or road pivot: {bounds}")
    unreal.load_module("StaticMeshEditor")
    mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if mesh_editor is None:
        raise RuntimeError("Could not initialize collision editing for the parked minivan.")
    mesh_editor.remove_collisions(mesh)
    if mesh_editor.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX) < 0:
        raise RuntimeError("Could not create the parked minivan collision box.")
    if not assets.save_loaded_asset(mesh):
        raise RuntimeError("Could not save the parked minivan.")


def main(root):
    generated = (root / "assets/generated").resolve(strict=True)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    visual_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    if visual_class is None:
        raise RuntimeError("Build the Ranwar native module before importing the vehicle intake.")
    chetak = make_profile(assets, tools, visual_class, generated, CHETAK_ID, CHETAK_SPECS)
    configure_chetak(assets, tools, chetak, (generated / CHETAK_ID).resolve(strict=True))
    import_hatchback(generated, assets, tools)
    install_delivery(root)
    import_minivan(generated, assets, tools)
    unreal.log("Saved Indian intake scooter profiles and articulated traffic hatchback.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    main(project.parent)
