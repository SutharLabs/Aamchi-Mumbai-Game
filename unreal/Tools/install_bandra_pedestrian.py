"""Extend the existing Ranwar ambient cast onto Bandstand's verified sidewalk."""

import math

import unreal


SOURCE_LABEL = "Ambient walker / Opposite the corner grocer"
PROMENADE_LABEL = "Ambient walker / Bandstand Promenade"


def install_bandra_pedestrian(actors, spawn, axes, metadata, ground, context):
    extension = metadata.get("bandra_junction", {}).get("extension")
    if extension is None:
        return
    template = next((actor for actor in actors.get_all_level_actors()
                     if isinstance(actor, unreal.RanwarAmbientPedestrian)
                     and actor.get_actor_label() == SOURCE_LABEL), None)
    if template is None:
        unreal.log_warning("The Bandstand promenade walker needs the inherited Ranwar pedestrian cast.")
        return

    start, end = extension["footway"][1:3]
    dx, dz = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dz)
    # Use the level portion of the pavers 1.2 m inland from the public walk line.
    # This keeps the pedestrian outside the player's usual centerline.
    side_x, side_z = (1.2 * dz / length, -1.2 * dx / length)
    sites = []
    for index in range(9):
        fraction = 0.38 + (0.87 - 0.38) * index / 8
        x, z = (start[0] + dx * fraction + side_x, start[1] + dz * fraction + side_z)
        point = unreal.Vector(*axes.position((-z, -x, 0.145)))
        sites.append(ground(context, f"{PROMENADE_LABEL} sample {index + 1}", point))

    initial = sites[0]
    walker = spawn(actors, unreal.RanwarAmbientPedestrian, PROMENADE_LABEL, (initial.x, initial.y, initial.z))
    for name in ("meta_human_class", "walk_animation", "idle_animation", "walk_speed", "walk_clip_speed",
                 "mesh_z_offset", "mesh_yaw_offset"):
        walker.set_editor_property(name, template.get_editor_property(name))
    if not template.get_editor_property("meta_human_class"):
        mesh = template.get_editor_property("skeletal_mesh").get_skeletal_mesh_asset()
        walker.get_editor_property("skeletal_mesh").set_skeletal_mesh_asset(mesh)
    walker.set_editor_property("path_points", sites)
    walker.set_editor_property("initial_progress", 0.36)
    walker.set_editor_property("blocks_passage", False)
    unreal.log(f"{PROMENADE_LABEL}: grounded {len(sites)} samples on existing promenade pavers.")
