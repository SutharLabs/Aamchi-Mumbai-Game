"""Round-2 Automotive-Grade 360°-Verified Standalone Generator for Mumbai Bajaj RE Auto-Rickshaw (v002).

Built on the repository's proven `Vehicle` pressed-steel automotive engine (`mumbai_street_vehicles.py`,
+X forward convention) directly from our 9-angle Mumbai Bajaj RE photo sheet (`sheet_auto_rickshaw.jpg`,
`MH 02 UA 9662`!) — leaving `mumbai-bajaj-re-v001` untouched!
  - Length: 2.64 m | Width: 1.30 m | Height: 1.71 m | Wheelbase: 2.00 m (front +1.00, rear -1.00 m)
  - ONE continuous pressed-steel Kaali-Peeli body (black lower apron & rear tub + flush bright yellow
    upper beltline paint split — ZERO inflated balloon rings, ZERO floating chrome discs!)
  - Exact 33-point semicircular rear wheel-arch cutouts + rolled lips + dark inner wheel wells
  - Curved front mudguard & telescopic fork + chrome guard hoop + contoured black twin-headlamp mask
    with twin round halogen lamps & amber side turn indicators
  - Taut thin black rexine soft-top canvas draped over curved internal tubular steel roof hoops with
    rolled side curtain trims & clear rear vinyl window (ends flush with body — NO puffy pillow!)
  - Grounded driver seat + handlebar + left-side Mumbai fare meter + plush rear passenger bench
  - Three 64-segment treaded radial tyres resting flush on Z = 0.000 + `"MH 02 UA 9662"` & `"CNG"`!
"""

import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets/generated/mumbai-bajaj-re-v002"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mumbai_street_vehicles import (
    Vehicle, body_sides, cap, front_skin, grid, material, windshield, wipers
)
from mumbai_3d_workshop import render_vehicle_4view_sheet


