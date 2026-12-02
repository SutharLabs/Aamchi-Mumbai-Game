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
    "lemon": 0.43,
    "ochre": 0.45,
    "pale_yellow": 0.48,
    "sky_blue": 0.49,
    "turquoise": 0.44,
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
    for expression, prop in (
        (tint, unreal.MaterialProperty.MP_BASE_COLOR),
        (shade_floor, unreal.MaterialProperty.MP_EMISSIVE_COLOR),
        (roughness, unreal.MaterialProperty.MP_ROUGHNESS),
        (specular, unreal.MaterialProperty.MP_SPECULAR),
    ):
        if not editor.connect_material_property(expression, "", prop):
            raise RuntimeError(f"Could not set Ranwar glazing property {prop}.")

    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save the Ranwar facade glazing at {path}.")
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
    walls = [(instance(f"mat_L2_wall_{color}"), strength) for color, strength in WALL_NORMAL_STRENGTHS.items()]

    # Earlier Vaidya exports used the shared residential glass for Marian Terrace.
    required_vaidya = VAIDYA_GLAZING.keys() - {"mat_L2_vaidya_context_Marian_Deep_Glass"}
    variants = [(instance(name), finish) for name, finish in VAIDYA_GLAZING.items()
                if (require_vaidya and name in required_vaidya)
                or assets.does_asset_exist(f"{IMPORTED}/{name}")]
    anzar_name, anzar_finish = ANZAR_GLAZING
    if assets.does_asset_exist(f"{IMPORTED}/{anzar_name}"):
        variants.append((instance(anzar_name), anzar_finish))
    glazing = glazing_material(assets, asset_tools, editor)
    for material in (glass, *(material for material, _ in variants)):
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

    for wall, normal_strength in walls:
        editor.set_material_instance_scalar_parameter_value(wall, "NormalScale", normal_strength)
        applied_strength = editor.get_material_instance_scalar_parameter_value(wall, "NormalScale")
        if not math.isclose(applied_strength, normal_strength, abs_tol=1e-5):
            raise RuntimeError(f"Could not soften paint texture relief on {wall.get_name()}.")

    for material in (glass, cards, *(wall for wall, _ in walls), *(material for material, _ in variants)):
        if not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save Ranwar facade material {material.get_name()}.")
    unreal.log(f"Applied Ranwar v1 glazing ({len(variants)} frontage variants), the facade LOD tint "
               f"and {len(walls)} painted wall adjustments.")


if __name__ == "__main__":
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    if project.name != "unreal" or not (project / "AamchiMumbaiUnreal.uproject").is_file():
        raise RuntimeError("Run the Ranwar facade pass from the game Unreal project.")
    apply_facade_materials(unreal.get_editor_subsystem(unreal.EditorAssetSubsystem),
                           unreal.AssetToolsHelpers.get_asset_tools())
