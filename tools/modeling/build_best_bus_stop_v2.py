"""Piece-by-Piece True-3D Generator for Reusable Configurable Mumbai BEST Bus Shelter (v002).

Built using the Mumbai Realistic Piece-by-Piece 3D Workshop (`mumbai_3d_workshop.py`):
  - Chamfered raised 14 cm concrete footpath plinth + sloped pedestrian/wheelchair end ramps +
    chamfered alternating BMC kerb blocks + tactile warning pavers — WITH SOLID WALKABLE
    PLINTH COLLISION (`ECB_Yes`) so Omkar's feet NEVER sink beneath the bus-stop footpath!
  - 4 lathed cylindrical tubular steel columns with bolted chamfered baseplates & hex anchor bolts
  - Welded triangular steel gussets & arched cantilevered steel roof ribs
  - True 3D ribbed corrugated polycarbonate cantilevered roof + rear rainwater gutter & downspout
  - Carved-recess 3D aluminum BEST red/white configurable bilingual header lightbox (`ST. PETER'S CHURCH` / `सेंट पीटर्स चर्च`)
  - Mullioned sky-reflective tempered glass windscreens with aluminum glazing beads & kickplate
  - Contoured 4-seat stainless steel bench with curved lumbar slats & 5 curved tubular armrests
  - Carved-recess 3D backlit advert cabinet + configurable BEST route timetable totem
  - Cylindrical red freestanding BEST bus-stop pole with bolted collar & embossed `BEST / बस थांबा` plate
  - Cylindrical lathed stainless BMC hooded litter bin

Run standalone to verify manifoldness, export GLB & render 4-view studio proof card:
  blender -b --factory-startup -P tools/modeling/build_best_bus_stop_v2.py
"""

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
OUT_DIR = ROOT / "assets/generated/best-bus-stop-v002"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_3d_workshop import MumbaiWorkshop, make_pbr_material, render_4view_studio_sheet

# --- Real-Life Mumbai BEST Modern Steel Shelter Dimensions (metres) ---
PLINTH_W = 6.60
PLINTH_D = 2.15
PLINTH_H = 0.14
RAMP_L = 0.80
COL_XS = (-2.25, -0.75, 0.75, 2.25)
COL_Y = 0.62
COL_H = 2.60             # from plinth top (0.14) to roof beam (2.74)
ROOF_W = 5.04
HEADER_W = 5.08
HEADER_H = 0.50


