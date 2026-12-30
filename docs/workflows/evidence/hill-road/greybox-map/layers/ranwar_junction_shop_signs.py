"""Site-fitted frontages around the Chapel Road and Bazar Road junction."""

import math


JEFF_WAY = 636625088
JEFF_EDGE = ((159.03, -479.29), (161.93, -470.41))
JUNCTION_REPLACEMENT_WAYS = {JEFF_WAY}
SANZ_WAY = 792086691
SANZ_EDGE = ((156.10, -480.25), (155.19, -484.70))
JUNCTION = (155.78, -476.95)
JEFF_RING = (JEFF_EDGE[0], JEFF_EDGE[1], (170.41, -473.18), (167.5, -482.06))
JEFF_EAVE = 6.02
JEFF_RIDGE = 6.73


def street_frame(building, edge, street):
    from L2_facades import Frame

    if any(list(point) not in building["fp"] for point in edge):
        raise ValueError(f"Review storefront placement after changing Bazar Road parcel {building['way']}.")
    start, end = edge
    length = math.dist(start, end)
    direction = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    normal = (-direction[1], direction[0])
    mid = tuple((a + b) * 0.5 for a, b in zip(start, end, strict=True))
    if sum((p - m) * n for p, m, n in zip(street, mid, normal, strict=True)) < 0:
        normal = tuple(-n for n in normal)
    # Frame's horizontal axis must preserve the lettering direction.
    if normal != (-direction[1], direction[0]):
        start = end
        direction = tuple(-d for d in direction)
    return Frame(start, direction, normal), length


def junction_shop_facade_mask(vertices_xz, heights):
    """Identify previous window and awning faces on the updated parcel edges."""
    import numpy as np

    centers = vertices_xz.mean(axis=1)
    masked = np.zeros(len(centers), dtype=bool)
    for edges, depth, floor in (
        (tuple(zip(JEFF_RING, JEFF_RING[1:] + JEFF_RING[:1], strict=True)), 0.94, 0.0),
        ((SANZ_EDGE,), 0.46, 2.36),
    ):
        # A tall ground-floor door can reach the fascia line with its top edge.
        band_height = heights.mean(axis=1) if floor > 0 else heights.max(axis=1)
        for start, end in edges:
            bounds = np.asarray((start, end))
            nearby = np.flatnonzero(
                np.all((centers >= bounds.min(axis=0) - depth)
                       & (centers <= bounds.max(axis=0) + depth), axis=1)
                & (band_height >= floor)
                & (heights.min(axis=1) <= JEFF_RIDGE)
            )
            length = math.dist(start, end)
            tangent = (bounds[1] - bounds[0]) / length
            normal = np.asarray((-tangent[1], tangent[0]))
            delta = centers[nearby] - bounds[0]
            along, outward = delta @ tangent, delta @ normal
            masked[nearby[(along >= -0.12) & (along <= length + 0.12)
                          & (outward >= -0.23) & (outward <= depth)]] = True
    return masked


def _street_materials():
    from L2_facades import Bucket, M, WEA

    palette = (
        ("wall", (0.73, 0.70, 0.58), 0.89, WEA),
        ("sage", (0.45, 0.50, 0.39), 0.85, WEA),
        ("timber", (0.29, 0.18, 0.123), 0.87, WEA),
        ("glass", (0.28, 0.37, 0.38), 0.32, {}),
        ("trim", (0.78, 0.77, 0.66), 0.78, WEA),
        ("stone", (0.57, 0.54, 0.46), 0.91, WEA),
        ("roof", (0.225, 0.23, 0.19), 0.92, WEA),
        ("roof_edge", (0.37, 0.32, 0.25), 0.89, WEA),
        ("shutter", (0.265, 0.275, 0.263), 0.79, {"metal": 0.25}),
        ("shutter_ridge", (0.325, 0.33, 0.315), 0.79, {"metal": 0.25}),
        ("awning", (0.425, 0.39, 0.305), 0.85, WEA),
        ("navy", (0.109, 0.16, 0.32), 0.76, WEA),
        ("blue", (0.20, 0.31, 0.48), 0.78, WEA),
        ("amber", (0.82, 0.40, 0.16), 0.76, {}),
        ("ink", (0.9, 0.85, 0.69), 0.69, {}),
        ("dark_ink", (0.26, 0.18, 0.11), 0.75, {}),
    )
    materials = {}
    for name, color, roughness, finish in palette:
        material = M(f"chapel_market_{name}", color, roughness, **finish)
        materials[name] = Bucket(f"V1_ChapelJunction_{name}", material)
    return materials


