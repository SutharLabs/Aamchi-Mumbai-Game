"""Fit reviewed stock frontage geometry to the mapped wall edges."""

import numpy as np


# Building way, frontage edge, adjacent street way. The map retains the
# building walls at their original positions and the road keeps its anchors.
FLUSH_HEADERS = (
    (255363737, 2, 1190952322),
    (544807237, 1, 31217233),
)
STOCK_HEADERS = ("L2_rolling_shutters_", "L2_shop_fascias_", "L2_sills_and_chajjas_")
HEADER_PROJECTION_M = 0.055


def frontage_edges(scene):
    buildings = {int(row["way"]): row for row in scene["buildings"]}
    for building, edge, street in FLUSH_HEADERS:
        ring = np.asarray(buildings[building]["fp"], dtype=float)
        center = ring.mean(axis=0)
        start, end = ring[edge], ring[(edge + 1) % len(ring)]
        direction = end - start
        width = np.linalg.norm(direction)
        tangent = direction / width
        outward = np.asarray((-tangent[1], tangent[0]))
        if np.dot(outward, center - start) > 0.0:
            outward = -outward
        yield building, street, start, tangent, outward, width


def compact_stock_headers(originals, scene):
    """Reduce projection while preserving frontage anchors, materials and profiles."""
    edges = list(frontage_edges(scene))
    moved = {building: 0 for building, *_ in edges}
    for obj in originals:
        if obj.type != "MESH" or not obj.name.startswith(STOCK_HEADERS):
            continue
        mesh = obj.data
        if not len(mesh.vertices):
            continue
        local = np.empty((len(mesh.vertices), 3), dtype=np.float64)
        mesh.vertices.foreach_get("co", local.ravel())
        matrix = np.asarray(obj.matrix_world)
        world = local @ matrix[:3, :3].T + matrix[:3, 3]
        xz = world[:, [0, 1]] * (1.0, -1.0)
        changed = False
        for building, _, start, tangent, outward, width in edges:
            relative = xz - start
            station, depth = relative @ tangent, relative @ outward
            lower_trim = (world[:, 2] >= 0.12) & (world[:, 2] <= 3.29)
            touches = lower_trim & (station >= -0.025) & (station <= width + 0.025) & (depth > 0) & (depth <= 1.14)
            if not np.any(touches):
                continue
            projection = float(depth[touches].max())
            if projection <= HEADER_PROJECTION_M + 0.0001:
                continue
            reduce_depth = depth[touches] * (HEADER_PROJECTION_M / projection - 1.0)
            world[touches, 0] += reduce_depth * outward[0]
            world[touches, 1] -= reduce_depth * outward[1]
            moved[building] += int(np.count_nonzero(touches))
            changed = True
        if changed:
            local = (world - matrix[:3, 3]) @ np.linalg.inv(matrix[:3, :3]).T
            mesh.vertices.foreach_set("co", local.ravel())
            mesh.update()
    return moved
