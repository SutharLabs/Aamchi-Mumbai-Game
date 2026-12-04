"""Import original asset studies and adopted references into an editor library."""

import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import unreal


LIBRARY = "/Game/ModelLibrary"
BEST_BUS_SOURCE = Path("assets/generated/best-bus-classic-v001")
BEST_BUS_LIBRARY = f"{LIBRARY}/BestBusClassic"
DOUBLE_DECKER_SOURCE = Path("assets/generated/best-double-decker-v001")
DOUBLE_DECKER_LIBRARY = f"{LIBRARY}/BestDoubleDecker"
FEEDER_PILLAR_NAME = "MumbaiOutdoorElectricalFeederPillar"
FEEDER_PILLAR_SOURCE = Path("assets/generated/mumbai-outdoor-electrical-feeder-pillar-v001")
FEEDER_PILLAR_LIBRARY = f"{LIBRARY}/{FEEDER_PILLAR_NAME}"


def _study_sources(root):
    queue = json.loads((root / "jobs" / "night-queue.json").read_text(encoding="utf-8"))
    for job in queue["jobs"]:
        name = job["id"]
        if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None:
            raise ValueError(f"Invalid model-study identifier {name!r}.")
        relative = f"assets/generated/{name}/model.glb"
        if relative in job["outputs"]:
            yield name.replace("-", "_"), root / relative
    yield "IndianStreetShop", root / "prototype" / "world" / "props" / "indian_street_shop.glb"
    bridge = root / "builds" / "local" / "unreal-pilot" / "sea-link-main-span.glb"
    if bridge.is_file():
        yield "BandraWorliSeaLinkStudy", bridge


def _embedded_glb_digest(path):
    content = path.read_bytes()
    if len(content) < 20:
        raise ValueError(f"Truncated GLB {path}.")
    magic, version, total, json_length, kind = struct.unpack_from("<4sIII4s", content)
    if (magic, version, total, kind) != (b"glTF", 2, len(content), b"JSON") or json_length > total - 20:
        raise ValueError(f"Invalid GLB {path}.")
    scene = json.loads(content[20:20 + json_length])
    if not scene.get("meshes") or any("uri" in part for key in ("buffers", "images") for part in scene.get(key, [])):
        raise ValueError(f"Expected self-contained model geometry in {path}.")
    return hashlib.sha256(content).hexdigest()


def import_best_bus_library(source):
    _import_coach_library(source, "BestBus", BEST_BUS_LIBRARY)


def import_best_double_decker_library(source):
    _import_coach_library(source, "BestDoubleDecker", DOUBLE_DECKER_LIBRARY)


def _import_coach_library(source, coach, destination):
    from import_ranwar_arrival import COACH_PARTS, import_ranwar_arrival

    source = source.resolve(strict=True)
    body_parts, wipers = COACH_PARTS[coach]
    digests = {name: _embedded_glb_digest(source / f"{name}.glb")
               for name in (coach, *body_parts, *wipers)}
    manifest = json.loads((source / f"{coach}-pivots.json").read_text(encoding="utf-8"))
    if set(manifest["pivots_cm"]) != set((*body_parts[1:], *wipers)):
        raise ValueError("The BEST bus pivot manifest must cover every moving mesh.")

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    packages = {name: f"{destination}/{name}" for name in digests}
    meshes = {name: assets.load_asset(package) if assets.does_asset_exist(package) else None
              for name, package in packages.items()}
    if any(not isinstance(mesh, unreal.StaticMesh) or assets.get_metadata_tag(mesh, "SourceSHA256") != digests[name]
           for name, mesh in meshes.items()):
        import_ranwar_arrival(source, refresh_bus=True, moving_bus_parts=True, destination=destination, coach=coach)
        for name, package in packages.items():
            mesh = assets.load_asset(package)
            assets.set_metadata_tag(mesh, "SourceSHA256", digests[name])
            if not assets.save_loaded_asset(mesh):
                raise RuntimeError(f"Could not save the BEST model library receipt for {name}.")
    unreal.log(f"Model library {destination.rsplit('/', 1)[-1]}: {len(digests)} static meshes.")