def _gable_roof(frame, width, back, back_width, materials):
    """Use the footprint corners for a continuous eave and shallow ridge."""
    p0 = frame.p(-0.05, JEFF_EAVE, 0.24)
    p1 = frame.p(width + 0.05, JEFF_EAVE, 0.24)
    p2 = back.p(-0.05, JEFF_EAVE, 0.14)
    p3 = back.p(back_width + 0.05, JEFF_EAVE, 0.14)
    ridge_a = ((p0[0] + p3[0]) * 0.5, (p0[1] + p3[1]) * 0.5, JEFF_RIDGE)
    ridge_b = ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5, JEFF_RIDGE)
    up = (0.0, 0.0, 1.0)
    roof = materials["roof"]
    roof.face([p0, p1, ridge_b, ridge_a], up)
    roof.face([p2, p3, ridge_a, ridge_b], up)
    left_normal = (-frame.tb[0], -frame.tb[1], 0.0)
    roof.face([p0, p3, ridge_a], left_normal)
    roof.face([p1, p2, ridge_b], frame.tb)
    frame.box(materials["roof_edge"], -0.05, width + 0.05, JEFF_EAVE - 0.14, JEFF_EAVE + 0.04, 0.03, 0.245)
    # Sparse raised weathered ribs give the low tile edge readable highlights.
    for i in range(math.ceil(width / 0.17)):
        start = i * width / math.ceil(width / 0.17)
        f = start / width
        left = tuple(a + (b - a) * f for a, b in zip(p0, p1, strict=True))
        right = tuple(a + (b - a) * f for a, b in zip(ridge_a, ridge_b, strict=True))
        roof.face([(left[0], left[1], left[2] + 0.018),
                   (right[0], right[1], right[2] + 0.018),
                   (right[0] + frame.tb[0] * 0.025, right[1] + frame.tb[1] * 0.025, right[2] + 0.009),
                   (left[0] + frame.tb[0] * 0.025, left[1] + frame.tb[1] * 0.025, left[2] + 0.009)], up)


def _upper_veranda(front, width, buckets):
    from L2_facades import jali

    sage, timber = buckets["sage"], buckets["timber"]
    front.box(sage, 0.025, width - 0.025, 3.12, 3.45, -0.07, 0.15)
    front.quad(buckets["glass"], 0.145, width - 0.145, 4.14, 5.69, -0.035)
    front.box(sage, 0.05, width - 0.05, 5.68, 5.99, -0.062, 0.151)
    front.box(sage, 0.04, width - 0.04, 3.43, 4.21, -0.05, 0.018)
    front.box(buckets["trim"], 0.03, width - 0.03, 4.18, 4.26, -0.025, 0.147)
    bays = 12
    for index in range(bays + 1):
        x = 0.13 + index * (width - 0.26) / bays
        frame_width = 0.037 if index % 3 else 0.073
        front.box(timber, x - frame_width, x + frame_width, 4.20, 5.73, -0.062, 0.103)
        if index < bays:
            finish = x + (width - 0.26) / bays - 0.035
            jali(front, buckets["trim"], x + 0.034, finish, 3.49, 4.185, 0.073, pitch=0.34, bar=0.031)
    for height in (4.25, 5.62):
        front.box(timber, 0.085, width - 0.085, height, height + 0.069, -0.043, 0.114)
    # Original scalloped timber edge under the shallow roof projection.
    for panel in range(math.ceil(width / 0.25)):
        start = panel * width / math.ceil(width / 0.25)
        stop = (panel + 1) * width / math.ceil(width / 0.25)
        center = (start + stop) * 0.5
        front.prism(buckets["trim"], ((start, 5.95), (stop, 5.95), (stop, 5.87),
                                     (center, 5.785), (start, 5.87)), 0.115, 0.188)


