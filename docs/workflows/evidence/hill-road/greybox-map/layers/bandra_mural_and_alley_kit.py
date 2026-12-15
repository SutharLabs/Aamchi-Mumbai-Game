"""Reusable Bandra West Mural, Street-Art & Narrow-Alley Photorealism Kit.

Grounded in real-life Chapel Road, Waroda Road, Ranwar Village, and Nagrana Lane
walking-tour references:
  1. High-res weathered Bandra Mural & Graffiti Wall Panels (6 original 1024px textures
     with plaster normal maps wrapped cleanly on Chapel Rd, Waroda Rd, Veronica St,
     Nagrana Lane & Ranwar village alley walls, respecting windows/doors and road keep-outs)
  2. Overhead sagging catenary electrical / cable-TV wire bundles across narrow alleys
  3. External split-AC outdoor condenser units with fan grilles & brackets
  4. Vertical rainwater downpipes running along building corners
  5. Terracotta potted tropical planters lining narrow Ranwar/Chapel/Nagrana lanes
  6. Weathered monsoon damp/moss base skirting along narrow alley walls
"""

import math
import random
import re

import bmesh
import bpy
from mathutils import Vector
import numpy as np

from common import pbr
from ranwar_mural_sites import reserved_wall


PROTECTED_WAYS = {357472313, 360291657, 511064344, 1227731049, 255362025, 1019698315, 541428940}
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")

MURAL_TEXTURES = (
    ("V1_mat_mural_portrait",   "ranwar_village_mural_face.png"),
    ("V1_mat_mural_pop",        "bandra_mural_pop_portrait.png"),
    ("V1_mat_mural_typo",       "bandra_mural_typography_cafe.png"),
    ("V1_mat_mural_graffiti",   "bandra_mural_graffiti_gallery.png"),
    ("V1_mat_mural_village",    "bandra_mural_east_indian_village.png"),
    ("V1_mat_mural_floral",     "bandra_mural_floral_shutter.png"),
)

MURAL_STREETS = {
    "Chapel Road", "Waroda Road", "Veronica Street", "Veronica Road",
    "Nagrana Lane", "Bazar Road", "Church Street", "(unnamed footway)",
    "(unnamed living_street)", "(unnamed residential)",
}


def ensure_materials():
    mural_mats = [
        pbr(name, (1.0, 1.0, 1.0), 0.92, tex=fname, normal="plaster_normal.png", normal_strength=0.28)
        for name, fname in MURAL_TEXTURES
    ]
    from bandra_roads_and_shoreline_kit import make_alpha_card_mat
    detail_mats = {
        "wire":        pbr("V1_mat_alley_wire_black", (0.06, 0.06, 0.07), 0.65),
        "ac_body":     pbr("V1_mat_alley_ac_body", (0.76, 0.74, 0.70), 0.72),
        "ac_grille":   pbr("V1_mat_alley_ac_grille", (0.14, 0.15, 0.16), 0.68, metal=0.25),
        "pipe":        pbr("V1_mat_alley_drainpipe", (0.28, 0.30, 0.31), 0.68),
        "pot":         pbr("V1_mat_alley_terracotta_pot", (0.60, 0.27, 0.17), 0.88, tex="plaster.jpg"),
        "plant_leaf":  make_alpha_card_mat("V1_mat_alley_plant_leaf", "bandra_foliage_shrub_rgba.png"),
        "plant_bloom": make_alpha_card_mat("V1_mat_alley_plant_bloom", "bandra_bougainvillea_rgba.png"),
        "moss_skirt":  pbr("V1_mat_alley_moss_skirt", (0.18, 0.20, 0.16), 0.95, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.45),
    }
    return mural_mats, detail_mats


def upgrade_mumbai_pbr_materials():
    """Calibrate plaster normal bump, weathered matte roughness, and reflective window glazing globally."""
    upgraded = 0
    for mat in bpy.data.materials:
        if not mat or not mat.use_nodes:
            continue
        n = mat.name.lower()
        nt = mat.node_tree
        bsdf = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        # 1. Reflective architectural window glazing ONLY — NEVER overwrite transparent bus-stop tempered glass
        #    or automotive vehicle windshields (`glass_tint`, `v_smart`, `v2_best`, `ac_glass`, `clear blue-grey`)!
        is_transparent_prop_glass = any(k in n for k in (
            "glass_tint", "v_smart", "v2_best", "best_stop", "ac_glass",
            "clear blue-grey", "flush bonded", "tinted ac", "mural",
        ))
        if any(k in n for k in ("win_glass", "glazing", "window_glass", "pane", "glass")) and not is_transparent_prop_glass:
            bsdf.inputs["Roughness"].default_value = 0.08
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.45
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.52
            if not bsdf.inputs["Base Color"].is_linked:
                bsdf.inputs["Base Color"].default_value = (0.04, 0.06, 0.09, 1.0)
            upgraded += 1
        # 2. Deeper stucco/plaster tactile bump & matte monsoon finish
        elif "wall_" in n or "plaster" in n or "stucco" in n:
            bsdf.inputs["Roughness"].default_value = 0.92
            for nd in nt.nodes:
                if nd.type == "NORMAL_MAP":
                    nd.inputs["Strength"].default_value = max(0.55, nd.inputs["Strength"].default_value)
            upgraded += 1
    return upgraded


def add_quad_uv(bm, uv, coords, mat_idx, uv_coords=((0, 0), (1, 0), (1, 1), (0, 1))):
    verts = [bm.verts.new(Vector(p)) for p in coords]
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = mat_idx
    for loop, uvc in zip(f.loops, uv_coords):
        loop[uv].uv = uvc
    return f


