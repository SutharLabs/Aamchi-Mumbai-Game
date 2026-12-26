"""Author a representative low-rise heritage frontage beside Ranwar Square."""

import numpy as np

from L2_facades import Bucket, M, WEA
from hill113_frontage import wall_frame
from ranwar_timber_access import TimberPlacement, append_level_guard, tag_collision


WAY_ID = 792086721
WAY_IDS = frozenset({WAY_ID})
# Reviewed scene.json footprint, rotated to put the square-facing wall first.
FOOTPRINT = ((109.99, -142.94), (120.53, -142.57), (120.09, -132.13), (109.1, -132.74))
ROOF_RECTANGLE = ((109.1, -132.74), (120.09, -132.13), (120.67, -142.56), (109.68, -143.17))
EAVE = 3.40
ROOF_RISE = 1.90
ROOF_OVERHANG = 0.45
PORCH_DEPTH = -1.23


def perimeter():
    return [wall_frame(a, b) for a, b in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0]))]


def facade_mask(vertices_xz, heights):
    """Discard only the generic façade details belonging to this cottage."""
    center = vertices_xz.mean(axis=1)
    outline = np.asarray(FOOTPRINT)
    nearby = np.flatnonzero(
        np.all((center >= outline.min(axis=0) - 0.85) & (center <= outline.max(axis=0) + 0.85), axis=1)
        & (heights.min(axis=1) < EAVE + 0.35)
    )
    result = np.zeros(len(center), dtype=bool)
    for frame, length in perimeter():
        relative = center[nearby] - frame.o
        along, depth = relative @ frame.t, relative @ frame.n
        result[nearby[(along >= -0.055) & (along <= length + 0.055)
                      & (depth >= -0.10) & (depth <= 0.83)]] = True
    return result


def buckets():
    materials = {
        "plaster": M("ranwar_square_lime", (0.87, 0.71, 0.48), 0.89, **WEA),
        "recess": M("ranwar_square_recess", (0.66, 0.54, 0.38), 0.91, **WEA),
        "stone": M("ranwar_square_threshold", (0.54, 0.52, 0.45), 0.92, **WEA),
        "wood": M("ranwar_square_weathered_timber", (0.42, 0.28, 0.19), 0.80, tex="timber.jpg"),
        "paint": M("ranwar_square_patinated_wood", (0.44, 0.63, 0.56), 0.86, **WEA),
        "shadow": M("ranwar_square_deep_openings", (0.19, 0.22, 0.18), 0.80),
        "clay": M("ranwar_square_clay_eaves", (0.82, 0.61, 0.48), 0.85, tex="clay_tile.jpg"),
    }
    result = {key: Bucket(f"RanwarCottage_{key}", mat, 2.2) for key, mat in materials.items()}
    result["posts"] = Bucket("RanwarCottage_posts", materials["paint"], 2.2)
    result["rail_collision"] = Bucket("RanwarCottage_timber_guard_collision", materials["wood"])
    return result


def roof(mesh):
    corners = np.asarray(ROOF_RECTANGLE)
    center = corners.mean(axis=0)
    u = corners[1] - corners[0]
    v = corners[3] - corners[0]
    u = u * (0.5 + ROOF_OVERHANG / np.linalg.norm(u))
    v = v * (0.5 + ROOF_OVERHANG / np.linalg.norm(v))
    footprint = (center - u - v, center + u - v, center + u + v, center - u + v)
    e = [(x, -z, EAVE) for x, z in footprint]
    ridge = [(x, -z, EAVE + ROOF_RISE) for x, z in (center - u, center + u)]
    # Each roof slope gets straight UV courses parallel to the historic eave.
    width = 2 * np.linalg.norm(u) / mesh.uv
    rise = np.hypot(np.linalg.norm(v), ROOF_RISE) / mesh.uv
    coords = [(0, 0), (width, 0), (width, rise), (0, rise)]
    mesh.face([e[0], e[1], ridge[1], ridge[0]], (0, 0, 1), coords)
    mesh.face([e[3], e[2], ridge[1], ridge[0]], (0, 0, 1), coords)
    mesh.face([e[0], e[3], ridge[0]], (-u[0], u[1], 0))
    mesh.face([e[1], e[2], ridge[1]], (u[0], -u[1], 0))
    mesh.face(e, (0, 0, -1))