def ensure_bus_stop_materials(slug="st_peters", header_tex="best_stop_header_st_peters.png",
                              routes_tex="best_stop_routes_st_peters.png",
                              advert_tex="best_stop_advert_st_peters.png"):
    cc0_nrm_hits = sorted((ROOT / "assets/thirdparty_cc0/polyhaven/textures/chipped_concrete").glob("*nor_gl*"))
    conc_nrm = cc0_nrm_hits[0] if cc0_nrm_hits else (TEX_DIR / "concrete_normal.png")
    return [
        ("steel_frame", make_pbr_material("V2_best_steel", "#3B4046", roughness=0.46, metallic=0.76)),
        ("steel_bench", make_pbr_material("V2_best_bench", "#ADB3B8", roughness=0.38, metallic=0.84)),
        ("best_red",    make_pbr_material("V2_best_red",   "#9E181B", roughness=0.46, metallic=0.10)),
        ("polycarb",    make_pbr_material("V2_best_polycarb", "#667E90", roughness=0.30, metallic=0.14)),
        ("glass_sky",   make_pbr_material("V2_best_glass", "#DCE8F0", roughness=0.22, metallic=0.04, alpha=0.28)),
        ("plinth_conc", make_pbr_material("V2_best_plinth", (1.0, 0.80, 0.65), roughness=0.86,
                                          tex_path=TEX_DIR / "hill_road_pavers.jpg", normal_path=TEX_DIR / "hill_road_pavers_normal.png", normal_strength=0.52, uv_scale=(1.2, 1.2))),
        ("kerb_stone",  make_pbr_material("V2_best_kerb_stone", (0.72, 0.69, 0.64), roughness=0.88,
                                          tex_path=TEX_DIR / "concrete.jpg", normal_path=conc_nrm, normal_strength=0.65)),
        ("bmc_yellow",  make_pbr_material("V2_best_yellow", (1.0, 1.0, 1.0), roughness=0.86,
                                          tex_path=TEX_DIR / "bmc_divider_yellow_weathered.jpg", normal_path=conc_nrm, normal_strength=0.75)),
        ("bmc_black",   make_pbr_material("V2_best_black",  (1.0, 1.0, 1.0), roughness=0.90,
                                          tex_path=TEX_DIR / "bmc_divider_black_weathered.jpg", normal_path=conc_nrm, normal_strength=0.75)),
        ("bin_green",   make_pbr_material("V2_best_bin_green", "#1D7A36", roughness=0.48, metallic=0.06)),
        ("bin_blue",    make_pbr_material("V2_best_bin_blue",  "#18569E", roughness=0.48, metallic=0.06)),
        ("led_glow",    make_pbr_material("V2_best_led",    "#FFF6E0", roughness=0.14,
                                          emission_color="#FFF3D4", emission_strength=3.2)),
        ("header_sign", make_pbr_material(f"V2_best_header_{slug}", (1.0, 1.0, 1.0), roughness=0.42,
                                          tex_path=TEX_DIR / header_tex, emission_color="FROM_TEX", emission_strength=0.22)),
        ("routes_sign", make_pbr_material(f"V2_best_routes_{slug}", (1.0, 1.0, 1.0), roughness=0.46,
                                          tex_path=TEX_DIR / routes_tex)),
        ("advert_sign", make_pbr_material(f"V2_best_advert_{slug}", (1.0, 1.0, 1.0), roughness=0.38,
                                          tex_path=TEX_DIR / advert_tex, emission_color="FROM_TEX", emission_strength=0.28)),
        ("pole_sign",   make_pbr_material("V2_best_pole_sign", (1.0, 1.0, 1.0), roughness=0.42,
                                          tex_path=TEX_DIR / "best_pole_sign.png")),
    ]


