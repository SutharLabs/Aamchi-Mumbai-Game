"""Site-specific shop signage at the Bazar Road and Chapel Road junction."""

import math


JEFF_WAY = 636625088
JEFF_EDGE = ((159.03, -479.29), (161.93, -470.41))
JEFF_CENTER = 1.54
# OSM shop points inside these parcels. Both Bandra Eats and Tandy's face
# Bazar from the same property. Shree Laxmi is on the opposite approach.
BAZAR_SHOPS = (
    (792086692, ((154.21, -485.27), (152.29, -492.74)), (154.21, -487.95),
     1.76, "BANDRA EATS", (0.32, 0.055, 0.035)),
    (792086692, ((154.21, -485.27), (152.29, -492.74)), (153.79, -489.98),
     1.94, "TANDY'S CREAMERY", (0.12, 0.34, 0.27)),
    (1422164507, ((145.19, -503.45), (146.33, -495.65)), (145.50, -498.28),
     1.94, "SHREE LAXMI", (0.30, 0.09, 0.05)),
)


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


def build_junction_shop_signs(collection, scene):
    from bandra_studio import write_sign
    from shapely import LineString, Point, Polygon
    from L2_facades import Bucket, M

    buildings = {row["way"]: row for row in scene["buildings"]}
    bazar = LineString(next(road["xz"] for road in scene["road_lines"] if road["name"] == "Bazar Road"))
    frame, _ = street_frame(buildings[JEFF_WAY], JEFF_EDGE, (155.78, -476.95))
    enamel = Bucket("V1_JeffCaterers_Enamel", M("jeff_caterers_enamel", (0.88, 0.81, 0.66), 0.74))
    frame_ink = Bucket("V1_JeffCaterers_Frame", M("jeff_caterers_frame", (0.18, 0.105, 0.047), 0.68))
    ink = Bucket("V1_JeffCaterers_Lettering", M("jeff_caterers_lettering", (0.21, 0.07, 0.038), 0.72))
    left, right = JEFF_CENTER - 1.11, JEFF_CENTER + 1.11
    frame.box(frame_ink, left - 0.03, right + 0.03, 2.46, 2.94, 0.055, 0.101)
    frame.quad(enamel, left, right, 2.49, 2.91, 0.105)
    # The period photo supplies the broad sign treatment. Use original lettering.
    write_sign(frame, ink, "JEFF CATERERS", JEFF_CENTER, 2.59, 0.108, 2.00, 0.22)
    objects = [bucket.build(collection) for bucket in (frame_ink, enamel, ink)]
    for index, (way, edge, anchor, width, title, color) in enumerate(BAZAR_SHOPS):
        building = buildings[way]
        location = Point(anchor)
        if not Polygon(building["fp"]).covers(location):
            raise ValueError(f"Check the mapped {title} shop point against Bazar Road parcel {way}.")
        street = bazar.interpolate(bazar.project(location))
        front, length = street_frame(building, edge, street.coords[0])
        at = sum((a - o) * t for a, o, t in zip(anchor, front.o, front.t, strict=True))
        at = min(length - width / 2 - 0.12, max(width / 2 + 0.12, at))
        left, right = at - width / 2, at + width / 2
        fascia = Bucket(f"V1_BazarShop_{index}_Fascia", M(f"bazar_shop_{index}", color, 0.78))
        lettering = Bucket(f"V1_BazarShop_{index}_Ink", enamel.mat)
        front.box(fascia, left, right, 2.52, 2.91, -0.008, 0.078)
        for y in (2.544, 2.873):
            front.quad(lettering, left + 0.04, right - 0.04, y, y + 0.010, 0.079)
        write_sign(front, lettering, title, at, 2.641, 0.081, width - 0.16, 0.145)
        objects.extend(bucket.build(collection) for bucket in (fascia, lettering))
    return objects
