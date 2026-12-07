"""Apply a scanned, native material finish to the Studio Junction concrete verge."""

import math

import unreal

from install_ranwar_wet_surfaces import IMPORTED_MATERIALS


FOOTWAY = "mat_L2_bandra_Studio_Junction_Footway"
MATERIAL = "M_BandraStudioConcrete"
DETAIL_MARKER = "Bandra Studio concrete roughness"
TEXTURE_STEM = "SandbarPavementConcrete"
TILE_SIZE_CM = 210.0  # Poly Haven Concrete Pavement 03 covers 2.1 metres.
# Inherited parameters keep each component of the accepted weather finish.
RAIN_PARAMETERS = ("RoughnessFactor", "WetResponse", "FilmRoughness")

CONCRETE_COLOR = """
float luminance = dot(Scan, float3(0.2126, 0.7152, 0.0722));
float detail = clamp((luminance - 0.27) * 0.60, -0.16, 0.16);
return WeatherColor * (1.0 + detail);
"""

CONCRETE_ROUGHNESS = """
float relief = smoothstep(0.34, 0.90, WeatherRoughness);
return saturate(WeatherRoughness + (ScanRoughness - 0.76) * 0.20 * relief);
"""

CONCRETE_NORMAL = """
float relief = smoothstep(0.34, 0.90, WeatherRoughness);
return normalize(float3(ScanNormal.xy * lerp(0.13, 0.48, relief), max(0.15, ScanNormal.z)));
"""


def add_concrete_maps(material, textures):
    editor = unreal.MaterialEditingLibrary
    material_property = unreal.MaterialProperty
    base_property = material_property.MP_BASE_COLOR
    roughness_property = material_property.MP_ROUGHNESS
    normal_property = material_property.MP_NORMAL
    weather_roughness = editor.get_material_property_input_node(material, roughness_property)
    if (isinstance(weather_roughness, unreal.MaterialExpressionCustom)
            and weather_roughness.get_editor_property("description") == DETAIL_MARKER):
        return False
    weather_color = editor.get_material_property_input_node(material, base_property)
    normal = editor.get_material_property_input_node(material, normal_property)
    if (not isinstance(weather_color, unreal.MaterialExpressionMultiply)
            or not isinstance(weather_roughness, unreal.MaterialExpressionLinearInterpolate)
            or normal is not None):
        raise RuntimeError("The Studio verge requires the Ranwar plain wet-pavement material graph.")

    def node(kind, x, y, **properties):
        result = editor.create_material_expression(material, kind, x, y)
        for key, value in properties.items():
            result.set_editor_property(key, value)
        return result

    def connect(source, output, target, name):
        if not editor.connect_material_expressions(source, output, target, name):
            raise RuntimeError(f"Could not connect Studio concrete material input {name}.")

    def output(description, code, output_type, y, inputs, material_output):
        result = node(unreal.MaterialExpressionCustom, 360, y, description=description, code=code,
                      output_type=output_type)
        ports = []
        for name, _, _ in inputs:
            port = unreal.CustomInput()
            port.set_editor_property("input_name", name)
            ports.append(port)
        result.set_editor_property("inputs", ports)
        for name, source, source_output in inputs:
            connect(source, source_output, result, name)
        if not editor.connect_material_property(result, "", material_output):
            raise RuntimeError(f"Could not assign {material_output} on the Studio concrete material.")

    # The authored Studio verge triangles are flat and have no UV channel.
    # A world-space projection meets across the five imported mesh batches.
    world_position = node(unreal.MaterialExpressionWorldPosition, -1180, 830)
    horizontal = node(unreal.MaterialExpressionComponentMask, -955, 830, r=True, g=True, b=False, a=False)
    uv = node(unreal.MaterialExpressionMultiply, -755, 830, const_b=1.0 / TILE_SIZE_CM)
    connect(world_position, "", horizontal, "")
    connect(horizontal, "", uv, "A")

    sampler = unreal.MaterialSamplerType
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    sampled_maps = [
        node(unreal.MaterialExpressionTextureSample, -480, 810 + index * 210, texture=texture,
             sampler_type=kind, sampler_source=wrap)
        for index, (texture, kind) in enumerate(zip(
            textures,
            (sampler.SAMPLERTYPE_COLOR, sampler.SAMPLERTYPE_NORMAL, sampler.SAMPLERTYPE_LINEAR_COLOR),
            strict=True,
        ))
    ]
    diffuse, scanned_normal, scanned_roughness = sampled_maps
    for sample in sampled_maps:
        connect(uv, "", sample, "UVs")

    # XY projection and horizontal mesh normals define a world-space tangent frame.
    material.set_editor_property("tangent_space_normal", False)
    output_type = unreal.CustomMaterialOutputType
    output("Studio concrete aggregate over the authored color", CONCRETE_COLOR, output_type.CMOT_FLOAT3, 100,
           (("WeatherColor", weather_color, ""), ("Scan", diffuse, "RGB")), base_property)
    output(DETAIL_MARKER, CONCRETE_ROUGHNESS, output_type.CMOT_FLOAT1, 380,
           (("WeatherRoughness", weather_roughness, ""), ("ScanRoughness", scanned_roughness, "R")),
           roughness_property)
    output("Studio concrete normal softens under standing water", CONCRETE_NORMAL, output_type.CMOT_FLOAT3, 640,
           (("WeatherRoughness", weather_roughness, ""), ("ScanNormal", scanned_normal, "RGB")), normal_property)
    editor.recompile_material(material)
    return True


