"""Photo-led street elevations opposite the November 2024 Bazar Road camera.

The OSM shells retain their original footprints and blocking. The measurements
below describe visible facade proportions, with shallow trim for the tight lane.
"""

import json
import math
from pathlib import Path


BAKERY_WAY = 792086687
NOOR_WAY = 792086694
BAZAR_PHOTO_FRONTAGE_WAYS = {BAKERY_WAY, NOOR_WAY}

# All runs are oriented left-to-right when viewed from the street.
BAKERY_EDGE = ((140.73, -549.89), (140.74, -556.45))
NOOR_LANE_EDGE = ((145.55, -563.34), (144.97, -550.47))
NOOR_RETURN_EDGE = ((144.97, -550.47), (154.99, -550.02))
STOCK_PREFIXES = (
    "L2_window_glass_", "L2_frames_and_balconies_", "L2_sills_and_chajjas_",
    "L2_rolling_shutters_", "L2_shop_fascias_", "L2_grilles_and_railings_",
    "L2_facades_", "L2_doors_", "L2_closed_shop_shutters_",
)


def frontage_frame(scene, way, edge):
    from L2_facades import Frame

    building = next(row for row in scene["buildings"] if row["way"] == way)
    ring = [tuple(point) for point in building["fp"]]
    if not any(pair == edge or pair == edge[::-1] for pair in zip(ring, ring[1:] + ring[:1])):
        raise ValueError(f"Review the Bazar photo frontage for the updated wall on way {way}.")
    start, end = edge
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    frame = Frame(start, tangent, (-tangent[1], tangent[0]))
    return frame, length


def remove_bazar_stock_frontages(originals, scene):
    """Remove only the stock details superseded by the photographed elevations."""
    import numpy as np

    bakery, bakery_width = frontage_frame(scene, BAKERY_WAY, BAKERY_EDGE)
    lane, lane_width = frontage_frame(scene, NOOR_WAY, NOOR_LANE_EDGE)
    corner, _ = frontage_frame(scene, NOOR_WAY, NOOR_RETURN_EDGE)
    replacement_regions = (
        (bakery, 0.0, 4.94, 3.36),
        (lane, lane_width - 6.32, lane_width, 5.98),
        (corner, 0.0, 4.73, 5.98),
    )
    removed = 0
    for obj in originals:
        if obj.type != "MESH" or not obj.name.startswith(STOCK_PREFIXES):
            continue
        mesh = obj.data
        if not len(mesh.polygons) or not len(mesh.vertices):
            continue
        local = np.empty((len(mesh.vertices), 3), dtype=float)
        mesh.vertices.foreach_get("co", local.ravel())
        matrix = np.asarray(obj.matrix_world)
        world = local @ matrix[:3, :3].T + matrix[:3, 3]
        xz = world[:, :2] * (1.0, -1.0)
        if (xz[:, 0].max() < 138.0 or xz[:, 0].min() > 156.0
                or xz[:, 1].max() < -565.0 or xz[:, 1].min() > -548.0):
            continue
        targets = np.zeros(len(mesh.vertices), dtype=bool)
        for frame, left, right, top in replacement_regions:
            relative = xz - frame.o
            along, depth = relative @ frame.t, relative @ frame.n
            # The inherited bakery canopy spans the stock shop and stair door.
            # Remove its complete slab, then retain the stair door itself.
            if frame is bakery and obj.name.startswith("L2_sills_and_chajjas_"):
                targets |= ((along >= -0.03) & (along <= bakery_width + 0.03)
                            & (depth <= 1.03) & (depth >= -0.035)
                            & (world[:, 2] >= 3.19) & (world[:, 2] <= 3.36))
            targets |= ((along >= left - 0.025) & (along <= right + 0.025)
                        & (depth >= -0.035) & (depth <= 1.04)
                        & (world[:, 2] >= -0.045) & (world[:, 2] <= top))
        if not targets.any():
            continue
        polygon_ids = [
            polygon.index for polygon in mesh.polygons
            if all(targets[vertex] for vertex in polygon.vertices)
        ]
        if not polygon_ids:
            continue
        import bmesh

        if mesh.users > 1:
            obj.data = mesh.copy()
            mesh = obj.data
        editable = bmesh.new()
        editable.from_mesh(mesh)
        editable.faces.ensure_lookup_table()
        bmesh.ops.delete(editable, geom=[editable.faces[index] for index in polygon_ids], context="FACES")
        editable.to_mesh(mesh)
        editable.free()
        mesh.update()
        removed += len(polygon_ids)
    return removed


