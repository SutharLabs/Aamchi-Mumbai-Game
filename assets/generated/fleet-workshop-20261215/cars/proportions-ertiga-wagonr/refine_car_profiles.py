"""Refine the stock body envelopes of the Ertiga Tour M and WagonR Tour H3."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from math import copysign, exp
from pathlib import Path
import re
import shutil
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import car_workshop as workshop
sys.path.insert(0, str(HERE))
import wagon_optics

DATA = {
    "ertiga-tour-m": {
        "nominal_mm": [4435, 1735, 1690, 2740],
        "body": "ErtigaTourM_BodyEnamel",
        "hip": (.10, -.37, .72),
        "axles": [-1.390, 1.350],
        "roof": 1.690,
    },
    "wagonr-taxi": {
        "nominal_mm": [3655, 1620, 1675, 2435],
        "body": "Hatchback_Finish_00",
        "hip": (.02, -.36, .65),
        "axles": [-1.2175, 1.2175],
        "roof": 1.675,
    },
}

ERTIGA_EXTERNAL = ("BodyEnamel", "ClearBlueGrey", "DarkGreyRecessed", "DarkWindowTrim",
                   "PolishedPlated", "TexturedCharcoal", "ClearPolycarbonateLamp", "ClearLampLens",
                   "BrightAluminiumOptical", "MouldedSolidRuby", "TailLampRuby",
                   "SatinBlackHardware", "SilverAmberIndicator")

WAGON_EXTERNAL = {"00", "01", "02", "03", "04", "25", "26", "27", "28", "29",
                  "30", "31", "33", "34", "35", "36", "39"}


def smooth(start, stop, value):
    v = max(0., min(1., (value - start) / (stop - start)))
    return v * v * (3 - 2 * v)


def bell(value, center, reach):
    return exp(-((value - center) / reach)**2)


def window(value, start, end, fade):
    return smooth(start - fade, start, value) * (1 - smooth(end, end + fade, value))


def ertiga_canopy(x, side, z):
    strength = smooth(1.11, 1.23, z) * window(z, 1.25, 1.64, .045)
    lower_glass_corner = strength * bell(x, .60, .26) * bell(side, .70, .09)
    crown = window(x, -.11, .31, .18) * bell(z, 1.62, .065) * smooth(.48, .70, side)
    aft_shoulder = window(x, -1.93, -1.58, .12) * bell(z, 1.53, .12) * smooth(.48, .71, side)
    return -.021 * lower_glass_corner + .010 * crown, -.011 * lower_glass_corner - .012 * aft_shoulder, -.009 * crown


def ertiga_front(x, side, z):
    hood = window(x, 1.32, 2.02, .17) * bell(z, .939, .082) * smooth(.47, .78, side)
    lamp_contour = window(x, 1.77, 2.16, .10) * bell(z, .806, .105) * smooth(.48, .80, side)
    arch_turn = bell(x, 1.37, .38) * bell(z, .61, .13) * smooth(.73, .85, side)
    return -.016 * lamp_contour, -.014 * lamp_contour - .006 * arch_turn, -.012 * hood


def ertiga_rear(x, side, z):
    outer_lamp = window(x, -2.15, -1.90, .10) * bell(z, .935, .095) * smooth(.50, .82, side)
    corner = smooth(1.75, 2.205, -x) * window(z, .33, .80, .11) * smooth(.47, .83, side)
    return .026 * corner + .012 * outer_lamp, -.012 * corner, .008 * corner


def ertiga_pillar_heel(x, side, z):
    # Support the glass corner where the painted pillar blends into the scuttle.
    heel = bell(x, .962, .129) * bell(z, 1.073, .049) * smooth(.696, .735, side) * (1-smooth(.795,.84,side))
    return -.010 * heel, .005 * heel, .003 * heel


def wagon_roof(x, side, z):
    rise = smooth(1.13, 1.39, z) * window(z, 1.38, 1.668, .028)
    quarter = bell(x, -1.43, .40) * smooth(.41, .68, side) * rise
    brow = bell(x, .405, .21) * smooth(.47, .67, side) * rise
    roof_edge = smooth(.53, .72, side) * smooth(1.42, 1.61, z) * window(x, -1.51, .52, .18)
    front_header = 1 - .55 * smooth(.17, .49, x)
    return .020 * quarter - .012 * brow, -.017 * quarter - .006 * brow - .008 * roof_edge, -.011 * roof_edge * front_header


def wagon_lamps(x, side, z):
    bonnet_turn = window(x, 1.10, 1.72, .14) * bell(z, .91, .10) * smooth(.30, .69, side)
    outer_lamp = smooth(1.36, 1.79, x) * window(z, .63, .955, .10) * smooth(.30, .72, side)
    return -.038 * outer_lamp, -.010 * outer_lamp, -.019 * bonnet_turn + .006 * outer_lamp


def wagon_rear(x, side, z):
    corner = smooth(1.33, 1.82, -x) * smooth(.38, .76, side) * window(z, .32, .98, .16)
    lower_skirt = smooth(1.46, 1.80, -x) * bell(z, .33, .115) * smooth(.29, .73, side)
    return .033 * corner, -.015 * corner, .012 * lower_skirt


def wagon_wheel_spacing(x, side, z):
    to_axle = abs(abs(x) - 1.215)
    weight = (1 - smooth(.302, .40, to_axle)) * (1 - smooth(.60, .695, z)) * smooth(.38, .61, side)
    width_trim = .0041 * smooth(.75, .812, side) * window(z, .43, .98, .085)
    return copysign(.0025 * weight, x), -width_trim, 0.


STAGES = {
    "ertiga-tour-m": [
        ("Crowned windshield and A-pillar return", ertiga_canopy),
        ("Bonnet and lamp wing sweep", ertiga_front),
        ("Rear lamp quarter and lower bumper wrap", ertiga_rear),
        ("Front glass and scuttle heel blend", ertiga_pillar_heel),
    ],
    "wagonr-taxi": [
        ("Tall roof, windscreen brow and rear glazing shoulder", wagon_roof),
        ("Headlamp sweep and rolled bonnet edge", wagon_lamps),
        ("Liftgate quarter and curved bumper return", wagon_rear),
        ("Wheelbase alignment and wheel arch continuity", wagon_wheel_spacing),
    ],
}


def source_copy(slug, folder):
    upstream = HERE.parent / slug
    baseline_path = folder / "baseline" / "Workshop.blend"
    baseline_path.parent.mkdir(exist_ok=True, parents=True)
    files = [(upstream / "Workshop.blend", baseline_path),
             (upstream / "Workshop.glb", baseline_path.with_suffix(".glb"))]
    for path in sorted((upstream / "original").iterdir()):
        if path.is_file():
            files.append((path, folder / "original" / path.name))
    copies = {}
    for source, target in files:
        target.parent.mkdir(exist_ok=True, parents=True)
        if not target.exists():
            shutil.copy2(source, target)
        if workshop.digest(source) != workshop.digest(target):
            raise ValueError(f"Input differs from archived source {target}")
        copies[target.relative_to(folder).as_posix()] = workshop.digest(target)
    return baseline_path, copies


def material_name(obj):
    return obj.data.materials[0].name if obj.type == "MESH" and len(obj.data.materials) else ""


def external(obj, slug):
    name = material_name(obj)
    if slug == "ertiga-tour-m":
        return name.startswith("ErtigaTourM_") and any(item in name for item in ERTIGA_EXTERNAL)
    match = re.search(r"Hatchback_Finish_(\d\d)", name)
    return (match and match[1] in WAGON_EXTERNAL) or name.startswith(
        ("Hatchback_BumperReflector", "Hatchback_TailStop", "Hatchback_HighStop")
    )


def density_zone(obj, slug):
    name = material_name(obj)
    if slug == "ertiga-tour-m":
        return any(part in name for part in ("BodyEnamel", "ClearBlueGrey", "ClearPolycarbonateLamp"))
    return name in {f"Hatchback_Finish_{index:02d}" for index in (0, 2, 3, 26, 30, 31)}


def displacement(vertex, stage, slug):
    x, y, z = vertex
    if (z < .08 and stage is not wagon_wheel_spacing) or abs(y) > .91 or z > 1.705:
        return Vector((0, 0, 0))
    if slug == "wagonr-taxi":
        in_wheel = .61 < abs(y) < .86 and ((abs(x)-1.215)**2 + (z-.289)**2) < .303**2
        if in_wheel:
            return Vector((copysign(.0025, x), 0, 0) if stage is wagon_wheel_spacing else (0,0,0))
    dx, dy, dz = stage(x, abs(y), z)
    return Vector((dx, dy if y > 0 else -dy, dz))


def score_and_edit(objs, slug, formula):
    count = 0
    peak = 0.
    added = 0
    xyz = None
    for obj in objs:
        if not external(obj, slug):
            continue
        first = [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        if not any(displacement(vertex, formula, slug).length > .001 for vertex in first):
            continue
        data = obj.data
        if density_zone(obj, slug) and formula is not wagon_wheel_spacing:
            mesh = bmesh.new()
            mesh.from_mesh(data)
            eligible = []
            for edge in mesh.edges:
                if not edge.is_manifold or edge.calc_length() < .014:
                    continue
                middle = obj.matrix_world @ ((edge.verts[0].co + edge.verts[1].co) * .5)
                if displacement(middle, formula, slug).length > .004:
                    eligible.append(edge)
            if eligible:
                verts_before = len(mesh.verts)
                bmesh.ops.subdivide_edges(mesh, edges=eligible, cuts=1, use_grid_fill=True)
                added += len(mesh.verts) - verts_before
                mesh.to_mesh(data)
            mesh.free()
        world = obj.matrix_world.copy()
        inverse = world.inverted_safe()
        for vert in data.vertices:
            vertex = world @ vert.co
            delta = displacement(vertex, formula, slug)
            if delta.length > .00010:
                vert.co = inverse @ (vertex + delta)
                count += 1
                if delta.length > peak:
                    peak, xyz = delta.length, vertex.copy()
        data.update()
    if peak < .001 or count < 8:
        raise ValueError(f"{formula.__name__} did not find the expected contours")
    return {"edited_points": count, "extra_control_points": added, "peak_movement_mm": round(peak*1000, 2),
            "peak_location_blender_m": list(xyz)}


def tyre_centers(objs, slug):
    name = "Hatchback_Finish_39" if slug == "wagonr-taxi" else "ErtigaTourM_MachinedTyreTread"
    corners = [obj.matrix_world @ v.co for obj in objs if material_name(obj) == name
               for v in obj.data.vertices]
    if not corners:
        raise ValueError("Missing tyre mesh necessary for the axle measurement.")
    axles = []
    for sign in (-1, 1):
        wheel = [v for v in corners if v.x * sign > .7 and v.z < .70]
        x0, x1 = min(v.x for v in wheel), max(v.x for v in wheel)
        z0, z1 = min(v.z for v in wheel), max(v.z for v in wheel)
        axles.append({"x_mm": round(500 * (x0 + x1), 3), "diameter_mm": round((z1-z0)*1000, 3)})
    return axles


def body_dimensions(objs, slug, after):
    setup = DATA[slug]
    main = [obj for obj in objs if material_name(obj) == setup["body"]]
    primary = [obj.matrix_world @ v.co for obj in main for v in obj.data.vertices]
    measuring = [v for v in primary if abs(v.y) < setup["nominal_mm"][1]/2000+.012]
    axles = tyre_centers(objs, slug)
    if slug == "wagonr-taxi":
        top = max(v.z for obj in objs if material_name(obj) == "Hatchback_Finish_03"
                  for v in (obj.matrix_world @ p.co for p in obj.data.vertices))
    else:
        top = max(v.z for v in measuring if abs(v.x) < 1.85)
    length = (max(v.x for v in measuring) - min(v.x for v in measuring))*1000
    width = max(abs(v.y) for v in measuring if .36 < v.z < 1.055) * 2000
    wheelbase = axles[1]["x_mm"] - axles[0]["x_mm"]
    result = {
        "shell_length_mm": round(length, 3),
        "body_width_excluding_mirrors_mm": round(width, 3),
        "highest_metal_roof_mm": round(top*1000, 3),
        "wheelbase_measured_from_tread_mm": round(wheelbase, 3),
        "nominal_oem_length_width_height_wheelbase_mm": setup["nominal_mm"],
        "axles_mesh": axles,
    }
    nom = setup["nominal_mm"]
    # The shoulder measurement excludes the separate mirrors above the belt.
    expected = (nom[0], nom[2], nom[3] if after or slug == "ertiga-tour-m" else 2430)
    if any(abs(v-g) > 2.0 for v,g in zip((length, top*1000, wheelbase), expected)) or (after and abs(width - nom[1]) > 2.0):
        raise ValueError(f"Unexpected roof, wheelbase or body length measurements: {result}")
    return result


def load_geometry(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    studio = bpy.data.collections.get("Studio only")
    if studio:
        for obj in list(studio.all_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(studio)
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def capture(slug, file, directory, views=("front","side","rear")):
    load_geometry(file)
    length, _, height, _ = DATA[slug]["nominal_mm"]
    low = Vector((-length/2000, -1, 0))
    high = Vector((length/2000, 1, height/1000 + .22))
    camera, _ = workshop.studio(bpy.context.scene, low, high)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.resolution_x = 680
    scene.render.resolution_y = 430
    scene.cycles.samples = 7
    workshop.render_review(scene, camera, low, high, Vector(DATA[slug]["hip"]), directory,
                           views)


def build(slug, render):
    folder = HERE / slug
    baseline, copies = source_copy(slug, folder)
    objs = load_geometry(baseline)
    if not objs or any(obj.name == "Studio floor" for obj in objs):
        raise ValueError("Expected only the car and its workshop components in the source.")
    runs = []
    details = {"source_triangles": workshop.triangles(objs), "original_dimensions": body_dimensions(objs, slug, False)}
    for number, (label, formula) in enumerate(STAGES[slug], start=1):
        before = workshop.triangles(objs)
        changed = score_and_edit(objs, slug, formula)
        bpy.context.view_layer.update()
        after = workshop.triangles(objs)
        result = {"run": number, "description": label, "before_triangles": before, "after_triangles": after, **changed}
        print(f"{slug} {label}: {changed['edited_points']} points, {before:,} to {after:,} triangles", flush=True)
        runs.append(result)

    if slug == "wagonr-taxi":
        start = workshop.triangles(objs)
        def curve(point):
            for _, stage in STAGES[slug]:
                point += displacement(point,stage,slug)
            return point
        optical_report = wagon_optics.apply(objs,curve)
        bpy.context.view_layer.update()
        runs.append({"run": len(runs)+1, "description": "Separated headlamp reflectors and continuous lens",
                     "before_triangles": start, "after_triangles": workshop.triangles(objs), **optical_report})

    bpy.context.preferences.filepaths.save_version = 0
    output_blend = folder / "Refined.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend), compress=True)
    workshop.select_parts(objs)
    output_glb = folder / "Refined.glb"
    bpy.ops.export_scene.gltf(filepath=str(output_glb), export_format="GLB", use_selection=True, export_apply=True)
    details.update({
        "vehicle": slug, "input_sha256": copies, "output_triangles": workshop.triangles(objs),
        "revised_dimensions": body_dimensions(objs, slug, True), "runs": runs,
        "glb_sha256": workshop.digest(output_glb), "blend_sha256": workshop.digest(output_blend),
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "stock_motion": "The preserved source files retain the original pivot-local parts. The revised body is assembled vehicle-space geometry.",
        "wheel_pivots_blender_m": (
            [[-1.390,-.742,.313],[-1.390,.742,.313],[1.350,-.742,.313],[1.350,.742,.313]]
            if slug == "ertiga-tour-m" else [[-1.2175,-.720,.289],[-1.2175,.720,.289],[1.2175,-.715,.289],[1.2175,.715,.289]]
        ),
    })
    (folder / "report.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
    if render:
        capture(slug, baseline, folder / "before")
        capture(slug, output_blend, folder / "after")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=DATA)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--shot", choices=("front","side","rear"))
    parser.add_argument("--state", choices=("before","after"))
    opts = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in DATA:
        if opts.model not in (model, None):
            continue
        if opts.render_only:
            views = (opts.shot,) if opts.shot else ("front","side","rear")
            if opts.state in (None,"before"):
                capture(model, HERE/model/"baseline/Workshop.blend", HERE/model/"before", views)
            if opts.state in (None,"after"):
                capture(model, HERE/model/"Refined.blend", HERE/model/"after", views)
        else:
            build(model, opts.render)
