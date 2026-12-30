"""Install the season-driven asphalt, pavers and sheltered paving finish in Ranwar v1."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory

import unreal

from create_ranwar_level import import_task, imported
from ranwar_rain_cover import bake_cover


COLLECTION_NAME = "RanwarSurfaceWeather"
MASK_NAME = "T_RanwarRoofCover"
FOUNDATION_ASPHALT = ("Ranwar_m0", "Ranwar_m2")
FOUNDATION_NORMAL_MARKER = "Ranwar foundation asphalt rain normal"
MASK_BASIS_NAMES = ("MaskOrigin", "MaskU", "MaskV")
IMPORTED_MATERIALS = "Tiles/ranwar-v1/Materials"
# Wet coverage and minimum roughness by exposed surface. Paint, rubber, grass and
# interior finishes retain their own materials.
SURFACES = {
    "mat_L1_asphalt": (1.00, 0.08),
    "mat_L1_asphalt_lane": (1.00, 0.07),
    "mat_L1_concrete": (0.96, 0.09),
    "mat_L1_pavers": (0.96, 0.09),
    "mat_L2_village_lane_grey": (0.98, 0.09),
    "mat_L2_village_lane_repairs": (0.94, 0.10),
    "mat_L2_village_lane_gutter": (1.00, 0.05),
    "mat_L2_bandra_Studio_Junction_Asphalt": (1.00, 0.06),
    "mat_L2_bandra_Studio_Junction_Footway": (0.95, 0.10),
    "mat_L2_bandra_Coastal_Promenade_Warm_Concrete": (0.82, 0.32),
    "mat_L2_bandra_Coastal_Apartment_Aprons": (0.76, 0.31),
    "mat_L2_bandra_Weathered_Concrete_Apron": (0.79, 0.29),
    "mat_L2_bandra_Studio_Concrete_Apron": (0.78, 0.30),
    "mat_L2_vaidya_context_Courtyard_paving": (0.84, 0.30),
    "mat_L2_vaidya_Forecourt": (0.79, 0.32),
    "mat_L2_wanton_entry_stone": (0.76, 0.31),
    "mat_L2_wanton_entry_joint": (0.84, 0.31),
}

COVER_UV = """
float2 local = SurfacePosition.xy - MaskOrigin.xy;
return float2(dot(local, MaskU.xy), dot(local, MaskV.xy));
"""

WETNESS = """
// Long and short depressions form crisp glossy Mumbai monsoon puddles with wet surrounding tar.
float2 p = SurfacePosition.xy * 0.012;
float depression = 0.52 * sin(dot(p, float2(0.56, 0.32)))
                 + 0.29 * sin(dot(p, float2(-0.83, 1.44)))
                 + 0.19 * sin(dot(p, float2(2.60, 0.72)));
