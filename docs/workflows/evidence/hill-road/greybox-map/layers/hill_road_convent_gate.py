"""Street-facing Gate Five and the opposite St. Stanislaus sports entry."""

import math

import numpy as np


CONVENT_GATE = (-12.95, -442.04)
CONVENT_ALONG = (0.1492, 0.9888)
CONVENT_OUT = (0.9888, -0.1492)
# The authored roadway protects the carriageway and a 2.45 m shoulder.
SPORTS_ENTRY = (28.0, -492.10)
SPORTS_ALONG = (0.97321, 0.22968)
SPORTS_OUT = (0.22968, -0.97321)
SPORTS_GATE_LIMITS = (1.2, 6.1)
SOLID_FACES = "FKLRTB"


def _local(points, location, along, outward):
    xz = points[:, :, (0, 2)] - np.asarray(location)
    return xz @ np.column_stack((along, outward))


def stock_face_mask(points, style):
    """Retire only the ornate stock gate components under the photo-fitted gate."""
    if style not in {"mat_L2_iron", "mat_L2_wall_weathered_white", "mat_L2_wall_ochre"}:
        return np.zeros(len(points), dtype=bool)
    pos = _local(points, CONVENT_GATE, CONVENT_ALONG, CONVENT_OUT)
    along, depth = pos[:, :, 0], pos[:, :, 1]
    if style == "mat_L2_iron":
        return ((np.abs(along) < 2.58) & (np.abs(depth) < 0.65)).all(axis=1)
    return (((np.abs(along) < 2.62) & (np.abs(depth) < 0.68)).all(axis=1)
            & (points[:, :, 1].max(axis=1) > 1.82))


def _materials():
    from L2_facades import Bucket, M, WEA

    colors = {
        "plaster": (0.67, 0.53, 0.35),
        "shade": (0.54, 0.43, 0.29),
        "cap": (0.68, 0.57, 0.41),
        "gate": (0.68, 0.32, 0.065),
        "gate_edge": (0.45, 0.24, 0.09),
        "brick": (0.42, 0.16, 0.12),
        "brick_cap": (0.34, 0.13, 0.12),
        "screen": (0.36, 0.14, 0.10),
        "screen_light": (0.44, 0.19, 0.13),
        "iron": (0.19, 0.18, 0.15),
        "cream": (0.80, 0.76, 0.63),
        "paper": (0.57, 0.53, 0.43),
        "poster": (0.70, 0.55, 0.21),
        "yellow_wall": (0.60, 0.51, 0.20),
        "stone_light": (0.64, 0.53, 0.22),
        "stone_dark": (0.43, 0.36, 0.16),
        "mortar": (0.34, 0.30, 0.17),
        "moss": (0.29, 0.30, 0.16),
        "old_paint": (0.22, 0.25, 0.22),
        "court_screen": (0.64, 0.62, 0.54),
        "sports_gate": (0.27, 0.32, 0.25),
        "net": (0.28, 0.41, 0.29),
        "net_post": (0.16, 0.32, 0.22),
        "kiosk_wood": (0.29, 0.22, 0.16),
        "kiosk_roof": (0.29, 0.30, 0.27),
        "tarp": (0.15, 0.25, 0.37),
        "opening": (0.10, 0.105, 0.086),
        "paver": (0.49, 0.43, 0.33),
        "signal": (0.59, 0.15, 0.13),
    }
    return {name: Bucket("convent_gate_" + name, M("hill_convent_gate_" + name, color, 0.86, **WEA), uv=1.2)
            for name, color in colors.items()}


def _box(frame, part, a0, a1, y0, y1, d0, d1):
    frame.box(part, a0, a1, y0, y1, d0, d1, faces=SOLID_FACES)


def _bar(frame, part, a0, y0, a1, y1, width, d0, d1):
    length = math.hypot(a1 - a0, y1 - y0)
    h = (y0 - y1) * width / (2 * length)
    v = (a1 - a0) * width / (2 * length)
    frame.prism(part, ((a0 + h, y0 + v), (a1 + h, y1 + v),
                       (a1 - h, y1 - v), (a0 - h, y0 - v)), d0, d1)


def _poster(frame, parts, a, y, width, height, depth, index):
    body = parts["poster" if index % 3 == 0 else "paper"]
    frame.quad(body, a, a + width, y, y + height, depth)
    for line in range(3):
        strip = width * (0.76 if line < 2 else 0.47)
        top = y + height * (0.77 - 0.18 * line)
        frame.quad(parts["shade"], a + width * 0.12, a + width * 0.12 + strip,
                   top - height * 0.038, top, depth + 0.002)


