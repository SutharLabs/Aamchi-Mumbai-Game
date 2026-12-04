"""Import the reusable Bandra streetlight assemblies into the Unreal Model Library."""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_ranwar_arrival import _import_mesh, _mesh_finishes, _source_mesh_info, _source_slot_name, _verify_mesh


SOURCE = Path("assets/generated/mumbai-streetlights-v001")
LIBRARY = "/Game/ModelLibrary/MumbaiStreetlights"
FINISHES = "/Game/StreetlightMaterials"
PROFILE_NAME = "MumbaiRoadwayCutoff"
PROFILE_DIRECTORY = f"{LIBRARY}/Photometry"
ROADWAY_INNER_CONE = 67.0
ROADWAY_OUTER_CONE = 74.0
STYLES = {
    "curb_single": ("CurbSingle", "curb-single", 1),
    "median_twin": ("MedianTwin", "median-twin", 2),
    "bandra_fork": ("BandraFork", "bandra-fork", 3),
}


@dataclass(frozen=True)
class StreetlightAsset:
    mesh: unreal.StaticMesh
    lens: unreal.StaticMesh
    emitters_cm: tuple[tuple[float, float, float], ...]
    footing_cm: tuple[float, float, float]
    shaft_height_cm: float
    shaft_radius_cm: float


def _read_source(root):
    directory = (root / SOURCE).resolve(strict=True)
    if not directory.is_relative_to(root):
        raise ValueError("The Mumbai streetlight source must be inside the project.")
    manifest_path = (directory / "manifest.json").resolve(strict=True)
    if manifest_path.parent != directory:
        raise ValueError("The streetlight manifest must be inside the model folder.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    models = manifest["models"]
    if manifest["units"] != "metres" or len(models) != len(STYLES):
        raise ValueError("Expected the three Mumbai streetlight assemblies in metres.")
    return directory, {model["static_mesh"]: model for model in models}


def _model_file(directory, filename):
    path = (directory / filename).resolve(strict=True)
    if path.parent != directory or path.suffix.lower() != ".glb":
        raise ValueError("Streetlight GLB must stay inside the model folder.")
    return path


def _asset_path(asset):
    return asset.get_path_name().split(".", 1)[0]


def _save(asset_system, asset):
    if not asset_system.save_loaded_asset(asset):
        raise RuntimeError(f"Could not save {_asset_path(asset)}.")


def import_roadway_profile(root=None):
    """Import one original angular distribution shared by every roadway lamp."""
    root = (Path(root) if root is not None else Path(__file__).resolve().parents[2]).resolve(strict=True)
    directory, _ = _read_source(root)
    source = (directory / f"{PROFILE_NAME}.ies").resolve(strict=True)
    if source.parent != directory:
        raise ValueError("Streetlight photometry source must stay in the model folder.")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    package = f"{PROFILE_DIRECTORY}/{PROFILE_NAME}"
    previous = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if previous is not None:
        if not isinstance(previous, unreal.TextureLightProfile):
            raise RuntimeError(f"Expected a texture light profile at {package}.")
        if assets.get_metadata_tag(previous, "SourceSHA256") == digest:
            return previous

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(source))
    task.set_editor_property("destination_path", PROFILE_DIRECTORY)
    task.set_editor_property("destination_name", PROFILE_NAME)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", previous is not None)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    profiles = [asset for asset in task.get_objects() if isinstance(asset, unreal.TextureLightProfile)]
    if len(profiles) != 1 or _asset_path(profiles[0]) != package:
        raise RuntimeError(f"Could not import the original roadway IES profile at {package}.")
    profile = profiles[0]
    assets.set_metadata_tag(profile, "SourceSHA256", digest)
    _save(assets, profile)
    return profile


def roadway_radius(emitter_height_cm):
    return round(2.4 * emitter_height_cm / 50.0) * 50.0


def _existing_mesh(assets, folder, asset_name):
    if not assets.does_directory_exist(folder):
        return None
    matches = [path for path in assets.list_assets(folder, recursive=True, include_folder=False)
               if path.rsplit(".", 1)[-1].rsplit("/", 1)[-1].casefold() == asset_name.casefold()
               and "Finishes_" not in path]
    if len(matches) > 1:
        raise RuntimeError(f"The streetlight Library has more than one mesh named {asset_name} in {folder}.")
    return assets.load_asset(matches[0]) if matches else None