def _ground_shops(front, width, buckets):
    from bandra_studio import write_sign

    left, right = 0.30, 2.45
    fascia = buckets["trim"]
    front.box(buckets["timber"], left - 0.025, right + 0.025, 2.42, 2.93, -0.018, 0.112)
    front.quad(fascia, left, right, 2.45, 2.90, 0.115)
    write_sign(front, buckets["dark_ink"], "JEFF CATERERS", (left + right) / 2, 2.62, 0.119, 1.87, 0.245)
    front.quad(buckets["glass"], 0.37, 2.34, 0.64, 2.40, 0.025)
    for x in (0.36, 1.35, 2.30):
        front.box(fascia, x, x + 0.048, 0.53, 2.39, -0.033, 0.083)
    front.box(fascia, 0.36, 2.38, 0.63, 0.70, -0.05, 0.087)
    front.box(buckets["stone"], 0.26, 2.43, 0.0, 0.55, -0.025, 0.047)
    # Thin trapezoid-sided canopy on the smaller neighbouring shop.
    front.prism(buckets["awning"], ((0.10, 2.97), (2.55, 2.97), (2.55, 3.018), (0.10, 3.018)),
                -0.01, 0.27)
    for x in (0.19, 2.44):
        front.box(buckets["timber"], x, x + 0.038, 2.74, 3.014, 0.14, 0.22)

    # The approved road cut reaches the raw face at 5.24 m. At the
    # fascia's projection it reaches 4.78 m, so the complete sign stays
    # on the retained wall rather than being sliced across its lettering.
    sign_left, sign_right = 2.55, 4.70
    center = (sign_left + sign_right) * 0.5
    front.box(buckets["navy"], sign_left, sign_right, 2.45, 3.086, -0.034, 0.153)
    front.box(buckets["blue"], sign_left - 0.04, sign_right + 0.018, 3.085, 3.187, -0.062, 0.183)
    front.prism(buckets["amber"], ((2.80, 2.879), (4.44, 2.879), (center, 3.057)), 0.155, 0.159)
    write_sign(front, buckets["ink"], "SAFE", center, 2.773, 0.164, 1.82, 0.280)
    front.quad(buckets["trim"], 2.72, 4.52, 2.491, 2.644, 0.159)
    write_sign(front, buckets["navy"], "CATERERS", center, 2.527, 0.165, 1.70, 0.107)

    open_left, open_right = 2.65, 3.52
    front.quad(buckets["glass"], open_left, open_right, 0.57, 2.388, 0.026)
    front.box(buckets["sage"], open_left, open_right, 0.37, 0.611, -0.041, 0.069)
    for x in (open_left, open_right - 0.047):
        front.box(buckets["sage"], x, x + 0.047, 0.38, 2.402, -0.034, 0.075)
    for low, high in ((3.59, 4.63), (7.57, width - 0.165)):
        front.quad(buckets["shutter"], low, high, 0.16, 2.40, 0.033)
        for level in range(29):
            y = 0.23 + 0.073 * level
            front.quad(buckets["shutter_ridge"], low + 0.008, high - 0.008, y, y + 0.013, 0.035)
        for x in (low, high - 0.036):
            front.box(buckets["timber"], x, x + 0.036, 0.14, 2.412, -0.027, 0.069)
    for x in (2.46, 4.64, 6.24, 7.51, width - 0.16):
        front.box(buckets["stone"], x, x + 0.105, 0.09, 2.46, -0.04, 0.071)
    front.box(buckets["stone"], 0.0, width, 0.01, 0.155, -0.149, 0.069)


def _entry_wall(frame, length, center, buckets):
    """Retain a solid shell and a shallow visible threshold at the existing entry."""
    low, high = center - 0.55, center + 0.55
    wall = buckets["wall"]
    frame.quad(wall, 0.0, low, 0.0, 3.16, 0.0)
    frame.quad(wall, high, length, 0.0, 3.16, 0.0)
    frame.quad(wall, low, high, 2.38, 3.16, 0.0)
    frame.quad(wall, low, high, 0.0, 2.38, -0.47)
    frame.box(wall, low - 0.06, low, 0.07, 2.38, -0.47, 0.0, faces="R")
    frame.box(wall, high, high + 0.06, 0.07, 2.38, -0.47, 0.0, faces="L")
    frame.box(buckets["stone"], low, high, 0.0, 0.125, -0.47, 0.035)
    frame.quad(buckets["glass"], low + 0.065, high - 0.065, 0.20, 2.30, -0.450)
    for x in (low, high - 0.050):
        frame.box(buckets["timber"], x, x + 0.050, 0.128, 2.403, -0.454, 0.027)


