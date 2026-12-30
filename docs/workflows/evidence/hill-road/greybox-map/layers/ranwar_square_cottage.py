"""Fit the two-level square cottage to the November 2024 Veronica Street reference."""

import numpy as np

from L2_facades import Bucket, M, WEA
from hill113_frontage import wall_frame
from ranwar_timber_access import (TimberPlacement, append_flight, append_landing,
                                  append_level_guard_collision, tag_collision, timber_kit)


WAY_ID = 792086721
WAY_IDS = frozenset({WAY_ID})
# Reviewed scene.json footprint, rotated to put the square-facing wall first.
FOOTPRINT = ((109.99, -142.94), (120.53, -142.57), (120.09, -132.13), (109.1, -132.74))
ROOF_RECTANGLE = ((109.1, -132.74), (120.09, -132.13), (120.67, -142.56), (109.68, -143.17))
ORIGINAL_EAVE = 3.40
EAVE = 5.52
UPPER_FLOOR = 2.97
ROOF_RISE = 1.47
ROOF_OVERHANG = 0.45
PORCH_DEPTH = -1.56


def perimeter():
    return [wall_frame(a, b) for a, b in zip(FOOTPRINT, (*FOOTPRINT[1:], FOOTPRINT[0]))]


def facade_mask(vertices_xz, heights):
    """Discard only the generic faÃ§ade details belonging to this cottage."""
    center = vertices_xz.mean(axis=1)
    outline = np.asarray(FOOTPRINT)
    nearby = np.flatnonzero(
        np.all((center >= outline.min(axis=0) - 0.85) & (center <= outline.max(axis=0) + 0.85), axis=1)
        & (heights.min(axis=1) < ORIGINAL_EAVE + 0.35)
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
        "blue": M("ranwar_square_upper_door_blue", (0.17, 0.32, 0.50), 0.84, **WEA),
        "canopy": M("ranwar_square_corrugated_canopy", (0.48, 0.52, 0.51), 0.69, metal=0.38),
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
    right = length - 0.39
    # Keep the stair, upper landing and ground colonnade inside the mapped lot.
    frame.quad(mats["recess"], 0.0, right, 0.015, EAVE, PORCH_DEPTH)
    frame.quad(mats["plaster"], right, length, 0.31, EAVE, 0.0)
    frame.quad(mats["stone"], right, length, 0.015, 0.31, 0.0)
    for end in (0.0, right):
        frame.box(mats["plaster"], end, end + 0.09, 0.015, EAVE, PORCH_DEPTH, -0.002, "LRT")

    base = 0.055
    run_start = 0.88
    steps = 17
    stair = timber_kit().StairSpec(steps=steps, rise=(UPPER_FLOOR - base) / steps,
                                  going=0.266, clear_width=0.98)
    center = -0.76
    x, y, _ = frame.p(run_start, 0.0, center)
    approach = TimberPlacement((x, -y), tuple(frame.t), base)
    timber = {"frame": mats["wood"], "rail": mats["wood"], "tread": mats["wood"]}
    collision = mats["rail_collision"]
    append_flight(approach, stair, timber, collision)
    landing = approach.at(stair.run, 0.0, stair.total_rise)
    deck_right = right - 0.82
    landing_length = deck_right - run_start - stair.run
    append_landing(landing, 1.34, landing_length, timber, collision)
    deck_start = run_start + stair.run
    frame.box(mats["wood"], deck_start, deck_right, UPPER_FLOOR - 0.18, UPPER_FLOOR - 0.06, -1.5, -0.075)
    frame.box(mats["wood"], deck_start, deck_right, UPPER_FLOOR + 0.88, UPPER_FLOOR + 0.95, -0.15, -0.05)
    frame.box(mats["wood"], deck_start, deck_right, UPPER_FLOOR + 0.071, UPPER_FLOOR + 0.12, -0.15, -0.05)
    rail_x, rail_y, _ = frame.p(deck_start, 0.0, -0.10)
    rail = TimberPlacement((rail_x, -rail_y), tuple(frame.t), UPPER_FLOOR)
    append_level_guard_collision(rail, landing_length, 0.94, 0.09, collision)
    stair_edge = center + stair.clear_width / 2
    frame.box(mats["wood"], deck_start - 0.028, deck_start + 0.028,
              UPPER_FLOOR + 0.88, UPPER_FLOOR + 0.96, stair_edge, -0.08)
    frame.box(collision, deck_start - 0.021, deck_start + 0.021,
              UPPER_FLOOR, UPPER_FLOOR + 0.94, stair_edge, -0.08, "LR")

    balcony_lattice(frame, mats["wood"], deck_start, deck_right)
    frame.box(mats["wood"], deck_right - 0.05, deck_right + 0.03,
              UPPER_FLOOR + 0.07, UPPER_FLOOR + 0.95, -1.43, -0.08, "LRTB")
    frame.box(collision, deck_right - 0.026, deck_right + 0.018,
              UPPER_FLOOR, UPPER_FLOOR + 0.95, PORCH_DEPTH, -0.08, "LR")
    for at in (deck_start + 0.05, deck_start + 1.35, deck_right - 0.07):
        frame.box(mats["posts"], at - 0.064, at + 0.064, 0.155, UPPER_FLOOR - 0.12, -0.28, -0.14)
        frame.box(mats["wood"], at - 0.042, at + 0.042, UPPER_FLOOR, 5.11, -0.17, -0.076)
        frame.box(mats["stone"], at - 0.08, at + 0.08, 0.015, 0.16, -0.32, -0.11)

    door_left, door_right = deck_start + 0.17, deck_start + 1.10
    frame.box(mats["wood"], door_left - 0.07, door_right + 0.06, UPPER_FLOOR, 5.11,
              PORCH_DEPTH, PORCH_DEPTH + 0.052)
    frame.box(mats["blue"], door_left, door_right, UPPER_FLOOR + 0.08, 5.025,
              PORCH_DEPTH + 0.048, PORCH_DEPTH + 0.076)
    for center_a in (door_left + 0.19, door_right - 0.19):
        frame.box(mats["blue"], center_a - 0.15, center_a + 0.15, UPPER_FLOOR + 0.23, 4.86,
                  PORCH_DEPTH + 0.075, PORCH_DEPTH + 0.10)

    for at in (deck_start + 1.94, deck_right - 0.49):
        shutter(frame, mats, at, 0.92, UPPER_FLOOR + 0.87, 4.88, PORCH_DEPTH + 0.012)
    for at in (deck_start + 0.86, deck_start + 2.20):
        frame.box(mats["paint"], at - 0.59, at + 0.59, 0.14, 2.42, PORCH_DEPTH, PORCH_DEPTH + 0.048)
        frame.quad(mats["shadow"], at - 0.50, at + 0.50, 0.25, 2.30, PORCH_DEPTH + 0.051)
        for a in (at - 0.50, at, at + 0.50):
            frame.box(mats["paint"], a - 0.028, a + 0.028, 0.21, 2.33,
                      PORCH_DEPTH + 0.049, PORCH_DEPTH + 0.078)
    frame.box(mats["stone"], deck_start, right, 0.015, 0.12, PORCH_DEPTH, -0.13)
    balcony_canopy(frame, mats["canopy"], deck_start + 0.78, deck_right + 0.27)


def balcony_lattice(frame, wood, start, end):
    count = round((end - start) / 0.23)
    cell = (end - start) / count
    for i in range(count):
        a = start + i * cell
        lo, hi = UPPER_FLOOR + 0.12, UPPER_FLOOR + 0.88
        for rise, top, depth in ((lo, hi, -0.126), (hi, lo, -0.100)):
            frame.prism(wood, [(a, rise), (a + cell, top), (a + cell, top + 0.028), (a, rise + 0.028)],
                        depth, depth + 0.023)


def balcony_canopy(frame, mesh, start, end):
    count = round((end - start) / 0.23)
    step = (end - start) / count
    for i in range(count):
        a = start + i * step
        ribs = ((0.0, 0.0), (0.27, 0.026), (0.49, 0.042), (0.72, 0.026), (1.0, 0.0))
        for (u, h), (v, next_h) in zip(ribs, ribs[1:]):
            left, right = a + step * u, a + step * v
            mesh.face([frame.p(left, 5.22 + h, PORCH_DEPTH), frame.p(right, 5.22 + next_h, PORCH_DEPTH),
                       frame.p(right, 4.93 + next_h, -0.042), frame.p(left, 4.93 + h, -0.042)],
                      (0.0, 0.0, 1.0))
    frame.box(mesh, start, end, 4.896, 4.94, -0.073, -0.038)


def build(collection):
    """Retain the parcel outline and match the square-facing two-storey silhouette."""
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
        for a in (0.33, 0.67):
            shutter(frame, mats, length * a, 0.92, 3.82, 5.04, 0.002)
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
