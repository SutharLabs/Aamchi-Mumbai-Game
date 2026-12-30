"""Piece-by-Piece True-3D Generator for 3 Additional Authentic Mumbai BEST Bus Stop Variants.

Together with our dual-approved Variant 1 (`build_best_bus_stop_v2.py` — Modern Stainless-Steel
Curved Polycarbonate Shelter), this completes a full 4-variant configurable Mumbai BEST fleet
grounded in multi-angle real Mumbai photographs (`sheet_best_bus_stops.jpg`):

  - Variant 2 (`BestBusStop_HeritageRed`): Classic Mumbai Red Pitched-Roof & Tubular Steel Shelter
    with deep pitched corrugated crimson canopy, galvanized side queue guardrails (`best_bus_stops_02`),
    hanging brushed-steel Marathi Devanagari route plate (`best_bus_stops_01`/`06`!), timber-slatted
    cast-iron bench, BMC interlocking pavers & solid walkable 14 cm plinth collision!
  - Variant 3 (`BestBusStop_CompactPole`): Narrow-Footpath Classic BEST Pole & Mini-Visor Stop
    (`best_bus_stops_03`/`05`!) — tapered pentagon-bottomed red-trimmed enameled Marathi+English
    3x4 route grid plate on a slender red tubular post + compact rain visor & leaning bar for tight lanes!
  - Variant 4 (`BestBusStop_SmartDigital`): 2025/2026 Mumbai Smart Digital BEST Shelter
    (Marine Drive / BKC / Bandra Reclamation style) — sleek anthracite-and-red flat architectural
    box canopy, glowing amber LED live arrival matrix (`पुढील बस / NEXT BUS: 211 - 3 MIN`), CCTV dome,
    SOS panic button totem, full-height backlit glass MUPI advert totem, ergonomic tilted stainless
    seating + leaning bar, dual green/blue BMC bins, and solid walkable plinth collision!

Run standalone to validate manifoldness (`open=0, non_manifold=0, extra=0`), export GLBs, and
render 4-view Cycles PBR studio proof cards for EVERY variant:
  blender -b --factory-startup -P tools/modeling/build_best_bus_stop_variants.py
"""

import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
OUT_ROOT = ROOT / "assets/generated/best-bus-stop-variants-v001"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_3d_workshop import MumbaiWorkshop, make_pbr_material, render_4view_studio_sheet


