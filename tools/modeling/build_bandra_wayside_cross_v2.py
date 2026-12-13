"""Piece-by-Piece True-3D Generator for Authentic Bandra Heritage Wayside Cross (v002).

Modeled directly from our real-life Bandra West Street View reference (`hill_road_waroda_junction.png`):
  - Low painted red-and-white scalloped stone flower-bed surround wall with terracotta medallions
  - Stepped chamfered masonry altar pedestal (terracotta lower plinth, whitewashed mid altar,
    molded cornice ledge, carved recessed marble dedication plaque)
  - Carved beveled white stone Latin Cross with flared chamfered trefoil arm terminals & INRI scroll
  - Graceful wrought-iron curved tubular floral arch canopy framing the cross with decorative rings
  - Realistic multi-petal ruffled saffron-orange & golden marigold (`genda phool`) floral garland
    (layered faceted flower rosettes with green mango leaves — NEVER bare round beads or stair blocks!)
  - Flanking lathed terracotta flowerpots with leafy tropical stems & blossoms

Run standalone to verify manifoldness, export GLB & render 4-view studio proof card:
  blender -b --factory-startup -P tools/modeling/build_bandra_wayside_cross_v2.py
"""

import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers/tex"
OUT_DIR = ROOT / "assets/generated/bandra-wayside-cross-v002"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_3d_workshop import MumbaiWorkshop, make_pbr_material, render_4view_studio_sheet


def ensure_cross_materials():
    plaster_tex = TEX_DIR / "plaster.jpg"
    plaster_nrm = TEX_DIR / "plaster_normal.png"
    conc_tex = TEX_DIR / "concrete.jpg"
    conc_nrm = TEX_DIR / "concrete_normal.png"
    return [
        ("stone_white", make_pbr_material("V2_cross_white", "#DED8CC", roughness=0.86,
                                          tex_path=plaster_tex, normal_path=plaster_nrm, normal_strength=0.45)),
        ("stone_red",   make_pbr_material("V2_cross_red",   "#8E2A23", roughness=0.88,
                                          tex_path=plaster_tex, normal_path=plaster_nrm, normal_strength=0.45)),
        ("marble_plaque", make_pbr_material("V2_cross_marble", "#C8C4BC", roughness=0.38,
                                            tex_path=conc_tex, normal_path=conc_nrm, normal_strength=0.25)),
        ("iron_arch",   make_pbr_material("V2_cross_iron",  "#343A3E", roughness=0.46, metallic=0.76)),
        ("marigold_orange", make_pbr_material("V2_cross_marigold_org", "#E85A0C", roughness=0.74)),
        ("marigold_gold",   make_pbr_material("V2_cross_marigold_gld", "#F5A80F", roughness=0.72)),
        ("leaf_green",  make_pbr_material("V2_cross_leaf",  "#2A5E1E", roughness=0.72)),
        ("terracotta",  make_pbr_material("V2_cross_pot",   "#9E482A", roughness=0.86,
                                          tex_path=plaster_tex, normal_path=plaster_nrm, normal_strength=0.35)),
        ("soil_dark",   make_pbr_material("V2_cross_soil",  "#2C231D", roughness=0.96)),
        ("brass_diya",  make_pbr_material("V2_cross_brass", "#C99636", roughness=0.32, metallic=0.86)),
    ]


def _append_marigold_rosette(ws, center, radius, mat_name, rng):
    """Build a ruffled multi-petal marigold (genda phool) rosette cluster (never a plain sphere!)."""
    cx, cy, cz = center
    # 5 overlapping ruffled petal discs tilted randomly around center -> unmistakable fluffy marigold silhouette!
    for k in range(5):
        ang = math.tau * k / 5.0 + rng.uniform(-0.25, 0.25)
        ox = math.cos(ang) * radius * 0.42
        oy = math.sin(ang) * radius * 0.30
        oz = math.sin(ang * 1.7) * radius * 0.36
        ws.chamfer_box(
            (cx + ox, cy + oy, cz + oz),
            (radius * 0.95, radius * 0.75, radius * 0.95),
            mat_name,
            chamfer=radius * 0.22,
            rot_deg=(rng.uniform(-35, 35), rng.uniform(-35, 35), rng.uniform(0, 180)),
        )


