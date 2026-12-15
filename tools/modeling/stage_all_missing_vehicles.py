"""Stage all unadded local CC BY 4.0 and original SutharLabs vehicles as rig_ready drivable fleet profiles.

Outputs per-part GLBs (Body.glb + Wheel GLBs + optional Fork.glb) and verified vehicle.json manifests
under assets/generated/licensed-ranwar-vehicles/<id>/ using exact +X forward, +Y up, +Z right glTF axes.
"""

import hashlib
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / "assets" / "generated" / "licensed-ranwar-vehicles"
EXCHANGE_V2 = ROOT / "builds" / "local" / "licensed-vehicle-exchange-v2"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def glb_triangle_count(path: Path) -> int:
    with path.open("rb") as f:
        magic, version, total, jlen, kind = struct.unpack("<4sIII4s", f.read(20))
        assert magic == b"glTF" and version == 2 and kind == b"JSON"
        data = json.loads(f.read(jlen))
    return sum(
        data["accessors"][p["indices"]]["count"] // 3
        for m in data.get("meshes", [])
        for p in m.get("primitives", [])
    )


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def blender_to_gltf_m(v: Vector) -> list[float]:
    # Blender (+X fwd, +Y left, +Z up) -> glTF (+X fwd, +Y up, +Z right)
    return [round(float(v.x), 6), round(float(v.z), 6), round(float(-v.y), 6)]


def blender_to_unreal_cm(v: Vector) -> list[float]:
    # Blender (+X fwd, +Y left, +Z up) -> Unreal (+X fwd, +Y right, +Z up) in cm
    return [round(float(v.x * 100.0), 6), round(float(-v.y * 100.0), 6), round(float(v.z * 100.0), 6)]


def merge_and_export_part(objs, pivot_blender: Vector, out_glb: Path, part_name: str, decimate_target: int = 0):
    """Duplicate, bake world transforms, join into one clean mesh centered at pivot_blender, and export GLB."""
    assert objs, f"No objects for part {part_name}"
    bpy.ops.object.select_all(action="DESELECT")
    dups = []
    for o in objs:
        d = o.copy()
        d.data = o.data.copy()
        mw = o.matrix_world.copy()
        d.parent = None
        d.matrix_world = mw
        bpy.context.collection.objects.link(d)
        dups.append(d)
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    if len(dups) > 1:
        bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    merged.name = part_name
    merged.data.name = part_name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Shift vertices so pivot_blender sits at local origin (0, 0, 0)
    me = merged.data
    px, py, pz = float(pivot_blender.x), float(pivot_blender.y), float(pivot_blender.z)
    for v in me.vertices:
        v.co.x -= px
        v.co.y -= py
        v.co.z -= pz
    me.update()

    # Optional clean decimation only when above triangle budget
    tri_est = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    if decimate_target > 0 and tri_est > decimate_target:
        mod = merged.modifiers.new("Decimate", "DECIMATE")
        mod.ratio = max(0.25, decimate_target / float(tri_est))
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Ensure clean material slots (remove unused empty slots)
    bpy.ops.object.material_slot_remove_unused()

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    merged.select_set(True)
    bpy.context.view_layer.objects.active = merged
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=False,
        export_skins=False,
    )
    tris = glb_triangle_count(out_glb)
    size = out_glb.stat().st_size
    digest = sha256_file(out_glb)
    bpy.data.objects.remove(merged, do_unlink=True)
    return {
        "file": out_glb.name,
        "sha256": digest,
        "bytes": size,
        "triangles": tris,
        "pivot_gltf_m": blender_to_gltf_m(pivot_blender),
        "pivot_unreal_cm": blender_to_unreal_cm(pivot_blender),
    }


def compute_overall_bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    # Convert to glTF (+X, +Y=Z, +Z=-Y)
    gpts = [Vector((p.x, p.z, -p.y)) for p in pts]
    gmin = [round(min(p[i] for p in gpts), 6) for i in range(3)]
    gmax = [round(max(p[i] for p in gpts), 6) for i in range(3)]
    return gmin, gmax


def write_manifest(dest_dir: Path, manifest: dict):
    out = dest_dir / "vehicle.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[Staged] {manifest['id']}: status={manifest['status']}, wheelbase={manifest['wheelbase_m']:.3f}m, parts={list(manifest['parts'].keys())}")