def _common_mats(prefix, header_tex="best_stop_header_hill_road.png", advert_tex="best_stop_advert_bandstand.png"):
    cc0_nrm_hits = sorted((ROOT / "assets/thirdparty_cc0/polyhaven/textures/chipped_concrete").glob("*nor_gl*"))
    conc_nrm = cc0_nrm_hits[0] if cc0_nrm_hits else (TEX_DIR / "concrete_normal.png")
    return [
        ("steel_dark",  make_pbr_material(f"{prefix}_steel_dark", "#2A2E34", roughness=0.50, metallic=0.76)),
        ("steel_galv",  make_pbr_material(f"{prefix}_steel_galv", "#9CA2A8", roughness=0.40, metallic=0.82)),
        # Deeper authentic Mumbai BEST Signal Crimson (never salmon-pink under AgX!)
        ("best_red",    make_pbr_material(f"{prefix}_best_red",   "#7D1114", roughness=0.50, metallic=0.12)),
        ("roof_sheet",  make_pbr_material(f"{prefix}_roof_sheet", "#641416", roughness=0.58, metallic=0.34,
                                          tex_path=TEX_DIR / "concrete.jpg", normal_path=conc_nrm, normal_strength=0.25)),
        ("cream_trim",  make_pbr_material(f"{prefix}_cream_trim", "#DDD5C4", roughness=0.68, metallic=0.06)),
        ("safety_white",make_pbr_material(f"{prefix}_safety_wht", "#FFFFFF", roughness=0.28, metallic=0.02)),
        ("anthracite",  make_pbr_material(f"{prefix}_anthracite", "#202328", roughness=0.44, metallic=0.58)),
        # Genuinely transparent tempered glass (alpha=0.20, BLENDED in Cycles -> clearly see-through!)
        ("glass_tint",  make_pbr_material(f"{prefix}_glass_tint", "#CFE4F0", roughness=0.08, metallic=0.04, alpha=0.20)),
        ("rust_grime",  make_pbr_material(f"{prefix}_rust_grime", "#4A2C1D", roughness=0.90, metallic=0.25)),
        ("wood_teak",   make_pbr_material(f"{prefix}_wood_teak",  "#5D3A22", roughness=0.74, tex_path=TEX_DIR / "timber.jpg")),
        ("plinth_conc", make_pbr_material(f"{prefix}_plinth", (1.0, 0.80, 0.65), roughness=0.86,
                                          tex_path=TEX_DIR / "hill_road_pavers.jpg", normal_path=TEX_DIR / "hill_road_pavers_normal.png", normal_strength=0.52, uv_scale=(1.2, 1.2))),
        ("kerb_stone",  make_pbr_material(f"{prefix}_kerb_stone", (0.72, 0.69, 0.64), roughness=0.88,
                                          tex_path=TEX_DIR / "concrete.jpg", normal_path=conc_nrm, normal_strength=0.65)),
        ("bmc_yellow",  make_pbr_material(f"{prefix}_yellow", (1.0, 1.0, 1.0), roughness=0.88,
                                          tex_path=TEX_DIR / "bmc_divider_yellow_weathered.jpg", normal_path=conc_nrm, normal_strength=0.75)),
        ("bmc_black",   make_pbr_material(f"{prefix}_black",  (1.0, 1.0, 1.0), roughness=0.92,
                                          tex_path=TEX_DIR / "bmc_divider_black_weathered.jpg", normal_path=conc_nrm, normal_strength=0.75)),
        ("bin_green",   make_pbr_material(f"{prefix}_bin_green", "#1A6D30", roughness=0.52, metallic=0.06)),
        ("bin_blue",    make_pbr_material(f"{prefix}_bin_blue",  "#164F92", roughness=0.52, metallic=0.06)),
        ("led_white",   make_pbr_material(f"{prefix}_led_white", "#FFF4DA", roughness=0.18,
                                          emission_color="#FFF0CC", emission_strength=2.8)),
        ("header_sign", make_pbr_material(f"{prefix}_header", (1.0, 1.0, 1.0), roughness=0.44,
                                          tex_path=TEX_DIR / header_tex, emission_color="FROM_TEX", emission_strength=0.20)),
        ("hanging_rt",  make_pbr_material(f"{prefix}_hanging_rt", (1.0, 1.0, 1.0), roughness=0.40,
                                          tex_path=TEX_DIR / "best_hanging_routes_marathi.png")),
        ("pole_grid",   make_pbr_material(f"{prefix}_pole_grid", (1.0, 1.0, 1.0), roughness=0.44,
                                          tex_path=TEX_DIR / "best_pole_grid_sign.png")),
        ("led_matrix",  make_pbr_material(f"{prefix}_led_matrix", (1.0, 1.0, 1.0), roughness=0.22,
                                          tex_path=TEX_DIR / "best_smart_led_display.png", emission_color="FROM_TEX", emission_strength=1.40)),
        ("advert_sign", make_pbr_material(f"{prefix}_advert", (1.0, 1.0, 1.0), roughness=0.36,
                                          tex_path=TEX_DIR / advert_tex, emission_color="FROM_TEX", emission_strength=0.32)),
    ]


def _append_walkable_plinth(ws, wc, w=6.0, d=2.05, h=0.14):
    """Add seamless Bandra interlocking-paver shelter floor + wide feathered end & rear transition
    aprons blending smoothly into the surrounding sidewalk + flush integrated kerbstone headers
    + exact walkable solid collision mesh."""
    ws.stack([(-0.02, w + 0.16, 0.02, d + 0.16), (h + 0.002, w - 0.02, 0.018, d - 0.02)], "plinth_conc", uv_scale=0.55)
    for x_hi, x_lo in ((-w * 0.5, -w * 0.5 - 1.10), (w * 0.5, w * 0.5 + 1.10)):
        pts = ((x_lo, -0.02), (x_hi, -0.02), (x_hi, h + 0.002), (x_lo, 0.102))
        for target, mname in ((ws, "plinth_conc"), (wc, "col")):
            m = target.mark()
            y0, y1 = -d * 0.5 - 0.04, d * 0.5 + 0.04
            vf = [target.bm.verts.new((px, y0, pz)) for px, pz in pts]
            vb = [target.bm.verts.new((px, y1, pz)) for px, pz in pts]
            if x_lo > x_hi:
                vf, vb = list(reversed(vf)), list(reversed(vb))
            for k in range(4):
                target.bm.faces.new((vf[k], vf[(k + 1) % 4], vb[(k + 1) % 4], vb[k]))
            target.bm.faces.new(list(reversed(vf)))
            target.bm.faces.new(vb)
            _, fs_r = target.since(m)
            target._paint(fs_r, mname, uv_scale=0.55)
    # Gentle rear transition skirt blending seamlessly into rear Bandra footpath!
    m_rear = ws.mark()
    pts_rear = ((d * 0.5, -0.02), (d * 0.5 + 0.52, -0.02), (d * 0.5 + 0.52, 0.105), (d * 0.5, h + 0.002))
    vl = [ws.bm.verts.new((-w * 0.52, py, pz)) for py, pz in pts_rear]
    vr = [ws.bm.verts.new(( w * 0.52, py, pz)) for py, pz in pts_rear]
    for k in range(4):
        ws.bm.faces.new((vl[k], vr[k], vr[(k + 1) % 4], vl[(k + 1) % 4]))
    ws.bm.faces.new(list(reversed(vl)))
    ws.bm.faces.new(vr)
    _, fs_rear = ws.since(m_rear)
    ws._paint(fs_rear, "plinth_conc", uv_scale=0.55)
    # Flush tactile blister strip + integrated kerbstone headers along front edge
    ws.chamfer_box((0.0, -d * 0.5 + 0.24, h + 0.003), (w - 0.8, 0.26, 0.006), "bmc_yellow", chamfer=0.002)
    n_kerb = int((w + 1.44) / 0.72)
    x_k0 = -(n_kerb * 0.72) * 0.5 + 0.36
    for ki in range(n_kerb):
        kx = x_k0 + ki * 0.72
        kmat = "kerb_stone" if ki in (0, n_kerb - 1) else ("bmc_yellow" if (ki % 2 == 0) else "bmc_black")
        kh = 0.125 if ki in (0, n_kerb - 1) else (h + 0.003)
        ws.stack([(-0.02, 0.71, 0.010, 0.14), (kh, 0.70, 0.014, 0.115)], kmat, center=(kx, -d * 0.5 - 0.07))
    # Walkable solid plinth collision
    wc.chamfer_box((0.0, 0.0, h * 0.5), (w - 0.02, d - 0.02, h), "col")


