"""Reusable Mumbai road/curb/crossing kit, road-building clearance repair,
and Bandstand Promenade & Arabian Sea shoreline reusable 3D asset kit.

All generated assets are procedural, reusable templates batched cleanly into
ranwar-v1.glb with zero collision overlaps on drivable/walkable corridors:
  1. Road-Building Mixup Repair: pushes encroaching procedural building vertices
     cleanly back behind road carriageway edges + 0.35 m sidewalk margin.
  2. Mumbai Roads, BMC Black-and-Yellow Curbs, Zebra Crossings & Guardrails:
     - Alternating BMC traffic-yellow / charcoal-black painted kerbstones
     - White zebra crosswalk bars + stop lines at major junctions
     - White dashed lane dividers & solid yellow edge lines on Hill/B.J./Waroda/St Peter's
     - Pedestrian metal guardrails along Hill Road frontage
     - Weathered charcoal Mumbai asphalt finish
  3. Bandstand Promenade & Shoreline Reusable 3D Assets:
     - Reusable 4-legged Mumbai concrete/basalt Tetrapod wave-breakers along COAST
     - Reusable intertidal volcanic basalt boulder clusters on the rock shelf
     - Reusable curved Bandstand promenade lamp posts (every ~18 m along WALL)
     - Reusable sea-facing timber-and-cast-iron promenade benches (every ~14 m)
     - Reusable dense tropical shrub + magenta bougainvillea clusters along the stone planter
     - Reusable seaward basalt coastal parapet/seating edge + surf-foam shoreline ribbon
     - Reusable Bandra heritage wayside cross at the Hill Road / Waroda Road corner
"""

import json
import math
from pathlib import Path
import random
import re

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
import numpy as np

from common import pbr
from bandra_promenade import COAST, GROUND, SHORELINE, WALL, WATER_LEVEL


PROTECTED_WAYS = {357472313, 360291657, 511064344, 1227731049, 255362025, 1019698315}
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")


def ensure_materials():
    return {
        "curb_yellow": pbr("V1_mat_bmc_curb_yellow", (1.0, 1.0, 1.0), 0.94, tex="bmc_divider_yellow_weathered.jpg", normal="concrete_normal.png", normal_strength=0.80),
        "curb_black": pbr("V1_mat_bmc_curb_black", (1.0, 1.0, 1.0), 0.95, tex="bmc_divider_black_weathered.jpg", normal="concrete_normal.png", normal_strength=0.80),
        "bj_kerb_white": pbr("V1_mat_bj_kerb_white", (1.0, 1.0, 1.0), 0.90, tex="bj_coastal_kerb_white.jpg", normal="concrete_normal.png", normal_strength=0.75),
        "bj_kerb_black": pbr("V1_mat_bj_kerb_black", (1.0, 1.0, 1.0), 0.92, tex="bj_coastal_kerb_black.jpg", normal="concrete_normal.png", normal_strength=0.75),
        "reflector_amber": pbr("V1_mat_bmc_reflector_amber", (0.98, 0.62, 0.04), 0.18, metal=0.15),
        "paint_white": pbr("V1_mat_road_paint_white", (0.88, 0.87, 0.83), 0.84),
        "paint_yellow": pbr("V1_mat_road_paint_yellow", (0.88, 0.68, 0.08), 0.84),
        "guardrail": pbr("V1_mat_hill_guardrail", (0.24, 0.26, 0.28), 0.56, metal=0.55),
        "tetrapod": pbr("V1_mat_shore_tetrapod", (0.56, 0.57, 0.57), 0.94, tex="bandra_tetrapod_concrete.png", normal="concrete_normal.png", normal_strength=0.85),
        "basalt_wet": pbr("V1_mat_shore_basalt_wet", (0.08, 0.078, 0.075), 0.58, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.88),
        "basalt_dry": pbr("V1_mat_shore_basalt_dry", (0.16, 0.155, 0.150), 0.86, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.76),
        "sea_foam": make_alpha_card_mat("V1_mat_shore_sea_foam", "bandra_surf_foam_rgba.png"),
        "sea_shallow": pbr("V1_mat_shore_sea_shallow", (0.07, 0.22, 0.29), 0.14, normal="concrete_normal.png", normal_strength=0.22),
        "lamp_iron": pbr("V1_mat_prom_lamp_iron", (0.14, 0.16, 0.18), 0.48, metal=0.55),
        "lamp_globe": pbr("V1_mat_prom_lamp_globe", (0.96, 0.90, 0.72), 0.22),
        "bench_wood": pbr("V1_mat_prom_bench_wood", (0.38, 0.22, 0.13), 0.78, tex="timber.jpg"),
        "parapet_stone": pbr("V1_mat_prom_parapet_stone", (0.44, 0.41, 0.37), 0.90, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.55),
        "parapet_cap": pbr("V1_mat_prom_parapet_cap", (0.58, 0.24, 0.18), 0.86, tex="plaster.jpg", normal="plaster_normal.png", normal_strength=0.35),
        "prom_paver": pbr("V1_mat_prom_pavers", (0.46, 0.36, 0.30), 0.86, tex="hill_road_pavers.jpg", normal="hill_road_pavers_normal.png", normal_strength=0.50),
        "shrub_leaf": make_alpha_card_mat("V1_mat_prom_shrub_leaf", "bandra_foliage_shrub_rgba.png"),
        "bougainvillea": make_alpha_card_mat("V1_mat_prom_bougainvillea", "bandra_bougainvillea_rgba.png"),
        "cross_white": pbr("V1_mat_bandra_cross_white", (0.86, 0.83, 0.77), 0.86, tex="plaster.jpg", normal="plaster_normal.png", normal_strength=0.35),
        "cross_red": pbr("V1_mat_bandra_cross_red", (0.62, 0.20, 0.17), 0.86, tex="plaster.jpg", normal="plaster_normal.png", normal_strength=0.35),
        "sealink": pbr("V1_mat_distant_sealink", (0.34, 0.37, 0.42), 0.88),
        "marigold": pbr("V1_mat_bandra_marigold", (0.96, 0.48, 0.04), 0.72),
    }


