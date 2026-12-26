"""Import the original Ranwar arrival coach and the baked civilian meshes."""

import hashlib
import json
from pathlib import Path
import struct

import unreal

DESTINATION = "/Game/Ranwar/Arrival"
ASSETS = ("BestBus", "AnjaliKurta", "Pedestrian", "Farah", "Nitin", "Leena", "Iqbal", "Ravi", "Kavita")
BUS_PARTS = (
    "BestBusBody",
    "BestBusWheelFrontLeft", "BestBusWheelFrontRight", "BestBusWheelRearLeft", "BestBusWheelRearRight",
    "BestBusDoorFront", "BestBusDoorRear",
)
WIPER_PARTS = ("BestBusWiperLeft", "BestBusWiperRight")
COACH_PARTS = {
    "BestBus": (BUS_PARTS, WIPER_PARTS),
    "BestDoubleDecker": (
        ("BestDoubleDeckerBody", "BestDoubleDeckerWheelFrontLeft", "BestDoubleDeckerWheelFrontRight",
         "BestDoubleDeckerWheelRearLeft", "BestDoubleDeckerWheelRearRight"),
        ("BestDoubleDeckerWiperLeft", "BestDoubleDeckerWiperRight"),
    ),
}


def _source_mesh_info(path, *, verify_materials=False, ground_pivot=True):
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError(f"Incomplete arrival GLB: {path}")
        magic, version, size, json_length, kind = struct.unpack("<4sIII4s", header)
        if (magic, version, size, kind) != (b"glTF", 2, path.stat().st_size, b"JSON") or json_length > size - 20:
            raise ValueError(f"Invalid arrival GLB header: {path}")
        data = json.loads(stream.read(json_length))
    meshes = data.get("meshes", [])
    buffers = data.get("buffers", [])
    if (len(meshes) != 1 or len(buffers) != 1 or "uri" in buffers[0]
            or any("bufferView" not in image or "uri" in image for image in data.get("images", []))
            or data.get("skins") or data.get("animations")):
        raise ValueError(f"Expected one self-contained static arrival mesh: {path}")
    primitives = meshes[0]["primitives"]
    positions = [data["accessors"][primitive["attributes"]["POSITION"]] for primitive in primitives]
    # Interchange converts the authored GLB coordinates from metres to centimetres.
    axes = (0, 2, 1)
    lower = tuple(min(position["min"][axis] for position in positions) * 100.0 for axis in axes)
    upper = tuple(max(position["max"][axis] for position in positions) * 100.0 for axis in axes)
    if (ground_pivot and abs(lower[2]) > 1.0) or any(stop <= start for start, stop in zip(lower, upper)):
        raise ValueError(f"Missing model volume or incorrect ground pivot in {path}.")
    expected_materials = ()
    if verify_materials:
        materials = data.get("materials", [])
        indices = [primitive.get("material") for primitive in primitives]
        if any(type(index) is not int or not 0 <= index < len(materials) for index in indices):
            raise ValueError(f"Arrival GLB has a missing material reference: {path}")
        expected_materials = tuple(materials[index].get("name") for index in indices)
        if (any(not isinstance(name, str) or not name for name in expected_materials)
                or len(set(expected_materials)) != len(expected_materials)):
            raise ValueError(f"Arrival GLB must give every section a distinct material name: {path}")
    triangles = sum(data["accessors"][primitive.get("indices", primitive["attributes"]["POSITION"])]["count"] // 3
                    for primitive in primitives)
    return (*lower, *upper), expected_materials, triangles


def _verify_mesh(mesh, name, expected, expected_materials=(), *, unused_material_slots=()):
    if not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"Expected a static mesh for {name}.")
    box = mesh.get_bounding_box()
    actual = (box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z)
    if any(abs(value - reference) > 1.0 for value, reference in zip(actual, expected)):
        raise RuntimeError(f"Imported {name} scale, heading, or pivot differs from its source GLB.")
    slots = [slot for index, slot in enumerate(mesh.get_editor_property("static_materials"))
             if index not in unused_material_slots]
    if not slots or any(slot.get_editor_property("material_interface") is None for slot in slots):
        raise RuntimeError(f"Missing original material assignments for {name}.")
    if expected_materials:
        expected_names = set(expected_materials)
        verified = set()
        for slot in slots:
            source_name = _source_slot_name(slot, expected_names)
            material = slot.get_editor_property("material_interface").get_name()
            if source_name in verified or source_name != material:
                raise RuntimeError(f"Wrong arrival finish on {name}: source slot {source_name!r} binds {material!r}.")
            verified.add(source_name)
        if verified != expected_names:
            raise RuntimeError(f"Missing arrival finishes on {name}: {sorted(expected_names - verified)}.")
        unreal.log(f"Verified all {len(verified)} source finish names and bindings on {name}.")
    unreal.log(f"Ranwar arrival asset {name}: {len(slots)} material slots, source bounds and pivot verified.")


def _source_slot_name(slot, expected_names):
    imported = str(slot.get_editor_property("imported_material_slot_name"))
    label = str(slot.get_editor_property("material_slot_name"))
    if imported in expected_names:
        return imported
    if label in expected_names:
        return label
    raise RuntimeError(f"Ranwar arrival mesh lost source material slot {imported!r} / {label!r}.")