HERITAGE_PLINTH_HEIGHT_M = 0.14


def build_variant_heritage_red(collection=None, header_tex="best_stop_header_mehboob.png",
                               advert_tex="best_stop_advert_mehboob.png", *,
                               material_prefix="V_Heritage", include_plinth=True):
    """Variant 2 (Round 2): Classic Mumbai Heritage Red Barrel-Arch Corrugated BEST Bus Shelter.
    Addresses every Round-1 finding: deep BEST signal crimson + cream trim, thick 55mm barrel-arched
    corrugated roof with folded fascia & full gutter + spouted downspout, bolted 220mm anchor plates
    with hex bolts & base rust collar, angled stainless truss brackets for hanging Marathi route board,
    and authentic stainless BEST commuter bench."""
    mats = _common_mats(material_prefix, header_tex=header_tex, advert_tex=advert_tex)
    ws = MumbaiWorkshop(mats, seed=511)
    wc = MumbaiWorkshop([("col", make_pbr_material("V_Her_col", "#808080"))], seed=512)
    H_P = HERITAGE_PLINTH_HEIGHT_M
    if include_plinth:
        _append_walkable_plinth(ws, wc, w=5.80, d=2.05, h=H_P)

    # 4 heavy signal-crimson tubular columns + 220mm bolted anchor plates + 4 hex bolts + weathered base rust ring!
    for cx in (-2.25, -0.75, 0.75, 2.25):
        ws.chamfer_box((cx, 0.62, H_P + 0.018), (0.28, 0.28, 0.036), "steel_dark", chamfer=0.012)
        for bx in (-0.095, 0.095):
            for by in (-0.095, 0.095):
                ws.lathe([(H_P + 0.035, 0.012), (H_P + 0.056, 0.012)], "steel_galv", sides=6, center=(cx + bx, 0.62 + by), smooth=False)
        ws.lathe([(H_P + 0.036, 0.074), (H_P + 0.18, 0.072)], "rust_grime", sides=12, center=(cx, 0.62), smooth=True)
        ws.lathe([(H_P + 0.18, 0.068), (2.64, 0.064)], "best_red", sides=12, center=(cx, 0.62), smooth=True)
        # Curved tubular barrel-arch steel roof rib sweeping from rear gutter (+0.96) into front header (-0.94)!
        rib_pts = [(cx, 0.96 - 1.90 * (s / 8.0), 2.58 + 0.30 * math.sin(math.pi * (s / 8.0)) + 0.22 * (s / 8.0)) for s in range(9)]
        ws.tube(rib_pts, 0.038, "best_red", sides=10, smooth=True)
        ws.bar((cx, 0.58, 2.15), (cx, -0.35, 2.86), 0.048, 0.048, "best_red", chamfer=0.006)
        ws.bar((cx, 0.64, 2.28), (cx, 0.92, 2.58), 0.042, 0.042, "best_red", chamfer=0.006)

    # Thick 55mm barrel-arched corrugated crimson roof deck + folded cream edge fascia + full rear gutter & spouted downspout!
    n_arc = 8
    arc_yz = [(0.96 - 1.92 * (s / n_arc), 2.62 + 0.30 * math.sin(math.pi * (s / n_arc)) + 0.22 * (s / n_arc)) for s in range(n_arc + 1)]
    m_rf = ws.mark()
    rx0, rx1, th = -2.62, 2.62, 0.055
    tl = [ws.bm.verts.new((rx0, y, z + th * 0.5)) for y, z in arc_yz]
    tr = [ws.bm.verts.new((rx1, y, z + th * 0.5)) for y, z in arc_yz]
    bl = [ws.bm.verts.new((rx0, y, z - th * 0.5)) for y, z in arc_yz]
    br = [ws.bm.verts.new((rx1, y, z - th * 0.5)) for y, z in arc_yz]
    for s in range(n_arc):
        ws.bm.faces.new((tl[s], tr[s], tr[s + 1], tl[s + 1]))
        ws.bm.faces.new((bl[s + 1], br[s + 1], br[s], bl[s]))
        ws.bm.faces.new((tl[s], tl[s + 1], bl[s + 1], bl[s]))
        ws.bm.faces.new((tr[s + 1], tr[s], br[s], br[s + 1]))
    ws.bm.faces.new((tl[0], bl[0], br[0], tr[0]))
    ws.bm.faces.new((tr[-1], br[-1], bl[-1], tl[-1]))
    _, fs_rf = ws.since(m_rf)
    ws._paint(fs_rf, "roof_sheet", smooth=False, uv_scale=0.8)
    for ri in range(15):
        rx = -2.50 + ri * (5.00 / 14.0)
        ws.tube([(rx, y, z + 0.032) for y, z in arc_yz], 0.015, "best_red", sides=6, smooth=False)
    # Rear galvanized gutter + vertical clamped downspout with bottom elbow spout!
    ws.chamfer_box((0.0, 0.99, 2.56), (5.28, 0.14, 0.11), "steel_galv", chamfer=0.012)
    ws.tube([(2.46, 0.98, 2.54), (2.46, 0.90, 2.25), (2.44, 0.72, H_P + 0.14), (2.44, 0.94, H_P + 0.06)],
            0.034, "steel_galv", sides=10, smooth=True)
    # Front classic BEST signal-crimson & cream fascia header box bolted directly to roof ribs
    ws.carved_panel_box((0.0, -0.98, 2.88), (5.24, 0.18, 0.48), "best_red", "header_sign",
                        frame_side=0.048, frame_tb=0.038, recess_depth=0.028, chamfer=0.010, both_sides=True)
    ws.chamfer_box((0.0, -0.98, 3.14), (5.28, 0.21, 0.045), "cream_trim", chamfer=0.008)

    # Authentic hanging brushed-steel Marathi route plate mounted on angled stainless V-truss brackets (`best_bus_stops_01.jpg`!)
    for hx in (-1.35, 1.35):
        ws.bar((hx, 0.56, 2.66), (hx, -0.45, 2.34), 0.028, 0.028, "steel_galv", chamfer=0.004)
        ws.bar((hx, -0.82, 2.74), (hx, -0.45, 2.34), 0.028, 0.028, "steel_galv", chamfer=0.004)
    ws.carved_panel_box((0.0, -0.45, 2.16), (3.16, 0.060, 0.40), "steel_galv", "hanging_rt",
                        frame_side=0.026, frame_tb=0.022, recess_depth=0.016, chamfer=0.005, both_sides=True)

    # Galvanized tubular side queue guardrails with bolted foot plates
    for side_x in (-2.38, 2.38):
        for gy in (0.56, -0.68):
            ws.chamfer_box((side_x, gy, H_P + 0.012), (0.14, 0.14, 0.024), "steel_dark", chamfer=0.006)
        ws.tube([(side_x, 0.56, H_P + 0.02), (side_x, 0.56, 1.12), (side_x, -0.68, 1.12), (side_x, -0.68, H_P + 0.02)],
                0.028, "steel_galv", sides=10, smooth=True)
        ws.bar((side_x, 0.56, 0.66), (side_x, -0.68, 0.66), 0.036, 0.036, "steel_galv", chamfer=0.005)
    # Rear grille + authentic Mumbai BEST contoured stainless steel 4-seat bench (NOT black park slats!)
    ws.chamfer_box((0.0, 0.62, 1.32), (4.50, 0.05, 0.07), "best_red", chamfer=0.006)
    ws.chamfer_box((0.0, 0.62, 1.98), (4.50, 0.05, 0.07), "best_red", chamfer=0.006)
    for bx_p in range(-10, 11):
        ws.lathe([(H_P + 0.04, 0.012), (2.02, 0.012)], "steel_galv", sides=8, center=(bx_p * 0.21, 0.62), smooth=True)
    for sy, sz in ((0.10, 0.55), (0.21, 0.57), (0.32, 0.57), (0.43, 0.55)):
        ws.chamfer_box((0.0, sy, sz), (3.55, 0.085, 0.028), "steel_galv", chamfer=0.007)
    for bz in (0.72, 0.84, 0.96):
        ws.chamfer_box((0.0, 0.48, bz), (3.55, 0.026, 0.088), "steel_galv", chamfer=0.007)
    for ax in (-1.75, -0.88, 0.0, 0.88, 1.75):
        ws.tube([(ax, 0.08, 0.56), (ax, 0.08, 0.72), (ax, 0.48, 0.72)], 0.018, "steel_galv", sides=8, smooth=True)
    for lx in (-1.52, 0.0, 1.52):
        ws.chamfer_box((lx, 0.28, H_P + 0.014), (0.14, 0.44, 0.028), "steel_dark", chamfer=0.006)
        ws.bar((lx, 0.14, H_P + 0.028), (lx, 0.16, 0.56), 0.058, 0.058, "steel_dark", chamfer=0.008)
        ws.bar((lx, 0.44, H_P + 0.028), (lx, 0.48, 1.00), 0.058, 0.058, "steel_dark", chamfer=0.008)

    wc.chamfer_box((0.0, 0.62, 1.38), (4.70, 0.16, 2.48), "col")
    wc.chamfer_box((0.0, 0.26, 0.36), (3.65, 0.48, 0.46), "col")
    for side_x in (-2.38, 2.38):
        wc.chamfer_box((side_x, -0.06, 0.62), (0.12, 1.32, 1.02), "col")

    vis, vrep = ws.build_object("BestBusStop_HeritageRed", collection=collection, remove_buried=False)
    col, crep = wc.build_object("BestBusStop_HeritageRed_col", collection=collection, remove_buried=False)
    return vis, col, {"visual": vrep, "collision": crep}