def _convent_panel(frame, parts, a, b, index):
    frame.quad(parts["plaster"], a, b, 0.03, 1.79, 0.135)
    frame.quad(parts["shade"], a, b, 0.03, 0.64, 0.141)
    _box(frame, parts["cap"], a - 0.015, b + 0.015, 1.77, 1.875, -0.145, 0.185)
    _box(frame, parts["brick"], a + 0.026, a + 0.13, 0.02, 1.775, 0.132, 0.176)
    if a < -3.0:
        skin = parts["screen"] if index % 3 else parts["screen_light"]
        _box(frame, skin, a + 0.016, b - 0.012, 1.872, 2.58, 0.012, 0.062)
        _box(frame, parts["brick_cap"], a + 0.025, a + 0.066, 1.865, 2.61, -0.04, 0.077)
        for i in range(2):
            _poster(frame, parts, a + 0.36 + i * (b - a) * 0.32, 1.925 + 0.23 * ((index + i) % 2),
                    0.22 + 0.04 * ((index + i) % 3), 0.145 + 0.035 * (i % 2), 0.063, index + i)
    else:
        for height in (1.96, 2.47):
            _box(frame, parts["iron"], a, b, height, height + 0.03, 0.025, 0.052)
        for slat in np.arange(a + 0.09, b, 0.12):
            _box(frame, parts["iron"], slat, slat + 0.018, 1.86, 2.55, 0.029, 0.050)


def _convent_gate(frame, parts):
    from bandra_studio import write_sign

    stations = np.linspace(-31.76, -2.28, 13)
    for i, (a, b) in enumerate(zip(stations[:-1], stations[1:])):
        _convent_panel(frame, parts, a, b, i)
    _convent_panel(frame, parts, 2.28, 2.88, 12)
    for a0, a1 in ((-2.34, -1.70), (1.70, 2.34)):
        _box(frame, parts["brick"], a0, a1, 0.02, 2.35, -0.27, 0.25)
        _box(frame, parts["brick_cap"], a0 - 0.045, a1 + 0.045, 2.35, 2.50, -0.313, 0.313)
        _box(frame, parts["shade"], a0 - 0.028, a1 + 0.028, 0.016, 0.17, -0.28, 0.252)
        _poster(frame, parts, a0 + 0.08, 0.84, 0.22, 0.18, 0.253, 2)
    for a0, a1 in ((-1.70, 0.61), (0.66, 1.70)):
        _box(frame, parts["gate"], a0, a1, 0.101, 1.53, 0.003, 0.055)
        for height in (0.105, 1.49, 2.005):
            _box(frame, parts["gate_edge"], a0, a1, height, height + 0.042, -0.01, 0.083)
        for x in np.arange(a0 + 0.054, a1, 0.108):
            _bar(frame, parts["gate_edge"], x, 1.52, min(a1, x + 0.051), 2.006, 0.019, 0.018, 0.046)
        for x in (a0 + 0.025, a1 - 0.052):
            _box(frame, parts["gate_edge"], x, x + 0.026, 0.107, 2.04, -0.012, 0.084)
    _box(frame, parts["iron"], -1.20, 0.27, 1.13, 1.39, 0.055, 0.073)
    write_sign(frame, parts["cream"], "GATE NO 5", -0.465, 1.184, 0.075, 1.29, 0.131)
    for a in (1.97, 3.6):
        _box(frame, parts["iron"], a, a + 0.042, 1.825, 3.24, 0.0, 0.050)
    _box(frame, parts["iron"], 1.83, 3.80, 2.54, 3.21, 0.050, 0.073)
    frame.quad(parts["cream"], 1.86, 3.77, 2.568, 3.184, 0.077)
    write_sign(frame, parts["iron"], "ST. JOSEPH'S CONVENT", 2.815, 2.991, 0.079, 1.80, 0.124)
    write_sign(frame, parts["shade"], "EST. 1863", 2.815, 2.84, 0.080, 1.38, 0.102)
    write_sign(frame, parts["brick"], "THE DAUGHTERS OF THE CROSS", 2.815, 2.658, 0.080, 1.81, 0.085)


