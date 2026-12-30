"""Build the playable Ranwar v1 sibling from the authored base and shared tiles."""

import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import struct
import sys

import unreal


LEGACY = "/Game/Ranwar/RanwarStreet"
LEVEL = "/Game/Ranwar/RanwarV1"
CONTENT = "/Game/Ranwar/V1"
TILE = re.compile(r"V1_Tile_(-?\d+)_(-?\d+)_(architecture|ground|props|vegetation|near|far|collision)")
SHOP_IDS = {360291657: "ledger_pickup", 357472313: "ledger_handoff"}
TOLERANCE_CM = 5.0


def read_tile_centres(path):
    """Read only the bounded GLB JSON chunk and verify metre-scale tile origins."""
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError(f"Incomplete Ranwar v1 GLB: {path}")
        magic, version, total, length, chunk_type = struct.unpack("<4sIII4s", header)
        if (magic != b"glTF" or version != 2 or total != path.stat().st_size
                or chunk_type != b"JSON" or not 0 < length <= min(total - 20, 8 * 1024 * 1024)):
            raise ValueError(f"Invalid Ranwar v1 GLB header: {path}")
        nodes = json.loads(stream.read(length))["nodes"]

    result = {}
    for node in nodes:
        if "mesh" not in node:
            continue
        name = node.get("name", "")
        tile = TILE.fullmatch(name)
        if tile is None or name in result:
            raise ValueError(f"Unexpected or duplicate mesh node in Ranwar v1 GLB: {name}")
        x, z = (int(value) * 100.0 + 50.0 for value in tile.group(1, 2))
        centre = node.get("translation", ())
        if len(centre) != 3 or not all(math.isfinite(value) for value in centre) or math.dist(centre, (x, 0.0, z)) > 0.001:
            raise ValueError(f"Tile origin differs from the Ranwar v1 grid: {name}")
        result[name] = (x, z, tile.group(3))
    if not {"ground", "collision"}.issubset({section for _, _, section in result.values()}):
        raise ValueError("Ranwar v1 requires both ground and shell/wall collision tiles.")
    return result


def verify_gameplay_anchors(actors, axes, manifest):
    existing = actors.get_all_level_actors()
    starts = [actor for actor in existing if isinstance(actor, unreal.PlayerStart)]
    routes = [actor for actor in existing if isinstance(actor, unreal.RanwarRoute)]
    traffic = [actor for actor in existing if isinstance(actor, unreal.RanwarTraffic)]
    if len(starts) != 1 or len(routes) != 1 or len(traffic) != 1:
        raise RuntimeError("The copied Ranwar level must contain one start, parcel route and traffic network.")
    start = unreal.Vector(*axes.position(manifest["player_start"]["feet"])) + unreal.Vector(0, 0, 92)
    if distance(starts[0].get_actor_location(), start) > TOLERANCE_CM:
        raise RuntimeError("The v1 foundation has moved the existing BEST arrival start.")
    for door in manifest["doors"]:
        anchor = routes[0].get_editor_property(SHOP_IDS[door["osm_way"]])
        expected = unreal.Vector(*axes.position(door["inside"]))
        if distance(anchor, expected) > TOLERANCE_CM:
            raise RuntimeError(f"The v1 foundation has moved the existing {door['name']} mission anchor.")
    return routes[0], traffic[0]


def move_v1_arrival_bay(route, axes, manifest):
    placement = manifest["player_start"]
    feet = unreal.Vector(*axes.position(placement["feet"]))
    forward_x, forward_y, _ = placement["forward"]
    along = unreal.Vector(*axes.position((forward_x, forward_y, 0.0))) * 0.01
    across = unreal.Vector(*axes.position((-forward_y, forward_x, 0.0))) * 0.01
    bays = list(route.get_editor_property("loan_bays"))
    if len(bays) != 3 or distance(bays[2], feet + along * 2700.0 + across * 285.0) > TOLERANCE_CM:
        raise RuntimeError("The legacy BEST parking layout changed. Recheck v1's third-bay clearance.")
    # The reviewed v1 wall overlaps the old outer bay. Apply the same roadward offset as Godot.
    bays[2] = bays[2] - across * 65.0
    route.set_editor_property("loan_bays", bays)
    unreal.log("Ranwar v1 moved the third BEST loan bay 65 cm roadward for the compound wall.")


def register_v1_stop_bus(route, axes, root, safe_source):
    coach = route.get_editor_property("stop_bus")
    if not isinstance(coach, unreal.RanwarBus):
        raise RuntimeError("The copied arrival route needs its existing Bandra BEST coach.")

    source = safe_source(root, "prototype/world/areas/ranwar_v1/hill-road.json")
    layby = json.loads(source.read_text(encoding="utf-8"))["stop_layby"]
    forward, start = layby["points"]
    dx, dz = forward[0] - start[0], forward[1] - start[1]
    length = math.hypot(dx, dz)
    berth_inset = 8.0
    if not math.isfinite(length) or length < berth_inset + 4.55 or layby["width_m"] < 2.94:
        raise ValueError("The authored BEST lay-by cannot hold the coach at the street berth.")

    x, z = start[0] + berth_inset * dx / length, start[1] + berth_inset * dz / length
    ux, uy, _ = axes.position((-dz / length, -dx / length, 0.0))
    position = unreal.Vector(*axes.position((-z, -x, 0.015)))
    heading = unreal.Rotator(yaw=math.degrees(math.atan2(uy, ux)))
    coach.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    coach.static_mesh_component.set_collision_profile_name("NoCollision", False)
    coach.set_actor_location_and_rotation(position, heading, False, True)
    yaw_error = (coach.get_actor_rotation().yaw - heading.yaw + 180.0) % 360.0 - 180.0
    if distance(coach.get_actor_location(), position) > 1.0 or abs(yaw_error) > 0.1:
        raise RuntimeError("Could not register the Bandra BEST coach to its Hill Road lay-by.")
    unreal.log(f"Ranwar v1 placed the BEST coach at the lay-by center (game x={x:.3f}, z={z:.3f}).")


def nearest_road_segment(point, centerline):
    samples = []
    for start, end in zip(centerline, centerline[1:]):
        dx, dy = end.x - start.x, end.y - start.y
        length = math.hypot(dx, dy)
        if length > 0.0:
            tx, ty = dx / length, dy / length
            along = min(length, max(0.0, (point.x - start.x) * tx + (point.y - start.y) * ty))
            nearest = unreal.Vector(start.x + along * tx, start.y + along * ty, point.z)
            samples.append((math.hypot(point.x - nearest.x, point.y - nearest.y), nearest, tx, ty))
    return min(samples, key=lambda sample: sample[0])