def import_feeder_pillar(root, mesh_editor=None):
    """Import the blank mesh and its placeable, individually numbered Blueprint."""
    from import_ranwar_arrival import _import_mesh, _mesh_finishes, _source_mesh_info, _source_slot_name, _verify_mesh

    root = root.resolve(strict=True)
    directory = (root / FEEDER_PILLAR_SOURCE).resolve()
    if not directory.is_relative_to(root):
        raise ValueError("Outdoor electrical feeder pillar source resolves outside the project.")
    if not directory.is_dir():
        return None
    source = (directory / "mumbai-outdoor-electrical-feeder-pillar-blank-v001.glb").resolve(strict=True)
    if source.parent != directory:
        raise ValueError("Outdoor electrical feeder pillar GLB resolves outside its model folder.")
    digest = _embedded_glb_digest(source)
    bounds, materials, _ = _source_mesh_info(source, verify_materials=True)
    name = f"{FEEDER_PILLAR_NAME}Blank"
    destination = FEEDER_PILLAR_LIBRARY
    package = f"{destination}/{name}"
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mesh = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if mesh is not None and not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"The Model Library asset {package} must be a static mesh.")
    refresh = mesh is None or assets.get_metadata_tag(mesh, "SourceSHA256") != digest
    first_import = mesh is None
    if first_import:
        mesh, _ = _import_mesh(source, destination, tools)
        if mesh.get_path_name().split(".", 1)[0] != package and not assets.rename_loaded_asset(mesh, package):
            raise RuntimeError(f"Could not give the outdoor electrical feeder pillar its Model Library path {package}.")
    elif refresh:
        # Refresh finishes explicitly. An Interchange mesh reimport can skip material factories.
        finishes = _mesh_finishes(source, bounds, materials, assets, tools, destination, family=name)
        mesh, _ = _import_mesh(source, destination, tools, replace=True)
        if mesh.get_path_name().split(".", 1)[0] != package:
            raise RuntimeError(f"The updated outdoor electrical feeder pillar did not keep its library path {package}.")
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            mesh.set_material(index, finishes[_source_slot_name(slot, materials)])
        for material in finishes.values():
            if not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not save a outdoor electrical feeder pillar finish for {package}.")
    _verify_mesh(mesh, name, bounds, materials)

    if mesh_editor is None:
        unreal.load_module("StaticMeshEditor")
        mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if mesh_editor is None:
        raise RuntimeError("The Model Library could not initialize StaticMeshEditorSubsystem.")
    collision_count = mesh_editor.get_simple_collision_count(mesh)
    if refresh or collision_count == 0:
        if collision_count > 0 and not mesh_editor.remove_collisions(mesh):
            raise RuntimeError(f"Could not replace the outdoor electrical feeder pillar collision for {package}.")
        if mesh_editor.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX) < 0:
            raise RuntimeError(f"Could not add a simple collision box for {package}.")
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
        mesh.set_editor_property("body_setup", body)
        mesh.set_editor_property("customized_collision", True)
        nanite = mesh_editor.get_nanite_settings(mesh)
        if nanite.enabled:
            nanite.enabled = False
            mesh_editor.set_nanite_settings(mesh, nanite)
        assets.set_metadata_tag(mesh, "SourceSHA256", digest)
        saved = assets.save_directory(destination) if first_import else assets.save_loaded_asset(mesh)
        if not saved:
            raise RuntimeError(f"Could not save the outdoor electrical feeder pillar at {package}.")
    blueprint_name = f"BP_{FEEDER_PILLAR_NAME}"
    blueprint_path = f"{destination}/{blueprint_name}"
    parent_class = unreal.RanwarOutdoorElectricalFeederPillar.static_class()
    blueprint = assets.load_asset(blueprint_path) if assets.does_asset_exist(blueprint_path) else None
    if blueprint is None:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", parent_class)
        blueprint = tools.create_asset(blueprint_name, destination, unreal.Blueprint, factory)
        if not isinstance(blueprint, unreal.Blueprint) or not assets.save_loaded_asset(blueprint):
            raise RuntimeError(f"Could not save the placeable feeder pillar at {blueprint_path}.")
    if not isinstance(blueprint, unreal.Blueprint) or blueprint.generated_class() is None:
        raise RuntimeError(f"Invalid placeable feeder pillar at {blueprint_path}.")
    defaults = unreal.get_default_object(blueprint.generated_class())
    if not isinstance(defaults, unreal.RanwarOutdoorElectricalFeederPillar):
        raise RuntimeError(f"The placeable feeder pillar at {blueprint_path} has the wrong parent class.")
    unreal.log(f"Model library {FEEDER_PILLAR_NAME}: placeable numbered Blueprint, blank mesh with box collision, source SHA256 {digest}.")
    return blueprint