def build_variant_compact_pole(collection=None):
    """Variant 3 (Round 2): Authentic Narrow-Footpath Mumbai BEST Pole-Only Stop (`best_bus_stops_03`/`05`!).
    Removed unauthenticated table roof; faithfully replicates real Mumbai BEST extended crimson pole
    with tiered ornamental finial cap, side-mounted 42mm framed tapered pentagon-bottomed enameled
    Marathi+English route grid sign on bolted steel brackets, stainless commuter leaning rail & grounded
    open-chute BMC dual green/blue bin stand!"""
    mats = _common_mats("V_Compact")
    ws = MumbaiWorkshop(mats, seed=521)
    wc = MumbaiWorkshop([("col", make_pbr_material("V_Cmp_col", "#808080"))], seed=522)
    H_P = 0.14
    ws.stack([(-0.02, 2.60, 0.02, 1.32), (H_P, 2.56, 0.02, 1.28)], "plinth_conc", uv_scale=0.65)
    for ki in range(4):
        kx = -1.08 + ki * 0.72
        ws.stack([(-0.02, 0.70, 0.012, 0.18), (0.145, 0.69, 0.016, 0.14)],
                 "bmc_yellow" if ki % 2 == 0 else "bmc_black", center=(kx, -0.74))
    wc.chamfer_box((0.0, 0.0, H_P * 0.5), (2.56, 1.28, H_P), "col")

    # Authentic extended crimson tubular BEST pole (`best_bus_stops_03.jpg`!) with concrete collar, rust base & ornamental cap!
    ws.lathe([(H_P, 0.115), (H_P + 0.07, 0.100)], "steel_dark", sides=14, center=(-0.82, -0.14), smooth=False)
    ws.lathe([(H_P + 0.07, 0.056), (H_P + 0.26, 0.052)], "rust_grime", sides=14, center=(-0.82, -0.14), smooth=True)
    ws.lathe([(H_P + 0.26, 0.050), (3.54, 0.044)], "best_red", sides=14, center=(-0.82, -0.14), smooth=True)
    # Side-mounted bolted steel brackets BEHIND the rear face (y = -0.10, NEVER crossing front text!)
    # + true 5-sided pointed pentagon-bottomed BEST route grid sign + TRUE SPHERICAL ball finial on stepped collar!
    ws.lathe([(3.54, 0.072), (3.57, 0.068), (3.595, 0.038)], "best_red", sides=18, center=(-0.82, -0.14), smooth=True)
    # True spherical Mumbai BEST ball finial (radius 0.062 m centered at z = 3.655 m!)
    sphere_prof = []
    for si in range(13):
        ang = -math.pi * 0.44 + (math.pi * 0.92) * (si / 12.0)
        sphere_prof.append((3.655 + 0.062 * math.sin(ang), max(0.008, 0.062 * math.cos(ang))))
    ws.lathe(sphere_prof, "best_red", sides=20, center=(-0.82, -0.14), smooth=True)
    for bz in (2.60, 3.22):
        ws.bar((-0.82, -0.10, bz), (-0.40, -0.10, bz), 0.036, 0.038, "steel_dark", chamfer=0.005)
    # True pointed 5-sided pentagon bottom tapering to a crisp 0.06 m tip matching best_bus_stops_03/05!
    ws.stack([(2.22, 0.06, 0.008, 0.062), (2.44, 0.68, 0.016, 0.062)], "best_red", center=(-0.40, -0.14))
    ws.carved_panel_box((-0.40, -0.14, 2.92), (0.68, 0.065, 0.96), "best_red", "pole_grid",
                        frame_side=0.032, frame_tb=0.032, recess_depth=0.018, chamfer=0.008, both_sides=True)

    # Compact stainless commuter leaning rail (grounded on bolted plates) + grounded BMC green/blue dual bin stand!
    for lx in (0.18, 1.04):
        ws.chamfer_box((lx, 0.32, H_P + 0.014), (0.16, 0.16, 0.028), "steel_dark", chamfer=0.006)
        ws.lathe([(H_P + 0.028, 0.030), (0.94, 0.028)], "steel_dark", sides=10, center=(lx, 0.32), smooth=True)
    ws.tube([(0.16, 0.24, 0.92), (1.06, 0.24, 0.92)], 0.036, "steel_galv", sides=12, smooth=True)
    ws.bar((0.18, 0.32, 0.92), (0.18, 0.24, 0.92), 0.036, 0.036, "steel_dark")
    ws.bar((1.04, 0.32, 0.92), (1.04, 0.24, 0.92), 0.036, 0.036, "steel_dark")
    # Grounded BMC Dual Green (Wet) + Blue (Dry) Hooded Waste Bins seated solidly ON the paver plinth!
    ws.chamfer_box((0.61, 0.04, H_P + 0.016), (0.76, 0.34, 0.032), "steel_dark", chamfer=0.008)
    for bx, bmat in ((0.42, "bin_green"), (0.80, "bin_blue")):
        ws.stack([(H_P + 0.032, 0.28, 0.025, 0.28), (H_P + 0.66, 0.32, 0.025, 0.32)], bmat, center=(bx, 0.04))
        # Open hooded waste chute cap (recessed dark mouth!)
        ws.chamfer_box((bx, 0.04, H_P + 0.78), (0.31, 0.31, 0.08), bmat, chamfer=0.020)
        ws.chamfer_box((bx, -0.09, H_P + 0.70), (0.20, 0.06, 0.12), "steel_dark", chamfer=0.006)

    wc.chamfer_box((-0.82, -0.14, 1.86), (0.20, 0.20, 3.60), "col")
    wc.chamfer_box((0.61, 0.20, 0.56), (0.98, 0.44, 0.88), "col")

    vis, vrep = ws.build_object("BestBusStop_CompactPole", collection=collection, remove_buried=False)
    col, crep = wc.build_object("BestBusStop_CompactPole_col", collection=collection, remove_buried=False)
    return vis, col, {"visual": vrep, "collision": crep}