def register_v1_parking(route, axes, layout):
    def position(x, z, height):
        return unreal.Vector(*axes.position((-z, -x, height)))

    def validate(values, count):
        return (isinstance(values, list) and len(values) == count
                and all(isinstance(value, (int, float)) and math.isfinite(value) for value in values)
                and -205.87 <= values[0] <= 382.48 and -681.16 <= values[1] <= 180.42)

    slots = layout["roadside"]
    board = layout["job_board"]
    if not 4 <= len(slots) <= 12 or not all(validate(slot, 3) for slot in slots) or not validate(board, 3):
        raise ValueError("Ranwar v1 requires valid roadside vehicle placements and a job-board anchor.")
    parked = []
    for x, z, godot_yaw in slots:
        angle = math.radians(godot_yaw)
        dx, dy, _ = axes.position((math.cos(angle), math.sin(angle), 0.0))
        rotation = unreal.Rotator(yaw=math.degrees(math.atan2(dy, dx)))
        parked.append(unreal.Transform(location=position(x, z, 0.55), rotation=rotation))
    route.set_editor_property("roadside_parking", parked)
    route.set_editor_property("yard_bays", [])
    route.set_editor_property("job_board", position(*board))
    unreal.log(f"Ranwar v1 registered {len(parked)} roadside vehicle positions and moved the Hill Road job board.")


def register_wanton_cargo_rickshaw(route, axes, root):
    from import_ranwar_vehicles import import_cargo_rickshaw

    visual = import_cargo_rickshaw(root)
    if visual is None:
        return
    # Surveyed Hill Road curbside bay at the Wanton House frontage. Game
    # X/Z metres and the eastbound tangent preserve the main lane and gate.
    x, z = -11.10, 21.70
    heading_x, heading_y, _ = axes.position((1.0, -0.028, 0.0))
    heading = unreal.Rotator(yaw=math.degrees(math.atan2(heading_y, heading_x)))
    location = unreal.Vector(*axes.position((-z, -x, 0.10)))
    route.set_editor_property("cargo_rickshaw_bay", unreal.Transform(location=location, rotation=heading))
    route.set_editor_property("cargo_rickshaw_visual", visual)
    unreal.log(f"Ranwar v1 registered the Wanton House cargo rickshaw bay at {location}.")


def register_bandra_curbside_fleet(route, axes, assets, layout):
    """Register the reviewed vehicles at the shared map's curbside positions."""
    base = "/Game/Ranwar/Vehicles"
    entries = []
    for bay in layout["curbside"]:
        if not isinstance(bay, list) or len(bay) != 4:
            raise ValueError(f"Invalid curbside parking entry: {bay}")
        model, gx, gz, godot_yaw = bay
        if (not isinstance(model, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", model)
                or not all(type(value) in (int, float) and math.isfinite(value) for value in bay[1:])):
            raise ValueError(f"Invalid model or pose for curbside parking: {bay}")
        is_activa = model == "activa-6g"
        package = (f"{base}/Activa6GProfile" if is_activa
                   else f"{base}/Licensed/{model.replace('-', '_')}/Profile")
        profile = assets.load_asset(package) if assets.does_asset_exist(package) else None
        if profile is None:
            unreal.log_warning(f"Curbside vehicle profile missing (skipping): {package}")
            continue
        angle = math.radians(godot_yaw)
        dx, dy, _ = axes.position((math.cos(angle), math.sin(angle), 0.0))
        rotation = unreal.Rotator(yaw=math.degrees(math.atan2(dy, dx)))
        location = unreal.Vector(*axes.position((-gz, -gx, 0.55)))
        spec = unreal.RanwarCurbsideVehicleSpec()
        kind = unreal.RanwarVehicleKind.SCOOTER if is_activa else profile.get_editor_property("family")
        spec.set_editor_property("kind", kind)
        spec.set_editor_property("bay", unreal.Transform(location=location, rotation=rotation))
        spec.set_editor_property("profile", profile)
        entries.append(spec)

    # The historic scooter has a dedicated Bandstand kerb bay. Keep the
    # existing parked fleet locations intact and use normal launch clearance.
    chetak_package = "/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile"
    if assets.does_asset_exist(chetak_package):
        chetak = unreal.RanwarCurbsideVehicleSpec()
        x, z, yaw_deg = 28.6, 293.0, 178.0
        angle = math.radians(yaw_deg)
        dx, dy, _ = axes.position((math.cos(angle), math.sin(angle), 0.0))
        heading = unreal.Rotator(yaw=math.degrees(math.atan2(dy, dx)))
        location = unreal.Vector(*axes.position((-z, -x, 0.55)))
        chetak.set_editor_property("kind", unreal.RanwarVehicleKind.SCOOTER)
        chetak.set_editor_property("bay", unreal.Transform(location=location, rotation=heading))
        chetak.set_editor_property("profile", assets.load_asset(chetak_package))
        entries.append(chetak)

    route.set_editor_property("curbside_vehicles", entries)
    unreal.log(f"Ranwar v1 registered {len(entries)} solid drivable Bandra curbside fleet vehicles.")
    return len(entries)


def register_intake_placement(route, axes, assets):
    delivery_package = "/Game/Ranwar/Vehicles/TevyDeliveryScooter/Profile"
    if assets.does_asset_exist(delivery_package):
        from import_tevy_delivery_scooter import register
        register(route, axes, assets.load_asset(delivery_package))

def place_eastbound_pedestrians(actors, eastbound, westbound, half_width):
    """Move the inherited north-side cast and patrols onto the restored road's outer pavement."""
    by_label = {actor.get_actor_label(): actor for actor in actors.get_all_level_actors()}
    stationary = [by_label.get("Vikram") or by_label.get("Sameer"), by_label.get("Nitin"), by_label.get("Leena")]
    if any(actor is None for actor in stationary):
        raise RuntimeError("Ranwar v1 is missing the inherited north-side BEST stop cast.")
    walkers = [by_label[name] for name in ("Ambient walker / Hill Road tower approach",
                                         "Ambient walker / Opposite the BEST stop") if name in by_label]

    def pavement_point(point):
        _, nearest, tx, ty = nearest_road_segment(point, eastbound)
        _, opposite, _, _ = nearest_road_segment(nearest, westbound)
        side = 1.0 if (nearest.x - opposite.x) * -ty + (nearest.y - opposite.y) * tx > 0.0 else -1.0
        outward = unreal.Vector(-ty * side, tx * side, 0.0)
        # L1_ground.py models this pavement at 15 cm. The GLB clearance audit
        # verified the raised surface and a clear capsule at this 80 cm setback.
        projected = nearest + outward * (half_width + 80.0)
        if nearest_road_segment(projected, eastbound)[0] < half_width + 40.0:
            raise RuntimeError(f"North pavement placement re-enters Hill Road near {point}.")
        return unreal.Vector(projected.x, projected.y, 15.0)

    for actor in stationary + walkers:
        pedestrian = isinstance(actor, unreal.RanwarAmbientPedestrian)
        path = list(actor.get_editor_property("path_points")) if pedestrian else []
        points = [pavement_point(point) for point in (path or [actor.get_actor_location()])]
        if path:
            actor.set_editor_property("path_points", points)
        actor.set_actor_location(points[0], False, True)
        if distance(actor.get_actor_location(), points[0]) > 0.5:
            raise RuntimeError(f"Could not move {actor.get_actor_label()} to the eastbound pavement.")
        unreal.log(f"Ranwar v1 north pavement: {actor.get_actor_label()}, {len(points)} point(s), "
                   f"from {points[0]} to {points[-1]}.")


def remove_eastbound_legacy_lamps(actors, eastbound, half_width):
    assemblies = {}
    environment = None
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.RanwarEnvironment):
            environment = actor
        match = re.fullmatch(r"Bandra lamp (\d+)(?: (pole|head|lens))?", actor.get_actor_label())
        if match:
            assemblies.setdefault(match[1], {})[match[2] or "light"] = actor

    conflicting = [number for number, pieces in assemblies.items()
                   if "pole" in pieces and nearest_road_segment(pieces["pole"].get_actor_location(), eastbound)[0]
                   < half_width + 30.0]
    if not conflicting:
        return
    if environment is None or any(set(assemblies[number]) != {"pole", "head", "lens", "light"}
                                  for number in conflicting):
        raise RuntimeError("The inherited eastbound lamp assemblies are incomplete.")
    obsolete = [piece for number in conflicting for piece in assemblies[number].values()]
    for name in ("streets", "lamp_lenses"):
        environment.set_editor_property(name, [actor for actor in environment.get_editor_property(name)
                                               if actor not in obsolete])
    if not actors.destroy_actors(obsolete):
        raise RuntimeError("Could not remove inherited lamps from the eastbound carriageway.")
    unreal.log(f"Ranwar v1 removed eastbound lamp assemblies {', '.join(sorted(conflicting))}.")


