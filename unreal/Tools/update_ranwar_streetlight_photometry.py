"""Audit registered roadway lamps, or apply their profile to an existing RanwarV1 map."""

from pathlib import Path
import sys

import unreal

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_mumbai_streetlights import (ROADWAY_INNER_CONE, ROADWAY_OUTER_CONE, _read_source, _unreal_lenses,
                                      import_roadway_profile, roadway_radius)
from install_ranwar_street_furniture import configure_roadway_spot, rotated


LEVEL = "/Game/Ranwar/RanwarV1"
FIXTURE_TAG = "RanwarStreetFixture"


def retrofit_plan(root, actors):
    _, records = _read_source(root)
    emitters = {Path(record["file"]).stem: _unreal_lenses(record, len(record["emitters_gltf_m"]))
                for record in records.values()}
    scene = actors.get_all_level_actors()
    environments = [actor for actor in scene if isinstance(actor, unreal.RanwarEnvironment)]
    if len(environments) != 1:
        raise RuntimeError("The saved RanwarV1 map must have one environment clock.")
    lights = {light.get_actor_label(): light for light in environments[0].get_editor_property("streets") if light}
    fixtures = [actor for actor in scene if actor.actor_has_tag(FIXTURE_TAG)]
    if not fixtures:
        raise RuntimeError("No installed Ranwar street fixtures were found.")

    plan = []
    used_labels = set()
    for fixture in fixtures:
        name = fixture.get_actor_label()
        mesh = fixture.static_mesh_component.get_editor_property("static_mesh")
        if not mesh or mesh.get_name() not in emitters:
            raise RuntimeError(f"Unexpected street fixture mesh on {name}.")
        base = fixture.get_actor_location()
        yaw = fixture.get_actor_rotation().yaw
        for index, emitter in enumerate(emitters[mesh.get_name()], 1):
            label = f"{name} pool {index}"
            light = lights.get(label)
            if label in used_labels or not isinstance(light, unreal.SpotLight):
                raise RuntimeError(f"Expected one registered spotlight named {label}.")
            arm = rotated(unreal.Vector(*emitter), yaw)
            expected = base + arm - unreal.Vector(0.0, 0.0, 7.0)
            actual = light.get_actor_location()
            if max(abs(actual.x - expected.x), abs(actual.y - expected.y), abs(actual.z - expected.z)) > 1.0:
                raise RuntimeError(f"The existing spotlight {label} is no longer under its surveyed lens.")
            plan.append((light, arm))
            used_labels.add(label)
    return plan, len(fixtures)


def verify_beam(component, arm, profile, radius=None):
    rotation = component.get_world_rotation()
    forward = unreal.MathLibrary.get_forward_vector(rotation)
    up = unreal.MathLibrary.get_up_vector(rotation)
    roadward = (up.x * arm.x + up.y * arm.y) / (arm.x ** 2 + arm.y ** 2) ** 0.5
    assigned_profile = component.get_editor_property("ies_texture")
    use_ies_brightness = component.get_editor_property("use_ies_brightness")
    inner = component.get_editor_property("inner_cone_angle")
    outer = component.get_editor_property("outer_cone_angle")
    actual_radius = component.get_editor_property("attenuation_radius")
    expected_radius = roadway_radius(arm.z) if radius is None else radius
    checks = (
        forward.z < -0.9999,
        roadward > 0.9999,
        assigned_profile == profile,
        not use_ies_brightness,
        abs(inner - ROADWAY_INNER_CONE) < 0.01,
        abs(outer - ROADWAY_OUTER_CONE) < 0.01,
        abs(actual_radius - expected_radius) < 0.5,
    )
    if not all(checks):
        raise RuntimeError(
            f"Roadway profile verification failed on {component.get_path_name()} with forward Z {forward.z:.6f}, "
            f"roadward cosine {roadward:.6f}, profile {assigned_profile}, IES brightness {use_ies_brightness}, "
            f"cones {inner}/{outer} and radius {actual_radius} cm (expected {expected_radius} cm)."
        )
    return roadward


def update_ranwar_streetlight_photometry(apply=False):
    root = Path(__file__).resolve().parents[2]
    editor = unreal.EditorLoadingAndSavingUtils
    world = editor.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Could not load {LEVEL}.")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    plan, fixtures = retrofit_plan(root, actors)
    mode = "Applied" if apply else "Audited"
    if apply:
        profile = import_roadway_profile(root)
        alignment = []
        for light, arm in plan:
            component = light.light_component
            original_candela = component.get_editor_property("intensity")
            original_color = component.get_editor_property("light_color").to_tuple()
            configure_roadway_spot(light, profile, arm)
            alignment.append(verify_beam(component, arm, profile))
            if (component.get_editor_property("intensity") != original_candela
                    or component.get_editor_property("light_color").to_tuple() != original_color):
                raise RuntimeError(f"The calibrated intensity or colour changed on {light.get_actor_label()}.")
        if not editor.save_map(world, LEVEL):
            raise RuntimeError(f"Could not save the roadway profile settings in {LEVEL}.")
        unreal.log(f"Ranwar roadway beam alignment minimum cosine {min(alignment):.8f}.")
    unreal.log(f"{mode} {len(plan)} roadway beam poses on {fixtures} installed RanwarV1 fixtures.")
    return plan


if __name__ == "__main__":
    update_ranwar_streetlight_photometry(apply="--apply" in sys.argv[1:])
