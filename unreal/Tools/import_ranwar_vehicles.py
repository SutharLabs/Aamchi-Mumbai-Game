"""Import Ranwar's vehicle bodies, articulated parts, and their materials."""

import hashlib
import json
import math
from pathlib import Path
import struct
import tempfile
import sys

import unreal

DESTINATION = "/Game/Ranwar/Vehicles"
VEHICLES = ("Hatchback", "Rickshaw", "Motorcycle", "Scooter")
VINISH_SOURCES = {
    "Scooter": "a52d8983c3ac2ad1a54ff88b762ff32e6b8a14cc95f78fc47b195090aab2675a",
    "Motorcycle": "7b36e3aab8a8cc908fad10ae58e3f6e23c5eaeed522a665953c1acfef3245631",
}
VINISH_PARTS = ("Body", "Fork", "FrontWheel", "RearWheel")
DETAILED_VEHICLES = {
    "Hatchback": ("wagonr-taxi-v001", DESTINATION),
    "Rickshaw": ("mumbai-bajaj-re-v001", DESTINATION),
    "TataAceGold": ("tata-ace-gold-v001", "/Game/ModelLibrary/TataAceGold"),
    "ErtigaTourM": ("ertiga-tour-m-v001", "/Game/ModelLibrary/ErtigaTourM"),
}


def _read_glb(source):
    with source.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError(f"Incomplete vehicle GLB: {source}")
        magic, version, total, json_length, kind = struct.unpack("<4sIII4s", header)
        if magic != b"glTF" or version != 2 or total != source.stat().st_size or kind != b"JSON":
            raise ValueError(f"Invalid vehicle GLB header: {source}")
        if json_length > total - len(header):
            raise ValueError(f"Invalid vehicle GLB metadata size: {source}")
        return json.loads(stream.read(json_length))


def _verify_glb(source):
    scene = _read_glb(source)
    meshes = scene.get("meshes", [])
    buffers = scene.get("buffers", [])
    if (len(meshes) != 1 or len(meshes[0].get("primitives", [])) < 2 or len(buffers) != 1
            or "uri" in buffers[0]
            or any("uri" in image or "bufferView" not in image for image in scene.get("images", []))
            or scene.get("skins") or scene.get("animations")):
        raise ValueError(f"Expected one self-contained static vehicle body with original finish slots: {source}")


def _verify_mesh(mesh, name):
    if not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"Expected a static vehicle mesh for {name}.")
    bounds = mesh.get_bounding_box()
    minimum, maximum = bounds.min, bounds.max
    length, width, height = maximum.x - minimum.x, maximum.y - minimum.y, maximum.z - minimum.z
    if abs(minimum.z) > 1.0 or not 140.0 < length < 500.0 or not 50.0 < width < length or not 70.0 < height < 250.0:
        raise RuntimeError(f"Unexpected orientation, scale, or ground pivot for {name}: {bounds}")
    materials = mesh.get_editor_property("static_materials")
    if len(materials) < 2 or any(slot.get_editor_property("material_interface") is None for slot in materials):
        raise RuntimeError(f"Missing original finish slots on {name}.")
    unreal.log(f"Ranwar vehicle {name}: {length:.1f} x {width:.1f} x {height:.1f} cm, {len(materials)} finishes.")


def _verified_visual_glb(directory, name, receipt, *, triangle_budget=50000, material_budget=10, require_images=True):
    path = (directory / f"{name}.glb").resolve()
    if not path.is_relative_to(directory) or not path.is_file():
        raise ValueError(f"Missing verified two-wheeler part {name}.")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != receipt["sha256"]:
            raise ValueError(f"Two-wheeler part hash changed: {name}.")
    data = _read_glb(path)
    meshes = data.get("meshes", [])
    images = data.get("images", [])
    buffers = data.get("buffers", [])
    if (len(meshes) != 1 or len(buffers) != 1 or "uri" in buffers[0] or (require_images and not images)
            or any("uri" in image or "bufferView" not in image for image in images)
            or data.get("animations") or data.get("skins")):
        raise ValueError(f"Unexpected two-wheeler part structure: {name}.")
    primitives = meshes[0]["primitives"]
    count = sum(data["accessors"][primitive["indices"]]["count"] // 3 for primitive in primitives)
    if count != receipt["triangles"] or not 0 < count <= triangle_budget or not 1 <= len(primitives) <= material_budget:
        raise ValueError(f"Two-wheeler visual budget exceeded: {name}.")
    return path


def _import_visual_part(asset_tools, assets, directory, name, receipt, *, destination=None,
                        triangle_budget=50000, material_budget=10, allow_cpu_access=False, require_images=True,
                        finish_slots=(), k7_baked_finishes=False, thar_paint_slots=()):
    path = _verified_visual_glb(directory, name, receipt, triangle_budget=triangle_budget,
                                material_budget=material_budget, require_images=require_images)
    destination = destination or f"{DESTINATION}/{name}"
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(path))
    task.set_editor_property("destination_path", destination)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    asset_tools.import_asset_tasks([task])
    meshes = [asset for asset in task.get_objects() if isinstance(asset, unreal.StaticMesh)]
    if len(meshes) != 1 or meshes[0].get_num_triangles(0) <= 0:
        raise RuntimeError(f"Could not import the visual geometry for {name}.")
    mesh = meshes[0]
    # GLB imports can enable Nanite by default and substitute a heavily reduced DX11 fallback.
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    if allow_cpu_access:
        mesh.set_editor_property("allow_cpu_access", True)
    if k7_baked_finishes or thar_paint_slots:
        family = "K7" if k7_baked_finishes else "Thar"
        _restore_baked_finishes(mesh, path, receipt["sha256"], name, destination, assets, asset_tools,
                                family=family, paint_slots=thar_paint_slots)
    else:
        # The built-in group applies during commandlet imports as well as in the editor.
        mesh.set_editor_property("lod_group", "SmallProp")
    lod_count = mesh.get_num_lods()
    if lod_count < 2:
        raise RuntimeError(f"Could not generate distance detail levels for {name}.")
    triangle_count = mesh.get_num_triangles(0)
    if triangle_count < receipt["triangles"] * 0.95:
        raise RuntimeError(f"DX11 near geometry lost detail on {name}: {triangle_count} triangles.")
    if finish_slots and not (k7_baked_finishes or thar_paint_slots):
        _bind_reviewed_finishes(mesh, path, finish_slots, name, destination, assets, asset_tools)
    if not assets.save_directory(destination):
        raise RuntimeError(f"Could not save the visual geometry and materials for {name}.")
    unreal.log(f"Ranwar two-wheeler {name}: {triangle_count} triangles, {lod_count} LODs.")
    return mesh