def _rubble(frame, parts, a, b, depth, seed):
    random = np.random.default_rng(seed)
    frame.quad(parts["mortar"], a, b, 0.48, 1.51, depth + 0.001)
    for row, offset in enumerate((0.0, 0.11, 0.02, 0.13, 0.03)):
        x = a + 0.05 + offset
        while x < b - 0.13:
            width = min(float(random.uniform(0.14, 0.31)), b - x - 0.028)
            y = 0.52 + row * 0.19 + float(random.uniform(-0.015, 0.015))
            height = float(random.uniform(0.122, 0.175))
            polygon = [(x, y + height * 0.31), (x + width * 0.31, y),
                       (x + width * 0.87, y + height * 0.12), (x + width, y + height * 0.66),
                       (x + width * 0.59, y + height), (x + width * 0.12, y + height * 0.77)]
            tone = parts[("stone_light", "yellow_wall", "stone_dark")[int(random.integers(0, 3))]]
            tone.face([frame.p(side, level, depth + 0.005) for side, level in polygon], frame.nb)
            x += width + float(random.uniform(0.024, 0.047))


def _stained_plaster(frame, parts, a, b, depth, index):
    frame.quad(parts["yellow_wall"], a, b, 0.48, 1.51, depth + 0.002)
    for i, x in enumerate(np.arange(a + 0.09, b - 0.24, 0.39)):
        high = 0.69 + 0.45 * ((i * 3 + index * 2) % 7) / 6
        shape = ((x, 0.41), (x + 0.05, high - 0.13), (x + 0.16, high),
                 (x + 0.20, high - 0.32), (x + 0.34, 0.43))
        parts["old_paint"].face([frame.p(u, v, depth + 0.004) for u, v in shape], frame.nb)
        stain_x = min(b - 0.05, x + 0.26)
        frame.quad(parts["moss"], stain_x - 0.021, stain_x + 0.019,
                   1.37 - 0.20 * ((index + i) % 4), 1.52, depth + 0.003)


def _sports_wall(frame, parts, solids, a0, a1, depth, rubble):
    stations = np.linspace(a0, a1, round((a1 - a0) / 2.1) + 1)
    for index, (a, b) in enumerate(zip(stations[:-1], stations[1:])):
        _box(frame, parts["shade"], a, b, 0.01, 1.53, depth - 0.26, depth)
        _box(frame, parts["cap"], a, b, 1.525, 1.595, depth - 0.30, depth + 0.026)
        _box(frame, solids, a, b, 0.014, 1.595, depth - 0.27, depth)
        if rubble:
            _rubble(frame, parts, a + 0.013, b - 0.012, depth, 2000 + round(100 * a0) + index)
        else:
            _stained_plaster(frame, parts, a + 0.013, b - 0.012, depth, index)


def _wall_ends(frame, parts, solids):
    # The west end returns into the compound at the adjacent pink building.
    _box(frame, parts["shade"], -12.52, -12.24, 0.01, 1.55, -3.9, 0.17)
    _box(frame, parts["cap"], -12.56, -12.20, 1.55, 1.62, -3.92, 0.20)
    _box(frame, solids, -12.52, -12.24, 0.01, 1.62, -3.9, 0.17)
    # Step down into the older court wall; its long stock triangles remain intact.
    for a, height in ((18.1, 1.59), (18.85, 1.35), (19.6, 1.06), (20.35, 0.79)):
        _box(frame, parts["yellow_wall"], a, a + 0.75, 0.02, height, 0.25, 0.63)
        _box(frame, parts["cap"], a, a + 0.75, height, height + 0.055, 0.21, 0.66)
        _box(frame, solids, a, a + 0.75, 0.01, height + 0.05, 0.25, 0.63)


def _sports_mesh(frame, parts, a0, a1, depth, low, high, step):
    for a in np.arange(a0, a1 + 0.03, step * 2):
        _box(frame, parts["net_post"], a - 0.024, a + 0.024, low - 0.05, high + 0.033,
             depth - 0.023, depth + 0.023)
    for y in (low, (low + high) / 2, high):
        _box(frame, parts["net_post"], a0, a1, y - 0.011, y + 0.011, depth - 0.012, depth + 0.012)
    for y in np.arange(low + step, high - 0.02, step):
        _bar(frame, parts["net"], a0, y, a1, y, 0.013, depth - 0.001, depth + 0.004)
    for a in np.arange(a0 + step, a1 - 0.02, step):
        _bar(frame, parts["net"], a, low, a, high, 0.012, depth - 0.001, depth + 0.004)


