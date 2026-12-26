"""Refresh the saved Ranwar v1 curbside vehicles from the shared parking layout."""

import itertools
import json
import math
from pathlib import Path
import sys

import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
sys.path.insert(0, str(project / "Tools"))
from create_ranwar_level import Axes, REGISTRATION_TOLERANCE_CM, determine_axes, safe_source
from create_ranwar_v1_level import LEVEL, register_bandra_curbside_fleet, register_intake_placement, register_v1_parking

root = project.parent
layout_source = safe_source(root, "prototype/world/areas/ranwar_v1/parking.json")
layout = json.loads(layout_source.read_text(encoding="utf-8"))

editor = unreal.EditorLoadingAndSavingUtils
world = editor.load_map(LEVEL)
if world is None:
    raise RuntimeError(f"Could not load {LEVEL} to update curbside vehicles.")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
route = next(actor for actor in actors if isinstance(actor, unreal.RanwarRoute))
foundation_source = root / "builds/local/unreal-ranwar-v1/ranwar-level.json"
if foundation_source.is_file():
    foundation = json.loads(foundation_source.read_text(encoding="utf-8"))
    ground_info = next((part for part in foundation["parts"] if part["asset"] == "Ground"), foundation["collision"])
    ground = next(actor for actor in actors if actor.get_actor_label() == ground_info["asset"])
    axes = determine_axes(ground, ground_info["bounds_m"])
else:
    # An incremental placement update can run with just the finished map and
    # pinned route source. Validate its full saved westbound centreline.
    road_source = safe_source(root, "prototype/world/areas/ranwar_v1/hill-road.json")
    layout_points = json.loads(road_source.read_text(encoding="utf-8"))["westbound_loop"]
    exchange_points = [(-z, -x, 0.0) for x, z in layout_points]
    traffic = next(actor for actor in actors if isinstance(actor, unreal.RanwarTraffic))
    westbound = traffic.get_editor_property("roads")[0].get_editor_property("points")
    saved_points = [(point.x, point.y, point.z) for point in westbound]
    if len(saved_points) != len(exchange_points) or len(exchange_points) < 3:
        raise RuntimeError("The saved Ranwar westbound route differs from its pinned point count.")
    candidates = [Axes(order, (sx, sy, 1))
                  for order in ((0, 1, 2), (1, 0, 2))
                  for sx, sy in itertools.product((-1, 1), repeat=2)]
    verified = [axis for axis in candidates if all(
        math.dist(axis.position(pinned), saved) <= REGISTRATION_TOLERANCE_CM
        for pinned, saved in zip(exchange_points, saved_points, strict=True)
    )]
    if len(verified) != 1:
        raise RuntimeError("Could not verify a unique Ranwar axis mapping from the saved westbound route.")
    axes = verified[0]
    unreal.log(f"Recovered the saved Ranwar axes from {len(saved_points)} westbound route points.")
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
register_v1_parking(route, axes, layout)
count = register_bandra_curbside_fleet(route, axes, assets, layout)
register_intake_placement(route, axes, assets)
if count == 0 or not editor.save_map(world, LEVEL):
    raise RuntimeError(f"Could not save the curbside fleet on {LEVEL}.")
unreal.log(f"Saved the Ranwar v1 curbside fleet with {count} placements.")