def _add_market_building(collection, building):
    front, width = street_frame(building, JEFF_EDGE, JUNCTION)
    if abs(width - 9.34) > 0.10 or set(map(tuple, building["fp"])) != set(JEFF_RING):
        raise ValueError("Review the Chapel Road market building after the parcel dimensions change.")
    street_ends = (JEFF_RING[0], JEFF_RING[1])
    rear_ends = (JEFF_RING[2], JEFF_RING[3])
    # Street frame orientation is independent of order in scene.json.
    center = tuple(sum(points) / len(points) for points in zip(*JEFF_RING, strict=True))
    other_frames = []
    for edge in ((JEFF_RING[1], JEFF_RING[2]), rear_ends, (JEFF_RING[3], JEFF_RING[0])):
        middle = tuple((a + b) / 2 for a, b in zip(*edge, strict=True))
        exterior = tuple(2 * side - inside for side, inside in zip(middle, center, strict=True))
        other_frames.append(street_frame(building, edge, exterior))
    (return_frame, return_length), (back, back_width), (end, end_width) = other_frames
    if front.o not in street_ends:
        raise ValueError("Chapel Road market facade must start on the mapped front.")
    materials = _street_materials()
    # The public A. Fern’s entrance lives on the Chapel frontage itself.
    # Only the caterers' threshold remains on this underlying parcel shell.
    door = sum((p - origin) * t for p, origin, t in zip((161.17, -472.73), front.o, front.t, strict=True))
    if not 0.58 < door < width - 0.58:
        raise ValueError("Review the existing Chapel Road caterers' threshold.")
    _entry_wall(front, width, door, materials)
    front.quad(materials["wall"], 0.0, width, 3.16, JEFF_EAVE, -0.055)
    return_frame.quad(materials["wall"], 4.92, return_length, 0.0, JEFF_EAVE, 0.0)
    for frame, length in ((back, back_width), (end, end_width)):
        frame.quad(materials["wall"], 0.0, length, 0.0, JEFF_EAVE, 0.0)
    _gable_roof(front, width, back, back_width, materials)
    _upper_veranda(front, width, materials)
    _ground_shops(front, width, materials)
    objects = []
    for key, bucket in materials.items():
        if bucket.f:
            obj = bucket.build(collection)
            obj["bandra_section"] = "architecture"
            obj["clip_to_frontage"] = True
            if key in {"wall", "stone", "roof"}:
                obj["bandra_collision"] = True
            objects.append(obj)
    return objects


