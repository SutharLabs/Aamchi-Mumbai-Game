"""Author the DX11 Bandstand ocean without a heavyweight water plugin."""

import unreal


# Coordinates are in metres. The UV stores seaward distance supplied by the mesh.
WATER = """
float2 xy = WaterXY;
float3 view = normalize(ViewDirection);
float a = dot(xy, float2(0.13, 0.52)) - TimeSeconds * 0.92;
float b = dot(xy, float2(-0.29, 0.78)) - TimeSeconds * 1.22;
float c = dot(xy, float2(0.71, 1.65)) - TimeSeconds * 1.85;
float d = dot(xy, float2(-2.84, 3.26)) - TimeSeconds * 2.60;
float fine = 1.0 - smoothstep(0.025, 0.30, length(fwidth(xy)));
float slope = 0.19 * cos(a) + 0.10 * cos(b) + fine * (0.06 * cos(c) + 0.021 * cos(d));
float3 normal = normalize(float3(-WaveStrength * (0.065 * cos(b) + fine * 0.04 * cos(c)),
                                -WaveStrength * slope, 1.0));
float3 reflected = reflect(-view, normal);
float glint = pow(saturate(dot(reflected, normalize(LightDirection))), lerp(95.0, 49.0, saturate(WaveStrength - 0.55)));
float shore = 1.0 - smoothstep(3.0, 24.0, UV.x);
float phase = 0.52 * sin(a) + 0.30 * sin(b) + 0.11 * sin(c);
float fracture = smoothstep(-0.42, 0.39, sin(0.36 * xy.x + 0.25 * xy.y) + 0.27 * sin(c));
float breaker = sin(0.91 * UV.x + 0.082 * xy.x + 0.41 * sin(0.13 * xy.x) + TimeSeconds * 1.25);
float crest = smoothstep(0.72, 0.94, breaker + 0.13 * phase);
float breakingBand = 1.0 - smoothstep(2.0, 14.0, UV.x);
float foam = saturate(breakingBand * crest * fracture * WaveStrength * lerp(0.46, 1.0, fine));
float fresnel = 0.02 + 0.98 * pow(1.0 - saturate(dot(view, normal)), 5.0);
float3 deep = WaterBase * (0.79 + 0.11 * phase);
float3 reflectedSky = WaterBase * float3(1.29, 1.53, 1.69);
float3 offshoreColor = lerp(deep, reflectedSky, fresnel);
float3 shallow = WaterBase * float3(1.18, 1.17, 0.92);
float3 sea = lerp(offshoreColor, shallow, shore * (0.53 - 0.24 * fresnel));
float foamLight = dot(WaterBase, float3(0.2126, 0.7152, 0.0722));
return sea + WaterGlint * glint * lerp(0.37, 1.0, fresnel)
           + foamLight * float3(2.40, 2.52, 2.44) * foam;
"""


def register_bandra_shoreline(environment, axes, coast):
    # Match the authored game-XZ convention used for Bandra's roads and fixtures.
    height = coast["water_level_m"] + 0.16
    points = [unreal.Vector(*axes.position((-z, -x, height))) for x, z in coast["shoreline_xz"]]
    if len(points) < 2 or any(abs(point.z - 100.0 * height) > 0.01 for point in points):
        raise ValueError("Bandstand water must stay at its authored level below the roads.")
    if any(a.x <= b.x for a, b in zip(points, points[1:])):
        raise ValueError("The Bandstand shore must run continuously along negative Unreal X.")
    environment.set_editor_property("coast_shoreline", points)
    unreal.log(f"Bandstand open water registered from {len(points)} shoreline positions at {height:.2f} m.")
    return points


def install_bandra_water(actors, axes, metadata, asset_directory):
    coast = metadata.get("bandra_junction", {}).get("coast")
    if not coast:
        return
    shoreline = coast["shoreline_xz"]
    if len(shoreline) < 2:
        raise ValueError("Bandstand shoreline requires at least two mapped points.")
    environment = next(actor for actor in actors.get_all_level_actors()
                       if isinstance(actor, unreal.RanwarEnvironment))
    editor = unreal.MaterialEditingLibrary
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "BandraOpenWater", asset_directory, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create the Bandstand water material.")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    def create(kind, y):
        return editor.create_material_expression(material, kind, -550, y)

    def parameter(name, value, y):
        if isinstance(value, tuple):
            expression = create(unreal.MaterialExpressionVectorParameter, y)
            expression.set_editor_property("default_value", unreal.LinearColor(*value, 1.0))
            output = "RGB"
        else:
            expression = create(unreal.MaterialExpressionScalarParameter, y)
            expression.set_editor_property("default_value", value)
            output = ""
        expression.set_editor_property("parameter_name", name)
        return name, expression, output

    water_xy = create(unreal.MaterialExpressionTextureCoordinate, -340)
    water_xy.set_editor_property("coordinate_index", 1)
    inputs = [
        ("WaterXY", water_xy, ""),
        ("UV", create(unreal.MaterialExpressionTextureCoordinate, -215), ""),
        ("ViewDirection", create(unreal.MaterialExpressionCameraVectorWS, -90), ""),
        ("TimeSeconds", create(unreal.MaterialExpressionTime, 35), ""),
        parameter("WaterBase", (108.0, 264.0, 294.0), 160),
        parameter("LightDirection", (0.0, -1.0, 0.5), 285),
        parameter("WaterGlint", (2700.0, 2220.0, 1770.0), 410),
        parameter("WaveStrength", 0.7, 535),
    ]
    expression = editor.create_material_expression(material, unreal.MaterialExpressionCustom, -60, -90)
    expression.set_editor_property("description", "Bandstand swell, shallow crests and reflected light")
    expression.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    expression.set_editor_property("code", WATER)
    ports = []
    for name, _, _ in inputs:
        port = unreal.CustomInput()
        port.set_editor_property("input_name", name)
        ports.append(port)
    expression.set_editor_property("inputs", ports)
    for name, source, output in inputs:
        if not editor.connect_material_expressions(source, output, expression, name):
            raise RuntimeError(f"Could not connect water material input {name}.")
    if not editor.connect_material_property(expression, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the Bandstand water colour.")
    editor.recompile_material(material)
    if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(material):
        raise RuntimeError("Could not save the Bandstand water material.")
    register_bandra_shoreline(environment, axes, coast)
    environment.set_editor_property("coast_material", material)
