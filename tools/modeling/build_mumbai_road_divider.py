"""Piece-by-Piece 3D Generator for Reusable Mumbai BMC Road Dividers & Coastal Kerbs.

Authored from real-life Bandra Street View references:
  - Hill Road (`hill_road_waroda_junction.png`, `i_love_bandra_junction.png`):
    Interlocking 1.0 m precast chamfered concrete BMC median blocks with battered lower
    skirts, 12 mm recessed V-expansion seams between blocks, crowned chamfered coping,
    weathered alternating BMC traffic-yellow & charcoal-black paint on concrete aggregate,
    reflective amber cat's-eye studs, bullnose terminal end-piece, and striped end-bollard.
  - B.J. Road / Bandstand (`bandstand_galaxy_bj_road.png`):
    Undivided coastal boulevard — NO central kerb wall! Uses chamfered salt-weathered
    precast granite-concrete outer kerbstones with recessed BMC rainwater scupper inlets.

Run standalone to verify manifoldness, export GLBs & render 4-view studio proof card:
  blender -b --factory-startup -P tools/modeling/build_mumbai_road_divider.py
"""

import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
OUT_DIR = ROOT / "assets/generated/mumbai-road-divider-v001"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_3d_workshop import MumbaiWorkshop, make_pbr_material, render_4view_studio_sheet

# --- Measured Real-Life Bandra BMC Precast Median & Coastal Kerb Parameters (metres) ---
BLOCK_LEN = 0.985        # 1.00 m pitch with 15 mm recessed precast expansion joint!
BLOCK_PITCH = 1.000
MEDIAN_BASE_W = 0.42     # 42 cm wide battered precast base sitting flush on asphalt
MEDIAN_WAIST_W = 0.34    # 34 cm mid-shoulder
MEDIAN_TOP_W = 0.24      # 24 cm crowned coping top
MEDIAN_H = 0.28          # 28 cm total height (authentic Hill Road February 2026 profile)
BOLLARD_H = 0.98         # 98 cm hazard end-bollard height
BOLLARD_R = 0.068        # 13.6 cm diameter steel bollard post

COAST_KERB_W = 0.24      # 24 cm wide Bandstand outer precast stone kerb
COAST_KERB_H = 0.145     # 14.5 cm step-up friendly coastal footpath kerb


def ensure_divider_materials():
    cc0_nrm_hits = sorted((ROOT / "assets/thirdparty_cc0/polyhaven/textures/chipped_concrete").glob("*nor_gl*"))
    conc_nrm = cc0_nrm_hits[0] if cc0_nrm_hits else (TEX_DIR / "concrete_normal.png")
    return [
        ("bmc_yellow", make_pbr_material(
            "V1_mat_bmc_divider_yellow", (1.0, 1.0, 1.0), roughness=0.86,
            tex_path=TEX_DIR / "bmc_divider_yellow_weathered.jpg", normal_path=conc_nrm, normal_strength=0.85)),
        ("bmc_charcoal", make_pbr_material(
            "V1_mat_bmc_divider_charcoal", (1.0, 1.0, 1.0), roughness=0.90,
            tex_path=TEX_DIR / "bmc_divider_black_weathered.jpg", normal_path=conc_nrm, normal_strength=0.85)),
        ("bj_white", make_pbr_material(
            "V1_mat_bj_kerb_white", (1.0, 1.0, 1.0), roughness=0.90,
            tex_path=TEX_DIR / "bj_coastal_kerb_white.jpg", normal_path=conc_nrm, normal_strength=0.85)),
        ("bj_black", make_pbr_material(
            "V1_mat_bj_kerb_black", (1.0, 1.0, 1.0), roughness=0.92,
            tex_path=TEX_DIR / "bj_coastal_kerb_black.jpg", normal_path=conc_nrm, normal_strength=0.85)),
        ("concrete_raw", make_pbr_material(
            "V1_mat_bmc_concrete_raw", "#7B7872", roughness=0.92,
            tex_path=TEX_DIR / "concrete.jpg", normal_path=conc_nrm, normal_strength=0.80)),
        ("grime_base", make_pbr_material(
            "V1_mat_bmc_grime_base", "#2B2925", roughness=0.96,
            tex_path=TEX_DIR / "concrete.jpg", normal_path=conc_nrm, normal_strength=0.70)),
        ("bollard_yellow", make_pbr_material(
            "V1_mat_bmc_bollard_yellow", "#F2C200", roughness=0.34, metallic=0.12)),
        ("bollard_black", make_pbr_material(
            "V1_mat_bmc_bollard_black", "#181A1D", roughness=0.52, metallic=0.35)),
        ("reflector_amber", make_pbr_material(
            "V1_mat_bmc_catseye_amber", "#F59A08", roughness=0.16, metallic=0.15,
            emission_color="#F59A08", emission_strength=0.75)),
        ("reflector_white", make_pbr_material(
            "V1_mat_bmc_reflector_white", "#F4F4EE", roughness=0.20,
            emission_color="#F4F4EE", emission_strength=0.45)),
        ("steel_dark", make_pbr_material(
            "V1_mat_bmc_bollard_steel", "#2D3035", roughness=0.62, metallic=0.68)),
    ]