def _sports_gate(frame, parts, solids):
    start, end = SPORTS_GATE_LIMITS
    for a0, a1 in ((start + 0.057, 3.235), (4.175, end - 0.057)):
        panel = parts["sports_gate"]
        for y in (0.151, 1.08, 2.00):
            _box(frame, panel, a0, a1, y, y + 0.038, 0.014, 0.062)
        for a in np.arange(a0, a1 + 0.002, 0.092):
            _box(frame, panel, a, a + 0.019, 0.147, 2.05, 0.021, 0.052)
        _box(frame, solids, a0, a1, 0.147, 2.05, 0.018, 0.057)
    for a in (start, end):
        _box(frame, parts["kiosk_wood"], a - 0.039, a + 0.041, 0.014, 3.67, -0.034, 0.054)
        _box(frame, solids, a - 0.042, a + 0.044, 0.014, 2.3, -0.035, 0.056)
    for depth in (-1.84, -1.39, -0.94, -0.49, -0.044):
        _box(frame, parts["kiosk_wood"], start - 0.18, end + 0.19, 3.39, 3.45, depth - 0.03, depth + 0.03)
    for a in np.arange(start - 0.08, end + 0.18, 0.35):
        _box(frame, parts["kiosk_wood"], a, a + 0.042, 3.443, 3.497, -1.86, -0.006)
    for i in range(6):
        a = start - 0.14 + i * 0.86
        _box(frame, parts["tarp"], a, a + 0.85, 3.486 + 0.018 * (i % 2), 3.541 + 0.014 * (i % 2),
             -2.02 + 0.08 * (i % 3), 0.045 - 0.10 * (i % 3))
    for a in (start - 0.09, end + 0.08):
        _bar(frame, parts["kiosk_wood"], a, 2.91, a + (0.38 if a < start else -0.38), 3.43,
             0.055, -0.003, 0.044)


def _kiosk(frame, parts, solids, a, b, rear, front, *, office):
    from bandra_studio import write_sign

    _box(frame, parts["paver"], a - 0.1, b + 0.11, 0.015, 0.095, rear - 0.1, front + 0.09)
    _box(frame, parts["kiosk_wood"], a, b, 0.094, 2.12, rear, rear + 0.065)
    for left, right in ((a, a + 0.15), (b - 0.27, b)):
        _box(frame, parts["shade"], left, right, 0.094, 2.13, rear, front)
    _box(frame, parts["plaster"], a + 0.09, b - 0.15, 0.094, 0.96, front - 0.11, front)
    _box(frame, parts["opening"], a + 0.16, b - 0.26, 0.963, 1.83, front - 0.145, front - 0.136)
    _box(frame, parts["kiosk_wood"], a, b, 1.83, 2.117, front - 0.14, front)
    _box(frame, solids, a, b, 0.01, 2.117, rear, front)
    for x in np.arange(a - 0.09, b + 0.075, 0.13):
        _box(frame, parts["kiosk_roof"], x, x + 0.129, 2.117, 2.176, rear - 0.12, front + 0.16)
    _box(frame, parts["tarp"], a - 0.05, a + 0.50, 2.171, 2.208, rear - 0.15, front + 0.11)
    if office:
        frame.quad(parts["tarp"], a + 0.32, b - 0.40, 1.864, 2.095, front + 0.009)
        write_sign(frame, parts["cream"], "OFFICE", (a + b) / 2, 1.908, front + 0.011, 1.13, 0.134)
    else:
        for x in (a + 0.22, a + 0.47, b - 0.36):
            _box(frame, parts["kiosk_wood"], x, x + 0.035, 0.95, 1.86, front - 0.045, front + 0.048)
        for i, x in enumerate(np.arange(a + 0.25, b - 0.20, 0.29)):
            _poster(frame, parts, x, 1.35 + 0.17 * (i % 2), 0.20, 0.32, front + 0.014, i)
        for i in range(8):
            x = a + 0.1 + 0.33 * i
            _box(frame, parts["kiosk_wood"], x, x + 0.036, 2.134, 2.203, rear - 0.13, front + 0.25)
    for i in range(3):
        _poster(frame, parts, a + 0.19 + 0.11 * i, 0.35 + 0.08 * (i % 2), 0.105, 0.174, front + 0.004, i)


