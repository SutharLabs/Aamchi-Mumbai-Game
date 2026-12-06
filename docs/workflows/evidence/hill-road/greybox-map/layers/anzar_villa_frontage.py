"""Anzar Villa opposite St Andrew's, seen from the 115 Hill Road panorama."""

import math

import bpy
import numpy as np
from mathutils import Matrix

from L2_facades import Bucket, M
from hill113_frontage import wall_frame

WAY_ID = 357472059
FOOTPRINT = ((8.08, 119.38), (10.14, 109.85), (17.67, 111.49), (15.62, 121.01))
RETAIL_TOP = 3.17
ROOF = 22.75
# Camera-right of La Grace when seen from 115 Hill Road, on the Anzar parcel.
# The shop listing places the counter below Anzar, and the panorama shows
# its own low corrugated roof. Dimensions are estimated from that elevation.
AYAZ_SPAN = (-2.82, -0.12)
AYAZ_DEPTH = (-3.06, -0.44)
PALETTE = {
    "shell": ((0.57, 0.58, 0.57), 0.84),
    "silver": ((0.74, 0.75, 0.75), 0.57, 0.25),
    "curtain_glass": ((0.17, 0.39, 0.56), 0.24, 0.18),
    "mullions": ((0.08, 0.12, 0.15), 0.47, 0.36),
    "interior": ((0.28, 0.23, 0.19), 0.90),
    "window": ((0.24, 0.31, 0.32), 0.33, 0.12),
    "ivory": ((0.87, 0.81, 0.65), 0.81),
    "ochre": ((0.77, 0.42, 0.13), 0.83),
    "green": ((0.13, 0.22, 0.13), 0.91),
    "foliage": ((0.24, 0.32, 0.16), 0.88),
    "ayaz_eave": ((0.16, 0.24, 0.22), 0.88),
    "ayaz_sheet": ((0.42, 0.34, 0.25), 0.87, 0.12),
    "ayaz_sheet_rust": ((0.31, 0.224, 0.161), 0.9, 0.08),
    "ayaz_shutter": ((0.59, 0.55, 0.45), 0.81, 0.12),
    "ayaz_red": ((0.59, 0.108, 0.072), 0.83),
    "ayaz_gold": ((0.94, 0.69, 0.205), 0.79),
}


def facade_mask(vertices, heights):
    """Remove baked façade detail only along the former low shell."""
    centers = vertices.mean(axis=1)
    bounds = np.asarray(FOOTPRINT)
    near = np.flatnonzero(
        np.all((centers >= bounds.min(axis=0) - 0.75) & (centers <= bounds.max(axis=0) + 0.75), axis=1)
        & (heights.min(axis=1) <= 7.2)
    )
    mask = np.zeros(len(centers), dtype=bool)
    for start, end in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0])):
        frame, length = wall_frame(start, end)
        relative = centers[near] - start
        along, depth = relative @ frame.t, relative @ frame.n
        mask[near[(along >= -0.14) & (along <= length + 0.14) & (depth >= -0.36) & (depth <= 0.75)]] = True
    return mask


def curtain_wall(frame, width, layers):
    silver, glass, mullion = (layers[name] for name in ("silver", "curtain_glass", "mullions"))
    top = ROOF - 0.48
    rows = np.linspace(RETAIL_TOP, top, 8)
    for a, b, depth in ((0.0, 0.83, 0.114), (2.30, 3.64, 0.171), (width - 0.22, width, 0.110)):
        for low, high in zip(rows, rows[1:]):
            frame.box(silver, a, b, low + 0.012, high - 0.012, 0.018, depth)
        frame.box(layers["shell"], a, b, RETAIL_TOP, top, 0.016, depth - 0.031)
    frame.box(silver, 0.0, width, top, ROOF, 0.02, 0.142)
    for left, right, columns in ((0.83, 2.30, 2), (3.64, width - 0.22, 7)):
        divisions = np.linspace(left, right, columns + 1)
        for a, b in zip(divisions, divisions[1:]):
            for bottom, upper in zip(rows, rows[1:]):
                frame.quad(glass, a + 0.017, b - 0.017, bottom + 0.019, upper - 0.019, 0.095)
            frame.box(mullion, a - 0.022, a + 0.022, RETAIL_TOP, top, 0.084, 0.112, "FLR")
        frame.box(mullion, right - 0.022, right + 0.022, RETAIL_TOP, top, 0.084, 0.112, "FLR")
        for y in rows:
            frame.box(mullion, left, right, y - 0.022, y + 0.022, 0.081, 0.119, "FBT")