def _k7_finish_key(name):
    # Interchange converts spaces, slashes, and Blender's dot suffix to asset-safe names.
    return "".join(char if char.isascii() and (char.isalnum() or char in "_-") else "_"
                   for char in name).casefold()


def _k7_slot_key(slot, expected):
    imported = _k7_finish_key(str(slot.get_editor_property("imported_material_slot_name")))
    return imported if imported in expected else _k7_finish_key(str(slot.get_editor_property("material_slot_name")))


def _baked_import_slot_keys(mesh, editor, lod, expected):
    section_slots = set()
    slots = mesh.get_editor_property("static_materials")
    for section in range(mesh.get_num_sections(lod)):
        index = editor.get_lod_material_slot(mesh, lod, section)
        if not 0 <= index < len(slots):
            raise RuntimeError(f"{mesh.get_name()} LOD {lod} has invalid material slot {index}.")
        key = _k7_slot_key(slots[index], expected)
        if key not in expected:
            raise RuntimeError(f"{mesh.get_name()} LOD {lod} uses retired material slot {key!r}.")
        section_slots.add((index, key))
    if not section_slots:
        raise RuntimeError(f"{mesh.get_name()} LOD {lod} has no rendered sections.")
    return section_slots


def _keep_baked_appearance_maps_resident(material, descriptor, owner, textures, kinds):
    pbr = descriptor.get("pbrMetallicRoughness", {})
    mappings = (
        (pbr.get("baseColorTexture"), ("basecolortexture", "diffusetexture"), "color"),
        (pbr.get("metallicRoughnessTexture"), ("metallicroughnesstexture", "occlusionroughnessmetallictexture",
                                               "roughnesstexture"), "linear"),
        (descriptor.get("normalTexture"), ("normaltexture",), "normal"),
        (descriptor.get("emissiveTexture"), ("emissivetexture",), "color"),
        (descriptor.get("occlusionTexture"), ("occlusiontexture", "ambientocclusiontexture",
                                               "occlusionroughnessmetallictexture", "metallicroughnesstexture"),
         "linear"),
    )
    parameters = {}
    if isinstance(material, unreal.MaterialInstanceConstant):
        parameters = {
            str(value.get_editor_property("parameter_info").get_editor_property("name")).casefold():
            value.get_editor_property("parameter_value")
            for value in material.get_editor_property("texture_parameter_values")
        }
    for authored, aliases, usage in mappings:
        if authored is None:
            continue
        texture = next((parameters[key] for key in aliases if isinstance(parameters.get(key), unreal.Texture2D)), None)
        if texture is None or not texture.get_path_name().startswith(owner + "/"):
            raise RuntimeError(f"Missing private {usage} map on {material.get_name()}: {aliases}.")
        path = texture.get_path_name()
        if previous := kinds.get(path):
            if previous != usage:
                raise RuntimeError(f"Texture {path} serves incompatible map types.")
            continue
        kinds[path] = usage
        settings = {"srgb": usage == "color", "virtual_texture_streaming": False, "never_stream": True}
        if usage == "normal":
            settings["compression_settings"] = unreal.TextureCompressionSettings.TC_NORMALMAP
        for property_name, value in settings.items():
            if texture.get_editor_property(property_name) != value:
                texture.set_editor_property(property_name, value)
        if any(texture.get_editor_property(property_name) != value for property_name, value in settings.items()):
            raise RuntimeError(f"Could not configure {usage} texture {path}.")
        textures[path] = texture


def _write_baked_material_exchange(path, output, data, material_indices):
    """Import the source finishes on separate swatches so geometry is built only once."""
    with path.open("rb") as source:
        source.seek(12)
        json_length, _ = struct.unpack("<I4s", source.read(8))
        source.seek(json_length, 1)
        length, tag = struct.unpack("<I4s", source.read(8))
        if tag != b"BIN\x00":
            raise ValueError(f"Missing embedded vehicle material data in {path}.")
        binary = bytearray(source.read(length))
    preview = {key: data[key] for key in
               ("materials", "images", "samplers", "textures", "extensionsUsed", "extensionsRequired")
               if key in data}
    buffer_views = list(data["bufferViews"])
    accessors = []

    def accessor(content, component, size, values, **bounds):
        binary.extend(bytes(-len(binary) % 4))
        index = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(content)})
        binary.extend(content)
        accessors.append({"bufferView": index, "componentType": component, "count": size,
                          "type": values, **bounds})
        return len(accessors) - 1

    indices = accessor(struct.pack("<3H", 0, 1, 2), 5123, 3, "SCALAR", min=[0], max=[2])
    uv = accessor(struct.pack("<6f", 0, 0, 1, 0, 0, 1), 5126, 3, "VEC2")
    normal = accessor(struct.pack("<9f", *((0, 0, 1) * 3)), 5126, 3, "VEC3")
    primitives = []
    for slot, material in enumerate(sorted(material_indices)):
        x = 2.0 * slot
        coordinates = struct.pack("<9f", x, 0, 0, x + 1, 0, 0, x, 1, 0)
        position = accessor(coordinates, 5126, 3, "VEC3", min=[x, 0, 0], max=[x + 1, 1, 0])
        primitives.append({"attributes": {"POSITION": position, "NORMAL": normal, "TEXCOORD_0": uv},
                           "indices": indices, "material": material})

    binary.extend(bytes(-len(binary) % 4))
    preview.update(asset={"version": "2.0"}, scene=0, scenes=[{"nodes": [0]}],
                   nodes=[{"name": path.stem, "mesh": 0}], meshes=[{"primitives": primitives}],
                   accessors=accessors, bufferViews=buffer_views, buffers=[{"byteLength": len(binary)}])
    encoded = json.dumps(preview, separators=(",", ":")).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    with output.open("wb") as target:
        target.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(encoded) + len(binary), len(encoded), b"JSON"))
        target.write(encoded)
        target.write(struct.pack("<I4s", len(binary), b"BIN\x00"))
        target.write(binary)


