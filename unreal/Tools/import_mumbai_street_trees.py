"""Install the six ground-pivoted Ranwar street trees into the Model Library."""

import hashlib
import json
from pathlib import Path
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_ranwar_arrival import _import_mesh, _mesh_finishes, _source_mesh_info, _source_slot_name, _verify_mesh


SOURCE = Path("assets/generated/mumbai-street-trees-v001")
LIBRARY = "/Game/ModelLibrary/MumbaiStreetTrees"
COLLISION_MODE = "DecorativeWithOptionalTrunkProxy"
VARIANTS = {"CoconutPalm", "BroadleafSpreading", "BroadleafMature", "BroadleafUpright",
            "BroadleafOrnamental", "BroadleafAiry"}


def _source_models(root):
    root = Path(root).resolve(strict=True)
    directory = (root / SOURCE).resolve(strict=True)
    if not directory.is_relative_to(root):
        raise ValueError(f"Street tree sources resolve outside the project: {directory}.")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    variants = manifest["variants"]
    if manifest["schema"] != 1 or {item["folder"] for item in variants} != VARIANTS or len(variants) != len(VARIANTS):
        raise ValueError(f"Unexpected street tree catalog at {directory}.")
    for item in variants:
        folder = item["folder"]
        name = f"SM_MumbaiTree_{folder}"
        source = (directory / f"{name}.glb").resolve(strict=True)
        destination = f"{LIBRARY}/{folder}"
        if (source.parent != directory or item["name"] != name or item["file"] != source.name
                or item["native_path"] != f"{destination}/{name}/StaticMeshes/{name}"):
            raise ValueError(f"Unexpected file or package for {folder}.")
        with source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        bounds, finishes, triangles = _source_mesh_info(source, verify_materials=True, ground_pivot=False)
        if (digest != item["sha256"] or triangles != item["triangles"] or len(finishes) != 2
                or not -100.0 < bounds[2] <= 0.0 or abs(bounds[5] - item["height_m"] * 100.0) > 0.1):
            raise ValueError(f"Model geometry differs from the street tree catalog for {name}.")
        yield item, name, source, destination, digest, bounds, finishes


def _clear_generated_collision(mesh, mesh_editor):
    simple_count = mesh_editor.get_simple_collision_count(mesh)
    if simple_count < 0 or (simple_count > 0 and not mesh_editor.remove_collisions(mesh)):
        raise RuntimeError(f"Could not clear automatic collision from {mesh.get_name()}.")
    # The default importer hull encloses the entire crown. Restrict queries to
    # the empty simple geometry so decorative copies leave walkways clear.
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property("body_setup", body)
    mesh.set_editor_property("customized_collision", True)
    if mesh_editor.get_simple_collision_count(mesh) != 0:
        raise RuntimeError(f"Unexpected collision hull on decorative tree {mesh.get_name()}.")


def import_mumbai_street_trees(root):
    models = list(_source_models(root))
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    unreal.load_module("StaticMeshEditor")
    mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    saved = {}
    shared_finishes = {}
    for item, name, source, destination, digest, bounds, names in models:
        package = item["native_path"]
        mesh = assets.load_asset(package) if assets.does_asset_exist(package) else None
        if mesh is not None and not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f"The Model Library path {package} is occupied by a different asset type.")
        refresh_model = mesh is None or assets.get_metadata_tag(mesh, "SourceSHA256") != digest
        if refresh_model:
            refresh = mesh is not None
            finishes = {}
            if refresh and set(names) - shared_finishes.keys():
                finishes = _mesh_finishes(source, bounds, names, assets, tools, destination, family="Tree")
            mesh, imported = _import_mesh(source, destination, tools, replace=refresh)
            if mesh.get_path_name().split(".", 1)[0] != package:
                raise RuntimeError(f"The tree mesh did not import to {package}.")
            needs_textures = False
            for index, slot in enumerate(mesh.get_editor_property("static_materials")):
                slot_name = _source_slot_name(slot, names)
                if slot_name not in shared_finishes:
                    material = finishes.get(slot_name) or slot.get_editor_property("material_interface")
                    shared_finishes[slot_name] = material
                    needs_textures |= material in imported
                    if not assets.save_loaded_asset(material):
                        raise RuntimeError(f"Could not save the tree material {slot_name}.")
                mesh.set_material(index, shared_finishes[slot_name])
            if needs_textures:
                for asset in imported:
                    if isinstance(asset, unreal.Texture) and not assets.save_loaded_asset(asset):
                        raise RuntimeError(f"Could not save the tree texture {asset.get_name()}.")
            nanite = mesh_editor.get_nanite_settings(mesh)
            if nanite.enabled:
                nanite.enabled = False
                mesh_editor.set_nanite_settings(mesh, nanite)
            _verify_mesh(mesh, name, bounds, names)
            assets.set_metadata_tag(mesh, "SourceSHA256", digest)
            assets.set_metadata_tag(mesh, "TreeVariant", item["display_name"])
            assets.set_metadata_tag(mesh, "Pivot", "Trunk centre at ground grade")
        else:
            _verify_mesh(mesh, name, bounds, names)
            for slot in mesh.get_editor_property("static_materials"):
                shared_finishes.setdefault(_source_slot_name(slot, names), slot.get_editor_property("material_interface"))
        previous_mode = assets.get_metadata_tag(mesh, "CollisionMode")
        if refresh_model or previous_mode != COLLISION_MODE or mesh_editor.get_simple_collision_count(mesh) != 0:
            _clear_generated_collision(mesh, mesh_editor)
            assets.set_metadata_tag(mesh, "CollisionMode", COLLISION_MODE)
            if not assets.save_loaded_asset(mesh):
                raise RuntimeError(f"Could not save the tree mesh at {package}.")
        saved[item["style"]] = mesh
    unreal.log(f"Saved or verified {len(saved)} street tree meshes in {LIBRARY}.")
    return saved


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
    import_mumbai_street_trees(project.parent)