def _import_mesh(path, destination, asset_tools, *, replace=False):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(path))
    task.set_editor_property("destination_path", destination)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", replace)
    task.set_editor_property("replace_existing_settings", replace)
    task.set_editor_property("save", False)
    asset_tools.import_asset_tasks([task])
    imported = task.get_objects()
    meshes = [asset for asset in imported if isinstance(asset, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one imported static mesh from {path}, got {len(meshes)}.")
    return meshes[0], imported


def _mesh_finishes(path, bounds, expected_materials, assets, asset_tools, destination, *, family="Bus"):
    # Interchange's mesh reimport can skip material factories. A fresh import
    # in a directory unique to the GLB creates the real source instances first.
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()[:16]
    destination = f"{destination}/{family}Finishes_{digest}"
    expected_names = set(expected_materials)
    materials = {}
    if assets.does_directory_exist(destination):
        for package in assets.list_assets(destination, recursive=True, include_folder=False):
            short_name = package.rsplit(".", 1)[-1]
            if short_name in expected_names:
                material = assets.load_asset(package)
                if isinstance(material, unreal.MaterialInterface):
                    materials[short_name] = material
    if materials.keys() == expected_names:
        return materials
    staging_mesh, imported = _import_mesh(path, destination, asset_tools)
    _verify_mesh(staging_mesh, f"{path.stem} source finishes", bounds, expected_materials)
    for slot in staging_mesh.get_editor_property("static_materials"):
        material = slot.get_editor_property("material_interface")
        materials[material.get_name()] = material
    for asset in imported:
        if isinstance(asset, unreal.Texture) and not assets.save_loaded_asset(asset):
            raise RuntimeError(f"Could not save {path.stem} texture {asset.get_name()}.")
    return materials


def import_ranwar_arrival(source, *, refresh_bus=False, moving_bus_parts=False, destination=DESTINATION,
                          coach="BestBus"):
    source = Path(source).resolve(strict=True)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    if refresh_bus:
        body_parts, wiper_parts = COACH_PARTS[coach]
        wipers = tuple(name for name in wiper_parts if (source / f"{name}.glb").is_file()) if moving_bus_parts else ()
        if wipers and wipers != wiper_parts:
            raise ValueError("The BEST coach export requires both windshield wipers.")
        names = (coach, *body_parts, *wipers) if moving_bus_parts else (coach,)
    elif any((source / f"{name}.glb").is_file() for name in BUS_PARTS):
        import_ranwar_arrival(source, refresh_bus=True, moving_bus_parts=True, destination=destination)
        names = ASSETS[1:]
    else:
        names = ASSETS
    inputs = {name: source / f"{name}.glb" for name in names}
    sources = {name: _source_mesh_info(path, verify_materials=refresh_bus, ground_pivot=not refresh_bus or name == coach)
               for name, path in inputs.items()}
    if refresh_bus:
        base_materials = set(sources[coach][1])
        for name, (_, materials, _) in sources.items():
            if set(materials) - base_materials:
                raise ValueError(f"{name} introduces a material absent from the complete BEST coach.")
        bus_bounds, bus_materials, _ = sources[coach]
        finishes = _mesh_finishes(inputs[coach], bus_bounds, bus_materials, assets, asset_tools, destination)
        for material in finishes.values():
            if not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not save the BEST finish {material.get_name()}.")

    for name, path in inputs.items():
        package = f"{destination}/{name}"
        bounds, materials, source_triangles = sources[name]
        if assets.does_asset_exist(package) and not refresh_bus:
            _verify_mesh(assets.load_asset(package), name, bounds, materials)
            continue
        mesh, _ = _import_mesh(path, destination, asset_tools, replace=refresh_bus)
        if refresh_bus:
            for index, slot in enumerate(mesh.get_editor_property("static_materials")):
                mesh.set_material(index, finishes[_source_slot_name(slot, finishes)])
            # DX11 uses Nanite's reduced fallback, which distorts the cab's close-up geometry.
            nanite = mesh.get_editor_property("nanite_settings")
            if nanite.get_editor_property("enabled"):
                nanite.set_editor_property("enabled", False)
                mesh.set_editor_property("nanite_settings", nanite)
            near_triangles = mesh.get_num_triangles(0)
            if near_triangles < source_triangles * 0.98:
                raise RuntimeError(f"BEST DX11 mesh {name} retained {near_triangles}/{source_triangles} near triangles.")
            unreal.log(f"BEST DX11 mesh {name}: {near_triangles}/{source_triangles} near triangles.")
        _verify_mesh(mesh, name, bounds, materials)
        if mesh.get_path_name().split(".", 1)[0] != package and not assets.rename_loaded_asset(mesh, package):
            raise RuntimeError(f"Could not put imported arrival asset at {package}.")
        if refresh_bus:
            if not assets.save_loaded_asset(mesh):
                raise RuntimeError(f"Could not save the refreshed Ranwar arrival asset {name}.")

    if not refresh_bus and not assets.save_directory(destination):
        raise RuntimeError("Could not save the Ranwar arrival meshes and finishes.")
    if refresh_bus and destination != DESTINATION:
        unreal.log(f"Saved the BEST bus meshes at {destination}.")
    else:
        unreal.log("Refreshed the walkable Ranwar arrival bus." if refresh_bus
                   else "Saved the Ranwar arrival bus and eight civilian meshes.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    import_ranwar_arrival(project.parent / "builds" / "local" / "unreal-ranwar" / "arrival")