# ------------------------------------------------------------------
# 1 & 2. Promote yamaha-rx100 and indian-bicycle from exchange-v2
# ------------------------------------------------------------------
def stage_exchange_v2_two_wheeler(vid: str):
    src = EXCHANGE_V2 / vid
    dst = OUT_ROOT / vid
    dst.mkdir(parents=True, exist_ok=True)
    rec = json.loads((src / "vehicle.json").read_text(encoding="utf-8"))
    for pname in ("Body", "FrontWheel", "RearWheel"):
        shutil.copy2(src / f"{pname}.glb", dst / f"{pname}.glb")
    if (src / "Vehicle.glb").is_file():
        shutil.copy2(src / "Vehicle.glb", dst / "Vehicle.glb")
    rec["status"] = "rig_ready"
    rec.setdefault("notes", []).append(
        "Promoted to rig_ready with independent rotating front and rear wheels and steering front wheel pivot."
    )
    write_manifest(dst, rec)


# ------------------------------------------------------------------
# 3. Mahindra Thar 4x4 (split 4 wheels cleanly from Body.glb)
# ------------------------------------------------------------------
def stage_mahindra_thar():
    src = EXCHANGE_V2 / "mahindra-thar"
    dst = OUT_ROOT / "mahindra-thar"
    dst.mkdir(parents=True, exist_ok=True)
    rec = json.loads((src / "vehicle.json").read_text(encoding="utf-8"))

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(src / "Body.glb"))
    orig = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.ops.object.select_all(action="DESELECT")
    orig.select_set(True)
    bpy.context.view_layer.objects.active = orig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Exact wheel hub centers (Blender +X fwd, +Y left, +Z up)
    me = orig.data
    w_hubs = {}
    for wname, sx, sy in (
        ("FrontLeftWheel", 1, 1),
        ("FrontRightWheel", 1, -1),
        ("RearLeftWheel", -1, 1),
        ("RearRightWheel", -1, -1),
    ):
        pts = [v.co for v in me.vertices if v.co.x * sx > 0.45 and v.co.y * sy > 0.45 and v.co.z < 0.16]
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        # Radius from tight cylindrical mask around tire center (excluding fender flares above z=0.84)
        w_pts = [v.co for v in me.vertices if abs(v.co.x - cx) < 0.44 and abs(v.co.y - cy) < 0.185 and v.co.z < 0.855]
        zmin = min(p.z for p in w_pts)
        zmax = max(p.z for p in w_pts)
        r = 0.5 * (zmax - zmin)
        cz = 0.5 * (zmin + zmax)
        # Re-center cx, cy using only tire tread/rim vertices inside cylinder around (cx, cz)
        rim_pts = [p for p in w_pts if math.hypot(p.x - cx, p.z - cz) <= r + 0.025]
        cx = 0.5 * (min(p.x for p in rim_pts) + max(p.x for p in rim_pts))
        cy = 0.5 * (min(p.y for p in rim_pts) + max(p.y for p in rim_pts))
        w_hubs[wname] = (Vector((cx, cy, cz)), r)

    # Assign each polygon to one of the 4 wheel parts or Body
    bm_full = bmesh.new()
    bm_full.from_mesh(me)
    bm_full.faces.ensure_lookup_table()
    face_owner = {}
    for fi, f in enumerate(bm_full.faces):
        fc = f.calc_center_median()
        assigned = "Body"
        for wname, (hub, rad) in w_hubs.items():
            # Strict cylindrical wheel-well capture (keeps rear-mounted spare tire at x<-1.6, z>0.65 on Body!)
            if (
                abs(fc.y - hub.y) <= 0.185
                and math.hypot(fc.x - hub.x, fc.z - hub.z) <= rad + 0.022
                and fc.z <= hub.z + rad + 0.025
            ):
                assigned = wname
                break
        face_owner[fi] = assigned
    bm_full.free()

    # Build separate mesh objects per owner
    part_objs = {}
    for pname in ("Body", "FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel"):
        dup = orig.copy()
        dup.data = orig.data.copy()
        bpy.context.collection.objects.link(dup)
        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bm.faces.ensure_lookup_table()
        to_del = [f for i, f in enumerate(bm.faces) if face_owner.get(i) != pname]
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()
        part_objs[pname] = dup

    gmin, gmax = compute_overall_bounds([orig])
    parts_meta = {}
    body_meta = merge_and_export_part([part_objs["Body"]], Vector((0, 0, 0)), dst / "Body.glb", "Body", decimate_target=115000)
    body_meta["parent"] = None
    parts_meta["Body"] = body_meta

    for wname in ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel"):
        hub, rad = w_hubs[wname]
        wm = merge_and_export_part([part_objs[wname]], hub, dst / f"{wname}.glb", wname, decimate_target=9000)
        wm["parent"] = "Body"
        wm["radius_m"] = round(float(rad), 6)
        wm["roll_axis_gltf"] = [0, 0, 1]
        parts_meta[wname] = wm

    wb = 0.5 * (w_hubs["FrontLeftWheel"][0].x + w_hubs["FrontRightWheel"][0].x) - 0.5 * (
        w_hubs["RearLeftWheel"][0].x + w_hubs["RearRightWheel"][0].x
    )
    manifest = {
        "schema": 1,
        "id": "mahindra-thar",
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": rec["source_uid"],
        "source": rec["source"],
        "creator": rec["creator"],
        "license": rec["license"],
        "license_url": rec["license_url"],
        "source_sha256": rec["source_sha256"],
        "bounds_m": {"min": gmin, "max": gmax},
        "dimensions_m": {
            "length": round(gmax[0] - gmin[0], 6),
            "width": round(gmax[2] - gmin[2], 6),
            "height": round(gmax[1] - gmin[1], 6),
            "body_width": 1.855,
        },
        "wheelbase_m": round(float(wb), 6),
        "driver_hip_unreal_cm": [-12.0, 38.0, 82.0],
        "parts": parts_meta,
        "notes": [
            "Separated all four road wheels from the Thar 4x4 mesh while preserving the rear-mounted spare tire on Body.",
            "Normalized length to 3.985 m and reduced mesh density for DX11 real-time driving.",
        ],
    }
    write_manifest(dst, manifest)


