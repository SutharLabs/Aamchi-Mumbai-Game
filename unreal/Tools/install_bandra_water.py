"""Author the DX11 Bandstand ocean without a heavyweight water plugin."""

import unreal


# Coordinates are in metres. The UV stores seaward distance supplied by the mesh.
WATER = """
float2 xy = WaterXY;
float3 view = normalize(ViewDirection);
// Cross-angled 0 deg / 57 deg / 118 deg multi-scale Arabian Sea swell & ripple normals (ZERO parallel banding!)
float2 pA = xy;
float2 pB = float2(0.5446 * xy.x - 0.8387 * xy.y, 0.8387 * xy.x + 0.5446 * xy.y);   // 57 deg rotated
float2 pC = float2(-0.4695 * xy.x - 0.8829 * xy.y, 0.8829 * xy.x - 0.4695 * xy.y); // 118 deg rotated
float w1 = dot(pA, float2(0.18, 0.37)) - TimeSeconds * 0.78;
float w2 = dot(pB, float2(0.29, 0.51)) - TimeSeconds * 1.13;
float w3 = dot(pC, float2(0.64, 0.88)) - TimeSeconds * 1.59;
float w4 = dot(pA, float2(1.72, -1.45)) - TimeSeconds * 2.27;
float w5 = dot(pB, float2(-2.85, 2.41)) - TimeSeconds * 2.91;
float fine = 1.0 - smoothstep(0.02, 0.36, length(fwidth(xy)));
float sx = -WaveStrength * (0.11 * cos(w1) + 0.09 * cos(w2) - 0.07 * cos(w3) + fine * (0.06 * cos(w4) - 0.04 * cos(w5)));
float sy = -WaveStrength * (0.14 * cos(w1) - 0.10 * cos(w2) + 0.08 * cos(w3) + fine * (-0.05 * cos(w4) + 0.04 * cos(w5)));
float3 normal = normalize(float3(sx, sy, 1.0));
float3 reflected = reflect(-view, normal);
float glintPower = lerp(96.0, 44.0, saturate(WaveStrength - 0.45));
float sunGlint = pow(saturate(dot(reflected, normalize(LightDirection))), glintPower);
float moonGlint = pow(saturate(dot(reflected, normalize(MoonDirection))), glintPower);

// Non-periodic domain-warped organic coastal whitewater surf visibly wrapping outer tetrapods & basalt (0..28m!)
float warp = 3.20 * sin(0.08 * pA.x + 0.05 * pA.y + TimeSeconds * 0.32)
           + 1.85 * sin(0.21 * pB.x - 0.16 * pB.y - TimeSeconds * 0.44);
float shoreDist = max(0.0, UV.x + warp);
float shore = 1.0 - smoothstep(2.0, 38.0, shoreDist);
float phase = 0.42 * sin(w1) + 0.30 * sin(w2) + 0.18 * sin(w3) + 0.10 * sin(w4);
float cellA = saturate(0.5 + 0.36 * sin(0.54 * pA.x + 0.48 * pA.y + w3) + 0.34 * sin(0.98 * pB.x - 0.82 * pB.y + w4));
float cellB = saturate(0.5 + 0.38 * sin(1.65 * pC.x + 1.32 * pC.y - w4) + 0.30 * sin(-2.15 * pA.x + 1.75 * pA.y + w5));
float lace = pow(smoothstep(0.42, 0.82, cellA * 0.56 + cellB * 0.44 + 0.14 * phase), 2.15);
float innerWash = (1.0 - smoothstep(0.0, 15.0, shoreDist)) * (0.24 + 0.76 * lace);
float splashZone = (1.0 - smoothstep(3.0, 24.0, shoreDist)) * pow(smoothstep(0.46, 0.82, lace + 0.18 * phase), 1.6);
float foam = saturate(max(innerWash * 0.88, splashZone * 0.72) * lerp(0.58, 1.0, fine));

// Rich deep coastal Mumbai Arabian Sea teal + seamless atmospheric horizon sky blend (ZERO hard grey line!)
float fresnel = 0.04 + 0.96 * pow(1.0 - saturate(dot(view, normal)), 4.2);
float3 deep = WaterBase * float3(0.32, 0.64, 0.78) * (0.88 + 0.12 * phase);
float3 reflectedSky = WaterBase * float3(1.06, 1.30, 1.48);
float3 offshoreColor = lerp(deep, reflectedSky, fresnel * 0.74);
float3 shallow = WaterBase * float3(0.48, 0.84, 0.80);
float3 sea = lerp(offshoreColor, shallow, shore * (0.56 - 0.22 * fresnel));
float horizonFade = smoothstep(220.0, 1550.0, UV.x);
// Control haze with available sky light independently of the water's pigment.
float3 horizonMist = lerp(float3(1.8, 2.3, 3.1) + Moonlight * float3(0.4, 0.55, 0.8),
    float3(1320.0, 2040.0, 3180.0) * DayHazeStrength, ReflectedDaylight * ReflectedDaylight);
sea = lerp(sea, horizonMist, horizonFade * 0.92);
float3 dayFoam = dot(WaterBase, float3(0.2126, 0.7152, 0.0722)) * float3(6.80, 7.20, 7.00);
float3 nightFoam = float3(2.7, 3.0, 3.3) + Moonlight * float3(3.0, 3.4, 4.0);
float3 litFoam = lerp(max(nightFoam - sea, 0.0), dayFoam, ReflectedDaylight);
return sea + (WaterGlint * sunGlint + MoonGlint * moonGlint) * lerp(0.45, 1.0, fresnel) * (1.0 - horizonFade * 0.85)
           + litFoam * foam;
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


def build_bandra_water_material(material):
    editor = unreal.MaterialEditingLibrary
    editor.delete_all_material_expressions(material)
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
        parameter("MoonDirection", (0.0, 0.0, 1.0), 660),
        parameter("MoonGlint", (0.0, 0.0, 0.0), 785),
        parameter("ReflectedDaylight", 1.0, 910),
        parameter("DayHazeStrength", 1.0, 1035),
        parameter("Moonlight", 0.0, 1160),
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


def install_bandra_water(actors, axes, metadata, asset_directory):
    coast = metadata.get("bandra_junction", {}).get("coast")
    if not coast:
        return
    shoreline = coast["shoreline_xz"]
    if len(shoreline) < 2:
        raise ValueError("Bandstand shoreline requires at least two mapped points.")
    environment = next(actor for actor in actors.get_all_level_actors()
                       if isinstance(actor, unreal.RanwarEnvironment))
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "BandraOpenWater", asset_directory, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create the Bandstand water material.")
    build_bandra_water_material(material)
    register_bandra_shoreline(environment, axes, coast)
    environment.set_editor_property("coast_material", material)


if __name__ == "__main__":
    material = unreal.load_asset("/Game/Ranwar/V1/BandraOpenWater")
    if not material:
        raise RuntimeError("Build the Ranwar map before refreshing its water material.")
    build_bandra_water_material(material)
    unreal.log("Saved the Bandstand open-water material.")
