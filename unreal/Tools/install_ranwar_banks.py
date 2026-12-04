"""Place selected bank lobbies and the reusable ATM fixtures in Ranwar v1."""

import json
from math import atan2, degrees, hypot

import unreal

from create_ranwar_environment import practical_light
from create_ranwar_level import safe_source, spawn
from import_ranwar_bank_fixtures import import_ranwar_bank_fixtures


BANK_LAYOUT = "prototype/world/areas/ranwar_v1/bank-frontages.json"
BANK_ACTOR_TAGS = {"RanwarBankEntrance", "RanwarATM", "RanwarBankPractical", "RanwarBankPlaque"}
# Mounting offsets in metres measured from the doorway to the existing fascia.
PLAQUE_PROJECTIONS = {"bob-milagres": 0.172, "sbi-meena": 0.150, "axis-met": 0.644}


def _point_and_heading(axes, site, lateral=0.0, depth=0.0):
    nx, nz = site["normal"]
    length = hypot(nx, nz)
    nx, nz = nx / length, nz / length
    x, z = site["xz"]
    position = axes.position((-z + depth * nz - lateral * nx, -x + depth * nx + lateral * nz, site["floor"]))
    nearby = axes.position((-z + (depth - 1.0) * nz - lateral * nx,
                            -x + (depth - 1.0) * nx + lateral * nz, site["floor"]))
    direction = position[0] - nearby[0], position[1] - nearby[1]
    # Depth increases into the building. The equipment faces out.
    heading = (degrees(atan2(direction[1], direction[0])) + 180.0) % 360.0
    return tuple(position), unreal.Rotator(pitch=0.0, yaw=heading, roll=0.0)


def header_finish(site, assets, asset_tools):
    name = "ATM_" + site["id"].replace("-", "_")
    destination = "/Game/Ranwar/V1/BankFinishes"
    package = f"{destination}/{name}"
    if assets.does_asset_exist(package):
        return assets.load_asset(package)
    material = asset_tools.create_asset(name, destination, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(material, unreal.Material):
        raise RuntimeError(f"Could not create the branch colour for {site['name']}.")
    editor = unreal.MaterialEditingLibrary
    color = editor.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -260, 0)
    color.set_editor_property("constant", unreal.LinearColor(*site["accent"], 1.0))
    editor.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    editor.recompile_material(material)
    if not assets.save_loaded_asset(material):
        raise RuntimeError(f"Could not save {package}.")
    return material


def _entrance_light(actors, axes, site, label, lateral, depth, intensity):
    point, _ = _point_and_heading(axes, site, lateral=lateral, depth=depth)
    elevation = min(site["height"] - 0.17, 2.18)
    raised = (point[0], point[1], point[2] + 100.0 * elevation)
    light = practical_light(actors, spawn, unreal.PointLight, label, "RanwarBankPractical",
                            raised, intensity, 320.0, (255, 240, 220), cast_shadows=True)
    component = light.light_component
    component.set_editor_property("max_draw_distance", 1900.0)
    component.set_editor_property("max_distance_fade_range", 350.0)


def _entrance_plaque(actors, axes, site, label, finish, lateral=0.0):
    projection = PLAQUE_PROJECTIONS[site["id"]]
    point, heading = _point_and_heading(axes, site, lateral=lateral, depth=-projection)
    elevation = (site["height"] + 0.20) * 100.0
    raised = (point[0], point[1], point[2] + elevation)
    slab = spawn(actors, unreal.StaticMeshActor, f"{label} fascia panel", raised, heading)
    slab.set_editor_property("tags", ["RanwarBankPlaque"])
    plate = slab.static_mesh_component
    plate.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube.Cube"))
    plate.set_material(0, finish)
    plate.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    slab.set_actor_scale3d(unreal.Vector(0.048, 1.60 if lateral else site["width"] + 0.14, 0.27))
    point, _ = _point_and_heading(axes, site, lateral=lateral, depth=-projection - 0.026)
    text_actor = spawn(actors, unreal.TextRenderActor, f"{label} fascia letters",
                       (point[0], point[1], point[2] + elevation), heading)
    text_actor.set_editor_property("tags", ["RanwarBankPlaque"])
    text = text_actor.get_component_by_class(unreal.TextRenderComponent)
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    text.set_world_size(19.0)
    text.set_text(label)


def install_ranwar_banks(actors, axes, root):
    source = safe_source(root, BANK_LAYOUT)
    payload = json.loads(source.read_text(encoding="utf-8"))
    if payload.get("schema") != 1 or not payload.get("branches"):
        raise ValueError("Missing Ranwar bank entry layout.")
    atm_blueprint, shutter = import_ranwar_bank_fixtures(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    defaults = unreal.get_default_object(atm_blueprint.generated_class())
    cabinet = defaults.get_editor_property("cabinet_model")
    # A refresh can also run against an existing v1 map.
    for actor in actors.get_all_level_actors():
        if BANK_ACTOR_TAGS.intersection(str(tag) for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError(f"Could not replace {actor.get_actor_label()}.")
    for site in payload["branches"]:
        position, heading = _point_and_heading(axes, site)
        bank = spawn(actors, unreal.RanwarBankEntrance, f"{site['name']} counter", position, heading)
        bank.set_editor_property("branch_name", site["name"])
        bank.set_editor_property("open_minute", site["weekday"][0])
        bank.set_editor_property("close_minute", site["weekday"][1])
        bank.set_editor_property("opening_width", site["width"] * 100.0)
        bank.set_editor_property("opening_height", site["height"] * 100.0)
        bank.set_editor_property("public_lobby_depth", site["depth"] * 100.0)
        bank.set_editor_property("shutter_model", shutter)
        bank.set_editor_property("tags", ["RanwarBankEntrance", site["id"]])
        _entrance_light(actors, axes, site, f"{site['name']} lobby ceiling light", 0.0, 0.88, 92.0)
        if site["id"] in PLAQUE_PROJECTIONS:
            finish = header_finish(site, assets, asset_tools)
            label = "SBI" if site["id"] == "sbi-meena" else site["name"].upper()
            _entrance_plaque(actors, axes, site, label, finish)
            if site.get("atm") == "separate":
                _entrance_plaque(actors, axes, site, "AXIS BANK ATM", finish, lateral=2.45)
        if site.get("atm"):
            lobby = site["atm"] == "lobby"
            position, heading = _point_and_heading(axes, site, lateral=0.62 if lobby else 2.45,
                                                   depth=1.39 if lobby else 1.04)
            atm = spawn(actors, atm_blueprint.generated_class(), f"{site['name']} ATM", position, heading)
            atm.set_editor_property("cabinet_model", cabinet)
            atm.set_editor_property("bank_label", site["name"])
            atm.set_editor_property("header_finish", header_finish(site, assets, asset_tools))
            atm.set_editor_property("tags", ["RanwarATM", "BankLobby" if lobby else "SeparateATMEntrance", site["id"]])
            atm.refresh_appearance()
            if atm.get_editor_property("cabinet").get_editor_property("static_mesh") != cabinet:
                raise RuntimeError(f"Could not bind the ATM cabinet for {site['name']}.")
            if not lobby:
                _entrance_light(actors, axes, site, f"{site['name']} ATM ceiling light", 2.45, 0.32, 125.0)
    unreal.log(f"Installed {len(payload['branches'])} scheduled bank counters and branded ATM placements.")