def build_best_bus_stop_v2_meshes(slug="st_peters", header_tex="best_stop_header_st_peters.png",
                                  routes_tex="best_stop_routes_st_peters.png",
                                  advert_tex="best_stop_advert_st_peters.png",
                                  collection=None):
    """Build both the true-3D visual shelter mesh AND its matching solid walkable+structural collision mesh."""
    mats = ensure_bus_stop_materials(slug, header_tex, routes_tex, advert_tex)
    ws = MumbaiWorkshop(mats, seed=303)

    # 1. Seamless Bandra footpath paver floor (z=0.142 m, matching surrounding Hill Rd / B.J. Rd sidewalk!)
    #    with wide feathered transition ramps on BOTH ends (1.15 m) AND gentle rear taper into sidewalk
    #    so the bus stop blends organically into the pavement instead of sitting like a detached slab!
    ws.stack([
        (-0.02, PLINTH_W + 0.16, 0.02, PLINTH_D + 0.16),
        (PLINTH_H + 0.002, PLINTH_W - 0.02, 0.018, PLINTH_D - 0.02),
    ], "plinth_conc", center=(-0.10, -0.02), uv_scale=0.55)
    # Wide feathered sidewalk-blending ramps on BOTH ends (sloping smoothly from 0.142 m -> 0.102 m into sidewalk!)
    for x_hi, x_lo in ((-3.36, -4.52), (3.16, 4.32)):
        pts_ramp = ((x_lo, -0.02), (x_hi, -0.02), (x_hi, PLINTH_H + 0.002), (x_lo, 0.102))
        m = ws.mark()
        y0, y1 = -1.09, 1.08
        v_f = [ws.bm.verts.new((px, y0, pz)) for px, pz in pts_ramp]
        v_b = [ws.bm.verts.new((px, y1, pz)) for px, pz in pts_ramp]
        if x_lo > x_hi:
            v_f, v_b = list(reversed(v_f)), list(reversed(v_b))
        for k in range(4):
            ws.bm.faces.new((v_f[k], v_f[(k + 1) % 4], v_b[(k + 1) % 4], v_b[k]))
        ws.bm.faces.new(list(reversed(v_f)))
        ws.bm.faces.new(v_b)
        _, fs_r = ws.since(m)
        ws._paint(fs_r, "plinth_conc", uv_scale=0.55)
    # Gentle rear apron skirt blending cleanly into rear footpath (y = +1.05 .. +1.58, z = 0.142 -> 0.105 m)
    m_rear = ws.mark()
    x0_r, x1_r = -3.45, 3.25
    pts_rear = ((1.05, -0.02), (1.58, -0.02), (1.58, 0.105), (1.05, PLINTH_H + 0.002))
    vl = [ws.bm.verts.new((x0_r, py, pz)) for py, pz in pts_rear]
    vr = [ws.bm.verts.new((x1_r, py, pz)) for py, pz in pts_rear]
    for k in range(4):
        ws.bm.faces.new((vl[k], vr[k], vr[(k + 1) % 4], vl[(k + 1) % 4]))
    ws.bm.faces.new(list(reversed(vl)))
    ws.bm.faces.new(vr)
    _, fs_rear = ws.since(m_rear)
    ws._paint(fs_rear, "plinth_conc", uv_scale=0.55)

    # Flush recessed (+3 mm) tactile yellow warning blister strip along front boarding edge (y = -0.84)
    ws.chamfer_box((0.0, -0.84, PLINTH_H + 0.003), (5.10, 0.28, 0.006), "bmc_yellow", chamfer=0.002)
    for tx_i in range(-16, 17):
        for ty in (-0.90, -0.84, -0.78):
            ws.chamfer_box((tx_i * 0.15, ty, PLINTH_H + 0.008), (0.042, 0.042, 0.005), "bmc_yellow", chamfer=0.002)

    # Flush weathered granite Bandra kerbstone headers integrated seamlessly along front roadside edge (y = -1.14)
    for ki in range(11):
        kx = -3.70 + ki * 0.72
        kmat = "kerb_stone" if ki in (0, 10) else ("bmc_yellow" if (ki % 2 == 0) else "bmc_black")
        kh = 0.125 if ki in (0, 10) else 0.143
        ws.stack([
            (-0.02, 0.71, 0.010, 0.14),
            (kh * 0.72, 0.71, 0.010, 0.13),
            (kh, 0.70, 0.014, 0.115),
        ], kmat, center=(kx, -1.14), uv_scale=1.1)

    # 2. Four cylindrical tubular steel support columns + bolted anchor baseplates + hex bolts + welded gussets!
    for cx in COL_XS:
        # Chamfered steel baseplate + 4 hex anchor bolts
        ws.chamfer_box((cx, COL_Y, PLINTH_H + 0.018), (0.28, 0.28, 0.036), "steel_frame", chamfer=0.016)
        for bx in (-0.095, 0.095):
            for by in (-0.095, 0.095):
                ws.lathe([(PLINTH_H + 0.035, 0.012), (PLINTH_H + 0.056, 0.012)],
                         "steel_bench", sides=6, center=(cx + bx, COL_Y + by), smooth=False)
        # Cylindrical tubular steel main column (12-sided smooth) + collar ring
        ws.lathe([
            (PLINTH_H + 0.036, 0.072),
            (PLINTH_H + 0.220, 0.062),
            (PLINTH_H + COL_H, 0.060),
        ], "steel_frame", sides=12, center=(cx, COL_Y), smooth=True)
        # Curved tubular cantilevered arched roof rib sweeping solidly into rear of header (-0.86)!
        rib_pts = [
            (cx, 0.80 - 1.66 * (s / 8.0), 2.70 + 0.24 * math.sin(math.pi * (s / 8.0)))
            for s in range(9)
        ]
        ws.tube(rib_pts, 0.036, "steel_frame", sides=10, smooth=True)
        # Heavy visible bolted triangular steel cantilever gusset bracket connecting roof beam to header lightbox!
        ws.chamfer_box((cx, -0.82, 2.74), (0.08, 0.16, 0.28), "steel_frame", chamfer=0.008)
        ws.bar((cx, -0.58, 2.86), (cx, -0.86, 2.62), 0.048, 0.048, "steel_frame", chamfer=0.006)
        # Diagonal structural knee-brace tying column to arched cantilever rib!
        ws.bar((cx, COL_Y - 0.05, 2.26), (cx, 0.05, 2.86), 0.045, 0.045, "steel_frame", chamfer=0.008)

    # 3. SOLID CONTINUOUS Monsoon-Proof Curved Corrugated Polycarbonate Roof Deck (ZERO gaps!) + gutter + downspout + LED!
    n_arc = 10
    n_ribs = 14
    arc_yz = [(0.80 - 1.66 * (s / n_arc), 2.74 + 0.24 * math.sin(math.pi * (s / n_arc))) for s in range(n_arc + 1)]
    # Extrude continuous watertight curved polycarbonate roof shell across X = [-ROOF_W/2 .. +ROOF_W/2]
    m_roof = ws.mark()
    rx0, rx1 = -ROOF_W * 0.5, ROOF_W * 0.5
    thick = 0.024
    top_l = [ws.bm.verts.new((rx0, y, z + thick * 0.5)) for y, z in arc_yz]
    top_r = [ws.bm.verts.new((rx1, y, z + thick * 0.5)) for y, z in arc_yz]
    bot_l = [ws.bm.verts.new((rx0, y, z - thick * 0.5)) for y, z in arc_yz]
    bot_r = [ws.bm.verts.new((rx1, y, z - thick * 0.5)) for y, z in arc_yz]
    for s in range(n_arc):
        ws.bm.faces.new((top_l[s], top_r[s], top_r[s + 1], top_l[s + 1]))
        ws.bm.faces.new((bot_l[s + 1], bot_r[s + 1], bot_r[s], bot_l[s]))
        ws.bm.faces.new((top_l[s], top_l[s + 1], bot_l[s + 1], bot_l[s]))
        ws.bm.faces.new((top_r[s + 1], top_r[s], bot_r[s], bot_r[s + 1]))
    ws.bm.faces.new((top_l[0], bot_l[0], bot_r[0], top_r[0]))
    ws.bm.faces.new((top_r[-1], bot_r[-1], bot_l[-1], top_l[-1]))
    _, fs_roof = ws.since(m_roof)
    ws._paint(fs_roof, "polycarb", smooth=False, uv_scale=1.0)
    # 14 raised 3D longitudinal standing-seam ribs seated ON TOP of the solid deck!
    for ri in range(n_ribs):
        rx = -2.42 + ri * (4.84 / (n_ribs - 1))
        seam_pts = [(rx, y, z + 0.022) for y, z in arc_yz]
        ws.tube(seam_pts, 0.012, "steel_frame", sides=6, smooth=False)
    # Rear recessed rainwater gutter & steel downspout pipe along rightmost column!
    ws.chamfer_box((0.0, 0.84, 2.66), (ROOF_W + 0.08, 0.14, 0.11), "steel_frame", chamfer=0.012)
    ws.tube([(2.40, 0.84, 2.62), (2.40, 0.78, 2.35), (2.36, 0.68, PLINTH_H + 0.08), (2.36, 0.88, PLINTH_H + 0.04)],
            0.032, "steel_frame", sides=10, smooth=True)
    # Visible glowing warm-white LED tube batten under canopy ceiling!
    ws.chamfer_box((0.0, -0.18, 2.86), (4.10, 0.18, 0.055), "steel_frame", chamfer=0.008)
    ws.chamfer_box((0.0, -0.18, 2.82), (3.92, 0.12, 0.030), "led_glow", chamfer=0.005)

    # 4. True Carved-Recess 3D Configurable BEST Red & White Header Fascia Lightbox (strictly IN FRONT of ribs!)
    ws.carved_panel_box((0.0, -0.95, 2.75), (HEADER_W, 0.22, HEADER_H),
                        outer_mat="best_red", back_mat="header_sign",
                        frame_side=0.055, frame_tb=0.040, recess_depth=0.035,
                        chamfer=0.014, front_uv_full=True, both_sides=True)

    # 5. Open-Framed See-Through Milky-Frosted Tempered Glass Windscreens (ZERO opaque metal backing!)
    ws.chamfer_box((-0.75, COL_Y, PLINTH_H + 0.14), (3.06, 0.08, 0.22), "steel_frame", chamfer=0.010)
    ws.chamfer_box((-0.75, COL_Y, 2.48), (3.06, 0.08, 0.09), "steel_frame", chamfer=0.010)
    for gx_c in (-1.50, 0.00):
        # Perimeter mullions framing genuine transparent milky-frosted glass pane
        ws.chamfer_box((gx_c - 0.68, COL_Y, 1.41), (0.045, 0.065, 2.04), "steel_frame", chamfer=0.006)
        ws.chamfer_box((gx_c + 0.68, COL_Y, 1.41), (0.045, 0.065, 2.04), "steel_frame", chamfer=0.006)
        ws.chamfer_box((gx_c, COL_Y, 1.41), (1.32, 0.014, 2.00), "glass_sky", chamfer=0.002)

    # 6. Contoured 4-Seat Stainless Steel Bench with 3D Curved Slats, 5 Curved Tubular Armrests & Bolted Legs!
    # 5 longitudinal contoured stainless seat slats + 4 lumbar backrest slats
    seat_profile = ((0.06, 0.56), (0.14, 0.59), (0.24, 0.60), (0.34, 0.59), (0.43, 0.58))
    for sy, sz in seat_profile:
        ws.chamfer_box((-0.75, sy, sz), (2.68, 0.072, 0.026), "steel_bench", chamfer=0.006)
    back_profile = ((0.47, 0.70), (0.49, 0.80), (0.50, 0.90), (0.49, 1.00))
    for by, bz in back_profile:
        ws.chamfer_box((-0.75, by, bz), (2.68, 0.026, 0.076), "steel_bench", chamfer=0.006)
    # 3 bolted support pedestals
    for lx in (-1.92, -0.75, 0.42):
        ws.chamfer_box((lx, 0.26, PLINTH_H + 0.014), (0.14, 0.42, 0.028), "steel_frame", chamfer=0.008)
        ws.bar((lx, 0.14, PLINTH_H + 0.028), (lx, 0.18, 0.58), 0.055, 0.055, "steel_frame", chamfer=0.008)
        ws.bar((lx, 0.42, PLINTH_H + 0.028), (lx, 0.46, 0.98), 0.055, 0.055, "steel_frame", chamfer=0.008)
    # 5 curved tubular stainless armrests
    for ax in (-2.04, -1.39, -0.75, -0.10, 0.54):
        ws.tube([(ax, 0.08, 0.58), (ax, 0.06, 0.74), (ax, 0.26, 0.76), (ax, 0.48, 0.74)],
                0.018, "steel_bench", sides=8, smooth=True)

    # 7. Carved-Recess 3D Backlit Aluminum Advert Lightbox Cabinet!
    ws.carved_panel_box((1.52, 0.56, 1.38), (1.36, 0.24, 2.02),
                        outer_mat="steel_frame", back_mat="advert_sign",
                        frame_side=0.065, frame_tb=0.065, recess_depth=0.040,
                        chamfer=0.014, front_uv_full=True, both_sides=True)
    # BEST red accent top crown trim on lightbox
    ws.chamfer_box((1.52, 0.56, 2.41), (1.38, 0.26, 0.065), "best_red", chamfer=0.010)

    # 8. Carved-Recess BEST Route Timetable Totem + Freestanding Cylindrical Red BEST Pole & Embossed Plate!
    ws.carved_panel_box((-2.62, 0.44, 1.34), (0.56, 0.16, 1.84),
                        outer_mat="steel_frame", back_mat="routes_sign",
                        frame_side=0.040, frame_tb=0.045, recess_depth=0.028,
                        chamfer=0.010, front_uv_full=True, both_sides=False)
    ws.chamfer_box((-2.62, 0.44, 2.30), (0.60, 0.18, 0.12), "best_red", chamfer=0.012)
    ws.chamfer_box((-2.62, 0.44, PLINTH_H + 0.14), (0.48, 0.18, 0.28), "steel_frame", chamfer=0.010)

    # Iconic cylindrical red BEST bus-stop pole terminating cleanly in a bolted collar BELOW the sign frame (zero piercing!)
    ws.lathe([(PLINTH_H, 0.095), (PLINTH_H + 0.05, 0.085), (PLINTH_H + 0.06, 0.046), (2.64, 0.042)],
             "best_red", sides=14, center=(-3.12, -0.40), smooth=True)
    # Bolted steel mounting yoke collar uniting pole top (2.64) to bottom of embossed BEST sign cabinet (2.68)
    ws.chamfer_box((-3.12, -0.40, 2.66), (0.18, 0.12, 0.06), "steel_frame", chamfer=0.008)
    ws.carved_panel_box((-3.12, -0.40, 2.98), (0.64, 0.10, 0.60),
                        outer_mat="best_red", back_mat="pole_sign",
                        frame_side=0.032, frame_tb=0.032, recess_depth=0.022,
                        chamfer=0.012, front_uv_full=True, both_sides=True)
    # Small stainless finial cap seated cleanly ON TOP of the sign frame (z = 3.28..3.36)
    ws.lathe([(3.28, 0.048), (3.33, 0.036), (3.36, 0.010)], "steel_bench", sides=14, center=(-3.12, -0.40), smooth=True)

    # 9. Authentic Mumbai BMC Dual Green (Wet Waste) + Blue (Dry Waste) Swing-Bin Stand beside right column!
    ws.chamfer_box((2.68, 0.34, PLINTH_H + 0.018), (0.84, 0.32, 0.036), "steel_frame", chamfer=0.010)
    for bx in (2.34, 3.02):
        ws.lathe([(PLINTH_H + 0.036, 0.024), (PLINTH_H + 0.96, 0.024)], "steel_frame", sides=10, center=(bx, 0.34), smooth=True)
    ws.bar((2.34, 0.34, PLINTH_H + 0.94), (3.02, 0.34, PLINTH_H + 0.94), 0.044, 0.044, "steel_frame", chamfer=0.006)
    for bx, bmat in ((2.52, "bin_green"), (2.84, "bin_blue")):
        ws.stack([
            (PLINTH_H + 0.24, 0.25, 0.03, 0.25),
            (PLINTH_H + 0.72, 0.29, 0.03, 0.29),
            (PLINTH_H + 0.76, 0.31, 0.02, 0.31),
        ], bmat, center=(bx, 0.34), uv_scale=1.2)
        ws.chamfer_box((bx, 0.34, PLINTH_H + 0.85), (0.28, 0.28, 0.10), bmat, chamfer=0.025)

    vis_obj, vis_report = ws.build_object(f"V1_BestBusStop_{slug}", collection=collection, remove_buried=True)

    # 10. DEDICATED SOLID COLLISION MESH INCLUDING WALKABLE FOOTPATH PLINTH & END RAMPS!
    #     Fixes the bug where player feet sank 14 cm beneath the bus stop footpath!
    col_mat = [("col", make_pbr_material("V2_best_col", (0.5, 0.5, 0.5), roughness=0.9))]
    wc = MumbaiWorkshop(col_mat, seed=304)
    # SOLID WALKABLE PLINTH SLAB (z = 0.0 .. PLINTH_H = 0.14 m — exact match to visual footpath top!)
    wc.chamfer_box((-0.10, -0.02, PLINTH_H * 0.5), (PLINTH_W - 0.04, PLINTH_D - 0.04, PLINTH_H), "col")
    # Sloped walkable ramp collision wedges at both ends
    for x_hi, x_lo in ((-3.38, -4.18), (3.18, 3.98)):
        pts_ramp = ((x_lo, -0.02), (x_hi, -0.02), (x_hi, PLINTH_H), (x_lo, 0.015))
        m = wc.mark()
        v_f = [wc.bm.verts.new((px, -1.06, pz)) for px, pz in pts_ramp]
        v_b = [wc.bm.verts.new((px,  1.02, pz)) for px, pz in pts_ramp]
        if x_lo > x_hi:
            v_f, v_b = list(reversed(v_f)), list(reversed(v_b))
        for k in range(4):
            wc.bm.faces.new((v_f[k], v_f[(k + 1) % 4], v_b[(k + 1) % 4], v_b[k]))
        wc.bm.faces.new(list(reversed(v_f)))
        wc.bm.faces.new(v_b)
        _, fs_r = wc.since(m)
        wc._paint(fs_r, "col")
    # Per-part structural blockers (keeps walk-in bay 100% open while blocking back wall, bench, lightbox, totem, pole & bin!)
    wc.chamfer_box((-0.75, COL_Y, 1.40), (3.10, 0.14, 2.52), "col")         # Back glass windscreen
    wc.chamfer_box(( 1.52, 0.56,  1.30), (1.38, 0.28, 2.28), "col")         # Advert lightbox
    wc.chamfer_box((-2.62, 0.44,  1.26), (0.60, 0.20, 2.20), "col")         # Route totem
    wc.chamfer_box((-3.12, -0.40, 1.72), (0.14, 0.14, 3.16), "col")         # Red BEST pole
    wc.chamfer_box((-0.75, 0.26,  0.37), (2.68, 0.44, 0.46), "col")         # Bench seat
    wc.chamfer_box((-0.75, 0.49,  0.80), (2.68, 0.08, 0.46), "col")         # Bench backrest
    wc.chamfer_box(( 2.62, 0.34,  0.62), (0.44, 0.44, 0.98), "col")         # Litter bin
    col_obj, col_report = wc.build_object(f"V1_BestBusStop_{slug}_col", collection=collection, remove_buried=False)

    return vis_obj, col_obj, {"visual": vis_report, "collision": col_report}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vis_obj, col_obj, report = build_best_bus_stop_v2_meshes()
    col_obj.hide_render = True
    col_obj.hide_viewport = True

    render_4view_studio_sheet([vis_obj], OUT_DIR / "preview_4view.png",
                              title="BEST Bus Shelter v002 (Piece-by-Piece 3D)", res=(720, 540), samples=32)

    bpy.ops.object.select_all(action="DESELECT")
    vis_obj.select_set(True)
    bpy.context.view_layer.objects.active = vis_obj
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "BestBusStop_StPeters.glb"), export_format="GLB",
                              use_selection=True, export_yup=True)
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("[BuildBestBusStopV2] Exported BestBusStop_StPeters.glb + preview_4view.png OK!", flush=True)


if __name__ == "__main__":
    main()