def _restore_baked_finishes(mesh, path, digest, name, destination, assets, tools, *, family, paint_slots=()):
    from import_ranwar_arrival import _import_mesh

    data = _read_glb(path)
    indices = {primitive["material"] for primitive in data["meshes"][0]["primitives"]}
    descriptors = [data["materials"][index] for index in sorted(indices)]
    expected = {_k7_finish_key(descriptor["name"]): descriptor for descriptor in descriptors}
    if len(expected) != len(descriptors):
        raise ValueError(f"{family} {name} has ambiguous imported finish names.")
    painted = {_k7_finish_key(slot) for slot in paint_slots}
    if not painted <= expected.keys():
        raise ValueError(f"{family} {name} has unknown painted finish slots.")
    unreal.load_module("StaticMeshEditor")
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

    # Import materials from the exact exchange into a separate package. Interchange can keep
    # previous material instances when replacing geometry in the stable vehicle package.
    owner = f"{destination}_BakedFinishes/{name}_{digest[:16]}"
    finishes = {}
    packages = assets.list_assets(owner, recursive=True, include_folder=False) if assets.does_directory_exist(owner) else ()
    for package in packages:
        key = _k7_finish_key(package.rsplit(".", 1)[-1])
        if key in expected:
            material = assets.load_asset(package)
            if isinstance(material, unreal.MaterialInterface):
                finishes[key] = material
    if finishes.keys() != expected.keys():
        with tempfile.TemporaryDirectory(prefix="ranwar-baked-finishes-") as temporary:
            exchange = Path(temporary) / path.name
            _write_baked_material_exchange(path, exchange, data, indices)
            staging_mesh, _ = _import_mesh(exchange, owner, tools)
        finishes = {_k7_slot_key(slot, expected): slot.get_editor_property("material_interface")
                    for slot in staging_mesh.get_editor_property("static_materials")}
    if (finishes.keys() != expected.keys()
            or any(not isinstance(material, unreal.MaterialInterface)
                   or not material.get_path_name().startswith(owner + "/") for material in finishes.values())):
        raise RuntimeError(f"Could not import every baked {family} {name} finish in its source package.")

    # Reimport only replaces source LOD 0. Remove its old reductions before the same
    # asset regenerates the package's distance levels from the new geometry and slots.
    if (not editor.set_lod_group(mesh, "None", False)
            or (mesh.get_num_lods() > 1 and not editor.remove_lods(mesh))):
        raise RuntimeError(f"Could not clear stale {family} {name} distance LODs.")
    near = _baked_import_slot_keys(mesh, editor, 0, expected)
    if len(near) != len(expected) or {key for _, key in near} != expected.keys():
        raise RuntimeError(f"{family} {name} near sections do not match its baked finishes.")
    for index, key in sorted(near):
        mesh.set_material(index, finishes[key])
    if not editor.set_lod_group(mesh, "SmallProp", True):
        raise RuntimeError(f"Could not regenerate {family} {name} distance LODs.")
    stripe = _k7_finish_key("K7 / cream livery stripe")
    for lod in range(mesh.get_num_lods()):
        sections = _baked_import_slot_keys(mesh, editor, lod, expected)
        if stripe in expected and not any(key == stripe for _, key in sections):
            raise RuntimeError(f"K7 {name} LOD {lod} lost the cream livery stripe.")
        if not painted <= {key for _, key in sections}:
            raise RuntimeError(f"{family} {name} LOD {lod} lost a painted body section.")
        for index, key in sections:
            if mesh.get_material(index) != finishes[key]:
                raise RuntimeError(f"{family} {name} LOD {lod} did not retain baked finish {key}.")

    textures, kinds = {}, {}
    for key in sorted(painted or finishes.keys()):
        _keep_baked_appearance_maps_resident(finishes[key], expected[key], owner, textures, kinds)
    for asset in (*textures.values(), *finishes.values()):
        if not assets.save_loaded_asset(asset):
            raise RuntimeError(f"Could not save the baked {family} asset {asset.get_path_name()}.")
    assets.set_metadata_tag(mesh, f"{family}BakedFinishSourceSHA256", digest)
    unreal.log(f"{family} {name}: bound {len(finishes)} baked finishes across {mesh.get_num_lods()} LODs; "
               f"{len(textures)} resident maps ({sum(usage == 'normal' for usage in kinds.values())} normal maps).")


def _bind_reviewed_finishes(mesh, source, selected, name, destination, assets, tools):
    from import_ranwar_arrival import _mesh_finishes, _source_mesh_info

    bounds, expected, _triangles = _source_mesh_info(source, verify_materials=True, ground_pivot=False)
    if len(set(selected)) != len(selected) or any(label not in expected for label in selected):
        raise ValueError(f"Unknown or repeated reviewed finish on {name}.")
    # Geometry reimport can keep existing material instances. Import the actual
    # source finishes into a hash-specific directory and bind the reviewed slots.
    owner, folder = destination.rsplit("/", 1)
    materials = _mesh_finishes(source, bounds, expected, assets, tools,
                               f"{owner}/{folder}_SourceMaterials", family=name)
    rebound = set()
    for index, slot in enumerate(mesh.get_editor_property("static_materials")):
        label = str(slot.get_editor_property("imported_material_slot_name"))
        if label not in selected:
            continue
        material = materials[label]
        mesh.set_material(index, material)
        if mesh.get_material(index) != material or not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not bind and save {label} on {name}.")
        rebound.add(label)
    if rebound != set(selected):
        raise RuntimeError(f"Could not bind every reviewed finish on {name}.")
    unreal.log(f"Ranwar {name}: bound {len(rebound)} reviewed finishes from {source.name}.")


