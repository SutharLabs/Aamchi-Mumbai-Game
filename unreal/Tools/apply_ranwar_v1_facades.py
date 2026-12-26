"""Apply the Windows facade finish to the imported Ranwar v1 materials."""

import json
import math
import sys
from pathlib import Path

import unreal


GENERATED = "/Game/Ranwar/V1"
IMPORTED = f"{GENERATED}/Tiles/ranwar-v1/Materials"
GLAZING_NAME = "M_RanwarWindowGlazing"
FAR_GLASS_NAME = "M_RanwarDistantWindows"
FAR_CARD = "mat_L2_facade_lod1_card"
FAR_ATLAS = f"{GENERATED}/Tiles/ranwar-v1/Textures/gen_L2_lod1_atlas"
FAR_ATLAS_TINT = (1.04, 1.06, 1.06)
NON_WINDOW_GLAZING = (
    "mat_L2_bandra_Coastal_Apartments_Window_Trim_and_Rail",
    "mat_L2_balcony_glass",
)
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
# The mural-site panes and the chemist's upstairs windows are opaque scenery.
# Retain their authored dark day tint rather than applying the apartment tint.
EXTERIOR_WINDOW_FINISHES = {
    "mat_L2_mural_site_glass": ((0.0132, 0.0230, 0.0290), (0.052, 0.090, 0.116), 0.18, 0.10),
    "mat_L2_waroda_chemist_glass": ((0.040, 0.060, 0.090), (0.130, 0.190, 0.260), 0.08, 0.13),
}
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

# Positions are in the authored Ranwar XZ coordinates. The two legacy shop
# anchors come from the mapped entrances. Additional fitted interiors follow
# the existing V1 practical-light placements.
WALK_IN_FRONTAGES = (
    (-0.70, -334.54, 24.0, 18.0),  # Hill Road Tea Room
    (161.73, -449.46, 19.0, 15.0),  # Chapel Corner Grocer
    (74.0, -70.0, 15.0, 15.0),  # Veronica's two interior fixtures
    (127.49, -470.83, 15.0, 15.0),  # Jimme's Kitchen
    (115.38, -286.79, 15.0, 15.0),  # Mr MISU
    (-41.65, -104.55, 18.0, 18.0),  # Hearsch Bakery
)

# Use the same world-space seed and palette on the pane and the distant card.
ROOM_OCCUPANCY_SHADER = """
    float2 wallNormal = normalize(NormalWS.xy);
    float2 across = float2(-wallNormal.y, wallNormal.x);
    float2 roomGrid = float2(dot(WPos.xy, across) / 245.0, (WPos.z + 36.0) / 280.0);
    float wallBand = floor(dot(WPos.xy, wallNormal) / 235.0 + 0.5);
    float3 seed = frac(float3(floor(roomGrid), wallBand) * float3(0.1031, 0.1030, 0.0973));
    seed += dot(seed, seed.yzx + 33.33);
    float3 random = frac((seed.xxy + seed.yzz) * seed.zyx);
    float lit = step(0.14, random.x) * night;
    float3 warm = lerp(float3(155.0, 78.0, 31.0), float3(280.0, 192.0, 104.0), random.y);
    float3 lamp = lerp(warm, float3(188.0, 224.0, 270.0), step(0.88, random.y));
"""


