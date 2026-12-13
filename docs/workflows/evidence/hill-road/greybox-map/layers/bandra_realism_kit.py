"""Reusable Bandra West architectural realism kits for ranwar_v1.

Driven by data-only building profiles (bandra_building_profile.json):
  1. Per-building real-life Bandra plaster palette assignment (reusing shared PBR textures)
  2. Reusable overhanging hipped Mangalore clay-tile roof generator
  3. Reusable facade-trim kits (shopfront corrugated awnings + painted fascia,
     floor-level cornice/chajja ledges, weathered base plinths)
  4. Reusable compound & lot-edge canopy trees (instantiating ranwar_v1_trees templates)

All additive meshes are visual-only (bandra_section = 'architecture' / 'near' / 'vegetation')
and clipped strictly clear of driving carriageways and gameplay access clearances.
"""

import json
import math
from pathlib import Path
import random
import re

import bmesh
import bpy
from mathutils import Vector
import numpy as np

from common import pbr
from ranwar_mural_sites import reserved_wall
from ranwar_v1_trees import edge_distance, plant_tree, points_in_ring


PROFILE_PATH = Path(__file__).with_name("bandra_building_profile.json")
PROTECTED_WAYS = {357472313, 360291657, 511064344, 1227731049, 255362025, 1019698315}
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")

# Additional weathered Bandra plaster materials cloned from mat_L2_wall_cream (zero extra texture memory)
EXTRA_WALL_TINTS = {
    "mat_L2_wall_terracotta": (0.76, 0.42, 0.32, 1.0),
    "mat_L2_wall_warm_sand":  (0.84, 0.76, 0.64, 1.0),
    "mat_L2_wall_mustard":    (0.86, 0.68, 0.24, 1.0),
}


def load_profiles():
    if not PROFILE_PATH.is_file():
        return {}
    return json.loads(PROFILE_PATH.read_text(encoding="utf-8")).get("buildings", {})


def clone_tinted_wall(name, base_mat, rgba):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = base_mat.copy()
    mat.name = name
    if mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type == "MIX" and node.blend_type == "MULTIPLY" and len(node.inputs) > 7:
                node.inputs[7].default_value = rgba
                break
    mat.diffuse_color = rgba
    return mat


def ensure_kit_materials():
    base_wall = bpy.data.materials.get("mat_L2_wall_cream") or bpy.data.materials.get("mat_L2_wall_off_white")
    if base_wall is not None:
        for name, rgba in EXTRA_WALL_TINTS.items():
            clone_tinted_wall(name, base_wall, rgba)

    mats = {
        "roof_clay": bpy.data.materials.get("mat_L2_roof_clay")
            or pbr("V1_mat_bandra_roof_clay", (0.68, 0.27, 0.17), 0.88),
        "ridge_clay": pbr("V1_mat_bandra_ridge_clay", (0.52, 0.19, 0.12), 0.86),
        "eave_wood": pbr("V1_mat_bandra_eave_wood", (0.28, 0.18, 0.12), 0.82),
        "cornice": pbr("V1_mat_bandra_cornice_cream", (0.86, 0.81, 0.71), 0.88),
        "plinth": pbr("V1_mat_bandra_plinth_dark", (0.68, 0.64, 0.58), 0.88),
        "awning_tin": pbr("V1_mat_bandra_awning_tin", (0.48, 0.52, 0.55), 0.58, metal=0.35),
        "awning_terracotta": pbr("V1_mat_bandra_awning_terracotta", (0.58, 0.26, 0.19), 0.76),
        "fascia_teal": pbr("V1_mat_bandra_fascia_teal", (0.12, 0.44, 0.48), 0.74),
        "fascia_maroon": pbr("V1_mat_bandra_fascia_maroon", (0.54, 0.14, 0.16), 0.76),
        "fascia_ochre": pbr("V1_mat_bandra_fascia_ochre", (0.78, 0.54, 0.14), 0.78),
        "fascia_blue": pbr("V1_mat_bandra_fascia_blue", (0.14, 0.28, 0.56), 0.74),
        "window_glass": pbr("V1_mat_bandra_win_glass", (0.14, 0.19, 0.23), 0.25),
        "window_frame": pbr("V1_mat_bandra_win_frame", (0.24, 0.18, 0.13), 0.72),
        "shutter_metal": pbr("V1_mat_bandra_shutter", (0.42, 0.45, 0.48), 0.62, metal=0.28),
        "compound_wall": pbr("V1_mat_bandra_compound_wall", (0.82, 0.75, 0.63), 0.90),
        "compound_band": pbr("V1_mat_bandra_compound_band", (0.64, 0.27, 0.20), 0.88),
        "iron_rail": pbr("V1_mat_bandra_iron_rail", (0.16, 0.17, 0.18), 0.55, metal=0.45),
    }
    return mats


