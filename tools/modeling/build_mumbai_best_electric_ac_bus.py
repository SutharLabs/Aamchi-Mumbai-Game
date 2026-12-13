"""Standalone Automotive-Grade Generator for Mumbai BEST AC Electric Low-Floor Bus (`best-bus-electric-ac-v001`).

Built as a brand-new standalone BEST bus variant using `best-bus-classic-v001/BestBus-pivots.json`
as baseline dimensions (leaving `best-bus-classic-v001` and `best-double-decker-v001` 100% untouched!):
  - Length: 9.10 m (`-4.55 .. +4.55 m`) | Width: 2.52 m (`+/-1.26 m`) | Height: 3.18 m (incl. roof HVAC/battery pod)
  - Exact `BestBus-pivots.json` axle geometry: front `+2.25 m`, rear `-2.96 m`, wheel radius `0.47 m`, half-track `1.16 m`
  - Authentic 2025/2026 Mumbai BEST Olectra/Switch AC Electric Bus silhouette (`sheet_best_bus.jpg`!):
    - Curved aerodynamic fiberglass front mask with panoramic curved one-piece windshield & top wipers
    - Glowing amber LED front & curb-side route destination matrix (`A-211  BANDRA STN (W)`)
    - Iconic Mumbai BEST Signal Crimson livery + crisp brushed-silver lower ribbon & window-line sash
    - Flush bonded panoramic tinted AC passenger glazing (`z = 1.15..2.22 m`) with black mullions & visible interior seats + stanchions
    - Aerodynamic roof-mounted white-and-crimson HVAC + LiFePO4 battery fairing pod
    - Low-floor curb boarding doorway (`+2.92..+4.08 m`) with glazed twin folding doors & center exit door
    - Long-arm cantilevered bus wing mirrors, dual LED headlamp clusters, vertical rear LED tail lamps,
      64-segment deep-black treaded radial tyres, and `"MH 01 DR 4412"` yellow commercial plates!
"""

import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets/generated/best-bus-electric-ac-v001"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_street_vehicles import (
    Vehicle, body_sides, cap, front_skin, grid, material, windshield, wipers
)
from mumbai_3d_workshop import render_vehicle_4view_sheet