def _load_mesh(path, folder, name, assets, asset_tools, mesh_editor, *, pole):
    bounds, expected, _ = _source_mesh_info(path, verify_materials=True, ground_pivot=pole)
    if not pole and expected != ("Streetlight_DynamicLens",):
        raise ValueError(f"Expected material slot zero to drive the lens in {path.name}.")
    if pole and bounds[3] <= 180.0:
        raise ValueError(f"The primary bracket on {path.name} must extend along positive X.")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    # Interchange may put different asset types in subfolders of the import path.
    # Keep its native package so reimport updates references to the existing mesh.
    mesh = _existing_mesh(assets, folder, path.stem)
    if mesh is not None and not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"The existing asset at {_asset_path(mesh)} is not a static mesh.")
    if mesh is not None and assets.get_metadata_tag(mesh, "SourceSHA256") == digest:
        _verify_mesh(mesh, name, bounds, expected)
        return mesh

    if mesh is None:
        mesh, imported = _import_mesh(path, folder, asset_tools)
        package = _asset_path(mesh)
        if not package.startswith(f"{folder}/") or mesh.get_name().casefold() != path.stem.casefold():
            raise RuntimeError(f"Unexpected streetlight package {package} while importing {path.name}.")
        for asset in imported:
            if isinstance(asset, (unreal.MaterialInterface, unreal.Texture)):
                _save(assets, asset)
    else:
        package = _asset_path(mesh)
        finishes = _mesh_finishes(path, bounds, expected, assets, asset_tools, FINISHES, family="")
        mesh, _ = _import_mesh(path, folder, asset_tools, replace=True)
        if _asset_path(mesh) != package:
            raise RuntimeError(f"Reimport did not replace the streetlight at {package}.")
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            mesh.set_material(index, finishes[_source_slot_name(slot, expected)])
        for material in finishes.values():
            _save(assets, material)

    _verify_mesh(mesh, name, bounds, expected)
    if mesh_editor.get_simple_collision_count(mesh) and not mesh_editor.remove_collisions(mesh):
        raise RuntimeError(f"Could not remove the automatic collision hull on {package}.")
    if pole:
        # A full convex hull would place an invisible obstruction below the cantilever.
        setup = mesh.get_editor_property("body_setup")
        setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        mesh.set_editor_property("body_setup", setup)
        mesh.set_editor_property("customized_collision", True)
    nanite = mesh_editor.get_nanite_settings(mesh)
    if nanite.enabled:
        nanite.enabled = False
        mesh_editor.set_nanite_settings(mesh, nanite)
    assets.set_metadata_tag(mesh, "SourceSHA256", digest)
    _save(assets, mesh)
    return mesh


def _unreal_lenses(record, count):
    lights = record["emitters_gltf_m"]
    if len(lights) != count or record["lens_material_slot"] != 0:
        raise ValueError("The lamp variant does not supply the expected optics.")
    positions = []
    for light in lights:
        x, up, z = light["position"]
        if (not all(isinstance(value, (float, int)) and math.isfinite(value) for value in (x, up, z))
                or not 1.0 < up < 20.0 or light["direction"] != [0, -1, 0]):
            raise ValueError("Invalid downward lighting location in the streetlight source.")
        # Interchange keeps the GLB X arm axis, swaps Y and Z, and converts to centimetres.
        positions.append((100.0 * x, 100.0 * z, 100.0 * up))
    if positions[0][0] <= 0:
        raise ValueError("The primary streetlight optic must point along +X.")
    return tuple(positions)


def import_mumbai_streetlights(root=None, mesh_editor=None):
    """Load the three body/lens pairs and their matching Unreal local light locations."""
    root = (Path(root) if root is not None else Path(__file__).resolve().parents[2]).resolve(strict=True)
    directory, records = _read_source(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if mesh_editor is None:
        unreal.load_module("StaticMeshEditor")
        mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if mesh_editor is None:
        raise RuntimeError("The Model Library could not initialize StaticMeshEditorSubsystem.")

    result = {}
    for key, (style, filename, count) in STYLES.items():
        name = f"SM_MumbaiStreetlight{style}"
        lens_name = f"{name}Lens"
        globe = f"mumbai-streetlight-{filename}-v001.glb"
        lens_file = f"mumbai-streetlight-{filename}-lens-v001.glb"
        record = records[name]
        if (record["file"], record["lens_file"], record["lens_mesh"]) != (globe, lens_file, lens_name):
            raise ValueError(f"The streetlight manifest does not match the files for {style}.")
        emitters = _unreal_lenses(record, count)
        destination = f"{LIBRARY}/{style}"
        body = _load_mesh(_model_file(directory, globe), destination, name, assets, tools, mesh_editor, pole=True)
        lens = _load_mesh(_model_file(directory, lens_file), destination, lens_name, assets, tools, mesh_editor, pole=False)
        result[key] = StreetlightAsset(
            body, lens, emitters, tuple(value * 100.0 for value in record["base_collision_box_m"]),
            100.0 * record["shaft_collision_height_m"], 100.0 * record["shaft_collision_radius_m"],
        )
    unreal.log(f"Model library {LIBRARY} has {len(result)} grounded streetlight assemblies.")
    return result


if __name__ == "__main__":
    import_mumbai_streetlights()