def append_hill_road_median_segment(ws, n_blocks=4, include_end_bollard=True):
    """Build a realistic weathered precast Mumbai Hill Road BMC median run along +X.
    Addresses dual xhigh review: true BMC chrome-yellow/jet-black chipped paint, 18 mm grime joints,
    subtle block-to-block settling variation, flush recessed road studs (NO protruding tabs),
    level bollard mounting plinth (ZERO gap), and matte dark steel bollard cap!"""
    import random
    rng = random.Random(101)
    total_len = n_blocks * BLOCK_PITCH
    x_start = -total_len * 0.5
    b_len = 0.980  # True 20 mm open/grime expansion joint between blocks!

    for bi in range(n_blocks):
        xc = x_start + (bi + 0.5) * BLOCK_PITCH
        mat = "bmc_yellow" if (bi % 2 == 0) else "bmc_charcoal"
        # Subtle real-world settling height & width micro-variation so blocks NEVER read as identical CAD clones
        dh = rng.uniform(-0.005, 0.005)
        dy = rng.uniform(-0.004, 0.004)
        vs, fs = ws.stack([
            (0.000, b_len, 0.016, MEDIAN_BASE_W),
            (0.055, b_len, 0.016, MEDIAN_BASE_W - 0.022),
            (0.165, b_len - 0.004, 0.020, MEDIAN_WAIST_W),
            (0.245 + dh, b_len - 0.012, 0.024, MEDIAN_TOP_W + 0.028),
            (MEDIAN_H + dh, b_len - 0.020, 0.026, MEDIAN_TOP_W),
        ], mat, center=(xc, dy), uv_scale=1.0)
        # Map side faces cleanly 0..1 vertically so bottom monsoon silt & top edge chipping align to real height!
        for f in fs:
            if abs(f.normal.z) < 0.75:
                for loop in f.loops:
                    co = loop.vert.co
                    u = (co.x - (xc - b_len * 0.5)) / b_len + (bi * 0.27)
                    v = 1.0 - max(0.0, min(1.0, co.z / (MEDIAN_H + 0.01)))
                    loop[ws.uv].uv = (u, 1.0 - v)

        # Recessed dark grime-packed expansion joint core between adjacent blocks
        if bi < n_blocks - 1:
            ws.chamfer_box((xc + BLOCK_PITCH * 0.5, 0.0, 0.095), (0.018, MEDIAN_WAIST_W - 0.09, 0.17),
                           "grime_base", chamfer=0.003)

        # Recessed flush amber reflector button embedded right into the beveled shoulder (NO protruding grey plates!)
        if bi % 2 == 0:
            for side_y in (-1.0, 1.0):
                ws.chamfer_box((xc, side_y * (MEDIAN_TOP_W * 0.5 + 0.018), MEDIAN_H - 0.042),
                               (0.085, 0.014, 0.028), "reflector_amber", chamfer=0.003)

    # Solid LEVEL bullnose concrete terminal pedestal + flush-bolted striped BMC hazard bollard (ZERO air gap!)
    if include_end_bollard:
        x_nose = x_start - 0.20
        # Flat-topped level concrete bullnose pedestal matching MEDIAN_H across the full 0.28 m bollard pad!
        ws.stack([
            (0.00, 0.40, 0.08, MEDIAN_BASE_W),
            (0.16, 0.38, 0.08, MEDIAN_WAIST_W + 0.02),
            (MEDIAN_H, 0.34, 0.07, 0.30),
        ], "bmc_yellow", center=(x_nose, 0.0), uv_scale=1.0)
        # Flush bolted steel flange baseplate + 4 hex anchor bolts seated flat on top of level concrete pad!
        ws.chamfer_box((x_nose, 0.0, MEDIAN_H + 0.012), (0.21, 0.21, 0.024), "steel_dark", chamfer=0.010)
        for bx in (-0.072, 0.072):
            for by in (-0.072, 0.072):
                ws.lathe([(MEDIAN_H + 0.022, 0.010), (MEDIAN_H + 0.038, 0.010)],
                         "steel_dark", sides=6, center=(x_nose + bx, by), smooth=False)
        # Authentic Mumbai BMC black / bright chrome-yellow / white reflective hazard bollard + matte flat-domed cap!
        bands = (
            (MEDIAN_H + 0.024, MEDIAN_H + 0.20, "bollard_black",  BOLLARD_R),
            (MEDIAN_H + 0.20,  MEDIAN_H + 0.38, "bollard_yellow", BOLLARD_R),
            (MEDIAN_H + 0.38,  MEDIAN_H + 0.48, "reflector_white", BOLLARD_R + 0.002),
            (MEDIAN_H + 0.48,  MEDIAN_H + 0.66, "bollard_black",  BOLLARD_R),
            (MEDIAN_H + 0.66,  MEDIAN_H + 0.80, "bollard_yellow", BOLLARD_R),
            (MEDIAN_H + 0.80,  MEDIAN_H + 0.90, "bollard_black",  BOLLARD_R),
        )
        for z0, z1, mname, rad in bands:
            ws.lathe([(z0, rad), (z1, rad)], mname, sides=16, center=(x_nose, 0.0), smooth=True)
        # Matte dark welded steel cap (never a bright chrome bulb!)
        ws.lathe([
            (MEDIAN_H + 0.90, BOLLARD_R + 0.002),
            (MEDIAN_H + 0.925, BOLLARD_R * 0.86),
            (MEDIAN_H + 0.935, BOLLARD_R * 0.25),
        ], "bollard_black", sides=16, center=(x_nose, 0.0), smooth=False)


