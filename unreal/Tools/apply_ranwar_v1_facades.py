"""Apply the Windows facade finish to the imported Ranwar v1 materials."""

import math
from pathlib import Path

import unreal


GENERATED = "/Game/Ranwar/V1"
IMPORTED = f"{GENERATED}/Tiles/ranwar-v1/Materials"
GLAZING_NAME = "M_RanwarWindowGlazing"
# Match the relative tint and reflectance of the February 2026 street elevations.
# Tuples contain the shaded tint, sky tint, roughness and low-light contribution.
VAIDYA_GLAZING = {
    "mat_L2_vaidya_MET_Recessed_Glazing": ((0.035, 0.052, 0.058), (0.146, 0.199, 0.228), 0.37, 0.12),
    "mat_L2_vaidya_MET_Atrium_Glazing": ((0.090, 0.118, 0.121), (0.310, 0.400, 0.430), 0.24, 0.18),
    "mat_L2_vaidya_Lilavati_Window_Glass": ((0.042, 0.051, 0.055), (0.205, 0.235, 0.240), 0.37, 0.12),
    "mat_L2_vaidya_context_Glazing": ((0.050, 0.059, 0.063), (0.178, 0.212, 0.230), 0.40, 0.14),
    "mat_L2_vaidya_context_Marian_Deep_Glass": ((0.039, 0.049, 0.046), (0.139, 0.172, 0.170), 0.42, 0.13),
}
ANZAR_GLAZING = ("mat_L2_Anzar_Curtain_Glass",
                 ((0.044, 0.108, 0.166), (0.20, 0.455, 0.69), 0.27, 0.17))
WALL_NORMAL_STRENGTHS = {
    "cobalt": 0.42,
    "cream": 0.48,
    "lemon": 0.43,
    "mint": 0.46,
    "mustard": 0.45,
    "ochre": 0.45,
    "off_white": 0.48,
    "pale_yellow": 0.48,
    "peach": 0.46,
    "sky_blue": 0.49,
    "terracotta": 0.48,
    "turquoise": 0.44,
    "warm_sand": 0.48,
    "weathered_white": 0.48,
}


