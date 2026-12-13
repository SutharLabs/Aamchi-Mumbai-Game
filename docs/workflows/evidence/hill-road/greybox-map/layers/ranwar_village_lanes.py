"""Veronica Street pavement details aligned to the mapped Waroda approach.

The Universal Survey walk enters the named street at 05:18. Use its low
roadside seams, surface repairs and gutter as original geometry references.
The source scene supplies the road extent and the former bakery footprint.
"""

import math


ENTRY = (66.34, -76.42)
BAKERY_WAY = 1019698315
ROAD_Y = 0.04


def _clip(triangle, footprint):
    """Keep the part of a mapped road triangle inside a convex detail."""
    signed = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(footprint, (*footprint[1:], footprint[0])))
    hand = 1.0 if signed >= 0.0 else -1.0
    polygon = triangle
    for a, b in zip(footprint, (*footprint[1:], footprint[0])):
        distances = [hand * ((b[0] - a[0]) * (z - a[1]) - (b[1] - a[1]) * (x - a[0])) for x, z in polygon]
        retained = []
        for index, current in enumerate(polygon):
            previous = polygon[index - 1]
            before, after = distances[index - 1], distances[index]
            if (before >= 0.0) != (after >= 0.0):
                t = before / (before - after)
                retained.append(tuple(p + t * (q - p) for p, q in zip(previous, current)))
            if after >= 0.0:
                retained.append(current)
        if len(retained) < 3:
            return ()
        polygon = retained
    return polygon


def _road_detail(bucket, footprint, triangles, y):
    lo = (min(x for x, _ in footprint), min(z for _, z in footprint))
    hi = (max(x for x, _ in footprint), max(z for _, z in footprint))
    for triangle in triangles:
        if any(max(p[i] for p in triangle) < lo[i] or min(p[i] for p in triangle) > hi[i] for i in (0, 1)):
            continue
        polygon = _clip(triangle, footprint)
        for index in range(1, len(polygon) - 1):
            a, b, c = polygon[0], polygon[index], polygon[index + 1]
            signed = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(signed) > 0.000001:
                bucket.face([(x, -z, y) for x, z in (a, b, c)], (0.0, 0.0, 1.0))


def _coordinates(start, end, *, street_side=1.0):
    distance = math.dist(start, end)
    tx, tz = ((b - a) / distance for a, b in zip(start, end))
    nx, nz = -tz * street_side, tx * street_side

    def point(along, across):
        return (start[0] + tx * along + nx * across, start[1] + tz * along + nz * across)

    return point, distance


def _rectangle(point, start, end, inner, outer):
    return (point(start, inner), point(end, inner), point(end, outer), point(start, outer))


def _continuation_ribbon(path, half_width):
    """Meet successive surface bands along the same miter at each road bend."""
    tangents = [((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
                for a, b in zip(path, path[1:])]
    sides = [(-z, x) for x, z in tangents]
    crosses = []
    for index, (x, z) in enumerate(path):
        a = sides[max(0, index - 1)]
        b = sides[min(index, len(sides) - 1)]
        scale = half_width / (1.0 + a[0] * b[0] + a[1] * b[1])
        dx, dz = (a[0] + b[0]) * scale, (a[1] + b[1]) * scale
        crosses.append(((x - dx, z - dz), (x + dx, z + dz)))
    return [(left, next_left, next_right, right)
            for (left, right), (next_left, next_right) in zip(crosses, crosses[1:])]


def build(collection, scene):
    """Return surface-only meshes. The exporter keeps existing driving collision."""
    from L2_facades import Bucket, M

    street = next(line for line in scene["road_lines"]
                  if line["name"] == "Veronica Street" and math.dist(ENTRY, line["xz"][0]) < 0.08)
    bakery = next(record for record in scene["buildings"] if record["way"] == BAKERY_WAY)
    pavement = scene["roads"]["carriageway"]
    grey = Bucket("VillageLaneWeatheredGrey", M("village_lane_grey", (0.92, 0.91, 0.88), 0.92,
                  tex="rainwear_asphalt.jpg", normal="rainwear_asphalt_normal.png", normal_strength=0.30), uv=3.2)
    repairs = Bucket("VillageLaneRepairs", M("village_lane_repairs", (0.78, 0.79, 0.77), 0.95,
                     tex="rainwear_asphalt.jpg", normal="rainwear_asphalt_normal.png", normal_strength=0.30), uv=2.45)
    damp = Bucket("VillageLaneDampGutter", M("village_lane_gutter", (0.34, 0.36, 0.335), 0.84,
                  tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.34), uv=1.35)
    pale = Bucket("VillageLanePaleSeam", M("village_lane_pale_seam", (0.70, 0.70, 0.645), 0.94,
                  tex="concrete.jpg"), uv=1.35)
    steel = Bucket("VillageLaneDrainGrille", M("village_lane_drain", (0.32, 0.33, 0.325), 0.64, metal=0.25))

    point, _ = _coordinates(*street["xz"][:2])
    finish_path = [point(5.2, 0.0), *street["xz"][1:5]]
    for footprint in _continuation_ribbon(finish_path, 2.55):
        _road_detail(grey, footprint, pavement, ROAD_Y + 0.003)

    # Use restrained resurfacing cuts instead of a repeated road-wide pattern.
    for along, across, reach, width in ((7.2, -0.98, 0.82, 0.44), (13.7, 0.81, 1.13, 0.55),
                                       (21.1, -0.31, 0.94, 0.71), (26.0, 0.42, 1.16, 0.35)):
        footprint = (point(along, across), point(along + reach, across + 0.045),
                     point(along + reach - 0.10, across + width), point(along + 0.08, across + width + 0.065))
        _road_detail(repairs, footprint, pavement, ROAD_Y + 0.005)

    # The lowest frontage edge faces the street; the visible seam and grate
    # stay on that existing edge and are sampled against the mapped road.
    frontage = sorted(bakery["fp"], key=lambda p: p[1])[:2]
    start, end = sorted(frontage)
    point, length = _coordinates(start, end, street_side=-1.0)
    for lo, hi in ((0.55, 2.59), (3.10, 6.70), (7.30, length - 0.80)):
        _road_detail(damp, _rectangle(point, lo, hi, 0.10, 0.31), pavement, ROAD_Y + 0.005)
        _road_detail(pale, _rectangle(point, lo + 0.05, hi - 0.03, 0.29, 0.34), pavement, ROAD_Y + 0.007)
    _road_detail(damp, _rectangle(point, 2.60, 3.06, 0.11, 0.39), pavement, ROAD_Y + 0.005)
    for index in range(8):
        lo = 2.635 + index * 0.045
        _road_detail(steel, _rectangle(point, lo, lo + 0.012, 0.13, 0.36), pavement, ROAD_Y + 0.007)

    objects = []
    for bucket in (grey, repairs, damp, pale, steel):
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_{bucket.name}"
            obj["village_section"] = "ground"
            objects.append(obj)
    return objects
