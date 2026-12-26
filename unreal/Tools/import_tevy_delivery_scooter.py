"""Install the Tevy courier scooter profile and register a Hill Road pickup bay."""

import hashlib
import json
import math
from pathlib import Path

import unreal

from import_ranwar_vehicles import _import_visual_part, _verified_visual_glb


SOURCE = "assets/generated/tevy-delivery-scooter-v001"
DESTINATION = "/Game/Ranwar/Vehicles/TevyDeliveryScooter"
PARTS = ("Body", "Fork", "FrontWheel", "RearWheel")


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _atlas_slot(mesh):
    for index, slot in enumerate(mesh.get_editor_property("static_materials")):
        names = (str(slot.get_editor_property(property_name)).casefold()
                 for property_name in ("imported_material_slot_name", "material_slot_name"))
        if any(name.split("_", 1)[0] == "courierbodyatlas" for name in names):
            return index
    raise RuntimeError(f"Imported courier mesh {mesh.get_name()} is missing the shared body atlas.")


def install(root):
    source = root / SOURCE
    receipt = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    source_digest = _digest(source / "manifest.json")
    importer_digest = _digest(Path(__file__))
    if receipt.get("schema") != 1 or set(receipt["parts"]) != set(PARTS):
        raise ValueError("The prepared courier vehicle has an unrecognized native-part schema.")
    for part in PARTS:
        _verified_visual_glb(source, f"TevyCourier{part}", receipt["parts"][part], material_budget=12)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    profile_type = unreal.load_class(None, "/Script/MumbaiPilot.RanwarVehicleVisualProfile")
    package = f"{DESTINATION}/Profile"
    profile = assets.load_asset(package) if assets.does_asset_exist(package) else None
    if profile is not None:
        if (assets.get_metadata_tag(profile, "ExchangeSHA256") == source_digest
                and assets.get_metadata_tag(profile, "ImporterSHA256") == importer_digest
                and all(profile.get_editor_property(part) for part in PARTS)):
            return profile
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", profile_type)
        profile = asset_tools.create_asset("Profile", DESTINATION, profile_type, factory)
    if profile is None:
        raise RuntimeError("Could not create a native courier scooter profile.")
    atlas = None
    for part in PARTS:
        mesh = _import_visual_part(asset_tools, assets, source, f"TevyCourier{part}", receipt["parts"][part],
                                   destination=f"{DESTINATION}/{part}", material_budget=12)
        atlas_index = _atlas_slot(mesh)
        if atlas is None:
            atlas = mesh.get_material(atlas_index)
        else:
            mesh.set_material(atlas_index, atlas)
            if mesh.get_material(atlas_index) != atlas or not assets.save_loaded_asset(mesh):
                raise RuntimeError(f"Could not share the common courier atlas on {part}.")
        profile.set_editor_property(part, mesh)
    profile.set_editor_property("family", unreal.RanwarVehicleKind.SCOOTER)
    profile.set_editor_property("display_name", unreal.Text("Dabba Delivery Scooter"))
    axis = receipt["steering_axis"]
    axis_length = math.hypot(*axis)
    profile.set_editor_property("steering_axis", unreal.Vector(*(value / axis_length for value in axis)))
    for part in ("Fork", "FrontWheel", "RearWheel"):
        profile.set_editor_property(f"{part}Pivot", unreal.Vector(*receipt["pivots_cm"][part]))
    for prop, key in (("WheelbaseCm", "wheelbase_cm"), ("FrontWheelRadius", "front_radius_cm"),
                      ("RearWheelRadius", "rear_radius_cm")):
        profile.set_editor_property(prop, receipt[key])
    for prop, key in (("DriverHip", "rider_hip_cm"), ("DriverRightGrip", "rider_right_grip_cm"),
                      ("DriverRightGripInward", "rider_right_grip_inward"),
                      ("HeadlampForkOffset", "headlamp_fork_offset_cm")):
        profile.set_editor_property(prop, unreal.Vector(*receipt[key]))
    # Preserve a small clearance margin beyond the art rig's measured wheel sweep.
    profile.set_editor_property("max_steering_degrees", min(32.0, receipt["steering_review"]["mesh_sweep_deg"][-1]))
    assets.set_metadata_tag(profile, "SourceSHA256", receipt["source"]["source_sha256"])
    assets.set_metadata_tag(profile, "ExchangeSHA256", source_digest)
    assets.set_metadata_tag(profile, "ImporterSHA256", importer_digest)
    if not assets.save_loaded_asset(profile):
        raise RuntimeError("Could not save the native courier scooter profile.")
    unreal.log(f"Imported Tevy courier scooter profile {package} from {source_digest}.")
    return profile


def register(route, _axes, profile):
    from create_ranwar_v1_level import nearest_road_segment

    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    traffic = next(actor for actor in actors if isinstance(actor, unreal.RanwarTraffic))
    footway = traffic.get_editor_property("map_footway")
    if len(footway) < 2:
        raise RuntimeError("Ranwar needs a registered Nagrana footway for its dabba pickup bay.")
    west = traffic.get_editor_property("roads")[0]
    east = traffic.get_editor_property("hill_road_eastbound")
    lanes = [list(lane.get_editor_property("points")) for lane in (west, east)]
    pickup = route.get_editor_property("parcel_pickup")
    near_index = min(range(len(lanes)), key=lambda i: nearest_road_segment(pickup, lanes[i])[0])
    _, lane_edge, tx, ty = nearest_road_segment(footway[-1], lanes[near_index])
    _, opposite, _, _ = nearest_road_segment(lane_edge, lanes[1 - near_index])
    side = math.copysign(1.0, (lane_edge.x - opposite.x) * -ty + (lane_edge.y - opposite.y) * tx)
    outward = unreal.Vector(-ty * side, tx * side, 0)
    forward = unreal.Vector(tx, ty, 0)
    heading = unreal.Rotator(yaw=math.degrees(math.atan2(ty, tx)))
    half_lane = (west, east)[near_index].get_editor_property("width") / 2.0
    # The saved map supplies a curbside reference pose. The live level owns
    # support and clearance, under the same collision used by player vehicles.
    location = lane_edge + forward * 560.0 + outward * (half_lane + 78.0)
    location.z = 15.0
    route.set_editor_property("dabba_courier_bay", unreal.Transform(location=location, rotation=heading))
    route.set_editor_property("dabba_courier_visual", profile)
    unreal.log(f"Registered the Dabba Delivery Scooter's Hill Road reference bay at {location}.")