def register_wanton_lights(actors, axes, root):
    from create_ranwar_environment import practical_light
    from create_ranwar_level import spawn

    environment = next(actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.RanwarEnvironment))
    tag = "RanwarWantonPractical"

    def add_fixture(lights, kind, label, point, intensity, radius, color, shadow=False):
        x, height, z = point
        light = practical_light(actors, spawn, kind, label, tag, axes.position((-z, -x, height)),
                                intensity, radius, color, cast_shadows=shadow)
        light.light_component.set_editor_property("max_draw_distance", 2400.0)
        light.light_component.set_editor_property("max_distance_fade_range", 500.0)
        lights.append(light)

    interior = list(environment.get_editor_property("interiors"))
    for index, point in enumerate(((-19.331, 2.52, 15.474), (-22.051, 2.52, 14.924), (-24.661, 2.52, 14.404)), 1):
        add_fixture(interior, unreal.SpotLight, f"Wanton ceiling light {index}", point,
                    470.0, 345.0, (255, 232, 209), shadow=True)
    sconces = ((-18.184, 1.942, 13.728), (-18.940, 1.942, 17.514),
               (-20.420, 1.942, 13.282), (-21.175, 1.942, 17.067),
               (-22.861, 1.942, 12.794), (-23.617, 1.942, 16.579),
               (-24.705, 1.942, 12.426), (-25.461, 1.942, 16.211))
    for index, point in enumerate(sconces, 1):
        add_fixture(interior, unreal.PointLight, f"Wanton wall sconce {index}", point,
                    100.0, 160.0, (255, 195, 109))
    for label, point, color in (
        ("Veronica's counter", (72.60, 2.56, -69.90), (255, 238, 208)),
        ("Veronica's rear aisle", (76.51, 2.56, -70.93), (255, 239, 207)),
        ("Nostalgia sales counter", (-25.20, 2.58, 54.15), (255, 232, 206)),
        ("Nostalgia entrance", (-23.81, 2.58, 52.42), (255, 241, 218)),
        ("Jimme’s front dining room", (127.49, 2.43, -470.83), (255, 237, 209)),
        ("Mr MISU front display", (115.38, 2.26, -286.79), (255, 237, 210)),
        ("Hearsch pastry counter", (-41.65, 2.45, -104.55), (255, 234, 204)),
        ("Yacht front dining room", (-25.60, 2.47, 60.00), (255, 224, 190)),
    ):
        add_fixture(interior, unreal.SpotLight, label, point, 440.0, 310.0, color)
    environment.set_editor_property("interiors", interior)
    # Dedicated always-on warm 3600K daytime shopfront interior lights for M04 Bandra shops (6800 lm, never dimmed by clock!)
    for label, pt in (
        ("Bandstand Jewellers warm display M04", (150.2, 2.15, -120.0)),
        ("Bandra Crown Bakery warm display M04", (153.8, 2.15, -120.0)),
        ("Elco Pani Puri warm display M04",      (157.4, 2.15, -120.0)),
    ):
        x_s, h_s, z_s = pt
        shop_l = practical_light(actors, spawn, unreal.PointLight, label, tag, axes.position((-z_s, -x_s, h_s)),
                                 6800.0, 480.0, (255, 214, 152), cast_shadows=False)
        shop_l.light_component.set_editor_property("max_draw_distance", 4500.0)
        shop_l.light_component.set_editor_property("max_distance_fade_range", 800.0)

    # FIX #9 & #10: Remove legacy floating St. Peter's shelter light housing/lens/spot inherited from RanwarStreet
    # (the duplicate legacy StPetersStop shelter is omitted from v1-foundation; our single authentic 3D BEST shelter
    # at (16.4, -352.0) has its own tucked interior tube light!) AND NEVER spawn duplicate primitive BasicShape
    # Hill Road lamp poles/arms/globes (which floated poleless next to real grounded MumbaiStreetlight poles!).
    legacy_shelter_labels = {"BEST shelter light housing", "BEST shelter light lens", "BEST shelter light"}
    obsolete_shelter_lights = [a for a in actors.get_all_level_actors() if a.get_actor_label() in legacy_shelter_labels]
    if obsolete_shelter_lights:
        for prop_n in ("streets", "lamp_lenses"):
            cur_list = list(environment.get_editor_property(prop_n) or [])
            environment.set_editor_property(prop_n, [a for a in cur_list if a not in obsolete_shelter_lights])
        actors.destroy_actors(obsolete_shelter_lights)
        unreal.log(f"Ranwar v1 removed {len(obsolete_shelter_lights)} legacy floating BEST shelter light actor(s).")

    night = list(environment.get_editor_property("streets"))
    # Broad cool coastal bounce across the Bandstand road below the promenade.
    coast_fill = practical_light(actors, spawn, unreal.PointLight, "Bandstand coastal sky fill",
                                 "RanwarCoastalSkyFill", axes.position((-283.0, 5.0, 31.0)),
                                 640000.0, 9000.0, (140, 181, 241))
    coast_fill.light_component.set_editor_property("source_radius", 1800.0)
    coast_fill.light_component.set_editor_property("specular_scale", 0.0)
    coast_fill.light_component.set_editor_property("max_draw_distance", 11500.0)
    coast_fill.light_component.set_editor_property("volumetric_scattering_intensity", 0.0)
    environment.set_editor_property("coastal_night_fill", coast_fill)
    terrace = ((-15.175, 2.58, 13.778), (-15.326, 2.58, 16.267), (-15.596, 2.58, 17.620))
    for index, point in enumerate(terrace, 1):
        add_fixture(night, unreal.SpotLight, f"Wanton terrace light {index}", point,
                    195.0, 420.0, (255, 218, 171))

    # Authentic 2026 Bandra mixed warm-white LED (3200K) + warm sodium (2400K) pools aligned strictly to
    # REAL grounded promenade lamps (built into V1_BandraShorelineKit) & REAL 3D BEST shelter roof canopies!
    promenade_and_shelter_lamps = (
        (-18.5, 4.90, 265.0, 5200.0, 1450.0, (255, 206, 134)),
        (-19.0, 4.90, 283.0, 5200.0, 1450.0, (255, 206, 134)),
        (-18.4, 4.90, 303.0, 5200.0, 1450.0, (255, 206, 134)),
        (-16.8, 4.90, 325.0, 5200.0, 1450.0, (255, 206, 134)),
        (-14.2, 4.90, 347.0, 5200.0, 1450.0, (255, 206, 134)),
        (-10.4, 4.90, 368.0, 5200.0, 1450.0, (255, 206, 134)),
        # B.J. Road east-side warm LED streetlamp pools gently washing Bandstand apartment bases & roadway
        ( 22.5, 6.20, 294.0, 5800.0, 2200.0, (255, 214, 152)),
        ( 23.0, 6.20, 326.0, 5800.0, 2200.0, (255, 214, 152)),
        ( 23.5, 6.20, 356.0, 5800.0, 2200.0, (255, 214, 152)),
        # Tucked interior warm tube lights strictly inside each of our 4 real 3D BEST Bus Shelter canopies!
        ( 15.8, 2.55, -352.0, 1100.0, 620.0, (255, 228, 186)),  # St. Peter's Church shelter
        (-13.4, 2.55,   28.8, 1100.0, 620.0, (255, 228, 186)),  # Wanton House / Holy Family Hospital shelter
        (29.516, 2.55, 294.842, 1100.0, 620.0, (255, 228, 186)),  # Bandstand SmartDigital shelter
        ( 14.4, 2.55,  -42.0, 1050.0, 600.0, (255, 224, 178)),  # Mehboob Heritage Red shelter
    )
    for idx_p, (x_p, h_p, z_p, lm_p, rad_p, col_p) in enumerate(promenade_and_shelter_lamps, 1):
        pos_p = axes.position((-z_p, -x_p, h_p))
        pl = practical_light(actors, spawn, unreal.PointLight, f"Bandstand promenade lamp {idx_p}",
                             "RanwarBandstandLamp", pos_p,
                             lm_p, rad_p, col_p, cast_shadows=False)
        pl.light_component.set_editor_property("max_draw_distance", 9500.0)
        pl.light_component.set_editor_property("max_distance_fade_range", 1200.0)
        night.append(pl)

    # FIX #6 (Physically Modeled 3D Compound Lights): Load exact 1:1 physical globe/lantern coordinates
    # exported by `bandra_compound_lights_kit.py` (`compound_light_anchors.json`) so EVERY compound
    # PointLight emits directly from its real 3D gate-pillar globe, cast-iron garden lamp post, or lobby sconce!
    compound_anchor_file = root / "docs/workflows/evidence/hill-road/greybox-map/layers/out/compound_light_anchors.json"
    compound_count = 0
    if compound_anchor_file.is_file():
        cdata = json.loads(compound_anchor_file.read_text(encoding="utf-8"))
        for cf in cdata.get("fixtures", ()):
            cx, cz = cf["xz"]
            ch = float(cf["z"])
            clm = float(cf.get("candela", 6800.0))
            crad = float(cf.get("radius_cm", 2100.0))
            ccol = tuple(int(v) for v in cf.get("rgb", (255, 214, 154)))
            cpos = axes.position((-cz, -cx, ch))
            cl = practical_light(actors, spawn, unreal.PointLight, cf["label"], "RanwarCompoundLamp",
                                 cpos, clm, crad, ccol, cast_shadows=False)
            cl.light_component.set_editor_property("max_draw_distance", 8000.0)
            cl.light_component.set_editor_property("max_distance_fade_range", 1200.0)
            night.append(cl)
            compound_count += 1
    else:
        unreal.log_warning("compound_light_anchors.json missing — no 3D compound light anchors loaded.")

    # FIX #7 (Physically Paired 3D Shopboard Floodlight Down-Wash Pools):
    # Read real exported 3D signboard floodlight anchors (`shopfront_3d_anchors.json`) and place
    # clustered downward-aimed warm SpotLights directly below the 3D gooseneck LED floodlight heads
    # (well-spaced >= 8.5 m so shop rows & footpaths glow warmly with crisp falloff and clean perf!).
    shop_anchor_file = root / "docs/workflows/evidence/hill-road/greybox-map/layers/out/shopfront_3d_anchors.json"
    placed_shop_washes = []
    if shop_anchor_file.is_file():
        sdata = json.loads(shop_anchor_file.read_text(encoding="utf-8"))
        for idx_s, sa in enumerate(sdata, 1):
            sx, sz = float(sa["center_xz"][0]), float(sa["center_xz"][1])
            nx_s, nz_s = float(sa["normal_xz"][0]), float(sa["normal_xz"][1])
            tx_s, tz_s = -nz_s, nx_s
            bw_s = float(sa.get("width_m", 3.2))
            z_lamp = float(sa.get("z_top", 3.18)) - 0.24
            in_hero_row = ((-492.0 <= sz <= -462.0) or (-130.0 <= sz <= -104.0) or (12.0 <= sz <= 64.0) or (272.0 <= sz <= 304.0))
            min_gap = 2.6 if in_hero_row else 9.0
            if any(math.hypot(sx - px, sz - pz) < min_gap for px, pz in placed_shop_washes):
                continue
            # On hero shop rows, mount TWO narrow 48-deg spotlights directly at the 1/4 and 3/4 3D gooseneck
            # floodlight heads (d = 0.90m) so twin scalloped pools & curved arms shine clearly!
            offsets = (-0.25 * bw_s, 0.25 * bw_s) if in_hero_row else (0.0,)
            in_ux, in_uy, _ = axes.position((nz_s, nx_s, 0.0))
            aim_yaw = math.degrees(math.atan2(in_uy, in_ux))
            for sub_i, along_off in enumerate(offsets, 1):
                lx = sx + tx_s * along_off + nx_s * 0.94
                lz = sz + tz_s * along_off + nz_s * 0.94
                spos = axes.position((-lz, -lx, z_lamp - 0.06))
                # Controlled 145 cd downward-pitched wash illuminates the board & pavement without white overhang hotspots!
                sl = practical_light(actors, spawn, unreal.SpotLight, f"Shopboard 3D floodlight {idx_s}_{sub_i}",
                                     "RanwarShopSignWash", spos, 145.0 if in_hero_row else 550.0, 560.0, (255, 224, 176), cast_shadows=False)
                sl.set_actor_rotation(unreal.Rotator(pitch=-26.0 if in_hero_row else -28.0, yaw=aim_yaw), False)
                sl.light_component.set_editor_property("inner_cone_angle", 36.0 if in_hero_row else 42.0)
                sl.light_component.set_editor_property("outer_cone_angle", 64.0 if in_hero_row else 74.0)
                sl.light_component.set_editor_property("max_draw_distance", 6500.0)
                sl.light_component.set_editor_property("max_distance_fade_range", 900.0)
                night.append(sl)
            placed_shop_washes.append((sx, sz))
            if len(placed_shop_washes) >= 44:
                break

    environment.set_editor_property("streets", night)
    unreal.log(f"Ranwar v1 night practicals: {len(promenade_and_shelter_lamps)} promenade/shelter, "
               f"{compound_count} 3D-paired compound fixtures, {len(placed_shop_washes)} 3D-paired shopboard floodlights.")