def import_activa_6g(repo):
    from build_activa_6g_visuals import DASHBOARD, FOLDER, MODEL, PARTS, PROFILE, prepare
    from build_activa_6g_visuals import __file__ as part_builder
    from import_licensed_vehicle_fleet import configure_bullet_instruments, configure_bullet_physics

    directory = repo / "builds/local/unreal-ranwar/vehicles/activa-6g"
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    profile_type = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    if profile_type is None:
        raise RuntimeError("The native Activa 6G visual profile class is unavailable.")
    profile_path = f"{DESTINATION}/{PROFILE}"
    profile = assets.load_asset(profile_path) if assets.does_asset_exist(profile_path) else None
    source_hash = _asset_digest(repo / FOLDER / MODEL)
    dashboard_hash = _asset_digest(repo / FOLDER / DASHBOARD)
    importer_hash = _asset_digest(Path(__file__))
    builder_hash = _asset_digest(Path(part_builder))
    profile_file = repo / f"unreal/Content/Ranwar/Vehicles/{PROFILE}.uasset"

    def record_import():
        directory.mkdir(parents=True, exist_ok=True)
        stamp = directory / "installed.json"
        temp = stamp.with_suffix(".json.tmp")
        grip = profile.get_editor_property("DriverRightGrip")
        inward = profile.get_editor_property("DriverRightGripInward")
        temp.write_text(json.dumps({"source_sha256": source_hash, "dashboard_sha256": dashboard_hash,
                                    "importer_sha256": importer_hash,
                                    "builder_sha256": builder_hash,
                                    "profile_sha256": _asset_digest(profile_file),
                                    "driver_right_grip_unreal_cm": [grip.x, grip.y, grip.z],
                                    "driver_right_grip_inward_unreal": [inward.x, inward.y, inward.z]})
                        + "\n", encoding="utf-8")
        temp.replace(stamp)

    if (profile is not None and assets.get_metadata_tag(profile, "SourceSHA256") == source_hash
            and assets.get_metadata_tag(profile, "DashboardSHA256") == dashboard_hash
            and assets.get_metadata_tag(profile, "ImporterSHA256") == importer_hash
            and assets.get_metadata_tag(profile, "PartBuilderSHA256") == builder_hash
            and all(profile.get_editor_property(part) for part in PARTS)
            and profile.get_editor_property("Body").get_editor_property("allow_cpu_access")):
        record_import()
        unreal.log(f"Ranwar Activa 6G profile already matches {source_hash}.")
        return profile

    entry = prepare(repo, directory)
    if entry["source_sha256"] != source_hash or entry["dashboard"]["dashboard_sha256"] != dashboard_hash:
        raise ValueError("The Activa source changed while generating native parts.")
    if profile is None:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", profile_type)
        profile = asset_tools.create_asset(PROFILE, DESTINATION, profile_type, factory)
    if profile is None or profile.get_class() != profile_type:
        raise RuntimeError(f"Could not prepare {profile_path}.")
    destination = f"{DESTINATION}/Activa6G"
    painted = ("Activa6G_Matte_Axis_Grey_panels",)
    finishes = {"Body": painted, "Fork": (*painted, "Activa6G_Matte_Axis_Grey_cowl",
                                         "Activa6G_Activa_analog_cluster_hand_painted_print")}
    meshes = {}
    for part in PARTS:
        mesh = _import_visual_part(asset_tools, assets, directory, "Activa6G" + part,
                                   entry["parts"][part], destination=destination,
                                   triangle_budget=85000, material_budget=20, allow_cpu_access=part == "Body",
                                   finish_slots=finishes.get(part, ()))
        profile.set_editor_property(part, mesh)
        meshes[part] = mesh
    for prop, key in (
        ("ForkPivot", "fork_pivot_cm"), ("FrontWheelPivot", "front_wheel_pivot_cm"),
        ("RearWheelPivot", "rear_wheel_pivot_cm"), ("DriverHip", "driver_hip_cm"),
        ("SteeringAxis", "steering_axis"),
    ):
        profile.set_editor_property(prop, unreal.Vector(*entry[key]))
    profile.set_editor_property("FrontWheelRadius", entry["front_wheel_radius_cm"])
    profile.set_editor_property("RearWheelRadius", entry["rear_wheel_radius_cm"])
    configure_bullet_instruments(assets, asset_tools, profile, directory, destination, meshes, entry["dashboard"])
    configure_bullet_physics(profile, entry["dashboard"]["physics"])
    grip = entry["dashboard"].get("right_grip_center_gltf_m")
    inward = entry["dashboard"].get("right_grip_inward_gltf")
    if grip is None and inward is None:
        profile.set_editor_property("DriverRightGrip", unreal.Vector())
        profile.set_editor_property("DriverRightGripInward", unreal.Vector())
    else:
        if (not isinstance(grip, list) or not isinstance(inward, list)
                or len(grip) != 3 or len(inward) != 3
                or not all(math.isfinite(value) for value in (*grip, *inward))
                or grip[2] <= 0.0 or inward[2] >= 0.0
                or not math.isclose(sum(value ** 2 for value in inward), 1.0, abs_tol=1.0e-5)):
            raise ValueError("The Activa requires a rider-right grip and a normalized inward axis.")
        profile.set_editor_property("DriverRightGrip", unreal.Vector(grip[0] * 100, grip[2] * 100, grip[1] * 100))
        profile.set_editor_property("DriverRightGripInward", unreal.Vector(inward[0], inward[2], inward[1]))
    assets.set_metadata_tag(profile, "SourceSHA256", source_hash)
    assets.set_metadata_tag(profile, "DashboardSHA256", dashboard_hash)
    assets.set_metadata_tag(profile, "ImporterSHA256", importer_hash)
    assets.set_metadata_tag(profile, "PartBuilderSHA256", builder_hash)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError(f"Could not save the native Activa asset at {profile_path}.")
    record_import()
    unreal.log(f"Ranwar Activa 6G profile saved: {profile_path}, source {source_hash}.")
    return profile


