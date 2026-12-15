"""Author the cooked emissive material for the Ranwar Sea Link night lighting."""

import unreal


MATERIAL_DIR = "/Game/ModelLibrary/RanwarNightLighting"
MATERIAL_NAME = "M_RanwarSeaLinkNight"


def install():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    editor = unreal.MaterialEditingLibrary
    path = f"{MATERIAL_DIR}/{MATERIAL_NAME}"
    material = (assets.load_asset(path) if assets.does_asset_exist(path)
                else tools.create_asset(MATERIAL_NAME, MATERIAL_DIR, unreal.Material,
                                        unreal.MaterialFactoryNew()))
    if not material:
        raise RuntimeError("Could not create the Sea Link emissive material.")

    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    # The native fixture can load this graph at editor startup. Update its nodes in place.
    expressions = editor.get_material_expressions(material)

    def get_expression(kind, x, y):
        existing = next((node for node in expressions if isinstance(node, kind)), None)
        return existing or editor.create_material_expression(material, kind, x, y)

    tint = get_expression(unreal.MaterialExpressionVertexColor, -420, 0)
    weight = get_expression(unreal.MaterialExpressionScalarParameter, -420, 180)
    weight.set_editor_property("parameter_name", "NightWeight")
    weight.set_editor_property("default_value", 0.0)
    emission = get_expression(unreal.MaterialExpressionMultiply, -200, 0)
    # Vertex Color's primary RGB output is unnamed in the material editor API.
    if not (editor.connect_material_expressions(tint, "", emission, "A")
            and editor.connect_material_expressions(weight, "", emission, "B")
            and editor.connect_material_property(emission, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not connect the Sea Link emissive material expressions.")
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError("Could not save the Sea Link emissive material.")
    unreal.log(f"Saved Sea Link night lighting material {path}.")


if __name__ == "__main__":
    install()