def register_v1_routes(actors, route, traffic, axes, manifest, ground_position):
    footway = manifest["footway"]
    if len(footway) < 2:
        raise ValueError("The Ranwar v1 foundation is missing the Nagrana footway.")
    traffic.set_editor_property("map_footway", [unreal.Vector(*axes.position(point)) for point in footway])
    roads = list(traffic.get_editor_property("roads"))
    for road, source in zip(roads, manifest["roads"], strict=True):
        centerline = [unreal.Vector(*axes.position(point)) for point in source["points"]]
        legacy_registration = [unreal.Vector(*axes.position(point))
                               for point in source.get("legacy_points", source["points"])]
        copied_points = list(road.get_editor_property("points"))
        if len(copied_points) != len(legacy_registration) or any(
            distance(old, new) > TOLERANCE_CM for old, new in zip(copied_points, legacy_registration, strict=True)
        ):
            raise RuntimeError(f"The copied traffic centerline differs from the v1 foundation for {source['name']}.")
        road.set_editor_property("points", centerline)
        road.set_editor_property("width", 100.0 * source["width_m"])
    traffic.set_editor_property("roads", roads)
    for name, property_name in (("hill_eastbound", "hill_road_eastbound"), ("hill_west_exit", "hill_road_west_exit")):
        lane = manifest[name]
        points = [unreal.Vector(*axes.position(point)) for point in lane["points"]]
        path = unreal.RanwarTrafficRoad()
        path.set_editor_property("points", points)
        path.set_editor_property("width", 100.0 * lane["width_m"])
        path.set_editor_property("directions", 1)
        traffic.set_editor_property(property_name, path)
        if name == "hill_eastbound":
            place_eastbound_pedestrians(actors, points, list(roads[0].get_editor_property("points")),
                                       lane["width_m"] * 50.0)
            remove_eastbound_legacy_lamps(actors, points, lane["width_m"] * 50.0)

    # The Waroda contact stands 25 cm inside the mapped lane's raised paving edge.
    for stage, start, inside, inset, standing_offset in (
        ("pickup", footway[-1], footway[-2], 13.0, 0.90),
        ("dropoff", footway[0], footway[1], 10.0, -0.65),
    ):
        dx, dy = (inside[axis] - start[axis] for axis in (0, 1))
        length = math.hypot(dx, dy)
        if not length >= inset:
            raise ValueError(f"The Ranwar v1 {stage} segment is shorter than its parcel inset.")
        direction = (dx / length, dy / length)
        anchor = unreal.Vector(*axes.position((start[0] + direction[0] * inset,
                                               start[1] + direction[1] * inset, start[2])))
        offset = unreal.Vector(*axes.position((-direction[1] * standing_offset,
                                               direction[0] * standing_offset, 0.0)))
        contact = route.get_editor_property(f"parcel_{stage}_contact")
        if not isinstance(contact, unreal.RanwarParcelContact):
            raise RuntimeError(f"The copied Ranwar level is missing its {stage} contact.")
        label = contact.get_actor_label()
        feet = ground_position(contact, label, anchor + offset)
        # Use the native contact's 22 cm radius and 85 cm capsule half-height.
        center = feet + unreal.Vector(0.0, 0.0, 86.0)
        obstruction = unreal.SystemLibrary.capsule_trace_single_for_objects(
            contact, center, center + unreal.Vector(0.0, 0.0, 1.0), 22.0, 85.0,
            [unreal.ObjectTypeQuery.ECC_WORLD_STATIC], True, [], unreal.DrawDebugTrace.NONE,
        )
        if obstruction is not None:
            blocking, overlaps, _, _, _, impact, _, normal, _, actor, component, *_ = obstruction.to_tuple()
            if blocking:
                actor_name = actor.get_actor_label() if actor else "<unknown actor>"
                component_name = component.get_name() if component else "<unknown component>"
                profile = component.get_collision_profile_name() if component else "<unknown profile>"
                raise RuntimeError(f"Ranwar v1 {stage} contact {label} feet {feet} blocked by "
                                   f"{actor_name}/{component_name} ({profile}); overlap={overlaps}, "
                                   f"impact={impact}, normal={normal}.")
        yaw = math.degrees(math.atan2(-offset.y, -offset.x))
        contact.set_actor_location(feet, False, True)
        contact.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
        yaw_error = math.remainder(contact.get_actor_rotation().yaw - yaw, 360.0)
        if distance(contact.get_actor_location(), feet) > 0.5 or abs(yaw_error) > 0.5:
            raise RuntimeError(f"The Ranwar v1 {stage} contact {label} could not be placed at {feet}.")
        route.set_editor_property(f"parcel_{stage}", anchor)
        unreal.log(f"Ranwar v1 parcel {stage}: {label} grounded at {feet}; objective {anchor}.")