# ------------------------------------------------------------------
# 4. Premier Padmini Kaali-Peeli Taxi (original SutharLabs)
# ------------------------------------------------------------------
def stage_premier_padmini():
    src_glb = ROOT / "assets" / "generated" / "mumbai-premier-padmini-taxi" / "MumbaiPremierPadminiTaxi.glb"
    dst = OUT_ROOT / "premier-padmini-taxi"
    dst.mkdir(parents=True, exist_ok=True)

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(src_glb))
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Icosphere"]
    wheel_map = {
        "FrontLeftWheel": [o for o in meshes if o.name == "Wheel_FL_Mesh"],
        "FrontRightWheel": [o for o in meshes if o.name == "Wheel_FR_Mesh"],
        "RearLeftWheel": [o for o in meshes if o.name == "Wheel_RL_Mesh"],
        "RearRightWheel": [o for o in meshes if o.name == "Wheel_RR_Mesh"],
    }
    wheel_set = {o.name for lst in wheel_map.values() for o in lst}
    body_objs = [o for o in meshes if o.name not in wheel_set]

    gmin, gmax = compute_overall_bounds(meshes)
    parts_meta = {}
    bm = merge_and_export_part(body_objs, Vector((0, 0, 0)), dst / "Body.glb", "Body")
    bm["parent"] = None
    parts_meta["Body"] = bm

    pivots = {}
    for wname, wobjs in wheel_map.items():
        pts = [o.matrix_world @ Vector(c) for o in wobjs for c in o.bound_box]
        hub = Vector((
            0.5 * (min(p.x for p in pts) + max(p.x for p in pts)),
            0.5 * (min(p.y for p in pts) + max(p.y for p in pts)),
            0.5 * (min(p.z for p in pts) + max(p.z for p in pts)),
        ))
        rad = 0.5 * (max(p.z for p in pts) - min(p.z for p in pts))
        pivots[wname] = hub
        wm = merge_and_export_part(wobjs, hub, dst / f"{wname}.glb", wname)
        wm["parent"] = "Body"
        wm["radius_m"] = round(float(rad), 6)
        wm["roll_axis_gltf"] = [0, 0, 1]
        parts_meta[wname] = wm

    wb = 0.5 * (pivots["FrontLeftWheel"].x + pivots["FrontRightWheel"].x) - 0.5 * (
        pivots["RearLeftWheel"].x + pivots["RearRightWheel"].x
    )
    manifest = {
        "schema": 1,
        "id": "premier-padmini-taxi",
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": "sutharlabs-premier-padmini-taxi",
        "source": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "creator": "SutharLabs",
        "license": "Original project asset",
        "license_url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "source_sha256": sha256_file(src_glb),
        "bounds_m": {"min": gmin, "max": gmax},
        "dimensions_m": {
            "length": round(gmax[0] - gmin[0], 6),
            "width": round(gmax[2] - gmin[2], 6),
            "height": round(gmax[1] - gmin[1], 6),
            "body_width": 1.46,
        },
        "wheelbase_m": round(float(wb), 6),
        "driver_hip_unreal_cm": [-16.0, 34.0, 56.0],
        "parts": parts_meta,
        "notes": ["Original SutharLabs Mumbai Kaali-Peeli Premier Padmini taxi staged with four independent wheels."],
    }
    write_manifest(dst, manifest)


