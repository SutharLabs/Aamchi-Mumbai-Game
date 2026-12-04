"""Author the shared dipped-beam projector for the playable and ambient fleet."""

import unreal


DIRECTORY = "/Game/ModelLibrary/RanwarNightLighting"
NAME = "M_RanwarDippedHeadlamp"

# Unreal's spot-light projector puts height on U and lateral throw on V.
# The mild left shoulder suits left-hand traffic. Values are an authored
# low-beam interpretation rather than measured data for a particular vehicle.
BEAM = """
float vertical = 2.0 * BeamUV.x - 1.0;
float lateral = 2.0 * BeamUV.y - 1.0;
float leftShoulder = 0.075 * smoothstep(0.04, 0.35, -lateral);
float cutoffHeight = 0.095 + leftShoulder;
float upperCutoff = 1.0 - smoothstep(cutoffHeight - 0.026, cutoffHeight + 0.026, vertical);
float lateralOffset = lateral / 0.56;
float verticalOffset = (vertical + 0.20) / 0.27;
float core = exp2(-lateralOffset * lateralOffset - verticalOffset * verticalOffset);
float sideFalloff = 1.0 - smoothstep(0.48, 0.88, abs(lateral));
float nearFalloff = 1.0 - smoothstep(0.52, 0.90, -vertical);
return saturate(upperCutoff * core * sideFalloff * nearFalloff);
"""


def install_ranwar_headlamp_optics():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    package_path = f"{DIRECTORY}/{NAME}"
    if assets.does_asset_exist(package_path):
        material = assets.load_asset(package_path)
        if not isinstance(material, unreal.Material):
            raise RuntimeError(f"Expected a light-function material at {package_path}.")
        return material

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    editor = unreal.MaterialEditingLibrary
    material = tools.create_asset(NAME, DIRECTORY, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create {package_path}.")
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    uv = editor.create_material_expression(material, unreal.MaterialExpressionTextureCoordinate, -465, 0)
    beam = editor.create_material_expression(material, unreal.MaterialExpressionCustom, -185, 0)
    beam.set_editor_property("description", "Left-hand traffic dipped beam")
    beam.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    beam.set_editor_property("code", BEAM)
    beam_uv = unreal.CustomInput()
    beam_uv.set_editor_property("input_name", "BeamUV")
    beam.set_editor_property("inputs", [beam_uv])
    if not editor.connect_material_expressions(uv, "", beam, "BeamUV"):
        raise RuntimeError("Could not wire the dipped-beam projection coordinates.")
    if not editor.connect_material_property(beam, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the dipped-beam light function.")
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save {package_path}.")
    unreal.log(f"Ranwar dipped headlamp light function saved at {material.get_path_name()}.")
    return material


if __name__ == "__main__":
    install_ranwar_headlamp_optics()
