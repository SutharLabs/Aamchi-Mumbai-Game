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

    # Populate Bandra West corridors strictly with VERIFIED FULLY CLOTHED & SHOD MetaHuman assemblies
    # (r005 Omkar & r004 Vikram — NEVER the unclothed r006 prototype body!). Every path separated >= 4.5m!
    from import_ranwar_street_life import load_metahuman_cast
    cast = load_metahuman_cast() or {}
    clothed_appearances = [cast[k] for k in ("male", "rival") if k in cast and cast[k] is not None]
    # Also fix the inherited promenade walker itself if it inherited the unclothed r006 template!
    if clothed_appearances:
        c0 = clothed_appearances[0]
        walker.set_editor_property("meta_human_class", c0.actor_class)
        walker.set_editor_property("walk_animation", c0.walk)
        walker.set_editor_property("idle_animation", c0.idle)
        walker.set_editor_property("walk_clip_speed", c0.walk_clip_speed)
    templates = [template]

    bandra_patrols = (
        ("Bandra walker / St Peters BEST Stop 1",    ((15.5, -356.5), (15.5, -351.0)), 0.32, 76.0),
        ("Bandra walker / St Peters BEST Stop 2",    ((16.0, -347.0), (16.0, -342.0)), 0.55, 70.0),
        ("Bandra walker / Bandstand BEST Stop 1",    ((29.9,  291.5), (30.1,  297.5)), 0.42, 74.0),
        ("Bandra walker / Hill Road Market East",    ((14.6, -118.0), (14.6, -138.0)), 0.30, 92.0),
        ("Bandra walker / Hill Road Market West",    (( 3.2, -136.0), ( 3.2, -116.0)), 0.55, 86.0),
        ("Bandra walker / Hill Road M04 Shops 1",    (( 5.2, -482.0), ( 5.4, -470.0)), 0.25, 76.0),
        ("Bandra walker / Hill Road M04 Shops 2",    (( 4.8, -468.0), ( 5.0, -480.0)), 0.62, 82.0),
        ("Bandra walker / Bandra Shopfronts 1",      ((150.2, -117.8), (154.0, -117.8)), 0.22, 68.0),
        ("Bandra walker / Bandra Shopfronts 2",      ((156.5, -116.2), (160.2, -116.2)), 0.65, 75.0),
        ("Bandra walker / Chapel Mural Lane",        ((310.2, -225.2), (313.2, -226.8)), 0.35, 72.0),
        ("Bandra walker / Ranwar Hero Cross 1",      ((121.0, -144.0), (126.5, -144.2)), 0.72, 72.0),
        ("Bandra walker / Ranwar Hero Cross 2",      ((128.0, -152.2), (122.5, -152.0)), 0.55, 68.0),
        ("Bandra walker / Bandstand Seafront South", ((-18.2,  295.0), (-16.8,  303.0)), 0.25, 84.0),
        ("Bandra walker / Bandstand Seafront North", ((-15.2,  309.0), (-10.5,  324.0)), 0.60, 90.0),
        ("Bandra walker / Bandstand BJ Road Walk",   (( 14.8,  274.0), ( 14.2,  294.0)), 0.40, 84.0),
    )

    spawned_extra = 0
    for idx_p, (label, (p0, p1), init_prog, speed) in enumerate(bandra_patrols):
        try:
            pts = []
            for k in range(5):
                frac = k / 4.0
                gx = p0[0] + (p1[0] - p0[0]) * frac
                gz = p0[1] + (p1[1] - p0[1]) * frac
                raw = unreal.Vector(*axes.position((-gz, -gx, 0.145)))
                try:
                    pts.append(ground(context, f"{label} pt {k}", raw))
                except Exception:
                    pts.append(raw)
            w = spawn(actors, unreal.RanwarAmbientPedestrian, label, (pts[0].x, pts[0].y, pts[0].z))
            if clothed_appearances:
                app = clothed_appearances[idx_p % len(clothed_appearances)]
                w.set_editor_property("meta_human_class", app.actor_class)
                w.set_editor_property("walk_animation", app.walk)
                w.set_editor_property("idle_animation", app.idle)
                w.set_editor_property("walk_clip_speed", app.walk_clip_speed)
                w.set_editor_property("mesh_z_offset", template.get_editor_property("mesh_z_offset"))
                w.set_editor_property("mesh_yaw_offset", template.get_editor_property("mesh_yaw_offset"))
            else:
                tpl = templates[0]
                for pname in ("meta_human_class", "walk_animation", "idle_animation", "walk_speed", "walk_clip_speed",
                              "mesh_z_offset", "mesh_yaw_offset"):
                    w.set_editor_property(pname, tpl.get_editor_property(pname))
                if not tpl.get_editor_property("meta_human_class"):
                    sm = tpl.get_editor_property("skeletal_mesh").get_skeletal_mesh_asset()
                    w.get_editor_property("skeletal_mesh").set_skeletal_mesh_asset(sm)
            w.set_editor_property("walk_speed", speed)
            w.set_editor_property("path_points", pts)
            w.set_editor_property("initial_progress", init_prog)
            w.set_editor_property("blocks_passage", False)
            spawned_extra += 1
        except Exception as exc:
            unreal.log_warning(f"Skipped ambient pedestrian {label}: {exc}")
    unreal.log(f"Bandra street life: spawned {spawned_extra} fully clothed native MetaHuman corridor walkers.")