def _set_spec(mat, spec_ior_level=0.05, coat=0.0):
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec_ior_level
    if bsdf and coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def build_bajaj_re_v2():
    # Deep glossy Mumbai Kaali-Peeli black enamel + vivid saturated chrome-yellow + true deep-black rexine canvas & tyres!
    v = Vehicle((0.005, 0.006, 0.008))
    v.finish["paint"]  = _set_spec(material("Auto gloss black metal", (0.004, 0.005, 0.007, 1.0), 0.16, 0.24), 0.55, coat=0.5)
    v.finish["yellow"] = _set_spec(material("Auto chrome yellow",     (0.82, 0.50, 0.000, 1.0), 0.28, 0.02), 0.20, coat=0.0)
    v.finish["canvas"] = _set_spec(material("Black rexine soft top",  (0.004, 0.004, 0.005, 1.0), 0.86, 0.00), 0.04)
    v.finish["tire"]   = _set_spec(material("Deep black rubber tyre", (0.003, 0.003, 0.004, 1.0), 0.88, 0.00), 0.05)
    v.finish["tread"]  = _set_spec(material("Deep black tyre tread",  (0.005, 0.005, 0.006, 1.0), 0.90, 0.00), 0.05)
    v.finish["headlamp"] = material("Auto halogen headlamp",(0.98, 0.94, 0.82, 1.0), 0.10, 0.14)
    v.radius = 0.212
    arch_r = 0.260

    # 1. Rear Passenger Tub with Open Walk-In Entry (`x = -0.34 .. +0.48`!) + 33-pt Cut Rear Wheel Arches!
    rear_black_stations = [
        (-1.31, 0.59, 0.30, 0.80),
        (-1.18, 0.63, 0.25, 0.80),
        (-1.00, 0.64, 0.24, 0.80),
        (-0.72, 0.64, 0.24, 0.80),
        (-0.42, 0.62, 0.24, 0.80),   # Generous open passenger doorway entry!
    ]
    body_sides(v, rear_black_stations, (-1.00,), arch_r, sill=0.24)
    for side in (-1, 1):
        rows_y = [[(x, side * w, 0.80), (x, side * (w - 0.014), 0.99)] for x, w, _, _ in rear_black_stations]
        grid(v, "Rear yellow paint belt", rows_y, "yellow", reverse=side > 0)
    # CRITICAL FIX: Shorten chassis floor STRICTLY behind the front wheel (`x = -1.24 .. +0.68`, center -0.28, len 1.92)
    # so ZERO floor shelf protrudes in front of the nose — front wheel, fork & mudguard stand 100% clearly visible!
    v.box("Integrated chassis floor", (-0.28, 0.0, 0.24), (1.92, 1.16, 0.055), "floor", 0.012)
    for side in (-1, 1):
        v.box("Lower doorway rocker sill", (0.04, side * 0.58, 0.28), (0.94, 0.065, 0.085), "paint", 0.012)
        v.tube("Doorway safety bar", [(0.48, side * 0.58, 0.56), (-0.42, side * 0.61, 0.56)], "chrome", 0.013)

    # 2. Authentic TAPERED Bajaj RE Front Nose narrowing down over the single exposed front wheel & mudguard!
    #    Bottom clears z = 0.44 m cleanly above front mudguard (`auto_rickshaw_03/08.jpg`!)
    front_skin(v, [
        (1.14, 0.28, 0.44, 0.14),    # Narrow tapered bottom chin clearing exposed front wheel & mudguard!
        (1.24, 0.46, 0.56, 0.18),
        (1.28, 0.55, 0.69, 0.19),
        (1.25, 0.57, 0.80, 0.17),
    ], "Front black apron", "paint")
    front_skin(v, [
        (1.25, 0.57, 0.80, 0.17),
        (1.19, 0.56, 0.93, 0.16),
        (1.11, 0.54, 1.04, 0.14),
    ], "Front yellow cowl", "yellow")
    for side in (-1, 1):
        rows_cb = [
            [(1.06, side * 0.44, 0.44), (1.06, side * 0.56, 0.80)],
            [(0.78, side * 0.56, 0.28), (0.78, side * 0.58, 0.80)],
            [(0.48, side * 0.58, 0.25), (0.48, side * 0.59, 0.80)],
        ]
        rows_cy = [
            [(1.06, side * 0.56, 0.80), (0.96, side * 0.54, 1.04)],
            [(0.78, side * 0.58, 0.80), (0.72, side * 0.56, 1.04)],
            [(0.48, side * 0.59, 0.80), (0.48, side * 0.57, 1.02)],
        ]
        grid(v, "Front side cheek black", rows_cb, "paint", reverse=side < 0)
        grid(v, "Front side cheek yellow", rows_cy, "yellow", reverse=side < 0)
    front_skin(v, [
        (-1.31, 0.58, 0.30, 0.03), (-1.33, 0.59, 0.56, 0.04), (-1.32, 0.59, 0.80, 0.03),
    ], "Rear engine boot black", "paint")
    front_skin(v, [
        (-1.32, 0.59, 0.80, 0.03), (-1.31, 0.58, 0.99, 0.03),
    ], "Rear engine boot yellow", "yellow")

    # 3. Front Curved Windshield + Sheet-Metal Visor Brow + Wiper + Mirrors
    windshield(v, "Front windshield", 1.10, 0.51, 1.04, 0.84, 0.49, 1.54)
    wipers(v, (1.06, 0.0, 1.06), 0.34, 0.55)
    cap(v, "Windshield yellow visor", [
        (0.82, 0.51, 1.54, 0.04), (0.92, 0.49, 1.53, 0.03),
    ], "yellow")

    # 4. SEALED SOFT-ROLLED TAUT DEEP-BLACK REXINE SOFT-TOP CANOPY (generous 5-station rounded fabric roll-over!)
    cap(v, "Taut canvas roof", [
        (-1.30, 0.54, 1.47, 0.036), (-1.28, 0.555, 1.53, 0.054), (-1.23, 0.57, 1.585, 0.068),
        (-1.14, 0.585, 1.622, 0.080), (-0.98, 0.596, 1.638, 0.086),
        (-0.68, 0.60, 1.64, 0.088), (-0.18, 0.60, 1.64, 0.090),
        ( 0.48, 0.57, 1.62, 0.078), ( 0.84, 0.51, 1.55, 0.048),
    ], "canvas")
    # Smoothly seal curved rear arch gable right into the generously rounded rear roof roll-over!
    gable_rows = [
        [(-1.30, 0.56 * t, 1.43) for t in (-1., -.75, -.5, -.25, 0., .25, .5, .75, 1.)],
        [(-1.30, 0.54 * t, 1.47 + 0.036 * (1.0 - t * t)) for t in (-1., -.75, -.5, -.25, 0., .25, .5, .75, 1.)],
    ]
    grid(v, "Rear canvas arched gable", gable_rows, "canvas", reverse=True)
    for side in (-1, 1):
        val = [
            [( 0.84, side * 0.51, 1.55),  ( 0.84, side * 0.51, 1.48)],
            [( 0.48, side * 0.57, 1.62),  ( 0.48, side * 0.57, 1.53)],
            [(-0.42, side * 0.60, 1.64),  (-0.42, side * 0.60, 1.53)],
            [(-0.92, side * 0.60, 1.64),  (-0.92, side * 0.60, 0.99)],
            [(-1.14, side * 0.585, 1.622),(-1.14, side * 0.59, 0.99)],
            [(-1.23, side * 0.57, 1.585), (-1.23, side * 0.585, 0.99)],
            [(-1.28, side * 0.555, 1.53), (-1.28, side * 0.58, 0.99)],
            [(-1.30, side * 0.54, 1.47),  (-1.30, side * 0.58, 0.99)],
        ]
        grid(v, "Canvas side curtain", val, "canvas", reverse=side < 0)
    front_skin(v, [(-1.30, 0.57, 0.99, 0.01), (-1.30, 0.57, 1.24, 0.01)], "Rear canvas lower", "canvas")
    for side in (-1, 1):
        v.box("Rear canvas pillar", (-1.30, side * 0.44, 1.35), (0.025, 0.26, 0.24), "canvas", 0.005)
    v.glass("Rear vinyl window", [
        (-1.30, -0.31, 1.24), (-1.30, 0.31, 1.24), (-1.30, 0.31, 1.46), (-1.30, -0.31, 1.46),
    ], border=0.012)

    for side in (-1, 1):
        v.tube("Windshield A pillar", [(1.03, side * 0.52, 1.03), (0.84, side * 0.50, 1.54)], "paint", 0.020)
        v.tube("Cabin B pillar",      [(-0.42, side * 0.60, 0.98), (-0.42, side * 0.59, 1.60)], "paint", 0.018)
        v.tube("Rear C pillar",       [(-1.26, side * 0.57, 0.98), (-1.26, side * 0.56, 1.58)], "paint", 0.018)
        v.tube("Mirror stalk",        [(0.96, side * 0.54, 1.22), (0.96, side * 0.68, 1.28)], "trim", 0.008)
        v.box("Side mirror",          (0.95, side * 0.70, 1.30), (0.04, 0.08, 0.14), "plastic", 0.010)
        v.box("Rear lamp housing", (-1.33, side * 0.45, 0.56), (0.045, 0.095, 0.22), "trim", 0.008)
        v.box("Rear brake lens",   (-1.35, side * 0.45, 0.61), (0.020, 0.072, 0.10), "red", 0.005)
        v.box("Rear amber lens",   (-1.35, side * 0.45, 0.50), (0.020, 0.072, 0.07), "orange", 0.005)
        v.box("Rear mudflap",      (-1.26, side * 0.54, 0.20), (0.015, 0.18, 0.20), "bumper", 0.003)

    # 5. Exposed Curved Front Mudguard, Fork, Chrome Guard Hoop & Twin Round Headlamps (`auto_rickshaw_03/08`!)
    cap(v, "Front curved mudguard", [
        (0.84, 0.105, 0.34, 0.045), (1.02, 0.125, 0.43, 0.055),
        (1.18, 0.115, 0.39, 0.045), (1.28, 0.078, 0.27, 0.025),
    ], "paint")
    v.tube("Front fork stem", [(1.00, 0.0, 0.21), (0.86, 0.0, 0.84)], "steel", 0.028)
    v.tube("Front mudguard chrome hoop", [
        (1.06, -0.18, 0.31), (1.27, -0.16, 0.29), (1.33, 0.0, 0.29), (1.27, 0.16, 0.29), (1.06, 0.18, 0.31),
    ], "chrome", 0.011)
    v.box("Black headlamp mask", (1.27, 0.0, 0.69), (0.08, 0.74, 0.19), "trim", 0.024)
    for side in (-1, 1):
        v.ring("Headlamp bezel", (1.30, side * 0.21, 0.69), [(-0.015, 0.076), (0.022, 0.072)], "chrome", axis="front", segments=24)
        v.ring("Headlamp lens",  (1.32, side * 0.21, 0.69), [(-0.004, 0.064), (0.014, 0.062)], "headlamp", axis="front", segments=24)
        v.box("Front turn indicator", (1.27, side * 0.40, 0.69), (0.045, 0.080, 0.070), "orange", 0.010)

    # 6. Interior + Proud Unclipped Front & Rear `"MH 02 UA 9662"` Plates!
    v.box("Driver seat pedestal", (0.24, 0.0, 0.39), (0.26, 0.32, 0.26), "paint", 0.015)
    v.box("Driver seat cushion",  (0.24, 0.0, 0.56), (0.38, 0.44, 0.10), "cloth", 0.028)
    v.box("Driver backrest",      (0.07, 0.0, 0.78), (0.10, 0.42, 0.38), "cloth", 0.028, tilt=-0.12)
    v.box("Front dashboard pod",  (0.84, 0.0, 0.84), (0.22, 0.94, 0.18), "plastic", 0.02)
    v.tube("Steering handlebar",  [(0.64, -0.28, 0.88), (0.76, 0.0, 0.86), (0.64, 0.28, 0.88)], "trim", 0.016)
    v.box("Mumbai fare meter",    (0.76, -0.42, 0.94), (0.12, 0.13, 0.16), "plastic", 0.010)
    v.box("Fare meter flag",      (0.76, -0.42, 1.07), (0.06, 0.02, 0.12), "red", 0.004)
    v.box("Rear bench riser",     (-0.76, 0.0, 0.38), (0.48, 1.12, 0.26), "paint", 0.015)
    v.box("Rear bench cushion",   (-0.76, 0.0, 0.56), (0.48, 1.14, 0.14), "cloth", 0.035)
    v.box("Rear bench backrest",  (-1.02, 0.0, 0.86), (0.14, 1.14, 0.52), "cloth", 0.035, tilt=-0.14)

    for lz in (0.42, 0.48, 0.54, 0.60, 0.66):
        v.box("Engine louver", (-1.335, 0.0, lz), (0.016, 0.46, 0.020), "trim", 0.003)
    v.tube("Exhaust muffler", [(-1.24, -0.22, 0.22), (-1.24, 0.22, 0.22)], "steel", 0.042)
    v.tube("Rear bumper bar", [(-1.36, -0.50, 0.30), (-1.36, 0.50, 0.30)], "chrome", 0.015)
    # Front plate mounted VERTICALLY & ORTHOGONALLY (`direction=(1, 0, 0)` -> ZERO shear!) on steel bracket tabs
    # cleanly proud of the yellow cowl (`x = 1.255`) so ALL 13 chars "MH 02 UA 9662" are 100% crisp & unclipped!
    for sy in (-0.11, 0.11):
        v.box("Front plate tab", (1.225, sy, 0.91), (0.06, 0.018, 0.022), "trim", 0.002)
    v.box("Front yellow plate", (1.258, 0.0, 0.91), (0.014, 0.34, 0.088), "plate", 0.003)
    v.label("MH 02 UA 9662",    (1.268, 0.0, 0.91), (1, 0, 0), 0.032, "trim")
    v.box("Rear yellow plate",  (-1.34, 0.0, 0.46), (0.018, 0.28, 0.12), "plate", 0.003)
    v.label("MH 02\nUA 9662",   (-1.355, 0.0, 0.46), (-1, 0, 0), 0.036, "trim")

    # 7. Three 64-Segment Treaded Radial Wheels seated flush on Z = 0.000!
    v.wheel("WheelFront",     ( 1.00,  0.00, v.radius), v.radius, 0.115, "steel")
    v.wheel("WheelRearLeft",  (-1.00, -0.54, v.radius), v.radius, 0.115, "steel")
    v.wheel("WheelRearRight", (-1.00,  0.54, v.radius), v.radius, 0.115, "steel")
    return v


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v = build_bajaj_re_v2()
    bpy.ops.object.select_all(action="DESELECT")
    for o in list(v.parts):
        if o.type in ("CURVE", "FONT"):
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.convert(target="MESH")
            o.select_set(False)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    render_vehicle_4view_sheet(meshes, OUT_DIR / "preview_4view.png",
                               title="Mumbai Bajaj RE Auto-Rickshaw v002 (Round 2)", res=(720, 540), samples=32)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "MumbaiBajajRE_v2.glb"), export_format="GLB",
                              use_selection=True, export_yup=True)
    tris = 0
    for o in meshes:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
    (OUT_DIR / "report.json").write_text(json.dumps({"triangles": tris, "parts": len(meshes)}, indent=2) + "\n", encoding="utf-8")
    print(f"[MumbaiBajajREV2_R2] Exported MumbaiBajajRE_v2.glb ({tris} tris) + TRUE-FRONT preview_4view.png OK!", flush=True)


if __name__ == "__main__":
    main()