def import_model_library(root):
    from import_ranwar_vehicles import import_cargo_rickshaw, import_detailed_vehicles

    root = root.resolve(strict=True)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    total = 0
    for name, path in _study_sources(root):
        path = path.resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError(f"Model is outside the project: {path}.")
        digest = _embedded_glb_digest(path)
        destination = f"{LIBRARY}/{name}"
        existing = []
        if assets.does_directory_exist(destination):
            existing = [assets.load_asset(item) for item in assets.list_assets(destination, recursive=True)]
        meshes = [asset for asset in existing if isinstance(asset, unreal.StaticMesh)]
        if not meshes or any(assets.get_metadata_tag(mesh, "SourceSHA256") != digest for mesh in meshes):
            task = unreal.AssetImportTask()
            task.set_editor_property("filename", str(path))
            task.set_editor_property("destination_path", destination)
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", True)
            tools.import_asset_tasks([task])
            meshes = [item for item in task.get_objects() if isinstance(item, unreal.StaticMesh)]
            if not meshes:
                raise RuntimeError(f"Expected static mesh assets from {path}.")
            for mesh in meshes:
                assets.set_metadata_tag(mesh, "SourceSHA256", digest)
            if not assets.save_directory(destination):
                raise RuntimeError(f"Could not save model library group {destination}.")
        unreal.log(f"Model library {name}: {len(meshes)} static meshes.")
        total += 1
    bus_source = root / BEST_BUS_SOURCE
    if bus_source.is_dir():
        import_best_bus_library(bus_source)
        total += 1
    double_decker_source = root / DOUBLE_DECKER_SOURCE
    if double_decker_source.is_dir():
        import_best_double_decker_library(double_decker_source)
        total += 1
    total += import_detailed_vehicles(root, library_only=True)
    if import_cargo_rickshaw(root) is not None:
        total += 1
    if import_feeder_pillar(root) is not None:
        total += 1
    from import_mumbai_street_trees import SOURCE as STREET_TREE_SOURCE, import_mumbai_street_trees
    if (root / STREET_TREE_SOURCE).is_dir():
        import_mumbai_street_trees(root)
        total += 1
    from import_mumbai_street_furniture_blueprints import import_mumbai_street_furniture_blueprints
    from import_mumbai_streetlights import SOURCE as STREETLIGHT_SOURCE
    from import_mumbai_traffic_signals import ASSET_ID as TRAFFIC_SIGNAL_SOURCE
    if (root / STREETLIGHT_SOURCE).is_dir() and (root / "assets" / "generated" / TRAFFIC_SIGNAL_SOURCE).is_dir():
        import_mumbai_street_furniture_blueprints(root)
        total += 2
    unreal.log(f"Ranwar model library ready with {total} source groups.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    sys.path.insert(0, str(project / "Tools"))
    import_model_library(project.parent)