def shutter(frame, mats, center, width, low, high, depth):
    left, right = center - width * 0.5, center + width * 0.5
    frame.quad(mats["shadow"], left, right, low, high, depth + 0.004)
    for pole in (left, center, right):
        frame.box(mats["paint"], pole - 0.025, pole + 0.025, low, high, depth, depth + 0.035)
    for y in (low, high):
        frame.box(mats["wood"], left - 0.046, right + 0.046, y - 0.030, y + 0.030, depth, depth + 0.050)
    for y in np.arange(low + 0.095, high - 0.055, 0.084):
        frame.prism(mats["paint"], [(left + 0.033, y), (right - 0.033, y),
                                    (right - 0.033, y + 0.029), (left + 0.033, y + 0.029)],
                    depth + 0.018, depth + 0.034)


def porch(frame, length, mats):
    left, right = 1.24, length - 1.08
    # Recessed structure, with entry treads wholly inside the OSM lot.
    frame.quad(mats["recess"], left, right, 0.015, EAVE, PORCH_DEPTH)
    for start, end in ((0, left), (right, length)):
        frame.quad(mats["plaster"], start, end, 0.37, EAVE, 0)
        frame.quad(mats["stone"], start, end, 0.015, 0.37, 0)
    frame.box(mats["plaster"], left - 0.095, left, 0.015, EAVE, PORCH_DEPTH, -0.001, "LRT")
    frame.box(mats["plaster"], right, right + 0.095, 0.015, EAVE, PORCH_DEPTH, -0.001, "LRT")
    frame.box(mats["stone"], left, right, 0.015, 0.176, PORCH_DEPTH, -0.30)
    door = left + 3.04
    frame.box(mats["stone"], door - 0.76, door + 0.76, 0.015, 0.088, -0.31, -0.035)

    frame.box(mats["wood"], left, right, 2.85, 3.12, -0.34, -0.038)
    for post in (left + 0.08, door - 0.78, door + 0.78, right - 0.095):
        frame.box(mats["stone"], post - 0.10, post + 0.10, 0.08, 0.33, -0.323, -0.083)
        frame.box(mats["posts"], post - 0.066, post + 0.066, 0.33, 2.96, -0.30, -0.104)
        frame.box(mats["wood"], post - 0.081, post + 0.081, 2.74, 2.89, -0.31, -0.067)
    for start, end in ((left + 0.09, door - 0.78), (door + 0.78, right - 0.09)):
        x, y, _ = frame.p(start, 0.0, -0.178)
        placement = TimberPlacement((x, -y), tuple(frame.t), 0.176)
        append_level_guard(placement, end - start, {"frame": mats["wood"], "rail": mats["paint"]},
                           mats["rail_collision"], rail_height=0.744)
    for at in np.arange(left + 0.17, right, 0.39):
        frame.box(mats["wood"], at - 0.032, at + 0.032, 3.11, 3.34, -0.69, -0.018)

    frame.quad(mats["shadow"], door - 0.59, door + 0.59, 0.17, 2.54, PORCH_DEPTH + 0.037)
    frame.box(mats["wood"], door - 0.51, door + 0.51, 0.185, 2.16, PORCH_DEPTH + 0.04, PORCH_DEPTH + 0.079)
    for edge in (door - 0.57, door, door + 0.57):
        frame.box(mats["paint"], edge - 0.032, edge + 0.032, 0.18, 2.51, PORCH_DEPTH + 0.055, PORCH_DEPTH + 0.099)
    shutter(frame, mats, left + 1.10, 1.20, 0.97, 2.37, PORCH_DEPTH + 0.015)
    shutter(frame, mats, right - 1.49, 1.31, 0.96, 2.39, PORCH_DEPTH + 0.015)


def build(collection):
    """Replace the generic shell while preserving the mapped lot and gable scale."""
    mats = buckets()
    walls = perimeter()
    porch(*walls[0], mats)
    for i, (frame, length) in enumerate(walls[1:], start=1):
        frame.quad(mats["plaster"], 0.0, length, 0.31, EAVE, 0.0)
        frame.quad(mats["stone"], 0.0, length, 0.015, 0.31, 0.0)
        if i == 1:
            # This second wall is visible obliquely from the open square.
            frame.quad(mats["paint"], 0.025, length - 0.025, 2.93, 3.03, 0.001)
            shutter(frame, mats, 1.46, 0.96, 1.05, 2.38, 0.002)
            shutter(frame, mats, 4.56, 0.91, 1.06, 2.35, 0.002)
        else:
            shutter(frame, mats, length * 0.52, 0.87, 1.15, 2.3, 0.002)
    roof(mats["clay"])

    objects = []
    for part, bucket in mats.items():
        obj = bucket.build(collection)
        obj.name = f"V1_RanwarSquareCottage_{part}"
        if part == "rail_collision":
            tag_collision(obj)
        elif part in {"plaster", "recess", "stone", "clay", "posts"}:
            obj["osm_way"] = WAY_ID
        objects.append(obj)
    return objects
