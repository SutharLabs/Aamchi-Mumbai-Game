"""Fit the photographed lower shopfronts to the existing Bazar Road parcel."""

import numpy as np

from L2_facades import Bucket, M, PLA, WEA
from bandra_studio import write_sign
from ranwar_junction_shop_signs import street_frame


SHOP_WAY = 792086692
STREET_EDGE = ((154.21, -485.27), (152.29, -492.74))
STREET_SAMPLE = (150.67, -489.23)
ENTRY_POINT = (153.71, -487.23)
ENTRY_WIDTH = 1.10

# Street-facing strips confirmed against the stock façade geometry. Storefronts
# are dressed independently of the entrance leaves and the original wall shell.
_SHREE_LAXMI_EDGE = ((145.19, -503.45), (146.33, -495.65))
_CREAM_ROW_EDGE = ((150.14, -506.12), (149.69, -510.90))
_KAPASI_SHOP_END = ((150.28, -505.86), (150.55, -502.30))
_STOCK_SHOP_MATERIALS = {"mat_L2_shutter_metal", "mat_L2_shop_fascia", "mat_L2_concrete_light",
                         "mat_L2_wall_off_white", "mat_L2_facade_lod1_card", "mat_L2_iron", "mat_L2_glass"}


def legacy_shop_fixture_mask(vertices_xz, heights, material):
    """Remove superseded L2 shop fixtures while preserving gates and steps."""
    def along_wall(edge, first, last, offset, *, flipped=False):
        start, finish = np.asarray(edge)
        tangent = (finish - start) / np.linalg.norm(finish - start)
        normal = np.asarray((tangent[1], -tangent[0]))
        delta = vertices_xz - start
        station = delta.mean(axis=1) @ tangent
        depth = (delta @ normal) * (-1 if flipped else 1)
        return ((station >= first) & (station <= last) & (depth.min(axis=1) >= -0.035)
                & (depth.max(axis=1) <= offset))

    if material == "mat_L2_concrete_light":
        # Leave the lower step faces in the same shared concrete material.
        elevated = (heights.min(axis=1) >= 2.30) & (heights.max(axis=1) <= 3.35)
        return elevated & (along_wall(STREET_EDGE, 0.07, 7.66, 1.02)
                           | along_wall(_SHREE_LAXMI_EDGE, 0.07, 7.83, 1.02)
                           | along_wall(_CREAM_ROW_EDGE, 1.53, 3.27, 0.57)
                           | along_wall(_KAPASI_SHOP_END, 1.32, 3.35, 0.62, flipped=True))

    low_front = (heights.min(axis=1) >= -0.03) & (heights.max(axis=1) <= 3.24)
    if material in {"mat_L2_shutter_metal", "mat_L2_shop_fascia"}:
        return low_front & (along_wall(STREET_EDGE, 3.84, 7.56, 0.24)
                            | along_wall(_SHREE_LAXMI_EDGE, 3.88, 7.74, 0.24))
    if material in {"mat_L2_wall_off_white", "mat_L2_facade_lod1_card"}:
        return low_front & (along_wall(STREET_EDGE, 3.84, 7.56, 0.09)
                            | along_wall(_SHREE_LAXMI_EDGE, 3.88, 7.74, 0.09)
                            | along_wall(_KAPASI_SHOP_END, 1.56, 3.13, 0.10, flipped=True))
    return low_front & along_wall(_KAPASI_SHOP_END, 1.61, 3.09, 0.15, flipped=True)


def obsolete_shop_faces(mesh, vertices_xz, heights):
    materials = {slot: mat.name for slot, mat in enumerate(mesh.materials)
                 if mat and mat.name in _STOCK_SHOP_MATERIALS}
    result = np.zeros(len(heights), dtype=bool)
    if materials:
        slots = np.asarray([mesh.polygons[triangle.polygon_index].material_index
                            for triangle in mesh.loop_triangles])
        for slot, material in materials.items():
            select = slots == slot
            result[select] = legacy_shop_fixture_mask(vertices_xz[select], heights[select], material)
    return result