def _import_vinish_visuals(source, asset_tools, assets):
    directory = (source / "visuals").resolve()
    if not directory.is_dir():
        return
    manifest = (directory / "manifest.json").resolve()
    if not directory.is_relative_to(source) or not manifest.is_relative_to(directory):
        raise ValueError("Two-wheeler manifest resolves outside the vehicle exchange.")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if data["schema"] != 1 or set(data["vehicles"]) != set(VINISH_SOURCES):
        raise ValueError("The two-wheeler visual manifest does not contain the verified models.")
    profile_type = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    if profile_type is None:
        raise RuntimeError("The native Ranwar two-wheeler visual profile class is unavailable.")
    for kind, source_hash in VINISH_SOURCES.items():
        entry = data["vehicles"][kind]
        if entry["source_sha256"] != source_hash or set(entry["parts"]) != set(VINISH_PARTS):
            raise ValueError(f"Unapproved source or components for {kind} visual.")
        profile_name = f"{kind}VinishProfile"
        profile_path = f"{DESTINATION}/{profile_name}"
        profile = assets.load_asset(profile_path) if assets.does_asset_exist(profile_path) else None
        if profile is None:
            factory = unreal.DataAssetFactory()
            factory.set_editor_property("data_asset_class", profile_type)
            profile = asset_tools.create_asset(profile_name, DESTINATION, profile_type, factory)
        if profile is None or profile.get_class() != profile_type:
            raise RuntimeError(f"Could not prepare the visual profile for {kind}.")
        for part in VINISH_PARTS:
            name = f"{kind}Vinish{part}"
            mesh = _import_visual_part(asset_tools, assets, directory, name, entry["parts"][part])
            profile.set_editor_property(part, mesh)
        for prop, key in (
            ("ForkPivot", "fork_pivot_cm"), ("FrontWheelPivot", "front_wheel_pivot_cm"),
            ("RearWheelPivot", "rear_wheel_pivot_cm"), ("DriverHip", "driver_hip_cm"),
            ("SteeringAxis", "steering_axis"),
        ):
            values = entry[key]
            if len(values) != 3 or not all(math.isfinite(value) for value in values):
                raise ValueError(f"Invalid two-wheeler pivot {key} for {kind}.")
            profile.set_editor_property(prop, unreal.Vector(*values))
        for prop, key in (("FrontWheelRadius", "front_wheel_radius_cm"), ("RearWheelRadius", "rear_wheel_radius_cm")):
            radius = entry[key]
            if not 10.0 <= radius <= 60.0:
                raise ValueError(f"Invalid wheel radius {key} for {kind}.")
            profile.set_editor_property(prop, radius)
        if not assets.save_loaded_asset(profile):
            raise RuntimeError(f"Could not save the visual profile for {kind}.")
        unreal.log(f"Ranwar two-wheeler profile saved: {profile_path}.")


def _reimport_detailed_mesh(mesh, source, destination):
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source_data = unreal.InterchangeManager.create_source_data(str(source))
    options = unreal.ImportAssetParameters()
    options.set_editor_property("is_automated", True)
    options.set_editor_property("reimport_asset", mesh)
    imported = manager.import_asset(destination, source_data, options)
    if not imported or mesh not in imported:
        raise RuntimeError(f"Could not reimport the detailed vehicle at {mesh.get_path_name()}.")
    return mesh


def _wiper_sources(name, directory, body_bounds):
    manifest = (directory / f"{name}-wipers.json").resolve(strict=True)
    if manifest.parent != directory:
        raise ValueError(f"Wiper manifest for {name} resolves outside its model folder.")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    entries = data.get("wipers") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not 1 <= len(entries) <= 3 or data.get("schema") != 1:
        raise ValueError(f"Invalid wiper manifest for {name}.")
    known = {f"{name}Wiper{suffix}": position for position, suffixes in (
        ("front", ("Front", "FrontLeft", "FrontRight")), ("rear", ("Rear",))
    ) for suffix in suffixes}
    names = set()
    result = []
    for entry in entries:
        part = entry.get("part") if isinstance(entry, dict) else None
        if (not isinstance(part, str) or part not in known or part in names
                or known[part] != entry.get("position")):
            raise ValueError(f"Invalid or repeated wiper part on {name}.")
        names.add(part)
        pivot, axis = entry["pivot_cm"], entry["axis"]
        turn = entry["sweep_degrees"]
        if (any(not isinstance(values, list) or len(values) != 3
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in values)
                for values in (pivot, axis))
                or abs(math.hypot(*axis) - 1.0) > 0.02
                or type(turn) not in (int, float) or not 20.0 <= abs(turn) <= 160.0
                or any(not body_bounds[i] - 4.0 <= v <= body_bounds[i + 3] + 4.0 for i, v in enumerate(pivot))):
            raise ValueError(f"Invalid wiper transform or travel for {part}.")
        source = (directory / f"{part}.glb").resolve(strict=True)
        if source.parent != directory:
            raise ValueError(f"Wiper part {part} resolves outside its model folder.")
        result.append((part, source, pivot, axis, turn))
    return result


def _asset_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def enable_wagonr_impact_geometry(assets):
    mesh = assets.load_asset(f"{DESTINATION}/Hatchback")
    if not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError("Missing WagonR body for impact geometry.")
    if not mesh.get_editor_property("allow_cpu_access"):
        mesh.set_editor_property("allow_cpu_access", True)
        if not assets.save_loaded_asset(mesh):
            raise RuntimeError("Could not save WagonR impact geometry.")


def _ertiga_material_slots(mesh, source_materials):
    retired_name = "ErtigaTourM_IndicatorAmberPolycarbonate"

    def load_slots():
        slots = mesh.get_editor_property("static_materials")
        retired = {index for index, slot in enumerate(slots)
                   if retired_name not in source_materials
                   and all(str(slot.get_editor_property(prop)) == retired_name
                           for prop in ("imported_material_slot_name", "material_slot_name"))}
        return slots, retired

    slots, retired = load_slots()
    if not retired:
        return slots, retired, False

    unreal.load_module("StaticMeshEditor")
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

    def stale_lod():
        for lod in range(mesh.get_num_lods()):
            for section in range(mesh.get_num_sections(lod)):
                slot_index = editor.get_lod_material_slot(mesh, lod, section)
                if slot_index in retired and lod > 0:
                    return lod
                if slot_index in retired or not 0 <= slot_index < len(slots):
                    raise RuntimeError(f"Ertiga reimport has an invalid material slot {slot_index} on LOD {lod}, section {section}.")
        return None

    stale = stale_lod()
    if stale is not None:
        # Interchange can keep reductions from the old mesh even after replacing LOD 0.
        # Recreate the standard SmallProp reductions on the same referenced asset.
        if not (editor.set_lod_group(mesh, "None", False) and editor.remove_lods(mesh)
                and editor.set_lod_group(mesh, "SmallProp", True)):
            raise RuntimeError("Could not regenerate Ertiga distance LODs from its current LOD 0.")
        slots, retired = load_slots()
        if stale_lod() is not None:
            raise RuntimeError("Regenerated Ertiga distance LOD still references the retired amber lens.")
        unreal.log(f"Regenerated Ertiga SmallProp LODs from current LOD 0 after finding a stale slot on LOD {stale}.")
    if retired:
        unreal.log(f"Ertiga reimport retains unused retired indicator material slots {sorted(retired)}.")
    return slots, retired, stale is not None


