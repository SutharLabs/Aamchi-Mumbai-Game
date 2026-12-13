"""Standalone Cycles Studio Reviewer for Downloaded Poly Haven CC0-1.0 Mumbai Models.

Imports each CC0 glTF from `assets/thirdparty_cc0/polyhaven/manifest.json`, measures its real-world
bounding box `(W x D x H in metres)` and triangle count, renders an 85mm studio 3/4 hero frame,
and stitches a clean 5x3 review contact sheet (`cc0_standalone_review_sheet.png`) + `audit.json`
so dual xhigh review agents can approve or reject EVERY standalone model before game integration!
"""

import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "assets/thirdparty_cc0/polyhaven"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mumbai_3d_workshop import make_pbr_material


def setup_studio(res=(420, 340), samples=24):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("_CC0World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    bg_n = nt.nodes.new("ShaderNodeBackground")
    sky_n = nt.nodes.new("ShaderNodeTexSky")
    sky_n.sky_type = "MULTIPLE_SCATTERING"
    sky_n.sun_elevation = math.radians(38.0)
    sky_n.sun_rotation = math.radians(48.0)
    bg_n.inputs["Strength"].default_value = 0.28
    nt.links.new(sky_n.outputs["Color"], bg_n.inputs["Color"])
    nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.80

    cam_d = bpy.data.cameras.new("_CC0Cam")
    cam_d.lens = 72.0
    cam_d.clip_end = 500.0
    cam = bpy.data.objects.new("_CC0Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, -0.002))
    floor = bpy.context.active_object
    floor.name = "_CC0Floor"
    floor.data.materials.append(make_pbr_material("_CC0FloorMat", "#55585C", roughness=0.92))
    return scene, cam, floor


def main():
    manifest = json.loads((CACHE_DIR / "manifest.json").read_text(encoding="utf-8"))
    models = list(manifest["models"].items())
    rw, rh = 420, 340
    cols = 5
    rows = (len(models) + cols - 1) // cols
    grid = np.full((rows * rh, cols * rw, 4), 0.10, dtype=np.float32)
    grid[:, :, 3] = 1.0
    audit = {}

    for idx, (mid, info) in enumerate(models):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene, cam, floor = setup_studio((rw, rh), samples=24)
        bpy.ops.import_scene.gltf(filepath=info["gltf"])
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o is not floor]
        pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
        tris = 0
        for o in meshes:
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        span = hi - lo
        center = 0.5 * (lo + hi)
        radius = max(span.length * 0.5, 0.08)
        floor.location = (center.x, center.y, lo.z - 0.002)

        az, el = math.radians(36.0), math.radians(20.0)
        d = radius * 4.2
        eye = center + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
        cam.location = eye
        cam.rotation_euler = (center - eye).to_track_quat("-Z", "Y").to_euler()
        vp = CACHE_DIR / f"_tile_{mid}.png"
        scene.render.filepath = str(vp)
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(str(vp), check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
        c = idx % cols
        r_top = rows - 1 - (idx // cols)
        grid[r_top * rh:(r_top + 1) * rh, c * rw:(c + 1) * rw, :] = px
        bpy.data.images.remove(img)
        vp.unlink(missing_ok=True)

        audit[mid] = {
            "index": idx + 1,
            "grid_pos": f"row {idx // cols + 1}, col {c + 1}",
            "triangles": tris,
            "size_m": [round(span.x, 3), round(span.y, 3), round(span.z, 3)],
            "purpose": info["purpose"],
            "license": "CC0-1.0",
        }
        print(f"[CC0Audit] #{idx+1:02d} {mid:24s} tris={tris:7d} size={audit[mid]['size_m']}", flush=True)

    # Subtle 2px dividers
    for c in range(1, cols):
        grid[:, c * rw - 1:c * rw + 1, :3] = 0.03
    for r in range(1, rows):
        grid[r * rh - 1:r * rh + 1, :, :3] = 0.03

    out_png = CACHE_DIR / "cc0_standalone_review_sheet.png"
    out_img = bpy.data.images.new("_CC0Sheet", width=cols * rw, height=rows * rh, alpha=False)
    out_img.pixels.foreach_set(grid.ravel())
    out_img.filepath_raw = str(out_png)
    out_img.file_format = "PNG"
    out_img.save()
    (CACHE_DIR / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"[CC0Audit] Saved 5x3 standalone review sheet -> {out_png}", flush=True)


if __name__ == "__main__":
    main()