def _add_salon_frontage(collection, building, get_street_point, ink):
    """Style the near salon frontage while retaining the adjacent shell and doors."""
    from bandra_studio import write_sign
    from L2_facades import Bucket, M, WEA

    frame, width = street_frame(building, SANZ_EDGE, get_street_point(SANZ_EDGE[0]))
    if not 4.35 < width < 4.70:
        raise ValueError("Review the salon front on the first Bazar Road parcel.")
    wall = Bucket("V1_Sanz_UpperSiding", M("sanz_siding", (0.76, 0.699, 0.512), 0.88, **WEA))
    seam = Bucket("V1_Sanz_EdgeSeam", M("sanz_seam", (0.61, 0.369, 0.268), 0.88, **WEA))
    metal = Bucket("V1_Sanz_UpperCages", M("sanz_cage_iron", (0.21, 0.184, 0.154), 0.71))
    sign = Bucket("V1_Sanz_Fascia", M("sanz_fascia", (0.125, 0.155, 0.137), 0.81, **WEA))
    letters = Bucket("V1_Sanz_OriginalLettering", ink)
    glazing = Bucket("V1_Sanz_Glazing", M("sanz_window_shade", (0.27, 0.32, 0.32), 0.51))
    upper_cap = min(float(building["h"]), 6.10) - 0.17
    frame.quad(wall, 0.095, width - 0.095, 3.05, upper_cap, 0.025)
    frame.box(seam, 0.07, width - 0.07, 3.10, 3.20, 0.018, 0.11)
    for x in (0.21, width * 0.5, width - 0.21):
        frame.box(seam, x - 0.105, x + 0.105, 3.19, 5.20, 0.019, 0.089)
        frame.box(seam, x - 0.139, x + 0.139, 5.04, 5.16, 0.02, 0.118)
    for center in (width * 0.275, width * 0.725):
        radius, spring, sill = 0.55, 4.42, 3.49

        def curve(angle, extra=0.0):
            return (center + (radius + extra) * math.cos(angle), spring + (0.30 + extra) * math.sin(angle))

        angles = [math.pi * j / 14 for j in range(15)]
        opening = [(center - radius, sill), (center + radius, sill), *(curve(a) for a in angles)]
        glazing.face([frame.p(x, y, 0.047) for x, y in opening], frame.nb)
        for start, end in zip(angles, angles[1:]):
            coords = (curve(start), curve(end), curve(end, 0.092), curve(start, 0.092))
            seam.face([frame.p(x, y, 0.072) for x, y in coords], frame.nb)
        for x in (center - radius, center + radius):
            frame.box(seam, x - 0.035, x + 0.044, sill, spring, 0.032, 0.079)
        frame.box(seam, center - 0.61, center + 0.61, sill - 0.10, sill + 0.015, 0.037, 0.098)
        frame.box(seam, center - 0.025, center + 0.025, sill, spring + 0.286, 0.048, 0.069)
        frame.box(seam, center - 0.55, center + 0.55, spring - 0.018, spring + 0.018, 0.048, 0.071)

        a, b = center - 0.56, center + 0.56
        frame.quad(glazing, a, b, 5.11, 5.79, 0.055)
        frame.box(metal, a - 0.055, b + 0.055, 5.80, 5.85, 0.005, 0.36, faces="FTB")
        for i in range(9):
            x = a + (b - a) * i / 8
            frame.box(metal, x - 0.008, x + 0.008, 5.07, 5.81, 0.306, 0.332)
        for y in (5.07, 5.29, 5.53, 5.77):
            frame.box(metal, a, b, y, y + 0.017, 0.306, 0.332)
            for x in (a, b):
                frame.box(metal, x - 0.008, x + 0.008, y, y + 0.017, 0.058, 0.332)
    frame.box(sign, 0.13, width - 0.125, 2.45, 2.985, -0.015, 0.088)
    write_sign(frame, letters, "SANZ SALON", width * 0.5, 2.637, 0.092, width - 0.51, 0.197)
    write_sign(frame, letters, "HAIR & BEAUTY", width * 0.5, 2.511, 0.093, width - 0.67, 0.094)
    entry = sum((p - origin) * direction for p, origin, direction in zip((155.64, -482.48), frame.o, frame.t, strict=True))
    # Seat the closed side bays against their guide channels and keep the mapped entrance clear.
    for start, end in ((0.128, entry - 0.638), (entry + 0.638, width - 0.13)):
        frame.box(metal, start, end, 0.152, 2.416, 0.013, 0.039, faces="FLRT")
        for slat in range(32):
            low = 0.172 + slat * 0.069
            frame.box(seam, start + 0.025, end - 0.025, low, low + 0.011, 0.040, 0.049, faces="FT")
        for x in (start, end):
            frame.box(metal, x - 0.023, x + 0.023, 0.151, 2.426, -0.012, 0.065, faces="FLRT")
    for x in (entry - 0.59, entry + 0.59):
        frame.box(seam, x - 0.032, x + 0.032, 0.15, 2.448, -0.013, 0.065, faces="FLRT")
    objects = []
    for bucket in (wall, seam, metal, sign, letters, glazing):
        obj = bucket.build(collection)
        obj["bandra_section"] = "architecture"
        objects.append(obj)
    return objects




def build_junction_shop_signs(collection, scene):
    from shapely import LineString, Point
    from L2_facades import M

    buildings = {row["way"]: row for row in scene["buildings"]}
    bazar = LineString(next(road["xz"] for road in scene["road_lines"] if road["name"] == "Bazar Road"))
    enamel = M("chapel_junction_shop_ink", (0.88, 0.81, 0.66), 0.74)
    objects = _add_market_building(collection, buildings[JEFF_WAY])
    objects.extend(_add_salon_frontage(collection, buildings[SANZ_WAY],
                                       lambda point: bazar.interpolate(bazar.project(Point(point))).coords[0],
                                       enamel))
    return objects