def _import_mumbai_mesh(name, source, info, digest, destination, finishes, assets, tools, *, distance_lods):
    from import_ranwar_arrival import _import_mesh, _source_slot_name
    from import_ranwar_arrival import _verify_mesh as verify_source_mesh

    bounds, source_materials, triangles = info
    package = f"{destination}/{name}"
    mesh = assets.load_asset(package) if assets.does_asset_exist(package) else None
    refresh = not isinstance(mesh, unreal.StaticMesh) or assets.get_metadata_tag(mesh, "SourceSHA256") != digest
    if refresh:
        if isinstance(mesh, unreal.StaticMesh):
            mesh = _reimport_detailed_mesh(mesh, source, destination)
        else:
            mesh, _ = _import_mesh(source, destination, tools)
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        if distance_lods:
            mesh.set_editor_property("lod_group", "SmallProp")
        if mesh.get_path_name().split(".", 1)[0] != package and not assets.rename_loaded_asset(mesh, package):
            raise RuntimeError(f"Could not place the detailed {name} mesh in {package}.")
    if name == "ErtigaTourM":
        slots, unused_slots, rebound = _ertiga_material_slots(mesh, source_materials)
    else:
        slots = mesh.get_editor_property("static_materials")
        unused_slots, rebound = (), False
    for index, slot in enumerate(slots):
        if index in unused_slots:
            continue
        material = finishes[_source_slot_name(slot, source_materials)]
        if slot.get_editor_property("material_interface") != material:
            mesh.set_material(index, material)
            rebound = True
    verify_source_mesh(mesh, name, bounds, source_materials, unused_material_slots=unused_slots)
    if name == "Hatchback" and not mesh.get_editor_property("allow_cpu_access"):
        # The impacted player taxi copies its cooked LODs for localized panel dents.
        mesh.set_editor_property("allow_cpu_access", True)
        rebound = True
    near_triangles = mesh.get_num_triangles(0)
    lod_count = mesh.get_num_lods()
    # Interchange removes collapsed triangles from procedural curved parts at LOD 0.
    if near_triangles < triangles * 0.94 or (distance_lods and lod_count < 2):
        raise RuntimeError(f"{name} kept {near_triangles}/{triangles} DX11 near triangles and {lod_count} LODs.")
    if refresh or rebound:
        assets.set_metadata_tag(mesh, "SourceSHA256", digest)
        if not assets.save_loaded_asset(mesh):
            raise RuntimeError(f"Could not save the detailed {name} mesh.")
    unreal.log(f"Mumbai vehicle {name}: {near_triangles}/{triangles} near triangles, {lod_count} LODs.")
    return mesh


def _save_wiper_profile(name, destination, body, parts, assets, tools):
    kind = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleWiperProfile")
    if kind is None:
        raise RuntimeError("The native vehicle wiper profile class is unavailable.")
    label = f"{name}WiperProfile"
    package = f"{destination}/{label}"
    profile = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if profile is None:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", kind)
        profile = tools.create_asset(label, destination, kind, factory)
    if profile is None or profile.get_class() != kind:
        raise RuntimeError(f"Could not prepare the wiper profile at {package}.")
    profile.set_editor_property("body", body)
    profile.set_editor_property("parts", parts)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError(f"Could not save the wiper profile at {package}.")
    unreal.log(f"Mumbai vehicle {name}: {len(parts)} articulated wipers.")
    return profile