def build_bandra_wayside_cross_v2(collection=None, name="V1_BandraWaysideCross_Hero"):
    """Build the full piece-by-piece Bandra Heritage Wayside Cross + solid collision pedestal."""
    mats = ensure_cross_materials()
    ws = MumbaiWorkshop(mats, seed=404)
    rng = random.Random(404)

    # 1. Chamfered octagonal-cornered stepped Bandra masonry shrine plinth & low red-and-white flower surround!
    ws.stack([
        (0.00, 2.36, 0.22, 2.36),
        (0.14, 2.30, 0.20, 2.30),
    ], "stone_white", uv_scale=0.8)
    # Low red-and-white raised perimeter flowerbed border with 4 corner stone piers (from hill_road_waroda_junction.png!)
    for sx in (-1.02, 1.02):
        for sy in (-1.02, 1.02):
            ws.stack([
                (0.14, 0.26, 0.03, 0.26),
                (0.68, 0.24, 0.03, 0.24),
                (0.76, 0.29, 0.04, 0.29),
            ], "stone_white", center=(sx, sy), uv_scale=1.2)
    for side_y in (-1.02, 1.02):
        ws.chamfer_box((0.0, side_y, 0.38), (1.84, 0.16, 0.48), "stone_red", chamfer=0.02)
        ws.chamfer_box((0.0, side_y, 0.64), (1.88, 0.20, 0.06), "stone_white", chamfer=0.015)
    for side_x in (-1.02, 1.02):
        ws.chamfer_box((side_x, 0.0, 0.38), (0.16, 1.84, 0.48), "stone_red", chamfer=0.02)
        ws.chamfer_box((side_x, 0.0, 0.64), (0.20, 1.88, 0.06), "stone_white", chamfer=0.015)
    # Dark garden soil bed inside surround
    ws.chamfer_box((0.0, 0.0, 0.30), (1.86, 1.86, 0.32), "soil_dark", chamfer=0.02)

    # 2. Central Stepped Shrine Pedestal + Carved Recessed Dedication Plaque on Front (-Y)!
    ws.stack([
        (0.42, 1.48, 0.14, 1.48),
        (0.68, 1.42, 0.14, 1.42),
        (0.74, 1.32, 0.12, 1.32),
    ], "stone_red", uv_scale=0.9)
    # Main whitewashed altar body with carved recessed marble dedication plaque on -Y!
    ws.carved_panel_box((0.0, 0.0, 1.08), (1.22, 1.22, 0.68),
                        outer_mat="stone_white", back_mat="marble_plaque",
                        frame_side=0.14, frame_tb=0.11, recess_depth=0.045,
                        chamfer=0.08, both_sides=False)
    # Molded overhanging cornice cap & stepped cross base (z=1.42..1.72)
    ws.stack([
        (1.42, 1.34, 0.12, 1.34),
        (1.50, 1.38, 0.12, 1.38),
        (1.54, 1.08, 0.10, 1.08),
        (1.72, 0.88, 0.09, 0.88),
        (1.76, 0.66, 0.08, 0.66),
    ], "stone_red", uv_scale=1.1)

    # 3. Carved Beveled White Stone Latin Cross with Flared Chamfered Trefoil Ends & INRI Scroll!
    # Vertical cross shaft (chamfered octagonal-edge stone column tapering subtly upward)
    ws.stack([
        (1.76, 0.34, 0.045, 0.30),
        (2.00, 0.28, 0.040, 0.26),
        (3.86, 0.25, 0.038, 0.23),
        (3.96, 0.32, 0.045, 0.26),   # Flared trefoil top finial
        (4.06, 0.20, 0.030, 0.20),
    ], "stone_white", uv_scale=1.2)
    # Horizontal crossbar (aligned along X so front faces -Y!) with flared chamfered trefoil arm tips!
    ws.chamfer_box((0.0, 0.0, 3.22), (1.58, 0.24, 0.28), "stone_white", chamfer=0.035)
    for sx in (-0.82, 0.82):
        ws.chamfer_box((sx, 0.0, 3.22), (0.14, 0.27, 0.35), "stone_white", chamfer=0.035)
    # Raised stone INRI scroll tablet above intersection
    ws.chamfer_box((0.0, -0.14, 3.56), (0.34, 0.05, 0.14), "marble_plaque", chamfer=0.012)

    # 4. Graceful Wrought-Iron Curved Tubular Arch Canopy framing the cross (directly from real Bandra reference!)
    arch_pts = []
    for k in range(19):
        t = k / 18.0
        if t < 0.22:
            ax, az = -1.02, 0.76 + (t / 0.22) * 2.55
        elif t <= 0.78:
            ang = math.pi * (1.0 - (t - 0.22) / 0.56)
            ax = 1.02 * math.cos(ang)
            az = 3.31 + 1.06 * math.sin(ang)
        else:
            ax, az = 1.02, 3.31 - ((t - 0.78) / 0.22) * 2.55
        arch_pts.append((ax, 0.0, az))
    ws.tube(arch_pts, 0.022, "iron_arch", sides=8, smooth=True)
    # Secondary inner parallel wrought-iron arch rib + radial ornamental iron cross-ties!
    inner_pts = []
    for k in range(15):
        ang = math.pi * (1.0 - k / 14.0)
        inner_pts.append((0.88 * math.cos(ang), 0.0, 3.31 + 0.92 * math.sin(ang)))
    ws.tube(inner_pts, 0.014, "iron_arch", sides=6, smooth=True)
    for k in range(0, 15, 2):
        ang = math.pi * (1.0 - k / 14.0)
        ws.bar((0.88 * math.cos(ang), 0.0, 3.31 + 0.92 * math.sin(ang)),
               (1.02 * math.cos(ang), 0.0, 3.31 + 1.06 * math.sin(ang)),
               0.016, 0.016, "iron_arch")

    # 5. Authentic Multi-Petal Ruffled Marigold (`genda phool`) Garland draped across the cross arms!
    #    Continuous organic green thread + 23 lush overlapping ruffled marigold rosettes + central pendant tassel!
    n_fl = 23
    garland_pts = []
    for k in range(n_fl):
        t = k / float(n_fl - 1)
        gx = -0.62 + 1.24 * t
        gz = 3.28 - 0.48 * math.sin(math.pi * t)
        gy = -0.152 - 0.025 * math.sin(math.pi * t)
        garland_pts.append((gx, gy, gz))
        m_col = "marigold_orange" if (k % 3 != 1) else "marigold_gold"
        _append_marigold_rosette(ws, (gx, gy, gz), 0.054, m_col, rng)
        if k % 3 == 1:
            ws.chamfer_box((gx, gy - 0.015, gz - 0.050), (0.036, 0.010, 0.072), "leaf_green",
                           chamfer=0.004, rot_deg=(18, 0, rng.uniform(-30, 30)))
    ws.tube(garland_pts, 0.012, "leaf_green", sides=6, smooth=True)
    # Central hanging marigold tassel drop
    for tk in range(4):
        _append_marigold_rosette(ws, (0.0, -0.185, 2.74 - tk * 0.068), 0.044,
                                 "marigold_gold" if tk % 2 == 1 else "marigold_orange", rng)

    # 6. Lathed Brass Diya & Candle Offerings on Front Altar Ledge + Four Terracotta Planters with Layered Tropical Leaf Rosettes!
    ws.lathe([(1.50, 0.055), (1.53, 0.024), (1.58, 0.022), (1.62, 0.072), (1.64, 0.066)],
             "brass_diya", sides=14, center=(0.0, -0.56), smooth=True)
    for cx_c in (-0.30, 0.30):
        ws.lathe([(1.50, 0.022), (1.64, 0.021)], "stone_white", sides=10, center=(cx_c, -0.56), smooth=True)
    for px, py in ((-0.74, -0.74), (0.74, -0.74), (-0.74, 0.74), (0.74, 0.74)):
        ws.lathe([(0.44, 0.11), (0.64, 0.17), (0.68, 0.19), (0.72, 0.18)],
                 "terracotta", sides=14, center=(px, py), smooth=True)
        ws.lathe([(0.66, 0.16), (0.69, 0.15)], "soil_dark", sides=12, center=(px, py), smooth=True)
        # Layered organic tropical foliage mound (2 tiers of arched broad leaves + marigold buds — never flat vertical sticks!)
        for tier, (n_l, r_out, z_hi, tilt) in enumerate(((8, 0.24, 0.84, 52), (6, 0.15, 0.96, 30))):
            for lk in range(n_l):
                la = math.tau * lk / n_l + tier * 0.4 + rng.uniform(-0.18, 0.18)
                lx = px + math.cos(la) * r_out * 0.65
                ly = py + math.sin(la) * r_out * 0.65
                ws.chamfer_box((lx, ly, 0.72 + (z_hi - 0.72) * 0.55),
                               (0.095, 0.18, 0.016), "leaf_green", chamfer=0.005,
                               rot_deg=(tilt, rng.uniform(-12, 12), math.degrees(la) - 90.0))
        _append_marigold_rosette(ws, (px, py, 0.94), 0.045, "marigold_orange", rng)

    vis_obj, vis_report = ws.build_object(name, collection=collection, remove_buried=True)
    return vis_obj, vis_report


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vis_obj, report = build_bandra_wayside_cross_v2()

    render_4view_studio_sheet([vis_obj], OUT_DIR / "preview_4view.png",
                              title="Bandra Heritage Wayside Cross v002 (3D)", res=(720, 540), samples=32)

    bpy.ops.object.select_all(action="DESELECT")
    vis_obj.select_set(True)
    bpy.context.view_layer.objects.active = vis_obj
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "BandraWaysideCross.glb"), export_format="GLB",
                              use_selection=True, export_yup=True)
    (OUT_DIR / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("[BuildBandraWaysideCrossV2] Exported BandraWaysideCross.glb + preview_4view.png OK!", flush=True)


if __name__ == "__main__":
    main()