def apply_real_life_palettes(originals, profiles):
    """Assign each procedural building shell its real-life matched Bandra plaster material."""
    recolored = 0
    for obj in originals:
        if obj.type != "MESH" or not SHELL_RE.match(obj.name):
            continue
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        prof = profiles.get(str(way))
        if not prof:
            continue
        target_mat = bpy.data.materials.get(prof["wall_material"])
        if target_mat is None:
            continue
        changed = False
        for idx, mat in enumerate(obj.data.materials):
            if mat and mat.name.startswith("mat_L2_wall_"):
                obj.data.materials[idx] = target_mat
                changed = True
        if changed:
            recolored += 1
    return recolored


def add_quad_uv(bm, uv_layer, coords, mat_idx, u_scale=0.35, v_scale=0.35):
    verts = [bm.verts.new(Vector(p)) for p in coords]
    try:
        face = bm.faces.new(verts)
    except ValueError:
        return None
    face.material_index = mat_idx
    p0 = Vector(coords[0])
    e1 = Vector(coords[1]) - p0
    e2 = Vector(coords[3]) - p0
    l1 = max(e1.length, 1e-4)
    l2 = max(e2.length, 1e-4)
    u_dir = e1 / l1
    v_dir = e2 / l2
    for loop in face.loops:
        d = loop.vert.co - p0
        loop[uv_layer].uv = (d.dot(u_dir) * u_scale, d.dot(v_dir) * v_scale)
    return face


def add_tri_uv(bm, uv_layer, coords, mat_idx, u_scale=0.35, v_scale=0.35):
    verts = [bm.verts.new(Vector(p)) for p in coords]
    try:
        face = bm.faces.new(verts)
    except ValueError:
        return None
    face.material_index = mat_idx
    p0 = Vector(coords[0])
    e1 = Vector(coords[1]) - p0
    l1 = max(e1.length, 1e-4)
    u_dir = e1 / l1
    normal = e1.cross(Vector(coords[2]) - p0)
    if normal.length < 1e-6:
        return face
    v_dir = normal.normalized().cross(u_dir)
    for loop in face.loops:
        d = loop.vert.co - p0
        loop[uv_layer].uv = (d.dot(u_dir) * u_scale, d.dot(v_dir) * v_scale)
    return face