def lettering(frame, collection, material, label, at, size, span=None):
    curve = bpy.data.curves.new("Anzar Villa lettering", type="FONT")
    curve.body = label
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    guide = bpy.data.objects.new("Anzar Villa temporary lettering", curve)
    collection.objects.link(guide)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(guide.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(guide, do_unlink=True)
    bpy.data.curves.remove(curve)
    mesh.materials.append(material)
    sign = bpy.data.objects.new(f"V1_AnzarVilla_{label.replace(' ', '_')}", mesh)
    collection.objects.link(sign)
    x, y, z = frame.p(*at)
    reading = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
    extent = max(vertex.co.x for vertex in mesh.vertices) - min(vertex.co.x for vertex in mesh.vertices)
    scale = min(1, span / extent) if span else 1
    sign.matrix_world = Matrix(((reading * frame.tb[0] * scale, 0, frame.nb[0], x),
                                (reading * frame.tb[1] * scale, 0, frame.nb[1], y),
                                (0, scale, 0, z),
                                (0, 0, 0, 1)))
    return sign


def street_shops(frame, width, layers, collection):
    bays = (
        (0.12, 2.64, "green", "La Grace", "LASER  •  AESTHETICS"),
        (2.73, 5.78, "ochre", "Belgian Waffle", "WAFFLES  •  COFFEE"),
        (5.87, width - 0.14, "ivory", "PUNJAB SIND", "DAIRY  •  SWEETS  •  KULFI"),
    )
    shell, trim, window = (layers[name] for name in ("shell", "mullions", "window"))
    signs = []
    for left, right, paint, label, subhead in bays:
        center = (left + right) * 0.5
        fascia_top = 3.77 if paint == "green" else RETAIL_TOP - 0.06
        frame.box(layers[paint], left, right, 2.18, fascia_top, 0.045, 0.185 if paint == "green" else 0.163)
        frame.box(trim, left, right, 2.12, 2.19, 0.035, 0.181)
        if paint == "green":
            # Model the leafy backing as original small relief instead of a photo texture.
            for row in range(10):
                for col in range(16):
                    a = left + 0.07 + col * 0.147 + math.sin(row * 5.2 + col) * 0.027
                    y = 2.25 + row * 0.149 + math.cos(row + col * 3.7) * 0.026
                    frame.box(layers["foliage"], a, a + 0.065, y, y + 0.042, 0.184, 0.211, "FT")
        ink = layers["ivory"].mat if paint == "green" else trim.mat
        for text, y, size in ((label, 2.94 if paint == "green" else 2.77, 0.34),
                              (subhead, 2.54 if paint == "green" else 2.38, 0.15)):
            signs.append(lettering(frame, collection, ink, text, (center, y, 0.228 if paint == "green" else 0.188),
                                   size, right - left - 0.22))
        for a in (left, right):
            frame.box(shell, a - 0.069, a + 0.069, 0.0, 2.27, -0.32, 0.115)
        frame.box(layers["interior"], left, right, 0.13, 0.40, -0.29, 0.070)
        for a, b in ((left + 0.07, center - 0.034), (center + 0.034, right - 0.07)):
            frame.quad(window, a, b, 0.43, 2.13, -0.105)
            frame.box(trim, a, b, 2.06, 2.12, -0.11, -0.065)
            if paint != "green":
                for y in (0.66, 0.94, 1.21):
                    frame.box(layers["interior"], a + 0.06, b - 0.06, y, y + 0.038, -0.113, -0.075, "F")
        frame.box(trim, center - 0.033, center + 0.033, 0.38, 2.17, -0.124, -0.035)
    frame.box(layers["silver"], 2.66, width - 0.04, RETAIL_TOP - 0.052, RETAIL_TOP + 0.05,
              0.026, 0.27, "FLRTB")
    signs.append(lettering(frame, collection, layers["ivory"].mat, "SHANUZZ",
                           (width * 0.59, 4.79, 0.134), 0.35, 2.96))
    signs.append(lettering(frame, collection, layers["ivory"].mat, "UNISEX SALON",
                           (width * 0.59, 4.45, 0.134), 0.147, 2.66))
    return signs


def ayaz_counter(frame, layers, collection):
    left, right = AYAZ_SPAN
    back, front = AYAZ_DEPTH
    # The stall was shuttered in the photographed street view. Use the
    # existing Anzar shell bucket so the new roadside frontage is solid.
    frame.box(layers["shell"], left, right, 0.0, 2.27, back, front - 0.057, "FKLRT")
    frame.box(layers["ayaz_eave"], left - 0.08, right + 0.045, 2.22, 2.41, back - 0.09, front + 0.077)
    frame.box(layers["mullions"], left + 0.075, right - 0.075, 0.11, 2.15, front - 0.06, front + 0.015)
    frame.quad(layers["ayaz_shutter"], left + 0.13, right - 0.13, 0.17, 1.87, front + 0.019)
    for index in range(28):
        y = 0.205 + index * 0.058
        frame.box(layers["ayaz_shutter"], left + 0.13, right - 0.13,
                  y, y + 0.019, front + 0.019, front + 0.032, "FT")
    for x in (left + 0.14, right - 0.14):
        frame.box(layers["mullions"], x - 0.034, x + 0.034, 0.12, 2.20, front + 0.017, front + 0.076, "FLR")

    # Pitched brown corrugated metal, with a teal-painted boxed fascia.
    for index in range(36):
        a = left - 0.13 + index * (right - left + 0.24) / 36
        b = left - 0.13 + (index + 1) * (right - left + 0.24) / 36
        mid = (a + b) / 2
        for start, finish, rise, fall in ((a, mid, 0.0, 0.025), (mid, b, 0.025, 0.0)):
            metal = layers["ayaz_sheet_rust" if index % 7 in (0, 1) else "ayaz_sheet"]
            metal.face([frame.p(start, 2.41 + rise, front + 0.11), frame.p(finish, 2.41 + fall, front + 0.11),
                        frame.p(finish, 2.98 + fall, back - 0.14), frame.p(start, 2.98 + rise, back - 0.14)],
                       (0.0, 0.0, 1.0))
    frame.quad(layers["ayaz_sheet_rust"], left - 0.10, right + 0.075, 2.38, 2.415, front + 0.114)

    # Two red panels are visible at different depths in the reference.
    gold, red = layers["ayaz_gold"], layers["ayaz_red"]
    center = (left + right) / 2
    frame.box(red, left + 0.15, right - 0.15, 1.86, 2.24, front + 0.02, front + 0.081, "FLRTB")
    frame.box(gold, left + 0.095, right - 0.035, 2.27, 2.96, front + 0.09, front + 0.151, "FLRTB")
    frame.quad(red, left + 0.133, right - 0.073, 2.307, 2.925, front + 0.155)
    signs = [lettering(frame, collection, gold.mat, "Ayaz's", (center, 2.65, front + 0.164), 0.39, 1.99),
             lettering(frame, collection, gold.mat, "THE KEBAB PLACE", (center, 2.437, front + 0.164), 0.112, 1.89),
             lettering(frame, collection, gold.mat, "Ayaz's", (center, 2.05, front + 0.085), 0.248, 1.88)]
    return signs


def build(collection):
    layers = {name: Bucket(f"AnzarVilla_{name}", M(
        "Anzar_Curtain_Glass" if name == "curtain_glass" else f"anzar_{name}", *finish))
              for name, finish in PALETTE.items()}
    frames = [wall_frame(start, end)
              for start, end in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0]))]
    for index, (frame, length) in enumerate(frames):
        inward = -0.34 if index == 0 else 0.0
        frame.quad(layers["shell"], 0.0, length, 0.0, ROOF, inward)
        if index != 0:
            for floor in range(1, 7):
                y = RETAIL_TOP + floor * 2.71
                frame.box(layers["silver"], 0.04, length - 0.04, y, y + 0.12, 0.01, 0.105, "FT")
                for fraction in (0.29, 0.68):
                    at = length * fraction
                    frame.quad(layers["window"], at - 0.67, at + 0.67, y + 0.26, y + 1.62, 0.040)
                    frame.box(layers["silver"], at - 0.74, at + 0.74, y + 0.18, y + 0.28, 0.015, 0.13)
            if index == 1:
                # Existing side stair marker, kept on the mapped return wall.
                frame.quad(layers["interior"], 1.42, 2.54, 0.12, 2.31, 0.041)
                frame.box(layers["silver"], 1.34, 2.62, 2.24, 2.39, 0.01, 0.15)
    roof = layers["shell"]
    roof.face([(x, -z, ROOF) for x, z in FOOTPRINT], (0.0, 0.0, 1.0))
    front, width = frames[0]
    for at, height in ((width * 0.24, 0.74), (width * 0.51, 1.03), (width * 0.81, 0.83)):
        front.box(layers["mullions"], at - 0.018, at + 0.018, ROOF, ROOF + height, -1.43, -1.39)
        front.box(layers["silver"], at - 0.19, at + 0.19, ROOF + height - 0.22,
                  ROOF + height - 0.06, -1.43, -1.39)
    curtain_wall(front, width, layers)
    models = street_shops(front, width, layers, collection)
    models.extend(ayaz_counter(front, layers, collection))
    for name, layer in layers.items():
        model = layer.build(collection)
        if model:
            model.name = f"V1_AnzarVilla_{name}"
            if name == "shell":
                model["osm_way"] = WAY_ID
            models.append(model)
    return models