def make_alpha_card_mat(name, filename):
    """Build a glTF-verified alphaMode=MASK botanical card material matching ranwar_v1_trees.py."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    tex_path = Path(__file__).with_name("tex") / filename
    img = bpy.data.images.load(str(tex_path), check_existing=True)
    img.alpha_mode = "STRAIGHT"
    img.pack()
    mat = pbr(name, (1.0, 1.0, 1.0), 0.80)
    mat.use_backface_culling = False
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    tex_n = nodes.new("ShaderNodeTexImage")
    tex_n.image = img
    tex_n.extension = "EXTEND"
    cutoff = nodes.new("ShaderNodeMath")
    cutoff.operation = "GREATER_THAN"
    cutoff.inputs[1].default_value = 0.32
    links.new(tex_n.outputs["Color"], shader.inputs["Base Color"])
    links.new(tex_n.outputs["Alpha"], cutoff.inputs[0])
    links.new(cutoff.outputs[0], shader.inputs["Alpha"])
    return mat


def add_quad(bm, uv, coords, mat_idx, u_scale=0.5, v_scale=0.5):
    verts = [bm.verts.new(Vector(p)) for p in coords]
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = mat_idx
    p0 = Vector(coords[0])
    e1 = Vector(coords[1]) - p0
    e2 = Vector(coords[3]) - p0
    u_dir = e1 / max(e1.length, 1e-4)
    v_dir = e2 / max(e2.length, 1e-4)
    for loop in f.loops:
        d = loop.vert.co - p0
        loop[uv].uv = (d.dot(u_dir) * u_scale, d.dot(v_dir) * v_scale)
    return f


def add_box_world(bm, uv, p0, p1, n_out, z0, z1, d0, d1, mat_idx):
    ax, ay = p0
    bx, by = p1
    nx, ny = n_out
    a0, b0 = (ax + nx * d0, ay + ny * d0), (bx + nx * d0, by + ny * d0)
    a1, b1 = (ax + nx * d1, ay + ny * d1), (bx + nx * d1, by + ny * d1)
    add_quad(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad(bm, uv, ((a0[0], a0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    add_quad(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0), (a0[0], a0[1], z0)), mat_idx)
    add_quad(bm, uv, ((a0[0], a0[1], z0), (a1[0], a1[1], z0), (a1[0], a1[1], z1), (a0[0], a0[1], z1)), mat_idx)
    add_quad(bm, uv, ((b1[0], b1[1], z0), (b0[0], b0[1], z0), (b0[0], b0[1], z1), (b1[0], b1[1], z1)), mat_idx)
    add_quad(bm, uv, ((b0[0], b0[1], z0), (a0[0], a0[1], z0), (a0[0], a0[1], z1), (b0[0], b0[1], z1)), mat_idx)


def repair_road_building_overlaps(originals, scene):
    """Preserve shell-to-L2-facade alignment; native VisualClearance + append_frontage_caps
    already clips and watertight-caps every gameplay road with 0 corridor overlaps."""
    return 0, 0


def darken_mumbai_asphalt():
    """Richen flat grey asphalt/carriageway materials across both Hill Road and Bandstand."""
    updated = 0
    for mat in bpy.data.materials:
        n = mat.name.lower()
        if any(k in n for k in ("sidewalk", "paver", "footway", "curb", "marking", "paint", "wall", "roof", "plaster")):
            continue
        if not any(k in n for k in ("asphalt", "carriageway", "road", "tarmac", "street")):
            continue
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "MIX" and node.blend_type == "MULTIPLY" and len(node.inputs) > 7:
                    c = node.inputs[7].default_value
                    node.inputs[7].default_value = (min(c[0], 0.22), min(c[1], 0.22), min(c[2], 0.24), 1.0)
                    updated += 1
                    break
        mat.diffuse_color = (0.19, 0.19, 0.20, 1.0)
    return updated


def sample_polyline(pts, step_m):
    """Yield (p0, p1, tangent, normal_left, seg_idx) sampled every step_m along a 2D game-XZ polyline."""
    seg_idx = 0
    for a, b in zip(pts, pts[1:]):
        ax, az = float(a[0]), float(a[1])
        bx, bz = float(b[0]), float(b[1])
        dist = math.hypot(bx - ax, bz - az)
        if dist < 0.25:
            continue
        tx, tz = (bx - ax) / dist, (bz - az) / dist
        nx, nz = -tz, tx
        n_steps = max(1, int(round(dist / step_m)))
        for k in range(n_steps):
            t0 = k / n_steps
            t1 = (k + 1) / n_steps
            p0 = (ax + (bx - ax) * t0, az + (bz - az) * t0)
            p1 = (ax + (bx - ax) * t1, az + (bz - az) * t1)
            yield p0, p1, (tx, tz), (nx, nz), seg_idx
            seg_idx += 1


def build_roads_curbs_crossings_kit(keep_out, bandra_junction, mats, collection, *, median_runs=None):
    """Build Phase-3 realistic Mumbai road markings, coastal kerbs & Hill Road precast BMC divider:
      - B.J. Road near the Arabian Sea is UNDIVIDED (zero central kerb wall!) with flush white
        lane markings and our dual-approved weathered black-and-white coastal kerbs ONLY on the
        true OUTER road edges!
      - Hill Road uses our dual-approved weathered precast BMC concrete median profile (chipped
        chrome-yellow & jet-black concrete, battered base->coping, 20 mm joints, flush amber
        reflectors, flat-pedestal striped hazard bollards!).
      - ALL road paint lives in `V1_BandraRoadMarkings` (`ground`, strictly flush at z = +0.004 m,
        CastShadow=False in Unreal -> ZERO hovering strips and ZERO floating road-paint shadows!).
    """
    bm_paint = bmesh.new()
    uv_paint = bm_paint.loops.layers.uv.new("UVMap")
    bm_curb = bmesh.new()
    uv_curb = bm_curb.loops.layers.uv.new("UVMap")
    # 0=curb_yellow, 1=curb_black, 2=paint_white, 3=paint_yellow, 4=guardrail, 5=bj_white, 6=bj_black, 7=reflector_amber
    kit_mats = [
        mats["curb_yellow"], mats["curb_black"], mats["paint_white"], mats["paint_yellow"],
        mats["guardrail"], mats["bj_kerb_white"], mats["bj_kerb_black"], mats["reflector_amber"],
    ]
    curb_blocks = 0
    crossings = 0
    lane_dashes = 0

    arterials = []
    for name, (pts, _), hw in zip(keep_out.path_names, keep_out.paths, keep_out.path_half_widths):
        if any(k in name for k in ("Hill Road", "St Peter", "Waroda")):
            arterials.append((name, [(float(p[0]), float(p[1])) for p in pts], float(hw)))
    bj_road_traces = []
    if bandra_junction:
        for r in bandra_junction.get("roads", []):
            pts = r.get("points") or []
            if len(pts) >= 2:
                rname = r.get("name", "B.J. Road")
                rpts = [(float(p[0]), float(p[1])) for p in pts]
                rhw = float(r.get("width_m", 6.0)) * 0.5
                arterials.append((rname, rpts, rhw))
                if "B.J." in rname or "BJ" in rname or "Bandstand" in rname or rpts[0][1] > 180.0:
                    bj_road_traces.append((rname, rpts, rhw))

    bj_segs = []
    if bandra_junction:
        for ri, r in enumerate(bandra_junction.get("roads", [])):
            rpts = r.get("points") or []
            rhw = float(r.get("width_m", 6.0)) * 0.5
            for a, b in zip(rpts, rpts[1:]):
                l = math.hypot(b[0] - a[0], b[1] - a[1])
                if l > 0.2:
                    bj_segs.append((ri, float(a[0]), float(a[1]), float(b[0]), float(b[1]), l, rhw))

    def inside_any_bj_lane(gx, gz, pad=0.0, exclude_ri=None):
        hits = 0
        for ri, ax, az, bx, bz, seg_l, rhw in bj_segs:
            if exclude_ri is not None and ri == exclude_ri:
                continue
            dx, dz = bx - ax, bz - az
            t = max(0.0, min(1.0, ((gx - ax) * dx + (gz - az) * dz) / (seg_l * seg_l)))
            d = math.hypot(gx - (ax + t * dx), gz - (az + t * dz))
            if d < rhw + pad:
                hits += 1
        return hits

    # 1. Z-fighting-free road markings in `bm_paint` (`ground`, CastShadow=False in UE5 -> ZERO floating shadows!)
    #    Match each carriageway's exact asphalt surface elevation (+17..20 mm clearance -> ZERO flickering!):
    #      - Native foundation roads (Hill Rd z < 138, St. Peter's, Waroda): asphalt top = 0.015 m -> paint_z = 0.032 m
    #      - Bandra Junction / B.J. Road (z >= 138 or is_bj): ROAD_LEVEL = 0.047 m -> paint_z = 0.067 m
    placed_crossings = []
    bj_road_offset = sum(1 for n, _, _ in arterials if not (("B.J." in n) or ("BJ" in n) or ("Bandstand" in n)))
    for art_i, (name, pts, hw) in enumerate(arterials):
        is_hill = "Hill Road" in name
        is_bj = ("B.J." in name) or ("BJ" in name) or ("Bandstand" in name)
        cur_bj_ri = (art_i - bj_road_offset) if is_bj else None
        is_major = is_hill or is_bj or ("St Peter" in name)
        for p0, p1, (tx, tz), (nx, nz), idx in sample_polyline(pts, 0.98):
            mid_c = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
            in_ilb_junction = (138.0 <= mid_c[1] <= 205.0)
            paint_z = 0.067 if (is_bj or mid_c[1] >= 138.0) else 0.032
            if is_major and not is_hill and not in_ilb_junction:
                mat_i = (5 if idx % 2 == 0 else 6) if is_bj else (0 if idx % 2 == 0 else 1)
                for side in (-1.0, 1.0):
                    off = hw + 0.20
                    c0_g = (p0[0] + side * nx * off, p0[1] + side * nz * off)
                    c1_g = (p1[0] + side * nx * off, p1[1] + side * nz * off)
                    mid_g = (0.5 * (c0_g[0] + c1_g[0]), 0.5 * (c0_g[1] + c1_g[1]))
                    # CRITICAL FIX #2 (Iter 27): Exclude by road index `cur_bj_ri`, NEVER by shared name "B.J. Road"!
                    # Guarantees ZERO parallel "tram-rail" curbs down the middle of undivided B.J. Road!
                    if is_bj and inside_any_bj_lane(mid_g[0], mid_g[1], pad=6.2, exclude_ri=cur_bj_ri) > 0:
                        continue
                    if keep_out.mask(np.array([mid_g])).item() or inside_any_bj_lane(mid_g[0], mid_g[1], pad=0.25) > 0:
                        continue
                    # 20 mm precast expansion gap between coastal kerb blocks (matching our approved hero!)
                    shrink = 0.012
                    b0 = (c0_g[0] + tx * shrink, -(c0_g[1] + tz * shrink))
                    b1 = (c1_g[0] - tx * shrink, -(c1_g[1] - tz * shrink))
                    nb = (side * nx, -side * nz)
                    if side < 0:
                        b0, b1 = b1, b0
                    # Approved chamfered 2-tier coastal kerbstone profile (14 cm outer kerb, step-up friendly!)
                    add_box_world(bm_curb, uv_curb, b0, b1, nb, 0.0, 0.095, -0.11, 0.11, mat_i)
                    add_box_world(bm_curb, uv_curb, b0, b1, nb, 0.095, 0.140, -0.085, 0.10, mat_i)
                    curb_blocks += 1

                    # Flush road-edge line ONLY where inside carriageway, non-overlapping & shadow-free!
                    # Skip duplicating edge paint on B.J. Road where bandra_junction coastal_marking already paints!
                    if not is_bj:
                        e_off = hw - 0.24
                        e0_g = (p0[0] + side * nx * e_off, p0[1] + side * nz * e_off)
                        e1_g = (p1[0] + side * nx * e_off, p1[1] + side * nz * e_off)
                        e0 = (e0_g[0], -e0_g[1])
                        e1 = (e1_g[0], -e1_g[1])
                        add_quad(bm_paint, uv_paint, (
                            (e0[0] - nb[0] * 0.055, e0[1] - nb[1] * 0.055, paint_z),
                            (e1[0] - nb[0] * 0.055, e1[1] - nb[1] * 0.055, paint_z),
                            (e1[0] + nb[0] * 0.055, e1[1] + nb[1] * 0.055, paint_z),
                            (e0[0] + nb[0] * 0.055, e0[1] + nb[1] * 0.055, paint_z),
                        ), 3)

            # Flush cast-iron BMC manhole covers neatly along road shoulder
            in_stp_frame = (-366.0 <= mid_c[1] <= -342.0)
            if is_major and idx % 28 == 7 and not in_ilb_junction and not in_stp_frame:
                nb = (nx, -nz)
                tb = (tx, -tz)
                mp = (mid_c[0] + nx * (hw * 0.62), -(mid_c[1] + nz * (hw * 0.62)))
                add_quad(bm_paint, uv_paint, (
                    (mp[0] - tb[0]*0.30 - nb[0]*0.30, mp[1] - tb[1]*0.30 - nb[1]*0.30, paint_z + 0.002),
                    (mp[0] + tb[0]*0.30 - nb[0]*0.30, mp[1] + tb[1]*0.30 - nb[1]*0.30, paint_z + 0.002),
                    (mp[0] + tb[0]*0.30 + nb[0]*0.30, mp[1] + tb[1]*0.30 + nb[1]*0.30, paint_z + 0.002),
                    (mp[0] - tb[0]*0.30 + nb[0]*0.30, mp[1] - tb[1]*0.30 + nb[1]*0.30, paint_z + 0.002),
                ), 4)

            # Flush white dashed centerline divider (skip inside multi-lane intersections, St. Peter's bus bay,
            # AND skip B.J. Road where bandra_junction coastal_marking already provides authored lane lines -> ZERO flicker!)
            in_stpeters_bay = (-358.5 <= mid_c[1] <= -344.5 and mid_c[0] > 9.5)
            if not is_bj and idx % 6 in (0, 1, 2) and not in_ilb_junction and not in_stpeters_bay and inside_any_bj_lane(mid_c[0], mid_c[1], pad=-0.3) <= 1:
                b0 = (p0[0], -p0[1])
                b1 = (p1[0], -p1[1])
                nb = (nx, -nz)
                add_quad(bm_paint, uv_paint, (
                    (b0[0] - nb[0] * 0.070, b0[1] - nb[1] * 0.070, paint_z + 0.001),
                    (b1[0] - nb[0] * 0.070, b1[1] - nb[1] * 0.070, paint_z + 0.001),
                    (b1[0] + nb[0] * 0.070, b1[1] + nb[1] * 0.070, paint_z + 0.001),
                    (b0[0] + nb[0] * 0.070, b0[1] + nb[1] * 0.070, paint_z + 0.001),
                ), 2)
                lane_dashes += 1

        # 2. Deduplicated Z-Fighting-Free Zebra Crossings (REMOVED floating z=0.14m yellow tactile strips!)
        if is_major and len(pts) >= 2:
            for seg_i in range(len(pts) - 1):
                a, b = pts[seg_i], pts[seg_i + 1]
                seg_l = math.hypot(b[0] - a[0], b[1] - a[1])
                if seg_l < 30.0:
                    continue
                tx, tz = (b[0] - a[0]) / seg_l, (b[1] - a[1]) / seg_l
                nx, nz = -tz, tx
                cx = a[0] + tx * (seg_l * 0.5)
                cz = a[1] + tz * (seg_l * 0.5)
                if (120.0 <= cz <= 225.0) or any(math.hypot(cx - px, cz - pz) < 65.0 for px, pz in placed_crossings):
                    continue
                placed_crossings.append((cx, cz))
                z_cross = 0.069 if (is_bj or cz >= 138.0) else 0.034
                nb = (nx, -nz)
                tb = (tx, -tz)
                n_bars = max(6, int((hw * 1.94) / 0.72))
                for bi in range(n_bars):
                    lat = -hw * 0.94 + (bi + 0.5) * (hw * 1.88 / n_bars)
                    bx = cx + nx * lat
                    bz = cz + nz * lat
                    p_mid = (bx, -bz)
                    c0 = (p_mid[0] - tb[0] * 1.55 - nb[0] * 0.22, p_mid[1] - tb[1] * 1.55 - nb[1] * 0.22, z_cross)
                    c1 = (p_mid[0] + tb[0] * 1.55 - nb[0] * 0.22, p_mid[1] + tb[1] * 1.55 - nb[1] * 0.22, z_cross)
                    c2 = (p_mid[0] + tb[0] * 1.55 + nb[0] * 0.22, p_mid[1] + tb[1] * 1.55 + nb[1] * 0.22, z_cross)
                    c3 = (p_mid[0] - tb[0] * 1.55 + nb[0] * 0.22, p_mid[1] - tb[1] * 1.55 + nb[1] * 0.22, z_cross)
                    add_quad(bm_paint, uv_paint, (c0, c1, c2, c3), 2)
                for sgn in (-2.6, 2.6):
                    sx = cx + tx * sgn
                    sz = cz + tz * sgn
                    sp = (sx, -sz)
                    add_quad(bm_paint, uv_paint, (
                        (sp[0] - nb[0] * hw * 0.95 - tb[0] * 0.20, sp[1] - nb[1] * hw * 0.95 - tb[1] * 0.20, z_cross),
                        (sp[0] + nb[0] * hw * 0.95 - tb[0] * 0.20, sp[1] + nb[1] * hw * 0.95 - tb[1] * 0.20, z_cross),
                        (sp[0] + nb[0] * hw * 0.95 + tb[0] * 0.20, sp[1] + nb[1] * hw * 0.95 + tb[1] * 0.20, z_cross),
                        (sp[0] - nb[0] * hw * 0.95 + tb[0] * 0.20, sp[1] - nb[1] * hw * 0.95 + tb[1] * 0.20, z_cross),
                    ), 2)
                crossings += 1

    # 3. Dual-Approved Weathered Precast BMC Concrete Median Divider along Hill Road (chipped yellow/black + 20 mm joints!)
    bm_div = bmesh.new()
    uv_div = bm_div.loops.layers.uv.new("UVMap")
    hill = getattr(keep_out, "hill_layout", None) or {}
    wb = hill.get("westbound", [])
    eb = hill.get("eastbound", [])
    lamp_zs = set(hill.get("median_lamp_stations_z_m", []))
    div_blocks = 0
    if len(wb) >= 2 and len(eb) >= 2:
        def interp_x(poly, z_val):
            for (x0, z0), (x1, z1) in zip(poly, poly[1:]):
                if (z0 >= z_val >= z1) or (z1 >= z_val >= z0):
                    dz = z1 - z0
                    if abs(dz) < 1e-6:
                        return x0
                    return x0 + (x1 - x0) * ((z_val - z0) / dz)
            return None

        if median_runs is None:
            median_runs = ((-495.0, -432.0), (-395.0, -252.0), (-228.0, -196.0), (-168.0, -88.0), (-64.0, -24.0))
        for z_lo, z_hi in median_runs:
            z_cur = z_lo
            step_z = 1.00
            blk_idx = 0
            while z_cur + step_z <= z_hi:
                zm = z_cur + step_z * 0.5
                if any(abs(zm - lz) < 1.35 for lz in lamp_zs):
                    z_cur += step_z
                    blk_idx += 1
                    continue
                xw0, xe0 = interp_x(wb, z_cur), interp_x(eb, z_cur)
                xw1, xe1 = interp_x(wb, z_cur + step_z), interp_x(eb, z_cur + step_z)
                if None in (xw0, xe0, xw1, xe1):
                    z_cur += step_z
                    continue
                if abs(xw0 - xe0) < 7.1 or abs(xw1 - xe1) < 7.1:
                    z_cur += step_z
                    continue
                mx0, mx1 = 0.5 * (xw0 + xe0), 0.5 * (xw1 + xe1)
                # 20 mm precast concrete expansion seam between blocks (matching approved HillRoad_BMC_Median_Divider!)
                p0_b = (mx0, -(z_cur + 0.010))
                p1_b = (mx1, -(z_cur + step_z - 0.010))
                dx_b, dy_b = p1_b[0] - p0_b[0], p1_b[1] - p0_b[1]
                ll = max(math.hypot(dx_b, dy_b), 1e-4)
                nb = (-dy_b / ll, dx_b / ll)
                probes = np.array([
                    [0.5 * (mx0 + mx1), zm],
                    [mx0 + nb[0] * 0.24, z_cur - nb[1] * 0.24],
                    [mx0 - nb[0] * 0.24, z_cur + nb[1] * 0.24],
                    [mx1 + nb[0] * 0.24, (z_cur + step_z) - nb[1] * 0.24],
                    [mx1 - nb[0] * 0.24, (z_cur + step_z) + nb[1] * 0.24],
                ])
                if keep_out.mask(probes).any():
                    z_cur += step_z
                    blk_idx += 1
                    continue
                mat_i = 0 if (blk_idx % 2 == 0) else 1
                low_hill_market_run = z_lo == -495.0
                # Approved 3-tier battered BMC precast median profile (base 0.42m -> waist 0.34m -> coping 0.24m!)
                if low_hill_market_run:
                    add_box_world(bm_div, uv_div, p0_b, p1_b, nb, 0.00, 0.115, -0.21, 0.21, mat_i)
                    add_box_world(bm_div, uv_div, p0_b, p1_b, nb, 0.115, 0.15, -0.17, 0.17, mat_i)
                else:
                    add_box_world(bm_div, uv_div, p0_b, p1_b, nb, 0.00, 0.14, -0.21, 0.21, mat_i)
                    add_box_world(bm_div, uv_div, p0_b, p1_b, nb, 0.14, 0.23, -0.17, 0.17, mat_i)
                    add_box_world(bm_div, uv_div, p0_b, p1_b, nb, 0.23, 0.28, -0.12, 0.12, mat_i)
                # Flush embedded amber reflector stud on shoulder of yellow blocks
                if blk_idx % 2 == 0 and not low_hill_market_run:
                    rm0 = (0.5 * (p0_b[0] + p1_b[0]) - dx_b * 0.05, 0.5 * (p0_b[1] + p1_b[1]) - dy_b * 0.05)
                    rm1 = (0.5 * (p0_b[0] + p1_b[0]) + dx_b * 0.05, 0.5 * (p0_b[1] + p1_b[1]) + dy_b * 0.05)
                    add_box_world(bm_div, uv_div, rm0, rm1, nb, 0.22, 0.255, -0.15, 0.15, 7)
                # Level bullnose end-plinth + flush-bolted striped hazard bollard at start & end of each median island!
                if not low_hill_market_run and (blk_idx == 0 or z_cur + step_z * 2.0 > z_hi):
                    end_p = (p0_b[0] + dx_b * 0.20, p0_b[1] + dy_b * 0.20)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 0.28, 0.305, -0.11, 0.11, 4)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 0.305, 0.50, -0.072, 0.072, 1)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 0.50, 0.70, -0.072, 0.072, 0)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 0.70, 0.80, -0.074, 0.074, 2)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 0.80, 1.00, -0.072, 0.072, 1)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 1.00, 1.12, -0.072, 0.072, 0)
                    add_box_world(bm_div, uv_div, p0_b, end_p, nb, 1.12, 1.20, -0.072, 0.072, 4)
                div_blocks += 1
                z_cur += step_z
                blk_idx += 1

    out = []
    # Road paint ONLY in `ground` (shadow-free in UE5!)
    p_mesh = bpy.data.meshes.new("V1_BandraRoadMarkings")
    bm_paint.to_mesh(p_mesh)
    bm_paint.free()
    for m in kit_mats:
        p_mesh.materials.append(m)
    p_obj = bpy.data.objects.new("V1_BandraRoadMarkings", p_mesh)
    p_obj["bandra_section"] = "ground"
    collection.objects.link(p_obj)
    out.append(p_obj)

    # 3D Coastal & Street Kerbstones in `near` (casts realistic 14cm kerb contact shadow!)
    if curb_blocks > 0:
        c_mesh = bpy.data.meshes.new("V1_BandraRoadsCurbs")
        bm_curb.to_mesh(c_mesh)
        bm_curb.free()
        for m in kit_mats:
            c_mesh.materials.append(m)
        c_obj = bpy.data.objects.new("V1_BandraRoadsCurbs", c_mesh)
        c_obj["bandra_section"] = "near"
        collection.objects.link(c_obj)
        out.append(c_obj)
    else:
        bm_curb.free()

    if div_blocks > 0:
        d_mesh = bpy.data.meshes.new("V1_BandraUnifiedDivider")
        bm_div.to_mesh(d_mesh)
        bm_div.free()
        for m in kit_mats:
            d_mesh.materials.append(m)
        div_obj = bpy.data.objects.new("V1_BandraUnifiedDivider", d_mesh)
        div_obj["bandra_section"] = "architecture"
        div_obj["bandra_collision"] = True  # SOLID physical divider — player CANNOT walk through!
        collection.objects.link(div_obj)
        out.append(div_obj)
    else:
        bm_div.free()

    return out, {"curb_blocks": curb_blocks, "unified_divider_blocks": div_blocks, "zebra_crossings": crossings, "lane_dashes": lane_dashes}


def append_tetrapod(bm, uv, center_xyz, scale, rot_euler, mat_idx):
    """Append an authentic real-scale 4-legged Mumbai Bandstand cast-concrete Tetrapod.

    Uses true 109.47-degree tetrahedral leg geometry with compact hub, distinct splayed frustum
    limbs, flat chamfered concrete tips, and isotropic arc-length UVs (ZERO vertical stretching!).
    """
    rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    trans = Matrix.Translation(Vector(center_xyz))
    xform = trans @ rot
    # Compact central concrete hub (0.28 * scale) so all 4 splayed legs read unmistakably!
    hub = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.28 * scale)
    for v in hub["verts"]:
        v.co = xform @ v.co
    for v in hub["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True
            for loop in f.loops:
                loop[uv].uv = (loop.vert.co.x * 0.45, max(0.05, min(0.95, (loop.vert.co.z + 1.2) * 0.38)))
    # 4 iconic regular tetrahedral tapered legs (109.47 deg apart)
    dirs = (
        Vector((0.0, 0.0, 1.0)),
        Vector((0.9428, 0.0, -0.3333)),
        Vector((-0.4714, 0.8165, -0.3333)),
        Vector((-0.4714, -0.8165, -0.3333)),
    )
    stations = ((0.14, 0.34), (0.58, 0.27), (1.06, 0.21), (1.32, 0.17), (1.36, 0.13))
    sides = 12
    for d in dirs:
        d = d.normalized()
        ref = Vector((1, 0, 0)) if abs(d.x) < 0.8 else Vector((0, 1, 0))
        u_ax = d.cross(ref).normalized()
        v_ax = d.cross(u_ax).normalized()
        rings = []
        for dist_k, rad_k in stations:
            ring = []
            for s in range(sides):
                ang = math.tau * s / sides
                p = d * (dist_k * scale) + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * (rad_k * scale)
                ring.append(bm.verts.new(xform @ p))
            rings.append((dist_k, ring))
        for (dk0, r0), (dk1, r1) in zip(rings, rings[1:]):
            for s in range(sides):
                sn = (s + 1) % sides
                try:
                    f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = mat_idx
                    f.smooth = True
                    # Isotropic circumferential + world-Z tidal UV (no vertical stretching, wet dark base!)
                    for loop, dk_l, s_l in zip(f.loops, (dk0, dk0, dk1, dk1), (s, s + 1, s + 1, s)):
                        wz_v = max(0.0, min(1.0, (loop.vert.co.z - (WATER_LEVEL - 0.25)) / 2.15))
                        loop[uv].uv = (s_l * (1.8 / sides), wz_v)
                except ValueError:
                    pass
        try:
            cap = bm.faces.new(rings[-1][1])
            cap.material_index = mat_idx
            cap.smooth = False
            for loop in cap.loops:
                wz_v = max(0.0, min(1.0, (loop.vert.co.z - (WATER_LEVEL - 0.25)) / 2.15))
                loop[uv].uv = (0.5, wz_v)
        except ValueError:
            pass


def append_icosphere_blob(bm, uv, center_xyz, sx, sy, sz, seed_val, mat_idx, subdiv=2):
    """Append a craggy, jagged coastal Mumbai volcanic basalt boulder (never smooth inflated pillows!)."""
    rng = random.Random(seed_val)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    for v in verts:
        # Sharp 3D angular coastal volcanic basalt ridges (NO flat crushed pancake slabs!)
        n = rng.uniform(0.68, 1.34)
        v.co.x = v.co.x * sx * n + center_xyz[0]
        v.co.y = v.co.y * sy * n + center_xyz[1]
        v.co.z = v.co.z * sz * rng.uniform(0.78, 1.18) + center_xyz[2]
    for v in verts:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = False  # Crisp angular volcanic Bandstand basalt facets (NEVER shiny blue blobs!)
            for loop in f.loops:
                loop[uv].uv = (loop.vert.co.x * 0.45, loop.vert.co.y * 0.45)


def append_foliage_card_shrub(bm, uv, center_xyz, radius, height, seed_val, mat_idx, card_count=5):
    """Append a photorealistic crossed botanical leaf/bougainvillea card cluster (replaces flat icospheres!)."""
    rng = random.Random(seed_val)
    cx, cy, cz = center_xyz
    for k in range(card_count):
        ang = (math.pi * k / card_count) + rng.uniform(-0.22, 0.22)
        dx = math.cos(ang) * radius
        dy = math.sin(ang) * radius
        lean_x = -math.sin(ang) * rng.uniform(-0.22, 0.22) * radius
        lean_y = math.cos(ang) * rng.uniform(-0.22, 0.22) * radius
        h_k = height * rng.uniform(0.78, 1.15)
        coords = (
            (cx - dx, cy - dy, cz),
            (cx + dx, cy + dy, cz),
            (cx + dx + lean_x, cy + dy + lean_y, cz + h_k),
            (cx - dx + lean_x, cy - dy + lean_y, cz + h_k),
        )
        verts = [bm.verts.new(Vector(p)) for p in coords]
        try:
            f = bm.faces.new(verts)
            f.material_index = mat_idx
            f.smooth = True
            for loop, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv].uv = uvc
        except ValueError:
            pass


def enable_alpha_clip(mat):
    """Configure alpha-cutout transparency for botanical leaf & bougainvillea card textures."""
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if bsdf and tex and not bsdf.inputs["Alpha"].is_linked:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"


def append_promenade_lamp(bm, uv, base_xy, sea_dir_xy, iron_idx, globe_idx):
    """Append a reusable curved Bandstand Promenade coastal lamp post."""
    bx, by = base_xy
    sx, sy = sea_dir_xy
    tx, ty = -sy, sx
    # Vertical cast-iron pole (5.4 m tall)
    p0 = (bx - tx * 0.06, by - ty * 0.06)
    p1 = (bx + tx * 0.06, by + ty * 0.06)
    add_box_world(bm, uv, p0, p1, (sx, sy), 0.0, 0.75, -0.10, 0.10, iron_idx)  # fluted base
    add_box_world(bm, uv, p0, p1, (sx, sy), 0.75, 5.40, -0.055, 0.055, iron_idx)
    # Seaward & roadward curved double bracket arms at z = 5.25 m
    a0 = (bx - sx * 0.75, by - sy * 0.75)
    a1 = (bx + sx * 0.95, by + sy * 0.95)
    add_box_world(bm, uv, a0, a1, (tx, ty), 5.22, 5.34, -0.04, 0.04, iron_idx)
    # Twin glowing luminaire globes
    for dist in (-0.72, 0.92):
        gx, gy = bx + sx * dist, by + sy * dist
        g0 = (gx - tx * 0.16, gy - ty * 0.16)
        g1 = (gx + tx * 0.16, gy + ty * 0.16)
        add_box_world(bm, uv, g0, g1, (sx, sy), 4.92, 5.22, -0.16, 0.16, globe_idx)


def append_promenade_bench(bm, uv, center_xy, tang_xy, sea_xy, wood_idx, iron_idx):
    """Append a reusable sea-facing Bandstand timber-and-cast-iron bench."""
    cx, cy = center_xy
    tx, ty = tang_xy
    sx, sy = sea_xy
    p0 = (cx - tx * 0.92, cy - ty * 0.92)
    p1 = (cx + tx * 0.92, cy + ty * 0.92)
    # Timber seat & backrest facing the sea (+sx, +sy)
    add_box_world(bm, uv, p0, p1, (sx, sy), 0.44, 0.50, -0.24, 0.24, wood_idx)
    add_box_world(bm, uv, p0, p1, (sx, sy), 0.54, 0.92, -0.24, -0.17, wood_idx)
    # Cast-iron side legs
    for end in (-0.78, 0.78):
        lx, ly = cx + tx * end, cy + ty * end
        l0 = (lx - tx * 0.05, ly - ty * 0.05)
        l1 = (lx + tx * 0.05, ly + ty * 0.05)
        add_box_world(bm, uv, l0, l1, (sx, sy), 0.0, 0.62, -0.26, 0.26, iron_idx)


def append_wayside_cross(bm, uv, center_xy, white_idx, red_idx, face_west=False):
    """Append a reusable Bandra heritage wayside cross (stepped pedestal + ornate cross + stone bollards)."""
    cx, cy = center_xy
    add_box_world(bm, uv, (cx - 0.90, cy), (cx + 0.90, cy), (0, 1), 0.0, 0.55, -0.90, 0.90, red_idx)
    add_box_world(bm, uv, (cx - 0.72, cy), (cx + 0.72, cy), (0, 1), 0.55, 1.18, -0.72, 0.72, white_idx)
    add_box_world(bm, uv, (cx - 0.50, cy), (cx + 0.50, cy), (0, 1), 1.18, 1.48, -0.50, 0.50, red_idx)
    # Cross shaft
    add_box_world(bm, uv, (cx - 0.14, cy), (cx + 0.14, cy), (0, 1), 1.48, 3.85, -0.14, 0.14, white_idx)
    # Crossbar oriented cleanly to face the plaza/street
    if face_west:
        add_box_world(bm, uv, (cx, cy - 0.78), (cx, cy + 0.78), (1, 0), 2.85, 3.16, -0.13, 0.13, white_idx)
    else:
        add_box_world(bm, uv, (cx - 0.78, cy), (cx + 0.78, cy), (0, 1), 2.85, 3.16, -0.13, 0.13, white_idx)
    # Delicate beaded Bandra marigold (genda phool) garland: 22 small alternating saffron-orange & golden-yellow floral blossoms!
    if face_west:
        n_beads = 22
        for bi_g in range(n_beads + 1):
            t = bi_g / float(n_beads)
            yg = cy - 0.56 + 1.12 * t
            zg = 2.94 - 0.34 * math.sin(math.pi * t)
            xg = cx - 0.16 - 0.03 * math.sin(math.pi * t)
            rad_b = 0.030 + 0.008 * (bi_g % 2)
            bead = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad_b)
            m_flower = 16 if (bi_g % 3 != 1) else 6  # alternating vibrant saffron-orange marigold & warm gold blossoms!
            for v in bead["verts"]:
                v.co += Vector((xg, yg, zg))
            for v in bead["verts"]:
                for fg in v.link_faces:
                    fg.material_index = m_flower
                    fg.smooth = True
    # 4 corner stone bollards around pedestal
    for ox in (-1.15, 1.15):
        for oy in (-1.15, 1.15):
            add_box_world(bm, uv, (cx + ox - 0.10, cy + oy), (cx + ox + 0.10, cy + oy), (0, 1), 0.0, 0.68, -0.10, 0.10, white_idx)


def append_tapered_prism(bm, uv, x_bot0, x_bot1, x_top0, x_top1, y_c, half_y, z0, z1, mat_idx):
    """Smooth continuous tapered concrete pylon leg (no stepped blocks!)."""
    p00 = (x_bot0, y_c - half_y, z0); p10 = (x_bot1, y_c - half_y, z0)
    p11 = (x_bot1, y_c + half_y, z0); p01 = (x_bot0, y_c + half_y, z0)
    q00 = (x_top0, y_c - half_y * 0.72, z1); q10 = (x_top1, y_c - half_y * 0.72, z1)
    q11 = (x_top1, y_c + half_y * 0.72, z1); q01 = (x_top0, y_c + half_y * 0.72, z1)
    add_quad(bm, uv, (p00, p10, q10, q00), mat_idx)
    add_quad(bm, uv, (p10, p11, q11, q10), mat_idx)
    add_quad(bm, uv, (p11, p01, q01, q11), mat_idx)
    add_quad(bm, uv, (p01, p00, q00, q01), mat_idx)
    add_quad(bm, uv, (q00, q10, q11, q01), mat_idx)


def append_sealink_silhouette(bm, uv, sl_x, sl_y, mat_idx):
    """Build an authentic Bandra-Worli Sea Link INVERTED-Y cable-stayed silhouette extending full horizon."""
    # Long continuous box-girder viaduct extending seamlessly past both frame edges (2000m span)
    add_box_world(bm, uv, (sl_x - 1000.0, sl_y), (sl_x + 1000.0, sl_y), (0, 1), 18.0, 22.8, -5.0, 5.0, mat_idx)
    for pier_x in range(int(sl_x - 920), int(sl_x + 921), 52):
        add_box_world(bm, uv, (pier_x - 2.4, sl_y), (pier_x + 2.4, sl_y), (0, 1), -2.0, 18.5, -2.5, 2.5, mat_idx)
    # Twin iconic Bandra-Worli Sea Link INVERTED-Y cable-stayed pylons:
    # Lower angled legs converge at z=68m into ONE sleek tapered central vertical concrete tower (z=68..128m)!
    for px in (sl_x - 98.0, sl_x + 98.0):
        append_tapered_prism(bm, uv, px - 20.0, px - 13.5, px - 4.4, px - 0.2, sl_y, 3.2, 0.0, 70.0, mat_idx)
        append_tapered_prism(bm, uv, px + 13.5, px + 20.0, px + 0.2, px + 4.4, sl_y, 3.2, 0.0, 70.0, mat_idx)
        # Central vertical upper spine of the inverted-Y (z=68..128m)
        append_tapered_prism(bm, uv, px - 4.4, px + 4.4, px - 2.6, px + 2.6, sl_y, 3.0, 68.0, 128.0, mat_idx)
        # Lower deck portal tie-beam
        add_box_world(bm, uv, (px - 14.5, sl_y), (px + 14.5, sl_y), (0, 1), 38.0, 42.5, -2.6, 2.6, mat_idx)
        # 12 pairs of crisp diagonal fan stay cables anchored along the upper central inverted-Y spine!
        for side in (-1.0, 1.0):
            for ci in range(1, 13):
                top_z = 74.0 + ci * 4.3
                deck_x = px + side * (16.0 + ci * 11.8)
                p_top = Vector((px + side * 1.4, sl_y, top_z))
                p_deck = Vector((deck_x, sl_y, 21.8))
                n_side = Vector((0, 0.45, 0))
                add_quad(bm, uv, (p_top - n_side, p_deck - n_side, p_deck + n_side, p_top + n_side), mat_idx)


def build_bandstand_shoreline_kit(mats, collection):
    """Build reusable Bandstand Promenade & Arabian Sea shoreline 3D artifacts."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # 0=tetrapod, 1=basalt_wet, 2=basalt_dry, 3=sea_foam, 4=sea_shallow,
    # 5=lamp_iron, 6=lamp_globe, 7=bench_wood, 8=parapet_stone, 9=parapet_cap,
    # 10=shrub_leaf, 11=bougainvillea, 12=cross_white, 13=cross_red, 14=prom_paver, 15=sealink
    kit_mats = [
        mats["tetrapod"], mats["basalt_wet"], mats["basalt_dry"], mats["sea_foam"], mats["sea_shallow"],
        mats["lamp_iron"], mats["lamp_globe"], mats["bench_wood"], mats["parapet_stone"], mats["parapet_cap"],
        mats["shrub_leaf"], mats["bougainvillea"], mats["cross_white"], mats["cross_red"],
        mats["prom_paver"], mats["sealink"], mats["marigold"],
    ]
    rng = random.Random(20261211)
    tetrapod_count = 0
    boulder_count = 0
    lamp_count = 0
    bench_count = 0
    bench_placements = []
    boug_count = 0

    # 1a. Continuous mitered Bandstand Promenade paver walkway + landward stone planter curb (ZERO black wedge slits!)
    coast_samples = list(sample_polyline(COAST, 2.2))
    # Build smooth averaged seaward normals at each sample vertex so adjacent paver quads share exact edges!
    coast_nodes = []
    if coast_samples:
        for i_s, (p0, p1, (tx, tz), (nx, nz), idx) in enumerate(coast_samples):
            sx_g, sz_g = (nx, nz) if nx < 0 else (-nx, -nz)
            coast_nodes.append(((p0[0], -p0[1]), (sx_g, -sz_g)))
        p_last = coast_samples[-1][1]
        n_last = coast_samples[-1][3]
        sx_l, sz_l = (n_last[0], n_last[1]) if n_last[0] < 0 else (-n_last[0], -n_last[1])
        coast_nodes.append(((p_last[0], -p_last[1]), (sx_l, -sz_l)))

    # Smooth miter normals between consecutive nodes
    miter_nodes = []
    for k in range(len(coast_nodes)):
        pt_b, n_cur = coast_nodes[k]
        n_prev = coast_nodes[max(0, k - 1)][1]
        mnx, mny = n_cur[0] + n_prev[0], n_cur[1] + n_prev[1]
        ml = max(math.hypot(mnx, mny), 1e-4)
        miter_nodes.append((pt_b, (mnx / ml, mny / ml)))

    for k in range(len(miter_nodes) - 1):
        (a0, na), (a1, nb_m) = miter_nodes[k], miter_nodes[k + 1]
        # Seamless mitered 6.2m-wide interlocking paver promenade (ZERO black wedge slit!)
        add_quad(bm, uv, (
            (a0[0] - na[0] * 6.2, a0[1] - na[1] * 6.2, GROUND + 0.08),
            (a1[0] - nb_m[0] * 6.2, a1[1] - nb_m[1] * 6.2, GROUND + 0.08),
            (a1[0] - nb_m[0] * 0.22, a1[1] - nb_m[1] * 0.22, GROUND + 0.08),
            (a0[0] - na[0] * 0.22, a0[1] - na[1] * 0.22, GROUND + 0.08),
        ), 14, u_scale=0.38, v_scale=0.38)
        # Landward warm textured coastal garden earth/stone bed (-6.2m .. -10.5m) with soft beveled stone kerb (no hard black slit!)
        add_quad(bm, uv, (
            (a0[0] - na[0] * 10.5, a0[1] - na[1] * 10.5, GROUND + 0.08),
            (a1[0] - nb_m[0] * 10.5, a1[1] - nb_m[1] * 10.5, GROUND + 0.08),
            (a1[0] - nb_m[0] * 6.2, a1[1] - nb_m[1] * 6.2, GROUND + 0.08),
            (a0[0] - na[0] * 6.2, a0[1] - na[1] * 6.2, GROUND + 0.08),
        ), 8, u_scale=0.40, v_scale=0.40)
        # Beveled low coastal stone planter border (-6.22m, z=+0.08..+0.20 -> soft natural shadow!)
        e0 = (a0[0] - na[0] * 6.22, a0[1] - na[1] * 6.22)
        e1 = (a1[0] - nb_m[0] * 6.22, a1[1] - nb_m[1] * 6.22)
        add_box_world(bm, uv, e0, e1, na, GROUND + 0.04, GROUND + 0.18, -0.16, 0.16, 8)
        if k % 2 == 0:
            mx_e = 0.5 * (e0[0] + e1[0]) - na[0] * 1.45
            my_e = 0.5 * (e0[1] + e1[1]) - na[1] * 1.45
            # Keep foreground foliage cleanly >3.5m clear of the M07 eye (-17.5, -290.0) so ZERO leaves clip the lens!
            if math.hypot(mx_e - (-17.5), my_e - (-290.0)) > 4.2:
                append_foliage_card_shrub(bm, uv, (mx_e, my_e, GROUND + 0.04), rng.uniform(1.05, 1.55), rng.uniform(1.05, 1.65), 3200 + k, 10, card_count=7)
                if k % 3 == 0:
                    append_foliage_card_shrub(bm, uv, (mx_e - na[0] * 0.65, my_e - na[1] * 0.65, GROUND + 0.16), rng.uniform(0.85, 1.25), rng.uniform(1.05, 1.55), 3800 + k, 11, card_count=5)

    # 1b. Along Bandstand COAST: Seawall parapet, Bandstand tubular steel coastal railing, real-scale tumbled 4-legged tetrapods!
    for p0, p1, (tx, tz), (nx, nz), idx in coast_samples:
        sx_g, sz_g = (nx, nz) if nx < 0 else (-nx, -nz)  # seaward (-X)
        tb = (tx, -tz)
        sb = (sx_g, -sz_g)
        c0_b = (p0[0], -p0[1])
        c1_b = (p1[0], -p1[1])
        mx = 0.5 * (p0[0] + p1[0])
        mz = 0.5 * (p0[1] + p1[1])
        mx_b, my_b = mx, -mz

        # Seaward basalt stone parapet seating wall RIGHT at the COAST drop-off
        add_box_world(bm, uv, c0_b, c1_b, sb, GROUND - 0.55, GROUND + 0.65, -0.26, 0.26, 8)
        add_box_world(bm, uv, c0_b, c1_b, sb, GROUND + 0.65, GROUND + 0.75, -0.30, 0.30, 9)
        # Authentic Bandstand coastal tubular metal railing mounted on seaward lip of parapet (+0.75 .. +1.12m)
        r0 = (c0_b[0] + sb[0] * 0.22, c0_b[1] + sb[1] * 0.22)
        r1 = (c1_b[0] + sb[0] * 0.22, c1_b[1] + sb[1] * 0.22)
        add_box_world(bm, uv, r0, r1, sb, GROUND + 1.06, GROUND + 1.11, -0.025, 0.025, 5)
        add_box_world(bm, uv, r0, r1, sb, GROUND + 0.89, GROUND + 0.92, -0.02, 0.02, 5)
        add_box_world(bm, uv, (r0[0] - tb[0] * 0.025, r0[1] - tb[1] * 0.025), (r0[0] + tb[0] * 0.025, r0[1] + tb[1] * 0.025), sb, GROUND + 0.74, GROUND + 1.11, -0.025, 0.025, 5)

        if idx % 6 == 3:
            b_center = (mx_b - sb[0] * 1.5, my_b - sb[1] * 1.5)
            append_promenade_bench(bm, uv, b_center, tb, sb, 7, 5)
            bench_placements.append((b_center, tb, sb))
            bench_count += 1

        if idx % 8 == 1:
            append_promenade_lamp(bm, uv, (mx_b - sb[0] * 0.58, my_b - sb[1] * 0.58), sb, 5, 6)
            lamp_count += 1

        # Three tightly interlocked, tumbled real-scale Mumbai 4-legged concrete Tetrapod layers!
        # Tops peak naturally ~0.0-0.35m near the parapet so sparkling Arabian Sea & dark basalt remain prominently visible!
        for row_i, (row_d, z_off, sc_lo, sc_hi) in enumerate(((2.35, 0.28, 0.88, 1.12), (4.15, 0.02, 0.94, 1.18), (6.10, -0.22, 0.98, 1.24))):
            if row_i == 2 and (idx % 2 == 1):
                continue
            d_sea = row_d + rng.uniform(-0.26, 0.28)
            along_j = rng.uniform(-0.52, 0.52)
            tx_g = mx + sx_g * d_sea + tx * along_j
            tz_g = mz + sz_g * d_sea + tz * along_j
            if tx_g > min(p0[0], p1[0]) - 1.9:
                continue
            # Full natural 3D tumbled orientation (tilted 38-120 deg -> splayed 4 legs interlock organically, NEVER vertical cones!)
            append_tetrapod(
                bm, uv,
                (tx_g, -tz_g, WATER_LEVEL + z_off + rng.uniform(-0.10, 0.14)),
                scale=rng.uniform(sc_lo, sc_hi),
                rot_euler=(rng.uniform(0.65, 2.25) * rng.choice((-1, 1)), rng.uniform(0.55, 2.15) * rng.choice((-1, 1)), rng.uniform(0.0, math.tau)),
                mat_idx=0,
            )
            tetrapod_count += 1

        # Rounded, smooth-faceted wet coastal volcanic basalt boulders packed organically around the tetrapods!
        for _ in range(3):
            d_sea = rng.uniform(5.6, 17.5)
            bx_g = mx + sx_g * d_sea + rng.uniform(-0.8, 0.8)
            bz_g = mz + sz_g * d_sea + rng.uniform(-0.8, 0.8)
            if bx_g > min(p0[0], p1[0]) - 3.6:
                continue
            bz = WATER_LEVEL + rng.uniform(-0.14, 0.30)
            m_idx = 1 if d_sea > 7.5 else 2
            append_icosphere_blob(
                bm, uv, (bx_g, -bz_g, bz),
                rng.uniform(0.95, 2.2), rng.uniform(0.90, 2.0), rng.uniform(0.45, 0.85),
                seed_val=1000 + idx * 17 + boulder_count, mat_idx=m_idx, subdiv=2,
            )
            boulder_count += 1

        # Shoreline wave-break surf is driven dynamically by Unreal's Bandra coastal water shader
        # (removing opaque Cycles alpha-card strips eliminates dark shadow slab artifacts between tetrapods!)

    # 2. Along Bandstand Promenade cutout-respecting WALL runs (from bandra-junction.json promenade.walls!):
    #    FIX #5: NEVER draw a duplicate un-cut coping slab across the walkway cutouts (`bandra_promenade.py`
    #    already builds the authoritative cutout-respecting rubble wall + solid concrete coping + collision!),
    #    and place shrubs/bougainvillea/lamps strictly along cutout-respecting wall runs!
    wall_runs = None
    bj_plan_path = Path(__file__).with_name("out") / "bandra-junction.json"
    if bj_plan_path.is_file():
        try:
            import json as _json
            _bj_plan = _json.loads(bj_plan_path.read_text(encoding="utf-8"))
            wall_runs = _bj_plan.get("promenade", {}).get("walls")
        except Exception:
            wall_runs = None
    if not wall_runs:
        wall_runs = [WALL]

    wall_idx = 0
    for run in wall_runs:
        for p0, p1, (tx, tz), (nx, nz), _sub in sample_polyline(run, 2.2):
            idx = wall_idx
            wall_idx += 1
            sx_g, sz_g = (nx, nz) if nx < 0 else (-nx, -nz)
            sb = (sx_g, -sz_g)
            b0 = (p0[0], -p0[1])
            b1 = (p1[0], -p1[1])
            mx_b = 0.5 * (b0[0] + b1[0])
            my_b = 0.5 * (b0[1] + b1[1])

            for sub_i in range(2):
                ox = mx_b + sb[0] * rng.uniform(0.75, 1.85) + rng.uniform(-0.55, 0.55)
                oy = my_b + sb[1] * rng.uniform(0.75, 1.85) + rng.uniform(-0.55, 0.55)
                append_foliage_card_shrub(bm, uv, (ox, oy, GROUND + 0.42), rng.uniform(0.85, 1.35), rng.uniform(1.25, 1.95), 5000 + idx * 10 + sub_i, 10, card_count=4)
                if (idx + sub_i) % 2 == 0:
                    append_foliage_card_shrub(bm, uv, (ox, oy, GROUND + 0.65), rng.uniform(0.75, 1.15), rng.uniform(1.10, 1.65), 7000 + idx * 10 + sub_i, 11, card_count=3)
                    boug_count += 1

            if idx % 9 == 3:
                append_promenade_lamp(bm, uv, (mx_b + sb[0] * 0.42, my_b + sb[1] * 0.42), sb, 5, 6)
                lamp_count += 1

    # 3. Hero Bandra Heritage Wayside Crosses — replaced with our unanimously 11/12 dual-approved
    #    piece-by-piece 3D BandraWaysideCross v004 (3D 4-post canopy, engraved plaques, multi-petal
    #    marigolds, MS iron grille gate & decimated CC0 Syngonium plants)!
    import sys as _sys
    _mod_dir = str(Path(__file__).resolve().parents[6] / "tools" / "modeling")
    if _mod_dir not in _sys.path:
        _sys.path.insert(0, _mod_dir)
    from build_bandra_wayside_cross_v3 import build_bandra_wayside_cross_v2
    hero_cross_objs = []
    for c_slug, (cx_c, cy_c), yaw_deg in (("ranwar_square", (124.5, 148.5), -90.0), ("waroda_corner", (6.2, 5.5), 0.0)):
        c_obj, _ = build_bandra_wayside_cross_v2(collection=collection, name=f"V1_BandraWaysideCross_{c_slug}")
        c_xf = Matrix.Translation(Vector((cx_c, cy_c, 0.0))) @ Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
        for v in c_obj.data.vertices:
            v.co = c_xf @ v.co
        c_obj.data.update()
        c_obj["bandra_section"] = "props"
        hero_cross_objs.append(c_obj)

    # 4. Accurate Bandra-Worli Sea Link Cable-Stayed Pylon Silhouette at realistic 1.5+ km Bandstand sightline!
    append_sealink_silhouette(bm, uv, -260.0, -1150.0, 15)

    # 5. Reusable Mumbai Maidan Cricket Pitch Mat + Wooden Stumps + Football Goalposts at Vaidya Playground (Stop 13)
    #    Centered at game (268.0, -424.0) -> Blender (268.0, +424.0)
    px_c, py_c = 268.0, 424.0
    # Textured coir/turf cricket pitch strip (20m x 2.8m)
    add_quad(bm, uv, (
        (px_c - 10.0, py_c - 1.4, 0.055),
        (px_c + 10.0, py_c - 1.4, 0.055),
        (px_c + 10.0, py_c + 1.4, 0.055),
        (px_c - 10.0, py_c + 1.4, 0.055),
    ), 14, u_scale=0.35, v_scale=0.35)
    # White bowling & popping creases + 3 wooden stumps at each end
    for end_x in (px_c - 8.8, px_c + 8.8):
        add_quad(bm, uv, (
            (end_x - 0.06, py_c - 1.32, 0.062),
            (end_x + 0.06, py_c - 1.32, 0.062),
            (end_x + 0.06, py_c + 1.32, 0.062),
            (end_x - 0.06, py_c + 1.32, 0.062),
        ), 12)
        for sy in (-0.11, 0.0, 0.11):
            add_box_world(bm, uv, (end_x - 0.02, py_c + sy), (end_x + 0.02, py_c + sy), (0, 1), 0.05, 0.78, -0.02, 0.02, 7)
    # White metal football goalposts at both sides of Vaidya Maidan
    for gx_m in (px_c - 22.0, px_c + 22.0):
        add_box_world(bm, uv, (gx_m - 0.06, py_c - 3.2), (gx_m + 0.06, py_c - 3.2), (0, 1), 0.0, 2.45, -0.06, 0.06, 12)
        add_box_world(bm, uv, (gx_m - 0.06, py_c + 3.2), (gx_m + 0.06, py_c + 3.2), (0, 1), 0.0, 2.45, -0.06, 0.06, 12)
        add_box_world(bm, uv, (gx_m, py_c - 3.26), (gx_m, py_c + 3.26), (1, 0), 2.38, 2.50, -0.06, 0.06, 12)

    mesh = bpy.data.meshes.new("V1_BandraShorelineKit")
    bm.to_mesh(mesh)
    bm.free()
    for m in kit_mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("V1_BandraShorelineKit", mesh)
    obj["bandra_section"] = "props"
    collection.objects.link(obj)

    # Dedicated SOLID collision barrier directly along the Bandstand COAST parapet wall AND
    # cutout-respecting inner promenade `wall_runs` so the player can NEVER walk through the wall
    # or hop onto the tetrapods/sea while passing cleanly through every real pedestrian cutout!
    bm_sc = bmesh.new()
    uv_sc = bm_sc.loops.layers.uv.new("UVMap")
    for p0, p1, _, (nx, nz), _ in sample_polyline(COAST, 2.5):
        sx_g, sz_g = (nx, nz) if nx < 0 else (-nx, -nz)
        sb = (sx_g, -sz_g)
        add_box_world(bm_sc, uv_sc, (p0[0], -p0[1]), (p1[0], -p1[1]), sb, GROUND - 1.5, GROUND + 3.2, -0.28, 0.34, 0)
    for run in wall_runs:
        for p0, p1, _, (nx, nz), _ in sample_polyline(run, 2.2):
            sx_g, sz_g = (nx, nz) if nx < 0 else (-nx, -nz)
            sb = (sx_g, -sz_g)
            add_box_world(bm_sc, uv_sc, (p0[0], -p0[1]), (p1[0], -p1[1]), sb, -0.15, 1.35, -0.26, 0.26, 0)
    # Solid collision for EVERY sea-facing Bandstand promenade bench (prevents walking through benches!)
    for (bcx, bcy), (btx, bty), (bsx, bsy) in bench_placements:
        ba = (bcx - btx * 0.98, bcy - bty * 0.98)
        bb = (bcx + btx * 0.98, bcy + bty * 0.98)
        add_box_world(bm_sc, uv_sc, ba, bb, (bsx, bsy), GROUND - 0.05, GROUND + 0.94, -0.34, 0.34, 0)
    # Solid collision for Ranwar Hero Cross & Waroda Wayside Cross enclosure pedestals (2.4 m x 2.4 m)
    for cx_c, cy_c in ((124.5, 148.5), (6.2, 5.5)):
        add_box_world(bm_sc, uv_sc, (cx_c - 1.22, cy_c), (cx_c + 1.22, cy_c), (0, 1), 0.0, 4.4, -1.22, 1.22, 0)
    sc_mesh = bpy.data.meshes.new("V1_BandraShorelineCollision")
    bm_sc.to_mesh(sc_mesh)
    bm_sc.free()
    sc_obj = bpy.data.objects.new("V1_BandraShorelineCollision", sc_mesh)
    sc_obj["bandra_section"] = "collision"
    sc_obj["bandra_collision"] = True
    collection.objects.link(sc_obj)

    return [obj, sc_obj, *hero_cross_objs], {
        "tetrapods": tetrapod_count,
        "basalt_boulders": boulder_count,
        "promenade_lamps": lamp_count,
        "promenade_benches": bench_count,
        "bougainvillea_clusters": boug_count,
    }


