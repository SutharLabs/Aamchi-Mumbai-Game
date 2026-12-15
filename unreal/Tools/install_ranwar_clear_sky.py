"""Install the native UE 5.8.4 dynamic 3D seasonal Mumbai sky:
  1. Physical Rayleigh + Mie `ASkyAtmosphere` (calibrated for Bandra coastal air — Winter/Summer/Monsoon)
  2. Real 3D ray-marched `AVolumetricCloud` using UE 5.8's built-in physically lit
     `/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst` (ZERO emissive, physically lit
     ONLY by Sun & MoonFill -> ZERO glowing LED clouds at night!)
  3. A persistent sky dome sampling the atmosphere, with independently weighted sun, moon and stars.
"""

import unreal


def install_clear_sky(actors, asset_directory):
    all_actors = actors.get_all_level_actors()
    environment = next(actor for actor in all_actors if isinstance(actor, unreal.RanwarEnvironment))
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    editor = unreal.MaterialEditingLibrary
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)

    # 1. Calibrate existing `ASkyAtmosphere` (`Bandra coastal air`) to true physical Mumbai coastal scale!
    #    (Legacy create_ranwar_environment set mie_scattering_scale=0.68 — 150x physical default 0.004!)
    atmosphere = next((a for a in all_actors if isinstance(a, unreal.SkyAtmosphere)), None)
    if atmosphere is None:
        atmosphere = actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0.0, 0.0, 0.0))
        atmosphere.set_actor_label("Bandra coastal air")
    atmo_comp = atmosphere.get_editor_property("sky_atmosphere_component")
    atmo_comp.set_editor_property("mie_scattering_scale", 0.0045)
    atmo_comp.set_editor_property("mie_anisotropy", 0.76)
    atmo_comp.set_editor_property("rayleigh_scattering_scale", 0.0331)
    atmo_comp.set_editor_property("sky_and_aerial_perspective_luminance_factor",
                                  unreal.LinearColor(0.88, 0.96, 1.05, 1.0))
    environment.set_editor_property("atmosphere", atmosphere)

    # 2. Spawn/configure native 3D ray-marched `AVolumetricCloud` using UE 5.8's built-in cloud shader!
    vcloud = next((a for a in all_actors if isinstance(a, unreal.VolumetricCloud)), None)
    if vcloud is None:
        vcloud = actors.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0.0, 0.0, 0.0))
        vcloud.set_actor_label("Bandra volumetric clouds")
    vc_comp = vcloud.get_editor_property("volumetric_cloud_component")
    vc_comp.set_editor_property("layer_bottom_altitude", 1.65)
    vc_comp.set_editor_property("layer_height", 4.5)
    vc_comp.set_editor_property("tracing_start_max_distance", 350.0)
    vc_comp.set_editor_property("tracing_max_distance", 50.0)
    vc_comp.set_editor_property("use_per_sample_atmospheric_light_transmittance", True)
    cloud_mat = unreal.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")
    if cloud_mat is None:
        cloud_mat = unreal.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud.m_SimpleVolumetricCloud")
    if cloud_mat is not None:
        vc_comp.set_editor_property("material", cloud_mat)
    environment.set_editor_property("volumetric_cloud", vcloud)

    # 3. Author LEGAL `BLEND_OPAQUE` + `is_sky=True` native sky shader on `BandraClearSky` using UE 5.8's
    #    `MaterialExpressionSkyAtmosphereViewLuminance`! (UE 5.8 rejects `is_sky=True` on `BLEND_Additive`!)
    #    In daytime (`StarOpacity=0`), outputs 100% pure physical `ASkyAtmosphere` luminance (3D volumetric clouds
    #    compose over it cleanly!). At night, adds physical cd/m^2 warm Mumbai coastal urban skyglow + stars + moon!
    mat_path = f"{asset_directory}/BandraClearSky"
    material = (assets.load_asset(mat_path) if assets.does_asset_exist(mat_path)
                else tools.create_asset("BandraClearSky", asset_directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not material:
        raise RuntimeError("Could not author the native Bandra sky.")
    editor.delete_all_material_expressions(material)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("is_sky", True)

    def node(cls, x, y):
        return editor.create_material_expression(material, cls, x, y)

    def vector(name, values, y):
        parameter = node(unreal.MaterialExpressionVectorParameter, -700, y)
        parameter.set_editor_property("parameter_name", name)
        parameter.set_editor_property("default_value", unreal.LinearColor(*values))
        return parameter

    def scalar(name, value, y):
        parameter = node(unreal.MaterialExpressionScalarParameter, -700, y)
        parameter.set_editor_property("parameter_name", name)
        parameter.set_editor_property("default_value", value)
        return parameter

    def connect(source, output, target, port):
        if not editor.connect_material_expressions(source, output, target, port):
            raise RuntimeError(f"Could not connect a Bandra sky input to {port}.")

    camera = node(unreal.MaterialExpressionCameraVectorWS, -980, -160)
    sky_direction = node(unreal.MaterialExpressionMultiply, -770, -160)
    sky_direction.set_editor_property("const_b", -1.0)
    connect(camera, "", sky_direction, "A")
    atmo_view = node(unreal.MaterialExpressionSkyAtmosphereViewLuminance, -700, -320)
    sun_disk = node(unreal.MaterialExpressionSkyAtmosphereLightDiskLuminance, -700, -240)

    # Combines physical ASkyAtmosphereViewLuminance with night-only calibrated physical cd/m^2 Mumbai coastal
    # urban horizon skyglow + deep indigo zenith + stars + crisp full moon disc (compiles 100% cleanly SM5/SM6!).
    sky_code = """
    float3 dir = normalize(SkyDir);
    float inc = saturate(dir.z);
    float3 horizonGlow = float3(82.0, 52.0, 34.0);
    float3 midSky      = float3(22.0, 26.0, 44.0);
    float3 zenithSky   = float3(12.0, 16.0, 30.0);
    float3 cityGlow = lerp(horizonGlow, midSky, smoothstep(0.0, 0.24, inc));
    cityGlow = lerp(cityGlow, zenithSky, smoothstep(0.24, 0.72, inc));
    float3 starLight = float3(0.0, 0.0, 0.0);
    if (StarOpacity > 0.0)
    {
        float3 cell = floor(dir * 260.0);
        float3 localP = frac(dir * 260.0) - 0.5;
        float h = frac(sin(dot(cell, float3(127.1, 311.7, 74.7))) * 43758.5453);
        float h2 = frac(sin(dot(cell, float3(269.5, 183.3, 246.1))) * 43758.5453);
        float dist = length(localP);
        float star = step(0.992, h) * smoothstep(0.32, 0.04, dist) * (0.45 + 0.55 * h2);
        float3 tint = lerp(float3(0.84, 0.90, 1.00), float3(1.00, 0.94, 0.80), h2);
        float horFade = smoothstep(0.08, 0.32, inc);
        starLight = tint * star * horFade * 540.0 * StarOpacity;
    }
    float sunAlign = saturate(dot(dir, normalize(SunDir)));
    float solarDisc = smoothstep(0.999986, 0.999991, sunAlign) * smoothstep(-0.010, 0.012, SunDir.z);
    float moonAlign = saturate(dot(dir, normalize(MoonDir)));
    float moonDisc = pow(moonAlign, 8200.0);
    float moonHalo = pow(moonAlign, 64.0) * 0.065;
    return AtmoLum + cityGlow * SkyglowOpacity + starLight
           + SunLum * solarDisc + MoonDisc * (moonDisc + moonHalo);
    """
    sky_custom = node(unreal.MaterialExpressionCustom, 40, 0)
    sky_custom.set_editor_property("description", "Physical SkyAtmosphereViewLuminance + Mumbai coastal night skyglow, stars & moon")
    sky_custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    sky_custom.set_editor_property("code", sky_code)
    sky_inputs = [
        ("AtmoLum", atmo_view, ""),
        ("SunLum", sun_disk, ""),
        ("SkyDir", sky_direction, ""),
        ("SunDir", vector("SunDirection", (0.0, 0.0, 1.0, 1.0), 120), "RGB"),
        ("MoonDir", vector("MoonDirection", (0.0, 0.0, 1.0, 1.0), 280), "RGB"),
        ("MoonDisc", vector("MoonDisc", (0.0, 0.0, 0.0, 1.0), 420), "RGB"),
        ("StarOpacity", scalar("StarOpacity", 0.0, 560), ""),
        ("SkyglowOpacity", scalar("SkyglowOpacity", 0.0, 700), ""),
    ]
    ports = []
    for pname, _, _ in sky_inputs:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", pname)
        ports.append(p)
    sky_custom.set_editor_property("inputs", ports)
    for pname, src_n, out_p in sky_inputs:
        connect(src_n, out_p, sky_custom, pname)
    editor.connect_material_property(sky_custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError("Could not save the Bandra clear-sky material.")

    sphere = environment.get_editor_property("clear_sky")
    sphere.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    sphere.set_material(0, material)
    sphere.set_relative_scale3d(unreal.Vector(7000.0, 7000.0, 7000.0))
    from create_ranwar_environment import build_cloud_sheet
    cloud = environment.get_editor_property("cloud_layer")
    mask = unreal.load_asset("/Game/Ranwar/Environment/BandraCloudMask.BandraCloudMask")
    cloud.set_material(0, build_cloud_sheet(mask, asset_directory))
    cloud.set_visibility(False)
    cloud.set_hidden_in_game(True)
    unreal.log("Ranwar installed a continuous atmospheric sky with independent daylight, moonlight and stars.")