def _write_bakery_marathi(frame, ink):
    # Shaped from the pinned Noto Sans font with ranwar_east_retail_signs.bake.
    sign = json.loads(Path(__file__).with_name("bazar_bakery_lettering.json").read_text(encoding="utf-8"))
    outlines = sign["signs"]["bakery"]
    left, low, right, high = outlines["bounds"]
    scale = min(4.10 / (right - left), 0.23 / (high - low))
    points = [
        frame.p(2.44 + (x - (left + right) / 2) * scale, 2.82 + (y - low) * scale, 0.093)
        for x, y in outlines["vertices"]
    ]
    for face in outlines["faces"]:
        ink.face([points[index] for index in face], frame.nb)


def _build_bakery(frame, buckets):
    from bandra_studio import write_sign

    b = buckets
    for left, right in ((0.25, 2.95), (3.54, 4.70)):
        frame.quad(b["shadow"], left, right, 0.105, 2.44, 0.024)
        frame.box(b["wood"], left, left + 0.051, 0.08, 2.50, -0.02, 0.075)
        frame.box(b["wood"], right - 0.051, right, 0.08, 2.50, -0.02, 0.075)
    frame.box(b["wood"], 0.25, 2.25, 0.105, 0.89, -0.02, 0.066)
    frame.quad(b["glass"], 0.31, 2.18, 0.93, 1.25, 0.048)
    for height in (1.00, 1.12, 1.23):
        frame.box(b["wood"], 0.30, 2.20, height, height + 0.012, 0.027, 0.063)
    for height in (0.96, 1.08, 1.19):
        for batch in range(11):
            center = 0.40 + batch * 0.147
            frame.box(b["pastry"], center - 0.047, center + 0.047, height, height + 0.027, 0.047, 0.055)
    for slat in range(35):
        height = 0.12 + slat * 0.065
        frame.box(b["shutter"], 3.58, 4.66, height, height + 0.051, -0.02, 0.048 + 0.004 * (slat % 3))
    frame.box(b["wood"], 0.22, 4.74, 2.46, 3.095, -0.026, 0.082)
    frame.quad(b["ivory"], 0.25, 4.71, 2.49, 3.061, 0.088)
    write_sign(frame, b["navy"], "NATIONAL", 1.43, 2.55, 0.094, 2.14, 0.205)
    write_sign(frame, b["navy"], "BAKERY & CAFÉ", 3.61, 2.56, 0.094, 2.02, 0.145)
    _write_bakery_marathi(frame, b["red"])
    frame.box(b["wood"], 0.20, 4.76, 3.095, 3.139, -0.035, 0.13)

    # Small painted menu tiles echo the photographed display without photo decals.
    for col, left in enumerate((3.01, 3.26)):
        frame.quad(b["menu"], left, left + 0.226, 0.49, 2.39, 0.048)
        for row in range(7):
            low = 0.54 + row * 0.262
            frame.quad(b["ivory"], left + 0.022, left + 0.204, low, low + 0.225, 0.051)
            food = ("red", "pastry", "green")[(col + row) % 3]
            mid = left + 0.112
            coordinates = [frame.p(mid + 0.073 * math.cos(k * math.tau / 10),
                                   low + 0.127 + (0.071 - 0.008 * col) * math.sin(k * math.tau / 10),
                                   0.054) for k in range(10)]
            b[food].face(coordinates, frame.nb)
            frame.quad(b["navy"], left + 0.040, left + 0.180, low + 0.020, low + 0.035, 0.054)


