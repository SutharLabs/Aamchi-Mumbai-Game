"""Install the verified Ranwar ATM and shutter as reusable Unreal fixtures."""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_mumbai_street_furniture_blueprints import blueprint_defaults
from import_ranwar_arrival import _import_mesh, _mesh_finishes, _source_mesh_info, _source_slot_name, _verify_mesh


ASSET_ID = "mumbai-bank-fixtures-v001"
LIBRARY = "/Game/ModelLibrary/MumbaiAtm"
MESH_LIBRARY = f"{LIBRARY}/Meshes"
ATM_BLUEPRINT = "BP_MumbaiAtm"
ATM = "MumbaiAtm"
SHUTTER = "MumbaiBankShutter"
HEADER_SLOT = "atm_header"
NATIVE_BOUNDS_CM = {
    ATM: (-33.0, -36.5, 0.0, 33.0, 36.5, 168.0),
    SHUTTER: (-3.2, -90.0, -120.0, 3.9, 90.0, 120.0),
}
SOURCE_TOLERANCE_CM = 0.001
IMPORT_TOLERANCE_CM = 0.05


@dataclass(frozen=True)
class SourceFixture:
    path: Path
    digest: str
    bounds: tuple
    materials: tuple


def _matches_bounds(first, second, tolerance):
    return len(first) == len(second) and all(
        math.isclose(a, b, rel_tol=0.0, abs_tol=tolerance) for a, b in zip(first, second, strict=True)
    )


def _verify_source_origin(path, name):
    with path.open("rb") as stream:
        # The shared source reader has already validated this GLB header.
        stream.seek(12)
        length, = struct.unpack("<I", stream.read(4))
        stream.seek(20)
        glb = json.loads(stream.read(length))
    nodes = glb.get("nodes", [])
    if (len(nodes) != 1 or nodes[0].get("name") != name or nodes[0].get("mesh") != 0
            or any(key in nodes[0] for key in ("translation", "rotation", "scale", "matrix", "children"))):
        raise ValueError(f"{name} must have one identity transform at its authored pivot.")
    if name == ATM:
        header = next(p for p in glb["meshes"][0]["primitives"]
                      if glb["materials"][p["material"]]["name"] == HEADER_SLOT)
        position = glb["accessors"][header["attributes"]["POSITION"]]
        face_and_center = (position["max"][0] * 100, (position["min"][1] + position["max"][1]) * 50)
        if not _matches_bounds(face_and_center, (32.9, 158.0), SOURCE_TOLERANCE_CM):
            raise ValueError("The ATM header face does not align with the native label.")


def _read_sources(root):
    directory = (root / "assets/generated" / ASSET_ID).resolve(strict=True)
    if not directory.is_relative_to(root):
        raise ValueError("Bank fixtures resolve outside the game checkout.")
    receipt = (directory / "manifest.json").resolve(strict=True)
    if receipt.parent != directory:
        raise ValueError("The bank fixture manifest resolves outside its asset directory.")
    manifest = json.loads(receipt.read_text(encoding="utf-8"))
    models = manifest.get("models", {})
    if (manifest.get("asset_id") != ASSET_ID or manifest.get("units") != "metres"
            or manifest.get("axes", {}).get("glb") != {"forward": "+X", "up": "+Y"}
            or manifest.get("axes", {}).get("native_unreal") !=
            {"forward": "+X", "up": "+Z", "bounds_units": "centimetres"}
            or manifest.get("atm", {}).get("header_material_slot") != HEADER_SLOT
            or manifest.get("atm", {}).get("label_native_cm") != [34.3, 0.0, 158.0]
            or manifest.get("shutter", {}).get("face_width_height_cm") != [180.0, 240.0]
            or set(models) != set(NATIVE_BOUNDS_CM)):
        raise ValueError("Unexpected bank fixture manifest or actor socket contract.")

    sources = {}
    for name, canonical_bounds in NATIVE_BOUNDS_CM.items():
        record = models[name]
        filename = f"{name}.glb"
        path = (directory / filename).resolve(strict=True)
        if record.get("file") != filename or path.parent != directory:
            raise ValueError(f"Unexpected bank fixture path for {name}.")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != record.get("sha256") or path.stat().st_size != record.get("bytes"):
            raise ValueError(f"Bank fixture {name} differs from its verified manifest.")

        bounds, materials, triangles = _source_mesh_info(path, verify_materials=True, ground_pivot=name == ATM)
        receipt_bounds = tuple(value for point in record["native_bounds_cm"] for value in point)
        section_counts = record["material_sections"]
        if (not _matches_bounds(bounds, canonical_bounds, SOURCE_TOLERANCE_CM)
                or not _matches_bounds(bounds, receipt_bounds, SOURCE_TOLERANCE_CM)
                or triangles != record["triangles"] or triangles != sum(section_counts.values())
                or set(materials) != set(section_counts) or name == ATM and HEADER_SLOT not in materials):
            raise ValueError(f"Bank fixture {name} geometry differs from its actor or manifest.")
        _verify_source_origin(path, name)
        sources[name] = SourceFixture(path, digest, bounds, materials)
    return sources