def _materials():
    finishes = {
        "pink": ((0.81, 0.680, 0.654), 0.91, PLA),
        "belt": ((0.51, 0.498, 0.473), 0.92, PLA),
        "maroon": ((0.38, 0.17, 0.15), 0.82, WEA),
        "shutter_ridge": ((0.45, 0.205, 0.177), 0.82, WEA),
        "threshold": ((0.29, 0.279, 0.256), 0.93, PLA),
        "salon_red": ((0.56, 0.085, 0.072), 0.83, WEA),
        "ice_blue": ((0.62, 0.739, 0.719), 0.85, WEA),
        "board": ((0.205, 0.177, 0.158), 0.87, WEA),
        "black": ((0.135, 0.17, 0.162), 0.76, {}),
        "cream": ((0.91, 0.86, 0.74), 0.87, {}),
        "salon_frame": ((0.31, 0.158, 0.14), 0.84, WEA),
        "salon_glass": ((0.145, 0.206, 0.189), 0.45, {}),
        "salon_transom": ((0.45, 0.47, 0.365), 0.67, {}),
        "tandy_glass": ((0.12, 0.148, 0.153), 0.34, {}),
        "tandy_film": ((0.225, 0.245, 0.235), 0.61, {}),
        "tandy_pull": ((0.65, 0.639, 0.601), 0.33, {"metal": 0.60}),
        "sheet": ((0.415, 0.389, 0.338), 0.86, WEA),
        "metal": ((0.258, 0.235, 0.216), 0.83, WEA),
    }
    return {key: Bucket(f"BazarOpening_{key}", M(f"bazar_opening_{key}", color, roughness, **maps))
            for key, (color, roughness, maps) in finishes.items()}


def _fascia(frame, model, left, right, background):
    frame.box(model["metal"], left - 0.023, right + 0.023, 2.475, 2.961, -0.023, 0.082)
    frame.quad(model[background], left, right, 2.49, 2.942, 0.085)


def _salon_entry(frame, model):
    """Framed single leaf beside the large salon panel and a dull transom."""
    left, split, right = 0.159, 1.225, 2.047
    surround = model["salon_frame"]
    frame.quad(model["black"], left, right, 0.17, 2.444, 0.023)
    frame.quad(model["salon_glass"], left + 0.065, split - 0.035, 0.25, 1.97, 0.034)
    frame.quad(model["salon_glass"], split + 0.052, right - 0.057, 0.22, 2.33, 0.039)
    frame.quad(model["salon_transom"], left + 0.065, split - 0.035, 2.01, 2.36, 0.041)
    for a in (left, split, right):
        frame.box(surround, a - 0.025, a + 0.025, 0.16, 2.445, 0.012, 0.075)
    for y in (0.19, 2.40):
        frame.box(surround, left, right, y - 0.023, y + 0.023, 0.013, 0.075)
    frame.box(surround, left, split, 1.957, 2.006, 0.031, 0.068)
    frame.box(surround, split + 0.042, right - 0.047, 0.221, 0.343, 0.035, 0.055)
    frame.box(model["metal"], right - 0.141, right - 0.074, 1.002, 1.022, 0.047, 0.093)
    frame.box(model["threshold"], left - 0.023, right + 0.026, 0.017, 0.17, -0.06, 0.09)

    a, b = left + 0.135, split - 0.066
    frame.quad(model["salon_red"], a, b, 0.64, 1.57, 0.053)
    center = (a + b) * 0.5
    write_sign(frame, model["cream"], "FRENCH", center, 1.26, 0.059, b - a - 0.10, 0.151)
    write_sign(frame, model["cream"], "SALON", center, 1.01, 0.059, b - a - 0.10, 0.158)
    write_sign(frame, model["cream"], "HAIR CUTTING", center, 0.815, 0.059, b - a - 0.10, 0.086)


def _tandy_entry(frame, model):
    """Full-height dark glass with a side light, diagonal film, and steel pull."""
    left, split, right = 2.167, 2.549, 3.719
    frame.quad(model["black"], left, right, 0.145, 2.447, 0.023)
    frame.quad(model["tandy_glass"], left + 0.033, split - 0.014, 0.185, 2.397, 0.046)
    a, b = split + 0.017, right - 0.045
    frame.quad(model["tandy_glass"], a, b, 0.164, 2.404, 0.056)
    model["tandy_film"].face([frame.p(a, 0.164, 0.059), frame.p(b, 0.164, 0.059),
                             frame.p(b, 0.65, 0.059), frame.p(a, 0.42, 0.059)], frame.nb)
    for x in (left, right):
        frame.box(model["metal"], x - 0.014, x + 0.014, 0.151, 2.447, 0.018, 0.072)
    for y in (0.176, 2.403):
        frame.box(model["metal"], a, b, y - 0.012, y + 0.012, 0.048, 0.066)
    x = b - 0.115
    for y in (0.97, 1.20):
        frame.box(model["tandy_pull"], x - 0.016, x + 0.016, y - 0.016, y + 0.016, 0.054, 0.098)
    frame.box(model["tandy_pull"], x - 0.012, x + 0.012, 0.964, 1.206, 0.091, 0.114)
    frame.box(model["threshold"], left - 0.023, right + 0.026, 0.018, 0.145, -0.06, 0.09)