def distance(left, right):
    return math.dist((left.x, left.y, left.z), (right.x, right.y, right.z))


def remove_legacy_district(actors, geometry_path):
    outdated = []
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.StaticMeshActor):
            mesh = actor.static_mesh_component.get_editor_property("static_mesh")
            package = mesh.get_path_name() if mesh else ""
            if package.startswith((f"{geometry_path}/", "/Game/Ranwar/BuildingProps/")):
                outdated.append(actor)
        elif isinstance(actor, unreal.DecalActor) and actor.get_actor_label().startswith("SandbarCity rain streak "):
            outdated.append(actor)
    if not outdated or not actors.destroy_actors(outdated):
        raise RuntimeError("Could not replace the legacy district geometry in the candidate map.")
    return len(outdated)


def import_tiles(actors, path, known):
    original = {actor.get_path_name() for actor in actors.get_all_level_actors()}
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source = unreal.InterchangeManager.create_source_data(str(path))
    settings = unreal.ImportAssetParameters()
    settings.is_automated = True
    if not manager.import_scene(f"{CONTENT}/Tiles", source, settings):
        raise RuntimeError("Interchange did not import the Ranwar v1 tiles into the candidate map.")

    tiles = {}
    for actor in actors.get_all_level_actors():
        if actor.get_path_name() in original or not isinstance(actor, unreal.StaticMeshActor):
            continue
        name = actor.get_actor_label()
        if name not in known or name in tiles:
            raise RuntimeError(f"Unexpected or duplicate Interchange tile actor: {name}")
        tiles[name] = actor
    if tiles.keys() != known.keys():
        raise RuntimeError(f"Interchange did not spawn these tile actors: {sorted(known.keys() - tiles.keys())}")
    return tiles


