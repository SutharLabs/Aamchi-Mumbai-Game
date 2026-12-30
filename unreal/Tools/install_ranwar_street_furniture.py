"""Place reusable Bandra street furniture on the generated Ranwar v1 map."""
import math
import re

import unreal

from create_ranwar_environment import STREET_TAG, practical_light
from create_ranwar_level import spawn
from import_mumbai_streetlights import (ROADWAY_INNER_CONE, ROADWAY_OUTER_CONE, import_mumbai_streetlights,
                                      import_roadway_profile, roadway_radius)
from import_mumbai_traffic_signals import import_mumbai_traffic_signals


FURNITURE_MATERIALS = "/Game/ModelLibrary/MumbaiTrafficSignal/LiveMaterials"
LEGACY_LAMP = re.compile(r"Bandra lamp \d+(?: (?:pole|head|lens))?$")
MOTA_CURB_SOURCE = (5.43, -475.96)
MOTA_CURB_REFERENCE = (5.52, -470.0)
COURT_CURB_PROCEDURAL = (29.76, -494.07)
# Game-frame position under the baked head in hill_waroda_plaza_reference.py.
CELL_CITY_LIGHT_FOOT = (4.40, -511.15, .15)
CELL_CITY_LIGHT_ORIGIN = (3.166, -511.158, 6.277)
MANUEL_GONSALVES_SIGNAL_SITES = (
    ("Hill Road Manuel Gonsalves approach signal", (10.7, -423.0), (-1.0, 0.0), (0.0, 1.0),
     False, 33.0, "roadside", (7.4, -426.2)),
    ("Manuel Gonsalves Road side approach signal", (-7.7, -412.8), (1.0, 0.0), (1.0, 0.0),
     True, 33.0, "roadside", None),
)

# Full footing clearance measured in the exported road surface, in game metres.
GROUND_REFINEMENTS = {
    MOTA_CURB_SOURCE: MOTA_CURB_REFERENCE,
    (-11.65, -188.96): (-11.5214, -188.8068),  # Somnath Lane
    (295.42, -500.14): (295.62, -500.14),     # Vaidya Marg
    (80.85, -126.51): (73.15, -124.91),       # Phillips Cottage footway, opposite Waroda curb
}

# Aim across Waroda Road from the supported curb on its other side.
CURB_AIM_REFINEMENTS = {
    (80.85, -126.51): (0.99459, 0.10384),
}


# Projected onto the checked B.J. Road and promenade plans. The architect's
# reference establishes lit paths; individual pole positions are game estimates.
BANDSTAND_LIGHTS = (
    ("B.J. Road", (21.73, 192.89), (25.62, 191.93), 1350.0),
    ("B.J. Road", (18.16, 216.51), (20.16, 216.95), 1350.0),
    ("B.J. Road", (14.92, 241.12), (16.88, 241.71), 1350.0),
    ("B.J. Road", (13.08, 268.37), (9.94, 267.77), 1350.0),
    ("Bandstand Promenade", (8.58, 290.79), (6.01, 290.43), 1000.0),
    ("Bandstand Promenade", (5.47, 312.58), (2.90, 312.21), 1000.0),
    ("Bandstand Promenade", (8.50, 340.65), (6.07, 341.59), 1000.0),
)


def world_vector(axes, x, z, height=0.0):
    return unreal.Vector(*axes.position((-z, -x, height)))


def rotated(vector, yaw):
    angle = math.radians(yaw)
    c, s = math.cos(angle), math.sin(angle)
    return unreal.Vector(c * vector.x - s * vector.y, s * vector.x + c * vector.y, vector.z)


def heading(vector):
    return math.degrees(math.atan2(vector.y, vector.x))