def _build_noor(lane, width, corner, buckets):
    from L2_facades import jali

    b = buckets
    for frame, left, right, segments in (
        (lane, width - 6.23, width, 4),
        (corner, 0.0, 4.63, 3),
    ):
        frame.quad(b["shadow"], left, right, 3.22, 5.90, 0.024)
        frame.box(b["wood"], left, right, 3.13, 3.30, -0.035, 0.13)
        frame.box(b["wood"], left, right, 5.85, 5.995, -0.035, 0.16)
        frame.box(b["rust"], left, right, 5.68, 5.85, -0.032, 0.104)
        segment_width = (right - left) / segments
        for index in range(segments):
            start = left + index * segment_width
            stop = start + segment_width
            jali(frame, b["rust"], start + 0.028, stop - 0.028, 3.33, 5.68, 0.076,
                 pitch=0.156, bar=0.025)
            frame.box(b["rust"], start, start + 0.052, 3.30, 5.70, -0.022, 0.121)
            if index == segments - 1:
                frame.box(b["rust"], stop - 0.048, stop, 3.30, 5.70, -0.022, 0.121)
    # Close the outside corner between the two wall-mounted fascia runs.
    outward = tuple(a + b for a, b in zip(lane.nb, corner.nb, strict=True))
    for low, high, depth in ((3.13, 3.30, 0.13), (5.85, 5.995, 0.16)):
        base = [lane.p(width, low, 0.0), lane.p(width, low, depth), corner.p(0, low, depth)]
        top = [(x, y, high) for x, y, _ in base]
        b["wood"].face(base, (0.0, 0.0, -1.0))
        b["wood"].face(top, (0.0, 0.0, 1.0))
        b["wood"].face([base[1], base[2], top[2], top[1]], outward)
    left, right = width - 2.58, width - 0.64
    lane.quad(b["shadow"], left, right, 0.13, 2.57, 0.024)
    for position in (left, right - 0.070):
        lane.box(b["wood"], position, position + 0.070, 0.11, 3.10, -0.02, 0.096)
    lane.box(b["rust"], left, right, 0.12, 0.82, -0.02, 0.076)
    lane.box(b["wood"], left - 0.028, right + 0.028, 0.80, 0.88, -0.023, 0.105)
    lane.quad(b["glass"], left + 0.075, right - 0.075, 0.88, 1.32, 0.061)
    for height in (0.96, 1.13, 1.31):
        lane.box(b["rust"], left + 0.066, right - 0.066, height, height + 0.018, 0.022, 0.081)
    lane.box(b["wood"], left - 0.03, right + 0.03, 2.57, 3.11, -0.026, 0.092)
    lane.quad(b["green"], left + 0.034, right - 0.034, 2.63, 3.051, 0.097)
    for index in range(13):
        x = left + 0.08 + index * (right - left - 0.16) / 12
        low = 2.43 - 0.045 * math.sin(index * math.pi / 12)
        lane.box(b["pastry"], x - 0.031, x + 0.031, low, low + 0.077, 0.054, 0.076)
    corner.quad(b["shadow"], 0.66, 2.99, 0.69, 2.87, 0.024)
    jali(corner, b["rust"], 0.66, 2.99, 0.69, 2.87, 0.082, pitch=0.154, bar=0.026)
    for position in (0.66, 1.81, 2.945):
        corner.box(b["rust"], position, position + 0.046, 0.68, 2.87, -0.025, 0.098)
    corner.box(b["rust"], 0.66, 2.99, 0.66, 0.71, -0.025, 0.096)
    corner.box(b["wood"], 0.66, 2.99, 1.38, 1.428, 0.016, 0.101)


def build_bazar_frontages(collection, scene, all_roads):
    """Attach both documented frontages without moving their structural walls."""
    from L2_facades import Bucket, M, WEA

    bakery, _ = frontage_frame(scene, BAKERY_WAY, BAKERY_EDGE)
    lane, lane_width = frontage_frame(scene, NOOR_WAY, NOOR_LANE_EDGE)
    corner, _ = frontage_frame(scene, NOOR_WAY, NOOR_RETURN_EDGE)
    buckets = {
        "wood": Bucket("bazar_dark_frame", M("bazar_dark_frame", (0.261, 0.190, 0.141), 0.82, **WEA)),
        "rust": Bucket("bazar_rust_iron", M("bazar_rust_iron", (0.405, 0.274, 0.210), 0.72, metal=0.28)),
        "shadow": Bucket("bazar_opening_shadow", M("bazar_opening_shadow", (0.138, 0.110, 0.083), 0.94)),
        "glass": Bucket("bazar_display_glass", M("bazar_display_glass", (0.305, 0.277, 0.239), 0.31)),
        "shutter": Bucket("bazar_shutter", M("bazar_shutter", (0.446, 0.419, 0.371), 0.77, metal=0.20)),
        "ivory": Bucket("bazar_fascia_white", M("bazar_fascia_white", (0.96, 0.945, 0.9), 0.76)),
        "navy": Bucket("bazar_fascia_navy", M("bazar_fascia_navy", (0.118, 0.148, 0.366), 0.69)),
        "red": Bucket("bazar_fascia_red", M("bazar_fascia_red", (0.70, 0.155, 0.102), 0.73)),
        "green": Bucket("bazar_menu_green", M("bazar_menu_green", (0.72, 0.75, 0.508), 0.82)),
        "menu": Bucket("bazar_menu_yellow", M("bazar_menu_yellow", (0.854, 0.665, 0.190), 0.79)),
        "pastry": Bucket("bazar_food_display", M("bazar_food_display", (0.658, 0.382, 0.17), 0.87)),
    }
    _build_bakery(bakery, buckets)
    _build_noor(lane, lane_width, corner, buckets)
    # The nominal OSM radius crosses actual walls in this pinch point. Confirm
    # the fitted trim clears the mapped travel axis and caps all projections.
    points = [(x, -y) for bucket in buckets.values() for x, y, _ in bucket.v]
    if min(all_roads.batch_edge_distance(points)) < -1.50:
        raise ValueError("Review the mapped travel clearance for the Bazar photo frontages.")
    return [bucket.build(collection) for bucket in buckets.values() if bucket.f]