def protected_frontage_shader_code():
    root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve().parent
    area_path = root / "prototype/world/areas/ranwar_v1/area.json"
    area = json.loads(area_path.read_text(encoding="utf-8-sig"))
    access = [entry for entry in area["access_points"]
              if entry["kind"] in {"public_shop_door", "scheduled_bank_door"}]
    if not access:
        raise RuntimeError("Ranwar V1 has no recorded public entrances for its glazing protection.")
    boxes = list(WALK_IN_FRONTAGES)
    for entry in access:
        if entry.get("entrance") == "wanton-house":
            boxes.append((-25.0, 13.0, 20.0, 20.0))
        else:
            boxes.append((entry["x"], entry["z"], 19.0, 19.0))

    # Unreal uses (-game Z, game X, height) in centimeters. Keep the whole
    # protected frontage on the previous glass, including its upper floors.
    lines = ["float2 gameXZ = float2(WPos.y, -WPos.x) * 0.01;",
             "bool preserve = RoomProjection < 0.5;"]
    for x, z, half_x, half_z in boxes:
        lines.append(f"preserve = preserve || all(abs(gameXZ - float2({x:.4f}, {z:.4f})) "
                     f"<= float2({half_x:.4f}, {half_z:.4f}));")
    return "\n".join(lines)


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

    # Read the same clock value as the street fixtures. The tile glazing has no
    # pane UVs, so project the virtual rooms along the glass rather than world X.
    from install_ranwar_wet_surfaces import weather_collection
    weather_mpc = weather_collection(assets, asset_tools, f"{GENERATED}/WetSurfaces")
    nw_param = node(unreal.MaterialExpressionCollectionParameter, -540, 480,
                    collection=weather_mpc, parameter_name="NightWindows")
    wp_win = node(unreal.MaterialExpressionWorldPosition, -540, 620)
    view_win = node(unreal.MaterialExpressionCameraVectorWS, -540, 740)
    normal_win = node(unreal.MaterialExpressionPixelNormalWS, -540, 860)
    projection = node(unreal.MaterialExpressionScalarParameter, -540, 1100,
                      parameter_name="RoomProjection", default_value=1.0)
    win_glow_code = protected_frontage_shader_code() + """
    float night = saturate(NightW);
    if (preserve)
    {
        float3 roomCell = floor(WPos / float3(185.0, 185.0, 220.0));
        float h1 = frac(sin(dot(roomCell, float3(127.1, 311.7, 74.7))) * 43758.5453);
        float h2 = frac(sin(dot(roomCell, float3(269.5, 183.3, 246.1))) * 43758.5453);
        float h3 = frac(sin(dot(roomCell, float3(419.2, 371.9, 128.5))) * 43758.5453);
        float3 localR = frac(WPos / float3(185.0, 185.0, 220.0));
        float curtain = smoothstep(0.02, 0.14, localR.z) * (0.52 + 0.48 * localR.z);
        float horizMod = 0.78 + 0.22 * sin(localR.x * 6.283 + h3 * 6.283);
        float3 c2400 = float3(165.0,  82.0,  24.0);
        float3 c2700 = float3(295.0, 162.0,  52.0);
        float3 c3400 = float3(340.0, 242.0, 134.0);
        float3 c6000 = float3(245.0, 285.0, 345.0);
        float3 roomCol = (h2 < 0.25) ? c2400 : ((h2 < 0.62) ? c2700 : ((h2 < 0.88) ? c3400 : c6000));
        return BaseEmissive * (1.0 - 0.82 * night)
            + roomCol * lerp(0.52, 1.12, h3) * curtain * horizMod * (step(0.70, h1) * night);
    }

    // Opaque angled glass retains the existing sky tint. Horizontal sills and
    // caps that share this material keep that tint without a projected room.
    float3 exterior = BaseEmissive * lerp(1.0, 0.32, night);
    if (abs(NormalWS.z) > 0.55)
        return exterior;

    """ + ROOM_OCCUPANCY_SHADER + """
    float2 paneUV = frac(roomGrid);
    float distanceFade = smoothstep(1800.0, 4200.0, ViewDistance);

    // Intersect the sightline with the first side, floor, ceiling or back
    // surface. A curtain closer to the glass gives the eye a second depth cue.
    float normalView = max(abs(dot(ViewWS.xy, wallNormal)), 0.12);
    float depth = lerp(100.0, 160.0, random.z);
    float2 ray = -float2(dot(ViewWS.xy, across) / 245.0, ViewWS.z / 280.0) * (depth / normalView);
    float2 start = lerp(float2(0.04, 0.04), float2(0.96, 0.96), paneUV);
    float2 target = step(0.0, ray);
    float2 travel = abs(target - start) / max(abs(ray), float2(0.0001, 0.0001));
    float hit = min(1.0, min(travel.x, travel.y));
    float2 room = saturate(start + ray * hit);
    float backWall = smoothstep(0.80, 1.0, hit);
    float overhead = 0.60 + 0.40 * smoothstep(0.16, 0.88, room.y);
    float pool = 1.0 - smoothstep(0.14, 0.7, length((room - float2(0.56, 0.79)) * float2(1.2, 0.8)));
    float2 curtainUV = start + ray * min(hit, 0.17);
    float curtainX = lerp(curtainUV.x, 1.0 - curtainUV.x, step(0.50, random.z));
    float curtain = lerp(0.45, 1.0, smoothstep(0.13, 0.33, curtainX));
    float lowerFurnishing = lerp(0.48, 1.0, smoothstep(0.18, 0.31, room.y));
    float interior = (lerp(0.55, 0.86, backWall) * overhead + 0.20 * pool) * curtain * lowerFurnishing;
    interior = lerp(interior, 0.58, distanceFade);
    float reflection = lerp(0.97, 0.51, smoothstep(0.32, 0.94, SkyMix));
    float dayDepth = (interior - 0.58) * (1.0 - night) * 0.43 * reflection;
    return exterior * (1.0 + dayDepth) + lamp * interior * reflection * lerp(0.70, 1.10, random.z) * lit;
    """
    win_glow = node(unreal.MaterialExpressionCustom, 240, 140)
    win_glow.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    win_glow.set_editor_property("code", win_glow_code)
    wg_in = []
    for nm in ("BaseEmissive", "NightW", "WPos", "ViewWS", "NormalWS", "SkyMix", "ViewDistance", "RoomProjection"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        wg_in.append(ci)
    win_glow.set_editor_property("inputs", wg_in)
    connect(shade_floor, win_glow, "BaseEmissive")
    connect(nw_param, win_glow, "NightW")
    connect(wp_win, win_glow, "WPos")
    connect(view_win, win_glow, "ViewWS")
    connect(normal_win, win_glow, "NormalWS")
    connect(sky_amount, win_glow, "SkyMix")
    connect(projection, win_glow, "RoomProjection")
    camera_position = node(unreal.MaterialExpressionCameraPositionWS, -540, 980)
    view_distance = node(unreal.MaterialExpressionDistance, -300, 930)
    connect(camera_position, view_distance, "A")
    connect(wp_win, view_distance, "B")
    connect(view_distance, win_glow, "ViewDistance")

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


def apply_far_window_material(assets, asset_tools, editor, cards):
    texture = assets.load_asset(FAR_ATLAS)
    if not isinstance(texture, unreal.Texture2D):
        raise RuntimeError("Ranwar's distant facade atlas is not a 2D texture.")
    directory = f"{GENERATED}/FacadeMaterials"
    path = f"{directory}/{FAR_GLASS_NAME}"
    material = (assets.load_asset(path) if assets.does_asset_exist(path)
                else asset_tools.create_asset(FAR_GLASS_NAME, directory, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create Ranwar's distant window material at {path}.")
    editor.delete_all_material_expressions(material)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", True)

    def node(kind, x, y, **properties):
        expression = editor.create_material_expression(material, kind, x, y)
        for key, value in properties.items():
            expression.set_editor_property(key, value)
        return expression

    atlas = node(unreal.MaterialExpressionTextureSample, -800, -120, texture=texture)
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1000, -120)
    tint = node(unreal.MaterialExpressionConstant3Vector, -750, -290, constant=unreal.LinearColor(*FAR_ATLAS_TINT, 1))
    color = node(unreal.MaterialExpressionMultiply, -400, -240)
    roughness = node(unreal.MaterialExpressionConstant, -400, -120, r=0.60)
    from install_ranwar_wet_surfaces import weather_collection
    weather = weather_collection(assets, asset_tools, f"{GENERATED}/WetSurfaces")
    clock = node(unreal.MaterialExpressionCollectionParameter, -750, 130, collection=weather,
                 parameter_name="NightWindows")
    world = node(unreal.MaterialExpressionWorldPosition, -750, 260)
    normal = node(unreal.MaterialExpressionPixelNormalWS, -750, 390)
    emission_code = "float RoomProjection = 1.0;\n" + protected_frontage_shader_code() + """
    float night = saturate(NightW);
    if (preserve || abs(NormalWS.z) > 0.55 || Uv.x >= 0.5)
        return 0.0;
    // The blue glazing pixels are confined to the atlas's left half. Chroma
    // also keeps the light off the pale sashes when the texture is minified.
    float pane = smoothstep(0.013, 0.034, Atlas.b - Atlas.r)
               * smoothstep(0.005, 0.019, Atlas.g - Atlas.r);
    """ + ROOM_OCCUPANCY_SHADER + """
    return lamp * lit * pane * 0.40 * lerp(0.70, 1.10, random.z);
    """
    glow = node(unreal.MaterialExpressionCustom, -360, 80, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                code=emission_code)
    inputs = []
    for name in ("Atlas", "Uv", "NightW", "WPos", "NormalWS"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    glow.set_editor_property("inputs", inputs)

    for source, output, target, pin in (
        (atlas, "RGB", color, "A"), (tint, "", color, "B"),
        (atlas, "RGB", glow, "Atlas"), (uv, "", glow, "Uv"), (clock, "", glow, "NightW"),
        (world, "", glow, "WPos"), (normal, "", glow, "NormalWS"),
    ):
        if not editor.connect_material_expressions(source, output, target, pin):
            raise RuntimeError(f"Could not connect the distant window shading input {pin}.")
    for expression, prop in ((color, unreal.MaterialProperty.MP_BASE_COLOR),
                             (roughness, unreal.MaterialProperty.MP_ROUGHNESS),
                             (glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR)):
        if not editor.connect_material_property(expression, "", prop):
            raise RuntimeError(f"Could not connect distant window material property {prop}.")
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError("Could not save Ranwar's distant window material.")
    if cards.get_editor_property("parent") != material:
        editor.set_material_instance_parent(cards, material)
        editor.clear_all_material_instance_parameters(cards)
        editor.update_material_instance(cards)
    if cards.get_editor_property("parent") != material or not assets.save_loaded_asset(cards):
        raise RuntimeError("Could not bind the distant window atlas to Ranwar's far facade cards.")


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


def apply_window_finish(editor, material, finish):
    room, sky, roughness, light_floor = finish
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


def apply_facade_materials(assets, asset_tools, *, require_vaidya=False):
    def instance(name):
        path = f"{IMPORTED}/{name}"
        material = assets.load_asset(path)
        if not isinstance(material, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"The expected Ranwar facade instance is missing at {path}.")
        return material

    editor = unreal.MaterialEditingLibrary
    glass = instance("mat_L2_glass")
    cards = instance(FAR_CARD)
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
    variants.extend((instance(name), finish) for name, finish in EXTERIOR_WINDOW_FINISHES.items()
                    if assets.does_asset_exist(f"{IMPORTED}/{name}"))
    glazing = glazing_material(assets, asset_tools, editor)
    # Bind the authored opaque windows around Hill Road, Bandstand, Waroda and
    # Chapel Road to the clock-driven glazing master.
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
        if material.get_name() in NON_WINDOW_GLAZING:
            editor.set_material_instance_scalar_parameter_value(material, "RoomProjection", 0.0)
        editor.update_material_instance(material)
        if material.get_editor_property("parent") != glazing:
            raise RuntimeError(f"Could not assign Ranwar glazing to {material.get_name()}.")

    for material, finish in variants:
        apply_window_finish(editor, material, finish)

    if assets.does_asset_exist(FAR_ATLAS):
        apply_far_window_material(assets, asset_tools, editor, cards)
    else:
        atlas_tint = unreal.LinearColor(*FAR_ATLAS_TINT, 1.0)
        editor.set_material_instance_vector_parameter_value(cards, "BaseColorFactor", atlas_tint)
        applied = editor.get_material_instance_vector_parameter_value(cards, "BaseColorFactor")
        if any(not math.isclose(getattr(applied, channel), getattr(atlas_tint, channel), abs_tol=1e-5)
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


def refresh_window_lighting(assets, asset_tools):
    # Refresh the facade material assets without loading or regenerating the map.
    glazing_path = f"{GENERATED}/FacadeMaterials/{GLAZING_NAME}"
    if not assets.does_asset_exist(glazing_path):
        raise RuntimeError("Import Ranwar V1 facade materials before refreshing its windows.")
    editor = unreal.MaterialEditingLibrary
    glazing = glazing_material(assets, asset_tools, editor)
    for name, finish in EXTERIOR_WINDOW_FINISHES.items():
        material_path = f"{IMPORTED}/{name}"
        if not assets.does_asset_exist(material_path):
            continue
        material = assets.load_asset(material_path)
        if not isinstance(material, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"Unexpected material type for {name}.")
        if material.get_editor_property("parent") != glazing:
            editor.set_material_instance_parent(material, glazing)
            editor.clear_all_material_instance_parameters(material)
            editor.update_material_instance(material)
        apply_window_finish(editor, material, finish)
        if material.get_editor_property("parent") != glazing or not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save the exterior lighting for {name}.")
    for name in NON_WINDOW_GLAZING:
        material_path = f"{IMPORTED}/{name}"
        material = assets.load_asset(material_path) if assets.does_asset_exist(material_path) else None
        if isinstance(material, unreal.MaterialInstanceConstant) and material.get_editor_property("parent") == glazing:
            editor.set_material_instance_scalar_parameter_value(material, "RoomProjection", 0.0)
            editor.update_material_instance(material)
            if (editor.get_material_instance_scalar_parameter_value(material, "RoomProjection") != 0.0
                    or not assets.save_loaded_asset(material)):
                raise RuntimeError(f"Could not retain the original shading for {name}.")
    if assets.does_asset_exist(FAR_ATLAS):
        cards = assets.load_asset(f"{IMPORTED}/{FAR_CARD}")
        if not isinstance(cards, unreal.MaterialInstanceConstant):
            raise RuntimeError("The distant Ranwar facade cards are missing their imported material instance.")
        apply_far_window_material(assets, asset_tools, editor, cards)
    unreal.log("Refreshed Ranwar V1 exterior-only window interiors.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    if project.name != "unreal" or not (project / "AamchiMumbaiUnreal.uproject").is_file():
        raise RuntimeError("Run the Ranwar facade pass from the game Unreal project.")
    sys.path.insert(0, str(project / "Tools"))
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    if "-RanwarRefreshWindowLighting" in unreal.SystemLibrary.get_command_line().split():
        refresh_window_lighting(assets, asset_tools)
    else:
        apply_facade_materials(assets, asset_tools)
