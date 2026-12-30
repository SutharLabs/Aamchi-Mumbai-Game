"""True 3D Mumbai Bandra Shopfront, Illuminated Signboard Cabinet, Ribbed Corrugated
Shutter & Reusable Repo-Asset Placement Kit.

Replaces flat 2D shop fascia bands with true 3D depth:
  1. 3D Extruded Brushed-Aluminum Illuminated Signboard Cabinets (0.20 m deep + bezel
     + twin angled 3D gooseneck lamps + realistic Bandra logos & bilingual text)
  2. True 3D Ribbed Corrugated Rolling Shutters (actual 3D horizontal slats + side
     guide channels + bottom lock bar + 3D top shutter roll hood)
  3. True 3D Tubular-Steel Canopy Awning Support Struts & Ribbed Tin Roof
  4. Reused Repo Assets (GameDevAssets urban-street-cc0 rooftop water tanks & condensers,
     MumbaiAtm.glb, and BEST outdoor electrical feeder pillars — ground props get solid collision!)
"""

import math
from pathlib import Path
import random
import re

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from chapel_dental_frontage import WAY_ID as DENTAL_WAY
from common import pbr
from ranwar_east_retail_frontages import MISU_WAY
from ranwar_junction_shop_signs import JEFF_WAY
from ranwar_mural_sites import reserved_wall


PROTECTED_WAYS = {357472313, 360291657, 511064344, 1227731049, 255362025, 1019698315, 541428940}
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")

# Each listed bay is fitted along its mapped facade edge. Its full sill, room
# display and signage clear the exported carriageway and the 16 cm edge margin.
# The neighboring bays keep their original openings and widths.
ROAD_FIT_BAYS = {
    255363737: (0, ((8.20, 6.45), (6.43, 13.76)), 2.45, 7.09, 0.24),       # Hill Road / Kobe
    255363746: (2, ((15.10, -497.15), (1.95, -495.04)), 8.86, 11.08, 0.22), # Hill Road / clipped corner storefront
    913464148: (0, ((139.64, -341.80), (149.94, -337.12)), 2.19, 5.57, 0.24),  # Waroda / Van-des Villa approach
    1421889453: (0, ((208.48, -295.83), (208.80, -302.92)), 0.40, 5.51, 0.24), # Vessaoker Villa
}


def _fit_shop_bay(way, index, a_xz, b_xz, start, end):
    fit = ROAD_FIT_BAYS.get(way)
    if fit is None or index != fit[0]:
        return start, end, 1.0
    _, edge, fit_start, fit_end, depth_scale = fit
    if max(math.dist(a_xz, edge[0]), math.dist(b_xz, edge[1])) > 0.03:
        raise ValueError(f"Review the road clearance for the changed storefront edge on way {way}.")
    if fit_start < start - 0.04 or fit_end > end + 0.04:
        raise ValueError(f"Review the clear storefront span on way {way} against the neighboring bay.")
    return fit_start, fit_end, depth_scale


def _compress_shop_projection(bm, first_vertex, a_xz, normal, scale):
    """Fit a complete bay to its surveyed curb without changing its wall plane or UVs."""
    bm.verts.ensure_lookup_table()
    nx, ny = normal
    for index in range(first_vertex, len(bm.verts)):
        point = bm.verts[index].co
        depth = (point.x - a_xz[0]) * nx + (point.y + a_xz[1]) * ny
        if depth > 0.0:
            shift = depth * (1.0 - scale)
            point.x -= nx * shift
            point.y -= ny * shift


def _balcony_door_has_wall(shell, center, tangent, outward, sill, roads, clearance):
    """Keep the complete door and threshold on its surviving wall run."""
    span = np.array((-.65, 0.0, .65))[:, None]
    jambs = np.asarray(center) + span * tangent
    bounds = np.concatenate((jambs - .022 * outward, jambs + .18 * outward))
    distance = roads.batch_edge_distance(bounds)
    if np.any(distance < .12):
        return False
    if clearance is not None and np.min(distance) < 2.5 and any(clearance.contains_point(point) for point in bounds):
        return False
    inverse = shell.matrix_world.inverted_safe()
    normal = Vector((outward[0], -outward[1], 0.0))
    inward = (inverse.to_3x3() @ -normal).normalized()
    for x, z in jambs:
        # Check the fitted position above the slab, clear of the top and step caps.
        station = Vector((x, -z, sill + .24)) + normal * .10
        hit, point, _, _ = shell.ray_cast(inverse @ station, inward, distance=.24)
        if not hit or abs((shell.matrix_world @ point - station).dot(normal) + .10) > .025:
            return False
    return True