def contact(context, point):
    hit = unreal.SystemLibrary.line_trace_single_for_objects(
        context, point + unreal.Vector(0, 0, 62), point - unreal.Vector(0, 0, 105),
        [unreal.ObjectTypeQuery.ECC_WORLD_STATIC], True, [], unreal.DrawDebugTrace.NONE,
    )
    if hit is None:
        return None
    blocking, overlap, _, _, _, impact, _, normal, *_ = hit.to_tuple()
    if blocking and not overlap and normal.z >= 0.62:
        return unreal.Vector(point.x, point.y, impact.z)
    return None


def configure_roadway_spot(light, profile, arm):
    rotation = unreal.Rotator(pitch=-90.0, yaw=heading(arm))
    if not light.set_actor_rotation(rotation, False):
        raise RuntimeError(f"Could not orient the roadway profile for {light.get_actor_label()}.")
    component = light.light_component
    component.set_editor_property("ies_texture", profile)
    component.set_editor_property("use_ies_brightness", False)
    component.set_editor_property("inner_cone_angle", ROADWAY_INNER_CONE)
    component.set_editor_property("outer_cone_angle", ROADWAY_OUTER_CONE)
    component.set_editor_property("attenuation_radius", roadway_radius(arm.z))
    component.set_editor_property("max_draw_distance", 5800.0)


def place_light(actors, fixture, lens_finish, profile, label, base, direction, lights, lenses, candela):
    angle = heading(direction)
    rotation = unreal.Rotator(yaw=angle)
    house = spawn(actors, unreal.StaticMeshActor, label, (base.x, base.y, base.z), rotation)
    house.set_editor_property("tags", ["RanwarStreetFixture"])
    housing = house.static_mesh_component
    housing.set_static_mesh(fixture.mesh)
    housing.set_collision_profile_name("BlockAll")
    glass = spawn(actors, unreal.StaticMeshActor, f"{label} optics", (base.x, base.y, base.z), rotation)
    glass.set_editor_property("tags", ["RanwarStreetFixtureLens"])
    optic = glass.static_mesh_component
    optic.set_static_mesh(fixture.lens)
    optic.set_material(0, lens_finish)
    optic.set_collision_profile_name("NoCollision")
    optic.set_cast_shadow(False)
    lenses.append(glass)
    for index, emitter in enumerate(fixture.emitters_cm, 1):
        arm = rotated(unreal.Vector(*emitter), angle)
        origin = base + arm - unreal.Vector(0, 0, 7)
        light = practical_light(actors, spawn, unreal.SpotLight, f"{label} pool {index}", STREET_TAG,
                                (origin.x, origin.y, origin.z), candela, roadway_radius(arm.z), (255, 231, 194))
        configure_roadway_spot(light, profile, arm)
        lights.append(light)


