"""Render review views of the surveyed Ranwar mural walls in the pinned L5 scene.

Run from this folder:
  & $blender -b --factory-startup --python-exit-code 1 --python render_mural_sites.py -- OUT_DIR [--sites id ...] [--samples 32]

For each site in ranwar_mural_sites.json this writes `<id>_street.png` from the
registry camera (eye height of a pedestrian) and `<id>_elevation.png`, a straight-on
orthographic view of the whole canvas for side-by-side comparison with photographs.
Generated facade details on the canvas are removed exactly as the game exporter does.
"""

import argparse
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
import numpy as np

LAYERS = Path(__file__).resolve().parent
sys.path.insert(0, str(LAYERS))

import ranwar_mural_sites as sites  # noqa: E402


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--sites", nargs="*", default=[])
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--radius", type=float, default=140.0)
    return parser.parse_args(argv)


def strip_canvas_details():
    """Delete generated L2 facade faces on each canvas, mirroring the exporter's facade mask."""
    removed = 0
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or not obj.name.startswith("L2_") or obj.get("mural_site"):
            continue
        mesh = obj.data
        if not len(mesh.polygons):
            continue
        mw = obj.matrix_world
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        doomed = []
        for face in bm.faces:
            points = [mw @ v.co for v in face.verts]
            xz = np.asarray([[(p.x, -p.y) for p in points]], dtype=float)
            heights = np.asarray([[p.z for p in points]], dtype=float)
            if sites.facade_mask(xz, heights)[0]:
                doomed.append(face)
        if doomed:
            bmesh.ops.delete(bm, geom=doomed, context="FACES")
            bm.to_mesh(mesh)
            removed += len(doomed)
        bm.free()
    return removed


def world(scene):
    world = bpy.data.worlds.new("MuralReviewSky")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(52.0)
    sky.sun_rotation = math.radians(118.0)
    sky.air_density = 0.9
    sky.sun_disc = False
    background.inputs["Strength"].default_value = 0.32
    # The photographs are warm, sunlit Mumbai afternoons; a neutral-warm sky keeps blue skylight from greying the walls.
    warm = nodes.new("ShaderNodeMix")
    warm.data_type = "RGBA"
    warm.blend_type = "MULTIPLY"
    warm.inputs[0].default_value = 1.0
    warm.inputs[7].default_value = (1.0, 0.9, 0.78, 1.0)
    links.new(sky.outputs["Color"], warm.inputs[6])
    links.new(warm.outputs[2], background.inputs["Color"])
    links.new(background.outputs["Background"], out.inputs["Surface"])
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.35
    lamp = bpy.data.lights.new("MuralReviewSun", "SUN")
    lamp.energy = 4.6
    lamp.color = (1.0, 0.95, 0.87)
    lamp.angle = math.radians(0.6)
    sun = bpy.data.objects.new("MuralReviewSun", lamp)
    scene.collection.objects.link(sun)
    return sun


def aim_sun(sun, site, faces):
    """Light the photographed face the way the reference photos were lit: sun in front, high and to one side."""
    spec = site.get("sun", {})
    face = faces[spec.get("face", 0)]
    elevation = math.radians(spec.get("elevation", 50.0))
    offset = math.radians(spec.get("azimuth_offset", 30.0))
    n = Vector((face.normal[0], -face.normal[1], 0.0))
    t = Vector((face.tangent[0], -face.tangent[1], 0.0))
    to_sun = (n * math.cos(offset) + t * math.sin(offset)) * math.cos(elevation) + Vector((0, 0, math.sin(elevation)))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()


def isolate(eye, radius):
    """Hide distant objects so each review render stays fast on the laptop CPU."""
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
        hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
        nearest = Vector((min(max(eye.x, lo.x), hi.x), min(max(eye.y, lo.y), hi.y), min(max(eye.z, lo.z), hi.z)))
        hidden = obj.get("_review_hidden", obj.hide_render)
        obj["_review_hidden"] = hidden
        obj.hide_render = hidden or (nearest - eye).length > radius


def main():
    args = arguments()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(LAYERS / "out" / "ranwar-L5.blend"))
    scene = bpy.context.scene
    data = sites.load_registry()
    collection = bpy.data.collections.new("Ranwar Mural Review")
    scene.collection.children.link(collection)
    built = sites.build(collection, sites.load_scene(), data)
    print(f"[MuralReview] built {len(built)} objects; stripped {strip_canvas_details()} facade faces", flush=True)
    for obj in bpy.data.objects:
        if any(key in obj.name.lower() for key in ("collision", "collider", "keepout")):
            obj.hide_render = True

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
    scene.render.image_settings.file_format = "PNG"
    sun = world(scene)
    camera_data = bpy.data.cameras.new("MuralReviewCam")
    camera = bpy.data.objects.new("MuralReviewCam", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.clip_start = 0.05
    camera_data.clip_end = 1500.0

    for site in data["sites"]:
        if args.sites and site["id"] not in args.sites:
            continue
        if site.get("context_of"):
            continue
        faces = sites.resolve_faces(site, sites.load_scene())
        aim_sun(sun, site, faces)
        bottom, top = site["canvas"]["bottom"], site["canvas"]["top"]
        views = site.get("cameras") or ([dict(site["camera"], name="street")] if site.get("camera") else [])
        for view in views:
            if "face" in view:
                face = faces[view["face"]]
                ex, ez = face.point(view["eye"][0], view["eye"][1])
                ax, az = face.point(view["aim"][0], view["aim"][1])
                view = dict(view, eye=[ex, ez, view["eye"][2]], aim=[ax, az, view["aim"][2]])
            camera_data.type = "PERSP"
            camera_data.clip_start = 0.05
            camera_data.lens_unit = "FOV"
            camera_data.angle_x = math.radians(view.get("fov", 70.0))
            width, height = view.get("res", (args.width, args.height))
            scene.render.resolution_x, scene.render.resolution_y = width, height
            eye = Vector((view["eye"][0], -view["eye"][1], view["eye"][2]))
            aim = Vector((view["aim"][0], -view["aim"][1], view["aim"][2]))
            camera.location = eye
            camera.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
            isolate(eye, args.radius)
            scene.render.filepath = str(out / f"{site['id']}_{view['name']}.png")
            bpy.ops.render.render(write_still=True)
        # Straight-on elevation of each canvas face.
        scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
        for index, face in enumerate(faces):
            mid = (face.span[0] + face.span[1]) / 2
            x, z = face.point(mid, 7.5)
            eye = Vector((x, -z, (bottom + top) / 2))
            target_x, target_z = face.point(mid, 0.0)
            aim = Vector((target_x, -target_z, (bottom + top) / 2))
            camera_data.type = "ORTHO"
            camera_data.clip_start = 7.5 - 1.6
            width = face.painted_length + 0.6
            height = top - bottom + 0.6
            aspect = args.width / args.height
            camera_data.ortho_scale = max(width, height * aspect)
            camera.location = eye
            camera.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
            isolate(eye, 40.0)
            scene.render.filepath = str(out / f"{site['id']}_elevation_{index}.png")
            bpy.ops.render.render(write_still=True)
        print(f"[MuralReview] rendered {site['id']}", flush=True)


main()