def build(collection, scene, keep_out):
    """Build the two reference-fitted edges over the surveyed district layout."""
    from L2_facades import Bucket, Frame
    from ranwar_v1_trees import plant_tree

    parts = _materials()
    solids = Bucket("convent_gate_solids", parts["iron"].mat)
    convent = Frame(CONVENT_GATE, CONVENT_ALONG, CONVENT_OUT)
    _convent_gate(convent, parts)
    sports = Frame(SPORTS_ENTRY, SPORTS_ALONG, SPORTS_OUT)
    _sports_wall(sports, parts, solids, -12.44, SPORTS_GATE_LIMITS[0] - 0.04, 0.17, rubble=True)
    _sports_wall(sports, parts, solids, SPORTS_GATE_LIMITS[1] + 0.04, 18.1, 0.57, rubble=False)
    _wall_ends(sports, parts, solids)
    _box(sports, parts["kiosk_wood"], 6.12, 6.34, 0.02, 1.595, -0.07, 0.57)
    _box(sports, solids, 6.12, 6.34, 0.02, 1.595, -0.07, 0.57)
    _sports_gate(sports, parts, solids)
    _sports_mesh(sports, parts, -12.30, SPORTS_GATE_LIMITS[0] - 0.039, -0.10, 1.60, 3.11, 0.28)
    _sports_mesh(sports, parts, SPORTS_GATE_LIMITS[1] + 0.039, 18.03, 0.25, 1.60, 3.10, 0.28)
    _sports_mesh(sports, parts, 6.45, 19.1, -1.88, 1.16, 5.80, 0.32)
    for i, (a, b) in enumerate(((6.35, 8.53), (8.57, 10.52), (10.61, 12.68))):
        screen_edge = 2.99 + 0.04 * (i % 2)
        _box(sports, parts["court_screen"], a, b, 1.66, screen_edge, 0.224, 0.239)
        _bar(sports, parts["net_post"], a, 1.61, b - 0.15, screen_edge + 0.12, 0.046, 0.255, 0.285)
    _kiosk(sports, parts, solids, -0.51, 2.83, -4.32, -1.35, office=True)
    _kiosk(sports, parts, solids, 12.62, 15.49, -0.90, 0.70, office=False)

    for i, (a, depth, style, height, spread, turn, root) in enumerate((
        (-2.3, -0.62, "mature", 10.1, 5.05, 3.31, 0.34),
        (10.97, -0.62, "spreading", 8.3, 4.10, 0.71, 0.24),
        (19.8, -1.90, "upright", 8.7, 3.40, 2.11, 0.21),
    )):
        x, y, _ = sports.p(a, 0, depth)
        tree = plant_tree(collection, f"V1_tree_StPetersGate_{i + 1}", (x, -y), style, height, spread, turn, 0.047)
        tree["bandra_section"] = "vegetation"
        yield tree
        _box(sports, solids, a - root, a + root, 0.013, 2.2, depth - root, depth + root)

    # The apron joins the existing 0.15 m sidewalk across the protected shoulder.
    # Keep the pavement surface below that sidewalk and outside the carriageway.
    apron = Bucket("sports_entry_apron", parts["paver"].mat, uv=1.2)
    apron_collision = Bucket("sports_entry_apron_collision", parts["paver"].mat)
    a0, a1 = SPORTS_GATE_LIMITS
    for bucket in (apron, apron_collision):
        _box(sports, bucket, a0 - 0.20, a1 + 0.12, -0.035, 0.145, -2.08, 1.49)
        _box(sports, bucket, 2.84, 6.21, -0.035, 0.145, -6.52, -2.08)

    for name, bucket in (*parts.items(), ("collision", solids)):
        if not bucket.v:
            continue
        points = np.asarray(bucket.v)
        street = np.column_stack((points[:, 0], -points[:, 1]))
        if keep_out.mask(street).any():
            raise ValueError(f"Hill Road convent or sports fixture {name} overlaps a protected route.")
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if name == "collision" else "architecture"
        obj["bandra_collision"] = name == "collision"
        yield obj
    for bucket, collidable in ((apron, False), (apron_collision, True)):
        points = np.asarray(bucket.v)
        street = np.column_stack((points[:, 0], -points[:, 1]))
        road = keep_out.path_names.index("St Peter's Road")
        centerline, _ = keep_out.paths[road]
        carriageway = keep_out.path_half_widths[road]
        if keep_out.mask(street, include_route=False).any() or any(
            keep_out.segment_mask(street, np.asarray(a), np.asarray(b), carriageway).size
            for a, b in zip(centerline, centerline[1:])
        ):
            raise ValueError("The sports entry apron overlaps the St Peter's Road carriageway or a protected shop.")
        obj = bucket.build(collection)
        obj["bandra_section"] = "collision" if collidable else "architecture"
        obj["bandra_collision"] = collidable
        yield obj