def install_lights(actors, axes, root, manifest, metadata, environment):
    fixtures = import_mumbai_streetlights(root)
    profile = import_roadway_profile(root)
    finish = unreal.load_asset("/Game/Ranwar/Environment/StreetLampLens")
    if not finish:
        raise RuntimeError("The playable Ranwar environment must provide the dimmable streetlight optic.")
    obsolete = [actor for actor in actors.get_all_level_actors() if LEGACY_LAMP.fullmatch(actor.get_actor_label())]
    lights = [actor for actor in environment.get_editor_property("streets") if actor not in obsolete]
    lenses = [actor for actor in environment.get_editor_property("lamp_lenses") if actor not in obsolete]
    if obsolete and not actors.destroy_actors(obsolete):
        raise RuntimeError("Could not replace the inherited primitive streetlights.")
    paired = manifest["hill_median_luminaires"]
    if not paired or len(paired) % 2:
        raise ValueError("The Hill Road median requires two surveyed fixtures per pole.")
    placed_curbs = 0
    for site in metadata["roadside_lights"]:
        source_point = tuple(site["xz"])
        if source_point == COURT_CURB_PROCEDURAL:
            continue
        x, z = GROUND_REFINEMENTS.get(source_point, source_point)
        aim_x, aim_z = CURB_AIM_REFINEMENTS.get(source_point, site["arm_dir"])
        ground = contact(environment, world_vector(axes, x, z))
        if ground is None:
            continue
        placed_curbs += 1
        place_light(actors, fixtures["curb_single"], finish, profile, f"{site['street']} curb luminaire {placed_curbs}",
                    ground, world_vector(axes, aim_x, aim_z), lights, lenses, 2200.0)
    if placed_curbs < 20:
        raise RuntimeError(f"Only {placed_curbs} road lights had a grounded sidewalk placement.")
    for index, (left, right) in enumerate(zip(paired[::2], paired[1::2], strict=True), 1):
        heads = [unreal.Vector(*axes.position(anchor)) for anchor in (left, right)]
        center = (heads[0] + heads[1]) * 0.5
        ground = contact(environment, unreal.Vector(center.x, center.y, 20.0))
        if ground is None:
            raise RuntimeError(f"No median footing below Hill Road luminaire {index}.")
        place_light(actors, fixtures["median_twin"], finish, profile, f"Hill Road twin median luminaire {index}",
                    ground, heads[0] - heads[1], lights, lenses, 2400.0)
    island = contact(environment, world_vector(axes, 36.45, 175.0, 0.18))
    if island is None:
        raise RuntimeError("The I Love Bandra mast requires its grounded island.")
    place_light(actors, fixtures["bandra_fork"], finish, profile, "I Love Bandra fork luminaire", island,
                world_vector(axes, 0.93, 0.36), lights, lenses, 1700.0)
    placed_coast = 0
    if metadata.get("bandra_junction", {}).get("extension"):
        for street, (x, z), (target_x, target_z), candela in BANDSTAND_LIGHTS:
            base = contact(environment, world_vector(axes, x, z))
            if base is None:
                raise RuntimeError(f"No supported footing for the {street} light at {(x, z)}.")
            placed_coast += 1
            place_light(actors, fixtures["curb_single"], finish, profile,
                        f"{street} coast luminaire {placed_coast}", base,
                        world_vector(axes, target_x - x, target_z - z), lights, lenses, candela)
    environment.set_editor_property("streets", lights)
    environment.set_editor_property("lamp_lenses", lenses)
    unreal.log(f"Ranwar lights installed: {placed_curbs} curb, {len(paired) // 2} median, "
               f"one fork and {placed_coast} coastal single-head fixtures.")
    return fixtures


def update_hill_waroda_corner_lights(actors, axes, environment):
    """Apply the local curb fixture revision to an installed Ranwar level."""
    fixtures = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag("RanwarStreetFixture")]
    all_actors = actors.get_all_level_actors()

    def housing(xz):
        point = world_vector(axes, *xz)
        for actor in fixtures:
            delta = actor.get_actor_location() - point
            if math.hypot(delta.x, delta.y) < 65:
                return actor
        return None

    def assembly(actor):
        label = actor.get_actor_label()
        return [part for part in all_actors if part == actor or part.get_actor_label() == f"{label} optics"
                or part.get_actor_label().startswith(f"{label} pool ")]

    mota = housing(MOTA_CURB_SOURCE)
    if mota:
        ground = contact(environment, world_vector(axes, *MOTA_CURB_REFERENCE))
        if ground is None:
            raise RuntimeError("The Mota’s curb luminaire has no supported reference footing.")
        delta = ground - mota.get_actor_location()
        for part in assembly(mota):
            if not part.set_actor_location(part.get_actor_location() + delta, False, True):
                raise RuntimeError(f"Could not move {part.get_actor_label()} to the reference footing.")
        unreal.log(f"HILL_WARODA_LAMP_MOVED {MOTA_CURB_SOURCE} -> {MOTA_CURB_REFERENCE}")
    elif housing(MOTA_CURB_REFERENCE) is None:
        raise RuntimeError("Could not find the installed Hill Road curb luminaire to refit.")

    court = housing(COURT_CURB_PROCEDURAL)
    if court:
        obsolete = assembly(court)
        for field in ("streets", "lamp_lenses"):
            environment.set_editor_property(field, [part for part in environment.get_editor_property(field)
                                                     if part not in obsolete])
        if not actors.destroy_actors(obsolete):
            raise RuntimeError("Could not remove the procedural lamp assembly outside the sports court.")
        unreal.log(f"HILL_WARODA_LAMP_REMOVED {COURT_CURB_PROCEDURAL}")