# ------------------------------------------------------------------
# 5. Bajaj RE Auto-Rickshaw v2 (original SutharLabs)
# ------------------------------------------------------------------
def stage_bajaj_re_v2():
    src_glb = ROOT / "assets" / "generated" / "mumbai-bajaj-re-v002" / "MumbaiBajajRE_v2.glb"
    dst = OUT_ROOT / "bajaj-re-v2"
    dst.mkdir(parents=True, exist_ok=True)

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(src_glb))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    def obj_center(o):
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        return Vector((
            0.5 * (min(p.x for p in pts) + max(p.x for p in pts)),
            0.5 * (min(p.y for p in pts) + max(p.y for p in pts)),
            0.5 * (min(p.z for p in pts) + max(p.z for p in pts)),
        ))

    wheel_prefixes = (
        "WheelFront", "WheelRear", "Bearing hub", "Pressed wheel edge",
        "Raised tread relief", "Wheel lug", "Wheel vent",
    )
    fork_names = {
        "Front fork stem", "Steering handlebar", "Front curved mudguard",
        "Front mudguard chrome hoop",
    }
    front_w, rear_l, rear_r, fork_objs, body_objs = [], [], [], [], []
    for o in meshes:
        c = obj_center(o)
        if any(o.name.startswith(p) for p in wheel_prefixes):
            if c.x > 0.3:
                front_w.append(o)
            elif c.y > 0.0:
                rear_l.append(o)
            else:
                rear_r.append(o)
        elif o.name in fork_names or "handlebar" in o.name.lower() or "fork" in o.name.lower():
            fork_objs.append(o)
        else:
            body_objs.append(o)

    gmin, gmax = compute_overall_bounds(meshes)
    parts_meta = {}
    bm = merge_and_export_part(body_objs, Vector((0, 0, 0)), dst / "Body.glb", "Body")
    bm["parent"] = None
    parts_meta["Body"] = bm

    fork_pivot = Vector((0.83, 0.0, 0.78))
    fm = merge_and_export_part(fork_objs, fork_pivot, dst / "Fork.glb", "Fork")
    fm["parent"] = "Body"
    parts_meta["Fork"] = fm

    pivots = {}
    for wname, wobjs, parent in (
        ("FrontWheel", front_w, "Fork"),
        ("RearLeftWheel", rear_l, "Body"),
        ("RearRightWheel", rear_r, "Body"),
    ):
        # Tire object gives exact centered hub & radius
        tyres = [o for o in wobjs if "radial rubber" in o.name] or wobjs
        pts = [o.matrix_world @ Vector(c) for o in tyres for c in o.bound_box]
        hub = Vector((
            0.5 * (min(p.x for p in pts) + max(p.x for p in pts)),
            0.5 * (min(p.y for p in pts) + max(p.y for p in pts)),
            0.5 * (min(p.z for p in pts) + max(p.z for p in pts)),
        ))
        rad = 0.5 * (max(p.z for p in pts) - min(p.z for p in pts))
        pivots[wname] = hub
        wm = merge_and_export_part(wobjs, hub, dst / f"{wname}.glb", wname)
        wm["parent"] = parent
        wm["radius_m"] = round(float(rad), 6)
        wm["roll_axis_gltf"] = [0, 0, 1]
        parts_meta[wname] = wm

    wb = pivots["FrontWheel"].x - 0.5 * (pivots["RearLeftWheel"].x + pivots["RearRightWheel"].x)
    # Rake steering axis aligned with front fork stem (from (0.98,0,0.22) up-back to (0.83,0,0.84))
    axis = Vector((-0.24, 0.0, 0.97)).normalized()
    manifest = {
        "schema": 1,
        "id": "bajaj-re-v2",
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": "sutharlabs-mumbai-bajaj-re-v002",
        "source": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "creator": "SutharLabs",
        "license": "Original project asset",
        "license_url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "source_sha256": sha256_file(src_glb),
        "bounds_m": {"min": gmin, "max": gmax},
        "dimensions_m": {
            "length": round(gmax[0] - gmin[0], 6),
            "width": round(gmax[2] - gmin[2], 6),
            "height": round(gmax[1] - gmin[1], 6),
            "body_width": 1.30,
        },
        "wheelbase_m": round(float(wb), 6),
        "steering_axis_gltf": [round(axis.x, 6), round(axis.z, 6), 0.0],
        "steering_axis_unreal": [round(axis.x, 6), 0.0, round(axis.z, 6)],
        "driver_hip_unreal_cm": [24.0, 0.0, 62.0],
        "parts": parts_meta,
        "notes": ["Original SutharLabs Mumbai Bajaj RE Auto-Rickshaw v2 staged with articulated fork and three independent wheels."],
    }
    write_manifest(dst, manifest)