def align_tiles(tiles, known, axes):
    samples = []
    for name, actor in tiles.items():
        x, z, _ = known[name]
        position = actor.get_actor_location()
        samples.append(((position.x, position.y), axes.position((-z, -x, 0.0))[:2]))
    candidates = []
    for order in ((0, 1), (1, 0)):
        for signs in itertools.product((-1, 1), repeat=2):
            if all(math.dist(tuple(signs[i] * source[order[i]] for i in range(2)), target) <= TOLERANCE_CM
                   for source, target in samples):
                candidates.append((order, signs))
    if len(candidates) != 1:
        raise RuntimeError(f"The GLB tile origins do not uniquely align to the registered gameplay axes: {samples[:3]}")

    order, signs = candidates[0]
    unreal.log(f"Ranwar v1 GLB-to-game axes: {order}, {signs}")
    determinant = math.prod(signs) * (1 if order == (0, 1) else -1)
    axis_x = tuple(signs[i] if order[i] == 0 else 0 for i in range(2))
    yaw = math.degrees(math.atan2(axis_x[1], axis_x[0]))
    conversion = unreal.Transform(location=unreal.Vector(), rotation=unreal.Rotator(yaw=yaw),
                                  scale=unreal.Vector(1, determinant, 1))
    placements = {}
    for name, actor in tiles.items():
        transform = actor.get_actor_transform().multiply(conversion)
        x, z, _ = known[name]
        if distance(transform.translation, unreal.Vector(*axes.position((-z, -x, 0.0)))) > TOLERANCE_CM:
            raise RuntimeError(f"Could not register Ranwar v1 tile {name} in the gameplay frame.")
        placements[name] = transform
    return (order, signs), placements


def get_mesh_editor():
    unreal.load_module("StaticMeshEditor")
    mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if mesh_editor is None:
        raise RuntimeError("The Unreal commandlet could not initialize StaticMeshEditorSubsystem.")
    return mesh_editor


def configure_tiles(actors, assets, mesh_editor, tiles, placements, known):
    source_meshes = {}
    for name, actor in tiles.items():
        mesh = actor.static_mesh_component.get_editor_property("static_mesh")
        _, extent = actor.get_actor_bounds(False)
        source_meshes[name] = (mesh, math.hypot(extent.x, extent.y, extent.z))
    # Make asset-level LOD and collision changes before any final component creates a physics body.
    if not actors.destroy_actors(list(tiles.values())):
        raise RuntimeError("Could not detach the temporary Interchange tile actors.")

    counts = {"visible": 0, "collision": 0, "lod_pairs": 0}
    for name, (mesh, radius) in source_meshes.items():
        section = known[name][2]
        if section == "far":
            continue

        # The shipped Windows renderer uses D3D11. Preserve actual LOD0 and collision geometry.
        nanite = mesh_editor.get_nanite_settings(mesh)
        if nanite.enabled:
            nanite.enabled = False
            mesh_editor.set_nanite_settings(mesh, nanite)
        if section == "collision":
            setup = mesh.get_editor_property("body_setup")
            setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            setup.set_editor_property("double_sided_geometry", True)
            mesh.set_editor_property("body_setup", setup)
            mesh.set_editor_property("customized_collision", True)
            counts["collision"] += 1
        else:
            counts["visible"] += 1
            if section == "near":
                far = source_meshes.get(f"{name[:-5]}_far")
                if far is not None:
                    if mesh_editor.set_lod_from_static_mesh(mesh, 1, far[0], 0, False) != 1:
                        raise RuntimeError(f"Could not assign the authored far LOD to {name}.")
                    # Convert the 120 m target to a screen-size ratio for the tile's bounds.
                    ratio = min(0.95, max(0.02, 2.0 * radius / 12000.0))
                    if not mesh_editor.set_lod_screen_sizes(mesh, [1.0, ratio]):
                        raise RuntimeError(f"Could not configure the LOD switch for {name}.")
                    counts["lod_pairs"] += 1
                else:
                    unreal.log(f"Keeping LOD0-only detail mesh for {name} (no authored far LOD).")
        if not assets.save_loaded_asset(mesh):
            raise RuntimeError(f"Could not save Ranwar v1 mesh {name}.")
        place_tile(actors, name, mesh, placements[name], section == "collision", section=section)
    return counts


def place_tile(actors, name, mesh, transform, collision, section=""):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector())
    if actor is None:
        raise RuntimeError(f"Could not place Ranwar v1 tile {name}.")
    actor.set_actor_label(name)
    actor.set_actor_transform(transform, False, True)
    component = actor.static_mesh_component
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision", False)
    if collision:
        component.set_cast_shadow(False)
        component.set_visibility(False)
        actor.set_actor_hidden_in_game(True)
    elif section == "ground":
        # Phase 3 Fix #5: Flat roads, sidewalks & flush (+4 mm) road markings receive shadows from
        # buildings/vehicles/trees/player but NEVER cast phantom shadows onto asphalt!
        component.set_cast_shadow(False)
    tags = ["RanwarV1Collision" if collision else "RanwarV1Geometry"]
    if not collision:
        names = []
        for slot in mesh.get_editor_property("static_materials"):
            names.append(str(slot.get_editor_property("material_slot_name")).casefold())
            material = slot.get_editor_property("material_interface")
            if material is not None:
                names.append(material.get_name().casefold())
        for landmark in ("MET", "Lilavati"):
            if any(f"vaidya_{landmark.casefold()}_" in material for material in names):
                tags.append(f"RanwarVaidya{landmark}")
    actor.set_editor_property("tags", tags)
    component.set_static_mesh(mesh)


