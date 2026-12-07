"""Author the lightweight clear-sky fallback for the native Ranwar level."""

import unreal


def install_clear_sky(actors, asset_directory):
    environment = next(
        actor for actor in actors.get_all_level_actors()
        if isinstance(actor, unreal.RanwarEnvironment)
    )
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    editor = unreal.MaterialEditingLibrary
    material = tools.create_asset(
        "BandraClearSky", asset_directory, unreal.Material, unreal.MaterialFactoryNew(),
    )
    if not material:
        raise RuntimeError("Could not author the native Bandra sky.")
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

    def connect(source, output, target, port):
        if not editor.connect_material_expressions(source, output, target, port):
            raise RuntimeError(f"Could not connect a Bandra sky input to {port}.")

    camera = node(unreal.MaterialExpressionCameraVectorWS, -980, -120)
    sky_direction = node(unreal.MaterialExpressionMultiply, -770, -120)
    sky_direction.set_editor_property("const_b", -1.0)
    connect(camera, "", sky_direction, "A")

    height = node(unreal.MaterialExpressionComponentMask, -560, -140)
    for channel in "rgba":
        height.set_editor_property(channel, channel == "b")
    connect(sky_direction, "", height, "")
    incline = node(unreal.MaterialExpressionSaturate, -385, -140)
    connect(height, "", incline, "")
    gradient = node(unreal.MaterialExpressionPower, -165, -140)
    gradient.set_editor_property("const_exponent", 0.56)
    connect(incline, "", gradient, "Base")
    sky = node(unreal.MaterialExpressionLinearInterpolate, 0, -160)
    connect(vector("SkyHorizon", (2450.0, 4020.0, 6250.0, 1.0), -470), "RGB", sky, "A")
    connect(vector("SkyZenith", (480.0, 1570.0, 4880.0, 1.0), -310), "RGB", sky, "B")
    connect(gradient, "", sky, "Alpha")

    sun_angle = node(unreal.MaterialExpressionDotProduct, -480, 260)
    connect(sky_direction, "", sun_angle, "A")
    connect(vector("SunDirection", (0.0, 0.0, 1.0, 1.0), 360), "RGB", sun_angle, "B")
    positive = node(unreal.MaterialExpressionSaturate, -300, 260)
    connect(sun_angle, "", positive, "")
    apparent_disc = node(unreal.MaterialExpressionPower, -130, 260)
    apparent_disc.set_editor_property("const_exponent", 9400.0)
    connect(positive, "", apparent_disc, "Base")
    sunlight = node(unreal.MaterialExpressionMultiply, 50, 260)
    connect(apparent_disc, "", sunlight, "A")
    connect(vector("SunDisc", (34800.0, 27400.0, 20400.0, 1.0), 555), "RGB", sunlight, "B")
    emissive = node(unreal.MaterialExpressionAdd, 260, 0)
    connect(sky, "", emissive, "A")
    connect(sunlight, "", emissive, "B")
    editor.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(material)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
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
    unreal.log("Ranwar installed the clear-sky dome and time-dependent daylight palette.")