def import_cargo_rickshaw(root):
    """Import the verified complete model and the articulated gameplay assembly."""
    from import_ranwar_arrival import _mesh_finishes, _source_mesh_info

    root = root.resolve(strict=True)
    directory = (root / "assets/generated/mumbai-cargo-rickshaw-v001").resolve()
    if not directory.is_relative_to(root):
        raise ValueError("Cargo rickshaw source resolves outside the project.")
    manifest = directory / "CargoRickshaw-meshes.json"
    if not manifest.is_file():
        return None
    if manifest.resolve().parent != directory or manifest.stat().st_size > 32768:
        raise ValueError("Invalid cargo rickshaw manifest path or size.")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    name = "CargoRickshaw"
    body, fork, front, rear, wiper, tailgate, load = (
        name + suffix for suffix in ("Body", "Fork", "WheelFL", "RearWheel", "WiperFront", "Tailgate", "Load")
    )
    parts = (name, body, fork, front, rear, wiper, tailgate, load)
    records = data["parts"]
    if (data["asset"] != name or data["unreal_vehicle_axes"] != "+X forward, +Y right, +Z up"
            or data["gltf_axes"] != "+X forward, +Y up, +Z right"
            or len(records) != len(parts)
            or {entry["file"] for entry in records} != {f"{part}.glb" for part in parts}):
        raise ValueError("The cargo rickshaw manifest has an invalid model or part set.")

    def number(value, low, high):
        return type(value) in (int, float) and math.isfinite(value) and low <= value <= high

    def vector(values, low, high):
        if not isinstance(values, list) or len(values) != 3 or any(not number(value, low, high) for value in values):
            raise ValueError("A cargo rickshaw assembly vector is outside its expected range.")
        return unreal.Vector(*values)

    sources = {}
    for entry in records:
        path = (directory / entry["file"]).resolve(strict=True)
        if (path.parent != directory or not 1000 < path.stat().st_size <= 16000000
                or path.stat().st_size != entry["bytes"] or _asset_digest(path) != entry["sha256"]):
            raise ValueError(f"Cargo rickshaw source hash or size mismatch for {entry['file']}.")
        info = _source_mesh_info(path, verify_materials=True, ground_pivot=path.stem == name)
        if not 0 < info[2] <= 135000 or info[2] != entry["triangles"] or len(info[1]) != entry["materials"]:
            raise ValueError(f"Cargo rickshaw source geometry mismatch for {path.stem}.")
        sources[path.stem] = (path, info, entry["sha256"])
    full, full_info, _ = sources[name]
    bounds, materials, full_triangles = full_info
    if (not 315.0 < bounds[3] - bounds[0] < 335.0 or not 144.0 < bounds[4] - bounds[1] < 160.0
            or not 245.0 < bounds[5] - bounds[2] < 310.0
            or sum(sources[part][1][2] for part in parts[1:]) != full_triangles
            or set().union(*(sources[part][1][1] for part in parts[1:])) != set(materials)):
        raise ValueError("The assembled cargo rickshaw differs from its verified runtime parts.")
    pivots = data["moving_pivots_unreal_cm"]
    if set(pivots) != {fork, front, rear, wiper, tailgate, load}:
        raise ValueError("Cargo rickshaw is missing a moving part pivot.")
    pivot_vectors = {part: vector(pivots[part], -180.0, 180.0) for part in pivots}
    driver = vector(data["seat_hip_unreal_cm"], -160.0, 160.0)
    axis = vector(data["wiper_axis_unreal"], -1.0, 1.0)
    radius = data["wheel_radius_cm"]
    sweep = data["wiper_sweep_degrees"]
    if (not number(radius, 23.0, 26.0) or not number(sweep, -80.0, 80.0) or abs(sweep) < 25.0
            or abs(math.hypot(*data["wiper_axis_unreal"]) - 1.0) > 0.02):
        raise ValueError("The cargo rickshaw wheel radius or wiper travel is invalid.")

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    destination = "/Game/ModelLibrary/CargoRickshaw"
    finishes = _mesh_finishes(full, bounds, materials, assets, tools, destination, family=name)
    for material in finishes.values():
        if not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save the cargo rickshaw finish {material.get_name()}.")
    meshes = {part: _import_mumbai_mesh(part, *sources[part], destination, finishes, assets, tools,
              distance_lods=part not in (wiper, tailgate)) for part in parts}

    native_part = unreal.RanwarWiperPart()
    native_part.set_editor_property("mesh", meshes[wiper])
    native_part.set_editor_property("pivot", pivot_vectors[wiper])
    native_part.set_editor_property("axis", axis)
    native_part.set_editor_property("sweep_degrees", sweep)
    wipers = _save_wiper_profile(body, destination, meshes[body], [native_part], assets, tools)
    asset_class = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    label = f"{name}VisualProfile"
    package = f"{destination}/{label}"
    if asset_class is None:
        raise RuntimeError("The native cargo rickshaw visual profile class is unavailable.")
    profile = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if profile is None:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", asset_class)
        profile = tools.create_asset(label, destination, asset_class, factory)
    if profile is None or profile.get_class() != asset_class:
        raise RuntimeError(f"Could not prepare the cargo rickshaw profile at {package}.")
    for key, value in (
        ("body", meshes[body]), ("fork", meshes[fork]), ("front_wheel", meshes[front]), ("rear_wheel", meshes[rear]),
        ("fork_pivot", pivot_vectors[fork]), ("front_wheel_pivot", pivot_vectors[front]),
        ("rear_wheel_pivot", pivot_vectors[rear]), ("driver_hip", driver), ("steering_axis", unreal.Vector(0, 0, 1)),
        ("front_wheel_radius", radius), ("rear_wheel_radius", radius), ("wiper_profile", wipers),
        ("cargo_tailgate", meshes[tailgate]), ("cargo_load", meshes[load]),
        ("cargo_tailgate_pivot", pivot_vectors[tailgate]), ("cargo_load_pivot", pivot_vectors[load]),
    ):
        profile.set_editor_property(key, value)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError(f"Could not save {package}.")
    unreal.log(f"Cargo rickshaw loaded {len(parts)} verified mesh GLBs from SHA256 {sources[name][2]}.")
    return profile


def _ensure_fare_meter_finish(assets, tools):
    name = "M_FareMeterLed"
    package = f"{DESTINATION}/{name}"
    material = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if material is None:
        material = tools.create_asset(name, DESTINATION, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise RuntimeError("Could not create the fare-meter LED material.")
    if assets.get_metadata_tag(material, "DisplayExposure") == "2":
        return
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("used_with_instanced_static_meshes", True)
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    color = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -420, 0)
    color.set_editor_property("constant", unreal.LinearColor(0.65, 0.008, 0.003, 1.0))
    # The meter remains readable under Ranwar's manual physical camera exposure.
    exposure = editor.create_material_expression(material, unreal.MaterialExpressionEyeAdaptationInverse, -200, 0)
    light_input = editor.get_material_expression_input_names(exposure)[0]
    if (not editor.connect_material_expressions(color, "", exposure, light_input)
            or not editor.connect_material_property(exposure, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not connect the fare-meter LED material.")
    editor.recompile_material(material)
    assets.set_metadata_tag(material, "DisplayExposure", "2")
    if not assets.save_loaded_asset(material):
        raise RuntimeError("Could not save the fare-meter LED material.")


def _bind_wagonr_rear_optics(finishes, assets, tools):
    # Legacy taxi exports still import with their original passive finishes.
    names = {"Hatchback_TailStop", "Hatchback_HighStop"}
    found = names.intersection(finishes)
    if not found:
        return
    if found != names:
        raise RuntimeError("The WagonR needs both named stop-lamp finishes.")
    name = "M_WagonRRearOptics"
    package = f"{DESTINATION}/{name}"
    material = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if material is None:
        material = tools.create_asset(name, DESTINATION, unreal.Material, unreal.MaterialFactoryNew())
        if not isinstance(material, unreal.Material):
            raise RuntimeError("Could not author the WagonR rear optics.")
        editor = unreal.MaterialEditingLibrary
        material.set_editor_property("two_sided", True)
        base = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -540, -180)
        base.set_editor_property("constant", unreal.LinearColor(0.2384, 0.0110, 0.0168, 1.0))
        rough = editor.create_material_expression(material, unreal.MaterialExpressionConstant, -540, -20)
        rough.set_editor_property("r", 0.32)
        metal = editor.create_material_expression(material, unreal.MaterialExpressionConstant, -540, 105)
        metal.set_editor_property("r", 0.13)
        glow = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -650, 245)
        glow.set_editor_property("constant", unreal.LinearColor(0.78, 0.012, 0.007, 1.0))
        intensity = editor.create_material_expression(material, unreal.MaterialExpressionScalarParameter, -650, 395)
        intensity.set_editor_property("parameter_name", "WagonRRearLampLevel")
        intensity.set_editor_property("default_value", 0.0)
        emission = editor.create_material_expression(material, unreal.MaterialExpressionMultiply, -400, 235)
        exposure = editor.create_material_expression(material, unreal.MaterialExpressionEyeAdaptationInverse, -175, 235)
        light_input = editor.get_material_expression_input_names(exposure)[0]
        connected = (
            editor.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR),
            editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS),
            editor.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC),
            editor.connect_material_expressions(glow, "", emission, "A"),
            editor.connect_material_expressions(intensity, "", emission, "B"),
            editor.connect_material_expressions(emission, "", exposure, light_input),
            editor.connect_material_property(exposure, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR),
        )
        if not all(connected):
            raise RuntimeError("Could not connect the WagonR rear optics shader.")
        editor.recompile_material(material)
        if not assets.save_loaded_asset(material):
            raise RuntimeError("Could not save the WagonR rear optics shader.")
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Expected a material at {package}.")
    for finish_name in sorted(names):
        finish = finishes[finish_name]
        if not isinstance(finish, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"Expected an imported material instance for {finish_name}.")
        if finish.get_editor_property("parent") != material:
            unreal.MaterialEditingLibrary.set_material_instance_parent(finish, material)