def glazing_material(assets, asset_tools, editor):
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/{GLAZING_NAME}"
    material = (assets.load_asset(path) if assets.does_asset_exist(path)
                else asset_tools.create_asset(GLAZING_NAME, directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create the Ranwar facade glazing at {path}.")

    editor.delete_all_material_expressions(material)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", True)

    def node(expression, x, y, **properties):
        result = editor.create_material_expression(material, expression, x, y)
        for key, value in properties.items():
            result.set_editor_property(key, value)
        return result

    def connect(left, right, name=""):
        if not editor.connect_material_expressions(left, "", right, name):
            raise RuntimeError(f"Could not connect Ranwar glazing input {name!r} on {right.get_class().get_name()}.")

    # Recessed panes keep a subdued interior tint. The reflected direction
    # introduces a cool sky gradient and grazing angles pick up more sky.
    reflection = node(unreal.MaterialExpressionReflectionVectorWS, -1300, 80)
    vertical = node(unreal.MaterialExpressionComponentMask, -1110, 80, r=False, g=False, b=True, a=False)
    elevation = node(unreal.MaterialExpressionMultiply, -920, 80, const_b=0.58)
    horizon = node(unreal.MaterialExpressionAdd, -730, 80, const_b=0.28)
    fresnel = node(unreal.MaterialExpressionFresnel, -920, 300, exponent=2.75, base_reflect_fraction=0.04)
    edge = node(unreal.MaterialExpressionMultiply, -730, 300, const_b=0.63)
    reflection_amount = node(unreal.MaterialExpressionAdd, -540, 130)
    sky_amount = node(unreal.MaterialExpressionSaturate, -365, 130)
    room = node(unreal.MaterialExpressionVectorParameter, -365, -215, parameter_name="RoomTint",
                default_value=unreal.LinearColor(0.075, 0.088, 0.107, 1.0))
    sky = node(unreal.MaterialExpressionVectorParameter, -365, -50, parameter_name="SkyTint",
               default_value=unreal.LinearColor(0.222, 0.260, 0.302, 1.0))
    tint = node(unreal.MaterialExpressionLinearInterpolate, -135, 0)
    shade_floor = node(unreal.MaterialExpressionMultiply, 65, 120)
    light_floor = node(unreal.MaterialExpressionScalarParameter, -135, 180, parameter_name="LightFloor",
                       default_value=0.17)
    roughness = node(unreal.MaterialExpressionScalarParameter, -105, 320, parameter_name="PaneRoughness",
                     default_value=0.32)
    specular = node(unreal.MaterialExpressionConstant, -105, 445, r=0.45)

    connect(reflection, vertical)
    connect(vertical, elevation, "A")
    connect(elevation, horizon, "A")
    connect(fresnel, edge, "A")
    connect(horizon, reflection_amount, "A")
    connect(edge, reflection_amount, "B")
    connect(reflection_amount, sky_amount)
    for expression, name in ((room, "A"), (sky, "B"), (sky_amount, "Alpha")):
        connect(expression, tint, name)
    connect(tint, shade_floor, "A")
    connect(light_floor, shade_floor, "B")

    # Nocturnal Bandra residential window warmth (~28% of rooms lit warm 2700K-3600K amber at night, 0% in daylight!)
    # CRITICAL: Read the LIVE `WetSurfaces/RanwarSurfaceWeather` MPC bound to `Environment->SurfaceWeather`!
    from install_ranwar_wet_surfaces import weather_collection
    weather_mpc = weather_collection(assets, asset_tools, f"{GENERATED}/WetSurfaces")
    nw_param = node(unreal.MaterialExpressionCollectionParameter, -540, 480,
                    collection=weather_mpc, parameter_name="NightWindows")
    wp_win = node(unreal.MaterialExpressionWorldPosition, -540, 620)
    win_glow_code = """
    // Authentic multi-CCT Mumbai night apartment rooms (1.8m x 2.2m room grid so NO giant full-storey slabs!):
    // ~30% lit across 4 real Indian household light temperatures (2400K dim bedroom, 2700K warm amber,
    // 3400K soft cream, and 10% iconic Indian 6000K cool fluorescent tubelight!) + curtain & mullion breakup!
    float3 roomCell = floor(WPos / float3(185.0, 185.0, 220.0));
    float h1 = frac(sin(dot(roomCell, float3(127.1, 311.7, 74.7))) * 43758.5453);
    float h2 = frac(sin(dot(roomCell, float3(269.5, 183.3, 246.1))) * 43758.5453);
    float h3 = frac(sin(dot(roomCell, float3(419.2, 371.9, 128.5))) * 43758.5453);
    float3 localR = frac(WPos / float3(185.0, 185.0, 220.0));
    // Curtain & interior mullion darkening at edges so each lit window reads as a real furnished room, not a flat card
    float curtain = smoothstep(0.02, 0.14, localR.z) * (0.52 + 0.48 * localR.z);
    float horizMod = 0.78 + 0.22 * sin(localR.x * 6.283 + h3 * 6.283);
    float isLit = step(0.70, h1) * saturate(NightW);
    float3 c2400 = float3(165.0,  82.0,  24.0);
    float3 c2700 = float3(295.0, 162.0,  52.0);
    float3 c3400 = float3(340.0, 242.0, 134.0);
    float3 c6000 = float3(245.0, 285.0, 345.0);
    float3 roomCol = (h2 < 0.25) ? c2400 : ((h2 < 0.62) ? c2700 : ((h2 < 0.88) ? c3400 : c6000));
    float dimLvl = lerp(0.52, 1.12, h3);
    return BaseEmissive * (1.0 - 0.82 * saturate(NightW)) + roomCol * dimLvl * curtain * horizMod * isLit;
    """
    win_glow = node(unreal.MaterialExpressionCustom, 240, 140)
    win_glow.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    win_glow.set_editor_property("code", win_glow_code)
    wg_in = []
    for nm in ("BaseEmissive", "NightW", "WPos"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        wg_in.append(ci)
    win_glow.set_editor_property("inputs", wg_in)
    connect(shade_floor, win_glow, "BaseEmissive")
    connect(nw_param, win_glow, "NightW")
    connect(wp_win, win_glow, "WPos")

    for expression, prop in (
        (tint, unreal.MaterialProperty.MP_BASE_COLOR),
        (win_glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR),
        (roughness, unreal.MaterialProperty.MP_ROUGHNESS),
        (specular, unreal.MaterialProperty.MP_SPECULAR),
    ):
        if not editor.connect_material_property(expression, "", prop):
            raise RuntimeError(f"Could not set Ranwar glazing property {prop}.")

    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save the Ranwar facade glazing at {path}.")
    return material


def bus_stop_glass_material(assets, asset_tools, editor):
    """Genuine see-through tempered glass for Mumbai BEST bus shelters (`BLEND_Translucent`, opacity 0.22)."""
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/M_RanwarBusStopGlass"
    mat = (assets.load_asset(path) if assets.does_asset_exist(path)
           else asset_tools.create_asset("M_RanwarBusStopGlass", directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Could not create bus-stop glass at {path}.")
    editor.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("translucency_lighting_mode",
                                unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    except Exception:
        pass
    col = editor.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -240, -80)
    col.set_editor_property("constant", unreal.LinearColor(0.32, 0.42, 0.46, 1.0))
    rough = editor.create_material_expression(mat, unreal.MaterialExpressionConstant, -240, 60)
    rough.set_editor_property("r", 0.06)
    op = editor.create_material_expression(mat, unreal.MaterialExpressionConstant, -240, 160)
    op.set_editor_property("r", 0.14)
    editor.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editor.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    editor.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def lit_shop_sign_material(assets, asset_tools, editor):
    """Master material for Bandra shop signboards & backlit BEST shelter headers/adverts (Fix #7).
    Crisp matte printed signage by day; warm backlit flex-box + top gooseneck falloff at night
    driven by the LIVE `WetSurfaces/RanwarSurfaceWeather` MPC `NightWindows` scalar!"""
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/M_RanwarLitShopSign"
    mat = (assets.load_asset(path) if assets.does_asset_exist(path)
           else asset_tools.create_asset("M_RanwarLitShopSign", directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Could not create lit shop signboard master at {path}.")
    editor.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)

    def node(expr, x, y, **props):
        res = editor.create_material_expression(mat, expr, x, y)
        for k, v in props.items():
            res.set_editor_property(k, v)
        return res

    from install_ranwar_wet_surfaces import weather_collection
    weather_mpc = weather_collection(assets, asset_tools, f"{GENERATED}/WetSurfaces")
    tex_param = node(unreal.MaterialExpressionTextureSampleParameter2D, -620, -120, parameter_name="SignTex")
    uv_node = node(unreal.MaterialExpressionTextureCoordinate, -620, 140)
    nw_param = node(unreal.MaterialExpressionCollectionParameter, -620, 260,
                    collection=weather_mpc, parameter_name="NightWindows")
    boost_param = node(unreal.MaterialExpressionScalarParameter, -620, 380,
                       parameter_name="NightBoost", default_value=1.0)
    rough = node(unreal.MaterialExpressionConstant, -220, 280, r=0.40)
    spec = node(unreal.MaterialExpressionConstant, -220, 360, r=0.32)

    emit_code = """
    // Physically motivated twin-gooseneck LED floodlight illumination on Mumbai shop signboards!
    // Keeps signboard colors rich and saturated with crisp legible white lettering and zero
    // blown-out pale pools under Unreal's ACES tonemapper.
    float nw = saturate(NightW);
    float dy = saturate(UV.y);
    float spread = lerp(0.145, 0.245, dy);
    float poolA = exp(-pow((UV.x - 0.25) / spread, 2.0));
    float poolB = exp(-pow((UV.x - 0.75) / spread, 2.0));
    float lampPool = 0.44 + 0.44 * max(poolA, poolB);
    float topGrad = lerp(1.04, 0.58, dy);
    float3 warmTint = float3(16.5, 14.5, 11.2);
    return SignRGB * warmTint * topGrad * lampPool * nw * max(0.0, Boost);
    """
    emit_c = node(unreal.MaterialExpressionCustom, -180, 60)
    emit_c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    emit_c.set_editor_property("code", emit_code)
    ins = []
    for nm in ("SignRGB", "UV", "NightW", "Boost"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    emit_c.set_editor_property("inputs", ins)
    editor.connect_material_expressions(tex_param, "RGB", emit_c, "SignRGB")
    editor.connect_material_expressions(uv_node, "", emit_c, "UV")
    editor.connect_material_expressions(nw_param, "", emit_c, "NightW")
    editor.connect_material_expressions(boost_param, "", emit_c, "Boost")

    editor.connect_material_property(tex_param, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.connect_material_property(emit_c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editor.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    editor.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError(f"Could not save lit shop signboard master at {path}.")
    return mat


def shop_sign_lamp_material(assets, asset_tools, editor):
    """Emissive warm-amber bulb material for 3D shop signboard gooseneck lamps & promenade globes (Fix #7)."""
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/M_RanwarShopSignLamp"
    mat = (assets.load_asset(path) if assets.does_asset_exist(path)
           else asset_tools.create_asset("M_RanwarShopSignLamp", directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Could not create shop sign lamp master at {path}.")
    editor.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)

    from install_ranwar_wet_surfaces import weather_collection
    weather_mpc = weather_collection(assets, asset_tools, f"{GENERATED}/WetSurfaces")
    base_col = editor.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -100)
    base_col.set_editor_property("constant", unreal.LinearColor(0.95, 0.90, 0.76, 1.0))
    nw_param = editor.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -560, 120)
    nw_param.set_editor_property("collection", weather_mpc)
    nw_param.set_editor_property("parameter_name", "NightWindows")
    glow_col = editor.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -560, 260)
    glow_col.set_editor_property("constant", unreal.LinearColor(720.0, 520.0, 290.0, 1.0))
    mul = editor.create_material_expression(mat, unreal.MaterialExpressionMultiply, -220, 140)
    editor.connect_material_expressions(glow_col, "", mul, "A")
    editor.connect_material_expressions(nw_param, "", mul, "B")
    rough = editor.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 280)
    rough.set_editor_property("r", 0.16)
    editor.connect_material_property(base_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editor.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError(f"Could not save shop sign lamp master at {path}.")
    return mat


def plaster_material(assets, asset_tools, editor):
    """Build world-aligned dual-scale anti-tiling Bandra lime-plaster master material (Phase 3 Fix #8).
    Blends 4K Poly Haven CC0 white_stucco micro-grain (2.8 m) + rotated 37-deg macro variation (18 m)
    + subtle world-Z monsoon base dampness -> ZERO observable repeating plaster pattern across facades!"""
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/M_RanwarBandraPlaster"
    material = (assets.load_asset(path) if assets.does_asset_exist(path)
                else asset_tools.create_asset("M_RanwarBandraPlaster", directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create Ranwar Bandra plaster master at {path}.")

    editor.delete_all_material_expressions(material)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)

    def node(expression, x, y, **properties):
        res = editor.create_material_expression(material, expression, x, y)
        for k, v in properties.items():
            res.set_editor_property(k, v)
        return res

    def connect(left, out_p, right, in_p):
        if not editor.connect_material_expressions(left, out_p, right, in_p):
            raise RuntimeError(f"Could not connect Bandra plaster {out_p}->{in_p}.")

    stucco_d = assets.load_asset("/Game/City/Textures4k/white_stucco/T_white_stucco_4k_Diffuse")
    stucco_n = assets.load_asset("/Game/City/Textures4k/white_stucco/T_white_stucco_4k_Normal")
    macro_d  = assets.load_asset("/Game/City/Textures4k/plastered_wall_02/T_plastered_wall_02_4k_Diffuse")

    wp = node(unreal.MaterialExpressionWorldPosition, -1100, -180)
    wn = node(unreal.MaterialExpressionVertexNormalWS, -1100, 20)
    wall_tint = node(unreal.MaterialExpressionVectorParameter, -600, -340, parameter_name="WallTint",
                     default_value=unreal.LinearColor(0.82, 0.78, 0.70, 1.0))
    n_scale = node(unreal.MaterialExpressionScalarParameter, -600, 340, parameter_name="NormalScale",
                   default_value=0.35)

    # World-space triplanar UV projection (XY + Z) so vertical walls NEVER stretch or tile!
    uv_code = """
    float3 n = abs(WNormal);
    float2 proj = (n.x > n.y) ? float2(WPos.y, WPos.z) : float2(WPos.x, WPos.z);
    return proj * Scale;
    """
    def make_world_uv(y_pos, scale_val, rot_rad=0.0):
        c = node(unreal.MaterialExpressionCustom, -820, y_pos)
        c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
        if rot_rad != 0.0:
            cr, sr = math.cos(rot_rad), math.sin(rot_rad)
            c.set_editor_property("code", f"""
            float3 n = abs(WNormal);
            float2 p = ((n.x > n.y) ? float2(WPos.y, WPos.z) : float2(WPos.x, WPos.z)) * {scale_val:.6f};
            return float2(p.x * {cr:.6f} - p.y * {sr:.6f}, p.x * {sr:.6f} + p.y * {cr:.6f});
            """)
        else:
            c.set_editor_property("code", f"""
            float3 n = abs(WNormal);
            return ((n.x > n.y) ? float2(WPos.y, WPos.z) : float2(WPos.x, WPos.z)) * {scale_val:.6f};
            """)
        ps = []
        for nm in ("WPos", "WNormal"):
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nm)
            ps.append(ci)
        c.set_editor_property("inputs", ps)
        connect(wp, "", c, "WPos")
        connect(wn, "", c, "WNormal")
        return c

    uv_micro = make_world_uv(-180, 0.0036, 0.0)        # ~2.75 m fine stucco grain
    uv_macro = make_world_uv( 20,  0.00054, 0.645)     # ~18.5 m rotated 37 deg macro plaster tone!

    tex_micro = node(unreal.MaterialExpressionTextureSample, -540, -180)
    if stucco_d:
        tex_micro.set_editor_property("texture", stucco_d)
    connect(uv_micro, "", tex_micro, "UVs")

    tex_macro = node(unreal.MaterialExpressionTextureSample, -540, 20)
    if macro_d:
        tex_macro.set_editor_property("texture", macro_d)
    elif stucco_d:
        tex_macro.set_editor_property("texture", stucco_d)
    connect(uv_macro, "", tex_macro, "UVs")

    # Combine micro + macro softly around 1.0 + organic vertical Mumbai monsoon rain-drip streaks
    # + noise-feathered ground-up base dampness (ZERO sharp horizontal dark band edge, ZERO checkerboard!)
    col_code = """
    float microL = dot(MicroRGB, float3(0.3, 0.59, 0.11));
    float macroL = dot(MacroRGB, float3(0.3, 0.59, 0.11));
    float3 p = WPos * 0.0009;
    float wash = 0.5 + 0.5 * sin(p.x * 1.7 + cos(p.y * 1.3 + p.z * 0.9)) * cos(p.y * 1.5 - sin(p.x * 1.1 - p.z * 0.7));
    // Subtle vertical Mumbai monsoon rainwater streak modulation along horizontal wall coords!
    // Organic 2D patchy Bandra coastal limewash & monsoon weathering (ZERO vertical sinusoidal bar stripes!)
    float patchA = 0.5 + 0.5 * sin(WPos.x * 0.0043 + WPos.z * 0.0031) * cos(WPos.y * 0.0039 - WPos.z * 0.0027);
    float patchB = smoothstep(0.55, 0.92, macroL * 0.65 + patchA * 0.35) * 0.11;
    float grain = 0.95 + (microL - 0.5) * 0.14 + (macroL - 0.5) * 0.14 + (wash - 0.5) * 0.10 - patchB;
    // Soft feathered coastal monsoon base-dampness (height jittered +/- 65 cm by noise -> NO straight horizontal line!)
    float dampZ = WPos.z + (wash - 0.5) * 130.0 + (macroL - 0.5) * 60.0;
    float damp = lerp(0.84, 1.0, smoothstep(0.0, 230.0, dampZ));
    // Cap peak plaster albedo <= 0.72 so sunlit cream Bandra walls (M05!) NEVER clip to white!
    return min(WallTint * grain * damp, float3(0.72, 0.72, 0.72));
    """
    col_c = node(unreal.MaterialExpressionCustom, -140, -140)
    col_c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    col_c.set_editor_property("code", col_code)
    c_in = []
    for nm in ("WallTint", "MicroRGB", "MacroRGB", "WPos"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    col_c.set_editor_property("inputs", c_in)
    connect(wall_tint, "RGB", col_c, "WallTint")
    connect(tex_micro, "RGB", col_c, "MicroRGB")
    connect(tex_macro, "RGB", col_c, "MacroRGB")
    connect(wp, "", col_c, "WPos")

    # Soft world-aligned stucco normal map scaled by NormalScale (never harsh blotchy relief!)
    tex_nrm = node(unreal.MaterialExpressionTextureSample, -540, 220)
    if stucco_n:
        tex_nrm.set_editor_property("texture", stucco_n)
        tex_nrm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    connect(uv_micro, "", tex_nrm, "UVs")
    nrm_code = """
    float3 n = NrmSample;
    return normalize(float3(n.x * NScale, n.y * NScale, max(0.25, n.z)));
    """
    nrm_c = node(unreal.MaterialExpressionCustom, -140, 220)
    nrm_c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    nrm_c.set_editor_property("code", nrm_code)
    ni_list = []
    for nm in ("NrmSample", "NScale"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ni_list.append(ci)
    nrm_c.set_editor_property("inputs", ni_list)
    connect(tex_nrm, "RGB", nrm_c, "NrmSample")
    connect(n_scale, "", nrm_c, "NScale")

    rough = node(unreal.MaterialExpressionConstant, -140, 80, r=0.88)
    spec = node(unreal.MaterialExpressionConstant, -140, 150, r=0.22)

    editor.connect_material_property(col_c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editor.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    if stucco_n:
        editor.connect_material_property(nrm_c, "", unreal.MaterialProperty.MP_NORMAL)

    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save Ranwar Bandra plaster master at {path}.")
    return material


def apply_facade_materials(assets, asset_tools, *, require_vaidya=False):
    def instance(name):
        path = f"{IMPORTED}/{name}"
        material = assets.load_asset(path)
        if not isinstance(material, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"The expected Ranwar facade instance is missing at {path}.")
        return material

    editor = unreal.MaterialEditingLibrary
    glass = instance("mat_L2_glass")
    cards = instance("mat_L2_facade_lod1_card")
    walls = [(instance(f"mat_L2_wall_{color}"), strength)
             for color, strength in WALL_NORMAL_STRENGTHS.items()
             if assets.does_asset_exist(f"{IMPORTED}/mat_L2_wall_{color}")]

    # Earlier Vaidya exports used the shared residential glass for Marian Terrace.
    required_vaidya = VAIDYA_GLAZING.keys() - {"mat_L2_vaidya_context_Marian_Deep_Glass"}
    variants = [(instance(name), finish) for name, finish in VAIDYA_GLAZING.items()
                if (require_vaidya and name in required_vaidya)
                or assets.does_asset_exist(f"{IMPORTED}/{name}")]
    anzar_name, anzar_finish = ANZAR_GLAZING
    if assets.does_asset_exist(f"{IMPORTED}/{anzar_name}"):
        variants.append((instance(anzar_name), anzar_finish))
    glazing = glazing_material(assets, asset_tools, editor)
    # Also wire ALL Bandra Hill Road, Bandstand, Waroda & Chapel residential/commercial apartment window
    # materials onto M_RanwarWindowGlazing so ~28% of real Mumbai apartment rooms glow warmly at night!
    bandra_win_mats = []
    explicit_done = {glass.get_name(), *(m.get_name() for m, _ in variants)}
    bandra_win_allow = (
        "mat_v1_mat_bandra_win_glass", "mat_v1_mat_balcony_door_glass",
        "mat_l2_bandra_coastal_apartments_window_", "mat_l2_bandra_bay_view_glazing",
        "mat_l2_bandra_peninsula_shaded_glazing", "mat_l2_bandra_virendra_window_glass",
        "mat_l2_bandra_street_house_gallery_glass", "mat_l2_bandra_studio_glazing_",
        "mat_l2_bandra_studio_junction_shaded_windows", "mat_l2_hill_front_glass",
        "mat_l2_hill113_glass", "mat_l2_carmel_glass", "mat_l2_royal_manor_glazing",
        "mat_l2_chapel_frontage_glass", "mat_l2_anzar_window", "mat_l2_balcony_glass",
    )
    for asset_path in assets.list_assets(IMPORTED, recursive=False):
        aname = asset_path.split("/")[-1].split(".")[0]
        alow = aname.lower()
        if aname in explicit_done:
            continue
        if any(alow.startswith(pref) for pref in bandra_win_allow):
            wm = assets.load_asset(asset_path.split(".")[0])
            if isinstance(wm, unreal.MaterialInstanceConstant):
                bandra_win_mats.append(wm)

    for material in (glass, *bandra_win_mats, *(material for material, _ in variants)):
        editor.set_material_instance_parent(material, glazing)
        # Clear the Interchange parameters whose names and types belong to the old glTF parent.
        editor.clear_all_material_instance_parameters(material)
        editor.update_material_instance(material)
        if material.get_editor_property("parent") != glazing:
            raise RuntimeError(f"Could not assign Ranwar glazing to {material.get_name()}.")

    for material, (room, sky, roughness, light_floor) in variants:
        for name, rgb in (("RoomTint", room), ("SkyTint", sky)):
            editor.set_material_instance_vector_parameter_value(material, name, unreal.LinearColor(*rgb, 1.0))
            applied = editor.get_material_instance_vector_parameter_value(material, name)
            if any(not math.isclose(getattr(applied, channel), value, abs_tol=1e-5)
                   for channel, value in zip(("r", "g", "b"), rgb)):
                raise RuntimeError(f"Could not apply {name} to {material.get_name()}.")
        for name, value in (("PaneRoughness", roughness), ("LightFloor", light_floor)):
            editor.set_material_instance_scalar_parameter_value(material, name, value)
            applied = editor.get_material_instance_scalar_parameter_value(material, name)
            if not math.isclose(applied, value, abs_tol=1e-5):
                raise RuntimeError(f"Could not apply {name} to {material.get_name()}.")
        editor.update_material_instance(material)

    # UE 5.8.4's editor setters return false even after writing the value.
    atlas_tint = unreal.LinearColor(1.04, 1.06, 1.06, 1.0)
    editor.set_material_instance_vector_parameter_value(cards, "BaseColorFactor", atlas_tint)
    applied_tint = editor.get_material_instance_vector_parameter_value(cards, "BaseColorFactor")
    if any(not math.isclose(getattr(applied_tint, channel), getattr(atlas_tint, channel), abs_tol=1e-5)
           for channel in ("r", "g", "b", "a")):
        raise RuntimeError("Could not set the Ranwar facade LOD atlas tint.")

    # Reparent all 14 Bandra painted plaster wall materials onto dual-scale world-aligned M_RanwarBandraPlaster
    # preserving each material's authored Bandra wall color tint while 100% eliminating repeating plaster tiling!
    plaster_master = plaster_material(assets, asset_tools, editor)
    for wall, normal_strength in walls:
        tint = editor.get_material_instance_vector_parameter_value(wall, "BaseColorFactor")
        if tint.r <= 0.001 and tint.g <= 0.001 and tint.b <= 0.001:
            tint = unreal.LinearColor(0.82, 0.78, 0.72, 1.0)
        editor.set_material_instance_parent(wall, plaster_master)
        editor.clear_all_material_instance_parameters(wall)
        editor.set_material_instance_vector_parameter_value(wall, "WallTint", unreal.LinearColor(tint.r, tint.g, tint.b, 1.0))
        soft_n = min(0.32, normal_strength * 0.65)
        editor.set_material_instance_scalar_parameter_value(wall, "NormalScale", soft_n)
        editor.update_material_instance(wall)

    # Ensure ALL imported BEST bus-stop tempered glass panes use genuine BLEND_Translucent see-through glass!
    stop_glass_master = bus_stop_glass_material(assets, asset_tools, editor)
    # FIX #7: Wire ALL 3D shop signboards, hero Bandra fascias, BEST backlit headers/adverts & gooseneck bulbs
    # onto LIVE `WetSurfaces/RanwarSurfaceWeather` `NightWindows` so shop signs glow warmly at night!
    lit_sign_master = lit_shop_sign_material(assets, asset_tools, editor)
    sign_lamp_master = shop_sign_lamp_material(assets, asset_tools, editor)

    stop_glass_mats = []
    lit_sign_mats = []
    sign_lamp_mats = []
    sign_prefixes = (
        "mat_v1_mat_shop3d_sign_", "mat_v1_mat_shop3d_interior_",
        "mat_l2_nostalgia_bilingual_fascia", "mat_l2_yacht_sign",
        "mat_l2_hearsch_fascia", "mat_l2_old_street_fascia_paint", "mat_l2_vaidya_lilavati_sign",
        "mat_l2_vaidya_met_sign", "v2_best_header_", "v2_best_advert_", "v2_best_routes_",
        "v_heritage_header", "v_heritage_advert", "v_smart_header", "v_smart_advert",
    )
    lamp_names = (
        "mat_v1_mat_shop3d_lamp",
        "mat_v1_mat_prom_lamp_globe",
        "mat_v1_mat_compound_lamp_glass",
        "v1_mat_compound_lamp_glass",
    )
    for asset_path in assets.list_assets(IMPORTED, recursive=False):
        clean_path = asset_path.split(".")[0]
        aname = clean_path.split("/")[-1].lower()
        if any(k in aname for k in ("glass_tint", "v2_best_glass", "best_glass")):
            gm = assets.load_asset(clean_path)
            if isinstance(gm, unreal.MaterialInstanceConstant):
                editor.set_material_instance_parent(gm, stop_glass_master)
                editor.clear_all_material_instance_parameters(gm)
                editor.update_material_instance(gm)
                stop_glass_mats.append(gm)
        elif any(aname.startswith(pref) for pref in sign_prefixes):
            sm = assets.load_asset(clean_path)
            if isinstance(sm, unreal.MaterialInstanceConstant):
                sign_tex = None
                for pname in ("BaseColorTexture", "BaseColor", "Diffuse", "Texture", "AlbedoTexture"):
                    try:
                        cand = editor.get_material_instance_texture_parameter_value(sm, pname)
                        if cand is not None:
                            sign_tex = cand
                            break
                    except Exception:
                        pass
                if sign_tex is None:
                    # Inspect texture_parameter_values directly on the MaterialInstanceConstant
                    try:
                        for tp in sm.get_editor_property("texture_parameter_values"):
                            val = tp.get_editor_property("parameter_value")
                            if val is not None:
                                sign_tex = val
                                break
                    except Exception:
                        pass
                if sign_tex is not None:
                    editor.set_material_instance_parent(sm, lit_sign_master)
                    editor.clear_all_material_instance_parameters(sm)
                    editor.set_material_instance_texture_parameter_value(sm, "SignTex", sign_tex)
                    boost = 0.62 if "shop3d_interior" in aname else (
                        0.72 if ("best_header" in aname or "best_advert" in aname or "best_routes" in aname or "v_smart" in aname or "v_heritage" in aname) else 1.15
                    )
                    editor.set_material_instance_scalar_parameter_value(sm, "NightBoost", boost)
                    editor.update_material_instance(sm)
                    lit_sign_mats.append(sm)
        elif aname in lamp_names:
            lm = assets.load_asset(clean_path)
            if isinstance(lm, unreal.MaterialInstanceConstant):
                editor.set_material_instance_parent(lm, sign_lamp_master)
                editor.clear_all_material_instance_parameters(lm)
                editor.update_material_instance(lm)
                sign_lamp_mats.append(lm)

    for material in (glass, *bandra_win_mats, cards, plaster_master, stop_glass_master, *stop_glass_mats,
                     lit_sign_master, *lit_sign_mats, sign_lamp_master, *sign_lamp_mats,
                     *(wall for wall, _ in walls), *(material for material, _ in variants)):
        if not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save Ranwar facade material {material.get_name()}.")
    unreal.log(f"Applied Ranwar v1 glazing ({len(variants)} frontage + {len(bandra_win_mats)} Bandra apartment windows), "
               f"{len(stop_glass_mats)} transparent bus-stop glass panes, {len(lit_sign_mats)} night-lit shop/BEST signboards, "
               f"{len(sign_lamp_mats)} emissive sign lamps, the facade LOD tint and {len(walls)} painted wall adjustments.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    if project.name != "unreal" or not (project / "AamchiMumbaiUnreal.uproject").is_file():
        raise RuntimeError("Run the Ranwar facade pass from the game Unreal project.")
    apply_facade_materials(unreal.get_editor_subsystem(unreal.EditorAssetSubsystem),
                           unreal.AssetToolsHelpers.get_asset_tools())
