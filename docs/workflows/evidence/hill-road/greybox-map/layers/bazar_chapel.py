"""St. Joseph's Chapel on Bazar Road.

The retained source polygon locates the shell. The November 2011 photograph
informs the street elevation. The roof behind the parapet is an estimate.
"""

import math


CHAPEL_WAY = 1225441926
CHAPEL_NAME = "St. Joseph's Chapel"
FRONT_LEFT = (150.61, -632.57)
FRONT_RIGHT = (149.73, -625.69)
REAR_RIGHT = (164.83, -622.98)
REAR_LEFT = (165.98, -629.91)
PORCH_BACK = -1.29
UPPER_BASE = 2.67
MAIN_EAVE = 5.87


def _build_shell(frame, width, buckets):
    """Connect the full mapped upper shell to the recessed ground floor."""
    b = buckets
    recess_left = frame.p(0.0, 0.0, PORCH_BACK)
    recess_right = frame.p(width, 0.0, PORCH_BACK)
    upper_ring = [(x, -z) for x, z in (FRONT_LEFT, FRONT_RIGHT, REAR_RIGHT, REAR_LEFT)]
    lower_ring = [recess_left[:2], recess_right[:2], *upper_ring[2:]]
    for ring, bottom, top in ((lower_ring, -0.055, UPPER_BASE), (upper_ring, UPPER_BASE, MAIN_EAVE)):
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
            b["wall"].face(
                [(ax, ay, bottom), (bx, by, bottom), (bx, by, top), (ax, ay, top)],
                (by - ay, ax - bx, 0.0),
            )
    b["wall"].face(
        [frame.p(0, UPPER_BASE, 0), frame.p(width, UPPER_BASE, 0),
         frame.p(width, UPPER_BASE, PORCH_BACK), frame.p(0, UPPER_BASE, PORCH_BACK)],
        (0.0, 0.0, -1.0),
    )
    b["wall"].face([(*point, -0.055) for point in lower_ring], (0.0, 0.0, -1.0))

    # Mount the sober rear roof against the parcel's four actual corners.
    front_middle = frame.p(width / 2, 6.38, 0)
    rear_middle = ((REAR_LEFT[0] + REAR_RIGHT[0]) / 2, -(REAR_LEFT[1] + REAR_RIGHT[1]) / 2, 6.32)
    roof_eaves = [(*point, MAIN_EAVE) for point in upper_ring]
    left, right, back_right, back_left = roof_eaves
    b["roof"].face([left, back_left, rear_middle, front_middle], (0.0, 0.0, 1.0))
    b["roof"].face([front_middle, rear_middle, back_right, right], (0.0, 0.0, 1.0))
    b["wall"].face([back_left, back_right, rear_middle], (-frame.nb[0], -frame.nb[1], 0.0))


def _front_gable(frame, width, buckets):
    b = buckets
    silhouette = [
        (0.0, 6.00), (0.108, 6.00), (0.320, 6.64), (0.320, 6.93),
        (0.389, 6.86), (0.5, 7.41), (0.611, 6.86), (0.680, 6.93),
        (0.680, 6.64), (0.892, 6.00), (1.0, 6.00),
    ]
    for left, right in zip(silhouette, silhouette[1:]):
        (a, low), (c, high) = left, right
        a, c = a * width, c * width
        if math.isclose(a, c):
            continue
        frame.prism(b["wall"], [(a, MAIN_EAVE - 0.038), (c, MAIN_EAVE - 0.038),
                                (c, high), (a, low)], -0.105, 0.0)
    for (a, low), (c, high) in zip(silhouette, silhouette[1:]):
        a, c = a * width, c * width
        if math.isclose(a, c):
            frame.box(b["sill"], a - 0.042, a + 0.036, min(low, high), max(low, high), -0.13, 0.042)
        else:
            frame.prism(b["sill"], [(a, low - 0.068), (c, high - 0.068), (c, high + 0.035),
                                    (a, low + 0.035)], -0.164, 0.061)
    for center in (0.37, width - 0.37):
        frame.box(b["wall"], center - 0.349, center + 0.349, 5.94, 6.85, -0.40, 0.035)
        frame.quad(b["sill"], center - 0.251, center + 0.251, 6.03, 6.79, 0.043)
        frame.quad(b["wall"], center - 0.171, center + 0.171, 6.14, 6.68, 0.049)
        frame.box(b["sill"], center - 0.401, center + 0.401, 6.79, 6.95, -0.405, 0.063)
        frame.prism(b["roof"], [(center - 0.293, 6.95), (center + 0.293, 6.95), (center, 7.49)], -0.38, 0.025)
        frame.box(b["sill"], center - 0.033, center + 0.033, 7.37, 7.54, -0.22, -0.15)
    mid = width * 0.5
    frame.box(b["roof"], mid - 0.20, mid + 0.20, 7.29, 7.49, -0.258, 0.033)
    frame.box(b["sill"], mid - 0.043, mid + 0.043, 7.43, 8.02, -0.148, -0.065)
    frame.box(b["sill"], mid - 0.232, mid + 0.232, 7.74, 7.824, -0.148, -0.061)
    frame.box(b["sill"], mid - 0.063, mid + 0.063, 6.08, 7.32, -0.02, 0.067)
    frame.box(b["sill"], mid - 0.405, mid + 0.405, 6.96, 7.074, -0.02, 0.067)