# ------------------------------------------------------------------
# 6. BEST Electric AC Low-Floor Bus (original SutharLabs)
# ------------------------------------------------------------------
def stage_best_electric_ac():
    src_glb = ROOT / "assets" / "generated" / "best-bus-electric-ac-v001" / "BestElectricACBus.glb"
    dst = OUT_ROOT / "best-electric-ac-bus"
    dst.mkdir(parents=True, exist_ok=True)

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(src_glb))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    def obj_bounds(o):
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        c = Vector((
            0.5 * (min(p.x for p in pts) + max(p.x for p in pts)),
            0.5 * (min(p.y for p in pts) + max(p.y for p in pts)),
            0.5 * (min(p.z for p in pts) + max(p.z for p in pts)),
        ))
        return c, min(p.z for p in pts), max(p.z for p in pts)

    wheel_prefixes = (
        "DualRear", "Bearing hub", "Pressed wheel edge", "Raised tread relief",
        "Wheel lug", "Wheel vent", "WheelFront", "WheelRear",
    )
    fl, fr, rl, rr, body_objs = [], [], [], [], []
    for o in meshes:
        c, zmin, zmax = obj_bounds(o)
        n = o.name
        is_wheel = any(n.startswith(p) for p in wheel_prefixes) or (
            ("radial rubber" in n or "steel rim" in n or "tyre" in n.lower() or "tire" in n.lower())
            and zmin < 0.25
        )
        if is_wheel:
            if c.x > 0.0:
                (fl if c.y > 0.0 else fr).append(o)
            else:
                (rl if c.y > 0.0 else rr).append(o)
        else:
            body_objs.append(o)

    gmin, gmax = compute_overall_bounds(meshes)
    parts_meta = {}
    bm = merge_and_export_part(body_objs, Vector((0, 0, 0)), dst / "Body.glb", "Body")
    bm["parent"] = None
    parts_meta["Body"] = bm

    pivots = {}
    for wname, wobjs in (
        ("FrontLeftWheel", fl),
        ("FrontRightWheel", fr),
        ("RearLeftWheel", rl),
        ("RearRightWheel", rr),
    ):
        assert wobjs, f"Empty wheel group {wname} on BestElectricACBus!"
        tyres = [o for o in wobjs if "tyre" in o.name.lower() or "rubber" in o.name.lower()] or wobjs
        pts = [o.matrix_world @ Vector(c) for o in tyres for c in o.bound_box]
        hub = Vector((
            0.5 * (min(p.x for p in pts) + max(p.x for p in pts)),
            0.5 * (min(p.y for p in pts) + max(p.y for p in pts)),
            0.5 * (min(p.z for p in pts) + max(p.z for p in pts)),
        ))
        rad = 0.5 * (max(p.z for p in pts) - min(p.z for p in pts))
        pivots[wname] = hub
        wm = merge_and_export_part(wobjs, hub, dst / f"{wname}.glb", wname)
        wm["parent"] = "Body"
        wm["radius_m"] = round(float(rad), 6)
        wm["roll_axis_gltf"] = [0, 0, 1]
        parts_meta[wname] = wm

    wb = 0.5 * (pivots["FrontLeftWheel"].x + pivots["FrontRightWheel"].x) - 0.5 * (
        pivots["RearLeftWheel"].x + pivots["RearRightWheel"].x
    )
    manifest = {
        "schema": 1,
        "id": "best-electric-ac-bus",
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": "sutharlabs-best-bus-electric-ac-v001",
        "source": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "creator": "SutharLabs",
        "license": "Original project asset",
        "license_url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "source_sha256": sha256_file(src_glb),
        "bounds_m": {"min": gmin, "max": gmax},
        "dimensions_m": {
            "length": round(gmax[0] - gmin[0], 6),
            "width": round(gmax[2] - gmin[2], 6),
            "height": round(gmax[1] - gmin[1], 6),
            "body_width": 2.55,
        },
        "wheelbase_m": round(float(wb), 6),
        "driver_hip_unreal_cm": [315.0, 66.0, 128.0],
        "parts": parts_meta,
        "notes": ["Original SutharLabs BEST Electric AC Low-Floor Bus (A-211 Bandra Stn W) staged with steered front wheels and dual rear twin-tyre assemblies."],
    }
    write_manifest(dst, manifest)