def _set_spec(mat, spec_ior_level=0.05, coat=0.0, emission_rgba=None, emission_strength=0.0, transmission=0.0):
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not bsdf:
        return mat
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec_ior_level
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if transmission > 0.0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if emission_rgba is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission_rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def build_best_electric_ac_bus():
    v = Vehicle((0.46, 0.014, 0.017))
    v.finish["paint"]       = _set_spec(material("BEST Electric Crimson",  (0.46, 0.014, 0.017, 1.0), 0.18, 0.14), 0.55, coat=0.70)
    v.finish["silver"]      = _set_spec(material("BEST Brushed Silver",    (0.68, 0.71, 0.74, 1.0), 0.24, 0.78), 0.60, coat=0.30)
    v.finish["pure_white"]  = _set_spec(material("BEST Crisp White Ink",   (0.92, 0.92, 0.90, 1.0), 0.30, 0.02), 0.25)
    v.finish["roof_white"]  = _set_spec(material("HVAC Fairing White",     (0.80, 0.80, 0.78, 1.0), 0.32, 0.06), 0.35, coat=0.35)
    v.finish["black_mask"]  = _set_spec(material("Gloss Black FRP Mask",   (0.006, 0.007, 0.009, 1.0), 0.10, 0.08), 0.65, coat=0.90)
    v.finish["ac_glass"]    = _set_spec(material("Flush Bonded AC Glass",  (0.06, 0.13, 0.18, 0.42), 0.04, 0.04), 0.78, coat=1.0, transmission=0.30)
    v.finish["tire"]        = _set_spec(material("Deep Black Bus Tyre",    (0.003, 0.003, 0.004, 1.0), 0.88, 0.00), 0.05)
    v.finish["tread"]       = _set_spec(material("Deep Black Bus Tread",   (0.005, 0.005, 0.006, 1.0), 0.90, 0.00), 0.05)
    v.finish["arch_rubber"] = _set_spec(material("Wheel Arch Flare Trim",  (0.012, 0.013, 0.015, 1.0), 0.68, 0.02), 0.10)
    v.finish["ev_green"]    = _set_spec(material("Indian EV Green Plate",  (0.008, 0.22, 0.045, 1.0), 0.30, 0.05), 0.25)
    v.finish["ev_yellow"]   = _set_spec(
        material("Indian EV Yellow Text",  (1.0, 0.86, 0.00, 1.0), 0.24, 0.02),
        0.25, emission_rgba=(1.0, 0.86, 0.00, 1.0), emission_strength=2.2,
    )
    v.finish["led_amber"]   = _set_spec(
        material("BEST Glowing Amber LED", (0.98, 0.44, 0.000, 1.0), 0.14, 0.0),
        0.20, emission_rgba=(0.98, 0.38, 0.000, 1.0), emission_strength=2.2,
    )
    v.finish["rear_amber"]  = _set_spec(
        material("Tall Vertical Amber LED", (0.72, 0.34, 0.000, 1.0), 0.08, 0.04),
        0.70, coat=1.0, emission_rgba=(0.86, 0.40, 0.000, 1.0), emission_strength=0.68,
    )
    v.finish["headlamp"]    = _set_spec(
        material("LED Projector Headlamp", (0.98, 0.99, 1.0, 1.0), 0.05, 0.15),
        0.80, coat=1.0, emission_rgba=(0.96, 0.98, 1.0, 1.0), emission_strength=4.5,
    )
    v.finish["red_led"]     = _set_spec(
        material("Tall Vertical Ruby LED", (0.36, 0.000, 0.022, 1.0), 0.06, 0.04),
        0.75, coat=1.0, emission_rgba=(0.62, 0.000, 0.036, 1.0), emission_strength=0.62,
    )
    v.finish["seat_blue"]   = _set_spec(material("AC Bus Seat Blue",       (0.05, 0.14, 0.34, 1.0), 0.76, 0.0), 0.08)

    v.radius = 0.47
    axles = (2.25, -2.96)
    arch_r = 0.55

    # 1. TRUE LOW-FLOOR Lower Side Skirt Body (`sill = 0.26 m`, sleek lower beltline `z = 1.04 m`)!
    stations = [
        (-4.52, 1.21, 0.32, 1.04),
        (-4.15, 1.26, 0.27, 1.04),
        (-2.96, 1.26, 0.26, 1.04),
        (-1.40, 1.26, 0.26, 1.04),
        ( 0.60, 1.26, 0.26, 1.04),
        ( 2.25, 1.26, 0.26, 1.04),
        ( 3.95, 1.26, 0.27, 1.04),
        ( 4.35, 1.21, 0.29, 1.04),
        ( 4.54, 1.11, 0.32, 1.02),
    ]
    body_sides(v, stations, axles, arch_r, sill=0.26, fascia_recess=0.05)
    v.box("Low-floor chassis deck", (0.0, 0.0, 0.29), (8.82, 2.38, 0.06), "floor", 0.012)

    # Raised dark molded rubber wheel-arch flare trim lips around all 4 wheel arches!
    for side in (-1, 1):
        for ax in axles:
            flare_pts = [
                (ax + (arch_r + 0.012) * math.cos(math.pi * k / 18.0),
                 side * 1.268,
                 0.26 + (arch_r + 0.012) * math.sin(math.pi * k / 18.0))
                for k in range(19)
            ]
            v.tube("Wheel arch flare", flare_pts, "arch_rubber", 0.022)

    # 2. ONE CONTINUOUS FLUSH BONDED BLACK PANORAMIC AC GLAZING BAND (`z = 1.04..2.30 m`)!
    #    Structural pillars sit RECESSED INSIDE behind the flush continuous exterior glass sheet!
    for side in (-1, 1):
        v.box("Silver belt stripe", (-0.10, side * 1.264, 0.96), (8.10, 0.014, 0.11), "silver", 0.004)
        # Split lower black rub-rail cleanly AROUND both wheel arches (NEVER crossing open wheel cutouts!)
        for rx0, rx1 in ((-4.42, -3.56), (-2.36, 1.65), (2.85, 4.28)):
            v.box("Lower black rub strip", (0.5 * (rx0 + rx1), side * 1.266, 0.34), (rx1 - rx0, 0.018, 0.05), "trim", 0.004)
        cant_rows = []
        for x, w, _, _ in stations:
            x_lo  = min(x, 4.18)
            x_mid = min(x, 4.02)
            x_hi  = min(x, 3.84)
            cant_rows.append([
                (x_lo,  side * w,          2.30),
                (x_mid, side * (w - 0.04), 2.58),
                (x_hi,  side * (w - 0.16), 2.80),
            ])
        grid(v, "Aerodynamic crimson cant rail", cant_rows, "paint", reverse=side > 0, smooth=True)
        v.box("Bonded glass top frit",    (-0.18, side * 1.260, 2.27), (8.52, 0.014, 0.075), "black_mask", 0.004)
        v.box("Bonded glass bottom frit", (-0.18, side * 1.260, 1.07), (8.52, 0.014, 0.065), "black_mask", 0.004)
        v.box("Continuous flush AC glazing", (-0.18, side * 1.258, 1.67), (8.46, 0.010, 1.15), "ac_glass", 0.003)
        for bx in (-4.42, -3.05, -1.68, -0.32, 1.05, 2.42, 3.82):
            v.box("Interior recessed pillar", (bx, side * 1.215, 1.67), (0.085, 0.065, 1.22), "black_mask", 0.006)
        for bx in (-3.05, -1.68, -0.32, 1.05, 2.42):
            v.box("Flush glass silicone seam", (bx, side * 1.263, 1.67), (0.014, 0.004, 1.18), "black_mask", 0.001)
        v.label("BEST  ELECTRIC  AC", (0.20, side * 1.252, 2.52), (0, side, 0), 0.175, "pure_white")
        v.ring("Side BEST roundel ring", (-3.55, side * 1.265, 0.68), [(-0.004, 0.145), (0.006, 0.140)], "ev_yellow", axis="side", segments=24)
        v.ring("Side BEST roundel core", (-3.55, side * 1.269, 0.68), [(-0.003, 0.112), (0.005, 0.108)], "paint", axis="side", segments=24)
        v.label("BEST", (-3.55, side * 1.276, 0.68), (0, side, 0), 0.072, "pure_white")

    # Curb-side (-Y) Articulated Low-Floor Glazed Pneumatic Folding Doors + Vertical Black Rubber Seals!
    for dx0, dx1, dname in ((2.94, 4.06, "Front boarding door"), (-0.18, 0.96, "Center exit door")):
        dm = 0.5 * (dx0 + dx1)
        dw = dx1 - dx0
        v.box(dname + " step well",     (dm, -1.235, 0.31), (dw, 0.12, 0.06), "trim", 0.006)
        v.box(dname + " yellow nosing", (dm, -1.270, 0.34), (dw - 0.04, 0.02, 0.025), "ev_yellow", 0.003)
        v.box(dname + " outer jamb",    (dm, -1.266, 1.32), (dw + 0.05, 0.020, 1.96), "black_mask", 0.005)
        # Clean vertical black rubber folding-door seals (outer edges + center twin-leaf rubber pinch seal!)
        for sx in (dx0 + 0.02, dm, dx1 - 0.02):
            v.box(dname + " vertical rubber seal", (sx, -1.279, 1.32), (0.038, 0.016, 1.92), "trim", 0.004)
        for lx in (dm - dw * 0.255, dm + dw * 0.255):
            v.box(dname + " full glass leaf", (lx, -1.274, 1.32), (dw * 0.43, 0.010, 1.84), "ac_glass", 0.003)
            v.box(dname + " mid belt frit",   (lx, -1.277, 1.06), (dw * 0.44, 0.008, 0.055), "black_mask", 0.002)
    v.box("Side LED inner mask", (1.85, -1.246, 2.08), (1.02, 0.020, 0.22), "black_mask", 0.005)
    v.label("A-211 BANDRA",      (1.85, -1.268, 2.08), (0, -1, 0), 0.095, "led_amber")

    # 3. AERODYNAMIC RAKED CURVED FIBERGLASS FRONT MASK + WRAPAROUND BLACK GLAZING WITH EMBEDDED LED MATRIX!
    front_skin(v, [
        (4.52, 1.09, 0.30, 0.19),
        (4.62, 1.18, 0.56, 0.24),
        (4.65, 1.22, 0.82, 0.24),
        (4.60, 1.21, 1.04, 0.22),
    ], "Curved fiberglass crimson nose", "paint")
    front_skin(v, [
        (4.645, 1.08, 0.62, 0.20),
        (4.668, 1.14, 0.78, 0.21),
        (4.645, 1.10, 0.92, 0.19),
    ], "Gloss black front headlamp mask", "black_mask")
    v.tube("Front silver V smile", [
        (4.52, -1.06, 0.90), (4.64, -0.58, 0.66), (4.67, 0.0, 0.62),
        (4.64,  0.58, 0.66), (4.52,  1.06, 0.90),
    ], "silver", 0.018)
    for side in (-1, 1):
        v.box("LED projector lamp", (4.62, side * 0.84, 0.76), (0.045, 0.34, 0.12), "headlamp", 0.018)
        v.box("LED DRL brow",       (4.63, side * 0.84, 0.85), (0.038, 0.36, 0.030), "led_amber", 0.008)
        v.box("Lower fog LED",      (4.59, side * 0.88, 0.44), (0.036, 0.15, 0.075), "headlamp", 0.012)
    v.ring("Front BEST roundel ring", (4.665, 0.0, 0.84), [(-0.005, 0.115), (0.010, 0.110)], "ev_yellow", axis="front", segments=24)
    v.ring("Front BEST roundel core", (4.672, 0.0, 0.84), [(-0.003, 0.088), (0.008, 0.084)], "paint", axis="front", segments=24)
    v.label("BEST", (4.682, 0.0, 0.84), (1, 0, 0), 0.056, "pure_white")

    # RAKED WRAPAROUND PANORAMIC FRONT GLAZING enclosing BOTH windshield AND top amber LED destination!
    front_skin(v, [
        (4.59, 1.19, 1.04, 0.21),
        (4.46, 1.18, 1.56, 0.21),
        (4.28, 1.16, 2.08, 0.20),
        (4.10, 1.13, 2.46, 0.18),
        (3.92, 1.07, 2.76, 0.15),
    ], "Raked wraparound panoramic glazing", "ac_glass")
    front_skin(v, [
        (4.14, 1.12, 2.34, 0.17),
        (4.02, 1.09, 2.58, 0.16),
        (3.89, 1.05, 2.78, 0.14),
    ], "Upper destination black glass frit", "black_mask")
    for side in (-1, 1):
        ap_rows = [
            [(4.38, side * 1.21, 1.04), (4.26, side * 1.20, 1.56), (4.09, side * 1.17, 2.08),
             (3.92, side * 1.14, 2.46), (3.78, side * 1.08, 2.76)],
            [(4.18, side * 1.26, 1.04), (4.18, side * 1.26, 1.56), (4.18, side * 1.26, 2.08),
             (4.06, side * 1.23, 2.46), (3.84, side * 1.10, 2.80)],
        ]
        grid(v, "Wraparound black A pillar", ap_rows, "black_mask", reverse=side > 0, smooth=True)
    # Solid curved gloss-black upper LED destination bezel cleanly framing the glowing amber route display!
    v.box("Front LED black housing", (4.09, 0.0, 2.52), (0.075, 1.96, 0.34), "black_mask", 0.018)
    v.label("A-211 BANDRA STN (W)",  (4.145, 0.0, 2.52), (1, 0, 0), 0.128, "led_amber")
    wipers(v, (4.57, 0.0, 1.12), 0.74, 1.14)

    # 4. CLEAN ZERO-EMISSION EV REAR (Flush bonded rear glass, TALL glowing vertical corner LED light towers!)
    #    Note: setback = -0.05 curves corners smoothly FORWARD into the flanks instead of backward over the lights!
    front_skin(v, [
        (-4.56, 1.21, 0.30, -0.05),
        (-4.58, 1.25, 1.04, -0.05),
        (-4.57, 1.24, 2.26, -0.05),
        (-4.50, 1.14, 2.74, -0.04),
        (-4.44, 1.08, 2.82, -0.03),
    ], "Clean curved EV rear crimson shell", "paint")
    cap(v, "Rear roof spoiler cap", [
        (-4.50, 1.14, 2.77, 0.06), (-4.40, 1.12, 2.81, 0.09), (-4.20, 1.13, 2.81, 0.10),
    ], "paint")
    v.box("Rear silver EV accent", (-4.585, 0.0, 0.96), (0.014, 1.88, 0.09), "silver", 0.004)
    # Flush frameless bonded rear glass + integrated upper rear glowing amber LED destination display (ZERO overhang!)
    v.box("Rear bonded glass frit",  (-4.582, 0.0, 1.98), (0.012, 1.84, 1.12), "black_mask", 0.012)
    v.box("Rear flush bonded glass", (-4.590, 0.0, 1.80), (0.008, 1.72, 0.72), "ac_glass", 0.008)
    v.label("A-211 AC",              (-4.596, 0.0, 2.38), (-1, 0, 0), 0.125, "led_amber")
    v.label("ZERO EMISSION ELECTRIC",(-4.592, 0.0, 1.16), (-1, 0, 0), 0.068, "pure_white")
    # TALL UNOBSTRUCTED GLOWING VERTICAL CORNER LED LIGHT TOWERS (`z = 0.62..2.22 m` — clearly visible from rear & rear-3/4!)
    for side in (-1, 1):
        v.box("Rear tall LED tower", (-4.572, side * 1.06, 1.42), (0.055, 0.155, 1.56), "black_mask", 0.016)
        v.box("Tall ruby LED bar",   (-4.602, side * 1.06, 1.58), (0.022, 0.092, 1.12), "red_led", 0.008)
        v.box("Tall amber LED turn", (-4.602, side * 1.06, 0.80), (0.022, 0.092, 0.28), "rear_amber", 0.008)
        v.box("Rear roof LED marker",(-4.515, side * 0.96, 2.74), (0.030, 0.12, 0.045), "red_led", 0.006)
    v.box("Rear sleek EV bumper", (-4.600, 0.0, 0.36), (0.075, 2.40, 0.14), "paint", 0.022)

    # 5. SMOOTH CROWNED ROOF + SCULPTED MULTI-CONTOUR AERODYNAMIC ROOF BATTERY & HVAC POD!
    cap(v, "Main coach roof", [
        (-4.42, 1.12, 2.81, 0.09), (-2.80, 1.14, 2.81, 0.10),
        ( 0.00, 1.14, 2.81, 0.10), ( 2.60, 1.13, 2.81, 0.10), ( 3.86, 1.07, 2.79, 0.08),
    ], "paint")
    cap(v, "Sculpted EV battery HVAC fairing", [
        (-3.65, 0.82, 2.86, 0.05), (-3.15, 0.98, 3.06, 0.09), (-2.40, 1.04, 3.14, 0.10),
        ( 0.00, 1.04, 3.15, 0.10), ( 1.90, 1.02, 3.12, 0.10),
        ( 2.65, 0.92, 3.02, 0.08), ( 3.20, 0.74, 2.85, 0.04),
    ], "roof_white")
    for side in (-1, 1):
        pod_s = [
            [(-3.65, side * 0.82, 2.86), (-3.65, side * 0.92, 2.81)],
            [(-3.15, side * 0.98, 3.06), (-3.15, side * 1.05, 2.81)],
            [(-2.40, side * 1.04, 3.14), (-2.40, side * 1.08, 2.81)],
            [( 1.90, side * 1.02, 3.12), ( 1.90, side * 1.08, 2.81)],
            [( 2.65, side * 0.92, 3.02), ( 2.65, side * 1.02, 2.81)],
            [( 3.20, side * 0.74, 2.85), ( 3.20, side * 0.88, 2.81)],
        ]
        grid(v, "Sculpted pod side fairing", pod_s, "roof_white", reverse=side < 0, smooth=True)
        v.box("HVAC pod crimson flash", (-0.25, side * 1.065, 2.95), (4.80, 0.022, 0.075), "paint", 0.008)
        for gx in (-1.65, 0.45):
            v.box("HVAC intake vent", (gx, side * 1.068, 3.03), (0.85, 0.016, 0.095), "trim", 0.006)
    for fx in (-1.10, 0.10, 1.30):
        v.box("Roof HVAC fan bay", (fx, 0.0, 3.258), (0.76, 1.16, 0.030), "trim", 0.010)

    # 6. ROOF-HUNG FORWARD-SWEEPING ELECTRIC COACH MIRRORS + INTERIOR CABIN + INDIAN EV GREEN PLATES!
    for side in (-1, 1):
        v.tube("Roof-hung coach mirror stalk", [
            (4.02, side * 1.12, 2.66), (4.42, side * 1.36, 2.58),
            (4.62, side * 1.44, 2.38), (4.64, side * 1.44, 2.02),
        ], "black_mask", 0.019)
        v.box("Aerodynamic mirror pod", (4.64, side * 1.45, 1.92), (0.10, 0.16, 0.38), "black_mask", 0.032)
    for sx in (-3.60, -2.75, -1.90, -1.05, 1.45, 2.30):
        for side in (-1, 1):
            v.box("AC passenger seat base", (sx, side * 0.82, 0.78), (0.46, 0.72, 0.12), "seat_blue", 0.02)
            v.box("AC passenger seat back", (sx - 0.18, side * 0.82, 1.14), (0.12, 0.72, 0.58), "seat_blue", 0.02)
    v.box("Driver console", (3.95, 0.58, 0.98), (0.58, 0.95, 0.62), "plastic", 0.03)
    v.ring("Bus steering wheel", (3.65, 0.66, 1.18), [(-0.02, 0.24), (0.02, 0.24)], "trim", axis="front", segments=24)

    # AUTHENTIC INDIAN MoRTH COMMERCIAL ELECTRIC VEHICLE NUMBER PLATES: LARGE GREEN PLATE + BRIGHT YELLOW TEXT!
    v.box("Front EV green plate",  (4.658, 0.0, 0.47), (0.018, 0.68, 0.165), "ev_green", 0.004)
    v.label("MH 01 DR 4412",       (4.674, 0.0, 0.47), (1, 0, 0), 0.078, "ev_yellow")
    v.box("Rear EV green plate",   (-4.598, 0.0, 0.64), (0.018, 0.68, 0.165), "ev_green", 0.004)
    v.label("MH 01 DR 4412",       (-4.616, 0.0, 0.64), (-1, 0, 0), 0.078, "ev_yellow")

    # 7. Exact `BestBus-pivots.json` Wheels — Flat Front Single Wheels + VISIBLE DEEP-DISHED TWIN DUAL REAR AXLE!
    v.wheel("WheelFrontLeft",  ( 2.25, -1.16, v.radius), v.radius, 0.26, "steel")
    v.wheel("WheelFrontRight", ( 2.25,  1.16, v.radius), v.radius, 0.26, "steel")
    # Build TRUE hollow open-center heavy commercial dual-rear tyres via `grid()` (NO solid black v.ring end-cap
    # blocking the concave dish!) so the brushed-steel dish, silver barrel, axle drum & 10 chrome lugs gleam cleanly!
    r = v.radius
    half_tw = 0.115
    tyre_prof = [
        (-half_tw, r * .58), (-half_tw, r * .74), (-half_tw * .90, r * .89),
        (-half_tw * .70, r * .975), (-half_tw * .50, r),
        ( half_tw * .50, r), ( half_tw * .70, r * .975),
        ( half_tw * .90, r * .89), ( half_tw, r * .74), ( half_tw, r * .58),
    ]
    def _open_tyre(name, cx, cy, cz):
        rows = []
        for k in range(65):
            ang = math.tau * k / 64.0
            ca, sa = math.cos(ang), math.sin(ang)
            rows.append([(cx + rad * ca, cy + off, cz + rad * sa) for off, rad in tyre_prof])
        grid(v, name, rows, "tire", reverse=False, smooth=True)

    for side in (-1, 1):
        # Twin Hollow Open-Center Outer (`+/-1.15`) & Inner (`+/-0.86`) heavy bus tyres!
        _open_tyre("DualRearOuterTyre", -2.96, side * 1.15, r)
        _open_tyre("DualRearInnerTyre", -2.96, side * 0.86, r)
        # 1) Recessed brushed metallic steel deep dish backing plate (`y = side * 1.195` -> 100% open to sunlight!)
        v.ring("DualRearDeepBackplate", (-2.96, side * 1.195, r),
               [(-0.012, r * 0.56), (0.012, r * 0.56)], "steel", axis="side", segments=36)
        # 2) Bright machined OPEN outer steel rim bead ring (`y = side * 1.258`) — 3D tubular steel rim lip!
        rim_pts = [
            (-2.96 + r * 0.57 * math.cos(math.tau * k / 32.0),
             side * 1.258,
             r + r * 0.57 * math.sin(math.tau * k / 32.0))
            for k in range(32)
        ]
        v.tube("DualRearOuterRimLip", rim_pts, "silver", 0.024, closed=True)
        # 3) Inner angled bright steel dish wall (open conical barrel from outer bead IN to lit steel plate!)
        barrel_rows = []
        for k in range(33):
            ang = math.tau * k / 32.0
            ca, sa = math.cos(ang), math.sin(ang)
            barrel_rows.append([
                (-2.96 + r * 0.55 * ca, side * 1.254, r + r * 0.55 * sa),
                (-2.96 + r * 0.49 * ca, side * 1.228, r + r * 0.49 * sa),
                (-2.96 + r * 0.43 * ca, side * 1.202, r + r * 0.43 * sa),
            ])
        grid(v, "DualRearConcaveSteelBarrel", barrel_rows, "silver", reverse=(side < 0), smooth=True)
        # 4) Bold protruding machined heavy bus axle differential hub drum rising OUT of the deep well!
        drum_prof = [(-0.045, r * 0.25), (0.045, r * 0.23), (0.058, r * 0.17), (0.064, r * 0.04)]
        if side < 0:
            drum_prof = [(-o, rad) for o, rad in reversed(drum_prof)]
        v.ring("DualRearAxleDrum", (-2.96, side * 1.230, r), drum_prof, "silver", axis="side", segments=28)
        # 5) 10 bold chrome heavy commercial lug bolts proud on the lit steel dish (`y = side * 1.225`)!
        for li in range(10):
            ang = math.tau * li / 10.0
            v.ring("DualRearLugNut",
                   (-2.96 + r * 0.36 * math.cos(ang), side * 1.225, r + r * 0.36 * math.sin(ang)),
                   [(-0.022, 0.022), (0.022, 0.022)], "chrome", axis="side", segments=10)
    return v


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v = build_best_electric_ac_bus()
    bpy.ops.object.select_all(action="DESELECT")
    for o in list(v.parts):
        if o.type in ("CURVE", "FONT"):
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.convert(target="MESH")
            o.select_set(False)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    render_vehicle_4view_sheet(meshes, OUT_DIR / "preview_4view.png",
                               title="Mumbai BEST AC Electric Bus (Round 4)", res=(720, 540), samples=48)
    # Render a sharp 3/4 close-up of the deep-dished dual rear wheel so all 10 chrome lugs & concavity verify clearly!
    from mathutils import Vector
    cam_d = bpy.data.cameras.new("_WheelCloseCam")
    cam_d.lens = 85.0
    cam_o = bpy.data.objects.new("_WheelCloseCam", cam_d)
    bpy.context.scene.collection.objects.link(cam_o)
    bpy.context.scene.camera = cam_o
    target = Vector((-2.96, -1.20, 0.47))
    eye = Vector((-2.25, -2.55, 0.68))
    cam_o.location = eye
    cam_o.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 640, 480
    bpy.context.scene.cycles.samples = 48
    bpy.context.scene.render.filepath = str(OUT_DIR / "preview_rear_wheel_closeup.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "BestElectricACBus.glb"), export_format="GLB",
                              use_selection=True, export_yup=True)
    tris = 0
    for o in meshes:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
    (OUT_DIR / "report.json").write_text(json.dumps({"triangles": tris, "parts": len(meshes)}, indent=2) + "\n", encoding="utf-8")
    print(f"[BestElectricACBus] Exported BestElectricACBus.glb ({tris} tris) + TRUE-FRONT preview_4view.png OK!", flush=True)


if __name__ == "__main__":
    main()