def _upper_window(frame, width, b):
    center = 0.548 * width
    spans = ((center - 1.19, center - 0.54, 4.83),
             (center - 0.54, center + 0.54, 5.23),
             (center + 0.54, center + 1.19, 4.83))
    for left, right, top in spans:
        frame.box(b["sill"], left, right, 3.64, top, -0.037, 0.088)
        frame.quad(b["reveal"], left + 0.074, right - 0.074, 3.723, top - 0.070, 0.092)
        frame.quad(b["glass"], left + 0.104, right - 0.104, 3.758, top - 0.116, 0.096)
        mid = (left + right) / 2
        frame.quad(b["frame"], mid - 0.017, mid + 0.017, 3.758, top - 0.116, 0.101)
        for index in range(1, 4):
            level = 3.758 + (top - 0.116 - 3.758) * index / 4
            frame.quad(b["frame"], left + 0.104, right - 0.104, level, level + 0.025, 0.102)
        frame.box(b["sill"], left - 0.025, right + 0.025, top - 0.068, top + 0.033, -0.021, 0.114)
    frame.box(b["sill"], center - 1.22, center + 1.22, 3.585, 3.682, -0.02, 0.126)


def _porch(frame, width, b):
    from L2_facades import jali
    from bandra_studio import write_sign

    # The concrete landing and iron posts are entirely behind the street edge.
    frame.box(b["landing"], 0.037, width - 0.041, -0.022, 0.106, PORCH_BACK - 0.04, -0.10)
    for center in (0.22, 1.54, width * 0.51, width - 0.21):
        frame.box(b["pier"], center - 0.126, center + 0.126, 0.102, 2.62, -0.465, -0.222)
    frame.box(b["pier"], 0.045, width - 0.047, 2.597, 2.787, -1.30, -0.16)
    frame.box(b["roof"], 0.039, width - 0.04, 2.525, 2.617, -0.203, -0.071)
    ridges = math.ceil(width / 0.147)
    pitch = (width - 0.08) / ridges
    profile = (0.0, 0.015, 0.037, 0.053, 0.036, 0.015, 0.0)
    for ridge in range(ridges):
        for index, (low, high) in enumerate(zip(profile, profile[1:])):
            start = 0.04 + (ridge + index / (len(profile) - 1)) * pitch
            stop = start + pitch / (len(profile) - 1)
            b["sheet"].face(
                [frame.p(start, 2.591 + low, -0.043), frame.p(stop, 2.591 + high, -0.043),
                 frame.p(stop, 2.781 + high, -1.28), frame.p(start, 2.781 + low, -1.28)],
                (0.0, 0.0, 1.0),
            )
            b["sheet"].face(
                [frame.p(start, 2.567 + low, -0.043), frame.p(stop, 2.567 + high, -0.043),
                 frame.p(stop, 2.591 + high, -0.043), frame.p(start, 2.591 + low, -0.043)],
                frame.nb,
            )
    door_left, door_right = width * 0.571, width * 0.827
    for left, right, low, high in (
        (0.37, 1.40, 0.76, 2.37),
        (1.71, width * 0.49, 0.58, 2.37),
        (door_left, door_right, 0.111, 2.38),
        (width * 0.858, width - 0.36, 0.62, 2.37),
    ):
        frame.box(b["sill"], left - 0.044, right + 0.044, low - 0.045, high + 0.037, -1.316, -1.24)
        frame.quad(b["reveal"], left, right, low, high, -1.228)
        jali(frame, b["iron"], left + 0.017, right - 0.017, low + 0.018, high - 0.017,
             -1.207, pitch=0.139, bar=0.024)
    write_sign(frame, b["iron"], "ST JOSEPH'S CHAPEL", (door_left + door_right) / 2,
               2.475, -1.265, 2.22, 0.129)
    for left, right in ((0.16, width * 0.52), (width * 0.88, width - 0.15)):
        for height in (0.247, 0.809):
            frame.box(b["rail"], left, right, height, height + 0.025, -0.145, -0.113)
        divisions = math.ceil((right - left) / 0.16)
        for index in range(divisions + 1):
            x = left + (right - left) * index / divisions
            frame.box(b["rail"], x - 0.012, x + 0.012, 0.105, 0.844, -0.144, -0.118)


