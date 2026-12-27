"""Place the modeled movable vestibule leaves on their fitted hinges."""

import hashlib
import json
import math

import unreal


def install_vestibule_doors(actors, area_file, area_manifest):
    expected = area_manifest.get("vestibule_doors_sha256")
    if not expected:
        return 0
    raw = area_file.with_name("vestibule-doors.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Ranwar vestibule geometry does not match the area manifest.")
    doors = json.loads(raw)["doors"]
    ids = {door["id"] for door in doors}
    if len(ids) != len(doors) or not doors:
        raise ValueError("Ranwar vestibules require unique door identifiers.")
    door_type = getattr(unreal, "RanwarVestibuleDoor", None)
    if door_type is None:
        raise RuntimeError("Build MumbaiPilot with RanwarVestibuleDoor before importing the map.")

    existing = {actor.get_actor_label() for actor in actors.get_all_level_actors()}
    for data in doors:
        label = "RanwarVestibule_" + data["id"]
        if label in existing:
            raise ValueError(f"Duplicate authored vestibule actor {label}.")
        x, height, z = data["hinge"]
        tx, tz = data["along_xz"]
        yaw = math.degrees(math.atan2(tx, -tz))
        location = unreal.Vector(-z * 100.0, x * 100.0, height * 100.0)
        rotator = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
        actor = actors.spawn_actor_from_class(door_type, location, rotator)
        if actor is None:
            raise RuntimeError(f"Could not place {label}.")
        actor.set_actor_label(label)
        actor.set_editor_property("door_data_json", json.dumps(data, separators=(",", ":")))
        actor.rebuild_door()
    unreal.log(f"Ranwar vestibule doors placed: {len(doors)}")
    return len(doors)