float pooled = smoothstep(-0.12, 0.42, depression);
float openSky = 1.0 - smoothstep(0.25, 0.81, RoofCover);
float film = saturate(Rain * WetResponse * openSky * lerp(0.55, 1.0, pooled));
"""

PAVEMENT_NORMAL = """
float weight = NormalScale * (1.0 - 0.73 * Wetness);
float3 finish = normalize(float3(DryNormal.xy * weight, max(0.05, DryNormal.z)));
"""


def weather_collection(assets, asset_tools, directory):
    path = f"{directory}/{COLLECTION_NAME}"
    collection = assets.load_asset(path) if assets.does_asset_exist(path) else asset_tools.create_asset(
        COLLECTION_NAME, directory, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    if not isinstance(collection, unreal.MaterialParameterCollection):
        raise RuntimeError(f"Could not create {path}.")
    existing = list(collection.get_editor_property("scalar_parameters") or [])
    existing_names = {str(p.get_editor_property("parameter_name")) for p in existing}
    changed = False
    for pname in ("RoadWetness", "NightWindows"):
        if pname not in existing_names:
            parameter = unreal.CollectionScalarParameter()
            parameter.set_editor_property("parameter_name", pname)
            parameter.set_editor_property("default_value", 0.0)
            existing.append(parameter)
            changed = True
    if changed:
        collection.set_editor_property("scalar_parameters", existing)
    if not assets.save_loaded_asset(collection):
        raise RuntimeError(f"Could not save {path}.")
    return collection


def upload_cover(assets, asset_tools, directory, source):
    with TemporaryDirectory(prefix="ranwar-rain-cover-") as temp:
        image = Path(temp) / f"{MASK_NAME}.png"
        imported_materials, bounds, stats = bake_cover(source, image)
        task = import_task(image, directory, image.stem)
        asset_tools.import_asset_tasks([task])
        mask = imported(task, unreal.Texture2D)
    mask.set_editor_property("srgb", False)
    mask.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    mask.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    mask.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    # One small, resident mask keeps the awning edge stable while driving between tiles.
    mask.set_editor_property("never_stream", True)
    if not assets.save_loaded_asset(mask):
        raise RuntimeError("Could not save the authored rain-cover texture.")
    return mask, imported_materials, bounds, stats


def coverage_basis(axes, bounds):
    xmin, xmax, zmin, zmax = bounds
    origin = axes.position((-zmin, -xmin, 0.0))
    end_u = axes.position((-zmin, -xmax, 0.0))
    end_v = axes.position((-zmax, -xmin, 0.0))
    # Axes is orthonormal apart from its metre-to-centimetre scale. The
    # inverse basis handles whichever interchange handedness was recovered.
    uv_axes = []
    for end in (end_u, end_v):
        delta = tuple(end[axis] - origin[axis] for axis in range(2))
        length_squared = sum(value * value for value in delta)
        uv_axes.append(tuple(value / length_squared for value in delta))
    return origin[:2], *uv_axes


def pavement_material(assets, asset_tools, directory, collection, mask, basis, textures):
    name = "M_RanwarRainPavement" + ("Textured" if textures else "Plain")
    path = f"{directory}/{name}"
    material = assets.load_asset(path) if assets.does_asset_exist(path) else asset_tools.create_asset(
        name, directory, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create {path}.")
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
    material.set_editor_property("two_sided", True)
    attach_pavement_finish(material, collection, mask, basis, textures=textures)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save {path}.")
    return material


def attach_pavement_finish(material, collection, mask, basis, *, textures=(), foundation=False,
                          world_asphalt_repeat_cm=None):
    editor = unreal.MaterialEditingLibrary
    name = material.get_name()
    base_property = unreal.MaterialProperty.MP_BASE_COLOR
    roughness_property = unreal.MaterialProperty.MP_ROUGHNESS
    normal_property = unreal.MaterialProperty.MP_NORMAL
    if foundation:
        dry_color, dry_roughness, dry_normal = (editor.get_material_property_input_node(material, prop)
                                               for prop in (base_property, roughness_property, normal_property))
        if isinstance(dry_normal, unreal.MaterialExpressionCustom) and (
                dry_normal.get_editor_property("description") == FOUNDATION_NORMAL_MARKER):
            return False
        if not (isinstance(dry_color, unreal.MaterialExpressionMultiply)
                and isinstance(dry_roughness, unreal.MaterialExpressionConstant)
                and isinstance(dry_normal, unreal.MaterialExpressionTextureSample)):
            raise RuntimeError(f"Expected the exported asphalt color, roughness and normal on {name}.")

    def node(kind, x, y, **properties):
        result = editor.create_material_expression(material, kind, x, y)
        for key, value in properties.items():
            result.set_editor_property(key, value)
        return result

    def connect(left, right, port, output=""):
        if not editor.connect_material_expressions(left, output, right, port):
            raise RuntimeError(f"Could not connect the pavement input {port} in {name}.")

    def scalar(parameter, value, x, y):
        return node(unreal.MaterialExpressionScalarParameter, x, y, parameter_name=parameter, default_value=value)

    def vector(parameter, value, x, y):
        return node(unreal.MaterialExpressionVectorParameter, x, y,
                    parameter_name=parameter, default_value=unreal.LinearColor(*value))

    def custom(description, code, output_type, x, y, inputs):
        expression = node(unreal.MaterialExpressionCustom, x, y, code=code, description=description,
                          output_type=output_type)
        ports = []
        for port, _, _ in inputs:
            argument = unreal.CustomInput()
            argument.set_editor_property("input_name", port)
            ports.append(argument)
        expression.set_editor_property("inputs", ports)
        for port, source, output in inputs:
            connect(source, expression, port, output)
        return expression

    world = node(unreal.MaterialExpressionWorldPosition, -1650, 0)
    basis_inputs = [(key, vector(key, (*xy, 0.0, 0.0), -1650, 120 * index), "RGB")
                    for index, (key, xy) in enumerate(zip(MASK_BASIS_NAMES, basis, strict=True), start=1)]
    uv = custom("World position in the roof mask", COVER_UV, unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                -1325, 115, [("SurfacePosition", world, ""), *basis_inputs])
    roof = node(unreal.MaterialExpressionTextureSample, -1075, 115, texture=mask,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    connect(uv, roof, "UVs")
    rain = node(unreal.MaterialExpressionCollectionParameter, -1075, -85,
                collection=collection, parameter_name="RoadWetness")
    response = scalar("WetResponse", 0.98 if foundation else 0.95, -1075, -210)
    wetness_code = WETNESS + "return film;"
    if foundation:
        wetness_code = ("float result = 0.0;\n[branch] if (Rain > 0.0) {\n" + WETNESS
                        + "result = film;\n}\nreturn result;")
    wet = custom("Exposed rain film and pools", wetness_code, unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                 -810, -15, [("SurfacePosition", world, ""), ("RoofCover", roof, "R"),
                             ("Rain", rain, ""), ("WetResponse", response, "")])

    base_amount = node(unreal.MaterialExpressionLinearInterpolate, -530, 40, const_a=1.0, const_b=0.34)
    connect(wet, base_amount, "Alpha")
    base_color = node(unreal.MaterialExpressionMultiply, -245, 120)
    if not foundation:
        base_tint = vector("BaseColorFactor", (1.0, 1.0, 1.0, 1.0), -800, 250)
        dry_color = base_tint
        dry_roughness = scalar("RoughnessFactor", 0.89, -800, 565)
        dry_normal = None
        if textures:
            color = node(unreal.MaterialExpressionTextureSampleParameter2D, -800, 385, texture=textures[0],
                         parameter_name="BaseColorTexture")
            dry_color = node(unreal.MaterialExpressionMultiply, -530, 220)
            connect(base_tint, dry_color, "A", "RGB")
            connect(color, dry_color, "B", "RGB")
            dry_normal = node(unreal.MaterialExpressionTextureSampleParameter2D, -800, 835, texture=textures[1],
                              parameter_name="NormalTexture", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            if world_asphalt_repeat_cm is not None:
                # Game (x, z) maps to Unreal (−z, x) in centimetres.
                road_uv = custom("Ranwar asphalt map-space coordinates",
                                 f"return float2(SurfacePosition.y, -SurfacePosition.x) / {world_asphalt_repeat_cm:.6f};",
                                 unreal.CustomMaterialOutputType.CMOT_FLOAT2, -1075, 625,
                                 [("SurfacePosition", world, "")])
                for sample in (color, dry_normal):
                    sample.set_editor_property("sampler_source",
                                               unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
                    connect(road_uv, sample, "UVs")
    connect(dry_color, base_color, "A")
    connect(base_amount, base_color, "B")

    wet_roughness = scalar("FilmRoughness", 0.055 if foundation else 0.075, -800, 685)
    roughness = node(unreal.MaterialExpressionLinearInterpolate, -245, 540)
    connect(dry_roughness, roughness, "A")
    connect(wet_roughness, roughness, "B")
    connect(wet, roughness, "Alpha")
    outputs = [(base_color, base_property), (roughness, roughness_property)]
    if dry_normal is not None:
        normal_scale = scalar("NormalScale", 1.0, -800, 1105)
        normal_code = PAVEMENT_NORMAL + "return finish;"
        if foundation:
            normal_code = ("float3 result = DryNormal;\n[branch] if (Wetness > 0.0) {\n" + PAVEMENT_NORMAL
                           + "result = finish;\n}\nreturn result;")
        description = FOUNDATION_NORMAL_MARKER if foundation else "Pavement bump softened by the rain film"
        if world_asphalt_repeat_cm is not None:
            # Work in the projection's shared tangent frame across all mesh batches.
            normal_code = PAVEMENT_NORMAL + "return float3(-finish.y, finish.x, finish.z);"
            material.set_editor_property("tangent_space_normal", False)
        normal = custom(description, normal_code, unreal.CustomMaterialOutputType.CMOT_FLOAT3, -250, 840,
                        [("DryNormal", dry_normal, "RGB"), ("NormalScale", normal_scale, ""), ("Wetness", wet, "")])
        outputs.append((normal, normal_property))
    # Standard dielectric specular keeps the physically based grazing response and SSR.
    for expression, prop in outputs:
        if not editor.connect_material_property(expression, "", prop):
            raise RuntimeError(f"Could not set the pavement property {prop} in {name}.")
    editor.recompile_material(material)
    return True


def install_foundation_wet_surfaces(assets, directory):
    """Update the retained Hill Road asphalt from the installed v1 wet-surface assets."""
    output = f"{directory}/WetSurfaces"
    collection = assets.load_asset(f"{output}/{COLLECTION_NAME}")
    mask = assets.load_asset(f"{output}/{MASK_NAME}")
    master = assets.load_asset(f"{output}/M_RanwarRainPavementTextured")
    asphalt = [assets.load_asset(f"{directory}/BaseMaterials/{name}") for name in FOUNDATION_ASPHALT]
    if (not isinstance(collection, unreal.MaterialParameterCollection) or not isinstance(mask, unreal.Texture2D)
            or not all(isinstance(material, unreal.Material) for material in (master, *asphalt))):
        raise RuntimeError("Run the Ranwar v1 importer to generate the weather mask and foundation materials.")
    editor = unreal.MaterialEditingLibrary
    basis_parameters = [editor.get_material_default_vector_parameter_value(master, name) for name in MASK_BASIS_NAMES]
    basis = tuple((value.r, value.g) for value in basis_parameters)
    _, u, v = basis
    if abs(u[0] * v[1] - u[1] * v[0]) < 1e-12:
        raise RuntimeError("The installed Ranwar weather mask is missing its world-space coordinate basis.")
    for material in asphalt:
        if attach_pavement_finish(material, collection, mask, basis, foundation=True):
            if not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not update the wet finish on {material.get_path_name()}.")
    unreal.log(f"Ranwar foundation rain finish registered on {', '.join(FOUNDATION_ASPHALT)}.")


def textures_used(editor, instance, descriptor):
    pbr = descriptor["pbrMetallicRoughness"]
    authored_textures = (pbr.get("baseColorTexture"), descriptor.get("normalTexture"))
    if not any(authored_textures):
        return ()
    if not all(authored_textures) or any(
            entry.get("texCoord", 0) != 0 or entry.get("extensions") for entry in authored_textures):
        raise ValueError(f"Unexpected texture coordinates or incomplete texture pair in {instance.get_name()}.")
    result = tuple(editor.get_material_instance_texture_parameter_value(instance, name)
                   for name in ("BaseColorTexture", "NormalTexture"))
    if not all(isinstance(texture, unreal.Texture2D) for texture in result):
        raise RuntimeError(f"Could not preserve the original textures for {instance.get_name()}.")
    return result


def install_wet_surfaces(actors, axes, source, directory):
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    editor = unreal.MaterialEditingLibrary
    output = f"{directory}/WetSurfaces"
    collection = weather_collection(assets, asset_tools, output)
    mask, materials, bounds, (width, height, triangles, covered) = upload_cover(assets, asset_tools, output, source)
    basis = coverage_basis(axes, bounds)
    model = {descriptor["name"]: descriptor for descriptor in materials}
    masters = {}
    paved = []
    for name, (wet_response, film_roughness) in SURFACES.items():
        if name not in model:
            continue
        instance = assets.load_asset(f"{directory}/{IMPORTED_MATERIALS}/{name}")
        if not isinstance(instance, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"Could not find the imported Ranwar paving material {name}.")
        descriptor = model[name]
        pbr = descriptor["pbrMetallicRoughness"]
        textures = textures_used(editor, instance, descriptor)
        textured = bool(textures)
        if textured not in masters:
            masters[textured] = pavement_material(assets, asset_tools, output, collection, mask, basis, textures)
        editor.set_material_instance_parent(instance, masters[textured])
        editor.clear_all_material_instance_parameters(instance)
        base = pbr.get("baseColorFactor", (1.0, 1.0, 1.0, 1.0))
        editor.set_material_instance_vector_parameter_value(instance, "BaseColorFactor", unreal.LinearColor(*base))
        for key, value in (
            ("RoughnessFactor", pbr.get("roughnessFactor", 1.0)),
            ("WetResponse", wet_response),
            ("FilmRoughness", film_roughness),
        ):
            editor.set_material_instance_scalar_parameter_value(instance, key, value)
            applied = editor.get_material_instance_scalar_parameter_value(instance, key)
            if not math.isclose(applied, value, abs_tol=1e-5):
                raise RuntimeError(f"Could not write {key} on {name}.")
        if textured:
            editor.set_material_instance_scalar_parameter_value(
                instance, "NormalScale", descriptor["normalTexture"].get("scale", 1.0))
            for key, texture in zip(("BaseColorTexture", "NormalTexture"), textures, strict=True):
                editor.set_material_instance_texture_parameter_value(instance, key, texture)
                if editor.get_material_instance_texture_parameter_value(instance, key) != texture:
                    raise RuntimeError(f"Could not retain {key} on {name}.")
        editor.update_material_instance(instance)
        if instance.get_editor_property("parent") != masters[textured] or not assets.save_loaded_asset(instance):
            raise RuntimeError(f"Could not save the wet weather finish on {name}.")
        paved.append(name)

    if not {"mat_L1_asphalt", "mat_L1_asphalt_lane", "mat_L1_pavers"}.issubset(paved):
        raise RuntimeError("The weather finish did not cover the main Ranwar road and paving materials.")
    install_foundation_wet_surfaces(assets, directory)
    environment = next(actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.RanwarEnvironment))
    environment.set_editor_property("surface_weather", collection)
    unreal.log(f"Ranwar weather applied to {len(paved)} paving materials, with {covered} of {width}x{height} "
               f"mask texels covered by {triangles} authored low roof triangles.")