def _shutter(frame, model, left, right):
    frame.box(model["maroon"], left, right, 0.13, 2.438, -0.025, 0.051, faces="FRLT")
    for index in range(30):
        y = 0.162 + 0.075 * index
        a, b = left + 0.029, right - 0.029
        model["shutter_ridge"].face([frame.p(a, y, 0.051), frame.p(b, y, 0.051),
                                     frame.p(b, y + 0.018, 0.061), frame.p(a, y + 0.018, 0.061)], frame.nb)
        model["maroon"].face([frame.p(a, y + 0.018, 0.061), frame.p(b, y + 0.018, 0.061),
                              frame.p(b, y + 0.027, 0.051), frame.p(a, y + 0.027, 0.051)], frame.nb)
    for a in (left, right):
        frame.box(model["salon_frame"], a - 0.022, a + 0.022, 0.12, 2.46, 0.042, 0.078)
    frame.box(model["salon_frame"], left, right, 0.133, 0.154, 0.047, 0.085)
    at = (left + right) * 0.5
    frame.box(model["metal"], at - 0.033, at + 0.033, 0.207, 0.255, 0.052, 0.073)


def _hood(frame, model, start, end):
    # The short corrugated lip rests on the wall angle and both folded brackets.
    rear, front = 0.021, 0.26
    cells = max(2, round((end - start) / 0.057))
    for i in range(cells):
        a = start + (end - start) * i / cells
        b = start + (end - start) * (i + 1) / cells
        ripple_a = 0.023 if i % 2 else 0.01
        ripple_b = 0.023 if (i + 1) % 2 else 0.01
        model["sheet"].face([
            frame.p(a, 2.976 + ripple_a, rear), frame.p(b, 2.976 + ripple_b, rear),
            frame.p(b, 2.902 + ripple_b, front), frame.p(a, 2.902 + ripple_a, front),
        ], (0.0, 0.0, 1.0))
    frame.box(model["metal"], start, end, 2.881, 2.91, 0.247, 0.266)
    for a in (start + 0.08, end - 0.08):
        frame.box(model["metal"], a - 0.017, a + 0.017, 2.77, 2.921, 0.032, 0.244, faces="BLR")


def build(collection, scene):
    """Add the frontage finish and signs around the live access point."""
    building = next(item for item in scene["buildings"] if item["way"] == SHOP_WAY)
    frame, width = street_frame(building, STREET_EDGE, STREET_SAMPLE)
    entry = sum((p - o) * t for p, o, t in zip(ENTRY_POINT, frame.o, frame.t, strict=True))
    jamb_left = entry - 0.5 * ENTRY_WIDTH - 0.10
    jamb_right = entry + 0.5 * ENTRY_WIDTH + 0.10
    if not 7.65 < width < 7.82 or not 4.88 < jamb_left < 5.22 or not 6.15 < jamb_right < 6.51:
        raise ValueError("Check the Bazar shop bays against the mapped frontage and door.")

    model = _materials()
    frame.quad(model["pink"], 0.04, width - 0.035, 2.445, 3.11, 0.025)
    frame.box(model["belt"], 0.041, width - 0.035, 3.015, 3.115, -0.025, 0.086, faces="FLRTB")
    for a in (0.10, 2.105, 3.78, jamb_left - 0.058, jamb_right + 0.058, width - 0.069):
        frame.box(model["pink"], a - 0.052, a + 0.052, 0.105, 2.483, -0.024, 0.081)
        frame.box(model["threshold"], a - 0.049, a + 0.049, 0.11, 0.255, 0.075, 0.085)

    _salon_entry(frame, model)
    _tandy_entry(frame, model)
    _shutter(frame, model, 3.84, jamb_left - 0.067)
    _shutter(frame, model, jamb_right + 0.067, width - 0.131)
    _fascia(frame, model, 0.155, 2.099, "salon_red")
    write_sign(frame, model["cream"], "FRENCH", 1.127, 2.708, 0.091, 1.61, 0.152)
    write_sign(frame, model["cream"], "HAIR CUTTING SALON", 1.127, 2.544, 0.091, 1.64, 0.11)

    _fascia(frame, model, 2.146, 3.76, "ice_blue")
    write_sign(frame, model["black"], "TANDY'S", 2.953, 2.702, 0.091, 1.38, 0.148)
    write_sign(frame, model["black"], "BOMBAY ICE CREAM", 2.953, 2.543, 0.091, 1.37, 0.103)

    _fascia(frame, model, 3.821, 6.143, "board")
    write_sign(frame, model["cream"], "BANDRA", 4.982, 2.70, 0.091, 1.99, 0.194)
    write_sign(frame, model["cream"], "EATS", 4.982, 2.518, 0.091, 1.24, 0.162)
    _hood(frame, model, 0.13, 2.106)

    objects = []
    for bucket in model.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{bucket.name}"
            obj["bandra_section"] = "architecture"
            obj["clip_to_frontage"] = True
            objects.append(obj)
    return objects