def install_bandra_surface_detail(assets, content):
    """Reuse optional staged Concrete Pavement 03 maps in the current Ranwar v1 build."""
    texture_paths = tuple(f"{content}/BaseTextures/{TEXTURE_STEM}_{channel}"
                          for channel in ("Diffuse", "Normal", "Rough"))
    if not all(assets.does_asset_exist(path) for path in texture_paths):
        unreal.log("Bandra Studio concrete detail skipped because the optional Sandbar texture set is absent.")
        return False
    textures = tuple(assets.load_asset(path) for path in texture_paths)
    if not all(isinstance(texture, unreal.Texture2D) and not texture.get_editor_property("virtual_texture_streaming")
               and texture.get_editor_property("max_texture_size") == 1024 for texture in textures):
        raise RuntimeError("Expected the prepared non-virtual 1K Concrete Pavement 03 textures.")

    path = f"{content}/SurfaceDetails/{MATERIAL}"
    plain_path = f"{content}/WetSurfaces/M_RanwarRainPavementPlain"
    plain = assets.load_asset(plain_path)
    instance = assets.load_asset(f"{content}/{IMPORTED_MATERIALS}/{FOOTWAY}")
    if not isinstance(plain, unreal.Material) or not isinstance(instance, unreal.MaterialInstanceConstant):
        raise RuntimeError("Install the Ranwar v1 wet surfaces before the Studio concrete finish.")

    detail = (assets.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(plain_path, path))
    if not isinstance(detail, unreal.Material):
        raise RuntimeError(f"Could not prepare the Studio concrete master material at {path}.")
    updated = add_concrete_maps(detail, textures)
    if updated and not assets.save_loaded_asset(detail):
        raise RuntimeError(f"Could not save the Studio concrete master material at {path}.")

    parent = instance.get_editor_property("parent")
    if parent == detail:
        unreal.log("Bandra Studio Junction footway already uses the scanned concrete detail.")
        return updated
    if parent != plain:
        raise RuntimeError(f"{FOOTWAY} requires the original Ranwar plain wet-pavement parent.")
    editor = unreal.MaterialEditingLibrary
    base = editor.get_material_instance_vector_parameter_value(instance, "BaseColorFactor")
    parameters = {key: editor.get_material_instance_scalar_parameter_value(instance, key) for key in RAIN_PARAMETERS}
    editor.set_material_instance_parent(instance, detail)
    editor.set_material_instance_vector_parameter_value(instance, "BaseColorFactor", base)
    for key, value in parameters.items():
        editor.set_material_instance_scalar_parameter_value(instance, key, value)
        if not math.isclose(editor.get_material_instance_scalar_parameter_value(instance, key), value, abs_tol=1e-5):
            raise RuntimeError(f"Could not retain the Studio concrete parameter {key}.")
    editor.update_material_instance(instance)
    applied = editor.get_material_instance_vector_parameter_value(instance, "BaseColorFactor")
    tint_preserved = all(math.isclose(getattr(applied, channel), getattr(base, channel), abs_tol=1e-5)
                         for channel in "rgba")
    if instance.get_editor_property("parent") != detail or not tint_preserved or not assets.save_loaded_asset(instance):
        raise RuntimeError(f"Could not save the scanned finish on {FOOTWAY}.")
    unreal.log("Bandra Studio Junction footway now uses 2.10 m Concrete Pavement 03 detail over its wet finish.")
    return True