def import_detailed_vehicles(root, *, library_only=False, models=None):
    from import_ranwar_arrival import _mesh_finishes, _source_mesh_info

    root = root.resolve(strict=True)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if not library_only:
        _ensure_fare_meter_finish(assets, tools)
    imported = 0
    selected = DETAILED_VEHICLES if models is None else {name: DETAILED_VEHICLES[name] for name in models}
    for name, (model, destination) in selected.items():
        if library_only and destination == DESTINATION:
            continue
        directory = (root / "assets" / "generated" / model).resolve()
        source = (directory / f"{name}.glb").resolve()
        if not source.is_file():
            continue
        if not directory.is_relative_to(root) or source.parent != directory:
            raise ValueError(f"Vehicle model resolves outside the project: {source}")
        full_bounds, source_materials, full_triangles = _source_mesh_info(source, verify_materials=True)
        body = source
        body_info = (full_bounds, source_materials, full_triangles)
        wipers = []
        if (directory / f"{name}-wipers.json").is_file():
            body = (directory / f"{name}Driving.glb").resolve(strict=True)
            if body.parent != directory:
                raise ValueError(f"The wiper-ready {name} resolves outside its model folder.")
            body_info = _source_mesh_info(body, verify_materials=True)
            wiper_sources = _wiper_sources(name, directory, body_info[0])
            for part, part_source, pivot, axis, turn in wiper_sources:
                info = _source_mesh_info(part_source, verify_materials=True, ground_pivot=False)
                if max(map(abs, info[0])) > 110.0 or not 0 < info[2] <= 12000:
                    raise ValueError(f"Wiper part {part} exceeds its local scale or triangle budget.")
                wipers.append((part, part_source, info, pivot, axis, turn))
            split_materials = set(body_info[1]).union(*(info[1] for _, _, info, *_ in wipers))
            if split_materials != set(source_materials):
                raise ValueError(f"The {name} body and wipers must keep their original finish names.")
            if sum(info[2] for _, _, info, *_ in wipers) + body_info[2] != full_triangles:
                raise ValueError(f"The full {name} GLB does not match its body and wiper geometry.")

        finishes = _mesh_finishes(source, full_bounds, source_materials, assets, tools, destination, family=name)
        if name == "Hatchback":
            _bind_wagonr_rear_optics(finishes, assets, tools)
        for material in finishes.values():
            if not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not save {name} material {material.get_name()}.")
        body_mesh = _import_mumbai_mesh(name, body, body_info, _asset_digest(body), destination,
            finishes, assets, tools, distance_lods=True)
        parts = []
        for part, part_source, info, pivot, axis, turn in wipers:
            mesh = _import_mumbai_mesh(part, part_source, info, _asset_digest(part_source), destination,
                finishes, assets, tools, distance_lods=False)
            component = unreal.RanwarWiperPart()
            component.set_editor_property("mesh", mesh)
            component.set_editor_property("pivot", unreal.Vector(*pivot))
            component.set_editor_property("axis", unreal.Vector(*axis))
            component.set_editor_property("sweep_degrees", turn)
            parts.append(component)
        if parts or assets.does_asset_exist(f"{destination}/{name}WiperProfile"):
            _save_wiper_profile(name, destination, body_mesh, parts, assets, tools)
        imported += 1
    return imported


def import_ranwar_vehicles(source):
    source = Path(source).resolve(strict=True)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    inputs = {name: source / f"{name}.glb" for name in VEHICLES}
    for path in inputs.values():
        _verify_glb(path)

    for name, path in inputs.items():
        package = f"{DESTINATION}/{name}"
        if assets.does_asset_exist(package):
            _verify_mesh(assets.load_asset(package), name)
            continue
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", str(path))
        task.set_editor_property("destination_path", DESTINATION)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", False)
        task.set_editor_property("save", False)
        asset_tools.import_asset_tasks([task])
        meshes = [asset for asset in task.get_objects() if isinstance(asset, unreal.StaticMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"Expected one imported static mesh from {path}, got {len(meshes)}.")
        mesh = meshes[0]
        _verify_mesh(mesh, name)
        if mesh.get_path_name().split(".", 1)[0] != package and not assets.rename_loaded_asset(mesh, package):
            raise RuntimeError(f"Could not put imported vehicle at {package}.")

    if not assets.save_directory(DESTINATION):
        raise RuntimeError("Could not save the Ranwar vehicle meshes and finishes.")
    unreal.log("Saved the four Ranwar vehicle meshes and their original finishes.")
    _import_vinish_visuals(source, asset_tools, assets)
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    import_activa_6g(project.parent)
    import_detailed_vehicles(project.parent)


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    sys.path.insert(0, str(project / "Tools"))
    import_ranwar_vehicles(project.parent / "builds" / "local" / "unreal-ranwar" / "vehicles")