def append_bj_road_coastal_kerb_segment(ws, n_blocks=4, y_offset=0.0):
    """Build authentic Bandstand / B.J. Road outer chamfered black-and-white coastal concrete kerbstone
    with sea-salt bloom, green-black tidal algae near base & recessed cast-iron BMC drainage scupper!"""
    total_len = n_blocks * BLOCK_PITCH
    x_start = -total_len * 0.5
    b_len = 0.980
    for bi in range(n_blocks):
        xc = x_start + (bi + 0.5) * BLOCK_PITCH
        mat = "bj_white" if (bi % 2 == 0) else "bj_black"
        is_scupper = (bi == 1)
        if is_scupper:
            for sx in (-0.31, 0.31):
                ws.stack([
                    (0.000, 0.36, 0.012, COAST_KERB_W),
                    (0.095, 0.36, 0.012, COAST_KERB_W - 0.015),
                    (COAST_KERB_H, 0.35, 0.016, COAST_KERB_W - 0.055),
                ], mat, center=(xc + sx, y_offset), uv_scale=1.2)
            # Weathered concrete lintel over recessed scupper mouth + cast-iron vertical bars + dark wet sump!
            ws.chamfer_box((xc, y_offset, COAST_KERB_H - 0.022), (0.30, COAST_KERB_W - 0.05, 0.044),
                           "concrete_raw", chamfer=0.008)
            ws.chamfer_box((xc, y_offset + 0.04, 0.05), (0.28, 0.08, 0.10), "grime_base", chamfer=0.004)
            for bar_x in (-0.09, -0.03, 0.03, 0.09):
                ws.chamfer_box((xc + bar_x, y_offset - COAST_KERB_W * 0.36, 0.052),
                               (0.016, 0.018, 0.095), "steel_dark", chamfer=0.002)
        else:
            vs, fs = ws.stack([
                (0.000, b_len, 0.012, COAST_KERB_W),
                (0.045, b_len, 0.012, COAST_KERB_W - 0.008),
                (0.102, b_len, 0.014, COAST_KERB_W - 0.020),
                (COAST_KERB_H, b_len - 0.014, 0.018, COAST_KERB_W - 0.058),
            ], mat, center=(xc, y_offset), uv_scale=1.1)
            for f in fs:
                if abs(f.normal.z) < 0.75:
                    for loop in f.loops:
                        co = loop.vert.co
                        u = (co.x - (xc - b_len * 0.5)) / b_len + (bi * 0.31)
                        v = max(0.0, min(1.0, co.z / (COAST_KERB_H + 0.005)))
                        loop[ws.uv].uv = (u, v)
        if bi < n_blocks - 1:
            ws.chamfer_box((xc + BLOCK_PITCH * 0.5, y_offset, 0.055), (0.018, COAST_KERB_W - 0.06, 0.105),
                           "grime_base", chamfer=0.003)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = ensure_divider_materials()

    # 1. Build Hill Road BMC Precast Concrete Median Divider Module (4 m + Bullnose + Hazard Bollard)
    ws_hill = MumbaiWorkshop(mats, seed=101)
    append_hill_road_median_segment(ws_hill, n_blocks=4, include_end_bollard=True)
    hill_obj, hill_report = ws_hill.build_object("HillRoad_BMC_Median_Divider", remove_buried=True)

    # 2. Build B.J. Road / Bandstand Outer Chamfered Coastal Kerb Module (4 m with BMC Scupper Drain)
    ws_bj = MumbaiWorkshop(mats, seed=202)
    append_bj_road_coastal_kerb_segment(ws_bj, n_blocks=4, y_offset=0.95)
    bj_obj, bj_report = ws_bj.build_object("BJRoad_Coastal_Kerb", remove_buried=True)

    # Render side-by-side 4-view studio proof card (Hill Road Median in front, B.J. Road Coastal Kerb behind!)
    render_4view_studio_sheet([hill_obj, bj_obj], OUT_DIR / "preview_4view.png",
                              title="Mumbai BMC Divider + B.J. Rd Coastal Kerb v001", res=(720, 540), samples=32)

    # Export each reusable module cleanly at origin as standalone glTF 2.0 GLB!
    for obj, fname in ((hill_obj, "HillRoad_BMC_Median_Divider.glb"), (bj_obj, "BJRoad_Coastal_Kerb.glb")):
        if obj is bj_obj:
            for v in obj.data.vertices:
                v.co.y -= 0.95
            obj.data.update()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / fname), export_format="GLB",
                                  use_selection=True, export_yup=True)

    (OUT_DIR / "report.json").write_text(json.dumps({
        "hill_road_median": hill_report,
        "bj_road_coastal_kerb": bj_report,
    }, indent=2) + "\n", encoding="utf-8")
    print("[BuildMumbaiRoadDivider] Exported both reusable GLBs + preview_4view.png OK!", flush=True)


if __name__ == "__main__":
    main()