def ensure_cell_city_streetlight(actors, axes, root, environment):
    """Register the light pool of the fitted Cell City streetlight mesh."""
    label = "Cell City Hill Road streetlight pool"
    origin = world_vector(axes, *CELL_CITY_LIGHT_ORIGIN)
    arm = origin - world_vector(axes, *CELL_CITY_LIGHT_FOOT)
    profile = import_roadway_profile(root)
    existing = [actor for actor in actors.get_all_level_actors() if actor.get_actor_label() == label]
    if len(existing) > 1:
        raise RuntimeError("Duplicate Cell City streetlight pool.")
    if existing:
        light = existing[0]
        if not light.set_actor_location(origin, False, True):
            raise RuntimeError("Could not place the Cell City streetlight pool under its optical head.")
    else:
        light = practical_light(actors, spawn, unreal.SpotLight, label, STREET_TAG,
                                (origin.x, origin.y, origin.z), 1700.0, roadway_radius(arm.z), (255, 231, 194))
    configure_roadway_spot(light, profile, arm)
    registered = list(environment.get_editor_property("streets"))
    if light not in registered:
        environment.set_editor_property("streets", [*registered, light])
    unreal.log("HILL_WARODA_CELL_CITY_STREETLIGHT_READY")


def signal_finish(color, texture):
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    editor = unreal.MaterialEditingLibrary
    name = f"RanwarLiveOptic_{color}"
    path = f"{FURNITURE_MATERIALS}/{name}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    finish = tools.create_asset(name, FURNITURE_MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    sample = editor.create_material_expression(finish, unreal.MaterialExpressionTextureSample, -560, 0)
    sample.set_editor_property("texture", texture)
    dark = editor.create_material_expression(finish, unreal.MaterialExpressionMultiply, -245, 0)
    dark.set_editor_property("const_b", 0.14)
    editor.connect_material_expressions(sample, "RGB", dark, "A")
    editor.connect_material_property(dark, "", unreal.MaterialProperty.MP_BASE_COLOR)
    intensity = editor.create_material_expression(finish, unreal.MaterialExpressionScalarParameter, -560, 240)
    intensity.set_editor_property("parameter_name", "SignalIntensity")
    intensity.set_editor_property("default_value", 0.0)
    emission = editor.create_material_expression(finish, unreal.MaterialExpressionMultiply, -245, 200)
    editor.connect_material_expressions(sample, "RGB", emission, "A")
    editor.connect_material_expressions(intensity, "", emission, "B")
    editor.connect_material_property(emission, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    roughness = editor.create_material_expression(finish, unreal.MaterialExpressionConstant, -245, 360)
    roughness.set_editor_property("r", 0.38)
    editor.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editor.recompile_material(finish)
    if not assets.save_loaded_asset(finish):
        raise RuntimeError(f"Could not save live traffic optic {name}.")
    return finish


def place_signal(actors, axes, env, bundle, finishes, site, unit=None):
    label, xz, arm, travel, cross, offset, mast_style, stop = site
    base = contact(env, world_vector(axes, *xz))
    if base is None:
        raise RuntimeError(f"No ground at the surveyed {label} signal.")
    mast_yaw = heading(world_vector(axes, *arm))
    travel_vector = world_vector(axes, *travel) / (100.0 * math.hypot(*travel))
    lens_yaw = heading(travel_vector * -1.0) + 90.0 - mast_yaw
    mast_rotation = unreal.Rotator(yaw=mast_yaw)
    if unit is None:
        unit = spawn(actors, unreal.RanwarTrafficSignal, label, (base.x, base.y, base.z), mast_rotation)
    elif (not unit.set_actor_location(base, False, True) or not unit.set_actor_rotation(mast_rotation, True)):
        raise RuntimeError(f"Could not move the existing {label} to its curb footing.")
    unit.set_editor_property("cross_street", cross)
    unit.set_editor_property("phase_offset_seconds", offset)
    if stop is not None:
        unit.set_editor_property("stop_point", world_vector(axes, *stop))
        unit.set_editor_property("travel_direction", travel_vector)
    unit.set_editor_property("tags", ["RanwarControlledTrafficSignal"])
    unit.get_editor_property("pole_mesh").set_static_mesh(bundle[f"pole_{mast_style}"])
    # Keep the rear clamp seated on the arm while the optics turn toward the approach.
    rear_clamp = unreal.Vector(0.0, 22.7, 0.0)
    head_pivot = bundle["head_mounts_cm"][mast_style] + rear_clamp - rotated(rear_clamp, lens_yaw)
    head = unit.get_editor_property("head_mesh")
    head.set_static_mesh(bundle["head"])
    head.set_relative_location(head_pivot, False, True)
    rotation = unreal.Rotator(yaw=lens_yaw)
    head.set_relative_rotation(rotation, False, True)
    for color in ("red", "amber", "green"):
        lens = unit.get_editor_property(f"{color}_lens")
        lens.set_static_mesh(bundle[f"lens_{color}"])
        lens.set_material(0, finishes[color])
        lens.set_relative_location(head_pivot + rotated(bundle["lens_mounts_cm"][color], lens_yaw), False, True)
        lens.set_relative_rotation(rotation, False, True)


def install_signals(actors, axes, root, environment):
    bundle = import_mumbai_traffic_signals(root)
    finishes = {color: signal_finish(color, bundle["optic_textures"][color]) for color in ("red", "amber", "green")}
    # Heads on the two Hill Road approaches share a phase. The crossing street
    # has a separate phase and both movements see red during each clearance.
    sites = (
        ("I Love Bandra B.J. Road signal", (25.3, 164.7), (1.0, 0.0), (0.0, -1.0), True, 0.0, "roadside", (32.75, 173.2)),
        ("I Love Bandra Hill Road west signal", (39.1, 152.8), (0.37, 0.93), (0.88, 0.48), False, 0.0, "cantilever", (31.9, 155.56)),
        ("I Love Bandra Hill Road east signal", (48.85, 176.2), (-0.63, -0.77), (-0.88, -0.48), False, 0.0, "roadside", (52.0, 173.0)),
        ("Hill Road St Andrew approach signal", (12.6, -81.4), (-1.0, 0.0), (0.0, 1.0), False, 9.0, "roadside", (8.6, -83.0)),
        ("St Andrews Road side approach signal", (-7.3, -82.1), (0.0, 1.0), (1.0, 0.08), True, 9.0, "roadside", None),
        ("Hill Road St Paul approach signal", (-14.8, 67.0), (0.91, 0.40), (0.0, -1.0), False, 20.0, "roadside", (-11.65, 72.0)),
        ("St Paul Road side approach signal", (-15.05, 73.75), (0.25, -0.96), (0.99, -0.12), True, 20.0, "roadside", None),
        *MANUEL_GONSALVES_SIGNAL_SITES,
    )
    for site in sites:
        place_signal(actors, axes, environment, bundle, finishes, site)
    unreal.log(f"Ranwar installed {len(sites)} timed traffic signal heads.")
    return bundle


def install_street_furniture(actors, axes, root, manifest, metadata):
    environments = [actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.RanwarEnvironment)]
    if len(environments) != 1:
        raise RuntimeError("Ranwar street fixtures require the level environment clock.")
    from import_mumbai_street_furniture_blueprints import import_mumbai_street_furniture_blueprints

    lamps = install_lights(actors, axes, root, manifest, metadata, environments[0])
    ensure_cell_city_streetlight(actors, axes, root, environments[0])
    signals = install_signals(actors, axes, root, environments[0])
    import_mumbai_street_furniture_blueprints(root, lamps=lamps, signals=signals)