def _verify_imported_mesh(mesh, name, source):
    _verify_mesh(mesh, name, source.bounds, source.materials)
    box = mesh.get_bounding_box()
    actual = (box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z)
    if not _matches_bounds(actual, source.bounds, IMPORT_TOLERANCE_CM):
        raise RuntimeError(f"Imported bank fixture {name} has a shifted pivot or bounds: {actual}.")
    if name == ATM:
        slots = mesh.get_editor_property("static_materials")
        if sum(str(slot.get_editor_property("material_slot_name")) == HEADER_SLOT for slot in slots) != 1:
            raise RuntimeError("The ATM must expose exactly one native atm_header material slot.")


def _configure_visual_mesh(mesh, editor):
    changed = False
    settings = editor.get_nanite_settings(mesh)
    if settings.enabled:
        settings.enabled = False
        editor.set_nanite_settings(mesh, settings)
        changed = True
    if editor.get_simple_collision_count(mesh):
        if not editor.remove_collisions(mesh):
            raise RuntimeError(f"Could not clear generated collision on {mesh.get_path_name()}.")
        changed = True
    # The native actors own the cabinet blocker and movable shutter blocker.
    body = mesh.get_editor_property("body_setup")
    trace_flag = unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
    if body.get_editor_property("collision_trace_flag") != trace_flag:
        body.set_editor_property("collision_trace_flag", trace_flag)
        mesh.set_editor_property("body_setup", body)
        changed = True
    if not mesh.get_editor_property("customized_collision"):
        mesh.set_editor_property("customized_collision", True)
        changed = True
    if editor.get_nanite_settings(mesh).enabled or editor.get_simple_collision_count(mesh):
        raise RuntimeError(f"Unexpected Nanite or mesh collision on {mesh.get_path_name()}.")
    return changed


def _load_fixture(name, source, assets, tools, editor):
    package = f"{MESH_LIBRARY}/{name}/StaticMeshes/{name}"
    previous = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if previous is not None and not isinstance(previous, unreal.StaticMesh):
        raise RuntimeError(f"The bank fixture path already holds a different asset: {package}.")
    refresh = previous is None or assets.get_metadata_tag(previous, "SourceSHA256") != source.digest
    mesh = previous
    if refresh:
        # Interchange reimports can keep old bindings. Resolve fresh source finishes before replacing the mesh.
        finishes = None
        if previous is not None:
            finishes = _mesh_finishes(source.path, source.bounds, source.materials, assets, tools,
                                       f"{LIBRARY}/Finishes", family=name)
        mesh, _ = _import_mesh(source.path, MESH_LIBRARY, tools, replace=previous is not None)
        if mesh.get_path_name().split(".", 1)[0] != package:
            raise RuntimeError(f"The bank fixture did not import to its stable path {package}.")
        if finishes:
            for index, slot in enumerate(mesh.get_editor_property("static_materials")):
                mesh.set_material(index, finishes[_source_slot_name(slot, finishes)])
        _verify_imported_mesh(mesh, name, source)
        for slot in mesh.get_editor_property("static_materials"):
            finish = slot.get_editor_property("material_interface")
            if not assets.save_loaded_asset(finish):
                raise RuntimeError(f"Could not save bank fixture finish {finish.get_path_name()}.")
        assets.set_metadata_tag(mesh, "SourceSHA256", source.digest)
    else:
        _verify_imported_mesh(mesh, name, source)
    settings_changed = _configure_visual_mesh(mesh, editor)
    if (refresh or settings_changed) and not assets.save_loaded_asset(mesh):
        raise RuntimeError(f"Could not save bank fixture {package}.")
    return mesh


def import_ranwar_bank_fixtures(root):
    """Return the placeable native-backed ATM Blueprint and centered shutter static mesh."""
    sources = _read_sources(Path(root).resolve(strict=True))
    unreal.load_module("StaticMeshEditor")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if assets is None or editor is None or tools is None:
        raise RuntimeError("The Ranwar bank fixtures require the Unreal static mesh editor.")
    cabinet = _load_fixture(ATM, sources[ATM], assets, tools, editor)
    shutter = _load_fixture(SHUTTER, sources[SHUTTER], assets, tools, editor)
    blueprint, defaults, created = blueprint_defaults(assets, tools, LIBRARY, ATM_BLUEPRINT, unreal.RanwarAtm)
    component = defaults.get_editor_property("cabinet")
    if (created or defaults.get_editor_property("cabinet_model") != cabinet
            or component.get_editor_property("static_mesh") != cabinet):
        defaults.set_editor_property("cabinet_model", cabinet)
        component.set_static_mesh(cabinet)
        if not assets.save_loaded_asset(blueprint, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save the ATM Blueprint at {blueprint.get_path_name()}.")
    if (defaults.get_editor_property("cabinet_model") != cabinet
            or component.get_editor_property("static_mesh") != cabinet):
        raise RuntimeError("The native ATM Blueprint did not retain the cabinet mesh.")
    unreal.log("Ranwar bank fixtures verified the ATM Blueprint, all finish slots, and the centered shutter.")
    return blueprint, shutter


if __name__ == "__main__":
    import_ranwar_bank_fixtures(Path(__file__).resolve().parents[2])