def register_vaidya_layout(traffic, axes, root, foundation, metadata, safe_source):
    expected = metadata.get("vaidya_layout_sha256")
    if not expected:
        if foundation.get("vaidya_layout_sha256"):
            raise ValueError("The Vaidya foundation requires the matching extended area pack.")
        return
    path = safe_source(root, "prototype/world/areas/ranwar_v1/vaidya-roads.json")
    if path.stat().st_size > 262144:
        raise ValueError("The Vaidya road layout is too large.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected or expected != foundation.get("vaidya_layout_sha256"):
        raise ValueError("The road layout, Vaidya foundation and area pack must come from the same build.")
    layout = json.loads(data)
    if layout.get("schema_version") != 1:
        raise ValueError("Unsupported Vaidya road layout.")

    def point(value):
        if len(value) != 2 or not all(math.isfinite(v) and abs(v) <= 2000 for v in value):
            raise ValueError("Invalid Vaidya world position.")
        x, z = value
        return unreal.Vector(*axes.position((-z, -x, 0.0)))

    def path_points(values):
        if not 2 <= len(values) <= 400:
            raise ValueError("Invalid Vaidya path size.")
        return [point(value) for value in values]

    for key, prop in (("roads", "vaidya_roads"), ("footways", "vaidya_footways")):
        paths = layout[key]
        if not 1 <= len(paths) <= 64:
            raise ValueError(f"Invalid Vaidya {key} count.")
        roads = []
        for source in paths:
            if not (1.0 <= source["width_m"] <= 24.0 and 0 < len(source["name"]) <= 80):
                raise ValueError("Invalid Vaidya road width or name.")
            directions = source.get("directions", 3)
            if directions not in (1, 2, 3):
                raise ValueError("Invalid Vaidya road direction.")
            road = unreal.RanwarTrafficRoad()
            road.set_editor_property("name", source["name"])
            road.set_editor_property("points", path_points(source["points"]))
            road.set_editor_property("width", 100.0 * source["width_m"])
            road.set_editor_property("directions", directions)
            roads.append(road)
        traffic.set_editor_property(prop, roads)
    landmarks = []
    for source in layout["landmarks"]:
        landmark = unreal.RanwarMapLandmark()
        landmark.set_editor_property("name", source["name"])
        landmark.set_editor_property("position", point(source["point"]))
        landmarks.append(landmark)
    traffic.set_editor_property("vaidya_landmarks", landmarks)
    traffic.set_editor_property("vaidya_boundary", path_points(metadata["playable_outline_xz"]))
    traffic.set_editor_property("vaidya_walk_route", path_points(layout["walk_route"]))
    traffic.set_editor_property("vaidya_drive_route", path_points(layout["drive_route"]))
    unreal.log(f"Ranwar v1 registered {len(layout['roads'])} mapped Vaidya Marg road segments.")


def register_bandra_junction(traffic, axes, metadata):
    layout = metadata.get("bandra_junction")
    if layout is None:
        return

    def point(value):
        if (not isinstance(value, list) or len(value) != 2
                or not all(type(v) in (float, int) and -2000 <= v <= 2000 for v in value)):
            raise ValueError("Invalid Bandra junction position.")
        x, z = value
        return unreal.Vector(*axes.position((-z, -x, 0.0)))

    def path_points(values, minimum=2):
        if not isinstance(values, list) or not minimum <= len(values) <= 400:
            raise ValueError("Invalid Bandra junction path size.")
        return [point(value) for value in values]

    def map_landmark(source):
        name = source["name"]
        if not isinstance(name, str) or not 0 < len(name) <= 80:
            raise ValueError("Invalid Bandra junction landmark name.")
        landmark = unreal.RanwarMapLandmark()
        landmark.set_editor_property("name", name)
        landmark.set_editor_property("position", point(source["position"]))
        return landmark

    sources = layout["roads"]
    if not isinstance(sources, list) or not 1 <= len(sources) <= 64:
        raise ValueError("Invalid Bandra junction road count.")
    roads = []
    for source in sources:
        directions = source.get("directions", 1)
        if not (1.0 <= source["width_m"] <= 24.0 and source["name"] in ("Hill Road", "B.J. Road")
                and type(directions) is int and directions in (1, 2, 3)):
            raise ValueError("Invalid Bandra junction road.")
        road = unreal.RanwarTrafficRoad()
        road.set_editor_property("name", source["name"])
        road.set_editor_property("points", path_points(source["points"]))
        road.set_editor_property("width", 100.0 * source["width_m"])
        road.set_editor_property("directions", directions)
        roads.append(road)
    traffic.set_editor_property("bandra_junction_roads", roads)
    traffic.set_editor_property("bandra_island", map_landmark(layout["landmark"]))
    unreal.log(f"Ranwar v1 registered the I Love Bandra island with {len(roads)} Hill and B.J. Road segments.")

    extension = layout.get("extension")
    if extension is None:
        return
    landmarks = extension["landmarks"]
    if not isinstance(landmarks, list) or not 1 <= len(landmarks) <= 16:
        raise ValueError("Invalid Bandra extension landmark count.")
    traffic.set_editor_property("bandra_extension_landmarks", [map_landmark(source) for source in landmarks])
    traffic.set_editor_property("bandra_extension_footway", path_points(extension["footway"]))
    for route in ("bandstand_walk", "bandstand_drive", "mehboob_walk", "mehboob_drive"):
        traffic.set_editor_property(f"{route}_route", path_points(extension["routes"][route], minimum=3))
    unreal.log("Ranwar v1 registered the Bandstand and Mehboob Studios walk and drive survey routes.")


def remove_bandra_skyline_proxies(actors, axes, metadata):
    extension = metadata.get("bandra_junction", {}).get("extension")
    if extension is None:
        return 0

    def position(x, z):
        return unreal.Vector(*axes.position((-z, -x, 0.0)))

    routes = [list(position(*point) for point in extension["routes"][key])
              for key in ("bandstand_drive", "mehboob_drive")]
    routes.append([position(*point) for point in extension["footway"]])

    # A chord of the mapped shore separates the open sea from the inland skyline.
    coast_start = position(-28.077, 261.160)
    coast_end = position(27.263, 392.791)
    coast_length = math.hypot(coast_end.x - coast_start.x, coast_end.y - coast_start.y)
    coast_x = (coast_end.x - coast_start.x) / coast_length
    coast_y = (coast_end.y - coast_start.y) / coast_length
    junction = metadata["bandra_junction"]
    coast = [position(*point) for point in junction.get("coast", {}).get("shoreline_xz", [])]
    peninsula = junction.get("peninsula", {}).get("scenery_bounds_xz")
    if peninsula:
        west, north, east, south = peninsula
        inland_a = position(west, max(north, 392.791))
        inland_b = position(east, south)

    environment, = [actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.RanwarEnvironment)]
    skyline = environment.get_editor_property("distant_buildings")
    count = skyline.get_instance_count()
    obsolete = []
    seaward_count = 0
    for index in range(count):
        transform = skyline.get_instance_transform(index, world_space=True)
        if transform is None:
            raise RuntimeError(f"Could not read inherited skyline instance {index}.")
        center = transform.translation
        # The legacy batch uses the engine's 100 cm cube. Use its horizontal
        # half diagonal so the test clears the entire proxy, including roofs.
        radius = 50.0 * math.hypot(transform.scale3d.x, transform.scale3d.y)
        x, y = center.x - coast_start.x, center.y - coast_start.y
        seaward = x * coast_x + y * coast_y >= -radius and x * coast_y - y * coast_x <= radius
        if coast and coast[-1].x <= center.x <= coast[0].x:
            a, b = next((a, b) for a, b in zip(coast, coast[1:]) if b.x <= center.x <= a.x)
            water_edge = a.y + (b.y - a.y) * (center.x - a.x) / (b.x - a.x)
            seaward = center.y - radius <= water_edge
        # The opaque skyline cubes belong beyond the authored streetscape.
        near_route = any(nearest_road_segment(center, route)[0] <= radius + 30000.0 for route in routes)
        near_peninsula = peninsula and (inland_b.x - radius <= center.x <= inland_a.x + radius
                                        and inland_b.y - radius <= center.y <= inland_a.y + radius)
        if seaward or near_route or near_peninsula:
            obsolete.append(index)
            seaward_count += seaward

    if not obsolete:
        return 0
    skyline.modify()
    for index in reversed(obsolete):
        if not skyline.remove_instance(index):
            raise RuntimeError(f"Could not remove inherited skyline instance {index}.")
    unreal.log(f"Ranwar v1 removed {len(obsolete)} skyline proxies ({seaward_count} at the coast), "
               f"leaving {skyline.get_instance_count()} inland background instances.")
    return len(obsolete)