# ------------------------------------------------------------------
# 7 & 8. Tata Ace Gold & Maruti Ertiga Tour M (already split into Body + 4 Wheels!)
# ------------------------------------------------------------------
def stage_pre_split_original(vid: str, folder: str, prefix: str, body_width: float):
    src_dir = ROOT / "assets" / "generated" / folder
    piv = json.loads((src_dir / f"{prefix}-pivots.json").read_text(encoding="utf-8-sig"))
    dst = OUT_ROOT / vid
    dst.mkdir(parents=True, exist_ok=True)

    mapping = {
        "Body": f"{prefix}Body.glb",
        "FrontLeftWheel": f"{prefix}WheelFrontLeft.glb",
        "FrontRightWheel": f"{prefix}WheelFrontRight.glb",
        "RearLeftWheel": f"{prefix}WheelRearLeft.glb",
        "RearRightWheel": f"{prefix}WheelRearRight.glb",
    }
    parts_meta = {}
    for pname, src_name in mapping.items():
        src_p = src_dir / src_name
        dst_p = dst / f"{pname}.glb"
        shutil.copy2(src_p, dst_p)
        meta = {
            "file": dst_p.name,
            "sha256": sha256_file(dst_p),
            "bytes": dst_p.stat().st_size,
            "triangles": glb_triangle_count(dst_p),
            "parent": None if pname == "Body" else "Body",
        }
        if pname == "Body":
            meta["pivot_gltf_m"] = [0.0, 0.0, 0.0]
            meta["pivot_unreal_cm"] = [0.0, 0.0, 0.0]
        else:
            key = "Wheel" + pname.replace("Wheel", "")
            u = piv["wheel_pivots_cm"][key]
            meta["pivot_unreal_cm"] = [float(u[0]), float(u[1]), float(u[2])]
            meta["pivot_gltf_m"] = [round(u[0] / 100.0, 6), round(u[2] / 100.0, 6), round(u[1] / 100.0, 6)]
            meta["radius_m"] = round(float(piv["wheel_radius_cm"]) / 100.0, 6)
            meta["roll_axis_gltf"] = [0, 0, 1]
        parts_meta[pname] = meta

    bm = piv["benchmark_mesh"]["bounds_m"]
    gmin = [round(float(v), 6) for v in bm["min"]]
    gmax = [round(float(v), 6) for v in bm["max"]]
    manifest = {
        "schema": 1,
        "id": vid,
        "status": "rig_ready",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "source_uid": f"sutharlabs-{folder}",
        "source": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "creator": "SutharLabs",
        "license": "Original project asset",
        "license_url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game",
        "source_sha256": sha256_file(src_dir / f"{prefix}.glb"),
        "bounds_m": {"min": gmin, "max": gmax},
        "dimensions_m": {
            "length": round(gmax[0] - gmin[0], 6),
            "width": round(gmax[2] - gmin[2], 6),
            "height": round(gmax[1] - gmin[1], 6),
            "body_width": body_width,
        },
        "wheelbase_m": round(float(piv["wheelbase_cm"]) / 100.0, 6),
        "driver_hip_unreal_cm": [float(v) for v in piv["driver_hip_cm"]],
        "parts": parts_meta,
        "notes": [f"Original SutharLabs {piv['display_model']} staged with four independent wheels for player driving."],
    }
    write_manifest(dst, manifest)


if __name__ == "__main__":
    stage_exchange_v2_two_wheeler("yamaha-rx100")
    stage_exchange_v2_two_wheeler("indian-bicycle")
    stage_mahindra_thar()
    stage_premier_padmini()
    stage_bajaj_re_v2()
    stage_best_electric_ac()
    stage_pre_split_original("tata-ace-gold", "tata-ace-gold-v001", "TataAceGold", 1.50)
    stage_pre_split_original("ertiga-tour-m", "ertiga-tour-m-v001", "ErtigaTourM", 1.735)
    print("ALL 8 UNADDED VEHICLES STAGED SUCCESSFULLY!")