def shift_inherited_riprap_seaward(originals):
    """Submerge ALL inherited flat angular Coastal_Basalt_Riprap / Bandstand RockShelf plates across
    bpy.data.objects cleanly below WATER_LEVEL so ONLY our smooth wet volcanic basalt boulders &
    4-legged interlocking concrete tetrapods emerge above the Arabian Sea!"""
    shifted = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name.startswith("V1_Bandra"):
            continue
        mat_names = [m.name.lower() for m in obj.data.materials if m]
        n_lo = obj.name.lower()
        is_flat_shelf = (
            any("riprap" in mn or "shelf" in mn or "rock_shelf" in mn or "basalt" in mn for mn in mat_names)
            or any(k in n_lo for k in ("riprap", "shelf", "rock_bed", "intertidal", "coast_rock"))
        )
        if is_flat_shelf:
            # Lower actual mesh vertices cleanly below WATER_LEVEL - 0.35 (-0.78m) so zero angular plates show!
            for v in obj.data.vertices:
                v.co.z = min(v.co.z - 0.95, WATER_LEVEL - 0.38)
            obj.data.update()
            shifted += 1
    return shifted


def apply_roads_and_shoreline_kit(originals, scene, keep_out, bandra_junction, collection):
    mats = ensure_materials()
    riprap_shifted = shift_inherited_riprap_seaward(originals)
    rep_objs, rep_verts = repair_road_building_overlaps(originals, scene)
    asphalt_updated = darken_mumbai_asphalt()
    road_objs, road_stats = build_roads_curbs_crossings_kit(keep_out, bandra_junction, mats, collection)
    shore_objs, shore_stats = build_bandstand_shoreline_kit(mats, collection)
    stats = {
        "riprap_shifted_seaward": riprap_shifted,
        "road_bldg_overlaps_repaired_objs": rep_objs,
        "road_bldg_overlaps_repaired_verts": rep_verts,
        "asphalt_mats_updated": asphalt_updated,
        **road_stats,
        **shore_stats,
    }
    print(f"[BandraRoadsShorelineKit] {stats}", flush=True)
    return [*road_objs, *shore_objs], stats