def main():
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    if project.name != "unreal" or not (project / "AamchiMumbaiUnreal.uproject").is_file():
        raise RuntimeError("Run the Ranwar v1 importer from the game Unreal project.")
    sys.path.insert(0, str(project / "Tools"))
    from apply_ranwar_v1_facades import apply_facade_materials
    from create_ranwar_level import GEOMETRY, add_geometry, create_materials, ground_arrival_civilian, safe_source, spawn
    from import_model_library import import_feeder_pillar
    from import_ranwar_vehicles import enable_wagonr_impact_geometry, import_detailed_vehicles
    from install_bandra_details import install_bandra_details
    from install_bandra_pedestrian import install_bandra_pedestrian
    from install_bandra_surface_detail import install_bandra_surface_detail
    from install_bandra_water import install_bandra_water
    from install_ranwar_banks import install_ranwar_banks
    from install_ranwar_clear_sky import install_clear_sky
    from install_ranwar_headlamp_optics import install_ranwar_headlamp_optics
    from install_ranwar_road_continuity import apply_road_continuity
    from install_ranwar_road_sediment import install_road_sediment
    from install_ranwar_sea_link_lighting import install as install_sea_link_lighting
    from install_ranwar_street_furniture import install_street_furniture
    from install_ranwar_vestibule_doors import install_vestibule_doors
    from install_ranwar_wet_surfaces import install_wet_surfaces

    root = project.parent
    source = (root / "builds/local/unreal-ranwar-v1").resolve()
    if not source.is_relative_to(root):
        raise ValueError("The v1 foundation directory must be inside the game checkout.")
    manifest = json.loads(safe_source(source, "ranwar-level.json").read_text(encoding="utf-8"))
    if (manifest.get("schema") != 1 or manifest.get("v1_foundation") is not True
            or {door["osm_way"] for door in manifest["doors"]} != SHOP_IDS.keys()
            or len(manifest["roads"]) != 4 or any(len(manifest.get(lane, {}).get("points", [])) < 2
                                                  for lane in ("hill_eastbound", "hill_west_exit"))):
        raise ValueError("The Ranwar v1 gameplay foundation is incomplete or was exported in legacy mode.")
    tile_source = safe_source(root, "prototype/world/areas/ranwar_v1/ranwar-v1.glb")
    receipt = safe_source(root, "prototype/world/areas/ranwar_v1/area.json")
    metadata = json.loads(receipt.read_text(encoding="utf-8-sig"))
    with tile_source.open("rb") as stream:
        asset_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if metadata.get("schema_version") != 1 or metadata.get("asset_sha256") != asset_hash:
        raise ValueError("The shared Ranwar v1 GLB does not match its area receipt.")
    points = read_tile_centres(tile_source)
    mesh_editor = get_mesh_editor()

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if assets.does_asset_exist(LEVEL) or assets.does_directory_exist(CONTENT):
        raise RuntimeError("RanwarV1 or its assets already exist. Retain the previous generated candidate before rebuilding.")
    legacy_file = safe_source(project, "Content/Ranwar/RanwarStreet.umap")
    legacy_hash = hashlib.sha256(legacy_file.read_bytes()).hexdigest()
    editor = unreal.EditorLoadingAndSavingUtils
    world = editor.new_map_from_template(LEGACY, False)
    if world is None:
        raise RuntimeError("Could not load the existing playable RanwarStreet map.")

    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    removed = remove_legacy_district(actors, GEOMETRY)
    materials = create_materials(source, manifest["materials"], asset_tools, assets,
                                 materials_path=f"{CONTENT}/BaseMaterials", textures_path=f"{CONTENT}/BaseTextures")
    axes = add_geometry(actors, asset_tools, assets, source, manifest, materials,
                        geometry_path=f"{CONTENT}/BaseGeometry")
    route, traffic = verify_gameplay_anchors(actors, axes, manifest)
    move_v1_arrival_bay(route, axes, manifest)
    register_v1_stop_bus(route, axes, root, safe_source)
    parking_source = safe_source(root, "prototype/world/areas/ranwar_v1/parking.json")
    parking = json.loads(parking_source.read_text(encoding="utf-8"))
    register_v1_parking(route, axes, parking)
    register_wanton_cargo_rickshaw(route, axes, root)
    register_bandra_curbside_fleet(route, axes, assets, parking)
    import_feeder_pillar(root, mesh_editor)
    if import_detailed_vehicles(root, library_only=True, models=("ErtigaTourM",)) != 1:
        raise RuntimeError("The Ertiga model library import did not produce its driving body and wipers.")
    tiles = import_tiles(actors, tile_source, points)
    apply_facade_materials(assets, asset_tools, require_vaidya=bool(manifest.get("vaidya_layout_sha256")))
    install_wet_surfaces(actors, axes, tile_source, CONTENT)
    install_bandra_surface_detail(assets, CONTENT)
    install_road_sediment(tile_source, source / "ranwar-source.json", CONTENT, axes)
    alignment, placements = align_tiles(tiles, points, axes)
    counts = configure_tiles(actors, assets, mesh_editor, tiles, placements, points)
    apply_road_continuity(world, require_existing_level=False)
    install_vestibule_doors(actors, receipt, metadata)
    register_v1_routes(actors, route, traffic, axes, manifest, ground_arrival_civilian)
    register_vaidya_layout(traffic, axes, root, manifest, metadata, safe_source)
    register_bandra_junction(traffic, axes, metadata)
    remove_bandra_skyline_proxies(actors, axes, metadata)
    install_bandra_pedestrian(actors, spawn, axes, metadata, ground_arrival_civilian, route)
    install_bandra_details(actors, axes)
    install_clear_sky(actors, CONTENT)
    install_bandra_water(actors, axes, metadata, CONTENT)
    install_ranwar_headlamp_optics()
    install_sea_link_lighting()
    enable_wagonr_impact_geometry(assets)
    install_street_furniture(actors, axes, root, manifest, metadata)
    register_wanton_lights(actors, axes, root)
    install_ranwar_banks(actors, axes, root)
    register_intake_placement(route, axes, assets)

    if not assets.save_directory(CONTENT, only_if_is_dirty=True, recursive=True) or not editor.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL} and its tile assets.")
    if hashlib.sha256(legacy_file.read_bytes()).hexdigest() != legacy_hash:
        raise RuntimeError("The sibling-level build changed the on-disk RanwarStreet rollback map.")
    unreal.log(f"Saved {LEVEL} with {counts['visible']} visible v1 tiles, {counts['collision']} collision tiles, "
               f"{len(manifest['parts'])} retained gameplay sections and unchanged legacy map SHA256 {legacy_hash}.")
    unreal.log(f"Ranwar v1 registered tile axes {alignment}; removed {removed} legacy actors and "
               f"paired {counts['lod_pairs']} authored facade LODs from GLB SHA256 {asset_hash}.")


if __name__ == "__main__":
    main()
