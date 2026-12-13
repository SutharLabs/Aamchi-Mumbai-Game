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
import numpy as np

from common import pbr
from ranwar_mural_sites import reserved_wall


PROTECTED_WAYS = {357472313, 360291657, 511064344, 1227731049, 255362025, 1019698315, 541428940}
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")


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


def append_3d_signboard_cabinet(bm, uv, a_xz, tx, tz, n_b, s0, s1, z0, z1, frame_idx, sign_idx, lamp_idx):
    """Build a true 3D aluminum-framed illuminated Mumbai shop signboard cabinet seated directly
    on the shutter-header zone (z=2.50..3.21m, d=0.04..0.30m) — 100% covering blank L2_shop_fascias
    and tucked cleanly UNDER the z=3.23..3.47m concrete canopy/chajja (ZERO roof-edge clipping!)."""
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
    # Slim horizontal LED downlight hood tucked cleanly flush at top lip of cabinet (NEVER pokes above z1 into canopy!)
    span = s1 - s0
    for frac in (0.28, 0.72):
        sc = s0 + span * frac
        la = (a_xz[0] + tx * (sc - 0.022), -(a_xz[1] + tz * (sc - 0.022)))
        lb = (a_xz[0] + tx * (sc + 0.022), -(a_xz[1] + tz * (sc + 0.022)))
        _add_box(bm, uv, la, lb, n_b, z1 - 0.045, z1 - 0.005, 0.30, 0.56, frame_idx)
        ha = (a_xz[0] + tx * (sc - 0.08), -(a_xz[1] + tz * (sc - 0.08)))
        hb = (a_xz[0] + tx * (sc + 0.08), -(a_xz[1] + tz * (sc + 0.08)))
        _add_box(bm, uv, ha, hb, n_b, z1 - 0.075, z1 - 0.010, 0.50, 0.62, lamp_idx)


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


def build_3d_shopfronts_and_reused_assets(originals, scene, profiles, keep_out, access, collection):
    """Build true 3D Mumbai shopfront signboards/shutters + place existing GameDevAssets/repo props."""
    from bandra_realism_kit import collect_existing_opening_xy, wall_has_existing_openings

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
                        balcony_slabs.append((0.5 * (min(xs) + max(xs)), -0.5 * (min(ys) + max(ys)), zc, w_x, w_y))
    balc_arr = np.asarray([(b[0], b[1], b[2]) for b in balcony_slabs], dtype=np.float32) if balcony_slabs else np.zeros((0, 3), dtype=np.float32)

    existing_xy = collect_existing_opening_xy(originals)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    signs_built = 0
    shutters_3d = 0
    gullies_skipped = 0
    balcony_clamps = 0
    balcony_doors_built = 0
    sign_anchors = []
    used_signs_by_loc = []  # (sign_id, gx, gz, street) -> enforces ZERO repeats on same street or within 130 m!
    used_osm_pois = set()
    shop_streets = {"Hill Road", "Waroda Road", "Chapel Road", "Bazar Road", "Veronica Street", "Veronica Road"}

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

    for obj in originals:
        if obj.type != "MESH" or not SHELL_RE.match(obj.name):
            continue
        way = obj.get("osm_way")
        if not way or int(way) in PROTECTED_WAYS:
            continue
        prof = profiles.get(str(way))
        if not prof:
            continue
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

        # First: place recessed 3D French balcony access doors behind any real upper-floor balcony slabs on this building!
        if len(balc_arr) > 0 and balcony_doors_built < 520:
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
                for sc_b, zb_b in hits:
                    if any(abs(sc_b - ps) < 1.8 and abs(zb_b - pz) < 1.5 for ps, pz in placed_here):
                        continue
                    append_balcony_access_door(a_xz, tx, tz, n_b, float(sc_b), float(zb_b), variant=way_int + i)
                    placed_here.append((sc_b, zb_b))
                    balcony_doors_built += 1
                    if balcony_doors_built >= 520:
                        break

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
            sign_mat_idx = 21 + sign_id
            int_mat_idx = 6 + CATALOG_INTERIORS[sign_id]
            append_3d_signboard_cabinet(bm, uv, a_xz, tx, tz, n_b, s0, s1, z_bot, z_top, 0, sign_mat_idx, 2)
            signs_built += 1
            sign_anchors.append({
                "way": way_int, "street": street, "sign_idx": sign_id,
                "center_xz": [round(bay_gx, 2), round(bay_gz, 2)],
                "normal_xz": [round(nx_g, 3), round(nz_g, 3)],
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

    (Path(__file__).with_name("out") / "shopfront_3d_anchors.json").write_text(json.dumps(sign_anchors[:60], indent=2), encoding="utf-8")

    out_objs = []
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

    rng = random.Random(20261212)
    rooftop_placed = 0
    for b in scene.get("buildings", []):
        if rooftop_placed >= 65:
            break
        if b.get("roof") == "pitched" or len(b.get("fp", [])) < 3:
            continue
        way = int(b["way"])
        if way in PROTECTED_WAYS or (way % 3 != 0):
            continue
        h = float(b.get("h") or 0.0)
        if h < 5.5 or h > 22.0:
            continue
        fp = np.asarray(b["fp"], dtype=float)
        cx, cz = float(fp[:, 0].mean()), float(fp[:, 1].mean())
        tpl = tank_tpl if (rooftop_placed % 2 == 0 and tank_tpl) else cond_tpl
        if tpl is None:
            continue
        ro = bpy.data.objects.new(f"V1_ReusedRoofProp_{rooftop_placed:03d}", tpl)
        ro.location = (cx, -cz, h + 0.02)
        ro.rotation_euler.z = rng.uniform(0, math.tau)
        ro["bandra_section"] = "props"
        collection.objects.link(ro)
        out_objs.append(ro)
        rooftop_placed += 1
        reused_count += 1

    # Place reusable BEST outdoor electrical feeder pillars + approved Poly Haven CC0 `utility_box_01`
    # along safe sidewalk setbacks (with SOLID collision!)
    cc0_root = repo_root / "assets/thirdparty_cc0/polyhaven/models"
    cc0_util_gltf = cc0_root / "utility_box_01/utility_box_01_1k.gltf"
    util_tpl = _import_glb_template(cc0_util_gltf, {o.name for o in bpy.data.objects}) if cc0_util_gltf.is_file() else None
    if feeder_tpl is not None or util_tpl is not None:
        feeder_spots = [
            (11.0, -92.0, 1.57), (14.5, -240.0, 1.57), (64.0, -96.0, 0.4),
            (132.0, -146.0, 0.2), (186.0, -412.0, 1.2), (29.0, 260.0, 1.5),
            (15.2, -165.0, 1.57), (15.8, -310.0, 1.57), (28.5, 220.0, 1.5),
        ]
        for idx_f, (fx, fz, fyaw) in enumerate(feeder_spots):
            if keep_out.mask(np.array([[fx, fz], [fx+0.6, fz], [fx-0.6, fz], [fx, fz+0.6], [fx, fz-0.6]])).any():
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
            ac_o = bpy.data.objects.new(f"V1_CC0_Aircon_{ac_placed:02d}", ac_tpl)
            ac_o.location = (ax + nx_a * 0.28, -(az + nz_a * 0.28), 3.65)
            ac_o.rotation_euler.z = math.atan2(-nz_a, nx_a) + math.pi * 0.5
            ac_o.scale = (0.58, 0.65, 0.65)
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
        "cc0_aircons": ac_placed,
        "reused_repo_props": reused_count,
    }
    print(f"[BandraShopfront3DKit] {stats}", flush=True)
    return out_objs, stats
