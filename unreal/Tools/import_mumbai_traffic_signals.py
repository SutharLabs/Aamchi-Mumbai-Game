"""Import the original modular Mumbai traffic signal fixture into the Unreal Model Library."""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_ranwar_arrival import _import_mesh, _mesh_finishes, _source_mesh_info, _source_slot_name, _verify_mesh


ASSET_ID = "mumbai-traffic-signal-v001"
DESTINATION = "/Game/ModelLibrary/MumbaiTrafficSignal"
FINISHES = "/Game/SignalMaterials"
PARTS = {
    "head": ("head", "Head"),
    "pole_roadside": ("pole-roadside", "Roadside"),
    "pole_cantilever": ("pole-cantilever", "Cantilever"),
    "lens_red": ("lens-red", "Red"),
    "lens_amber": ("lens-amber", "Amber"),
    "lens_green": ("lens-green", "Green"),
    "lens_green_left": ("lens-green-left", "GreenLeft"),
}
OPTICS = ("red", "amber", "green", "green_left")


def _native_vector(point):
    if len(point) != 3 or any(not math.isfinite(value) for value in point):
        raise ValueError(f"Invalid signal mount coordinate {point!r}.")
    x, up, depth = point
    return unreal.Vector(x * 100.0, depth * 100.0, up * 100.0)


def _read_models(root):
    root = Path(root).resolve(strict=True)
    directory = (root / "assets" / "generated" / ASSET_ID).resolve(strict=True)
    if not directory.is_relative_to(root):
        raise ValueError(f"Traffic signal source resolves outside the project: {directory}.")
    manifest_path = (directory / f"{ASSET_ID}-receipt.json").resolve(strict=True)
    if manifest_path.parent != directory:
        raise ValueError("Traffic signal receipt must be in its verified source folder.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("asset") != ASSET_ID or manifest.get("units") != "metres"
            or manifest.get("axes") != {"up": "+Y", "lens_facing": "-Z", "arm": "+X"}
            or set(manifest.get("head_mounts", {})) != {"roadside", "cantilever"}
            or set(manifest.get("lens_mounts_from_head", {})) != set(OPTICS[:-1])):
        raise ValueError("Traffic signal receipt does not define the expected axes and sockets.")
    records = {entry["file"]: entry for entry in manifest["exports"]}
    models = {}
    for key, (name, group) in PARTS.items():
        path = (directory / f"{ASSET_ID}-{name}.glb").resolve(strict=True)
        if path.parent != directory:
            raise ValueError(f"Traffic signal module must be in its verified source folder: {path}.")
        record = records[path.name]
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != record["sha256"] or path.stat().st_size != record["bytes"]:
            raise ValueError(f"The traffic signal GLB differs from its export receipt: {path}.")
        bounds, materials, triangles = _source_mesh_info(
            path, verify_materials=True, ground_pivot=key.startswith("pole_")
        )
        if triangles != record["triangles"] or len(record["nodes"]) != 1:
            raise ValueError(f"Unexpected geometry in verified traffic signal module {path.name}.")
        models[key] = (path, group, record["nodes"][0], digest, bounds, materials)
    return manifest, models


def _load_module(assets, tools, editor, destination, spec):
    path, group, node, digest, bounds, materials = spec
    folder = f"{destination}/{group}"
    # Keep Interchange's deterministic source package so GLB revisions update in place.
    package = f"{folder}/{path.stem}/StaticMeshes/{path.stem}"
    prior = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if prior is not None and not isinstance(prior, unreal.StaticMesh):
        raise RuntimeError(f"The traffic signal library path {package} is already used by another asset.")

    if prior is not None and assets.get_metadata_tag(prior, "SourceSHA256") == digest:
        _verify_mesh(prior, node, bounds, materials)
        return prior

    # Reimporting a mesh alone can leave outdated textures assigned to the current package.
    finishes = _mesh_finishes(path, bounds, materials, assets, tools, FINISHES, family="") if prior else None
    if finishes:
        for material in finishes.values():
            if not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not save the source traffic signal finish {material.get_path_name()}.")
    mesh, _ = _import_mesh(path, folder, tools, replace=prior is not None)
    if mesh.get_path_name().split(".", 1)[0] != package:
        raise RuntimeError(f"Traffic signal module did not import to {package}.")
    if finishes:
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            mesh.set_material(index, finishes[_source_slot_name(slot, finishes)])
    _verify_mesh(mesh, node, bounds, materials)
    nanite = editor.get_nanite_settings(mesh)
    if nanite.enabled:
        nanite.enabled = False
        editor.set_nanite_settings(mesh, nanite)
    # The caller supplies a grounded pole blocker. An automatic box around the
    # full cantilever would block the road under its elevated arm.
    if editor.get_simple_collision_count(mesh) and not editor.remove_collisions(mesh):
        raise RuntimeError(f"Could not clear automatic collision on {package}.")
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property("customized_collision", True)
    assets.set_metadata_tag(mesh, "SourceSHA256", digest)
    if not assets.save_directory(folder):
        raise RuntimeError(f"Could not save the traffic signal module at {package}.")
    return mesh


def _optic_texture(mesh):
    material = mesh.get_material(0)
    if not isinstance(material, unreal.MaterialInstanceConstant):
        raise RuntimeError(f"Expected an imported GLB optic material for {mesh.get_path_name()}.")
    for entry in material.get_editor_property("texture_parameter_values"):
        name = str(entry.get_editor_property("parameter_info").get_editor_property("name"))
        if name in {"BaseColorTexture", "DiffuseTexture"}:
            texture = entry.get_editor_property("parameter_value")
            if isinstance(texture, unreal.Texture2D):
                return texture
    raise RuntimeError(f"The traffic signal optic lost its embedded LED texture: {mesh.get_path_name()}.")


def import_mumbai_traffic_signals(root, *, destination=DESTINATION):
    """Return separate meshes, LED textures and centimetre sockets in Unreal's local axes.

    Local +Z points up, -Y faces approaching drivers and +X follows the mast arm.
    The pole foot, head center and each lens rim center are the meshes' pivots.
    """
    manifest, records = _read_models(root)
    unreal.load_module("StaticMeshEditor")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if assets is None or editor is None:
        raise RuntimeError("The traffic signal library requires the Unreal static mesh editor.")
    bundle = {key: _load_module(assets, tools, editor, destination, spec) for key, spec in records.items()}
    bundle["optic_textures"] = {key: _optic_texture(bundle[f"lens_{key}"]) for key in OPTICS}
    bundle["head_mounts_cm"] = {key: _native_vector(value) for key, value in manifest["head_mounts"].items()}
    bundle["lens_mounts_cm"] = {
        key: _native_vector(value) for key, value in manifest["lens_mounts_from_head"].items()
    }
    bundle["lens_mounts_cm"]["green_left"] = bundle["lens_mounts_cm"]["green"]
    bundle["lens_forward"] = unreal.Vector(0.0, -1.0, 0.0)
    bundle["arm_direction"] = unreal.Vector(1.0, 0.0, 0.0)
    unreal.log(f"Mumbai traffic signal library ready with {len(records)} verified static meshes at {destination}.")
    return bundle


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    import_mumbai_traffic_signals(project.parent)