def build_bazar_chapel(collection, scene):
    """Return the chapel meshes with exterior-only gameplay collision."""
    from L2_facades import Bucket, Frame, M, WEA

    parcel = next(site for site in scene["opens"] if site["name"] == CHAPEL_NAME)
    vertices = {tuple(point) for triangle in parcel["tris"] for point in triangle}
    if vertices != {FRONT_LEFT, FRONT_RIGHT, REAR_RIGHT, REAR_LEFT}:
        raise ValueError("Review St. Joseph's Chapel against the changed mapped shell.")
    width = math.dist(FRONT_LEFT, FRONT_RIGHT)
    tangent = tuple((b - a) / width for a, b in zip(FRONT_LEFT, FRONT_RIGHT, strict=True))
    frame = Frame(FRONT_LEFT, tangent, (-tangent[1], tangent[0]))
    materials = {
        "wall": M("bazar_chapel_limewash", (0.825, 0.797, 0.734), 0.87, **WEA),
        "pier": M("bazar_chapel_porch_concrete", (0.757, 0.719, 0.653), 0.84, **WEA),
        "sill": M("bazar_chapel_sandstone", (0.852, 0.772, 0.614), 0.80, **WEA),
        "roof": M("bazar_chapel_dark_roof", (0.333, 0.361, 0.363), 0.84, **WEA),
        "sheet": M("bazar_chapel_galvanised_porch", (0.507, 0.525, 0.504), 0.73, metal=0.22, **WEA),
        "frame": M("bazar_chapel_window_frame", (0.759, 0.766, 0.721), 0.78),
        "glass": M("bazar_chapel_glazing", (0.395, 0.474, 0.532), 0.29),
        "reveal": M("bazar_chapel_openings", (0.166, 0.158, 0.137), 0.86),
        "iron": M("bazar_chapel_grille", (0.201, 0.219, 0.183), 0.72, metal=0.27),
        "rail": M("bazar_chapel_rail", (0.216, 0.235, 0.194), 0.73, metal=0.25),
        "landing": M("bazar_chapel_stone_landing", (0.591, 0.558, 0.487), 0.87, **WEA),
    }
    buckets = {key: Bucket(f"bazar_chapel_{key}", material) for key, material in materials.items()}
    _build_shell(frame, width, buckets)
    _front_gable(frame, width, buckets)
    _upper_window(frame, width, buckets)
    _porch(frame, width, buckets)
    result = []
    for key, bucket in buckets.items():
        obj = bucket.build(collection)
        obj["bandra_section"] = "architecture"
        if key in {"wall", "pier", "roof", "landing", "rail"}:
            obj["bandra_collision"] = True
        result.append(obj)
    return result