def build_variant_smart_digital(collection=None, header_tex="best_stop_header_bandstand.png", advert_tex="best_stop_advert_bandstand.png"):
    """Variant 4 (Round 2): 2026 Mumbai Smart Digital BEST Shelter.
    Fixes clipped advert text, adds BEST crimson-and-white branded roof fascia + 2-deg drainage slope
    + rear gutter, genuine semi-transparent milky tinted rear glass with frosted safety band, bolted
    column anchor baseplates, and open-chute hooded green/blue BMC bins!"""
    mats = _common_mats("V_Smart", header_tex=header_tex, advert_tex=advert_tex)
    ws = MumbaiWorkshop(mats, seed=531)
    wc = MumbaiWorkshop([("col", make_pbr_material("V_Smt_col", "#808080"))], seed=532)
    H_P = 0.14
    _append_walkable_plinth(ws, wc, w=6.80, d=2.20, h=H_P)

    for cx in (-2.45, -0.45, 1.55):
        ws.chamfer_box((cx, 0.68, H_P + 0.02), (0.36, 0.36, 0.04), "steel_dark", chamfer=0.012)
        for bx in (-0.12, 0.12):
            for by in (-0.12, 0.12):
                ws.lathe([(H_P + 0.038, 0.012), (H_P + 0.056, 0.012)], "steel_galv", sides=6, center=(cx + bx, 0.68 + by), smooth=False)
        ws.chamfer_box((cx, 0.68, 1.46), (0.16, 0.22, 2.60), "anthracite", chamfer=0.014)
        ws.chamfer_box((cx, -0.14, 2.74), (0.14, 1.72, 0.16), "anthracite", chamfer=0.010)
    # 2-degree sloped architectural anthracite composite roof + rear rain gutter + BEST branded front fascia!
    ws.chamfer_box((-0.25, -0.10, 2.86), (5.84, 2.00, 0.18), "anthracite", chamfer=0.016, rot_deg=(-2.2, 0.0, 0.0))
    ws.chamfer_box((-0.25, 0.94, 2.78), (5.88, 0.13, 0.10), "steel_dark", chamfer=0.010)
    ws.carved_panel_box((-0.45, -1.10, 2.94), (4.60, 0.10, 0.32), "best_red", "header_sign",
                        frame_side=0.032, frame_tb=0.025, recess_depth=0.018, chamfer=0.008, both_sides=False)
    for ly in (-0.52, 0.18):
        ws.chamfer_box((-0.45, ly, 2.74), (4.60, 0.10, 0.022), "led_white", chamfer=0.004)
    ws.carved_panel_box((-0.65, -0.90, 2.46), (3.40, 0.14, 0.42), "anthracite", "led_matrix",
                        frame_side=0.035, frame_tb=0.030, recess_depth=0.024, chamfer=0.010, both_sides=False)
    ws.lathe([(2.76, 0.075), (2.68, 0.068), (2.63, 0.042)], "steel_dark", sides=14, center=(-2.75, -0.78), smooth=True)

    # Genuine see-through tempered glass rear windscreen panes (OPEN frame — NOT solid opaque backing!)
    # + clearly visible horizontal white dotted safety-decal band & stainless spider glass clamps!
    for gx in (-1.45, 0.55):
        # Perimeter frame rails only (left, right, top, bottom -> open clear see-through window!)
        ws.chamfer_box((gx, 0.68, 2.55), (1.84, 0.070, 0.075), "anthracite", chamfer=0.008)
        ws.chamfer_box((gx, 0.68, 0.33), (1.84, 0.070, 0.075), "anthracite", chamfer=0.008)
        ws.chamfer_box((gx - 0.89, 0.68, 1.44), (0.065, 0.070, 2.22), "anthracite", chamfer=0.008)
        ws.chamfer_box((gx + 0.89, 0.68, 1.44), (0.065, 0.070, 2.22), "anthracite", chamfer=0.008)
        # Single thin transparent tempered-glass pane (alpha=0.20 -> studio floor & shadow visible right through!)
        ws.chamfer_box((gx, 0.68, 1.44), (1.72, 0.012, 2.15), "glass_tint", chamfer=0.002)
        # Clearly readable horizontal row of 14 circular pure-white + BEST-red safety dots across eye-level (z = 1.38 m)
        for dk in range(14):
            dx_dot = gx - 0.78 + dk * (1.56 / 13.0)
            ws.chamfer_box((dx_dot, 0.668, 1.38), (0.055, 0.006, 0.055), "safety_white", chamfer=0.018)
            ws.chamfer_box((dx_dot, 0.668, 1.28), (0.042, 0.006, 0.042), "best_red", chamfer=0.014)
    for sy, sz in ((0.14, 0.54), (0.28, 0.56), (0.42, 0.55)):
        ws.chamfer_box((-0.45, sy, sz), (3.20, 0.11, 0.030), "steel_galv", chamfer=0.008)
    for lx in (-1.75, -0.45, 0.85):
        ws.chamfer_box((lx, 0.34, H_P + 0.014), (0.14, 0.48, 0.028), "steel_dark", chamfer=0.006)
        ws.chamfer_box((lx, 0.34, 0.34), (0.09, 0.44, 0.40), "anthracite", chamfer=0.010)
    # SOS Women's Safety Emergency Panic Button & Braille Info Totem
    ws.chamfer_box((-2.85, 0.36, 1.08), (0.36, 0.24, 1.88), "anthracite", chamfer=0.018)
    ws.chamfer_box((-2.85, 0.22, 1.38), (0.22, 0.04, 0.26), "best_red", chamfer=0.008)
    ws.lathe([(1.32, 0.042), (1.36, 0.038)], "led_white", sides=12, center=(-2.85, 0.19), smooth=True)
    # Full-height backlit MUPI Digital Advert Totem (with fixed un-clipped "KEEP BANDRA CLEAN"!)
    ws.carved_panel_box((2.32, 0.12, 1.48), (1.42, 0.28, 2.52), "anthracite", "advert_sign",
                        frame_side=0.075, frame_tb=0.080, recess_depth=0.042, chamfer=0.018, both_sides=True)
    ws.chamfer_box((2.32, 0.12, 2.76), (1.46, 0.30, 0.06), "best_red", chamfer=0.010)
    # Grounded Open-Chute Hooded BMC Dual Green & Blue Waste Bins
    ws.chamfer_box((3.09, 0.56, H_P + 0.016), (0.68, 0.36, 0.032), "steel_dark", chamfer=0.008)
    for bx, bmat in ((2.93, "bin_green"), (3.25, "bin_blue")):
        ws.stack([(H_P + 0.032, 0.26, 0.025, 0.30), (H_P + 0.72, 0.28, 0.025, 0.32)], bmat, center=(bx, 0.56))
        ws.chamfer_box((bx, 0.56, H_P + 0.84), (0.28, 0.31, 0.08), bmat, chamfer=0.020)
        ws.chamfer_box((bx, 0.42, H_P + 0.76), (0.18, 0.05, 0.12), "steel_dark", chamfer=0.005)

    wc.chamfer_box((-0.45, 0.68, 1.44), (4.20, 0.18, 2.54), "col")
    wc.chamfer_box((-0.45, 0.28, 0.36), (3.25, 0.44, 0.44), "col")
    wc.chamfer_box((-2.85, 0.36, 1.08), (0.40, 0.28, 1.90), "col")
    wc.chamfer_box(( 2.32, 0.12, 1.48), (1.46, 0.32, 2.58), "col")

    vis, vrep = ws.build_object("BestBusStop_SmartDigital", collection=collection, remove_buried=False)
    col, crep = wc.build_object("BestBusStop_SmartDigital_col", collection=collection, remove_buried=False)
    return vis, col, {"visual": vrep, "collision": crep}