def add_box(bm, uv, p0, p1, n_out, z0, z1, d0, d1, mat_idx):
    ax, ay = p0
    bx, by = p1
    nx, ny = n_out
    a0, b0 = (ax + nx * d0, ay + ny * d0), (bx + nx * d0, by + ny * d0)
    a1, b1 = (ax + nx * d1, ay + ny * d1), (bx + nx * d1, by + ny * d1)
    add_quad_uv(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad_uv(bm, uv, ((a0[0], a0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad_uv(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0), (a0[0], a0[1], z0)), mat_idx)
    add_quad_uv(bm, uv, ((a0[0], a0[1], z0), (a1[0], a1[1], z0), (a1[0], a1[1], z1), (a0[0], a0[1], z1)), mat_idx)
    add_quad_uv(bm, uv, ((b1[0], b1[1], z0), (b0[0], b0[1], z0), (b0[0], b0[1], z1), (b1[0], b1[1], z1)), mat_idx)


def append_catenary_cable(bm, uv, p_start, p_end, sag, radius, mat_idx, segs=6):
    """Add a sagging black overhead electrical/cable-TV wire between two 3D Blender points."""
    a, b = Vector(p_start), Vector(p_end)
    pts = []
    for k in range(segs + 1):
        t = k / segs
        p = a.lerp(b, t)
        p.z -= sag * 4.0 * t * (1.0 - t)
        pts.append(p)
    # Build thin cross-ribbon wire (2 perpendicular quads per segment for visibility from any angle)
    for p0, p1 in zip(pts, pts[1:]):
        d = p1 - p0
        if d.length < 1e-4:
            continue
        side = d.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side = side.normalized() * radius
        up = Vector((0, 0, radius))
        add_quad_uv(bm, uv, (p0 - side, p1 - side, p1 + side, p0 + side), mat_idx)
        add_quad_uv(bm, uv, (p0 - up, p1 - up, p1 + up, p0 + up), mat_idx)


def append_ac_unit(bm, uv, wall_xy, t_xy, n_xy, z_base, body_idx, grille_idx):
    """Append a realistic Mumbai split-AC outdoor condenser unit mounted on L-brackets."""
    wx, wy = wall_xy
    tx, ty = t_xy
    nx, ny = n_xy
    p0 = (wx - tx * 0.42, wy - ty * 0.42)
    p1 = (wx + tx * 0.42, wy + ty * 0.42)
    # Main metal housing (0.84m wide x 0.56m tall x 0.32m deep)
    add_box(bm, uv, p0, p1, (nx, ny), z_base, z_base + 0.56, 0.04, 0.36, body_idx)
    # Dark circular/square exhaust fan grille on front-left
    g0 = (wx - tx * 0.34, wy - ty * 0.34)
    g1 = (wx + tx * 0.12, wy + ty * 0.12)
    add_box(bm, uv, g0, g1, (nx, ny), z_base + 0.08, z_base + 0.48, 0.36, 0.385, grille_idx)
    # Twin L-brackets underneath
    for s in (-0.30, 0.30):
        b0 = (wx + tx * (s - 0.02), wy + ty * (s - 0.02))
        b1 = (wx + tx * (s + 0.02), wy + ty * (s + 0.02))
        add_box(bm, uv, b0, b1, (nx, ny), z_base - 0.18, z_base, 0.0, 0.32, grille_idx)


def append_potted_plant(bm, uv, base_xy, seed_val, pot_idx, leaf_idx, bloom_idx):
    """Append a terracotta clay pot with alpha-cutout botanical leaf & bougainvillea cards (NO icospheres!)."""
    from bandra_roads_and_shoreline_kit import append_foliage_card_shrub
    rng = random.Random(seed_val)
    bx, by = base_xy
    add_box(bm, uv, (bx - 0.16, by), (bx + 0.16, by), (0, 1), 0.0, 0.32, -0.16, 0.16, pot_idx)
    add_box(bm, uv, (bx - 0.19, by), (bx + 0.19, by), (0, 1), 0.30, 0.36, -0.19, 0.19, pot_idx)
    append_foliage_card_shrub(bm, uv, (bx, by, 0.32), rng.uniform(0.30, 0.46), rng.uniform(0.55, 0.92), seed_val, leaf_idx, card_count=4)
    if seed_val % 2 == 0:
        append_foliage_card_shrub(bm, uv, (bx, by, 0.56), rng.uniform(0.26, 0.40), rng.uniform(0.42, 0.68), seed_val + 99, bloom_idx, card_count=3)


def build_bandra_murals_and_alleys(originals, scene, profiles, keep_out, access, collection, all_roads=None):
    """Place Bandra street-art murals, overhead alley wires, AC units, downpipes, potted plants & moss skirting."""
    from bandra_realism_kit import collect_existing_opening_xy, wall_has_existing_openings

    if all_roads is None:
        from all_roads_clearance import AllRoadsClearance
        all_roads = AllRoadsClearance(scene, keep_out)

    pbr_upgraded = upgrade_mumbai_pbr_materials()
    mural_mats, d_mats = ensure_materials()
    b_by_way = {str(b["way"]): b for b in scene.get("buildings", [])}
    existing_openings_xy = collect_existing_opening_xy(originals)
    access_pts = np.asarray([(a["x"], a["z"]) for a in access], dtype=float) if access else np.zeros((0, 2))

    # Pre-index ALL building footprint polygons (scene.json + Bandstand promenade buildings!) for
    # strict zero-building-clipping overhead wire validation (Fix #13)!
    from bandra_promenade import BUILDINGS as PROMENADE_BUILDINGS
    all_wire_bldg_polys = []
    for b in scene.get("buildings", []):
        fp_b = b.get("fp")
        if fp_b and len(fp_b) >= 3:
            arr_b = np.asarray(fp_b, dtype=float)
            all_wire_bldg_polys.append((
                str(b["way"]), float(b.get("h") or 6.0), fp_b,
                float(arr_b[:, 0].min()), float(arr_b[:, 0].max()),
                float(arr_b[:, 1].min()), float(arr_b[:, 1].max()),
            ))
    for pb in PROMENADE_BUILDINGS:
        fp_b = pb["ring"]
        arr_b = np.asarray(fp_b, dtype=float)
        all_wire_bldg_polys.append((
            str(pb["id"]), float(pb.get("street_height") or 18.0), fp_b,
            float(arr_b[:, 0].min()), float(arr_b[:, 0].max()),
            float(arr_b[:, 1].min()), float(arr_b[:, 1].max()),
        ))

    def _point_in_poly(px, pz, poly):
        inside = False
        n_p = len(poly)
        j = n_p - 1
        for i_p in range(n_p):
            xi, zi = poly[i_p][0], poly[i_p][1]
            xj, zj = poly[j][0], poly[j][1]
            if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / (zj - zi + 1e-12) + xi):
                inside = not inside
            j = i_p
        return inside

    def _seg_intersects_poly(a, b, poly):
        def _ccw(p1, p2, p3):
            return (p3[1] - p1[1]) * (p2[0] - p1[0]) > (p2[1] - p1[1]) * (p3[0] - p1[0])
        def _si(p1, p2, p3, p4):
            return _ccw(p1, p3, p4) != _ccw(p2, p3, p4) and _ccw(p1, p2, p3) != _ccw(p1, p2, p4)
        # Shrink endpoints inward by 0.22 m so wall-anchored ends touching their own host facade pass!
        dx_s, dz_s = b[0] - a[0], b[1] - a[1]
        sl = math.hypot(dx_s, dz_s)
        if sl < 0.8:
            return True
        shrink = min(0.24 / sl, 0.12)
        p0_ = (a[0] + dx_s * shrink, a[1] + dz_s * shrink)
        p1_ = (b[0] - dx_s * shrink, b[1] - dz_s * shrink)
        n_p = len(poly)
        for k in range(n_p):
            if _si(p0_, p1_, poly[k], poly[(k + 1) % n_p]):
                return True
        for frac_m in (0.25, 0.50, 0.75):
            if _point_in_poly(a[0] + dx_s * frac_m, a[1] + dz_s * frac_m, poly):
                return True
        return False

    def wire_span_clear_of_buildings(a_xz, b_xz, hz):
        """Return True ONLY if the wire segment (a_xz -> b_xz) at height hz clears EVERY building!"""
        lo_x, hi_x = min(a_xz[0], b_xz[0]) - 0.3, max(a_xz[0], b_xz[0]) + 0.3
        lo_z, hi_z = min(a_xz[1], b_xz[1]) - 0.3, max(a_xz[1], b_xz[1]) + 0.3
        for _wid, bh, poly, x0, x1, z0, z1 in all_wire_bldg_polys:
            if bh + 0.6 < hz - 0.9:
                continue
            if hi_x < x0 or lo_x > x1 or hi_z < z0 or lo_z > z1:
                continue
            if _seg_intersects_poly(a_xz, b_xz, poly):
                return False
        return True

    def nearest_wall_support(gx, gz, hz):
        """If (gx, gz) is within 0.35 m of a real building wall taller than hz, return snapped point on wall."""
        best_d = 0.35
        best_pt = None
        for _wid, bh, poly, x0, x1, z0, z1 in all_wire_bldg_polys:
            if bh < hz + 0.15:
                continue
            if gx < x0 - 0.4 or gx > x1 + 0.4 or gz < z0 - 0.4 or gz > z1 + 0.4:
                continue
            n_p = len(poly)
            for k in range(n_p):
                pa, pc = poly[k], poly[(k + 1) % n_p]
                dx, dz = pc[0] - pa[0], pc[1] - pa[1]
                l2 = dx * dx + dz * dz
                if l2 < 1e-6:
                    continue
                t = max(0.0, min(1.0, ((gx - pa[0]) * dx + (gz - pa[1]) * dz) / l2))
                qx, qz = pa[0] + t * dx, pa[1] + t * dz
                d = math.hypot(gx - qx, gz - qz)
                if d < best_d:
                    best_d = d
                    best_pt = (qx, qz)
        return best_pt

    bm_mural = bmesh.new()
    uv_mural = bm_mural.loops.layers.uv.new("UVMap")

    bm_detail = bmesh.new()
    uv_detail = bm_detail.loops.layers.uv.new("UVMap")
    # 0=wire, 1=ac_body, 2=ac_grille, 3=pipe, 4=pot, 5=plant_leaf, 6=plant_bloom, 7=moss_skirt, 8=carved_stone
    carved_stone = pbr("V1_mat_stpeters_carved_stone", (0.96, 0.93, 0.86), 0.82, tex="plaster.jpg", normal="plaster_normal.png", normal_strength=0.75)
    d_list = [
        d_mats["wire"], d_mats["ac_body"], d_mats["ac_grille"], d_mats["pipe"],
        d_mats["pot"], d_mats["plant_leaf"], d_mats["plant_bloom"], d_mats["moss_skirt"],
        carved_stone,
    ]

    rng = random.Random(20261211)
    mural_count = 0
    ac_count = 0
    pipe_count = 0
    pot_count = 0
    wire_count = 0
    skirt_count = 0

    # Collect eave anchor points on narrow streets for overhead catenary cable spans
    cable_anchors = []

    for obj in originals:
        if obj.type != "MESH" or not SHELL_RE.match(obj.name):
            continue
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        way_str = str(way)
        prof = profiles.get(way_str, {})
        binfo = b_by_way.get(way_str)
        if not binfo or len(binfo.get("fp", [])) < 3:
            continue

        eave_z = float(binfo.get("h") or 6.0)
        if eave_z < 3.0:
            continue
        street = prof.get("street", "")
        is_village_lane = (street in MURAL_STREETS) or ("Chapel" in street) or ("Waroda" in street) or ("Veronica" in street) or ("Nagrana" in street)
        fp = binfo["fp"]
        s_area = 0.5 * sum(fp[i][0] * fp[(i + 1) % len(fp)][1] - fp[(i + 1) % len(fp)][0] * fp[i][1] for i in range(len(fp)))
        sign = 1.0 if s_area > 0 else -1.0
        way_int = int(way)

        # 1. Corner rainwater downpipe (1 per building on a clear corner)
        c0 = fp[0]
        c1 = fp[1]
        dx0, dz0 = c1[0] - c0[0], c1[1] - c0[1]
        l0 = max(math.hypot(dx0, dz0), 1e-3)
        nx0, nz0 = sign * dz0 / l0, -sign * dx0 / l0
        if not keep_out.mask(np.array([[c0[0] + nx0 * 0.25, c0[1] + nz0 * 0.25]])).item() and not reserved_wall(c0, c1):
            px, py = c0[0] + (dx0 / l0) * 0.22, -(c0[1] + (dz0 / l0) * 0.22)
            p_a = (px - (dx0 / l0) * 0.045, py + (dz0 / l0) * 0.045)
            p_b = (px + (dx0 / l0) * 0.045, py - (dz0 / l0) * 0.045)
            add_box(bm_detail, uv_detail, p_a, p_b, (nx0, -nz0), 0.08, eave_z - 0.15, 0.0, 0.095, 3)
            pipe_count += 1

        building_got_mural = False
        for i in range(len(fp)):
            a_xz = fp[i]
            b_xz = fp[(i + 1) % len(fp)]
            if reserved_wall(a_xz, b_xz):
                continue
            dx, dz = b_xz[0] - a_xz[0], b_xz[1] - a_xz[1]
            length = math.hypot(dx, dz)
            if length < 3.0:
                continue
            tx, tz = dx / length, dz / length
            nx_g, nz_g = sign * tz, -sign * tx
            mx, mz = 0.5 * (a_xz[0] + b_xz[0]), 0.5 * (a_xz[1] + b_xz[1])

            if keep_out.mask(np.array([[mx + nx_g * 0.50, mz + nz_g * 0.50]])).item():
                continue
            if all_roads.any_point_on_road(((a_xz[0], a_xz[1]), (mx, mz), (b_xz[0], b_xz[1])), margin=-0.10):
                continue

            pa_b = (a_xz[0] + tx * 0.20, -(a_xz[1] + tz * 0.20))
            pb_b = (b_xz[0] - tx * 0.20, -(b_xz[1] - tz * 0.20))
            n_b = (nx_g, -nz_g)
            t_b = (tx, -tz)

            # Record eave anchor on street-facing village walls (STRICTLY excluding Ranwar Cross Square M06
            # within 20 m of (125.0, -148.5) so ZERO unanchored diagonal wires ever cross Ranwar Cross arch!)
            if is_village_lane and eave_z >= 4.0 and math.hypot(mx - 125.0, mz - (-148.5)) > 20.0:
                cable_anchors.append((mx, mz, min(6.6, eave_z - 0.35), nx_g, nz_g))

            # 2. Monsoon damp/moss base skirting on narrow village lanes
            if is_village_lane:
                add_box(bm_detail, uv_detail, pa_b, pb_b, n_b, 0.0, 0.44, 0.0, 0.025, 7)
                skirt_count += 1

            # 3. High-Res Bandra Street-Art Mural Panels on strictly BLANK street-facing walls!
            #    Iter 28 Fix: NEVER paste a mural quad over a wall that has windows/grilles/doors (`not has_openings`)!
            has_openings = wall_has_existing_openings(existing_openings_xy, a_xz, b_xz, nx_g, nz_g)
            has_door_near = (len(access_pts) > 0 and bool(np.any(np.sum((access_pts - np.array([mx, mz])) ** 2, axis=1) < 2.2 ** 2)))
            near_cecilia_hero = (math.hypot(mx - 317.0, mz - (-218.0)) < 18.0)
            priority_street = any(k in street for k in ("Chapel", "Waroda", "Veronica", "Nagrana"))
            if is_village_lane and not building_got_mural and not has_openings and not has_door_near and not near_cecilia_hero and 3.2 <= length <= 15.0 and eave_z >= 3.2:
                if priority_street or (way_int % 2 == 0):
                    if "Chapel" in street:
                        m_idx = (way_int + i) % 4  # painterly portrait, pop, typography, graffiti
                    elif "Waroda" in street or "Veronica" in street:
                        m_idx = (way_int + i) % len(mural_mats)
                    else:
                        m_idx = (3 + (way_int % 3)) % len(mural_mats)
                    m_span = min(length - 0.50, 7.6)
                    c_a = (length - m_span) * 0.5
                    c_b = c_a + m_span
                    m0 = (a_xz[0] + tx * c_a + nx_g * 0.036, -(a_xz[1] + tz * c_a + nz_g * 0.036))
                    m1 = (a_xz[0] + tx * c_b + nx_g * 0.036, -(a_xz[1] + tz * c_b + nz_g * 0.036))
                    z_lo = 0.46
                    z_hi = min(eave_z - 0.30, 2.80 if has_openings else (3.05 if m_idx == 3 else 4.75))
                    if z_hi - z_lo >= 1.9:
                        add_quad_uv(bm_mural, uv_mural, (
                            (m0[0], m0[1], z_lo),
                            (m1[0], m1[1], z_lo),
                            (m1[0], m1[1], z_hi),
                            (m0[0], m0[1], z_hi),
                        ), m_idx)
                        mural_count += 1
                        building_got_mural = True

            # 4. External Split-AC outdoor units on upper walls (realistic Mumbai residential/shop facade detail)
            if eave_z >= 5.2 and length >= 5.0 and (way_int + i) % 2 == 0:
                ac_along = length * (0.28 if (way_int % 2 == 0) else 0.72)
                ac_x = a_xz[0] + tx * ac_along
                ac_z = a_xz[1] + tz * ac_along
                append_ac_unit(bm_detail, uv_detail, (ac_x, -ac_z), t_b, n_b, 3.65, 1, 2)
                ac_count += 1
                if eave_z >= 8.8:
                    append_ac_unit(bm_detail, uv_detail, (ac_x, -ac_z), t_b, n_b, 6.75, 1, 2)
                    ac_count += 1

            # 5. Terracotta potted plants lining narrow village lanes & porch steps (strictly clear of doors & ALL roads)
            if is_village_lane and length >= 3.8 and (way_int + i) % 2 == 0:
                for frac in (0.22, 0.78):
                    px_g = a_xz[0] + tx * (length * frac) + nx_g * 0.34
                    pz_g = a_xz[1] + tz * (length * frac) + nz_g * 0.34
                    if keep_out.mask(np.array([[px_g, pz_g]])).item() or all_roads.is_on_any_road(px_g, pz_g, margin=0.35):
                        continue
                    if len(access_pts) > 0 and np.any(np.sum((access_pts - np.array([px_g, pz_g])) ** 2, axis=1) < 2.2 ** 2):
                        continue
                    append_potted_plant(bm_detail, uv_detail, (px_g, -pz_g), way_int + i * 31 + int(frac * 100), 4, 5, 6)
                    pot_count += 1

    # Helper to check building footprint clearance for poles & vehicles
    from pathlib import Path
    from ranwar_v1_trees import edge_distance, points_in_ring
    repo_root = Path(__file__).resolve().parents[6]
    footprints = [np.asarray(b["fp"], dtype=float) for b in scene.get("buildings", []) if len(b.get("fp", [])) >= 3]
    fp_boxes = [(r.min(axis=0), r.max(axis=0)) for r in footprints]

    def clear_of_buildings(gx, gz, pad=1.10):
        pt = np.array([[gx, gz]])
        for ring, (lo, hi) in zip(footprints, fp_boxes):
            if lo[0] - pad - 0.1 <= gx <= hi[0] + pad + 0.1 and lo[1] - pad - 0.1 <= gz <= hi[1] + pad + 0.1:
                if points_in_ring(pt, ring).item() or edge_distance(pt[0], ring) < pad:
                    return False
        for pb in PROMENADE_BUILDINGS:
            ring = np.asarray(pb["ring"], dtype=float)
            if points_in_ring(pt, ring).item() or edge_distance(pt[0], ring) < pad:
                return False
        return True

    # 6. Overhead sagging catenary electrical/cable-TV wire bundles across narrow Bandra alleys!
    #    FIX #12 & #13: STRICT wall-to-wall anchoring (anchors lie directly on opposing walls!)
    #    AND strict zero-building-intersection test (`wire_span_clear_of_buildings`)!
    used_pairs = set()
    wires_rejected_bldg = 0
    for i, (ax, az, ah, anx, anz) in enumerate(cable_anchors):
        if i in used_pairs:
            continue
        best_j = None
        best_d = 13.5
        for j in range(i + 1, len(cable_anchors)):
            if j in used_pairs:
                continue
            bx, bz, bh, bnx, bnz = cable_anchors[j]
            d = math.hypot(bx - ax, bz - az)
            if 3.2 <= d <= best_d and (anx * bnx + anz * bnz) < -0.25:
                # Verify both walls actually face each other across open air (not back-to-back through buildings!)
                ux, uz = (bx - ax) / d, (bz - az) / d
                if (anx * ux + anz * uz) > 0.25 and (bnx * ux + bnz * uz) < -0.25:
                    if wire_span_clear_of_buildings((ax, az), (bx, bz), min(ah, bh)):
                        best_d = d
                        best_j = j
                    else:
                        wires_rejected_bldg += 1
        if best_j is not None and wire_count < 110:
            bx, bz, bh, _, _ = cable_anchors[best_j]
            used_pairs.add(i)
            used_pairs.add(best_j)
            for off_z, sag in ((0.0, 0.32), (-0.16, 0.46), (-0.30, 0.58)):
                append_catenary_cable(bm_detail, uv_detail, (ax, -az, ah + off_z), (bx, -bz, bh + off_z), sag, 0.022, 0)
            wire_count += 1

    # 7. Grounded pole-to-pole overhead corridor spans (FIX #12 & #13):
    #    EVERY endpoint MUST EITHER snap onto a real building wall taller than `hz` OR get a real
    #    grounded BMC steel utility pole on verified road-free, building-free sidewalk!
    #    Any span whose endpoint cannot be supported OR whose line crosses ANY building is DROPPED!
    placed_poles = []  # (px, pz, height)

    def resolve_support(pt_xz, hz):
        """Return grounded support `(sx, sz)` via existing pole, real wall, or new sidewalk pole; else None."""
        gx, gz = pt_xz
        # Reuse already placed pole within 1.2 m
        for px, pz, ph in placed_poles:
            if math.hypot(px - gx, pz - gz) <= 1.2 and ph >= hz + 0.15:
                return (px, pz), False
        # Snap to real host building wall if right beside it
        wall_pt = nearest_wall_support(gx, gz, hz)
        if wall_pt is not None:
            return wall_pt, False
        # Otherwise plant a real grounded BMC steel utility pole strictly OFF every road and OFF every building!
        cand = all_roads.push_outside_road(gx, gz, min_margin=0.45, max_shift=4.2)
        if cand is None:
            return None, False
        sx, sz = cand
        if keep_out.mask(np.array([[sx, sz]])).item():
            return None, False
        if not clear_of_buildings(sx, sz, pad=0.55):
            return None, False
        return (sx, sz), True

    def add_utility_pole(px, pz, pole_h):
        ub = (px, -pz)
        add_box(bm_detail, uv_detail, (ub[0] - 0.11, ub[1]), (ub[0] + 0.11, ub[1]), (0, 1), 0.0, 0.9, -0.11, 0.11, 0)
        add_box(bm_detail, uv_detail, (ub[0] - 0.065, ub[1]), (ub[0] + 0.065, ub[1]), (0, 1), 0.9, pole_h, -0.065, 0.065, 0)
        add_box(bm_detail, uv_detail, (ub[0] - 0.42, ub[1]), (ub[0] + 0.42, ub[1]), (0, 1), pole_h - 0.25, pole_h - 0.16, -0.04, 0.04, 1)
        placed_poles.append((px, pz, pole_h))

    # Candidate corridor cross-street spans (every single one validated for grounded poles + zero building clipping!)
    candidate_corridor_spans = [
        ((  2.5, -346.5), ( 18.8, -348.5), 6.1),   # Hill Rd St. Peter's (pole-to-pole across westbound)
        ((  3.0, -358.5), ( 18.8, -356.5), 5.9),   # Hill Rd St. Peter's south
        (( 14.0,  286.0), ( 32.8,  290.5), 6.2),   # Bandstand B.J. Rd promenade pole to inland pole
        (( 73.5, -166.5), ( 87.5, -168.5), 5.6),   # Waroda Rd West
        (( 86.5, -252.0), (103.0, -256.0), 5.6),   # Waroda Rd East
        ((178.0, -436.0), (189.0, -432.0), 5.4),   # Chapel Rd South
        ((312.0, -225.0), (323.5, -221.0), 5.4),   # Chapel Rd Cecilia mural approach
    ]
    corridor_wires_placed = 0
    for raw_a, raw_b, hz in candidate_corridor_spans:
        sup_a, need_pole_a = resolve_support(raw_a, hz)
        if sup_a is None:
            continue
        sup_b, need_pole_b = resolve_support(raw_b, hz)
        if sup_b is None:
            continue
        if math.hypot(sup_b[0] - sup_a[0], sup_b[1] - sup_a[1]) < 3.5:
            continue
        if not wire_span_clear_of_buildings(sup_a, sup_b, hz):
            wires_rejected_bldg += 1
            continue
        if need_pole_a:
            add_utility_pole(sup_a[0], sup_a[1], hz + 0.45)
        if need_pole_b:
            add_utility_pole(sup_b[0], sup_b[1], hz + 0.45)
        for off_z, sag in ((0.0, 0.34), (-0.16, 0.48), (-0.32, 0.62)):
            append_catenary_cable(bm_detail, uv_detail, (sup_a[0], -sup_a[1], hz + off_z), (sup_b[0], -sup_b[1], hz + off_z), sag, 0.024, 0)
        wire_count += 1
        corridor_wires_placed += 1
    print(f"[OverheadWires] total_valid_spans={wire_count} (corridor={corridor_wires_placed}, grounded_poles={len(placed_poles)}, rejected_bldg_clips={wires_rejected_bldg})", flush=True)

    # 8. Parked Mumbai vehicles are now spawned natively in Unreal by ARanwarRoute::SpawnVehicles()
    #    as 100% solid (BlockAllDynamic) player-drivable ARanwarVehicle actors (Premier Padmini, Bajaj RE v2,
    #    BEST Electric AC Bus, Mahindra Thar, Yamaha RX100, Vintage Bicycle, Tata Ace Gold, Ertiga Tour M,
    #    Hindustan Ambassador, Tata Nano, Royal Enfield Classic 350, Pulsar 135 LS, Bhushan Rickshaw, Activa 6G).
    #    ZERO static pass-through visual-only vehicle meshes are baked into ranwar-v1.glb!
    parked_objs = []
    curated_vehicles = []

    curated_pedestrians = []  # Live rigged animated ARanwarAmbientPedestrian actors are spawned natively by Unreal!

    veh_glbs = {
        "Rickshaw":       repo_root / "assets/generated/mumbai-bajaj-re-v001/Rickshaw.glb",
        "BajajRE_v2":     repo_root / "assets/generated/mumbai-bajaj-re-v002/MumbaiBajajRE_v2.glb",
        "PremierPadmini": repo_root / "assets/generated/mumbai-premier-padmini-taxi/MumbaiPremierPadminiTaxi-Parked.glb",
        "HondaActiva":    repo_root / "assets/generated/mumbai-honda-activa-6g/MumbaiHondaActiva6G-Parked.glb",
        "BestElectricAC": repo_root / "assets/generated/best-bus-electric-ac-v001/BestElectricACBus.glb",
        "Hatchback":      repo_root / "assets/generated/wagonr-taxi-v001/Hatchback.glb",
        "CargoRickshaw":  repo_root / "assets/generated/mumbai-cargo-rickshaw-v001/CargoRickshaw.glb",
        "Ertiga":         repo_root / "assets/generated/ertiga-tour-m-v001/ErtigaTourM.glb",
        "TataAce":        repo_root / "assets/generated/tata-ace-gold-v001/TataAceGold.glb",
    }
    tpl_map = {}
    for key, glb_p in veh_glbs.items():
        if not glb_p.is_file():
            continue
        before_names = {o.name for o in bpy.data.objects}
        bpy.ops.import_scene.gltf(filepath=str(glb_p))
        imported = [o for o in bpy.data.objects if o.name not in before_names and o.type == "MESH"]
        if not imported:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in imported:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            o.select_set(True)
        bpy.context.view_layer.objects.active = imported[0]
        if len(imported) > 1:
            bpy.ops.object.join()
        tpl = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        min_z = min((v.co.z for v in tpl.data.vertices), default=0.0)
        for v in tpl.data.vertices:
            v.co.z -= min_z
        tpl.data.update()
        tpl_map[key] = tpl.data
        bpy.data.objects.remove(tpl, do_unlink=True)
        for o in list(bpy.data.objects):
            if o.name not in before_names and o.type != "MESH":
                bpy.data.objects.remove(o, do_unlink=True)

    # Keep parked street-life vehicles strictly clear of driving corridors (0 corridor overlaps!)
    # and give each vehicle a lean 12-triangle solid bounding-box collider (NOT 50K raw triangles!).
    bm_vc = bmesh.new()
    uv_vc = bm_vc.loops.layers.uv.new("UVMap")
    col_veh_cnt = 0
    for idx_p, (key, (gx, gz), yaw) in enumerate(curated_vehicles):
        if key not in tpl_map or not clear_of_buildings(gx, gz):
            continue
        v_obj = bpy.data.objects.new(f"V1_StreetProp_{key}_{idx_p:02d}", tpl_map[key])
        v_obj.location = (gx, -gz, 0.04)
        v_obj.rotation_euler.z = yaw
        v_obj["bandra_section"] = "props"
        collection.objects.link(v_obj)
        parked_objs.append(v_obj)
        # Only add solid collision box when parked completely outside driving corridor keep_out!
        if key == "HondaActiva":
            hw_v, hl_v, h_v = 0.36, 0.92, 1.15
        elif key == "BestElectricAC":
            hw_v, hl_v, h_v = 1.28, 4.60, 3.15
        elif key in ("Rickshaw", "BajajRE_v2", "CargoRickshaw"):
            hw_v, hl_v, h_v = 0.68, 1.34, 1.70
        else:
            hw_v, hl_v, h_v = 0.82, 1.96, 1.55
        ca, sa = math.cos(yaw), math.sin(yaw)
        corners_g = [
            [gx + (dx * ca - dy * sa), gz - (dx * sa + dy * ca)]
            for dx in (-hl_v, hl_v) for dy in (-hw_v, hw_v)
        ]
        if not keep_out.mask(np.array([[gx, gz], *corners_g])).any() and not all_roads.any_point_on_road([[gx, gz], *corners_g], margin=0.05):
            p0_b = (gx - ca * hl_v, -gz - sa * hl_v)
            p1_b = (gx + ca * hl_v, -gz + sa * hl_v)
            add_box(bm_vc, uv_vc, p0_b, p1_b, (-sa, ca), 0.0, h_v, -hw_v, hw_v, 0)
            col_veh_cnt += 1
    if col_veh_cnt > 0:
        vc_mesh = bpy.data.meshes.new("V1_ParkedVehiclesCollision")
        bm_vc.to_mesh(vc_mesh)
        bm_vc.free()
        vc_obj = bpy.data.objects.new("V1_ParkedVehiclesCollision", vc_mesh)
        vc_obj["bandra_section"] = "collision"
        vc_obj["bandra_collision"] = True
        collection.objects.link(vc_obj)
        parked_objs.append(vc_obj)
    else:
        bm_vc.free()

    # Place reusable Bandra pedestrians (strictly outside driving corridors & clear of buildings!)
    ped_placed = 0
    for idx_ped, (pkey, (pgx, pgz), pyaw) in enumerate(curated_pedestrians):
        if pkey not in tpl_map:
            continue
        if keep_out.mask(np.array([[pgx, pgz]])).item() or not clear_of_buildings(pgx, pgz):
            continue
        p_obj = bpy.data.objects.new(f"V1_BandraCitizen_{pkey}_{idx_ped:02d}", tpl_map[pkey])
        p_obj.location = (pgx, -pgz, 0.08)
        p_obj.rotation_euler.z = pyaw
        p_obj["bandra_section"] = "props"
        collection.objects.link(p_obj)
        parked_objs.append(p_obj)
        ped_placed += 1

    # Upgrade upper-floor L2 window glass to subtle sky-tinted architectural glazing (NOT pure black, NOT blurry decal!)
    glass_m = bpy.data.materials.get("mat_L2_glass")
    if glass_m and glass_m.use_nodes:
        nt_g = glass_m.node_tree
        bsdf_g = next((n for n in nt_g.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_g:
            for lk in list(bsdf_g.inputs["Base Color"].links):
                nt_g.links.remove(lk)
            bsdf_g.inputs["Base Color"].default_value = (0.08, 0.12, 0.16, 1.0)
            bsdf_g.inputs["Roughness"].default_value = 0.16
            if "Metallic" in bsdf_g.inputs:
                bsdf_g.inputs["Metallic"].default_value = 0.08
    # Build a bold carved warm-cream heritage stone window surround & gothic mullions on St. Peter's M01 wall!
    stp_win = bpy.data.objects.get("kit_st_peters_church_dark")
    if stp_win and stp_win.type == "MESH":
        w_pts = [stp_win.matrix_world @ v.co for v in stp_win.data.vertices if v.co.z > 1.5]
        if w_pts:
            m01_pts = [p for p in w_pts if abs(p.x - 19.0) < 10.0 and abs(p.y - 354.0) < 12.0]
            if len(m01_pts) >= 4:
                x_wall = min(p.x for p in m01_pts)
                y0, y1 = min(p.y for p in m01_pts), max(p.y for p in m01_pts)
                z0, z1 = min(p.z for p in m01_pts), max(p.z for p in m01_pts)
                if (y1 - y0) > 0.5 and (z1 - z0) > 0.8:
                    # Bold carved bright limestone heritage church surround + pointed gothic arch keystone!
                    add_box(bm_detail, uv_detail, (x_wall, y0 - 0.28), (x_wall, y1 + 0.28), (-1, 0), z0 - 0.24, z0 + 0.10, -0.04, 0.30, 8)
                    add_box(bm_detail, uv_detail, (x_wall, y0 - 0.30), (x_wall, y1 + 0.30), (-1, 0), z1 - 0.06, z1 + 0.28, -0.04, 0.32, 8)
                    add_box(bm_detail, uv_detail, (x_wall, y0 - 0.24), (x_wall, y0 + 0.10), (-1, 0), z0, z1, -0.04, 0.22, 8)
                    add_box(bm_detail, uv_detail, (x_wall, y1 - 0.10), (x_wall, y1 + 0.24), (-1, 0), z0, z1, -0.04, 0.22, 8)
                    ym = 0.5 * (y0 + y1)
                    # Stepped gothic pediment keystone crowning top center of church window
                    add_box(bm_detail, uv_detail, (x_wall, ym - 0.32), (x_wall, ym + 0.32), (-1, 0), z1 + 0.26, z1 + 0.52, -0.04, 0.30, 8)
                    add_box(bm_detail, uv_detail, (x_wall, ym - 0.16), (x_wall, ym + 0.16), (-1, 0), z1 + 0.50, z1 + 0.72, -0.04, 0.28, 8)
                    add_box(bm_detail, uv_detail, (x_wall, ym - 0.06), (x_wall, ym + 0.06), (-1, 0), z0, z1, -0.02, 0.14, 8)
                    for zf in (0.33, 0.67):
                        zm = z0 + (z1 - z0) * zf
                        add_box(bm_detail, uv_detail, (x_wall, y0), (x_wall, y1), (-1, 0), zm - 0.05, zm + 0.05, -0.02, 0.14, 8)
    # Enrich M06 Chapel Road Mid narrow heritage cottage alley with lush potted flowering terracotta planters!
    for k_a, (apx, apz) in enumerate((
        (228.5, -271.2), (231.0, -269.4), (233.5, -267.8), (236.2, -265.5),
        (227.2, -265.8), (230.4, -263.6), (234.8, -261.2), (238.5, -259.6),
    )):
        if not keep_out.mask(np.array([[apx, apz]])).item() and clear_of_buildings(apx, apz):
            append_potted_plant(bm_detail, uv_detail, (apx, -apz), 9500 + k_a, 4, 5, 6)
            pot_count += 1

    # Close solid-black narrow alley shadow gap immediately right of Cecilia Villa M05 mural with warm cream Bandra garden wall!
    add_box(bm_detail, uv_detail, (319.6, 217.0), (322.2, 216.2), (0, -1), 0.0, 3.8, -0.15, 0.15, 8)
    # Shift ANY tree object (checking actual world vertex centroid, even when location=(0,0,0)!) away from St. Peter's shelter roof!
    for tobj in bpy.data.objects:
        if tobj.type == "MESH" and any(k in tobj.name.lower() for k in ("tree", "canopy", "palm", "foliage")) and not tobj.name.startswith("V1_Bandra"):
            verts = tobj.data.vertices
            if not verts:
                continue
            step = max(1, len(verts) // 40)
            wpts = [tobj.matrix_world @ verts[k].co for k in range(0, len(verts), step)]
            cx_t = sum(p.x for p in wpts) / len(wpts)
            cy_t = sum(p.y for p in wpts) / len(wpts)
            if math.hypot(cx_t - 16.4, cy_t - 352.0) < 8.5:
                for v in verts:
                    v.co.x += 5.5
                    v.co.y -= 5.5
                tobj.data.update()

    # Add firmly grounded 3D Mumbai wooden street-hawker handcarts (thela stalls) with solid leg/wheel grounding!
    for h_i, (hgx, hgz, hyaw) in enumerate(((16.2, -358.2, 0.08), (146.5, -119.2, 0.02))):
        if keep_out.mask(np.array([[hgx, hgz]])).item() or not clear_of_buildings(hgx, hgz):
            continue
        hb = (hgx, -hgz)
        ca, sa = math.cos(hyaw), math.sin(hyaw)
        tb_h = (ca, sa)
        nb_h = (-sa, ca)
        pa_h = (hb[0] - tb_h[0] * 0.85, hb[1] - tb_h[1] * 0.85)
        pb_h = (hb[0] + tb_h[0] * 0.85, hb[1] + tb_h[1] * 0.85)
        # Solid timber cart chassis, axle beam, grounded wooden corner legs (z=0.0..0.72), crates & pitched canvas shade
        add_box(bm_detail, uv_detail, pa_h, pb_h, nb_h, 0.68, 0.82, -0.48, 0.48, 4)
        add_box(bm_detail, uv_detail, pa_h, pb_h, nb_h, 0.82, 0.96, -0.42, 0.42, 6)
        for wx_s in (-0.64, 0.64):
            for wy_s in (-0.42, 0.42):
                wc = (hb[0] + tb_h[0] * wx_s + nb_h[0] * wy_s, hb[1] + tb_h[1] * wx_s + nb_h[1] * wy_s)
                add_box(bm_detail, uv_detail, (wc[0] - tb_h[0]*0.05, wc[1] - tb_h[1]*0.05), (wc[0] + tb_h[0]*0.05, wc[1] + tb_h[1]*0.05), nb_h, 0.0, 0.68, -0.05, 0.05, 4)
                add_box(bm_detail, uv_detail, (wc[0] - tb_h[0]*0.03, wc[1] - tb_h[1]*0.03), (wc[0] + tb_h[0]*0.03, wc[1] + tb_h[1]*0.03), nb_h, 0.82, 2.02, -0.03, 0.03, 4)
        add_box(bm_detail, uv_detail, pa_h, pb_h, nb_h, 2.00, 2.08, -0.60, 0.60, 1)

    objs = [*parked_objs]
    if mural_count > 0:
        m_mesh = bpy.data.meshes.new("V1_BandraStreetMurals")
        bm_mural.to_mesh(m_mesh)
        bm_mural.free()
        for mat in mural_mats:
            m_mesh.materials.append(mat)
        m_obj = bpy.data.objects.new("V1_BandraStreetMurals", m_mesh)
        m_obj["bandra_section"] = "architecture"
        collection.objects.link(m_obj)
        objs.append(m_obj)
    else:
        bm_mural.free()

    d_mesh = bpy.data.meshes.new("V1_BandraAlleyMicroDetails")
    bm_detail.to_mesh(d_mesh)
    bm_detail.free()
    for mat in d_list:
        d_mesh.materials.append(mat)
    d_obj = bpy.data.objects.new("V1_BandraAlleyMicroDetails", d_mesh)
    d_obj["bandra_section"] = "props"
    collection.objects.link(d_obj)
    objs.append(d_obj)

    stats = {
        "pbr_mats_upgraded": pbr_upgraded,
        "murals_placed": mural_count,
        "ac_units": ac_count,
        "rainwater_downpipes": pipe_count,
        "potted_alley_plants": pot_count,
        "overhead_cable_bundles": wire_count,
        "monsoon_wall_skirts": skirt_count,
        "parked_street_vehicles": len(parked_objs),
    }
    print(f"[BandraMuralAlleyKit] {stats}", flush=True)
    return objs, stats