def _add_quad(bm, uv, coords, mat_idx, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
    verts = [bm.verts.new(Vector(p)) for p in coords]
    try:
        f = bm.faces.new(verts)
        f.material_index = mat_idx
        for loop, uvc in zip(f.loops, uvs):
            loop[uv].uv = uvc
        return f
    except ValueError:
        return None


def _add_box(bm, uv, p0, p1, n_out, z0, z1, d0, d1, mat_idx):
    ax, ay = p0
    bx, by = p1
    nx, ny = n_out
    a0, b0 = (ax + nx * d0, ay + ny * d0), (bx + nx * d0, by + ny * d0)
    a1, b1 = (ax + nx * d1, ay + ny * d1), (bx + nx * d1, by + ny * d1)
    _add_quad(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    _add_quad(bm, uv, ((a0[0], a0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1), (a1[0], a1[1], z1)), mat_idx)
    _add_quad(bm, uv, ((a1[0], a1[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0), (a0[0], a0[1], z0)), mat_idx)
    _add_quad(bm, uv, ((a0[0], a0[1], z0), (a1[0], a1[1], z0), (a1[0], a1[1], z1), (a0[0], a0[1], z1)), mat_idx)
    _add_quad(bm, uv, ((b1[0], b1[1], z0), (b0[0], b0[1], z0), (b0[0], b0[1], z1), (b1[0], b1[1], z1)), mat_idx)


def _append_3d_shopboard_floodlight(bm, uv, a_xz, tx, tz, n_b, sc, z_mount, frame_idx, lamp_idx, arm_idx=None):
    """Build a true 3D Mumbai Bandra under-canopy shopboard gooseneck LED floodlight assembly:
      - Mounted strictly BELOW the z=3.22m concrete chajja canopy (ZERO canopy clipping!)
      - Bolted brushed-steel flange plate on upper signboard bezel (z = z_mount - 0.04)
      - Sweeping 3D curved brushed-steel gooseneck conduit arm projecting +0.58m cleanly out in open air
        in front of the signboard (d = 0.32 -> 0.90m, z = z_mount - 0.02 -> z_mount - 0.22)
      - Tilted 45-deg die-cast matte-black aluminum LED floodlight housing with 3 cooling fins +
        recessed downward/inward glowing warm-white LED diffuser lens aiming squarely onto the board!
    """
    nx, ny = n_b
    arm_mat = frame_idx if arm_idx is None else arm_idx

    def pt_local(along_off, depth, z_val):
        gx = a_xz[0] + tx * (sc + along_off)
        gy = -(a_xz[1] + tz * (sc + along_off))
        return (gx + nx * depth, gy + ny * depth, z_val)

    # 1. Bolted brushed-steel mounting flange tucked cleanly BELOW the z=3.22m canopy slab!
    z_fl = z_mount - 0.04
    fa = (a_xz[0] + tx * (sc - 0.055), -(a_xz[1] + tz * (sc - 0.055)))
    fb = (a_xz[0] + tx * (sc + 0.055), -(a_xz[1] + tz * (sc + 0.055)))
    _add_box(bm, uv, fa, fb, n_b, z_fl - 0.045, z_fl + 0.045, 0.28, 0.35, arm_mat)

    # 2. Prominent 3D curved brushed-steel gooseneck conduit arm sweeping OUT +0.58m in open air
    #    completely underneath the z=3.22m canopy slab so the entire arm & head silhouette clearly day & night!
    arm_pts = (
        (0.33, z_fl + 0.005),
        (0.48, z_fl + 0.028),
        (0.66, z_fl + 0.005),
        (0.81, z_fl - 0.065),
        (0.90, z_fl - 0.165),
    )
    r_arm = 0.024
    for (d0, z0_a), (d1, z1_a) in zip(arm_pts, arm_pts[1:]):
        dd, dz = d1 - d0, z1_a - z0_a
        dl = max(math.hypot(dd, dz), 1e-4)
        pd, pz = -dz / dl * r_arm, dd / dl * r_arm
        c0 = [
            pt_local(-r_arm, d0 - pd, z0_a - pz), pt_local( r_arm, d0 - pd, z0_a - pz),
            pt_local( r_arm, d0 + pd, z0_a + pz), pt_local(-r_arm, d0 + pd, z0_a + pz),
        ]
        c1 = [
            pt_local(-r_arm, d1 - pd, z1_a - pz), pt_local( r_arm, d1 - pd, z1_a - pz),
            pt_local( r_arm, d1 + pd, z1_a + pz), pt_local(-r_arm, d1 + pd, z1_a + pz),
        ]
        for k in range(4):
            kn = (k + 1) % 4
            _add_quad(bm, uv, (c0[k], c0[kn], c1[kn], c1[k]), arm_mat)

    # 3. Tilted 45-deg die-cast matte-black aluminum LED floodlight housing hanging cleanly in front of board!
    hc_d, hc_z = 0.90, z_fl - 0.185
    tilt = math.radians(45.0)
    ln_d, ln_z = -math.cos(tilt), -math.sin(tilt)
    ft_d, ft_z =  math.sin(tilt), -math.cos(tilt)
    hw, hh, ht = 0.135, 0.082, 0.032

    def hpt(u_w, u_h, u_t):
        return pt_local(u_w, hc_d + ft_d * u_h + ln_d * u_t, hc_z + ft_z * u_h + ln_z * u_t)

    # Back/outer dark aluminum casing + 4 chamfered side bezel walls
    b00, b10, b11, b01 = hpt(-hw, -hh, -ht), hpt(hw, -hh, -ht), hpt(hw, hh, -ht), hpt(-hw, hh, -ht)
    f00, f10, f11, f01 = hpt(-hw, -hh,  ht), hpt(hw, -hh,  ht), hpt(hw, hh,  ht), hpt(-hw, hh,  ht)
    _add_quad(bm, uv, (b00, b01, b11, b10), frame_idx)
    _add_quad(bm, uv, (b00, b10, f10, f00), frame_idx)
    _add_quad(bm, uv, (b10, b11, f11, f10), frame_idx)
    _add_quad(bm, uv, (b11, b01, f01, f11), frame_idx)
    _add_quad(bm, uv, (b01, b00, f00, f01), frame_idx)
    # 3 raised cooling heatsink ribs on outer back of die-cast floodlight casing
    for rib_w in (-0.062, 0.0, 0.062):
        r0 = hpt(rib_w - 0.009, -hh * 0.85, -ht)
        r1 = hpt(rib_w + 0.009, -hh * 0.85, -ht - 0.018)
        r2 = hpt(rib_w + 0.009,  hh * 0.85, -ht - 0.018)
        r3 = hpt(rib_w - 0.009,  hh * 0.85, -ht)
        _add_quad(bm, uv, (r0, r1, r2, r3), frame_idx)
    # Recessed downward-facing glowing LED diffuser lens inset inside dark bezel!
    l00, l10, l11, l01 = hpt(-hw * 0.84, -hh * 0.80, ht + 0.003), hpt(hw * 0.84, -hh * 0.80, ht + 0.003), hpt(hw * 0.84, hh * 0.80, ht + 0.003), hpt(-hw * 0.84, hh * 0.80, ht + 0.003)
    _add_quad(bm, uv, (l00, l10, l11, l01), lamp_idx)


def append_3d_signboard_cabinet(bm, uv, a_xz, tx, tz, n_b, s0, s1, z0, z1, frame_idx, sign_idx, lamp_idx):
    """Build a true 3D aluminum-framed illuminated Mumbai shop signboard cabinet seated directly
    on the shutter-header zone (z=2.50..3.21m, d=0.04..0.30m) with curved 3D gooseneck arms and
    downward-angled die-cast LED floodlight fixtures aiming cleanly onto the signboard face!"""
    pa = (a_xz[0] + tx * s0, -(a_xz[1] + tz * s0))
    pb = (a_xz[0] + tx * s1, -(a_xz[1] + tz * s1))
    # Extruded aluminum cabinet box seated flush to wall and proud past L2_shop_fascias (d = 0.0 .. 0.30m)
    _add_box(bm, uv, pa, pb, n_b, z0, z1, 0.0, 0.30, frame_idx)
    # 3D raised outer metallic bezel strips (top & bottom, staying strictly <= z1 so canopy never clips!)
    _add_box(bm, uv, pa, pb, n_b, z1 - 0.045, z1, 0.28, 0.34, frame_idx)
    _add_box(bm, uv, pa, pb, n_b, z0, z0 + 0.045, 0.28, 0.34, frame_idx)
    # Side 3D metallic bezel pillars
    for sx_b in (s0, s1 - 0.045):
        sa_b = (a_xz[0] + tx * sx_b, -(a_xz[1] + tz * sx_b))
        sb_b = (a_xz[0] + tx * (sx_b + 0.045), -(a_xz[1] + tz * (sx_b + 0.045)))
        _add_box(bm, uv, sa_b, sb_b, n_b, z0, z1, 0.28, 0.34, frame_idx)
    # Crisp UV-mapped 3D front logo/signboard face recessed neatly inside the aluminum bezel
    pa_i = (a_xz[0] + tx * (s0 + 0.045), -(a_xz[1] + tz * (s0 + 0.045)))
    pb_i = (a_xz[0] + tx * (s1 - 0.045), -(a_xz[1] + tz * (s1 - 0.045)))
    nx, ny = n_b
    _add_quad(bm, uv, (
        (pa_i[0] + nx * 0.308, pa_i[1] + ny * 0.308, z0 + 0.045),
        (pb_i[0] + nx * 0.308, pb_i[1] + ny * 0.308, z0 + 0.045),
        (pb_i[0] + nx * 0.308, pb_i[1] + ny * 0.308, z1 - 0.045),
        (pa_i[0] + nx * 0.308, pa_i[1] + ny * 0.308, z1 - 0.045),
    ), sign_idx)
    # Exactly 2 true-3D under-canopy curved gooseneck floodlights per signboard at 1/4 and 3/4 width
    # matching the twin scalloped pools in M_RanwarLitShopSign and paired hero SpotLights in Unreal!
    span = s1 - s0
    for frac in (0.25, 0.75):
        _append_3d_shopboard_floodlight(bm, uv, a_xz, tx, tz, n_b, s0 + span * frac, z1, frame_idx, lamp_idx, arm_idx=20)


def append_3d_open_shop_interior(bm, uv, a_xz, tx, tz, n_b, s0, s1, z0, z1, frame_idx, slat_idx, lit_idx, wood_idx, step_idx, paver_idx=None):
    """Build an OPEN midday Mumbai Bandra shopfront with 24cm Bandra otla plinth, seamless brick footpath apron,
    rolled-up shutter, warm-lit matched interior display backdrop, counter & doorway!"""
    # Authentic 24 cm Bandra masonry/granite shopfront otla plinth + lower step (brick footpath apron is built wall-wide!)
    sa = (a_xz[0] + tx * (s0 - 0.18), -(a_xz[1] + tz * (s0 - 0.18)))
    sb = (a_xz[0] + tx * (s1 + 0.18), -(a_xz[1] + tz * (s1 + 0.18)))
    _add_box(bm, uv, sa, sb, n_b, 0.0, 0.24, 0.0, 0.54, step_idx)
    _add_box(bm, uv, sa, sb, n_b, 0.0, 0.14, 0.54, 0.86, step_idx)
    # Proud dark aluminum shopfront frame strictly <= z1 (NEVER pokes up over z_bot=2.52 signboard!)
    for sx in (s0, s1 - 0.08):
        ta = (a_xz[0] + tx * sx, -(a_xz[1] + tz * sx))
        tb = (a_xz[0] + tx * (sx + 0.08), -(a_xz[1] + tz * (sx + 0.08)))
        _add_box(bm, uv, ta, tb, n_b, z0, z1, 0.06, 0.28, frame_idx)
    ha = (a_xz[0] + tx * (s0 - 0.02), -(a_xz[1] + tz * (s0 - 0.02)))
    hb = (a_xz[0] + tx * (s1 + 0.02), -(a_xz[1] + tz * (s1 + 0.02)))
    # Top rolled shutter drum hood tucked STRICTLY INSIDE [z1-0.22 .. z1] — ZERO overlap with signboard above!
    _add_box(bm, uv, ha, hb, n_b, z1 - 0.20, z1, 0.06, 0.30, frame_idx)
    # Half-rolled corrugated shutter lip below hood
    pa = (a_xz[0] + tx * (s0 + 0.07), -(a_xz[1] + tz * (s0 + 0.07)))
    pb = (a_xz[0] + tx * (s1 - 0.07), -(a_xz[1] + tz * (s1 - 0.07)))
    _add_box(bm, uv, pa, pb, n_b, z1 - 0.36, z1 - 0.19, 0.12, 0.22, slat_idx)
    # Illuminated interior display backdrop quad UV-mapped cleanly with matched Mumbai shop interior texture!
    nx, ny = n_b
    _add_quad(bm, uv, (
        (pa[0] + nx * 0.125, pa[1] + ny * 0.125, z0),
        (pb[0] + nx * 0.125, pb[1] + ny * 0.125, z0),
        (pb[0] + nx * 0.125, pb[1] + ny * 0.125, z1 - 0.35),
        (pa[0] + nx * 0.125, pa[1] + ny * 0.125, z1 - 0.35),
    ), lit_idx)
    # 3D foreground wooden service counter + glass showcase vitrine + 3D stocked display jars/boxes + doorway mullion!
    span = s1 - s0 - 0.16
    ca = (a_xz[0] + tx * (s0 + 0.08), -(a_xz[1] + tz * (s0 + 0.08)))
    cb = (a_xz[0] + tx * (s0 + 0.08 + span * 0.58), -(a_xz[1] + tz * (s0 + 0.08 + span * 0.58)))
    _add_box(bm, uv, ca, cb, n_b, z0, z0 + 0.84, 0.13, 0.44, wood_idx)
    _add_box(bm, uv, ca, cb, n_b, z0 + 0.84, z0 + 0.90, 0.13, 0.48, frame_idx)
    # Clean stainless steel display tray strictly in food shops (ZERO crude icosphere domes or pharmacy bowls!)
    if lit_idx in (6, 7, 11, 14, 16):
        for mi in range(2):
            ms0 = s0 + 0.16 + mi * (span * 0.25)
            ta_f = (a_xz[0] + tx * ms0, -(a_xz[1] + tz * ms0))
            tb_f = (a_xz[0] + tx * (ms0 + span * 0.20), -(a_xz[1] + tz * (ms0 + span * 0.20)))
            _add_box(bm, uv, ta_f, tb_f, n_b, z0 + 0.90, z0 + 0.98, 0.16, 0.42, frame_idx)
    _add_box(bm, uv, ca, cb, n_b, z0 + 1.48, z0 + 1.54, 0.13, 0.30, wood_idx)
    # Aluminum glazed doorway mullion separating counter & open entrance
    ma = (a_xz[0] + tx * (s0 + 0.08 + span * 0.58), -(a_xz[1] + tz * (s0 + 0.08 + span * 0.58)))
    mb = (a_xz[0] + tx * (s0 + 0.15 + span * 0.58), -(a_xz[1] + tz * (s0 + 0.15 + span * 0.58)))
    _add_box(bm, uv, ma, mb, n_b, z0, z1 - 0.35, 0.14, 0.28, frame_idx)


def append_3d_corrugated_shutter(bm, uv, a_xz, tx, tz, n_b, s0, s1, z0, z1, track_idx, slat_idx, step_idx=None):
    """Build a true 3D ribbed corrugated metal rolling shutter with side U-tracks, top hood & raised step."""
    if step_idx is not None:
        sa = (a_xz[0] + tx * (s0 - 0.08), -(a_xz[1] + tz * (s0 - 0.08)))
        sb = (a_xz[0] + tx * (s1 + 0.08), -(a_xz[1] + tz * (s1 + 0.08)))
        _add_box(bm, uv, sa, sb, n_b, 0.0, 0.14, 0.0, 0.30, step_idx)
    # Side vertical metal guide channels strictly <= z1 (NEVER overlaps signboard above!)
    for sx in (s0, s1 - 0.07):
        ta = (a_xz[0] + tx * sx, -(a_xz[1] + tz * sx))
        tb = (a_xz[0] + tx * (sx + 0.07), -(a_xz[1] + tz * (sx + 0.07)))
        _add_box(bm, uv, ta, tb, n_b, z0, z1, 0.0, 0.11, track_idx)
    # Top 3D rolled shutter drum hood tucked inside [z1-0.22 .. z1]
    ha = (a_xz[0] + tx * (s0 - 0.02), -(a_xz[1] + tz * (s0 - 0.02)))
    hb = (a_xz[0] + tx * (s1 + 0.02), -(a_xz[1] + tz * (s1 + 0.02)))
    _add_box(bm, uv, ha, hb, n_b, z1 - 0.22, z1, 0.0, 0.22, track_idx)
    # Backing sheet + 10 actual 3D raised horizontal corrugated ribs!
    pa = (a_xz[0] + tx * (s0 + 0.06), -(a_xz[1] + tz * (s0 + 0.06)))
    pb = (a_xz[0] + tx * (s1 - 0.06), -(a_xz[1] + tz * (s1 - 0.06)))
    _add_box(bm, uv, pa, pb, n_b, z0, z1, 0.0, 0.045, slat_idx)
    n_ribs = 10
    step = (z1 - z0 - 0.12) / n_ribs
    for r in range(n_ribs):
        rz = z0 + 0.08 + r * step
        _add_box(bm, uv, pa, pb, n_b, rz, rz + step * 0.42, 0.045, 0.075, slat_idx)
    # Bottom heavy T-bar & padlock hasp
    _add_box(bm, uv, pa, pb, n_b, z0, z0 + 0.10, 0.04, 0.10, track_idx)


def _import_glb_template(glb_path, before_set, decimate_ratio=None):
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.data.objects if o.name not in before_set and o.type == "MESH"]
    if not imported:
        return None
    for o in imported:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    bpy.ops.object.select_all(action="DESELECT")
    for o in imported:
        o.select_set(True)
    bpy.context.view_layer.objects.active = imported[0]
    if len(imported) > 1:
        bpy.ops.object.join()
    tpl = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if decimate_ratio is not None and 0.05 <= decimate_ratio < 0.99:
        mod = tpl.modifiers.new("DecimateTpl", "DECIMATE")
        mod.ratio = decimate_ratio
        bpy.ops.object.modifier_apply(modifier=mod.name)
    min_z = min((v.co.z for v in tpl.data.vertices), default=0.0)
    for v in tpl.data.vertices:
        v.co.z -= min_z
    tpl.data.update()
    mesh_data = tpl.data
    bpy.data.objects.remove(tpl, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.name not in before_set and o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    return mesh_data


def _roof_mount_height(shell, base_points, center, nominal_height, yaw, roof_clearance):
    """Seat every contact point on the same visible roof slab."""
    transform = shell.matrix_world
    positions = [transform @ vertex.co for vertex in shell.data.vertices]
    roof = BVHTree.FromPolygons(positions, [face.vertices[:] for face in shell.data.polygons])
    x, z = center
    cosine, sine = math.cos(yaw), math.sin(yaw)
    supports = []
    for a, b in base_points:
        px = x + cosine * a - sine * b
        py = -z + sine * a + cosine * b
        if roof_clearance is not None and roof_clearance.contains_point(np.array((px, -py))):
            return None
        contact, normal, _, _ = roof.ray_cast(Vector((px, py, nominal_height + .08)), Vector((0, 0, -1)), 1.50)
        if contact is None or normal.z < .98:
            return None
        supports.append(contact.z)
    if max(supports) - min(supports) > .03:
        return None
    return min(supports)


def _build_supported_rooftop_props(originals, buildings, tank, condenser, collection, roof_clearance):
    shells = {obj.get("osm_way"): obj for obj in originals if obj.type == "MESH"
              and SHELL_RE.match(obj.name) and not obj.get("superseded_by") and not obj.hide_render}
    feet = {mesh: list({(v.co.x, v.co.y) for v in mesh.vertices if v.co.z < .005} | {(0.0, 0.0)})
            for mesh in (tank, condenser) if mesh is not None}
    rng = random.Random(20261212)
    placed, omitted = [], []
    slot = 0
    for building in buildings:
        if slot >= 65:
            break
        footprint = building.get("fp", [])
        way = int(building["way"])
        height = float(building.get("h") or 0.0)
        if (building.get("roof") != "flat" or len(footprint) < 3 or way in PROTECTED_WAYS
                or way % 3 != 0 or not 5.5 <= height <= 22.0):
            continue
        template = tank if slot % 2 == 0 and tank else condenser
        if template is None:
            continue
        # Consume the original slot and orientation even when the shell was retired.
        name = f"V1_ReusedRoofProp_{slot:03d}"
        yaw = rng.uniform(0, math.tau)
        slot += 1
        shell = shells.get(way)
        if shell is None:
            omitted.append(way)
            continue
        x, z = np.asarray(footprint, dtype=float).mean(axis=0)
        deck = _roof_mount_height(shell, feet[template], (x, z), height, yaw, roof_clearance)
        if deck is None:
            omitted.append(way)
            continue
        prop = bpy.data.objects.new(name, template)
        prop.location = (x, -z, deck - .005)
        prop.rotation_euler.z = yaw
        prop["bandra_section"] = "props"
        collection.objects.link(prop)
        placed.append(prop)
    return placed, omitted


def repair_all_balconies_geometry(originals, scene, profiles, collection):
    """Keep stock shopfront heights coherent and fit missing balcony returns from the front faces."""
    from balcony_returns import BalconyReturns
    from L2_facades import Frame

    shop_streets = {"Hill Road", "Waroda Road", "Chapel Road", "Bazar Road", "Veronica Street", "Veronica Road"}
    wall_index = []
    # Pre-index ALL actual ground-floor L2 shop fascia / shutter polygons so ZERO shop buildings are missed!
    shop_mesh_pts = []
    for o in originals:
        if o.type == "MESH" and (o.name.startswith("L2_shop_fascias_") or o.name.startswith("L2_rolling_shutters_")):
            mw_s = o.matrix_world
            for p_s in o.data.polygons:
                c_s = mw_s @ p_s.center
                if c_s.z < 4.5:
                    shop_mesh_pts.append((c_s.x, -c_s.y))
    shop_mesh_arr = np.asarray(shop_mesh_pts, dtype=np.float32) if shop_mesh_pts else np.zeros((0, 2), dtype=np.float32)

    # Pre-index building AABBs to detect balconies that clip into opposing buildings (< 1.25 m clearance)
    bldg_polys = []
    for b in scene.get("buildings", []):
        fp = b.get("fp")
        if fp and len(fp) >= 3:
            arr = np.asarray(fp, dtype=np.float32)
            bldg_polys.append((str(b["way"]), float(arr[:, 0].min()), float(arr[:, 0].max()),
                               float(arr[:, 1].min()), float(arr[:, 1].max()), fp))

    def _pt_in_poly(px, pz, poly):
        inside = False
        n_p = len(poly)
        j = n_p - 1
        for i_p in range(n_p):
            xi, zi = poly[i_p][0], poly[i_p][1]
            xj, zj = poly[j][0], poly[j][1]
            if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / (zj - zi + 1e-9) + xi):
                inside = not inside
            j = i_p
        return inside

    def balcony_hits_neighbor(own_way, ax, az, tx, tz, nx, nz, a0, a1, d_max):
        for frac in (0.2, 0.5, 0.8):
            al = a0 + (a1 - a0) * frac
            for dd in (0.65, min(d_max + 0.10, 1.25)):
                px = ax + tx * al + nx * dd
                pz = az + tz * al + nz * dd
                for wid, x0, x1, z0, z1, poly in bldg_polys:
                    if wid == own_way:
                        continue
                    if x0 - 0.1 <= px <= x1 + 0.1 and z0 - 0.1 <= pz <= z1 + 0.1 and _pt_in_poly(px, pz, poly):
                        return True
        return False

    from ranwar_mural_sites import host_ways as mural_site_ways
    mural_ways = {str(w) for w in mural_site_ways()}
    # Also exclude bespoke replaced landmark buildings (e.g. Sham's Palace / Hill 113, Ferns Mansion,
    # Old Street, Chapel, Waroda Junction, Anzar Villa, Hearsch, Royal Manor) whose legacy L2 balconies
    # are later masked out by build_game_area.py — prevents orphaned V1_BandraBalconySideWalls bars!
    replaced_ways = set(mural_ways) | {str(w) for w in PROTECTED_WAYS}
    return_exclusions = set(replaced_ways)
    for mod_name, attr_name in (
        ("hill113_frontage", "WAY_IDS"),
        ("old_street_frontage", "WAY_IDS"),
        ("chapel_frontages", "WAY_IDS"),
        ("waroda_junction_frontages", "WAY_IDS"),
        ("anzar_villa_frontage", "WAY_ID"),
        ("aryan_villa_frontage", "WAY_ID"),
        ("annie_villa_frontage", "WAY_ID"),
        ("chapel_aryan_neighbor", "WAY_ID"),
        ("chapel_west_gallery", "WAY_ID"),
        ("ranwar_village_frontage", "WAY_IDS"),
        ("ranwar_square_cottage", "WAY_ID"),
        ("ranwar_residential_timber", "WAY_ID"),
        ("hearsch_frontage", "WAY_IDS"),
        ("hill_east_retail", "WAY_IDS"),
        ("royal_manor", "WAY_ID"),
    ):
        try:
            mod_x = __import__(mod_name)
            val_x = getattr(mod_x, attr_name, None)
            if isinstance(val_x, (set, list, tuple, frozenset)):
                owners = {str(w) for w in val_x}
                return_exclusions.update(owners)
                if not isinstance(val_x, frozenset):
                    replaced_ways.update(owners)
            elif val_x is not None:
                return_exclusions.add(str(val_x))
                replaced_ways.add(str(val_x))
        except Exception:
            pass

    # Preserve the pre-existing slab removal scope while suppressing returns
    # at facades where the old owner exclusion missed an immutable ID set.
    for module_name in ("olpers_frontage", "waroda_junction_frontage"):
        module = __import__(module_name)
        return_exclusions.update(map(str, getattr(module, "WAY_IDS", ())))
        if hasattr(module, "WAY_ID"):
            return_exclusions.add(str(module.WAY_ID))

    for b in scene.get("buildings", []):
        fp = b.get("fp")
        if not fp or len(fp) < 3:
            continue
        way_str = str(b["way"])
        prof = profiles.get(way_str, {})
        street = prof.get("street", "")
        b_type = b.get("type") or b.get("t") or ""
        is_shop_bldg = (
            prof.get("facade_kit") == "shopfront_awning"
            or (street in shop_streets and prof.get("type_code") in ("T6", "T4", "T2"))
            or b_type in ("T4", "T6")
        )
        eave_z = float(b.get("h") or 6.0)
        s_area = 0.5 * sum(fp[i][0] * fp[(i + 1) % len(fp)][1] - fp[(i + 1) % len(fp)][0] * fp[i][1] for i in range(len(fp)))
        sign = 1.0 if s_area > 0 else -1.0
        for i in range(len(fp)):
            a, c = fp[i], fp[(i + 1) % len(fp)]
            dx, dz = c[0] - a[0], c[1] - a[1]
            length = math.hypot(dx, dz)
            if length < 1.8:
                continue
            tx, tz = dx / length, dz / length
            nx, nz = sign * tz, -sign * tx
            wall_has_shop = is_shop_bldg
            if not wall_has_shop and len(shop_mesh_arr) > 0:
                rx_s = shop_mesh_arr[:, 0] - a[0]
                rz_s = shop_mesh_arr[:, 1] - a[1]
                al_s = rx_s * tx + rz_s * tz
                dp_s = rx_s * nx + rz_s * nz
                if np.any((al_s >= -0.2) & (al_s <= length + 0.2) & (dp_s >= -0.3) & (dp_s <= 0.85)):
                    wall_has_shop = True
            lo_x, hi_x = min(a[0], c[0]) - 2.2, max(a[0], c[0]) + 2.2
            lo_z, hi_z = min(a[1], c[1]) - 2.2, max(a[1], c[1]) + 2.2
            wall_index.append((lo_x, hi_x, lo_z, hi_z, a[0], a[1], tx, tz, nx, nz, length, eave_z, wall_has_shop, way_str))

    # Propagate real L2 shop status to ALL walls of a building that has shop shutters/fascias
    shop_ways = {w[13] for w in wall_index if w[12]}
    wall_index = [(*w[:12], (w[12] or w[13] in shop_ways), w[13]) for w in wall_index]

    def find_host_wall(gx, gz, zc):
        best = None
        best_score = 999.0
        for w in wall_index:
            if not (w[0] <= gx <= w[1] and w[2] <= gz <= w[3]):
                continue
            if zc > w[11] - 0.35:
                continue
            rx, rz = gx - w[4], gz - w[5]
            along = rx * w[6] + rz * w[7]
            if along < -0.5 or along > w[10] + 0.5:
                continue
            out_d = rx * w[8] + rz * w[9]
            if -0.15 <= out_d <= 1.95:
                # Prefer closer outward match & walls with ample headroom above slab
                score = abs(out_d - 0.55) + (0.0 if zc <= w[11] - 0.85 else 0.6)
                if score < best_score:
                    best_score = score
                    best = w
        return best

    returns = BalconyReturns()

    plaster_mat = bpy.data.materials.get("mat_L2_wall_off_white") or pbr("V1_mat_balcony_side_plaster", (0.78, 0.75, 0.69), 0.86, tex="plaster.jpg")
    iron_mat = bpy.data.materials.get("mat_L2_iron") or pbr("V1_mat_balcony_side_iron", (0.10, 0.11, 0.12), 0.55, metal=0.65)
    bm_sides = bmesh.new()
    uv_sides = bm_sides.loops.layers.uv.new("UVMap")

    by_name = {o.name: o for o in originals if o.type == "MESH"}
    lifted_cnt = 0
    removed_cnt = 0
    sidewalls_added = 0
    legacy_sides_added = 0
    balconies_seen = 0
    walls_uniformly_shifted = 0

    def _mesh_arrays(obj_x):
        if obj_x is None or len(obj_x.data.polygons) == 0:
            return None, None, None, None
        m_x = obj_x.data
        nv = len(m_x.vertices)
        co = np.empty(nv * 3, dtype=np.float32)
        m_x.vertices.foreach_get("co", co)
        co = co.reshape(nv, 3)
        loc = obj_x.matrix_world.translation
        wco = co + np.array([loc.x, loc.y, loc.z], dtype=np.float32)
        np_x = len(m_x.polygons)
        pc = np.empty((np_x, 3), dtype=np.float32)
        for pi_x, poly_x in enumerate(m_x.polygons):
            v0i = poly_x.vertices[0]
            v2i = poly_x.vertices[min(2, len(poly_x.vertices) - 1)]
            pc[pi_x] = 0.5 * (wco[v0i] + wco[v2i])
        return m_x, co, wco, pc

    for o in originals:
        if o.type != "MESH" or not o.name.startswith("L2_frames_and_balconies_"):
            continue
        if o.get("ranwar_balcony_geometry_repaired"):
            continue
        o["ranwar_balcony_geometry_repaired"] = True
        sfx = o.name[len("L2_frames_and_balconies_"):]
        iron_o = by_name.get(f"L2_grilles_and_railings_{sfx}")
        glass_o = by_name.get(f"L2_window_glass_{sfx}")
        chajja_o = by_name.get(f"L2_sills_and_chajjas_{sfx}")
        shutter_o = by_name.get(f"L2_wooden_shutters_{sfx}")

        mw = o.matrix_world
        rot3 = mw.to_3x3()
        me = o.data

        # 1. Detect every balcony slab top face in this tile!
        tile_balconies = []
        for poly in me.polygons:
            if poly.area < 0.45:
                continue
            wn = (rot3 @ poly.normal).normalized()
            if wn.z <= 0.85:
                continue
            wpts = [mw @ me.vertices[vi].co for vi in poly.vertices]
            zc = sum(p.z for p in wpts) / len(wpts)
            if not (2.20 <= zc <= 24.0):
                continue
            gx_c = sum(p.x for p in wpts) / len(wpts)
            gz_c = -sum(p.y for p in wpts) / len(wpts)
            host = find_host_wall(gx_c, gz_c, zc)
            if host is None:
                continue
            _, _, _, _, ax, az, tx, tz, nx, nz, _wlen, eave_z, is_shop_bldg, own_way = host
            alongs = [(p.x - ax) * tx + (-p.y - az) * tz for p in wpts]
            depths = [(p.x - ax) * nx + (-p.y - az) * nz for p in wpts]
            a0, a1 = min(alongs), max(alongs)
            d0, d1 = min(depths), max(depths)
            bw = a1 - a0
            if bw < 1.15 or d1 < 0.72 or d1 > 2.05 or d0 > 0.35:
                continue
            if any(abs(a0 - tb[0]) < 0.25 and abs(a1 - tb[1]) < 0.25 and abs(zc - tb[3]) < 0.25 and tb[4] is host for tb in tile_balconies):
                continue
            tile_balconies.append([a0, a1, d1, zc, host, is_shop_bldg, eave_z, own_way])

        if not tile_balconies:
            continue
        balconies_seen += len(tile_balconies)

        me, co_b, wco_b, pc_b = _mesh_arrays(o)
        iron_me, co_i, wco_i, pc_i = _mesh_arrays(iron_o)
        glass_me, co_g, wco_g, pc_g = _mesh_arrays(glass_o)
        chajja_me, co_c, wco_c, pc_c = _mesh_arrays(chajja_o)
        shutter_me, co_s, wco_s, pc_s = _mesh_arrays(shutter_o)

        del_faces_b = set()
        del_faces_i = set()
        del_faces_c = set()
        modified_b = False
        modified_i = False
        modified_g = False
        modified_c = False
        modified_s = False

        # Compute uniform per-host-wall upper-facade lift on ALL real shopfront walls so floor 1..N
        # balconies, balcony doors, top balcony chajjas, adjacent upper windows, grilles, and shutters
        # lift TOGETHER as one coherent architectural facade datum!
        host_dz = {}
        host_by_id = {}
        for tb in tile_balconies:
            _, _, _, sz0, h_w, is_sh, ev_z, _ = tb
            if is_sh and ev_z >= 5.75:
                hid = id(h_w)
                host_by_id[hid] = h_w
                if sz0 < 3.55:
                    dz_cand = 3.74 - sz0
                    if hid not in host_dz or dz_cand > host_dz[hid]:
                        host_dz[hid] = dz_cand
                elif hid not in host_dz:
                    host_dz[hid] = 0.68

        # 2a-WALL: Uniformly lift ALL upper-floor (z >= 2.72 m) facade details across every shopfront host wall
        # (including adjacent upper windows, window chajjas, top-floor balcony roof chajjas, shutters & grilles!)
        def _lift_wall_mesh(m_x, co_x, wco_x, pc_x, obj_x, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
            if pc_x is None or m_x is None:
                return False
            rx_x = pc_x[:, 0] - ax
            rz_x = -pc_x[:, 1] - az
            al_x = rx_x * tx + rz_x * tz
            dp_x = rx_x * nx + rz_x * nz
            mask_x = (
                (al_x >= -0.18) & (al_x <= wlen + 0.18)
                & (dp_x >= -0.10) & (dp_x <= 1.65)
                & (pc_x[:, 2] >= 2.72) & (pc_x[:, 2] <= ev_z - 0.35)
            )
            if not np.any(mask_x):
                return False
            v_set = set()
            for pi_x in np.flatnonzero(mask_x):
                for vi_x in m_x.polygons[int(pi_x)].vertices:
                    v_set.add(int(vi_x))
            if not v_set:
                return False
            idx_x = np.fromiter(v_set, dtype=np.int32)
            loc_z = obj_x.matrix_world.translation.z
            z_cap = ev_z - 0.16
            # Only lift vertices belonging to upper-floor elements (z >= 2.65m), never ground-floor trim!
            upper_v = idx_x[wco_x[idx_x, 2] >= 2.65]
            if len(upper_v) == 0:
                return False
            co_x[upper_v, 2] = np.minimum(co_x[upper_v, 2] + dz_val, z_cap - loc_z)
            wco_x[upper_v, 2] = np.minimum(wco_x[upper_v, 2] + dz_val, z_cap)
            pc_x[mask_x, 2] = np.minimum(pc_x[mask_x, 2] + dz_val, z_cap)
            return True

        shifted_hosts = set()
        for hid, dz_val in host_dz.items():
            if dz_val <= 0.04:
                continue
            h_w = host_by_id[hid]
            _, _, _, _, ax, az, tx, tz, nx, nz, wlen, ev_z, _, _ = h_w
            did_any = False
            if _lift_wall_mesh(me, co_b, wco_b, pc_b, o, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
                modified_b = True
                did_any = True
            if _lift_wall_mesh(iron_me, co_i, wco_i, pc_i, iron_o, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
                modified_i = True
                did_any = True
            if _lift_wall_mesh(glass_me, co_g, wco_g, pc_g, glass_o, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
                modified_g = True
                did_any = True
            if _lift_wall_mesh(chajja_me, co_c, wco_c, pc_c, chajja_o, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
                modified_c = True
                did_any = True
            if _lift_wall_mesh(shutter_me, co_s, wco_s, pc_s, shutter_o, ax, az, tx, tz, nx, nz, wlen, ev_z, dz_val):
                modified_s = True
                did_any = True
            if did_any:
                shifted_hosts.add(hid)
                walls_uniformly_shifted += 1

        # Now process every balcony slab: track lifted count, remove low/neighbor-clipping balconies, close open side walls!
        tile_balconies.sort(key=lambda tb: -tb[3])
        for tb in tile_balconies:
            a0, a1, d_max, slab_z, host, is_shop_bldg, eave_z, own_way = tb
            _, _, _, _, ax, az, tx, tz, nx, nz, _wlen, _, _, _ = host
            hid = id(host)
            if hid in shifted_hosts:
                slab_z = min(slab_z + host_dz[hid], eave_z - 0.16)
                lifted_cnt += 1

            rx = pc_b[:, 0] - ax
            rz = -pc_b[:, 1] - az
            al_b = rx * tx + rz * tz
            dp_b = rx * nx + rz * nz
            in_balc_b = (
                (al_b >= a0 - 0.10) & (al_b <= a1 + 0.10)
                & (dp_b >= 0.03) & (dp_b <= d_max + 0.12)
                & (pc_b[:, 2] >= slab_z - 0.24) & (pc_b[:, 2] <= slab_z + 1.15)
            )

            # Remove balconies on surveyed remassed mural sites (e.g. 62A Chapel Rd), bespoke replaced
            # landmark buildings (e.g. Sham's Palace 255362038), short 1-storey shop buildings, OR
            # balconies clipping an opposing building!
            must_remove = (
                own_way in replaced_ways
                or (is_shop_bldg and slab_z < 3.55 and eave_z < 5.75)
                or balcony_hits_neighbor(own_way, ax, az, tx, tz, nx, nz, a0, a1, d_max)
            )
            if must_remove:
                for pi in np.flatnonzero(in_balc_b):
                    del_faces_b.add(int(pi))
                if pc_i is not None:
                    rxi = pc_i[:, 0] - ax
                    rzi = -pc_i[:, 1] - az
                    ali = rxi * tx + rzi * tz
                    dpi = rxi * nx + rzi * nz
                    in_balc_i = (
                        (ali >= a0 - 0.10) & (ali <= a1 + 0.10)
                        & (dpi >= 0.03) & (dpi <= d_max + 0.12)
                        & (pc_i[:, 2] >= slab_z - 0.20) & (pc_i[:, 2] <= slab_z + 1.20)
                    )
                    for pi in np.flatnonzero(in_balc_i):
                        del_faces_i.add(int(pi))
                if pc_c is not None:
                    rxc = pc_c[:, 0] - ax
                    rzc = -pc_c[:, 1] - az
                    alc = rxc * tx + rzc * tz
                    dpc = rxc * nx + rzc * nz
                    in_balc_c = (
                        (alc >= a0 - 0.16) & (alc <= a1 + 0.16)
                        & (dpc >= 0.03) & (dpc <= d_max + 0.18)
                        & (pc_c[:, 2] >= slab_z + 2.20) & (pc_c[:, 2] <= slab_z + 3.20)
                    )
                    for pi in np.flatnonzero(in_balc_c):
                        del_faces_c.add(int(pi))
                removed_cnt += 1
                continue

            # Keep the existing hybrid returns. Their middle balusters are
            # separate from the stock top rail and must survive this pass.
            legacy_sides = []
            n_b = (nx, -nz)
            for side_a0, side_a1 in ((a0, a0 + 0.10), (a1 - 0.10, a1)):
                side_mask = (
                    in_balc_b
                    & (al_b >= side_a0 - 0.06) & (al_b <= side_a1 + 0.06)
                    & (dp_b >= 0.14) & (dp_b <= d_max - 0.16)
                    & (pc_b[:, 2] >= slab_z + 0.06) & (pc_b[:, 2] <= slab_z + 0.92)
                )
                legacy = int(np.count_nonzero(side_mask)) < 2
                legacy_sides.append(legacy)
                if legacy:
                    pa = (ax + tx * side_a0, -(az + tz * side_a0))
                    pb = (ax + tx * side_a1, -(az + tz * side_a1))
                    _add_box(bm_sides, uv_sides, pa, pb, n_b, slab_z + 0.01, slab_z + 0.36, 0.0, d_max - 0.04, 0)
                    pa_r = (ax + tx * (side_a0 + 0.025), -(az + tz * (side_a0 + 0.025)))
                    pb_r = (ax + tx * (side_a1 - 0.025), -(az + tz * (side_a1 - 0.025)))
                    _add_box(bm_sides, uv_sides, pa_r, pb_r, n_b, slab_z + 0.96, slab_z + 1.02, 0.0, d_max - 0.03, 1)
                    for frac_d in (0.24, 0.50, 0.76):
                        dc = frac_d * (d_max - 0.08)
                        _add_box(bm_sides, uv_sides, pa_r, pb_r, n_b, slab_z + 0.36, slab_z + 0.96, dc - 0.018, dc + 0.018, 1)
                    legacy_sides_added += 1

            if own_way in return_exclusions:
                continue
            frame = Frame(np.array((ax, az)), np.array((tx, tz)), np.array((nx, nz)))
            iron = None
            if pc_i is not None:
                relative = pc_i[:, (0, 1)] * (1.0, -1.0) - frame.o
                along = relative @ frame.t
                depth = relative @ frame.n
                in_guard = (
                    (along >= a0 - 0.13) & (along <= a1 + 0.13)
                    & (depth >= -0.025) & (depth <= d_max + 0.12)
                    & (pc_i[:, 2] >= slab_z + 0.10) & (pc_i[:, 2] <= slab_z + 1.25)
                )
                iron = (iron_me, wco_i, np.flatnonzero(in_guard))
            sidewalls_added += returns.add(frame, a0, a1, d_max, slab_z,
                                           (me, wco_b, np.flatnonzero(in_balc_b)), iron, legacy_sides)

        if modified_b:
            me.vertices.foreach_set("co", co_b.ravel())
            me.update()
        if del_faces_b:
            bm_d = bmesh.new()
            bm_d.from_mesh(me)
            bm_d.faces.ensure_lookup_table()
            bmesh.ops.delete(bm_d, geom=[bm_d.faces[i] for i in del_faces_b if i < len(bm_d.faces)], context="FACES")
            bm_d.to_mesh(me)
            bm_d.free()
            me.update()
        if modified_i and iron_me is not None:
            iron_me.vertices.foreach_set("co", co_i.ravel())
            iron_me.update()
        if modified_g and glass_me is not None:
            glass_me.vertices.foreach_set("co", co_g.ravel())
            glass_me.update()
        if modified_c and chajja_me is not None:
            chajja_me.vertices.foreach_set("co", co_c.ravel())
            chajja_me.update()
        if modified_s and shutter_me is not None:
            shutter_me.vertices.foreach_set("co", co_s.ravel())
            shutter_me.update()
        if del_faces_i and iron_me is not None:
            bm_di = bmesh.new()
            bm_di.from_mesh(iron_me)
            bm_di.faces.ensure_lookup_table()
            bmesh.ops.delete(bm_di, geom=[bm_di.faces[i] for i in del_faces_i if i < len(bm_di.faces)], context="FACES")
            bm_di.to_mesh(iron_me)
            bm_di.free()
            iron_me.update()
        if del_faces_c and chajja_me is not None:
            bm_dc = bmesh.new()
            bm_dc.from_mesh(chajja_me)
            bm_dc.faces.ensure_lookup_table()
            bmesh.ops.delete(bm_dc, geom=[bm_dc.faces[i] for i in del_faces_c if i < len(bm_dc.faces)], context="FACES")
            bm_dc.to_mesh(chajja_me)
            bm_dc.free()
            chajja_me.update()

    out_side = []
    if legacy_sides_added > 0:
        sm = bpy.data.meshes.new("V1_BandraBalconySideWalls")
        bm_sides.to_mesh(sm)
        bm_sides.free()
        sm.materials.append(plaster_mat)
        sm.materials.append(iron_mat)
        so = bpy.data.objects.new("V1_BandraBalconySideWalls", sm)
        so["bandra_section"] = "near"
        collection.objects.link(so)
        out_side.append(so)
    else:
        bm_sides.free()
    out_side.extend(returns.build(collection))
    print(f"[BalconyRepair] balconies_seen={balconies_seen}, walls_shifted={walls_uniformly_shifted}, lifted_above_shops={lifted_cnt}, removed_clipping={removed_cnt}, legacy_guards={legacy_sides_added}, fitted_extensions={sidewalls_added}", flush=True)
    return out_side, {"seen": balconies_seen, "walls_shifted": walls_uniformly_shifted, "lifted": lifted_cnt, "removed": removed_cnt, "side_walls_closed": sidewalls_added}


def build_3d_shopfronts_and_reused_assets(originals, scene, profiles, keep_out, access, collection, all_roads=None,
                                         roof_clearance=None, retired_shop_shells=()):
    """Build true 3D Mumbai shopfront signboards/shutters + place existing GameDevAssets/repo props."""
    from bandra_realism_kit import collect_existing_opening_xy, wall_has_existing_openings

    if all_roads is None:
        from all_roads_clearance import AllRoadsClearance
        all_roads = AllRoadsClearance(scene, keep_out)

    # Balcony repair already ran BEFORE enhance_frontages in build_game_area.py; only run here if not yet built!
    if any(o.get("ranwar_balcony_geometry_repaired") for o in originals):
        balcony_side_objs = []
    else:
        balcony_side_objs, _ = repair_all_balconies_geometry(originals, scene, profiles, collection)

    frame_mat = pbr("V1_mat_shop3d_alum", (0.24, 0.26, 0.28), 0.38, metal=0.72)
    slat_mat = pbr("V1_mat_shop3d_shutter", (0.44, 0.47, 0.50), 0.52, metal=0.42, tex="gen_L2_shutter.png")
    lamp_mat = pbr("V1_mat_shop3d_lamp", (0.98, 0.92, 0.74), 0.18)
    wood_mat = pbr("V1_mat_shop3d_counter_wood", (0.42, 0.26, 0.15), 0.68, tex="timber.jpg")
    step_mat = pbr("V1_mat_shop3d_granite_step", (0.82, 0.78, 0.72), 0.72, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.35)
    paver_mat = pbr("V1_mat_shop3d_brick_apron", (1.0, 0.78, 0.62), 0.86, tex="hill_road_pavers.jpg", normal="hill_road_pavers_normal.png", normal_strength=0.50)
    # 11 photorealistic category-matched illuminated Mumbai Bandra shop-interior materials:
    # 0=Bakery/Cafe, 1=Chaat/FastFood, 2=Jewellery, 3=Kirana/Provisions/Optics, 4=Textiles,
    # 5=Bistro/Sizzler/Grill, 6=Chemist/Medical/Dental, 7=Boutique/Footwear/Apparel,
    # 8=Frankie/Roll Grill, 9=Books/Stationery, 10=East Indian/Goan Kitchen
    interior_mats = []
    for ik in range(11):
        im = pbr(f"V1_mat_shop3d_interior_{ik:02d}", (1.0, 1.0, 1.0), 0.44, tex=f"shop_interior_{ik:02d}.png")
        if im.use_nodes:
            bsdf = im.node_tree.nodes.get("Principled BSDF")
            tex_n = next((n for n in im.node_tree.nodes if n.type == "TEX_IMAGE"), None)
            if bsdf and tex_n:
                im.node_tree.links.new(tex_n.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 1.45
        interior_mats.append(im)
    # Load 46 real-life Bandra West OSM shops + 48 unique weathered Marathi+English Bandra shop signs!
    import json
    osm_shop_path = Path(__file__).with_name("bandra_osm_shops.json")
    osm_pois = json.loads(osm_shop_path.read_text(encoding="utf-8")).get("pois", []) if osm_shop_path.is_file() else []
    NUM_SIGNS = 48
    # Exact category-to-interior mapping: Tibbs Frankies (27)->8 Frankie Grill, Al Medica (14)->6 Chemist,
    # Jimme's Kitchen (29)->10 East Indian/Goan Kitchen, St. Peter's Books (46)->9 Bookstore!
    CATALOG_INTERIORS = (
        5, 1, 0, 0, 0, 0, 0, 5, 5, 5, 0, 6, 6, 6, 6, 6,
        6, 5, 0, 0, 0, 0, 0, 5, 5, 8, 5, 8, 1, 10, 5, 3,
        1, 0, 1, 8, 5, 3, 5, 0, 1, 10, 7, 3, 7, 2, 9, 7,
    )
    door_wood_mat = pbr("V1_mat_balcony_door_teak", (0.28, 0.16, 0.10), 0.64, tex="timber.jpg")
    door_teal_mat = pbr("V1_mat_balcony_door_teal", (0.14, 0.34, 0.34), 0.62, tex="timber.jpg")
    door_glass_mat = pbr("V1_mat_balcony_door_glass", (0.46, 0.56, 0.62), 0.22, metal=0.22)
    door_brass_mat = pbr("V1_mat_balcony_door_brass", (0.82, 0.64, 0.20), 0.32, metal=0.85)
    sign_mats = [pbr(f"V1_mat_shop3d_sign_{k:02d}", (1.0, 1.0, 1.0), 0.42, tex=f"shop_sign_{k:02d}.png") for k in range(NUM_SIGNS)]
    # Indices: 0=frame, 1=slat, 2=lamp, 3=wood, 4=step, 5=paver, 6..16=interiors(11), 17=teak, 18=teal, 19=glass, 20=brass, 21..68=signs
    all_mats = [frame_mat, slat_mat, lamp_mat, wood_mat, step_mat, paver_mat, *interior_mats,
                door_wood_mat, door_teal_mat, door_glass_mat, door_brass_mat, *sign_mats]

    # Replace the blank fixed-pattern blue/green placeholder L2_shop_fascia material globally with clean
    # weathered dark Bandra architectural fascia trim so NO narrow side shutter header ever shows placeholder blocks!
    legacy_fascia = bpy.data.materials.get("mat_L2_shop_fascia")
    if legacy_fascia and legacy_fascia.use_nodes:
        nt_lf = legacy_fascia.node_tree
        bsdf_lf = next((n for n in nt_lf.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_lf:
            for lk in list(bsdf_lf.inputs["Base Color"].links):
                nt_lf.links.remove(lk)
            bsdf_lf.inputs["Base Color"].default_value = (0.24, 0.22, 0.20, 1.0)
            bsdf_lf.inputs["Roughness"].default_value = 0.72
            bsdf_lf.inputs["Metallic"].default_value = 0.25
        legacy_fascia.diffuse_color = (0.24, 0.22, 0.20, 1.0)

    # Pre-index ALL building footprints (AABB + polygon) so we can detect narrow gullies (< 4.6 m clearance!)
    b_by_way = {str(b["way"]): b for b in scene.get("buildings", [])}
    all_bldg_boxes = []
    for b in scene.get("buildings", []):
        fp_b = b.get("fp")
        if not fp_b or len(fp_b) < 3:
            continue
        arr = np.asarray(fp_b, dtype=np.float32)
        all_bldg_boxes.append((str(b["way"]), float(arr[:, 0].min()), float(arr[:, 0].max()),
                               float(arr[:, 1].min()), float(arr[:, 1].max()), fp_b))

    def point_in_poly_xz(px, pz, poly):
        inside = False
        n_p = len(poly)
        j = n_p - 1
        for i_p in range(n_p):
            xi, zi = poly[i_p][0], poly[i_p][1]
            xj, zj = poly[j][0], poly[j][1]
            if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / (zj - zi + 1e-9) + xi):
                inside = not inside
            j = i_p
        return inside

    def opposing_building_clearance_m(own_way, a_xz, b_xz, nx_g, nz_g, max_check=5.2):
        """Measure clear distance (metres) in front of wall (a_xz->b_xz) before hitting ANY other building!
        Returns < 4.6 m for narrow Bandra gullies (such as opposite Wanton House on Hill Road!)."""
        min_hit = max_check
        for frac in (0.22, 0.50, 0.78):
            ox = a_xz[0] + (b_xz[0] - a_xz[0]) * frac
            oz = a_xz[1] + (b_xz[1] - a_xz[1]) * frac
            for dist in (0.6, 1.2, 1.8, 2.5, 3.2, 3.9, 4.6):
                if dist >= min_hit:
                    break
                px, pz = ox + nx_g * dist, oz + nz_g * dist
                for wid, x0, x1, z0, z1, poly in all_bldg_boxes:
                    if wid == own_way:
                        continue
                    if x0 - 0.15 <= px <= x1 + 0.15 and z0 - 0.15 <= pz <= z1 + 0.15:
                        if point_in_poly_xz(px, pz, poly):
                            min_hit = min(min_hit, dist)
                            break
        return min_hit

    # Pre-index all mapped street carriageway segments from keep_out so shops ONLY face real streets!
    street_segs = []
    for sname, (spts, _), shw in zip(keep_out.path_names, keep_out.paths, keep_out.path_half_widths):
        for sa, sb in zip(spts, spts[1:]):
            sl = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
            if sl > 0.5:
                street_segs.append((sname, float(sa[0]), float(sa[1]), float(sb[0]), float(sb[1]), sl, float(shw)))

    def street_frontage_score(mx, mz, nx_g, nz_g):
        """Return (dist_to_road_edge, facing_dot) to nearest real street carriageway; lower dist & higher dot = true front!"""
        best_d = 999.0
        best_dot = -1.0
        for _sn, ax, az, bx, bz, sl, shw in street_segs:
            dx, dz = bx - ax, bz - az
            t = max(0.0, min(1.0, ((mx - ax) * dx + (mz - az) * dz) / (sl * sl)))
            cx, cz = ax + t * dx, az + t * dz
            vx, vz = cx - mx, cz - mz
            dist = math.hypot(vx, vz)
            if dist < 1e-3:
                continue
            dot = (vx * nx_g + vz * nz_g) / dist
            edge_d = dist - shw
            if dot > 0.35 and edge_d < best_d:
                best_d = edge_d
                best_dot = dot
        return best_d, best_dot

    # Pre-index ALL horizontal balcony slabs from `L2_frames_and_balconies_*` (Phase 3 Fix #9!)
    # Gives exact `(gx, gz, z, width)` for: (a) clamping shopboards below low z=2.95m balconies, AND
    # (b) generating real 3D recessed glazed French balcony access doors behind upper-floor balconies!
    from chapel_timber_site import FOOTPRINT as TIMBER_HOUSE_FOOTPRINT
    from ranwar_residential_timber import facade_mask as replaced_timber_facade
    timber_outline = np.asarray(TIMBER_HOUSE_FOOTPRINT)
    timber_min = timber_outline.min(axis=0) - 1.25
    timber_max = timber_outline.max(axis=0) + 1.25
    balcony_slabs = []
    for o in originals:
        if o.type != "MESH" or not o.name.startswith("L2_frames_and_balconies_"):
            continue
        mw = o.matrix_world
        me = o.data
        for poly in me.polygons:
            if poly.area < 0.45:
                continue
            wn = (mw.to_3x3() @ poly.normal).normalized()
            if wn.z > 0.85:  # Top surface of a balcony slab!
                wpts = [mw @ me.vertices[vi].co for vi in poly.vertices]
                xs = [p.x for p in wpts]
                ys = [p.y for p in wpts]
                zs = [p.z for p in wpts]
                zc = sum(zs) / len(zs)
                if 2.20 <= zc <= 18.0:
                    w_x = max(xs) - min(xs)
                    w_y = max(ys) - min(ys)
                    if max(w_x, w_y) >= 1.15 and min(w_x, w_y) >= 0.40:
                        center_x = 0.5 * (min(xs) + max(xs))
                        center_z = -0.5 * (min(ys) + max(ys))
                        # The Chapel house already owns its veranda doors and collision.
                        if (timber_min[0] <= center_x <= timber_max[0]
                                and timber_min[1] <= center_z <= timber_max[1]
                                and replaced_timber_facade(
                                    np.asarray([[(p.x, -p.y) for p in wpts]]), np.asarray([zs])).item()):
                            continue
                        balcony_slabs.append((center_x, center_z, zc, w_x, w_y))
    balc_arr = np.asarray([(b[0], b[1], b[2]) for b in balcony_slabs], dtype=np.float32) if balcony_slabs else np.zeros((0, 3), dtype=np.float32)

    existing_xy = collect_existing_opening_xy(originals)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    signs_built = 0
    shutters_3d = 0
    gullies_skipped = 0
    balcony_clamps = 0
    balcony_doors_built = 0
    balcony_doors_unfitted = 0
    sign_anchors = []
    used_signs_by_loc = []  # (sign_id, gx, gz, street) -> enforces ZERO repeats on same street or within 130 m!
    used_osm_pois = set()
    shop_streets = {"Hill Road", "Waroda Road", "Chapel Road", "Veronica Street", "Veronica Road"}

    def pick_unique_bandra_sign(gx, gz, street, way_int, bi):
        """Match nearest real OSM Bandra shop within 28 m first; otherwise pick a unique unused catalog shop
        with ZERO duplicates on the same street or within 130 m!"""
        # 1. Exact real-life OSM shop match within 28 m!
        best_poi = None
        best_pd = 28.0
        for pi, poi in enumerate(osm_pois):
            if pi in used_osm_pois or poi.get("catalog_idx", -1) < 0:
                continue
            d = math.hypot(poi["gx"] - gx, poi["gz"] - gz)
            if d < best_pd:
                best_pd = d
                best_poi = (pi, poi["catalog_idx"])
        if best_poi is not None:
            pi, cid = best_poi
            if not any(s == cid and (st == street or math.hypot(ux - gx, uz - gz) < 130.0)
                       for s, ux, uz, st in used_signs_by_loc):
                used_osm_pois.add(pi)
                used_signs_by_loc.append((cid, gx, gz, street))
                return cid
        # 2. Fall back to 48-shop real Bandra catalog guaranteeing zero same-street or <130 m repeats!
        start = (way_int * 7 + bi * 13) % NUM_SIGNS
        for off in range(NUM_SIGNS):
            cand = (start + off) % NUM_SIGNS
            if not any(s == cand and (st == street or math.hypot(ux - gx, uz - gz) < 130.0)
                       for s, ux, uz, st in used_signs_by_loc):
                used_signs_by_loc.append((cand, gx, gz, street))
                return cand
        # 3. Last resort (only if street has >48 bays): pick furthest-away sign!
        best_c = max(range(NUM_SIGNS), key=lambda c: min(
            (math.hypot(ux - gx, uz - gz) for s, ux, uz, _ in used_signs_by_loc if s == c), default=9999.0))
        used_signs_by_loc.append((best_c, gx, gz, street))
        return best_c

    def append_balcony_access_door(a_xz, tx, tz, n_b, sc, z_slab, variant=0):
        """Build a true floor-level walk-out 3D Bandra French balcony access door flush on z_slab
        (alternating teak & Bandra heritage teal-green timber frames, full 2.14 m height, brass handles!)."""
        dw = 1.30
        dh = 2.14
        s0, s1 = sc - dw * 0.5, sc + dw * 0.5
        pa = (a_xz[0] + tx * s0, -(a_xz[1] + tz * s0))
        pb = (a_xz[0] + tx * s1, -(a_xz[1] + tz * s1))
        dmat = 17 if (variant % 2 == 0) else 18
        # Floor-level stone threshold step + deep proud timber door jambs & top architrave (reads unmistakably as a door!)
        _add_box(bm, uv, pa, pb, n_b, z_slab - 0.02, z_slab + 0.05, -0.02, 0.18, 4)
        _add_box(bm, uv, pa, pb, n_b, z_slab + dh - 0.10, z_slab + dh + 0.02, -0.02, 0.16, dmat)
        for sx in (s0, s1 - 0.09):
            ja = (a_xz[0] + tx * sx, -(a_xz[1] + tz * sx))
            jb = (a_xz[0] + tx * (sx + 0.09), -(a_xz[1] + tz * (sx + 0.09)))
            _add_box(bm, uv, ja, jb, n_b, z_slab + 0.04, z_slab + dh, -0.02, 0.16, dmat)
        # Central double-leaf meeting stile, bottom timber kick panel & twin brass door handles!
        ma = (a_xz[0] + tx * (sc - 0.040), -(a_xz[1] + tz * (sc - 0.040)))
        mb = (a_xz[0] + tx * (sc + 0.040), -(a_xz[1] + tz * (sc + 0.040)))
        _add_box(bm, uv, ma, mb, n_b, z_slab + 0.05, z_slab + dh - 0.10, 0.02, 0.13, dmat)
        _add_box(bm, uv, pa, pb, n_b, z_slab + 0.05, z_slab + 0.52, 0.02, 0.11, dmat)
        _add_box(bm, uv, pa, pb, n_b, z_slab + 1.28, z_slab + 1.34, 0.03, 0.11, dmat)
        for h_off in (-0.08, 0.08):
            ha = (a_xz[0] + tx * (sc + h_off - 0.014), -(a_xz[1] + tz * (sc + h_off - 0.014)))
            hb = (a_xz[0] + tx * (sc + h_off + 0.014), -(a_xz[1] + tz * (sc + h_off + 0.014)))
            _add_box(bm, uv, ha, hb, n_b, z_slab + 0.94, z_slab + 1.14, 0.12, 0.18, 20)
        # Glazed recessed frosted glass upper French-door panels
        nx, ny = n_b
        pa_g = (a_xz[0] + tx * (s0 + 0.08), -(a_xz[1] + tz * (s0 + 0.08)))
        pb_g = (a_xz[0] + tx * (s1 - 0.08), -(a_xz[1] + tz * (s1 - 0.08)))
        _add_quad(bm, uv, (
            (pa_g[0] + nx * 0.085, pa_g[1] + ny * 0.085, z_slab + 0.52),
            (pb_g[0] + nx * 0.085, pb_g[1] + ny * 0.085, z_slab + 0.52),
            (pb_g[0] + nx * 0.085, pb_g[1] + ny * 0.085, z_slab + dh - 0.10),
            (pa_g[0] + nx * 0.085, pa_g[1] + ny * 0.085, z_slab + dh - 0.10),
        ), 19)

    # Retired shells participate only in sign allocation, so later shops keep their sign choices.
    retired = set(retired_shop_shells)
    shop_shells = sorted((obj for obj in (*originals, *retired_shop_shells)
                          if obj.type == "MESH" and SHELL_RE.match(obj.name)), key=lambda obj: obj.name)
    for obj in shop_shells:
        catalog_only = obj in retired
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        prof = profiles.get(str(way)) or {}
        street = prof.get("street", "")
        binfo = b_by_way.get(str(way))
        if not binfo or len(binfo.get("fp", [])) < 3:
            continue
        eave_z = float(binfo.get("h") or 6.0)
        if eave_z < 3.6:
            continue

        fp = binfo["fp"]
        s_area = 0.5 * sum(fp[i][0] * fp[(i + 1) % len(fp)][1] - fp[(i + 1) % len(fp)][0] * fp[i][1] for i in range(len(fp)))
        sign = 1.0 if s_area > 0 else -1.0
        way_int = int(way)

        # First: place recessed 3D French balcony access doors behind EVERY real upper-floor balcony slab!
        if not catalog_only and len(balc_arr) > 0:
            for i in range(len(fp)):
                a_xz, b_xz = fp[i], fp[(i + 1) % len(fp)]
                if reserved_wall(a_xz, b_xz):
                    continue
                dx, dz = b_xz[0] - a_xz[0], b_xz[1] - a_xz[1]
                length = math.hypot(dx, dz)
                if length < 2.2:
                    continue
                tx, tz = dx / length, dz / length
                nx_g, nz_g = sign * tz, -sign * tx
                n_b = (nx_g, -nz_g)
                # Find balcony slabs hugging the outward face of this wall (0.15..1.85 m proud)
                rel_x = balc_arr[:, 0] - a_xz[0]
                rel_z = balc_arr[:, 1] - a_xz[1]
                along = rel_x * tx + rel_z * tz
                out_d = rel_x * nx_g + rel_z * nz_g
                mask_b = (along > 0.85) & (along < length - 0.85) & (out_d > 0.15) & (out_d < 1.95) & (balc_arr[:, 2] >= 2.75) & (balc_arr[:, 2] <= eave_z - 2.20)
                if not np.any(mask_b):
                    continue
                hits = np.column_stack((along[mask_b], balc_arr[mask_b, 2]))
                placed_here = []
                tangent = np.array((tx, tz))
                outward = np.array((nx_g, nz_g))
                for sc_b, zb_b in hits:
                    if any(abs(sc_b - ps) < 1.8 and abs(zb_b - pz) < 1.5 for ps, pz in placed_here):
                        continue
                    center = np.asarray(a_xz) + tangent * sc_b
                    if not _balcony_door_has_wall(obj, center, tangent, outward, zb_b, all_roads, roof_clearance):
                        balcony_doors_unfitted += 1
                        continue
                    append_balcony_access_door(a_xz, tx, tz, n_b, float(sc_b), float(zb_b), variant=way_int + i)
                    placed_here.append((sc_b, zb_b))
                    balcony_doors_built += 1

        # Bazar's observed shops are fitted explicitly to their parcels. The
        # stock residential doors and genuinely open L2 bays remain available.
        if not prof or street == "Bazar Road" or way_int == JEFF_WAY:
            continue
        is_shop = (prof.get("facade_kit") == "shopfront_awning") or (street in shop_streets and prof.get("type_code") in ("T6", "T4", "T2"))
        if not is_shop:
            continue

        # Score ALL edges of this building so we pick the TRUE STREET-FACING FRONTAGE and NEVER a narrow gully!
        best_edge = None
        for i in range(len(fp)):
            a_xz, b_xz = fp[i], fp[(i + 1) % len(fp)]
            if reserved_wall(a_xz, b_xz):
                continue
            dx, dz = b_xz[0] - a_xz[0], b_xz[1] - a_xz[1]
            length = math.hypot(dx, dz)
            if length < 4.2:
                continue
            tx, tz = dx / length, dz / length
            nx_g, nz_g = sign * tz, -sign * tx
            mx, mz = 0.5 * (a_xz[0] + b_xz[0]), 0.5 * (a_xz[1] + b_xz[1])
            if keep_out.mask(np.array([[mx + nx_g * 0.65, mz + nz_g * 0.65], [mx + nx_g * 1.45, mz + nz_g * 1.45]])).any():
                continue
            # PHASE 3 FIX #7: STRICT GULLY CLEARANCE (>= 4.6 m unobstructed to any opposing building!)
            opp_clear = opposing_building_clearance_m(str(way), a_xz, b_xz, nx_g, nz_g)
            if opp_clear < 4.6:
                gullies_skipped += 1
                continue
            # Must genuinely face a real mapped street carriageway within 9.5 m!
            edge_d, face_dot = street_frontage_score(mx, mz, nx_g, nz_g)
            if edge_d > 9.5 or face_dot < 0.35:
                gullies_skipped += 1
                continue
            score = edge_d - length * 0.12 - face_dot * 2.0
            if best_edge is None or score < best_edge[0]:
                best_edge = (score, i, a_xz, b_xz, length, tx, tz, nx_g, nz_g, mx, mz, edge_d)

        if best_edge is None:
            continue
        _, i, a_xz, b_xz, length, tx, tz, nx_g, nz_g, mx, mz, road_edge_d = best_edge
        n_b = (nx_g, -nz_g)

        # PHASE 3 FIX #9: Check if ANY low first-floor balcony slab (z=2.30..3.60m) overhangs this wall
        # and clamp z_top strictly below `min_balcony_z - 0.14` so ZERO balconies ever cross a shop board!
        z_top = min(3.18, eave_z - 0.58)
        if len(balc_arr) > 0:
            rel_x = balc_arr[:, 0] - a_xz[0]
            rel_z = balc_arr[:, 1] - a_xz[1]
            along = rel_x * tx + rel_z * tz
            out_d = rel_x * nx_g + rel_z * nz_g
            low_b = (along > -0.6) & (along < length + 0.6) & (out_d > -0.2) & (out_d < 2.2) & (balc_arr[:, 2] >= 2.30) & (balc_arr[:, 2] <= 3.60)
            if np.any(low_b):
                min_bz = float(balc_arr[low_b, 2].min())
                if z_top > min_bz - 0.14:
                    z_top = min_bz - 0.14
                    balcony_clamps += 1
        board_h = 0.58 if z_top < 2.95 else 0.66
        z_bot = z_top - board_h
        if z_bot < 2.10:
            continue

        usable = length - 0.6
        n_bays = max(1, min(3, int(usable // 3.8)))
        bay_w = usable / n_bays
        has_openings = wall_has_existing_openings(existing_xy, a_xz, b_xz, nx_g, nz_g)
        dedicated_frontage = way_int in (MISU_WAY, DENTAL_WAY)
        if not catalog_only and way_int not in ROAD_FIT_BAYS and not dedicated_frontage:
            wa_ap = (a_xz[0], -a_xz[1])
            wb_ap = (b_xz[0], -b_xz[1])
            # Only build a footpath apron up to available safe clearance before road keep_out!
            apron_d = min(2.60, max(0.0, road_edge_d - 0.35))
            if apron_d >= 1.10 and not keep_out.mask(np.array([[mx + nx_g * apron_d, mz + nz_g * apron_d]])).any():
                _add_box(bm, uv, wa_ap, wb_ap, n_b, 0.0, 0.11, 0.0, apron_d, 5)
            if eave_z >= 4.5:
                _add_box(bm, uv, wa_ap, wb_ap, n_b, eave_z - 0.18, eave_z + 0.04, 0.0, 0.24, 4)
            for bi in range(n_bays + 1):
                sp_p = 0.26 + bi * bay_w
                if sp_p < length - 0.15:
                    pa_p = (a_xz[0] + tx * (sp_p - 0.08), -(a_xz[1] + tz * (sp_p - 0.08)))
                    pb_p = (a_xz[0] + tx * (sp_p + 0.08), -(a_xz[1] + tz * (sp_p + 0.08)))
                    _add_box(bm, uv, pa_p, pb_p, n_b, 0.11, min(eave_z - 0.16, 6.2), 0.0, 0.12, 4)
        for bi in range(n_bays):
            s0 = 0.30 + bi * bay_w + 0.08
            s1 = 0.30 + (bi + 1) * bay_w - 0.08
            if s1 - s0 < 2.1:
                continue
            sc_mid = 0.5 * (s0 + s1)
            bay_gx, bay_gz = a_xz[0] + tx * sc_mid, a_xz[1] + tz * sc_mid
            sign_id = pick_unique_bandra_sign(bay_gx, bay_gz, street, way_int, bi)
            if catalog_only or dedicated_frontage:
                # Use dedicated geometry while retaining this bay's sign allocation.
                continue
            s0, s1, depth_scale = _fit_shop_bay(way_int, bi, a_xz, b_xz, s0, s1)
            sc_mid = 0.5 * (s0 + s1)
            bay_gx, bay_gz = a_xz[0] + tx * sc_mid, a_xz[1] + tz * sc_mid
            first_vertex = len(bm.verts)
            sign_mat_idx = 21 + sign_id
            int_mat_idx = 6 + CATALOG_INTERIORS[sign_id]
            append_3d_signboard_cabinet(bm, uv, a_xz, tx, tz, n_b, s0, s1, z_bot, z_top, 0, sign_mat_idx, 2)
            signs_built += 1
            sign_anchors.append({
                "way": way_int, "street": street, "sign_idx": sign_id,
                "center_xz": [round(bay_gx, 2), round(bay_gz, 2)],
                "normal_xz": [round(nx_g, 3), round(nz_g, 3)],
                "z_top": round(float(z_top), 3),
                "width_m": round(float(s1 - s0), 2),
            })
            sh0 = s0 + 0.06
            sh1 = min(s1 - 0.06, sh0 + 3.10)
            sh_top = min(2.46, z_bot - 0.04)
            if sh1 - sh0 >= 1.50 and sh_top >= 1.98:
                if sign_id in (0, 1, 2, 3, 45) or ((way_int + bi) % 5 != 4):
                    append_3d_open_shop_interior(bm, uv, a_xz, tx, tz, n_b, sh0, sh1, 0.24, sh_top, 0, 1, int_mat_idx, 3, 4, paver_idx=5)
                    shutters_3d += 1
                elif not has_openings:
                    append_3d_corrugated_shutter(bm, uv, a_xz, tx, tz, n_b, sh0, sh1, 0.24, sh_top, 0, 1, step_idx=4)
                    shutters_3d += 1
            if depth_scale < 1.0:
                _compress_shop_projection(bm, first_vertex, a_xz, n_b, depth_scale)

    (Path(__file__).with_name("out") / "shopfront_3d_anchors.json").write_text(json.dumps(sign_anchors, indent=2), encoding="utf-8")

    out_objs = [*balcony_side_objs]
    if signs_built > 0:
        s_mesh = bpy.data.meshes.new("V1_BandraShopfronts3D")
        bm.to_mesh(s_mesh)
        bm.free()
        for m in all_mats:
            s_mesh.materials.append(m)
        s_obj = bpy.data.objects.new("V1_BandraShopfronts3D", s_mesh)
        s_obj["bandra_section"] = "near"
        collection.objects.link(s_obj)
        out_objs.append(s_obj)
    else:
        bm.free()

    # Lean solid collision boxes for low reachable balcony slabs (z <= 4.2 m) — avoids 700K window-frame tris!
    low_balcs = [b for b in balcony_slabs if b[2] <= 4.2]
    if low_balcs:
        bm_bc = bmesh.new()
        uv_bc = bm_bc.loops.layers.uv.new("UVMap")
        for bx, bz, zb, wx, wy in low_balcs:
            hx, hy = min(wx * 0.5, 2.2), min(wy * 0.5, 2.2)
            _add_box(bm_bc, uv_bc, (bx - hx, -bz), (bx + hx, -bz), (0.0, 1.0), zb - 0.16, zb + 0.95, -hy, hy, 0)
        bc_mesh = bpy.data.meshes.new("V1_BandraBalconyCollision")
        bm_bc.to_mesh(bc_mesh)
        bm_bc.free()
        bc_obj = bpy.data.objects.new("V1_BandraBalconyCollision", bc_mesh)
        bc_obj["bandra_section"] = "collision"
        bc_obj["bandra_collision"] = True
        collection.objects.link(bc_obj)
        out_objs.append(bc_obj)

    # Reuse existing GameDevAssets (urban-street-cc0) rooftop water tanks & condensers on flat roofs!
    repo_root = Path(__file__).resolve().parents[6]
    reused_count = 0
    tank_glb = repo_root / "prototype/world/props/rooftop_water_tank.glb"
    cond_glb = repo_root / "prototype/world/props/rooftop_condenser_pair.glb"
    feeder_glb = repo_root / "assets/generated/mumbai-outdoor-electrical-feeder-pillar-v001/mumbai-outdoor-electrical-feeder-pillar-v001.glb"

    tank_tpl = _import_glb_template(tank_glb, {o.name for o in bpy.data.objects}) if tank_glb.is_file() else None
    cond_tpl = _import_glb_template(cond_glb, {o.name for o in bpy.data.objects}) if cond_glb.is_file() else None
    feeder_tpl = _import_glb_template(feeder_glb, {o.name for o in bpy.data.objects}) if feeder_glb.is_file() else None

    rooftop_props, omitted_roofs = _build_supported_rooftop_props(
        originals, scene.get("buildings", []), tank_tpl, cond_tpl, collection, roof_clearance)
    out_objs.extend(rooftop_props)
    reused_count += len(rooftop_props)

    # Place reusable BEST outdoor electrical feeder pillars + approved Poly Haven CC0 `utility_box_01`
    # along safe sidewalk setbacks (with SOLID collision!)
    cc0_root = repo_root / "assets/thirdparty_cc0/polyhaven/models"
    cc0_util_gltf = cc0_root / "utility_box_01/utility_box_01_1k.gltf"
    util_tpl = _import_glb_template(cc0_util_gltf, {o.name for o in bpy.data.objects}) if cc0_util_gltf.is_file() else None
    if feeder_tpl is not None or util_tpl is not None:
        # Verified sidewalk-setback feeder pillar & utility-box spots (STRICTLY clear of B.J. Road,
        # Hill Road, Waroda Road, Chapel Road & all OSM carriageways -> ZERO boxes on roads!)
        feeder_spots = [
            (11.0, -92.0, 1.57), (14.5, -240.0, 1.57), (64.0, -96.0, 0.4),
            (132.0, -146.0, 0.2),
            None,  # Retired Chapel Road placement. Keep the later prop IDs and model choices stable.
            (33.6, 260.0, 1.5),
            (15.2, -165.0, 1.57), (15.8, -310.0, 1.57), (34.4, 220.0, 1.5),
        ]
        for idx_f, spot in enumerate(feeder_spots):
            if spot is None:
                continue
            fx, fz, fyaw = spot
            # Push cleanly onto verified sidewalk (>= 0.85 m outside EVERY active & OSM road!)
            pushed = all_roads.push_outside_road(fx, fz, min_margin=0.85, max_shift=5.0)
            if pushed is None:
                continue
            fx, fz = pushed
            if keep_out.mask(np.array([[fx, fz], [fx+0.65, fz], [fx-0.65, fz], [fx, fz+0.65], [fx, fz-0.65]])).any():
                continue
            if any(x0 - 0.55 <= fx <= x1 + 0.55 and z0 - 0.55 <= fz <= z1 + 0.55 and point_in_poly_xz(fx, fz, poly)
                   for _, x0, x1, z0, z1, poly in all_bldg_boxes):
                continue
            tpl_u = util_tpl if (idx_f % 2 == 1 and util_tpl is not None) else feeder_tpl
            if tpl_u is None:
                continue
            fo = bpy.data.objects.new(f"V1_ReusedFeederPillar_{idx_f:02d}", tpl_u)
            fo.location = (fx, -fz, 0.04)
            fo.rotation_euler.z = fyaw
            if tpl_u is util_tpl:
                fo.scale = (1.28, 1.28, 1.28)
            fo["bandra_section"] = "props"
            fo["bandra_collision"] = True
            collection.objects.link(fo)
            out_objs.append(fo)
            reused_count += 1

    # Place approved Poly Haven CC0 `exterior_aircon_unit` split-AC condensers (decimated cleanly to ~2.2K tris!)
    cc0_ac_gltf = cc0_root / "exterior_aircon_unit/exterior_aircon_unit_1k.gltf"
    ac_tpl = _import_glb_template(cc0_ac_gltf, {o.name for o in bpy.data.objects}, decimate_ratio=0.14) if cc0_ac_gltf.is_file() else None
    ac_placed = 0
    if ac_tpl is not None:
        for anc in sign_anchors[:32]:
            ax, az = anc["center_xz"]
            nx_a, nz_a = anc["normal_xz"]
            # Offset horizontally onto solid masonry pier between bays (tangent = (-nz_a, nx_a)) at z=3.36m
            # so AC condensers NEVER cover upper-floor window glass!
            tx_a, tz_a = -nz_a, nx_a
            ac_o = bpy.data.objects.new(f"V1_CC0_Aircon_{ac_placed:02d}", ac_tpl)
            ac_o.location = (ax + tx_a * 1.45 + nx_a * 0.26, -(az + tz_a * 1.45 + nz_a * 0.26), 3.36)
            ac_o.rotation_euler.z = math.atan2(-nz_a, nx_a) + math.pi * 0.5
            ac_o.scale = (0.54, 0.60, 0.60)
            ac_o["bandra_section"] = "props"
            collection.objects.link(ac_o)
            out_objs.append(ac_o)
            ac_placed += 1
            reused_count += 1

    stats = {
        "3d_signboards": signs_built,
        "unique_signs_used": len({a["sign_idx"] for a in sign_anchors}),
        "3d_corrugated_shutters": shutters_3d,
        "gullies_skipped": gullies_skipped,
        "balcony_board_clamps": balcony_clamps,
        "balcony_access_doors": balcony_doors_built,
        "balcony_doors_missing_fit_omitted": balcony_doors_unfitted,
        "cc0_aircons": ac_placed,
        "reused_roof_props": len(rooftop_props),
        "unsupported_roof_props_omitted": omitted_roofs,
        "reused_repo_props": reused_count,
    }
    print(f"[BandraShopfront3DKit] {stats}", flush=True)
    return out_objs, stats