def main():
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    all_reports = {}
    for slug, builder, label in (
        ("heritage_red",  build_variant_heritage_red,  "BEST Variant 2: Heritage Red Pitched-Roof"),
        ("compact_pole",  build_variant_compact_pole,  "BEST Variant 3: Compact Narrow-Lane Pole"),
        ("smart_digital", build_variant_smart_digital, "BEST Variant 4: 2026 Smart LED Digital"),
    ):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        vis, col, rep = builder()
        col.hide_render = True
        col.hide_viewport = True
        # For SmartDigital preview ONLY, place a temporary studio-only BMC yellow/black striped
        # reference post 1.15 m BEHIND the rear glass so see-through glass transparency is visually
        # unmistakable in the proof card, then delete it before glTF export so the GLB stays 100% pure!
        studio_props = []
        if slug == "smart_digital":
            prop_ws = MumbaiWorkshop([
                ("bmc_y", make_pbr_material("_PropY", "#F5B800", roughness=0.55)),
                ("bmc_k", make_pbr_material("_PropK", "#161618", roughness=0.65)),
                ("bmc_r", make_pbr_material("_PropR", "#C21F2A", roughness=0.45)),
            ], seed=991)
            for px in (-1.45, 0.55):
                for seg in range(7):
                    z0 = 0.0 + seg * 0.36
                    prop_ws.chamfer_box((px, 1.85, z0 + 0.18), (0.16, 0.16, 0.36),
                                        "bmc_y" if seg % 2 == 0 else "bmc_k", chamfer=0.01)
                prop_ws.chamfer_box((px, 1.85, 2.58), (0.20, 0.20, 0.16), "bmc_r", chamfer=0.02)
            prop_obj, _ = prop_ws.build_object("_StudioGlassProofPosts", remove_buried=False)
            studio_props.append(prop_obj)
        out_png = OUT_ROOT / f"preview_4view_{slug}.png"
        render_4view_studio_sheet([vis], out_png, title=label, res=(720, 540), samples=28)
        for sp in studio_props:
            bpy.data.objects.remove(sp, do_unlink=True)
        bpy.ops.object.select_all(action="DESELECT")
        vis.select_set(True)
        bpy.context.view_layer.objects.active = vis
        bpy.ops.export_scene.gltf(filepath=str(OUT_ROOT / f"{vis.name}.glb"), export_format="GLB",
                                  use_selection=True, export_yup=True)
        all_reports[slug] = rep
        print(f"[BusStopVariants] Exported {vis.name}.glb + {out_png.name} OK!", flush=True)
    (OUT_ROOT / "report.json").write_text(json.dumps(all_reports, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