def add_box(bm, uv_layer, p_a, p_b, n_out, z0, z1, d0, d1, mat_idx):
    """Build a thin architectural ledge/band along wall segment p_a -> p_b in Blender XY."""
    ax, ay = p_a
    bx, by = p_b
    nx, ny = n_out
    a0 = (ax + nx * d0, ay + ny * d0)
    b0 = (bx + nx * d0, by + ny * d0)
    a1 = (ax + nx * d1, ay + ny * d1)
    b1 = (bx + nx * d1, by + ny * d1)
    # Front, top, bottom, left cap, right cap
    add_quad_uv(bm, uv_layer, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad_uv(bm, uv_layer, ((a0[0], a0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad_uv(bm, uv_layer, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0), (a0[0], a0[1], z0)), mat_idx)
    add_quad_uv(bm, uv_layer, ((a0[0], a0[1], z0), (a1[0], a1[1], z0), (a1[0], a1[1], z1), (a0[0], a0[1], z1)), mat_idx)
    add_quad_uv(bm, uv_layer, ((b1[0], b1[1], z0), (b0[0], b0[1], z0), (b0[0], b0[1], z1), (b1[0], b1[1], z1)), mat_idx)


def add_sloped_awning(bm, uv_layer, p_a, p_b, n_out, z_wall, z_front, depth, thick, mat_idx):
    ax, ay = p_a
    bx, by = p_b
    nx, ny = n_out
    a0, b0 = (ax, ay), (bx, by)
    a1, b1 = (ax + nx * depth, ay + ny * depth), (bx + nx * depth, by + ny * depth)
    # Top sloped sheet
    add_quad_uv(bm, uv_layer, ((a0[0], a0[1], z_wall), (b0[0], b0[1], z_wall), (b1[0], b1[1], z_front), (a1[0], a1[1], z_front)), mat_idx, 0.8, 0.8)
    # Underside
    add_quad_uv(bm, uv_layer, ((a1[0], a1[1], z_front - thick), (b1[0], b1[1], z_front - thick), (b0[0], b0[1], z_wall - thick), (a0[0], a0[1], z_wall - thick)), mat_idx, 0.8, 0.8)
    # Front lip
    add_quad_uv(bm, uv_layer, ((a1[0], a1[1], z_front - thick), (b1[0], b1[1], z_front - thick), (b1[0], b1[1], z_front), (a1[0], a1[1], z_front)), mat_idx, 0.8, 0.8)


def oriented_bbox_2d(ring_xy):
    """Return (center_xy, u_axis, v_axis, half_u, half_v) aligned to the longest edge."""
    pts = np.asarray(ring_xy, dtype=float)
    best_len = 0.0
    best_u = np.array((1.0, 0.0))
    for i in range(len(pts)):
        d = pts[(i + 1) % len(pts)] - pts[i]
        l = float(np.linalg.norm(d))
        if l > best_len:
            best_len = l
            best_u = d / l
    best_v = np.array((-best_u[1], best_u[0]))
    pu = pts @ best_u
    pv = pts @ best_v
    cu = 0.5 * (pu.min() + pu.max())
    cv = 0.5 * (pv.min() + pv.max())
    center = best_u * cu + best_v * cv
    return center, best_u, best_v, 0.5 * (pu.max() - pu.min()), 0.5 * (pv.max() - pv.min())


def build_pitched_clay_roofs(originals, scene, profiles, mats, collection):
    """Build reusable overhanging hipped Mangalore clay-tile roofs over flat-roofed target buildings."""
    b_by_way = {str(b["way"]): b for b in scene.get("buildings", [])}
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    built = 0

    for obj in originals:
        if obj.type != "MESH" or not SHELL_RE.match(obj.name):
            continue
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        prof = profiles.get(str(way))
        if not prof or not prof.get("pitched_clay_roof"):
            continue
        # Skip if shell already has clay roof material
        if any(m and m.name == "mat_L2_roof_clay" for m in obj.data.materials):
            continue
        binfo = b_by_way.get(str(way))
        if not binfo or len(binfo.get("fp", [])) < 3:
            continue

        # Read actual eave height from binfo["h"] or shell top Z
        world_zs = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
        if not world_zs:
            continue
        z_top = float(binfo.get("h") or max(world_zs))
        if z_top < 2.2 or z_top > 26.0:
            continue

        # Footprint in Blender XY = (x, -z)
        fp_xy = [(p[0], -p[1]) for p in binfo["fp"]]
        center, u, v, hu, hv = oriented_bbox_2d(fp_xy)
        if hu < 1.8 or hv < 1.8 or hu > 65.0 or hv > 65.0:
            continue
        # Ensure u is always the longer axis
        if hv > hu:
            u, v = v, -u
            hu, hv = hv, hu

        overhang = 0.42
        eu, ev = hu + overhang, hv + overhang
        ridge_h = min(2.65, max(1.15, ev * 0.44))
        ridge_half = max(0.35, eu - ev * 0.72)

        eave_z = z_top - 0.08
        ridge_z = z_top + ridge_h

        def pt(su, sv, z):
            xy = center + u * su + v * sv
            return (float(xy[0]), float(xy[1]), float(z))

        c0 = pt(-eu, -ev, eave_z)
        c1 = pt( eu, -ev, eave_z)
        c2 = pt( eu,  ev, eave_z)
        c3 = pt(-eu,  ev, eave_z)
        r0 = pt(-ridge_half, 0.0, ridge_z)
        r1 = pt( ridge_half, 0.0, ridge_z)

        # 4 hipped clay-tile slopes (mat 0 = roof_clay)
        add_quad_uv(bm, uv, (c0, c1, r1, r0), 0, 0.45, 0.45)
        add_quad_uv(bm, uv, (c2, c3, r0, r1), 0, 0.45, 0.45)
        add_tri_uv(bm, uv, (c1, c2, r1), 0, 0.45, 0.45)
        add_tri_uv(bm, uv, (c3, c0, r0), 0, 0.45, 0.45)

        # Terracotta ridge cap beam (mat 1 = ridge_clay)
        rc0 = pt(-ridge_half - 0.08, -0.14, ridge_z - 0.02)
        rc1 = pt( ridge_half + 0.08, -0.14, ridge_z - 0.02)
        rc2 = pt( ridge_half + 0.08,  0.14, ridge_z - 0.02)
        rc3 = pt(-ridge_half - 0.08,  0.14, ridge_z - 0.02)
        rt0 = pt(-ridge_half - 0.08,  0.0,  ridge_z + 0.14)
        rt1 = pt( ridge_half + 0.08,  0.0,  ridge_z + 0.14)
        add_quad_uv(bm, uv, (rc0, rc1, rt1, rt0), 1, 0.5, 0.5)
        add_quad_uv(bm, uv, (rc2, rc3, rt0, rt1), 1, 0.5, 0.5)

        # Wooden eave fascia skirt (mat 2 = eave_wood)
        for p_a, p_b in ((c0, c1), (c1, c2), (c2, c3), (c3, c0)):
            add_quad_uv(bm, uv, (
                (p_a[0], p_a[1], eave_z - 0.16),
                (p_b[0], p_b[1], eave_z - 0.16),
                p_b,
                p_a,
            ), 2, 0.5, 0.5)

        built += 1

    if built == 0:
        bm.free()
        return [], 0

    mesh = bpy.data.meshes.new("V1_BandraPitchedRoofs")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mats["roof_clay"])
    mesh.materials.append(mats["ridge_clay"])
    mesh.materials.append(mats["eave_wood"])
    roof_obj = bpy.data.objects.new("V1_BandraPitchedRoofs", mesh)
    roof_obj["bandra_section"] = "architecture"
    collection.objects.link(roof_obj)
    return [roof_obj], built


def collect_existing_opening_xy(originals):
    """Collect 2D game-XZ positions of existing L2 window/door/shutter faces to prevent duplicate overlaps."""
    pts = []
    for obj in originals:
        if obj.type != "MESH":
            continue
        n = obj.name.lower()
        if not (obj.get("lod") == 0 or any(k in n for k in ("win", "pane", "shutter", "door", "balc"))):
            continue
        if SHELL_RE.match(obj.name) or obj.name.startswith("V1_Bandra"):
            continue
        mw = obj.matrix_world
        # Sample polygon centers (fast & exact)
        for poly in obj.data.polygons:
            c = mw @ poly.center
            if 0.2 <= c.z <= 28.0:
                pts.append((c.x, -c.y))
    return np.asarray(pts, dtype=float) if pts else np.zeros((0, 2), dtype=float)


def wall_has_existing_openings(existing_xy, a_xz, b_xz, nx_g, nz_g):
    """Return True if an existing L2 window/door/shutter already sits along this wall segment."""
    if len(existing_xy) == 0:
        return False
    ax, az = a_xz
    bx, bz = b_xz
    dx, dz = bx - ax, bz - az
    length = math.hypot(dx, dz)
    if length < 1e-3:
        return False
    tx, tz = dx / length, dz / length
    # Fast bbox pre-filter
    lo_x, hi_x = min(ax, bx) - 1.2, max(ax, bx) + 1.2
    lo_z, hi_z = min(az, bz) - 1.2, max(az, bz) + 1.2
    mask = (existing_xy[:, 0] >= lo_x) & (existing_xy[:, 0] <= hi_x) & (existing_xy[:, 1] >= lo_z) & (existing_xy[:, 1] <= hi_z)
    sub = existing_xy[mask]
    if len(sub) == 0:
        return False
    rx = sub[:, 0] - ax
    rz = sub[:, 1] - az
    along = rx * tx + rz * tz
    out = rx * nx_g + rz * nz_g
    hits = (along >= -0.2) & (along <= length + 0.2) & (out >= -0.55) & (out <= 0.75)
    return bool(np.count_nonzero(hits) >= 2)


def build_reusable_facade_kits(originals, scene, profiles, keep_out, mats, collection):
    """Add modular plinths, floor-level cornice ledges, collision-free window+chajja bays, rolling shutters, and clamped awnings."""
    b_by_way = {str(b["way"]): b for b in scene.get("buildings", [])}
    existing_openings_xy = collect_existing_opening_xy(originals)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Material slot order:
    # 0=plinth, 1=cornice, 2=awning_tin, 3=awning_terracotta,
    # 4=fascia_teal, 5=fascia_maroon, 6=fascia_ochre, 7=fascia_blue,
    # 8=window_glass, 9=window_frame, 10=shutter_metal
    kit_mats = [
        mats["plinth"], mats["cornice"], mats["awning_tin"], mats["awning_terracotta"],
        mats["fascia_teal"], mats["fascia_maroon"], mats["fascia_ochre"], mats["fascia_blue"],
        mats["window_glass"], mats["window_frame"], mats["shutter_metal"],
    ]
    enhanced_buildings = 0
    awnings_added = 0
    window_bays_added = 0
    skipped_dup_walls = 0

    for obj in originals:
        if obj.type != "MESH" or not SHELL_RE.match(obj.name):
            continue
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        prof = profiles.get(str(way))
        if not prof or prof.get("facade_kit") == "none":
            continue
        binfo = b_by_way.get(str(way))
        if not binfo or len(binfo.get("fp", [])) < 3:
            continue

        # Use exact eave height from scene.json (prevents floating cornices on pitched gables!)
        has_pitched = (
            binfo.get("roof") == "pitched"
            or bool(prof.get("pitched_clay_roof"))
            or any(m and m.name == "mat_L2_roof_clay" for m in obj.data.materials)
        )
        world_zs = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
        if not world_zs:
            continue
        eave_z = float(binfo.get("h") or max(world_zs))
        if eave_z < 2.8:
            continue

        fp = binfo["fp"]
        s_area = 0.5 * sum(fp[i][0] * fp[(i + 1) % len(fp)][1] - fp[(i + 1) % len(fp)][0] * fp[i][1] for i in range(len(fp)))
        sign = 1.0 if s_area > 0 else -1.0

        kit = prof["facade_kit"]
        way_int = int(way)
        building_touched = False

        for i in range(len(fp)):
            a_xz = fp[i]
            b_xz = fp[(i + 1) % len(fp)]
            if reserved_wall(a_xz, b_xz):
                continue
            dx, dz = b_xz[0] - a_xz[0], b_xz[1] - a_xz[1]
            length = math.hypot(dx, dz)
            if length < 2.6:
                continue
            tx, tz = dx / length, dz / length
            nx_g, nz_g = sign * tz, -sign * tx
            mx = 0.5 * (a_xz[0] + b_xz[0])
            mz = 0.5 * (a_xz[1] + b_xz[1])
            probe = np.array([[mx + nx_g * 0.65, mz + nz_g * 0.65]])
            if keep_out.mask(probe).item():
                continue

            inset = 0.16
            pa_b = (a_xz[0] + tx * inset, -(a_xz[1] + tz * inset))
            pb_b = (b_xz[0] - tx * inset, -(b_xz[1] - tz * inset))
            n_b = (nx_g, -nz_g)

            # 1. Weathered base plinth band
            add_box(bm, uv, pa_b, pb_b, n_b, 0.0, 0.52, 0.0, 0.055, 0)

            # 2. Floor-level horizontal cornice bands (strictly below eave_z!)
            z_lvl = 3.15
            while z_lvl < eave_z - 0.65:
                add_box(bm, uv, pa_b, pb_b, n_b, z_lvl, z_lvl + 0.14, 0.0, 0.18, 1)
                z_lvl += 3.1
            if not has_pitched:
                add_box(bm, uv, pa_b, pb_b, n_b, eave_z - 0.16, eave_z + 0.06, -0.02, 0.11, 1)

            already_fenestrated = wall_has_existing_openings(existing_openings_xy, a_xz, b_xz, nx_g, nz_g)
            if already_fenestrated:
                skipped_dup_walls += 1

            # 3. Sloped corrugated tin shopfront rain-hood STRICTLY ABOVE the 2.50..3.20m shutter-header signboard
            #    and ONLY on blank walls without native L2 canopies & eave_z >= 4.2m (ZERO roof-through-board clipping!)
            has_awning = False
            if kit == "shopfront_awning" and not already_fenestrated and length >= 4.4 and eave_z >= 4.2:
                probe_far = np.array([[mx + nx_g * 1.15, mz + nz_g * 1.15], [mx + nx_g * 1.85, mz + nz_g * 1.85]])
                if not keep_out.mask(probe_far).any():
                    awn_mat = 2 if (way_int + i) % 3 != 0 else 3
                    add_sloped_awning(bm, uv, pa_b, pb_b, n_b, 3.52, 3.26, 0.68, 0.045, awn_mat)
                    # Add 3D steel canopy support brackets strictly above signboard top (z=3.22..3.26)
                    for end_s in (0.35, length - 0.35):
                        sa = (a_xz[0] + tx * (end_s - 0.025), -(a_xz[1] + tz * (end_s - 0.025)))
                        sb = (a_xz[0] + tx * (end_s + 0.025), -(a_xz[1] + tz * (end_s + 0.025)))
                        add_box(bm, uv, sa, sb, n_b, 3.22, 3.26, 0.0, 0.62, 9)
                    awnings_added += 1
                    has_awning = True

            # 4. Fenestration ONLY on blank walls (prevents duplicate colliding windows!)
            if not already_fenestrated and length >= 2.6 and eave_z >= 3.2:
                usable_w = max(1.4, length - 1.2)
                n_bays = max(1, min(5, int(usable_w // 2.9)))
                w_step = usable_w / n_bays
                # Start on ground floor (z=1.05) if no shop awning, else upper floors (z=3.85)
                fl_z = 3.85 if has_awning else 1.05
                while fl_z + 1.45 < eave_z - 0.25:
                    for b_idx in range(n_bays):
                        c_along = 0.6 + (b_idx + 0.5) * w_step
                        half_w = min(0.56, w_step * 0.30)
                        wa_b = (a_xz[0] + tx * (c_along - half_w), -(a_xz[1] + tz * (c_along - half_w)))
                        wb_b = (a_xz[0] + tx * (c_along + half_w), -(a_xz[1] + tz * (c_along + half_w)))
                        # Frame + dark glass pane + projecting RCC chajja sunshade
                        add_box(bm, uv, wa_b, wb_b, n_b, fl_z, fl_z + 1.26, 0.0, 0.05, 9)
                        wa_in = (a_xz[0] + tx * (c_along - half_w + 0.09), -(a_xz[1] + tz * (c_along - half_w + 0.09)))
                        wb_in = (a_xz[0] + tx * (c_along + half_w - 0.09), -(a_xz[1] + tz * (c_along + half_w - 0.09)))
                        add_box(bm, uv, wa_in, wb_in, n_b, fl_z + 0.10, fl_z + 1.16, 0.04, 0.07, 8)
                        ca_b = (a_xz[0] + tx * (c_along - half_w - 0.14), -(a_xz[1] + tz * (c_along - half_w - 0.14)))
                        cb_b = (a_xz[0] + tx * (c_along + half_w + 0.14), -(a_xz[1] + tz * (c_along + half_w + 0.14)))
                        add_box(bm, uv, ca_b, cb_b, n_b, fl_z + 1.26, fl_z + 1.38, 0.0, 0.30, 1)
                        window_bays_added += 1
                    fl_z += 3.1

            building_touched = True

        if building_touched:
            enhanced_buildings += 1

    print(f"[BandraRealismKit] skipped_duplicate_window_walls={skipped_dup_walls}", flush=True)
    if enhanced_buildings == 0:
        bm.free()
        return [], 0, 0, 0

    mesh = bpy.data.meshes.new("V1_BandraFacadeKits")
    bm.to_mesh(mesh)
    bm.free()
    for m in kit_mats:
        mesh.materials.append(m)
    kit_obj = bpy.data.objects.new("V1_BandraFacadeKits", mesh)
    kit_obj["bandra_section"] = "near"
    collection.objects.link(kit_obj)
    return [kit_obj], enhanced_buildings, awnings_added, window_bays_added


def build_compound_wall_kit(access, keep_out, mats, collection):
    """Build reusable Bandra masonry compound walls, vertical iron picket fencing & pillared gate portals."""
    gate_kinds = {"school_gate", "playground_gate", "garden_gate", "cemetery_gate", "campus_gate"}
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    wall_mats = [mats["compound_wall"], mats["compound_band"], mats["cornice"], mats["iron_rail"], mats["fascia_maroon"]]
    gates_built = 0
    gate_tree_anchors = []

    for ap in access:
        if ap.get("kind") not in gate_kinds:
            continue
        gx, gz = float(ap["x"]), float(ap["z"])
        hdg = math.radians(float(ap.get("heading_deg", 0.0)))
        nx_g, nz_g = math.sin(hdg), math.cos(hdg)
        tx_g, tz_g = nz_g, -nx_g
        half_open = max(2.5, float(ap.get("width", 3.2)) * 0.65 + 0.65)

        any_wing = False
        for side in (-1.0, 1.0):
            pier_s = half_open + 0.25
            wing_end = half_open + 6.4
            p0_g = (gx + side * tx_g * pier_s, gz + side * tz_g * pier_s)
            p1_g = (gx + side * tx_g * wing_end, gz + side * tz_g * wing_end)
            mid_g = (0.5 * (p0_g[0] + p1_g[0]), 0.5 * (p0_g[1] + p1_g[1]))
            if keep_out.mask(np.array([p0_g, mid_g, p1_g])).any():
                continue
            n_b = (nx_g, -nz_g)
            # Gate pier (2.9m tall with terracotta band & cream cap)
            pa = (gx + side * tx_g * (half_open + 0.05), -(gz + side * tz_g * (half_open + 0.05)))
            pb = (gx + side * tx_g * (half_open + 0.62), -(gz + side * tz_g * (half_open + 0.62)))
            if side < 0:
                pa, pb = pb, pa
            add_box(bm, uv, pa, pb, n_b, 0.0, 2.75, -0.28, 0.28, 0)
            add_box(bm, uv, pa, pb, n_b, 1.60, 2.20, -0.30, 0.30, 1)
            add_box(bm, uv, pa, pb, n_b, 2.75, 2.94, -0.34, 0.34, 2)

            # Compound wall wing (1.90m masonry + painted institutional plaque + 0.60m iron picket rail)
            wa = (gx + side * tx_g * (half_open + 0.62), -(gz + side * tz_g * (half_open + 0.62)))
            wb = (gx + side * tx_g * wing_end, -(gz + side * tz_g * wing_end))
            if side < 0:
                wa, wb = wb, wa
            add_box(bm, uv, wa, wb, n_b, 0.0, 1.90, -0.14, 0.14, 0)
            add_box(bm, uv, wa, wb, n_b, 1.35, 1.72, -0.16, 0.16, 1)
            add_box(bm, uv, wa, wb, n_b, 1.90, 2.02, -0.19, 0.19, 2)
            # Painted institutional nameplate plaque on outer wall face
            if ap.get("kind") in {"school_gate", "playground_gate"}:
                add_box(bm, uv, wa, wb, n_b, 0.85, 1.32, 0.14, 0.19, 4)
            # Top horizontal iron rail + vertical iron pickets every 0.45m
            add_box(bm, uv, wa, wb, n_b, 2.48, 2.55, -0.04, 0.04, 3)
            wing_len = wing_end - (half_open + 0.62)
            n_pickets = max(2, int(wing_len / 0.45))
            for pk in range(n_pickets):
                s_pk = half_open + 0.80 + pk * (wing_len - 0.35) / max(1, n_pickets - 1)
                ka = (gx + side * tx_g * (s_pk - 0.025), -(gz + side * tz_g * (s_pk - 0.025)))
                kb = (gx + side * tx_g * (s_pk + 0.025), -(gz + side * tz_g * (s_pk + 0.025)))
                if side < 0:
                    ka, kb = kb, ka
                add_box(bm, uv, ka, kb, n_b, 2.02, 2.52, -0.025, 0.025, 3)

            # Candidate shade-tree anchor 3.4m behind the wall wing
            gate_tree_anchors.append((mid_g[0] - nx_g * 3.4, mid_g[1] - nz_g * 3.4))
            any_wing = True
        if any_wing:
            gates_built += 1

    if gates_built == 0:
        bm.free()
        return [], 0, []

    mesh = bpy.data.meshes.new("V1_BandraCompoundWalls")
    bm.to_mesh(mesh)
    bm.free()
    for m in wall_mats:
        mesh.materials.append(m)
    wall_obj = bpy.data.objects.new("V1_BandraCompoundWalls", mesh)
    wall_obj["bandra_section"] = "architecture"
    wall_obj["bandra_collision"] = True  # SOLID compound walls — player cannot pass through!
    collection.objects.link(wall_obj)
    return [wall_obj], gates_built, gate_tree_anchors


def plant_compound_trees(scene, profiles, keep_out, access, collection, existing_trees, extra_anchors=(), seed=20261211):
    """Instantiate reusable ranwar_v1_trees templates into vegetation-deficient compound lots & gate perimeters."""
    rng = random.Random(seed)
    footprints = [np.asarray(b["fp"], dtype=float) for b in scene.get("buildings", []) if len(b.get("fp", [])) >= 3]
    fp_boxes = [(r.min(axis=0), r.max(axis=0)) for r in footprints]
    access_pts = np.asarray([(a["x"], a["z"]) for a in access], dtype=float) if access else np.zeros((0, 2))
    planted_pts = [(obj.location.x, -obj.location.y) for obj in existing_trees]
    new_trees = []

    def is_clear(x, z):
        pt = np.array([[x, z]])
        if keep_out.mask(pt).item():
            return False
        # Clear of all 3 BEST bus stops by 9.0 m so no canopy leaves ever clip a shelter roof!
        for bsx, bsz in ((16.4, -352.0), (31.2, 294.0), (14.8, -42.0)):
            if (x - bsx) ** 2 + (z - bsz) ** 2 < 9.0 ** 2:
                return False
        # Clear of all doors & gates by 2.8 m
        if len(access_pts) > 0:
            if np.any(np.sum((access_pts - pt[0]) ** 2, axis=1) < 2.8 ** 2):
                return False
        # Clear of all building footprints by 1.65 m
        for ring, (lo, hi) in zip(footprints, fp_boxes):
            if lo[0] - 1.7 <= x <= hi[0] + 1.7 and lo[1] - 1.7 <= z <= hi[1] + 1.7:
                if points_in_ring(pt, ring).item() or edge_distance(pt[0], ring) < 1.65:
                    return False
        # Clear of existing trees by 4.6 m
        for tx, tz in planted_pts:
            if (x - tx) ** 2 + (z - tz) ** 2 < 4.6 ** 2:
                return False
        return True

    idx = 0
    # 1. Flanking shade trees behind institutional/playground gate walls
    for ax, az in extra_anchors:
        if is_clear(ax, az):
            idx += 1
            style = "spreading" if idx % 3 != 0 else "mature"
            tree = plant_tree(collection, f"V1_tree_compound_{idx:03d}", (ax, az), style, rng.uniform(9.5, 13.5), rng.uniform(3.8, 5.2), yaw=rng.uniform(0, math.tau))
            new_trees.append(tree)
            planted_pts.append((ax, az))

    b_by_way = {str(b["way"]): b for b in scene.get("buildings", [])}
    for way_str, prof in sorted(profiles.items()):
        target_n = int(prof.get("compound_trees", 0))
        if target_n <= 0:
            continue
        binfo = b_by_way.get(way_str)
        if not binfo or len(binfo.get("fp", [])) < 3:
            continue
        fp = np.asarray(binfo["fp"], dtype=float)
        cx, cz = fp.mean(axis=0)
        rad = float(np.max(np.linalg.norm(fp - np.array([cx, cz]), axis=1)))
        street = prof.get("street", "").lower()

        placed_here = 0
        for _ in range(target_n * 10):
            if placed_here >= target_n:
                break
            ang = rng.uniform(0.0, math.tau)
            dist = rad + rng.uniform(2.1, 6.8)
            tx = cx + math.cos(ang) * dist
            tz = cz + math.sin(ang) * dist
            if not is_clear(tx, tz):
                continue
            draw = rng.random()
            if "hill" in street or "bandstand" in street:
                style = "palm" if draw < 0.35 else ("spreading" if draw < 0.8 else "mature")
            elif draw < 0.22:
                style = "palm"
            elif draw < 0.58:
                style = "spreading"
            elif draw < 0.82:
                style = "mature"
            else:
                style = "ornamental"
            if style == "palm":
                height = rng.uniform(9.5, 13.5)
                crown = rng.uniform(2.2, 2.9)
            elif style in {"spreading", "mature"}:
                height = rng.uniform(8.2, 12.8)
                crown = rng.uniform(3.2, 4.8)
            else:
                height = rng.uniform(5.2, 8.2)
                crown = rng.uniform(2.1, 3.2)
            idx += 1
            tree = plant_tree(collection, f"V1_tree_compound_{idx:03d}", (tx, tz), style, height, crown, yaw=rng.uniform(0, math.tau))
            new_trees.append(tree)
            planted_pts.append((tx, tz))
            placed_here += 1

    return new_trees


def apply_bandra_realism_kit(originals, scene, keep_out, access, collection, existing_trees):
    profiles = load_profiles()
    if not profiles:
        return [], [], {}
    mats = ensure_kit_materials()
    recolored = apply_real_life_palettes(originals, profiles)
    roof_objs, roofs_built = build_pitched_clay_roofs(originals, scene, profiles, mats, collection)
    kit_objs, kits_built, awnings_built, windows_built = build_reusable_facade_kits(originals, scene, profiles, keep_out, mats, collection)
    wall_objs, gates_built, gate_tree_anchors = build_compound_wall_kit(access, keep_out, mats, collection)
    compound_trees = plant_compound_trees(scene, profiles, keep_out, access, collection, existing_trees, extra_anchors=gate_tree_anchors)
    stats = {
        "recolored_shells": recolored,
        "pitched_clay_roofs": roofs_built,
        "facade_kit_buildings": kits_built,
        "shopfront_awnings": awnings_built,
        "window_chajja_bays": windows_built,
        "compound_wall_gates": gates_built,
        "compound_trees": len(compound_trees),
    }
    print(f"[BandraRealismKit] {stats}", flush=True)
    return [*roof_objs, *kit_objs, *wall_objs], compound_trees, stats
