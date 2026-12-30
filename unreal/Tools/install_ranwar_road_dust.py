"""Build the Ranwar airborne dust material and its registered road coverage."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import unreal


DIRECTORY = "/Game/Effects/RanwarRoadDust"
MATERIAL_NAME = "M_RanwarRoadDust"
MASK_NAME = "T_RanwarRoadDustCoverage"

SHAPE = """
float2 p = SpriteUV * 2.0 - 1.0;
float2 irregular = p + float2(sin(p.y * 5.4 + 0.7), sin(p.x * 6.9 - 1.3)) * 0.085;
float body = 1.0 - smoothstep(0.12, 0.95, length(irregular));
float curls = 0.74 + 0.16 * sin(p.x * 10.0 + p.y * 6.7) + 0.10 * cos(p.x * 5.1 - p.y * 14.2);
return Strength * body * curls * smoothstep(0.04, 0.87, Paving);
"""


def install_road_dust_material(image, basis):
    from create_ranwar_level import import_task, imported
    from install_ranwar_wet_surfaces import COVER_UV

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    edit = unreal.MaterialEditingLibrary
    task = import_task(image, DIRECTORY, MASK_NAME)
    asset_tools.import_asset_tasks([task])
    mask = imported(task, unreal.Texture2D)
    mask.set_editor_property("srgb", False)
    mask.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    mask.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    mask.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    mask.set_editor_property("never_stream", True)
    if not assets.save_loaded_asset(mask):
        raise RuntimeError("Could not save Ranwar road dust coverage.")

    path = f"{DIRECTORY}/{MATERIAL_NAME}"
    material = (assets.load_asset(path) if assets.does_asset_exist(path)
                else asset_tools.create_asset(MATERIAL_NAME, DIRECTORY, unreal.Material, unreal.MaterialFactoryNew()))
    if not material:
        raise RuntimeError("Could not create the Ranwar road dust material.")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    def save_material():
        edit.recompile_material(material)
        if not assets.save_loaded_asset(material):
            raise RuntimeError("Could not save the Ranwar road dust material.")
        unreal.log(f"Saved Ranwar road dust material and coverage in {DIRECTORY}.")

    expressions = edit.get_material_expressions(material)
    if expressions:
        # Update the graph in place. The native component can already hold a reference to it.
        basis_nodes = {
            tuple(edit.get_material_expression_node_position(expression)): expression
            for expression in expressions if isinstance(expression, unreal.MaterialExpressionConstant3Vector)
        }
        samples = [expression for expression in expressions
                   if isinstance(expression, unreal.MaterialExpressionTextureSample)]
        if len(samples) != 1 or len(basis_nodes) != 3:
            raise RuntimeError("The existing Ranwar dust material lacks its expected coverage nodes.")
        for index, point in enumerate(basis):
            basis_nodes[-900, 120 + index * 90].set_editor_property("constant", unreal.LinearColor(*point, 0.0, 1.0))
        samples[0].set_editor_property("texture", mask)
        save_material()
        return

    def node(kind, x, y, **properties):
        expression = edit.create_material_expression(material, kind, x, y)
        for key, value in properties.items():
            expression.set_editor_property(key, value)
        return expression

    def connect(source, output, target, port):
        if not edit.connect_material_expressions(source, output, target, port):
            raise RuntimeError(f"Could not connect Ranwar dust input {port}.")

    def custom(description, code, count, x, y, sources):
        expression = node(unreal.MaterialExpressionCustom, x, y, description=description, code=code,
                          output_type=getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{count}"))
        inputs = []
        for name, _, _ in sources:
            arg = unreal.CustomInput()
            arg.set_editor_property("input_name", name)
            inputs.append(arg)
        expression.set_editor_property("inputs", inputs)
        for name, source, output in sources:
            connect(source, output, expression, name)
        return expression

    position = node(unreal.MaterialExpressionWorldPosition, -900, 0)
    origin, u, v = (node(unreal.MaterialExpressionConstant3Vector, -900, 120 + i * 90,
                         constant=unreal.LinearColor(*point, 0.0, 1.0)) for i, point in enumerate(basis))
    road_uv = custom("Registered pavement XY", COVER_UV, 2, -660, 0,
                     (("SurfacePosition", position, ""), ("MaskOrigin", origin, ""),
                      ("MaskU", u, ""), ("MaskV", v, "")))
    paving = node(unreal.MaterialExpressionTextureSample, -430, 0, texture=mask,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    connect(road_uv, "", paving, "UVs")
    sprite_uv = node(unreal.MaterialExpressionTextureCoordinate, -440, 220)
    tint = node(unreal.MaterialExpressionVertexColor, -440, 410)
    shape = custom("Soft curls and road coverage", SHAPE, 1, -190, 120,
                    (("SpriteUV", sprite_uv, ""), ("Strength", tint, "A"), ("Paving", paving, "R")))
    depth = node(unreal.MaterialExpressionDepthFade, 30, 100, fade_distance_default=16.0)
    connect(shape, "", depth, "Opacity")
    radiance = node(unreal.MaterialExpressionScalarParameter, -420, 550,
                    parameter_name="DustRadiance", default_value=1500.0)
    emission = node(unreal.MaterialExpressionMultiply, 30, 360)
    connect(tint, "", emission, "A")
    connect(radiance, "", emission, "B")
    if not (edit.connect_material_property(depth, "", unreal.MaterialProperty.MP_OPACITY)
            and edit.connect_material_property(emission, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not set the Ranwar road dust material outputs.")
    save_material()


if __name__ == "__main__":
    tool_directory = Path(__file__).resolve().parent
    sys.path.insert(0, str(tool_directory))
    from install_ranwar_road_sediment import bake_sediment, sediment_basis

    root = tool_directory.parents[1]
    with TemporaryDirectory(prefix="ranwar-road-dust-") as work:
        mask_path = Path(work) / f"{MASK_NAME}.png"
        bounds, _ = bake_sediment(root / "prototype/world/areas/ranwar_v1/ranwar-v1.glb",
                                  root / "builds/local/unreal-ranwar-v1/ranwar-source.json", mask_path, airborne=True)
        pavement = unreal.load_asset("/Game/Ranwar/V1/WetSurfaces/M_RanwarRainPavementTextured")
        if not pavement:
            raise RuntimeError("Install the Ranwar wet pavement before generating road dust coverage.")
        install_road_dust_material(mask_path, sediment_basis(unreal, pavement, bounds))
