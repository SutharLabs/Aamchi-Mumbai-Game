"""Author placeable Model Library Blueprints for the Mumbai street furniture."""

from pathlib import Path
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_mumbai_streetlights import LIBRARY as STREETLIGHT_LIBRARY
from import_mumbai_streetlights import import_mumbai_streetlights, import_roadway_profile, roadway_radius
from import_mumbai_traffic_signals import DESTINATION as SIGNAL_LIBRARY, import_mumbai_traffic_signals
from install_ranwar_street_furniture import signal_finish


LAMP_NAMES = {
    "curb_single": "BP_MumbaiStreetlightCurbSingle",
    "median_twin": "BP_MumbaiStreetlightMedianTwin",
    "bandra_fork": "BP_MumbaiStreetlightBandraFork",
}
SIGNAL_MODELS = (
    ("roadside", "green", "BP_MumbaiTrafficSignalRoadside"),
    ("cantilever", "green", "BP_MumbaiTrafficSignalCantilever"),
    ("roadside", "green_left", "BP_MumbaiTrafficSignalLeftArrow"),
)


def blueprint_defaults(assets, asset_tools, destination, name, parent):
    package = f"{destination}/{name}"
    created = not assets.does_asset_exist(package)
    if created:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", parent.static_class())
        blueprint = asset_tools.create_asset(name, destination, unreal.Blueprint, factory)
    else:
        blueprint = assets.load_asset(package)
    if not isinstance(blueprint, unreal.Blueprint) or blueprint.generated_class() is None:
        raise RuntimeError(f"Expected the placeable Blueprint at {package}.")
    defaults = unreal.get_default_object(blueprint.generated_class())
    if not isinstance(defaults, parent):
        raise RuntimeError(f"The Model Library Blueprint at {package} has the wrong native parent.")
    return blueprint, defaults, created


def lamp_finish(assets, tools):
    name = "MumbaiStreetlightDimmableLens"
    destination = f"{STREETLIGHT_LIBRARY}/Materials"
    package = f"{destination}/{name}"
    if assets.does_asset_exist(package):
        finish = assets.load_asset(package)
        if not isinstance(finish, unreal.Material):
            raise RuntimeError(f"Expected an Unreal material at {package}.")
        return finish
    finish = tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(finish, unreal.Material):
        raise RuntimeError(f"Could not create the dimmable streetlight material at {package}.")
    editor = unreal.MaterialEditingLibrary
    ivory = editor.create_material_expression(finish, unreal.MaterialExpressionConstant3Vector, -395, 0)
    ivory.set_editor_property("constant", unreal.LinearColor(0.48, 0.437, 0.35, 1.0))
    editor.connect_material_property(ivory, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = editor.create_material_expression(finish, unreal.MaterialExpressionConstant, -395, 150)
    rough.set_editor_property("r", 0.37)
    editor.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    glow = editor.create_material_expression(finish, unreal.MaterialExpressionVectorParameter, -395, 290)
    glow.set_editor_property("parameter_name", "LensGlow")
    glow.set_editor_property("default_value", unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    editor.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    editor.recompile_material(finish)
    if not assets.save_loaded_asset(finish):
        raise RuntimeError(f"Could not save the dimmable streetlight material at {package}.")
    return finish


def _save_blueprint(assets, blueprint, defaults, properties):
    for name, value in properties.items():
        defaults.set_editor_property(name, value)
    if not assets.save_loaded_asset(blueprint, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save the placeable fixture {blueprint.get_path_name()}.")


def import_streetlight_blueprints(root=None, *, lamps=None):
    """Update the three placeable streetlights without editing other fixtures."""
    root = (Path(root) if root is not None else Path(__file__).resolve().parents[2]).resolve(strict=True)
    lamps = import_mumbai_streetlights(root) if lamps is None else lamps
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    optics = lamp_finish(assets, tools)
    roadway_profile = import_roadway_profile(root)
    blueprints = {}
    for key, name in LAMP_NAMES.items():
        bundle = lamps[key]
        blueprint, defaults, created = blueprint_defaults(
            assets, tools, STREETLIGHT_LIBRARY, name, unreal.RanwarStreetLight
        )
        radius = defaults.get_editor_property("attenuation_radius_cm")
        inherited_radius = 1790.0 if key == "bandra_fork" else 1500.0
        if created or radius == inherited_radius:
            defaults.set_editor_property("attenuation_radius_cm", roadway_radius(bundle.emitters_cm[0][2]))
        _save_blueprint(assets, blueprint, defaults, {
            "housing_model": bundle.mesh,
            "optics_model": bundle.lens,
            "optics_material": optics,
            "emitters_cm": [unreal.Vector(*point) for point in bundle.emitters_cm],
            "roadway_profile": roadway_profile,
        })
        blueprints[name] = blueprint
    return blueprints


def import_mumbai_street_furniture_blueprints(root=None, *, lamps=None, signals=None):
    """Return the library Blueprints without spawning instances in the current level."""
    root = (Path(root) if root is not None else Path(__file__).resolve().parents[2]).resolve(strict=True)
    blueprints = import_streetlight_blueprints(root, lamps=lamps)
    signals = import_mumbai_traffic_signals(root) if signals is None else signals
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()

    finishes = {color: signal_finish(color, texture) for color, texture in signals["optic_textures"].items()}
    for mast, green, name in SIGNAL_MODELS:
        colors = ("red", "amber", green)
        blueprint, defaults, _ = blueprint_defaults(assets, tools, SIGNAL_LIBRARY, name, unreal.RanwarTrafficSignal)
        _save_blueprint(assets, blueprint, defaults, {
            "library_pole": signals[f"pole_{mast}"],
            "library_head": signals["head"],
            "library_head_mount": signals["head_mounts_cm"][mast],
            "library_lenses": [signals[f"lens_{color}"] for color in colors],
            "library_optic_finishes": [finishes[color] for color in colors],
            "library_lens_mounts": [signals["lens_mounts_cm"][color] for color in colors],
        })
        blueprints[name] = blueprint
    unreal.log(f"Mumbai Model Library saved {len(blueprints)} placeable streetlight and traffic signal Blueprints.")
    return blueprints


if __name__ == "__main__":
    import_mumbai_street_furniture_blueprints()
